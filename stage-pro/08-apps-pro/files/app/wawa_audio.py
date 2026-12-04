"""Salidas y entradas de sonido de WAWA OS Pro (como el menú de volumen de Raspberry Pi OS).

Lista HDMI 1, HDMI 2, el jack de 3,5 mm, tarjetas USB (UAC) y Bluetooth, aunque la tarjeta
esté apagada (perfil "off"): al elegirla se enciende su perfil, pasa a ser la salida
predeterminada y los sonidos que ya suenan se mueven a ella. Usa pactl (PipeWire con
pipewire-pulse); si no está, wpctl.
"""
import json
import math
import os
import re
import shutil
import struct
import subprocess
import tempfile
import time
import wave


def _correr(*cmd, timeout=6):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, r.stdout
    except Exception:
        return 1, ""


def _json(*args):
    c, out = _correr("pactl", "-f", "json", *args)
    if c != 0 or not out.strip():
        return None
    try:
        return json.loads(out)
    except ValueError:
        return None


# ------------------------------------------------------------------ nombres
def _tipo_y_nombre(props, descripcion, nombre_tecnico, es_entrada=False):
    carta = (props.get("alsa.card_name") or props.get("api.alsa.card.name") or "").lower()
    bus = (props.get("device.bus") or "").lower()
    texto = " ".join([carta, nombre_tecnico.lower(), descripcion.lower()])
    if "bluez" in nombre_tecnico or bus == "bluetooth" or props.get("api.bluez5.address"):
        return "bt", f"Bluetooth: {props.get('device.description') or descripcion}"
    if "hdmi" in texto:
        m = re.search(r"hdmi[-_ ]?(\d)", carta) or re.search(r"hdmi[-_ ]?(\d)", nombre_tecnico.lower())
        n = int(m.group(1)) + 1 if m else 1
        if "fef05700" in nombre_tecnico:
            n = 2
        return "hdmi", f"HDMI {n}" + (" (junto al conector de corriente)" if n == 1 else "")
    if "headphones" in texto or "bcm2835" in texto:
        return "jack", ("Micrófono del jack" if es_entrada else "Audífonos o parlante (jack 3,5 mm)")
    if bus == "usb" or "usb" in texto:
        return "usb", f"USB: {props.get('device.description') or descripcion}"
    return "otro", descripcion or nombre_tecnico


def _icono(tipo, entrada=False):
    if entrada:
        return {"bt": "bluetooth", "usb": "audio-input-microphone"}.get(tipo, "audio-input-microphone")
    return {"hdmi": "video-display", "jack": "audio-headphones", "usb": "audio-card",
            "bt": "bluetooth"}.get(tipo, "audio-speakers")


# ------------------------------------------------------------------ salidas
def salidas():
    """[{clave, nombre, tipo, icono, activa, sink, tarjeta, perfil}] — primero la activa."""
    if not shutil.which("pactl"):
        return _salidas_wpctl()
    sinks = _json("list", "sinks") or []
    tarjetas = _json("list", "cards") or []
    _, defecto = _correr("pactl", "get-default-sink")
    defecto = defecto.strip()
    lista, tarjetas_con_sink = [], set()
    for s in sinks:
        props = s.get("properties", {})
        if props.get("device.class") == "monitor":
            continue
        tipo, nombre = _tipo_y_nombre(props, s.get("description", ""), s.get("name", ""))
        lista.append({"clave": s["name"], "nombre": nombre, "tipo": tipo, "icono": _icono(tipo),
                      "activa": s["name"] == defecto, "sink": s["name"], "tarjeta": None, "perfil": None,
                      "alsa": props.get("alsa.card")})
        if props.get("alsa.card"):
            tarjetas_con_sink.add(str(props.get("alsa.card")))
    # tarjetas apagadas (o con un perfil sin salida) que sí pueden sonar
    for t in tarjetas:
        props = t.get("properties", {})
        if str(props.get("alsa.card", "x")) in tarjetas_con_sink:
            continue
        perfil = _mejor_perfil(t)
        if not perfil:
            continue
        tipo, nombre = _tipo_y_nombre(props, props.get("device.description", ""), t.get("name", ""))
        lista.append({"clave": t["name"], "nombre": nombre, "tipo": tipo, "icono": _icono(tipo), "activa": False,
                      "sink": None, "tarjeta": t["name"], "perfil": perfil, "alsa": props.get("alsa.card")})
    lista.sort(key=lambda x: (not x["activa"], {"jack": 0, "hdmi": 1, "usb": 2, "bt": 3}.get(x["tipo"], 4), x["nombre"]))
    return lista


