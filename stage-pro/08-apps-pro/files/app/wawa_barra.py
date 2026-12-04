#!/usr/bin/env python3
"""Barra WAWA (Waybar) de WAWA OS Pro, con respaldo a la barra de Raspberry Pi.

  wawa-barra generar    escribe la configuración y los estilos según el tema y la pantalla
  wawa-barra recargar   la vuelve a generar y la aplica sin cerrar (al cambiar de tema)
  wawa-barra probar     pasa a la Barra WAWA ahora mismo, sin reiniciar
  wawa-barra clasica    vuelve a la barra de Raspberry Pi ahora mismo
  wawa-barra estado     dice qué barra está activa

La barra la arranca /usr/bin/wf-panel-pi (desviado por WAWA OS Pro, ver panel-wawa).
"""
import json
import os
import shutil
import subprocess
import sys
import time

HOME = os.path.expanduser("~")
CFG = os.path.join(HOME, ".config", "wawa")
DIR = os.path.join(CFG, "waybar")           # configuración generada y registros
PREF = os.path.join(CFG, "barra.conf")      # "wawa" o "clasica" (lo lee panel-wawa)
FALLO = os.path.join(CFG, "barra-fallo")
ESTADO = "/usr/local/bin/wawa-barra-estado"
W_LOGO = "/opt/wawa/app/assets/w-pro.png"

# accesos fijos: nombres posibles del .desktop (el primero que exista)
ACCESOS = [["pcmanfm"], ["chromium", "chromium-browser"], ["lxterminal"], ["educat-ia"],
           ["code", "com.visualstudio.code", "visual-studio-code", "vscode"],
           ["libreoffice-writer"], ["org.thonny.Thonny", "thonny", "Thonny"], ["wawa-software"]]
RESPALDO_ICONO = {"libreoffice-writer": ["libreoffice-writer", "libreoffice-main", "x-office-document"],
                  "educat-ia": ["wawa-educat", "wawa-educat-ia"], "lxterminal": ["lxterminal", "utilities-terminal"]}
CARPETAS_APPS = [os.path.join(HOME, ".local/share/applications"), "/usr/local/share/applications",
                 "/usr/share/applications"]

COLORES = {
    "oscuro": dict(barra="rgba(22, 20, 19, 0.94)", texto="#F4EEE6", gris="#B5ACA0", pildora="rgba(255, 255, 255, 0.08)",
                   hover="rgba(255, 255, 255, 0.12)", linea="rgba(255, 255, 255, 0.09)", tip="#2A2625",
                   noti="#2A2625F5", noti_txt="#F4EEE6", noti_borde="#3A3532"),
    "claro": dict(barra="rgba(250, 247, 243, 0.95)", texto="#2E2A27", gris="#7A7068", pildora="rgba(46, 42, 39, 0.07)",
                  hover="rgba(46, 42, 39, 0.12)", linea="rgba(46, 42, 39, 0.10)", tip="#FFFFFF",
                  noti="#FFFFFFF5", noti_txt="#2E2A27", noti_borde="#E6DED4"),
}


# ------------------------------------------------------------------ preferencias
def tema():
    try:
        with open(os.path.join(CFG, "apariencia.json"), encoding="utf-8") as f:
            return "claro" if json.load(f).get("tema") == "claro" else "oscuro"
    except Exception:
        return "oscuro"


def pref():
    """'wawa' o 'clasica': la del usuario y, si no eligió, la del sistema (/etc/wawa/barra)."""
    for ruta in (PREF, "/etc/wawa/barra"):
        try:
            v = open(ruta).read().strip()
            if v in ("wawa", "clasica"):
                return v
        except OSError:
            pass
    return "wawa"


def guardar_pref(valor):
    os.makedirs(CFG, exist_ok=True)
    with open(PREF, "w") as f:
        f.write(valor + "\n")


# ------------------------------------------------------------------ íconos y pantalla
def _gtk():
    try:
        import gi
        gi.require_version("Gtk", "3.0")
        gi.require_version("Gdk", "3.0")
        from gi.repository import Gdk, Gtk
        return Gtk, Gdk
    except Exception:
        return None, None


