#!/usr/bin/env python3
"""WAWA Apariencia (WAWA OS Pro): tema oscuro/claro y fondo de escritorio.

Uso:
  wawa_apariencia.py               abre la ventana
  wawa_apariencia.py --inicio      al iniciar sesión: la primera vez aplica el tema y el
                                   fondo por defecto (/etc/wawa/tema y /etc/wawa/fondo)
  wawa_apariencia.py --tema oscuro|claro
  wawa_apariencia.py --fondo /ruta/imagen.jpg
"""
import configparser
import json
import os
import shutil
import subprocess
import sys
import time

APP = os.path.dirname(os.path.abspath(__file__))
FONDOS = "/usr/share/wawa/fondos"
CFG = os.path.join(os.path.expanduser("~"), ".config")
ESTADO = os.path.join(CFG, "wawa", "apariencia.json")
TEMAS = {"oscuro": "WAWA-Pro-Oscuro", "claro": "WAWA-Pro-Claro"}
VERSION_TEMA = 2          # al subir este número, el tema se vuelve a aplicar una vez al entrar
ACENTOS = "/usr/share/wawa/gtk/pro-acentos.css"


# ------------------------------------------------------------------ utilidades
def leer(ruta, defecto=""):
    try:
        with open(ruta, encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return defecto


def correr(*cmd):
    try:
        return subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              timeout=15).returncode == 0
    except Exception:
        return False


def estado():
    try:
        with open(ESTADO, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def guardar_estado(**cambios):
    e = estado()
    e.update(cambios)
    os.makedirs(os.path.dirname(ESTADO), exist_ok=True)
    with open(ESTADO, "w", encoding="utf-8") as f:
        json.dump(e, f, ensure_ascii=False, indent=1)


def tema_defecto():
    t = leer("/etc/wawa/tema", "oscuro")
    return t if t in TEMAS else "oscuro"


def fondo_defecto():
    f = leer("/etc/wawa/fondo", os.path.join(FONDOS, "01-cordillera-noche.jpg"))
    return f if os.path.exists(f) else os.path.join(FONDOS, "01-cordillera-noche.jpg")


def poner_ini(ruta, valores):
    cp = configparser.RawConfigParser(strict=False, interpolation=None)
    cp.optionxform = str
    try:
        cp.read(ruta, encoding="utf-8")
    except Exception:
        pass
    if not cp.has_section("Settings"):
        cp.add_section("Settings")
    for k, v in valores.items():
        cp.set("Settings", k, v)
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "w", encoding="utf-8") as f:
        cp.write(f, space_around_delimiters=False)


