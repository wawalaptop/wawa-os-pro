"""Utilidades compartidas del inicio WAWA, el Wawabot y EDUCAT IA."""
import json
import os
import shutil
import socket
import subprocess
import unicodedata

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, Gtk  # noqa: E402

APP_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(APP_DIR, "assets")
ICONOS = os.path.join(ASSETS, "iconos")
ETC = os.environ.get("WAWA_ETC", "/etc/wawa")
SHARE = os.environ.get("WAWA_SHARE", "/usr/share/wawa")
CONFIG_USUARIO = os.path.join(os.path.expanduser("~"), ".config", "wawa")

# Colores del manual de marca
MAGENTA = "#E7287B"
MAGENTA_OSCURO = "#CE1073"
VERDE = "#89BB60"
VERDE_OSCURO = "#4F7A2C"
AMARILLO = "#FCBD1D"
TEXTO = "#2E2A27"

COLORES = {
    # nombre: (fondo del ícono, trazo del ícono)
    "verde": ("#EAF3E1", VERDE_OSCURO),
    "magenta": ("#FDE3EE", MAGENTA_OSCURO),
    "amarillo": ("#FFF2CC", "#8A5A00"),
    "destacado": ("#FFFFFF", MAGENTA_OSCURO),
}

CSS = """
.wawa-fondo { background-color: #FFFDF7; color: #2E2A27; }
.wawa-fondo label { font-family: "Century Gothic", "URW Gothic", sans-serif; }
.titulo, .titulo-grande, .h1, .h2, .boton { font-family: Arial, "Liberation Sans", sans-serif; font-weight: bold; }
.h1 { font-size: 38px; }
.h2 { font-size: 30px; }
.sub { font-size: 18px; color: #5C524B; }
.titulo { font-size: 21px; }
.titulo-grande { font-size: 30px; }
.desc { font-size: 14px; color: #5C524B; }
.texto { font-size: 20px; }
.consejo { font-size: 16px; color: #4F7A2C; }

button.tarjeta {
  background-image: none; background-color: #FFFFFF; box-shadow: none;
  border: 3px solid #EFEAE0; border-radius: 24px; padding: 16px;
}
button.tarjeta:hover { border-color: #E7287B; }
button.tarjeta.destacado { background-color: #CE1073; border-color: #CE1073; }
button.tarjeta.destacado:hover { border-color: #2E2A27; }
button.tarjeta.destacado label { color: #FFFFFF; }
button.tarjeta.punteada { background-color: #FFF7E0; border-style: dashed; border-color: #D9C9A8; }

.icono-fondo { border-radius: 16px; padding: 12px; }
.icono-verde { background-color: #EAF3E1; }
.icono-magenta { background-color: #FDE3EE; }
.icono-amarillo { background-color: #FFF2CC; }
.icono-destacado { background-color: #FFFFFF; }

.pastilla { background-color: #F3F1EC; border-radius: 999px; padding: 8px 14px; font-size: 15px; }
.etiqueta { background-color: #F3F1EC; border-radius: 999px; padding: 4px 10px; font-size: 13px; color: #5C524B; }

.burbuja { background-color: #FFFFFF; border: 3px solid #2E2A27; border-radius: 20px; padding: 12px 16px; }
.burbuja label { font-size: 17px; }

button.boton { background-image: none; box-shadow: none; border-radius: 999px; padding: 10px 22px; font-size: 17px; }
button.primario { background-color: #CE1073; color: #FFFFFF; border: 0; }
button.primario label { color: #FFFFFF; }
button.primario:hover { background-color: #E7287B; }
button.secundario { background-color: #FFFFFF; color: #2E2A27; border: 3px solid #EFEAE0; }
button.verde { background-color: #EAF3E1; color: #2F4A1A; border: 0; }
button.oscuro { background-color: #2E2A27; color: #FFFFFF; border: 0; }
button.oscuro label { color: #FFFFFF; }

.tarjeta-blanca { background-color: #FFFFFF; border: 2px solid #EFEAE0; border-radius: 24px; }
.punto { background-color: #E3DDD2; border-radius: 999px; min-width: 12px; min-height: 12px; }
.punto.hecho { background-color: #89BB60; }
.punto.actual { background-color: #CE1073; min-width: 32px; }

expander { padding: 6px 4px; }
expander title label { font-family: Arial, "Liberation Sans", sans-serif; font-weight: bold; font-size: 18px; }
.respuesta { font-size: 17px; color: #3F3833; padding: 4px 6px 8px 26px; }
entry.buscador { font-size: 17px; min-height: 44px; border-radius: 16px; }

.transparente { background-color: transparent; }

/* Tarjetas sobre el escritorio */
window.escritorio, window.escritorio > box { background-color: transparent; }
window.escritorio .h1 { font-size: 34px; color: #2E2A27; }
window.escritorio .sub { font-size: 16px; color: #5C524B; }
window.escritorio button.tarjeta { border: 0; border-radius: 22px; padding: 14px 18px;
  box-shadow: 0 6px 18px rgba(46, 42, 39, 0.12); }
window.escritorio button.tarjeta:hover { box-shadow: 0 0 0 3px #E7287B; }
window.escritorio button.tarjeta.destacado { background-color: #E7287B; }
window.escritorio .titulo { font-size: 19px; }
window.escritorio .titulo-grande { font-size: 26px; }
"""


