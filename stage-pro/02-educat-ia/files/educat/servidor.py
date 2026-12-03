#!/usr/bin/env python3
"""EDUCAT IA sin conexión — servidor local de la WAWA.

Une tres piezas que ya están en la laptop y las sirve en http://127.0.0.1:8093:
  · el modelo (llama-server, servicio educat-ia),
  · la Wikipedia guardada en /srv/wawa/biblioteca (archivos .zim, leídos con libzim),
  · la voz (Piper, en /opt/wawa/voz).

Las conversaciones y las palabras guardadas van a SQLite en /var/lib/wawa/educat/educat.db.
Esa carpeta sigue grabándose en la microSD aunque la protección (wawa-proteger) esté activa:
ver wawa-datos.service.

Solo usa la biblioteca estándar de Python (más libzim, instalado en /opt/wawa/educat/lib).
"""
import ast
import datetime as dt
import glob
import html
import json
import operator
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from decimal import Decimal, InvalidOperation, getcontext
from html.parser import HTMLParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlparse

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "lib"))

ENV_ARCHIVO = os.environ.get("EDUCAT_ENV", "/etc/wawa/educat-ia.env")
DATOS = os.environ.get("EDUCAT_DATOS", "/var/lib/wawa/educat")
BIBLIOTECA = os.environ.get("EDUCAT_BIBLIOTECA", "/srv/wawa/biblioteca")
VOZ = os.environ.get("EDUCAT_VOZ", "/opt/wawa/voz")
PUERTO = int(os.environ.get("EDUCAT_PUERTO", "8093"))

getcontext().prec = 28


def leer_env():
    datos = {}
    try:
        with open(ENV_ARCHIVO, encoding="utf-8") as f:
            for linea in f:
                linea = linea.strip()
                if linea and not linea.startswith("#") and "=" in linea:
                    k, v = linea.split("=", 1)
                    datos[k.strip()] = v.strip().strip('"').strip("'")
    except OSError:
        pass
    return datos


ENV = leer_env()
IA = f"http://127.0.0.1:{ENV.get('IA_PUERTO', '8080')}"
NOVA = ENV.get("IA_URL", "").strip()

SISTEMA_TUTOR = (
    "Eres EDUCAT IA, tutor de primaria y secundaria del Perú. Responde en español sencillo, "
    "breve y paso a paso, con ejemplos de la vida diaria. Anima al estudiante a pensar. "
    "Si no sabes algo, dilo. Nunca pidas datos personales.")


# ============================================================ base de datos
class Base:
    def __init__(self, carpeta):
        os.makedirs(carpeta, exist_ok=True)
        self.ruta = os.path.join(carpeta, "educat.db")
        self.lock = threading.Lock()
        self._respaldo_diario()
        self.cx = sqlite3.connect(self.ruta, check_same_thread=False)
        self.cx.row_factory = sqlite3.Row
        # WAL + FULL: cada mensaje queda escrito en la microSD antes de seguir, aunque
        # se corte la energía (laptops solares).
        self.cx.execute("PRAGMA journal_mode=WAL")
        self.cx.execute("PRAGMA synchronous=FULL")
        self.cx.executescript("""
        CREATE TABLE IF NOT EXISTS conversaciones(
          id INTEGER PRIMARY KEY, titulo TEXT NOT NULL, tema TEXT DEFAULT '',
          creada TEXT NOT NULL, actualizada TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS mensajes(
          id INTEGER PRIMARY KEY, conversacion INTEGER NOT NULL REFERENCES conversaciones(id) ON DELETE CASCADE,
          rol TEXT NOT NULL, texto TEXT NOT NULL, fuente TEXT, calculos TEXT, creado TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS mensajes_conv ON mensajes(conversacion, id);
        CREATE TABLE IF NOT EXISTS palabras(
          id INTEGER PRIMARY KEY, en TEXT NOT NULL, es TEXT NOT NULL, nota TEXT DEFAULT '', creada TEXT NOT NULL);
        """)
        self.cx.execute("PRAGMA foreign_keys=ON")
        self.cx.commit()

    def _respaldo_diario(self):
        """Copia de seguridad una vez al día (educat.db.respaldo), por si la microSD falla."""
        if not os.path.exists(self.ruta):
            return
        resp = self.ruta + ".respaldo"
        try:
            if os.path.exists(resp) and time.time() - os.path.getmtime(resp) < 86400:
                return
            origen = sqlite3.connect(self.ruta)
            destino = sqlite3.connect(resp + ".tmp")
            origen.backup(destino)
            destino.close()
            origen.close()
            os.replace(resp + ".tmp", resp)
        except sqlite3.Error:
            pass

    def q(self, sql, args=(), uno=False):
        with self.lock:
            cur = self.cx.execute(sql, args)
            filas = cur.fetchall()
        filas = [dict(f) for f in filas]
        return (filas[0] if filas else None) if uno else filas

    def x(self, sql, args=()):
        with self.lock:
            cur = self.cx.execute(sql, args)
            self.cx.commit()
            return cur.lastrowid


