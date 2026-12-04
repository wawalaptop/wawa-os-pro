"""Estilo y utilidades comunes de WAWA OS Pro: menú, Centro de control, Software WAWA,
Ajustes, apagado y Bienvenida. Colores de las maquetas v5, en tema oscuro y claro."""
import json
import os
import shutil
import subprocess
import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk  # noqa: E402

try:  # paneles flotantes anclados a un borde (Wayland); si no está, ventana normal
    gi.require_version("GtkLayerShell", "0.1")
    from gi.repository import GtkLayerShell  # noqa: E402
except (ValueError, ImportError):
    GtkLayerShell = None

APP = os.path.dirname(os.path.abspath(__file__))
W_LOGO = os.path.join(APP, "assets", "w-pro.png")
CFG = os.path.join(os.path.expanduser("~"), ".config", "wawa")
MAG, MAG_OSC, VER, VER_OSC, MORADO = "#E7287B", "#CE1073", "#89BB60", "#4F7A2C", "#2B1E5E"

PALETA = {
    "claro": dict(fondo="#FAF7F3", tarjeta="#FFFFFF", baldosa="#F1ECE5", pista="#EDE6DC", texto="#2E2A27",
                  gris="#7A7068", linea="rgba(46,42,39,0.10)", sel="rgba(231,40,123,0.12)", sel_txt="#B3125E",
                  campo="#FFFFFF", banner="#2E2A27", ok_fondo="rgba(137,187,96,0.22)", ok_txt="#3E6322",
                  pie="#F1ECE5", aviso_fondo="rgba(252,189,29,0.22)", aviso_txt="#7A5300"),
    "oscuro": dict(fondo="#1E1B1A", tarjeta="#2A2625", baldosa="#34302E", pista="#3A3532", texto="#F4EEE6",
                   gris="#B5ACA0", linea="rgba(255,255,255,0.08)", sel="rgba(231,40,123,0.20)", sel_txt="#FFFFFF",
                   campo="#2A2625", banner="#121010", ok_fondo="rgba(137,187,96,0.20)", ok_txt="#B9DE96",
                   pie="#151312", aviso_fondo="rgba(252,189,29,0.14)", aviso_txt="#FFD978"),
}


def tema_actual():
    try:
        with open(os.path.join(CFG, "apariencia.json"), encoding="utf-8") as f:
            return json.load(f).get("tema", "oscuro")
    except Exception:
        try:
            return open("/etc/wawa/tema").read().strip() or "oscuro"
        except OSError:
            return "oscuro"


