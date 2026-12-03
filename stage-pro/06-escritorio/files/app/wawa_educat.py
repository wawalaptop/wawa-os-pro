#!/usr/bin/env python3
"""Abre EDUCAT IA según el modo configurado en /etc/wawa/educat-ia.env.

  en-linea -> abre la web de EDUCAT IA (IA_URL). No usa RAM de la laptop.
  local    -> abre EDUCAT IA sin conexión (chat educativo con Wikipedia, inglés y Wikipedia),
              servida por /opt/wawa/educat/servidor.py en http://127.0.0.1:8093.
              El modelo (servicio educat-ia) sale de la RAM tras IA_REPOSO segundos sin uso.

Opciones: --local (abre la versión sin conexión aunque haya internet)
          --pestana chat|ingles|wiki
  auto     -> en línea si hay internet y IA_URL está configurada; si no, el modelo
              local (necesita al menos RAM_MINIMA_LOCAL GB; la Pi de 4 GB entra).
"""
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request

import wawa_comun as wc
from gi.repository import GLib, Gtk

ENV = os.path.join(wc.ETC, "educat-ia.env")
# Una Pi de 4 GB informa ~3,7 GB. Qwen 3.5 0.8B usa ~950 MB, así que entra con holgura.
RAM_MINIMA_LOCAL = 3.5
EDUCAT_LOCAL = "http://127.0.0.1:8093"
SERVIDOR = "/opt/wawa/educat/servidor.py"


def servidor_local():
    """Arranca el servidor de EDUCAT sin conexión si no está corriendo."""
    if responde(EDUCAT_LOCAL + "/api/estado", timeout=1):
        return True
    log_dir = os.path.join(os.path.expanduser("~"), ".cache", "wawa")
    os.makedirs(log_dir, exist_ok=True)
    with open(os.path.join(log_dir, "educat.log"), "ab") as log:
        subprocess.Popen([sys.executable, "-I", SERVIDOR], start_new_session=True,
                         stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    for _ in range(40):
        time.sleep(0.25)
        if responde(EDUCAT_LOCAL + "/api/estado", timeout=1):
            return True
    return False


def leer_env():
    datos = {}
    try:
        with open(ENV, encoding="utf-8") as f:
            for linea in f:
                linea = linea.strip()
                if linea and not linea.startswith("#") and "=" in linea:
                    k, v = linea.split("=", 1)
                    datos[k.strip()] = v.strip().strip('"').strip("'")
    except OSError:
        pass
    return datos


def responde(url, timeout=5):
    try:
        req = urllib.request.Request(url, method="GET", headers={"User-Agent": "WAWA-OS"})
        with urllib.request.urlopen(req, timeout=timeout):
            return True
    except urllib.error.HTTPError:
        return True  # el servidor existe aunque responda con error
    except Exception:
        return False


def abrir_ventana(url):
    for nav in ("chromium", "chromium-browser"):
        if shutil.which(nav):
            subprocess.Popen([nav, f"--app={url}", "--no-first-run", "--password-store=basic"],
                             start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
    subprocess.Popen(["xdg-open", url], start_new_session=True)
    return True


def esperar_local(url_salud, segundos=120):
    """Muestra una ventanita 'Preparando...' mientras carga el modelo."""
    win = Gtk.Window(title="EDUCAT IA")
    win.set_position(Gtk.WindowPosition.CENTER)
    win.set_default_size(420, 300)
    wc.clases(win, "wawa-fondo")
    caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
    caja.set_border_width(24)
    caja.pack_start(wc.imagen("w-pro.png", ancho=150), False, False, 0)
    caja.pack_start(wc.etiqueta("Preparando EDUCAT IA…", "h2", xalign=0.5), False, False, 0)
    caja.pack_start(wc.etiqueta("La primera vez tarda un poquito.", "sub", xalign=0.5), False, False, 0)
    spinner = Gtk.Spinner()
    spinner.start()
    caja.pack_start(spinner, False, False, 0)
    win.add(caja)
    win.show_all()

    resultado = {"ok": False}
    inicio = time.time()

    def revisar():
        if responde(url_salud, timeout=2):
            resultado["ok"] = True
            Gtk.main_quit()
            return False
        if time.time() - inicio > segundos:
            Gtk.main_quit()
            return False
        return True

    win.connect("destroy", lambda *_: Gtk.main_quit())
    GLib.timeout_add(1000, revisar)
    Gtk.main()
    win.destroy()
    return resultado["ok"]


def main():
    wc.aplicar_css()
    env = leer_env()
    modo = env.get("IA_MODO", "auto").lower()
    url = env.get("IA_URL", "").strip()
    puerto = env.get("IA_PUERTO", "8080")
    local = f"http://127.0.0.1:{puerto}"
    modelo = env.get("IA_MODELO", "/opt/wawa/ia/modelos/modelo.gguf")
    args = sys.argv[1:]
    pestana = args[args.index("--pestana") + 1] if "--pestana" in args and args.index("--pestana") + 1 < len(args) else "chat"
    if "--local" in args:
        modo = "local"

    if modo == "auto":
        if url and responde(url):
            modo = "en-linea"
        elif wc.ram_gb() >= RAM_MINIMA_LOCAL and os.path.exists(modelo):
            modo = "local"
        else:
            modo = "en-linea"   # muestra el aviso de conectarse

    if modo == "en-linea":
        if not url:
            wc.aviso(None, "EDUCAT IA todavía no está configurada",
                     "El equipo WAWA debe escribir la dirección del servidor en "
                     "/etc/wawa/educat-ia.env (IA_URL).")
            return 1
        if not responde(url):
            wc.aviso(None, "Sin conexión a internet",
                     "Este equipo usa EDUCAT IA por internet. Conéctate a una red "
                     "Wi-Fi e inténtalo otra vez. Mientras tanto, la Biblioteca "
                     "funciona sin internet.")
            return 1
        abrir_ventana(url)
        return 0

    # modo local: EDUCAT IA sin conexión
    if not os.path.exists(modelo):
        wc.aviso(None, "EDUCAT IA local no está instalada",
                 "Este equipo no tiene el modelo de IA. Pide ayuda al equipo WAWA.")
        return 1
    # El modelo empieza a cargar mientras se abre la ventana (no se espera aquí).
    if not responde(local + "/health", timeout=1):
        subprocess.Popen(["systemctl", "start", "--no-ask-password", "educat-ia.service"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    if not servidor_local():
        wc.aviso(None, "EDUCAT IA no pudo iniciar",
                 "Pide ayuda al equipo WAWA (comando: wawa-estado).")
        return 1
    abrir_ventana(f"{EDUCAT_LOCAL}/?pestana={pestana}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