def ahora():
    return dt.datetime.now().isoformat(timespec="seconds")


# ============================================================ calculadora
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
       ast.Div: operator.truediv, ast.Pow: operator.pow, ast.USub: operator.neg, ast.UAdd: operator.pos}
NUM = r"\d+(?:[.,]\d+)?"
EXPR = re.compile(rf"(?<![\w.,:]){NUM}(?:\s*[x×*·/÷+\-−^]\s*{NUM})+(?![\w:])")
IGUALDAD = re.compile(rf"((?<![\w.,:]){NUM}(?:\s*[x×*·/÷+\-−^]\s*{NUM})+)\s*=\s*(-?{NUM})")


def _normalizar(expr):
    e = expr.replace("×", "*").replace("·", "*").replace("÷", "/").replace("−", "-").replace("^", "**")
    e = re.sub(r"(?<=\d)\s*x\s*(?=\d)", "*", e)
    e = re.sub(r"(\d+),(\d+)", r"\1.\2", e)
    return e


def _evaluar(nodo):
    if isinstance(nodo, ast.Expression):
        return _evaluar(nodo.body)
    if isinstance(nodo, ast.Constant) and isinstance(nodo.value, (int, float)):
        return Decimal(str(nodo.value))
    if isinstance(nodo, ast.BinOp) and type(nodo.op) in OPS:
        a, b = _evaluar(nodo.left), _evaluar(nodo.right)
        if isinstance(nodo.op, ast.Pow) and abs(b) > 12:
            raise ValueError("potencia muy grande")
        return OPS[type(nodo.op)](a, b)
    if isinstance(nodo, ast.UnaryOp) and type(nodo.op) in OPS:
        return OPS[type(nodo.op)](_evaluar(nodo.operand))
    raise ValueError("no es una cuenta")


def calcular(expr):
    try:
        return _evaluar(ast.parse(_normalizar(expr), mode="eval"))
    except (SyntaxError, ValueError, ZeroDivisionError, InvalidOperation, TypeError):
        return None


def decimales(expr):
    return max([len(d) for d in re.findall(r"\d[.,](\d+)", expr)] or [0])


def formato(valor, coma, dec=0):
    if dec == 2:  # soles y céntimos: 14,00 · 17,50
        t = f"{valor.quantize(Decimal('0.01')):f}"
    elif valor == valor.to_integral_value():
        t = str(int(valor))
    else:
        t = f"{valor.quantize(Decimal('0.0001')).normalize():f}"
    return t.replace(".", ",") if coma else t


def bonita(expr):
    e = re.sub(r"(?<=\d)\s*[x*·]\s*(?=\d)", " × ", expr)
    e = re.sub(r"\s*([+\-−/÷^])\s*", r" \1 ", e)
    return re.sub(r"\s+", " ", e).strip()


def cuentas_de_la_pregunta(texto):
    t = re.sub(r"(?<=\d)\s+por\s+(?=\d)", " × ", texto, flags=re.I)
    t = re.sub(r"(?<=\d)\s+entre\s+(?=\d)", " ÷ ", t, flags=re.I)
    t = re.sub(r"(?<=\d)\s+más\s+(?=\d)", " + ", t, flags=re.I)
    t = re.sub(r"(?<=\d)\s+menos\s+(?=\d)", " - ", t, flags=re.I)
    salida = []
    for m in EXPR.finditer(t):
        r = calcular(m.group(0))
        if r is not None:
            coma = "," in m.group(0)
            salida.append({"expresion": bonita(m.group(0)), "resultado": formato(r, coma, decimales(m.group(0))), "correcto": True})
    return salida