def _css():
    p = PALETA["claro" if tema_actual() == "claro" else "oscuro"]
    return """
.wp {{ background-color: {fondo}; color: {texto}; font-family: "Arimo", "Liberation Sans", sans-serif; }}
.wp label {{ color: {texto}; }}
window.wp.flotante {{ border-radius: 18px; border: 1px solid {linea}; }}
window.wp.flotante .pie {{ border-radius: 0 0 17px 17px; }}
.wp label.suave, .wp .suave {{ color: {gris}; }}
.wp .titulo {{ font-family: "URW Gothic", "Questrial", sans-serif; font-size: 22px; }}
.wp .titulo-grande {{ font-family: "URW Gothic", "Questrial", sans-serif; font-size: 28px; }}
.wp .negrita {{ font-weight: bold; }}
.wp .chico {{ font-size: 11px; }}
.wp .seccion {{ font-size: 11px; color: {gris}; letter-spacing: 1px; }}
.wp .tarjeta {{ background-color: {tarjeta}; border-radius: 14px; padding: 14px; border: 1px solid {linea}; }}
.wp .tarjeta-app {{ background-color: {tarjeta}; border-radius: 14px; padding: 14px; border: 1px solid {linea}; }}
.wp .tarjeta-app.elegida {{ border: 2px solid {mag}; }}
.wp button {{ background-image: none; background-color: {baldosa}; color: {texto}; border: 1px solid transparent;
  border-radius: 10px; padding: 8px 14px; box-shadow: none; text-shadow: none; }}
.wp button label {{ color: {texto}; }}
.wp button:hover {{ border-color: {mag}; }}
.wp button.primario {{ background-color: {mag}; }}
.wp button.primario label, .wp button.primario image {{ color: #FFFFFF; font-weight: bold; }}
.wp button.primario:hover {{ background-color: {mag_osc}; border-color: {mag_osc}; }}
.wp button.secundario {{ background-color: transparent; border: 1px solid {linea}; }}
.wp button.plano {{ background-color: transparent; }}
.wp button.plano:hover {{ background-color: {baldosa}; border-color: transparent; }}
.wp button.pildora {{ background-color: {mag}; border-radius: 8px; padding: 4px 12px; }}
.wp button.pildora label {{ color: #FFFFFF; font-weight: bold; font-size: 12px; }}
.wp .ok {{ background-color: {ok_fondo}; border-radius: 8px; padding: 4px 12px; }}
.wp .ok label, .wp label.ok {{ color: {ok_txt}; font-weight: bold; font-size: 12px; }}
.wp button.baldosa {{ background-color: {baldosa}; border-radius: 14px; padding: 12px 14px; }}
.wp button.baldosa.on-mag {{ background-color: {mag}; }}
.wp button.baldosa.on-ver {{ background-color: {ver_osc}; }}
.wp button.baldosa.on-mor {{ background-color: {morado}; }}
.wp button.baldosa.on-mag label, .wp button.baldosa.on-ver label, .wp button.baldosa.on-mor label,
.wp button.baldosa.on-mag image, .wp button.baldosa.on-ver image, .wp button.baldosa.on-mor image {{ color: #FFFFFF; }}
.wp button.baldosa:disabled {{ opacity: 0.55; }}
.wp button.chip {{ background-color: transparent; border: 1px solid {linea}; border-radius: 16px; padding: 4px 14px; }}
.wp button.chip.activo {{ background-color: {texto}; }}
.wp button.chip.activo label {{ color: {fondo}; }}
.wp entry {{ background-color: {campo}; color: {texto}; border: 1px solid {linea}; border-radius: 10px; padding: 8px 12px; }}
.wp entry.busqueda {{ border-radius: 21px; padding: 8px 16px; }}
.wp entry:focus {{ border-color: {mag}; }}
.wp .aviso {{ background-color: rgba(231,40,123,0.10); border-radius: 12px; padding: 12px; }}
.wp .tarjeta.aviso {{ background-color: {aviso_fondo}; border: 1px solid rgba(252,189,29,0.55); }}
.wp .tarjeta.aviso label.suave {{ color: {aviso_txt}; }}
.wp .banner {{ background-color: {banner}; border-radius: 14px; padding: 18px 20px; }}
.wp .banner label {{ color: #F4EEE6; }}
.wp .lateral {{ background-color: {lateral}; border-right: 1px solid {linea}; }}
.wp .lateral button {{ background-color: transparent; border-radius: 9px; padding: 9px 12px; }}
.wp .lateral button.activo {{ background-color: {sel}; }}
.wp .lateral button.activo label {{ color: {sel_txt}; font-weight: bold; }}
.wp .pie {{ background-color: {pie}; }}
.wp button.fila-lat {{ background-color: transparent; border-radius: 9px; padding: 9px 14px; }}
.wp button.fila-lat:hover {{ background-color: {baldosa}; border-color: transparent; }}
.wp button.fila-lat.activo {{ background-color: {sel}; }}
.wp button.fila-lat.activo label {{ color: {sel_txt}; font-weight: bold; }}
.wp button.fondo {{ background-color: transparent; padding: 3px; border: 2px solid transparent; border-radius: 10px; }}
.wp button.fondo.elegido {{ border-color: {mag}; }}
.wp scale trough {{ background-color: {pista}; min-height: 8px; border-radius: 4px; border: none; }}
.wp scale highlight {{ background-color: {mag}; border-radius: 4px; border: none; }}
.wp scale slider {{ background-color: #FFFFFF; min-width: 18px; min-height: 18px; border-radius: 9px; border: none;
  box-shadow: 0 1px 4px rgba(0,0,0,0.3); }}
.wp switch {{ background-color: {pista}; border: none; }}
.wp switch:checked {{ background-color: {mag}; }}
.wp switch slider {{ background-color: #FFFFFF; border: none; }}
.wp progressbar trough {{ background-color: {pista}; }}
.wp progressbar progress {{ background-color: {mag}; }}
.wp .punto {{ min-width: 8px; min-height: 8px; border-radius: 4px; background-color: {pista}; }}
.wp .punto.activo {{ background-color: {mag}; }}
.wp separator {{ background-color: {linea}; }}
.wp scrolledwindow, .wp viewport, .wp list, .wp flowbox, .wp flowboxchild {{ background-color: transparent; }}
.wp .avatar {{ background-color: {ver}; border-radius: 19px; min-width: 38px; min-height: 38px; }}
.wp .avatar label {{ color: #FFFFFF; font-size: 17px; }}
""".format(mag=MAG, mag_osc=MAG_OSC, ver=VER, ver_osc=VER_OSC, morado=MORADO,
           lateral=("#F7F3EE" if tema_actual() == "claro" else "#232020"), **p)