def _mejor_perfil(tarjeta):
    perfiles = tarjeta.get("profiles", {})
    candidatos = []
    for nombre, p in perfiles.items():
        if nombre == "off" or not p.get("sinks"):
            continue
        if p.get("available") is False:
            continue
        pro = "pro-audio" in nombre
        candidatos.append((pro, -int(p.get("priority", 0)), nombre))
    candidatos.sort()
    return candidatos[0][2] if candidatos else None


def elegir_salida(item):
    """Enciende la tarjeta si hace falta, la deja como predeterminada y mueve lo que suena."""
    sink = item.get("sink")
    if not sink and item.get("tarjeta"):
        _correr("pactl", "set-card-profile", item["tarjeta"], item["perfil"])
        for _ in range(15):          # la salida nueva aparece en un momento
            time.sleep(0.2)
            for s in _json("list", "sinks") or []:
                if str(s.get("properties", {}).get("alsa.card")) == str(item.get("alsa")):
                    sink = s["name"]
                    break
            if sink:
                break
    if not sink:
        if item.get("wpctl"):
            return _correr("wpctl", "set-default", item["wpctl"])[0] == 0
        return False
    _correr("pactl", "set-default-sink", sink)
    _correr("pactl", "set-sink-mute", sink, "0")
    _, entradas = _correr("pactl", "list", "short", "sink-inputs")
    for linea in entradas.splitlines():
        ident = linea.split("\t")[0].strip()
        if ident.isdigit():
            _correr("pactl", "move-sink-input", ident, sink)
    return True


# ------------------------------------------------------------------ entradas
def entradas():
    if not shutil.which("pactl"):
        return []
    fuentes = _json("list", "sources") or []
    _, defecto = _correr("pactl", "get-default-source")
    defecto = defecto.strip()
    lista = []
    for s in fuentes:
        props = s.get("properties", {})
        if s.get("name", "").endswith(".monitor") or props.get("device.class") == "monitor":
            continue
        tipo, nombre = _tipo_y_nombre(props, s.get("description", ""), s.get("name", ""), es_entrada=True)
        if tipo == "hdmi":
            continue
        lista.append({"clave": s["name"], "nombre": nombre, "tipo": tipo, "icono": _icono(tipo, True),
                      "activa": s["name"] == defecto})
    lista.sort(key=lambda x: (not x["activa"], x["nombre"]))
    return lista


def elegir_entrada(item):
    _correr("pactl", "set-default-source", item["clave"])
    _correr("pactl", "set-source-mute", item["clave"], "0")
    _, salidas_ = _correr("pactl", "list", "short", "source-outputs")
    for linea in salidas_.splitlines():
        ident = linea.split("\t")[0].strip()
        if ident.isdigit():
            _correr("pactl", "move-source-output", ident, item["clave"])
    return True


# ------------------------------------------------------------------ respaldo con wpctl
def _salidas_wpctl():
    _, out = _correr("wpctl", "status")
    lista, en_audio, en_sinks = [], False, False
    for linea in out.splitlines():
        if linea.strip().startswith("Audio"):
            en_audio = True
            continue
        if en_audio and linea.strip().startswith("Video"):
            break
        if en_audio and "Sinks:" in linea:
            en_sinks = True
            continue
        if en_sinks:
            m = re.search(r"(\*)?\s*(\d+)\.\s+(.+?)(\s+\[vol:.*)?$", linea)
            if not m:
                if linea.strip().strip("│├└─ ") == "":
                    continue
                break
            desc = m.group(3).strip()
            tipo, nombre = _tipo_y_nombre({}, desc, desc)
            lista.append({"clave": m.group(2), "nombre": nombre, "tipo": tipo, "icono": _icono(tipo),
                          "activa": bool(m.group(1)), "sink": None, "tarjeta": None, "perfil": None,
                          "wpctl": m.group(2)})
    return lista


# ------------------------------------------------------------------ probar
def probar_sonido():
    """Toca dos notas cortas por la salida elegida."""
    ruta = os.path.join(tempfile.gettempdir(), "wawa-prueba-sonido.wav")
    if not os.path.exists(ruta):
        tasa = 44100
        with wave.open(ruta, "w") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(tasa)
            datos = bytearray()
            for frec, dur in ((660, 0.18), (880, 0.28)):
                n = int(tasa * dur)
                for i in range(n):
                    env = min(1.0, i / 800, (n - i) / 2500)
                    v = int(9000 * env * math.sin(2 * math.pi * frec * i / tasa))
                    datos += struct.pack("<hh", v, v)
            w.writeframes(bytes(datos))
    for cmd in (["pw-play", ruta], ["paplay", ruta], ["aplay", "-q", ruta]):
        if shutil.which(cmd[0]):
            subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            return True
    return False