def revisar_cuentas(texto):
    """Busca 'a op b = c' en la respuesta del modelo y lo verifica con la calculadora."""
    salida = []
    for m in IGUALDAD.finditer(texto):
        real = calcular(m.group(1))
        dicho = calcular(m.group(2))
        if real is None or dicho is None:
            continue
        coma = "," in m.group(0)
        ok = abs(real - dicho) < Decimal("0.005")
        salida.append({"expresion": bonita(m.group(1)), "resultado": formato(real, coma, decimales(m.group(0))),
                       "dicho": m.group(2), "correcto": ok})
    return salida[:4]


# ============================================================ Wikipedia (libzim)
class _Parrafos(HTMLParser):
    SALTAR = {"table", "style", "script", "sup", "figure", "figcaption", "math", "nav", "footer"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parrafos, self.actual, self.en_p, self.saltar = [], [], False, 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SALTAR:
            self.saltar += 1
        elif tag == "p" and not self.saltar:
            self.en_p, self.actual = True, []

    def handle_endtag(self, tag):
        if tag in self.SALTAR and self.saltar:
            self.saltar -= 1
        elif tag == "p" and self.en_p:
            self.en_p = False
            t = re.sub(r"\s+", " ", "".join(self.actual)).strip()
            t = re.sub(r"\[\s*\d+\s*\]|\[cita requerida\]|\[nota \d+\]", "", t)
            if len(t) > 40:
                self.parrafos.append(t)

    def handle_data(self, data):
        if self.en_p and not self.saltar:
            self.actual.append(data)


PALABRAS_VACIAS = set("""
qué que quien quién quienes fue fueron era eran es son será cómo como cuál cual cuáles cuando cuándo dónde donde
por para porque explica explícame explicame cuéntame cuentame háblame hablame dime sobre acerca de del la el los las
un una unos unas me te se le lo al y o en a mi tu su sus puedes podrías podrias sabes saber quiero quisiera ayuda
ayúdame ayudame hola buenas buenos días tardes noches favor gracias significa significado define definición
definicion concepto tema hay hace hizo pasó paso esto eso ese esa este esta mucho poco más mas muy bien
""".split())
SIN_WIKI = re.compile(r"\b(python|scratch|código|codigo|programa|función|funcion|html|javascript|traduce|traducir|"
                      r"en inglés|en ingles|cómo se dice|como se dice|hola|gracias|chiste)\b", re.I)


class Wikipedia:
    def __init__(self, carpeta):
        self.archivo = None
        self.nombre = None
        self.zim = None
        try:
            from libzim.reader import Archive  # noqa
        except ImportError:
            return
        zims = sorted(glob.glob(os.path.join(carpeta, "*.zim")), key=os.path.getsize, reverse=True)
        preferidos = [z for z in zims if os.path.basename(z).startswith("wikipedia_es")] or zims
        if not preferidos:
            return
        from libzim.reader import Archive
        try:
            self.zim = Archive(preferidos[0])
            self.archivo = preferidos[0]
            self.nombre = os.path.basename(preferidos[0])[:-4]
        except Exception:
            self.zim = None

    @property
    def lista(self):
        return self.zim is not None

    def _entrada(self, ruta):
        e = self.zim.get_entry_by_path(ruta)
        vueltas = 0
        while e.is_redirect and vueltas < 5:
            e = e.get_redirect_entry()
            vueltas += 1
        return e

    def buscar(self, q, n=8):
        if not self.lista or not q.strip():
            return []
        from libzim.search import Query, Searcher
        from libzim.suggestion import SuggestionSearcher
        def resultados(busqueda):
            # libzim 4 usa get_results; versiones anteriores, getResults
            f = getattr(busqueda, "get_results", None) or getattr(busqueda, "getResults")
            return [getattr(r, "path", r) for r in f(0, n)]

        rutas = []
        try:
            rutas += resultados(SuggestionSearcher(self.zim).suggest(q))
        except Exception:
            pass
        if len(rutas) < 3:
            try:
                rutas += resultados(Searcher(self.zim).search(Query().set_query(q)))
            except Exception:
                pass
        vistos, salida = set(), []
        for r in rutas:
            try:
                e = self._entrada(r)
            except Exception:
                continue
            if e.path in vistos:
                continue
            vistos.add(e.path)
            pars = self._parrafos(e, 1)
            salida.append({"titulo": e.title, "ruta": e.path,
                           "resumen": (pars[0][:150] + "…") if pars and len(pars[0]) > 150 else (pars[0] if pars else "")})
            if len(salida) >= n:
                break
        return salida

    def _parrafos(self, entrada, maximo=6):
        try:
            contenido = bytes(entrada.get_item().content).decode("utf-8", "replace")
        except Exception:
            return []
        p = _Parrafos()
        try:
            p.feed(contenido)
        except Exception:
            pass
        return p.parrafos[:maximo]

    def articulo(self, ruta, maximo=8):
        if not self.lista:
            return None
        try:
            e = self._entrada(ruta)
        except Exception:
            return None
        return {"titulo": e.title, "ruta": e.path, "parrafos": self._parrafos(e, maximo),
                "biblioteca": f"http://127.0.0.1:8090/content/{quote(self.nombre)}/{quote(e.path)}"}

    def contexto_para(self, pregunta, caracteres=900):
        """Elige el artículo que mejor responde la pregunta y devuelve su introducción."""
        if not self.lista or SIN_WIKI.search(pregunta):
            return None
        palabras = [w for w in re.findall(r"[a-záéíóúüñ0-9]+", pregunta.lower()) if w not in PALABRAS_VACIAS]
        palabras = [w for w in palabras if not w.isdigit()]
        if not palabras:
            return None
        consulta = " ".join(palabras[:6])
        for r in self.buscar(consulta, 5):
            titulo = r["titulo"].lower()
            if any(w in titulo for w in palabras if len(w) > 3) or len(palabras) == 1:
                art = self.articulo(r["ruta"], 4)
                if not art or not art["parrafos"]:
                    continue
                texto = ""
                for p in art["parrafos"]:
                    if len(texto) + len(p) > caracteres and texto:
                        break
                    texto += p + "\n"
                return {"titulo": art["titulo"], "ruta": art["ruta"], "biblioteca": art["biblioteca"],
                        "texto": texto[:caracteres + 200].strip()}
        return None


# ============================================================ modelo (llama-server)
def ia_lista(timeout=2):
    try:
        with urllib.request.urlopen(IA + "/health", timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False


def encender_ia(espera=150):
    if ia_lista():
        return True
    subprocess.run(["systemctl", "start", "--no-ask-password", "educat-ia.service"],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    fin = time.time() + espera
    while time.time() < fin:
        if ia_lista():
            return True
        time.sleep(1)
    return False


def _peticion(mensajes, stream, max_tokens=420, temperatura=0.3):
    cuerpo = {"messages": mensajes, "stream": stream, "max_tokens": max_tokens, "temperature": temperatura,
              "cache_prompt": True, "chat_template_kwargs": {"enable_thinking": False}}
    req = urllib.request.Request(IA + "/v1/chat/completions", data=json.dumps(cuerpo).encode(),
                                 headers={"Content-Type": "application/json"})
    return urllib.request.urlopen(req, timeout=600)


def tokens(mensajes, **kw):
    """Genera el texto de la respuesta pedazo a pedazo, sin las etiquetas <think>."""
    pensando, buffer = False, ""
    with _peticion(mensajes, True, **kw) as r:
        for linea in r:
            linea = linea.decode("utf-8", "replace").strip()
            if not linea.startswith("data:"):
                continue
            dato = linea[5:].strip()
            if dato == "[DONE]":
                break
            try:
                delta = json.loads(dato)["choices"][0].get("delta", {}).get("content") or ""
            except (ValueError, KeyError, IndexError):
                continue
            buffer += delta
            while buffer:
                if pensando:
                    i = buffer.find("</think>")
                    if i < 0:
                        buffer = buffer[-7:]   # puede venir media etiqueta de cierre
                        break
                    buffer, pensando = buffer[i + 8:], False
                    continue
                i = buffer.find("<think>")
                if i >= 0:
                    if i:
                        yield buffer[:i]
                    buffer, pensando = buffer[i + 7:], True
                    continue
                j = buffer.rfind("<")
                if j >= 0 and "<think>".startswith(buffer[j:]):
                    if j:
                        yield buffer[:j]
                    buffer = buffer[j:]       # espera a ver si es <think>
                    break
                yield buffer
                buffer = ""
    if buffer and not pensando:
        yield buffer


def completo(mensajes, **kw):
    return "".join(tokens(mensajes, **kw)).strip()


# ============================================================ voz (Piper)
class Voz:
    def __init__(self, carpeta):
        self.binario = os.path.join(carpeta, "piper", "piper")
        self.voces = {}
        for idioma in ("es", "en"):
            v = sorted(glob.glob(os.path.join(carpeta, "voces", f"{idioma}*.onnx")))
            if v and os.access(self.binario, os.X_OK):
                self.voces[idioma] = v[0]
        self.lock = threading.Lock()

    def wav(self, texto, idioma):
        modelo = self.voces.get(idioma) or self.voces.get("es")
        if not modelo:
            return None
        texto = re.sub(r"[*_#`>|]", " ", texto)
        texto = re.sub(r"\s+", " ", texto).strip()[:500]
        if not texto:
            return None
        with self.lock, tempfile.NamedTemporaryFile(suffix=".wav") as tmp:
            try:
                r = subprocess.run([self.binario, "--model", modelo, "--output_file", tmp.name, "--quiet"],
                                   input=texto.encode(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   timeout=90)
                fallo = r.returncode != 0
            except (OSError, subprocess.SubprocessError):
                fallo = True
            if fallo:
                self.voces.clear()   # la voz no funciona en esta laptop: se oculta el botón Escuchar
                return None
            with open(tmp.name, "rb") as f:
                return f.read()


# ============================================================ estado de NOVA (internet)
class Nova:
    def __init__(self, url):
        self.url, self.hay = url, False
        if url:
            threading.Thread(target=self._vigilar, daemon=True).start()

    def _vigilar(self):
        while True:
            try:
                req = urllib.request.Request(self.url, method="HEAD", headers={"User-Agent": "WAWA-OS"})
                urllib.request.urlopen(req, timeout=4)
                self.hay = True
            except urllib.error.HTTPError:
                self.hay = True
            except Exception:
                self.hay = False
            time.sleep(30)


# ============================================================ HTTP
BASE = WIKI = VOCES = NOVA_ESTADO = None


def titulo_de(texto):
    t = re.sub(r"\s+", " ", texto).strip()
    return (t[:60] + "…") if len(t) > 60 else t


class Manejador(BaseHTTPRequestHandler):
    server_version = "EDUCAT-WAWA"

    def log_message(self, *a):
        pass

    # --- utilidades
    def _json(self, datos, codigo=200):
        cuerpo = json.dumps(datos, ensure_ascii=False).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(cuerpo)

    def _leer(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > 200_000:
            return {}
        try:
            return json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return {}

    def _abrir_eventos(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()

    def _evento(self, nombre, datos):
        self.wfile.write(f"event: {nombre}\ndata: {json.dumps(datos, ensure_ascii=False)}\n\n".encode())
        self.wfile.flush()

    def _seguro(self):
        # Solo la propia laptop puede usar la API
        return self.client_address[0] in ("127.0.0.1", "::1")

    # --- GET
    def do_GET(self):
        if not self._seguro():
            return self._json({"error": "solo local"}, 403)
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if u.path in ("/", "/index.html"):
            with open(os.path.join(AQUI, "web", "index.html"), "rb") as f:
                cuerpo = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            return self.wfile.write(cuerpo)
        if u.path == "/api/estado":
            return self._json({"ia": ia_lista(1), "wikipedia": WIKI.nombre, "voz": sorted(VOCES.voces),
                               "nova": NOVA_ESTADO.hay, "nova_url": NOVA, "equipo": os.uname().nodename})
        if u.path == "/api/conversaciones":
            return self._json(BASE.q("SELECT id, titulo, tema, actualizada FROM conversaciones ORDER BY actualizada DESC LIMIT 200"))
        m = re.fullmatch(r"/api/conversaciones/(\d+)", u.path)
        if m:
            conv = BASE.q("SELECT * FROM conversaciones WHERE id=?", (int(m.group(1)),), uno=True)
            if not conv:
                return self._json({"error": "no existe"}, 404)
            msgs = BASE.q("SELECT rol, texto, fuente, calculos, creado FROM mensajes WHERE conversacion=? ORDER BY id", (conv["id"],))
            for x in msgs:
                x["fuente"] = json.loads(x["fuente"]) if x["fuente"] else None
                x["calculos"] = json.loads(x["calculos"]) if x["calculos"] else []
            conv["mensajes"] = msgs
            return self._json(conv)
        if u.path == "/api/palabras":
            return self._json(BASE.q("SELECT * FROM palabras ORDER BY id DESC LIMIT 300"))
        if u.path == "/api/wiki/buscar":
            return self._json(WIKI.buscar((q.get("q") or [""])[0], 10))
        if u.path == "/api/wiki/articulo":
            art = WIKI.articulo((q.get("ruta") or [""])[0])
            return self._json(art or {"error": "no encontrado"}, 200 if art else 404)
        self._json({"error": "no existe"}, 404)

    # --- DELETE
    def do_DELETE(self):
        if not self._seguro():
            return self._json({"error": "solo local"}, 403)
        m = re.fullmatch(r"/api/(conversaciones|palabras)/(\d+)", urlparse(self.path).path)
        if not m:
            return self._json({"error": "no existe"}, 404)
        if m.group(1) == "conversaciones":
            BASE.x("DELETE FROM mensajes WHERE conversacion=?", (int(m.group(2)),))
        BASE.x(f"DELETE FROM {m.group(1)} WHERE id=?", (int(m.group(2)),))
        self._json({"ok": True})

    # --- POST
    def do_POST(self):
        if not self._seguro():
            return self._json({"error": "solo local"}, 403)
        ruta = urlparse(self.path).path
        d = self._leer()
        if ruta == "/api/chat":
            return self._chat(d)
        if ruta == "/api/traducir":
            return self._traducir(d)
        if ruta == "/api/explicar":
            return self._explicar(d)
        if ruta == "/api/palabras":
            en, es = (d.get("en") or "").strip()[:80], (d.get("es") or "").strip()[:80]
            if not en or not es:
                return self._json({"error": "faltan datos"}, 400)
            i = BASE.x("INSERT INTO palabras(en, es, nota, creada) VALUES(?,?,?,?)", (en, es, (d.get("nota") or "")[:120], ahora()))
            return self._json({"id": i})
        if ruta == "/api/voz":
            audio = VOCES.wav(d.get("texto") or "", d.get("idioma") or "es")
            if not audio:
                return self._json({"error": "sin voz"}, 404)
            self.send_response(200)
            self.send_header("Content-Type", "audio/wav")
            self.send_header("Content-Length", str(len(audio)))
            self.end_headers()
            return self.wfile.write(audio)
        self._json({"error": "no existe"}, 404)

    def _chat(self, d):
        texto = (d.get("texto") or "").strip()[:2000]
        if not texto:
            return self._json({"error": "mensaje vacío"}, 400)
        conv_id = d.get("conversacion")
        if conv_id and BASE.q("SELECT id FROM conversaciones WHERE id=?", (conv_id,), uno=True):
            historial = BASE.q("SELECT rol, texto, fuente FROM mensajes WHERE conversacion=? ORDER BY id DESC LIMIT 6", (conv_id,))[::-1]
        else:
            conv_id = BASE.x("INSERT INTO conversaciones(titulo, creada, actualizada) VALUES(?,?,?)",
                             (titulo_de(texto), ahora(), ahora()))
            historial = []
        # Se guarda la pregunta ANTES de llamar al modelo: si se apaga la laptop, no se pierde.
        BASE.x("INSERT INTO mensajes(conversacion, rol, texto, creado) VALUES(?,?,?,?)", (conv_id, "estudiante", texto, ahora()))
        BASE.x("UPDATE conversaciones SET actualizada=? WHERE id=?", (ahora(), conv_id))

        seguimiento = bool(re.match(r"^(explícamelo|explicamelo|hazme|¿?qué pasó después|¿?que paso despues|dame un ejemplo|resume)", texto, re.I))
        fuente = None
        if seguimiento:
            for h in reversed(historial):
                if h["fuente"]:
                    fuente = json.loads(h["fuente"])
                    break
        if fuente is None:
            fuente = WIKI.contexto_para(texto)
        calculos = cuentas_de_la_pregunta(texto)

        sistema = SISTEMA_TUTOR
        if fuente:
            sistema += ("\n\nInformación de la Wikipedia (artículo «%s»). Úsala para responder y no inventes datos que "
                        "no estén aquí:\n%s" % (fuente["titulo"], fuente["texto"]))
        if calculos:
            sistema += "\n\nCuentas ya resueltas con calculadora (usa estos resultados tal cual):\n" + "\n".join(
                f"{c['expresion']} = {c['resultado']}" for c in calculos)
        mensajes = [{"role": "system", "content": sistema}]
        for h in historial[-4:]:
            mensajes.append({"role": "user" if h["rol"] == "estudiante" else "assistant", "content": h["texto"][:1200]})
        mensajes.append({"role": "user", "content": texto})

        self._abrir_eventos()
        fuente_publica = {k: fuente[k] for k in ("titulo", "ruta", "biblioteca")} if fuente else None
        self._evento("inicio", {"conversacion": conv_id, "titulo": titulo_de(texto) if not historial else None,
                                "fuente": fuente_publica, "calculos": calculos})
        if not encender_ia():
            self._evento("error", {"mensaje": "EDUCAT no pudo encender el modelo. Espera un momento e inténtalo otra vez."})
            return
        respuesta = ""
        try:
            for t in tokens(mensajes):
                respuesta += t
                self._evento("t", {"t": t})
        except (BrokenPipeError, ConnectionResetError):
            pass  # el estudiante cerró la ventana: igual guardamos lo que llegó
        except Exception:
            self._evento("error", {"mensaje": "Se cortó la respuesta. Vuelve a preguntar."})
        respuesta = respuesta.strip()
        revisadas = revisar_cuentas(respuesta)
        todas = calculos + [r for r in revisadas if not any(r["expresion"] == c["expresion"] for c in calculos)]
        if respuesta:
            BASE.x("INSERT INTO mensajes(conversacion, rol, texto, fuente, calculos, creado) VALUES(?,?,?,?,?,?)",
                   (conv_id, "educat", respuesta, json.dumps(fuente, ensure_ascii=False) if fuente else None,
                    json.dumps(todas, ensure_ascii=False) if todas else None, ahora()))
            BASE.x("UPDATE conversaciones SET actualizada=? WHERE id=?", (ahora(), conv_id))
        try:
            self._evento("fin", {"calculos": todas})
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _traducir(self, d):
        texto = (d.get("texto") or "").strip()[:600]
        hacia = "inglés" if (d.get("a") or "en") == "en" else "español"
        desde = "español" if hacia == "inglés" else "inglés"
        if not texto:
            return self._json({"error": "texto vacío"}, 400)
        if not encender_ia():
            return self._json({"error": "El modelo no está listo. Inténtalo en un momento."}, 503)
        sistema = (f"Eres un traductor. Traduce del {desde} al {hacia} el texto que te den. "
                   "Responde SOLO con la traducción, sin comillas ni explicaciones.")
        try:
            t = completo([{"role": "system", "content": sistema}, {"role": "user", "content": texto}],
                         max_tokens=220, temperatura=0.1)
        except Exception:
            return self._json({"error": "No se pudo traducir. Inténtalo otra vez."}, 503)
        t = t.strip().strip('"“”«»').strip()
        return self._json({"traduccion": t})

    def _explicar(self, d):
        original = (d.get("original") or "").strip()[:600]
        traduccion = (d.get("traduccion") or "").strip()[:600]
        if not original or not traduccion:
            return self._json({"error": "faltan datos"}, 400)
        self._abrir_eventos()
        if not encender_ia():
            return self._evento("error", {"mensaje": "El modelo no está listo."})
        pedido = (f"Frase original: {original}\nTraducción: {traduccion}\n\n"
                  "Explica en español, en máximo 3 frases cortas para un estudiante, por qué se traduce así "
                  "(tiempo verbal o preposición) y menciona una palabra engañosa si la hay.")
        try:
            for t in tokens([{"role": "system", "content": SISTEMA_TUTOR}, {"role": "user", "content": pedido}], max_tokens=220):
                self._evento("t", {"t": t})
            self._evento("fin", {})
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception:
            self._evento("error", {"mensaje": "Se cortó la explicación."})


def main():
    global BASE, WIKI, VOCES, NOVA_ESTADO
    BASE = Base(DATOS)
    WIKI = Wikipedia(BIBLIOTECA)
    VOCES = Voz(VOZ)
    NOVA_ESTADO = Nova(NOVA)
    servidor = ThreadingHTTPServer(("127.0.0.1", PUERTO), Manejador)
    servidor.daemon_threads = True
    print(f"EDUCAT IA sin conexión en http://127.0.0.1:{PUERTO} · Wikipedia: {WIKI.nombre or 'no'} · "
          f"voz: {', '.join(VOCES.voces) or 'no'} · datos: {BASE.ruta}", flush=True)
    servidor.serve_forever()


if __name__ == "__main__":
    main()