_PROVEEDOR = []


def aplicar_css():
    """Carga (o vuelve a cargar, si cambió el tema) los estilos WAWA."""
    pantalla = Gdk.Screen.get_default()
    for viejo in _PROVEEDOR:
        Gtk.StyleContext.remove_provider_for_screen(pantalla, viejo)
    _PROVEEDOR.clear()
    prov = Gtk.CssProvider()
    prov.load_from_data(_css().encode())
    Gtk.StyleContext.add_provider_for_screen(pantalla, prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
    _PROVEEDOR.append(prov)


def clases(w, *nombres):
    ctx = w.get_style_context()
    for n in nombres:
        if n:
            ctx.add_class(n)
    return w


def quitar_clase(w, nombre):
    w.get_style_context().remove_class(nombre)


def etiqueta(texto, *cls, xalign=0.0, wrap=True, max_chars=None):
    lb = Gtk.Label(label=texto, xalign=xalign)
    lb.set_line_wrap(wrap)
    if max_chars:
        lb.set_max_width_chars(max_chars)
    return clases(lb, *cls)


def boton(texto, *cls, icono=None, tam_icono=Gtk.IconSize.BUTTON):
    b = Gtk.Button()
    caja = Gtk.Box(spacing=8)
    if icono:
        caja.pack_start(Gtk.Image.new_from_icon_name(icono, tam_icono), False, False, 0)
    if texto:
        caja.pack_start(Gtk.Label(label=texto), False, False, 0)
    caja.set_halign(Gtk.Align.CENTER)
    b.add(caja)
    return clases(b, *cls)


def logo(alto=72):
    try:
        pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(W_LOGO, -1, alto, True)
        return Gtk.Image.new_from_pixbuf(pb)
    except Exception:
        return Gtk.Image.new_from_icon_name("start-here", Gtk.IconSize.DIALOG)


def icono_app(nombre, tam=48):
    if nombre and nombre.startswith("/") and os.path.exists(nombre):
        try:
            return Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(nombre, tam, tam, True))
        except Exception:
            pass
    img = Gtk.Image.new_from_icon_name(nombre or "application-x-executable", Gtk.IconSize.DIALOG)
    img.set_pixel_size(tam)
    return img


def correr(*cmd, timeout=15, entrada=None):
    """Ejecuta y devuelve (código, salida). Nunca lanza excepción."""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, input=entrada)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        return 1, str(e)