def aplicar_css():
    prov = Gtk.CssProvider()
    prov.load_from_data(CSS.encode("utf-8"))
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
    )


def asset(nombre):
    return os.path.join(ASSETS, nombre)


def cargar_json(nombre, defecto=None):
    """Busca primero en /etc/wawa (editable por root), luego en /usr/share/wawa."""
    for base in (ETC, SHARE, os.path.join(APP_DIR, "config")):
        ruta = os.path.join(base, nombre)
        if os.path.exists(ruta):
            try:
                with open(ruta, encoding="utf-8") as f:
                    return json.load(f)
            except (OSError, ValueError):
                continue
    return defecto if defecto is not None else {}


def imagen(nombre, ancho=None, alto=None):
    ruta = asset(nombre)
    try:
        pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(ruta, ancho or -1, alto or -1, True)
        return Gtk.Image.new_from_pixbuf(pb)
    except Exception:  # imagen faltante: no romper la interfaz
        return Gtk.Image()


def icono(nombre, color, tam=28):
    """Carga un ícono SVG cambiando su color de trazo."""
    ruta = os.path.join(ICONOS, nombre + ".svg")
    try:
        with open(ruta, encoding="utf-8") as f:
            svg = f.read().replace("COLOR", color)
        loader = GdkPixbuf.PixbufLoader.new_with_type("svg")
        loader.set_size(tam, tam)
        loader.write(svg.encode("utf-8"))
        loader.close()
        return Gtk.Image.new_from_pixbuf(loader.get_pixbuf())
    except Exception:
        return Gtk.Image.new_from_icon_name("image-missing", Gtk.IconSize.DIALOG)


def etiqueta(texto, clase=None, xalign=0.0, wrap=True, max_chars=None):
    lab = Gtk.Label(label=texto)
    lab.set_xalign(xalign)
    lab.set_line_wrap(wrap)
    if max_chars:
        lab.set_max_width_chars(max_chars)
    if clase:
        for c in clase.split():
            lab.get_style_context().add_class(c)
    return lab


def clases(widget, *nombres):
    ctx = widget.get_style_context()
    for n in nombres:
        ctx.add_class(n)
    return widget


def aviso(parent, titulo, texto):
    dlg = Gtk.MessageDialog(
        transient_for=parent,
        modal=True,
        message_type=Gtk.MessageType.INFO,
        buttons=Gtk.ButtonsType.OK,
        text=titulo,
    )
    dlg.format_secondary_text(texto)
    dlg.run()
    dlg.destroy()


def resolver_comando(alternativas):
    """alternativas: lista de comandos (cada uno, lista de str). Devuelve el primero instalado."""
    if alternativas and isinstance(alternativas[0], str):
        alternativas = [alternativas]
    for cmd in alternativas or []:
        if cmd and shutil.which(cmd[0]):
            return cmd
    return None


def lanzar(alternativas, parent=None, nombre="Esta actividad"):
    cmd = resolver_comando(alternativas)
    if not cmd:
        aviso(parent, f"{nombre} no está instalada",
              "Pide al equipo WAWA que la instale en esta laptop.")
        return False
    subprocess.Popen(cmd, start_new_session=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True


def hay_internet(timeout=2.0):
    for host in (("1.1.1.1", 53), ("8.8.8.8", 53)):
        try:
            with socket.create_connection(host, timeout=timeout):
                return True
        except OSError:
            continue
    return False


def normalizar(texto):
    t = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def ram_gb():
    try:
        with open("/proc/meminfo", encoding="ascii") as f:
            for linea in f:
                if linea.startswith("MemTotal:"):
                    return int(linea.split()[1]) / (1024 * 1024)
    except OSError:
        pass
    return 0.0