def ancho_pantalla(Gdk):
    try:
        d = Gdk.Display.get_default()
        mon = d.get_primary_monitor() or d.get_monitor(0)
        return mon.get_geometry().width
    except Exception:
        return 1920


def tema_iconos(Gtk):
    """El tema de íconos WAWA del tema actual (si está instalado); si no, el del sistema."""
    nombre = "WAWA-Pro-Claro" if tema() == "claro" else "WAWA-Pro-Oscuro"
    if os.path.exists(f"/usr/share/icons/{nombre}/index.theme"):
        t = Gtk.IconTheme.new()
        t.set_custom_theme(nombre)
        return t
    return Gtk.IconTheme.get_default()


def ruta_icono(Gtk, nombres, tam=26, teoria=None):
    if Gtk is None:
        return ""
    teoria = teoria or tema_iconos(Gtk)
    for n in nombres:
        if not n:
            continue
        if n.startswith("/") and os.path.exists(n):
            return n
        info = teoria.lookup_icon(n, tam, 0)
        if info and info.get_filename():
            return info.get_filename()
    return ""


def leer_desktop(ruta):
    datos = {}
    try:
        seccion = None
        for linea in open(ruta, encoding="utf-8", errors="ignore"):
            linea = linea.strip()
            if linea.startswith("["):
                seccion = linea
                continue
            if seccion == "[Desktop Entry]" and "=" in linea:
                k, v = linea.split("=", 1)
                datos.setdefault(k.strip(), v.strip())
    except OSError:
        pass
    return datos


def accesos(Gtk):
    lista = []
    teoria = tema_iconos(Gtk) if Gtk else None
    for opciones in ACCESOS:
        for n in opciones:
            ruta = next((os.path.join(c, n + ".desktop") for c in CARPETAS_APPS
                         if os.path.exists(os.path.join(c, n + ".desktop"))), None)
            if not ruta:
                continue
            d = leer_desktop(ruta)
            nombre = d.get("Name[es]") or d.get("Name") or n
            icono = ruta_icono(Gtk, [d.get("Icon", "")] + RESPALDO_ICONO.get(n, []) + ["application-x-executable"],
                               teoria=teoria)
            lista.append({"id": n, "ruta": ruta, "nombre": nombre, "icono": icono})
            break
    return lista


# ------------------------------------------------------------------ generar
def _comillas(s):
    return "'" + s.replace("'", "'\\''") + "'"