def lanzar(*cmd):
    if shutil.which(cmd[0]) or os.path.exists(cmd[0]):
        subprocess.Popen(cmd, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    return False


def en_segundo_plano(funcion, al_terminar, *args):
    """Corre funcion(*args) en un hilo y entrega el resultado a al_terminar en el hilo de GTK."""
    import threading

    def trabajo():
        try:
            res = funcion(*args)
        except Exception as e:
            res = e
        GLib.idle_add(al_terminar, res)

    threading.Thread(target=trabajo, daemon=True).start()


def ventana(titulo, ancho, alto, icono="start-here"):
    # identificador de la ventana = su .desktop (wawa-ajustes, wawa-software…): la barra muestra su ícono
    nombre = os.path.splitext(os.path.basename(sys.argv[0] or ""))[0].replace("_", "-")
    if nombre.startswith("wawa-"):
        GLib.set_prgname(nombre[:-4] if nombre.endswith("-pro") else nombre)
    win = Gtk.Window(title=titulo)
    win.set_default_size(ancho, alto)
    win.set_position(Gtk.WindowPosition.CENTER)
    win.set_icon_name(icono)
    clases(win, "wp")
    return win


def panel_flotante(win, izquierda=False, derecha=False, abajo=True, arriba=False, margen=10):
    """Ancla la ventana a los bordes (como el menú y el Centro de control de las maquetas).
    Devuelve True si se pudo; si no, queda como ventana normal centrada."""
    if GtkLayerShell is None or not hasattr(GtkLayerShell, "is_supported") or not GtkLayerShell.is_supported():
        return False
    # esquinas redondeadas: la ventana usa un fondo con transparencia
    pantalla = win.get_screen()
    visual = pantalla.get_rgba_visual()
    if visual is not None:
        win.set_visual(visual)
        clases(win, "flotante")
    GtkLayerShell.init_for_window(win)
    GtkLayerShell.set_layer(win, GtkLayerShell.Layer.TOP)
    for borde, activo in ((GtkLayerShell.Edge.LEFT, izquierda), (GtkLayerShell.Edge.RIGHT, derecha),
                          (GtkLayerShell.Edge.BOTTOM, abajo), (GtkLayerShell.Edge.TOP, arriba)):
        GtkLayerShell.set_anchor(win, borde, activo)
        GtkLayerShell.set_margin(win, borde, margen)
    if hasattr(GtkLayerShell, "set_keyboard_mode"):
        GtkLayerShell.set_keyboard_mode(win, GtkLayerShell.KeyboardMode.ON_DEMAND)
    else:
        GtkLayerShell.set_keyboard_interactivity(win, True)
    return True


def cerrar_al_salir(win, guardia=None, cerrar=None):
    """Escape cierra; también al perder el foco (comportamiento de panel), salvo que
    guardia() diga que hay un diálogo propio abierto. cerrar() reemplaza a destroy
    (los paneles residentes se ocultan en lugar de cerrarse)."""
    accion = cerrar or win.destroy
    win.connect("key-press-event", lambda w, e: (accion(), True)[1] if e.keyval == Gdk.KEY_Escape else False)

    def perder(w, _e):
        if guardia and guardia():
            return False
        GLib.timeout_add(200, lambda: (accion() if w.get_visible() and not w.is_active() else None, False)[1])
        return False

    win.connect("focus-out-event", perder)


def residente(nombre, alternar, mostrar):
    """El panel queda cargado en memoria y se abre al instante: guarda su número de proceso en
    $XDG_RUNTIME_DIR/wawa-NOMBRE.pid; la señal USR1 lo abre o lo cierra y USR2 lo abre.
    Lo usan wawa-menu, wawa-control y wawa-residentes."""
    import signal
    carpeta = os.environ.get("XDG_RUNTIME_DIR") or "/tmp"
    ruta = os.path.join(carpeta, f"wawa-{nombre}.pid")
    with open(ruta, "w") as f:
        f.write(str(os.getpid()))
    # la ventana se abre fuera del manejador de la señal (dentro de él, Wayland se queda esperando)
    diferir = lambda f: (GLib.idle_add(lambda: (f(), False)[1]), True)[1]  # noqa: E731
    GLib.unix_signal_add(GLib.PRIORITY_HIGH, signal.SIGUSR1, lambda: diferir(alternar))
    GLib.unix_signal_add(GLib.PRIORITY_HIGH, signal.SIGUSR2, lambda: diferir(mostrar))

    def borrar():
        try:
            if open(ruta).read().strip() == str(os.getpid()):
                os.remove(ruta)
        except OSError:
            pass

    def salir():
        # sale de inmediato (el panel no guarda nada): así se recarga al cambiar de tema
        borrar()
        os._exit(0)
    GLib.unix_signal_add(GLib.PRIORITY_HIGH, signal.SIGTERM, lambda: (salir(), False)[1])
    import atexit
    atexit.register(borrar)