# ------------------------------------------------------------------ aplicar
def aplicar_tema(tema, reiniciar_barra=True, reabrir=""):
    nombre = TEMAS[tema]
    oscuro = tema == "oscuro"
    if shutil.which("gsettings"):
        i = "org.gnome.desktop.interface"
        correr("gsettings", "set", i, "gtk-theme", nombre)
        correr("gsettings", "set", i, "icon-theme", nombre)
        correr("gsettings", "set", i, "color-scheme", "prefer-dark" if oscuro else "default")
    for v in ("gtk-3.0", "gtk-4.0"):
        poner_ini(os.path.join(CFG, v, "settings.ini"), {
            "gtk-theme-name": nombre, "gtk-icon-theme-name": nombre,
            "gtk-application-prefer-dark-theme": "true" if oscuro else "false"})
    # acentos WAWA en la hoja de estilo del usuario: valen sobre cualquier tema
    if os.path.exists(ACENTOS):
        for v in ("gtk-3.0", "gtk-4.0"):
            os.makedirs(os.path.join(CFG, v), exist_ok=True)
            shutil.copyfile(ACENTOS, os.path.join(CFG, v, "gtk.css"))
    # sesión de Raspberry Pi (algunos programas leen el tema de aquí)
    dc = os.path.join(CFG, "lxsession", "LXDE-pi", "desktop.conf")
    try:
        cp = configparser.RawConfigParser(strict=False, interpolation=None)
        cp.optionxform = str
        cp.read(dc, encoding="utf-8")
        if not cp.has_section("GTK"):
            cp.add_section("GTK")
        cp.set("GTK", "sNet/ThemeName", nombre)
        cp.set("GTK", "sNet/IconThemeName", nombre)
        os.makedirs(os.path.dirname(dc), exist_ok=True)
        with open(dc, "w", encoding="utf-8") as f:
            cp.write(f, space_around_delimiters=False)
    except Exception:
        pass
    xs = os.path.join(CFG, "xsettingsd", "xsettingsd.conf")
    os.makedirs(os.path.dirname(xs), exist_ok=True)
    with open(xs, "w", encoding="utf-8") as f:
        f.write(f'Net/ThemeName "{nombre}"\nNet/IconThemeName "{nombre}"\n')
    correr("pkill", "-HUP", "-x", "xsettingsd")
    # ventanas (labwc): el themerc del tema va como override, así gana siempre
    themerc = f"/usr/share/themes/{nombre}/labwc/themerc"
    rc = os.path.join(CFG, "labwc", "rc.xml")
    if os.path.exists(themerc):
        os.makedirs(os.path.join(CFG, "labwc"), exist_ok=True)
        shutil.copyfile(themerc, os.path.join(CFG, "labwc", "themerc-override"))
    if os.path.exists(rc):
        correr(sys.executable, os.path.join(APP, "poner_tema_labwc.py"), nombre, rc)
    if shutil.which("labwc"):
        correr("labwc", "--reconfigure")
    guardar_estado(tema=tema, v=VERSION_TEMA)
    if reiniciar_barra:
        if os.path.exists("/usr/local/bin/wawa-barra"):
            # Barra WAWA: se recarga sin cerrarse; la clásica se reinicia sola
            correr("/usr/local/bin/wawa-barra", "recargar")
        elif correr("pgrep", "-x", "lwrespawn"):
            correr("pkill", "-x", "wf-panel-pi")
    # el Menú WAWA y el Centro de control (cargados en memoria) se recargan con los colores nuevos
    if os.path.exists("/usr/local/bin/wawa-residentes"):
        subprocess.Popen(["/usr/local/bin/wawa-residentes", "reiniciar"] + ([reabrir] if reabrir else []),
                         start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True


def aplicar_fondo(ruta, intentos=1):
    if not shutil.which("pcmanfm") or not os.path.exists(ruta):
        return False
    for i in range(intentos):
        if correr("pcmanfm", f"--set-wallpaper={ruta}", "--wallpaper-mode=crop"):
            guardar_estado(fondo=ruta)
            return True
        time.sleep(3)   # al iniciar sesión el escritorio tarda unos segundos
    return False


def inicio():
    e = estado()
    tema = e.get("tema", tema_defecto())
    if e.get("auto_tema"):          # "Oscuro de noche, claro de día"
        tema = "claro" if 7 <= time.localtime().tm_hour < 18 else "oscuro"
    if "tema" not in e or e.get("v") != VERSION_TEMA or tema != e.get("tema"):
        aplicar_tema(tema, reiniciar_barra=True)
    if e.get("cambiar_dia") and os.path.isdir(FONDOS):   # "Cambiar cada día"
        lista = sorted(f for f in os.listdir(FONDOS) if f.lower().endswith((".jpg", ".jpeg", ".png")))
        if lista:
            aplicar_fondo(os.path.join(FONDOS, lista[time.localtime().tm_yday % len(lista)]), intentos=8)
    elif "fondo" not in e:
        aplicar_fondo(fondo_defecto(), intentos=8)
    # recorrido de bienvenida (solo la primera vez)
    bienvenida = os.path.join(APP, "wawa_bienvenida.py")
    if os.path.exists(bienvenida):
        subprocess.Popen([sys.executable, bienvenida, "--inicio"], start_new_session=True)
    return 0


# ------------------------------------------------------------------ ventana
def nombre_bonito(archivo):
    base = os.path.splitext(archivo)[0]
    partes = base.split("-")
    if partes and partes[0].isdigit():
        partes = partes[1:]
    t = " ".join(partes)
    for a, b in (("via lactea", "vía láctea"), ("topografico", "topográfico"), (" dia", " día"), ("grafito w", "grafito W")):
        t = t.replace(a, b)
    return t[:1].upper() + t[1:]


def ventana():
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import GdkPixbuf, GLib, Gtk

    e = estado()
    actual_tema = e.get("tema", tema_defecto())
    actual_fondo = e.get("fondo", fondo_defecto())

    win = Gtk.Window(title="WAWA Apariencia")
    win.set_default_size(860, 640)
    win.set_position(Gtk.WindowPosition.CENTER)
    win.set_icon_name("preferences-desktop-theme")
    win.connect("destroy", Gtk.main_quit)

    caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
    caja.set_border_width(22)

    def titulo(texto, sub=None):
        lb = Gtk.Label(xalign=0)
        lb.set_markup(f"<span size='x-large' weight='bold'>{texto}</span>")
        caja.pack_start(lb, False, False, 0)
        if sub:
            s = Gtk.Label(label=sub, xalign=0)
            s.get_style_context().add_class("dim-label")
            caja.pack_start(s, False, False, 0)

    titulo("Tema", "Oscuro es el recomendado: más sobrio y cansa menos la vista.")
    fila = Gtk.Box(spacing=10)
    b_oscuro = Gtk.RadioButton.new_with_label(None, "Oscuro")
    b_claro = Gtk.RadioButton.new_with_label_from_widget(b_oscuro, "Claro")
    (b_oscuro if actual_tema == "oscuro" else b_claro).set_active(True)
    for b in (b_oscuro, b_claro):
        b.set_mode(False)            # se ven como botones de alternar
        b.set_size_request(150, 44)
        fila.pack_start(b, False, False, 0)
    caja.pack_start(fila, False, False, 0)

    aviso = Gtk.Label(xalign=0)
    aviso.get_style_context().add_class("dim-label")

    def cambiar_tema(boton, tema):
        if boton.get_active():
            aplicar_tema(tema)
            aviso.set_text("Listo. Si alguna ventana abierta no cambió, ciérrala y ábrela de nuevo.")

    b_oscuro.connect("toggled", cambiar_tema, "oscuro")
    b_claro.connect("toggled", cambiar_tema, "claro")

    caja.pack_start(Gtk.Separator(), False, False, 6)
    titulo("Fondo de escritorio", "Haz clic en una imagen para usarla.")

    flow = Gtk.FlowBox()
    flow.set_selection_mode(Gtk.SelectionMode.SINGLE)
    flow.set_max_children_per_line(4)
    flow.set_min_children_per_line(2)
    flow.set_column_spacing(12)
    flow.set_row_spacing(12)
    flow.set_homogeneous(True)
    scroll = Gtk.ScrolledWindow()
    scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    scroll.add(flow)
    caja.pack_start(scroll, True, True, 0)

    try:
        archivos = sorted(f for f in os.listdir(FONDOS)
                          if f.lower().endswith((".jpg", ".jpeg", ".png")))
    except OSError:
        archivos = []
    rutas = {}
    pendientes = []
    for f in archivos:
        ruta = os.path.join(FONDOS, f)
        celda = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        img = Gtk.Image()
        img.set_size_request(184, 104)
        celda.pack_start(img, False, False, 0)
        celda.pack_start(Gtk.Label(label=nombre_bonito(f)), False, False, 0)
        hijo = Gtk.FlowBoxChild()
        hijo.add(celda)
        flow.add(hijo)
        rutas[hijo] = ruta
        pendientes.append((img, ruta))
        if ruta == actual_fondo:
            flow.select_child(hijo)

    # miniaturas de a una, para que la ventana abra al instante
    def cargar_miniatura():
        if not pendientes:
            return False
        img, ruta = pendientes.pop(0)
        try:
            pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(ruta, 184, 104, False)
            img.set_from_pixbuf(pb)
        except Exception:
            pass
        return True

    GLib.idle_add(cargar_miniatura)

    def elegir(_flow, hijo):
        ruta = rutas.get(hijo)
        if ruta:
            if aplicar_fondo(ruta):
                aviso.set_text("Fondo aplicado.")
            else:
                aviso.set_text("No se pudo cambiar el fondo (¿el escritorio está activo?).")

    flow.connect("child-activated", elegir)

    pie = Gtk.Box(spacing=10)
    pie.pack_start(aviso, True, True, 0)
    cerrar = Gtk.Button(label="Cerrar")
    cerrar.connect("clicked", lambda *_: win.destroy())
    pie.pack_end(cerrar, False, False, 0)
    caja.pack_start(pie, False, False, 0)

    win.add(caja)
    win.show_all()
    Gtk.main()
    return 0


def main(args):
    if "--inicio" in args:
        return inicio()
    if "--tema" in args:
        i = args.index("--tema")
        tema = args[i + 1] if i + 1 < len(args) else ""
        if tema not in TEMAS:
            print("Uso: --tema oscuro|claro")
            return 2
        reabrir = args[args.index("--reabrir") + 1] if "--reabrir" in args and args.index("--reabrir") + 1 < len(args) else ""
        aplicar_tema(tema, reabrir=reabrir)
        return 0
    if "--fondo" in args:
        i = args.index("--fondo")
        ruta = args[i + 1] if i + 1 < len(args) else ""
        return 0 if aplicar_fondo(ruta) else 1
    # la ventana de fondos ahora es Ajustes › Fondo de escritorio
    ajustes = os.path.join(APP, "wawa_ajustes.py")
    if os.path.exists(ajustes):
        os.execv(sys.executable, [sys.executable, ajustes, "--fondo"])
    return ventana()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