def config(Gtk, Gdk):
    ancho = ancho_pantalla(Gdk)
    pequena = ancho < 1280
    lanzar = "gio launch" if shutil.which("gio") else "gtk-launch"
    izq = ["image#w"]
    mods = {
        "image#w": {"path": W_LOGO, "size": 24, "on-click": "/usr/local/bin/wawa-menu", "tooltip": False},
    }
    for i, a in enumerate(accesos(Gtk)):
        clave = f"image#a{i}"
        izq.append(clave)
        destino = a["ruta"] if lanzar == "gio launch" else a["id"]
        mods[clave] = {"exec": f"printf '%s\\n%s\\n' {_comillas(a['icono'])} {_comillas(a['nombre'])}",
                       "size": 26, "on-click": f"{lanzar} {_comillas(destino)}"}
    izq.append("wlr/taskbar")
    mods["wlr/taskbar"] = {
        "format": "{icon}" if pequena else "{icon} {title:.26}",
        "icon-size": 20, "tooltip-format": "{title}", "on-click": "minimize-raise",
        "on-click-middle": "close", "ignore-list": ["Menú WAWA", "Centro de control"],
    }
    estado = lambda que, intervalo, senal=None, **kw: dict(  # noqa: E731
        {"exec": f"{ESTADO} {que}", "interval": intervalo, "size": 20}, **({"signal": senal} if senal else {}), **kw)
    control = "/usr/local/bin/wawa-control"
    mods.update({
        "tray": {"icon-size": 18, "spacing": 8},
        "image#voltaje": estado("voltaje", 10, on_click=control),
        "image#usb": estado("usb", 5, 11, on_click="/usr/local/bin/wawa-expulsar"),
        "image#actualizaciones": estado("actualizaciones", 900, on_click="/usr/local/bin/wawa-software --actualizar"),
        "image#mic": estado("mic", 4, on_click=control),
        "group/estado": {"orientation": "horizontal",
                         "modules": ["image#mesh", "image#wifi", "image#vol", "image#bat", "custom/bat"]},
        "image#mesh": estado("mesh", 30, on_click=control),
        "image#wifi": estado("wifi", 5, 9, on_click=control),
        "image#vol": estado("vol", 15, 8, on_click=control,
                            on_click_middle="wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle; pkill -RTMIN+8 -x waybar",
                            on_click_right="/usr/local/bin/wawa-control sonido",
                            on_scroll_up="wpctl set-volume -l 1 @DEFAULT_AUDIO_SINK@ 5%+; pkill -RTMIN+8 -x waybar",
                            on_scroll_down="wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-; pkill -RTMIN+8 -x waybar"),
        "image#bat": estado("bat", 30, 10, on_click=control),
        "custom/bat": {"exec": f"{ESTADO} bat-texto", "interval": 30, "signal": 10, "on-click": control,
                       "tooltip": False},
        "custom/reloj": {"exec": f"{ESTADO} reloj", "return-type": "json", "interval": 10,
                         "on-click": "/usr/local/bin/wawa-calendario"},
        "image#campana": estado("campana", 4, 12, on_click=control),
    })
    # Waybar usa guiones (on-click), en Python escribimos on_click
    for m in mods.values():
        for k in list(m):
            if "_" in k:
                m[k.replace("_", "-")] = m.pop(k)
    der = ["tray", "image#voltaje", "image#usb", "image#actualizaciones", "image#mic", "group/estado", "custom/reloj",
           "image#campana"]
    base = {"layer": "top", "position": "bottom", "height": 44, "spacing": 2, "exclusive": True,
            "modules-left": izq, "modules-center": [], "modules-right": der, "reload_style_on_change": False}
    base.update(mods)
    return base, ancho


def estilo(t):
    c = COLORES[t]
    return f"""/* Barra WAWA · tema {t} (lo genera wawa-barra; no editar a mano) */
* {{ font-family: "Liberation Sans", "Arimo", sans-serif; font-size: 13px; min-height: 0; border: none;
     border-radius: 0; box-shadow: none; text-shadow: none; }}
window#waybar {{ background-color: {c['barra']}; color: {c['texto']}; border-top: 1px solid {c['linea']}; }}
tooltip {{ background-color: {c['tip']}; border: 1px solid {c['linea']}; border-radius: 10px; }}
tooltip label {{ color: {c['texto']}; padding: 4px 6px; }}
#image {{ padding: 0 7px; margin: 4px 1px; border-radius: 10px; }}
#image:hover {{ background-color: {c['hover']}; }}
#image.empty {{ padding: 0; margin: 0; min-width: 0; }}
#image.w {{ padding: 0 12px; margin-right: 6px; }}
#image.a0 {{ margin-left: 4px; }}
#taskbar {{ margin-left: 8px; padding-left: 8px; border-left: 1px solid {c['linea']}; }}
#taskbar button {{ padding: 0 12px 0 8px; margin: 4px 2px; border-radius: 9px; color: {c['texto']};
                   background-color: transparent; border-bottom: 3px solid transparent; }}
#taskbar button label {{ color: {c['texto']}; }}
#taskbar button:hover {{ background-color: {c['hover']}; }}
#taskbar button.active {{ background-color: {c['pildora']}; border-bottom: 3px solid #E7287B; }}
#tray {{ padding: 0 8px; }}
#tray menu {{ background-color: {c['tip']}; color: {c['texto']}; }}
#estado {{ background-color: {c['pildora']}; border-radius: 18px; padding: 0 8px; margin: 4px 6px; }}
#estado:hover {{ background-color: rgba(231, 40, 123, 0.18); }}
#estado #image {{ margin: 0; padding: 0 4px; border-radius: 0; background-color: transparent; }}
#estado #image.empty {{ padding: 0; }}
#custom-bat {{ font-weight: bold; padding: 0 4px 0 0; font-size: 12.5px; }}
#custom-reloj {{ padding: 0 10px; margin: 4px 0; border-radius: 10px; color: {c['texto']}; font-size: 12px; }}
#custom-reloj:hover {{ background-color: {c['hover']}; }}
#image.campana {{ margin-right: 6px; }}
"""


def mako(t):
    c = COLORES[t]
    return f"""# Notificaciones WAWA · tema {t} (lo genera wawa-barra)
font=Liberation Sans 11
background-color={c['noti']}
text-color={c['noti_txt']}
border-color={c['noti_borde']}
border-size=1
border-radius=14
padding=12,14
margin=10
width=360
height=180
anchor=bottom-right
layer=overlay
icons=1
max-icon-size=36
default-timeout=7000
max-history=30
format=<b>%s</b>\\n%b

[urgency=critical]
border-color=#FCBD1D
border-size=2
default-timeout=15000
"""


def generar():
    Gtk, Gdk = _gtk()
    os.makedirs(DIR, exist_ok=True)
    t = tema()
    cfg, ancho = config(Gtk, Gdk)
    escribir(os.path.join(DIR, "config.jsonc"), "// Barra WAWA (lo genera wawa-barra)\n" + json.dumps(cfg, ensure_ascii=False, indent=2))
    escribir(os.path.join(DIR, "style.css"), estilo(t))
    escribir(os.path.join(HOME, ".config", "mako", "config"), mako(t))
    print(f"Barra WAWA generada: tema {t}, pantalla de {ancho} px")


def escribir(ruta, texto):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    tmp = ruta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(texto)
    os.replace(tmp, ruta)


# ------------------------------------------------------------------ control
def correr(*cmd):
    try:
        return subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10).returncode == 0
    except Exception:
        return False


def activa():
    if correr("pgrep", "-u", str(os.getuid()), "-x", "waybar"):
        return "wawa"
    if correr("pgrep", "-u", str(os.getuid()), "-f", "wf-panel-pi.real"):
        return "clasica"
    return ""


def reiniciar_barra():
    """Cierra la barra actual: panel-wawa (o lwrespawn) abre la que corresponde."""
    os.makedirs(DIR, exist_ok=True)
    if activa() == "wawa":
        open(os.path.join(DIR, "cambio"), "w").close()
        correr("pkill", "-u", str(os.getuid()), "-x", "waybar")
    else:
        correr("pkill", "-u", str(os.getuid()), "-f", "wf-panel-pi.real")
    time.sleep(2.5)
    if not activa():      # nadie la volvió a abrir (sin lwrespawn): se abre aquí
        subprocess.Popen(["/usr/bin/wf-panel-pi"], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main(args):
    orden = args[0] if args else "estado"
    if orden == "generar":
        generar()
    elif orden == "recargar":
        if activa() == "wawa":
            generar()
            correr("pkill", "-USR2", "-u", str(os.getuid()), "-x", "waybar")
            correr("makoctl", "reload")
        elif activa() == "clasica":
            reiniciar_barra()
    elif orden in ("probar", "wawa"):
        if not shutil.which("waybar"):
            print("Waybar no está instalado: se queda la barra clásica.")
            return 1
        guardar_pref("wawa")
        if os.path.exists(FALLO):
            os.remove(FALLO)
        reiniciar_barra()
        print("Barra WAWA activa. Para volver: wawa-barra clasica")
    elif orden == "clasica":
        guardar_pref("clasica")
        reiniciar_barra()
        correr("pkill", "-u", str(os.getuid()), "-x", "mako")
        print("Barra clásica de Raspberry Pi activa. Para volver: wawa-barra probar")
    elif orden == "estado":
        a = activa() or "ninguna"
        print(f"Preferida: {pref()} · activa: {a}" + (" · hubo un fallo (ver ~/.config/wawa/barra-fallo)"
                                                       if os.path.exists(FALLO) else ""))
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
