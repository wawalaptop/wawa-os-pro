#!/usr/bin/env python3
"""Arma los temas de íconos WAWA-Pro-Oscuro y WAWA-Pro-Claro.

Son capas pequeñas encima de Tela (magenta WAWA): la W en el botón del menú, los íconos
propios de WAWA y los que le faltan a Tela. Todo lo demás lo hereda de Tela.

Uso: generar_iconos_pro.py /usr/share/icons /ruta/iconos-wawa
"""
import os
import shutil
import sys

BASE, SRC = sys.argv[1], sys.argv[2]

# nombre del ícono en el sistema -> archivo en iconos-wawa
PROPIOS = {
    "places": {n: "start-here.svg" for n in (
        "start-here", "start-here-symbolic", "rpi-logo", "raspberrypi-logo", "distributor-logo",
        "wawa-menu", "start-here-kde", "start-here-kde-plasma")},
    "apps": {
        "wawa-educat-ia": "wawa-educat.svg", "wawa-educat": "wawa-educat.svg",
        "wawa-biblioteca": "wawa-wikipedia.svg", "wawa-wikipedia": "wawa-wikipedia.svg",
        "wawa-celular": "wawa-celular.svg", "scrcpy": "wawa-celular.svg",
        "kalzium": "wawa-tabla.svg", "org.kde.kalzium": "wawa-tabla.svg",
        "thonny": "wawa-thonny.svg", "org.thonny.Thonny": "wawa-thonny.svg",
        "wawa-ayuda": "wawa-ayuda.svg", "wawa-software": "wawa-software.svg",
        "wawa-mesh": "wawa-mesh.svg", "wawa-bloques": "wawa-bloques.svg",
        "wawa-control": "wawa-control.svg",
    },
}
# íconos que se toman prestados de Tela con otro nombre
PRESTADOS = {"apps": {"wawa-grabador": "deepin-screen-recorder", "wawa-captura": "applets-screenshooter"}}

VARIANTES = {
    "WAWA-Pro-Oscuro": ("Tela-wawa-dark", "Papirus-Dark"),
    "WAWA-Pro-Claro": ("Tela-wawa-light", "Papirus-Light"),
}
CONTEXTOS = {"apps": "Applications", "places": "Places", "status": "Status"}

# ---------------------------------------------------------------- bandeja de la barra
# Nombres que piden los complementos de la barra de Raspberry Pi (red, volumen, Bluetooth,
# micrófono, actualizaciones, expulsar). Línea simple; lo apagado en gris; alertas en magenta.
MAG = "#E7287B"


def bandeja(txt, gris):
    def estado(cuerpo):
        return ('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" '
                'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' + cuerpo + "</svg>")

    def wifi(nivel):
        arcos = ["M8.5 15.5a5 5 0 0 1 7 0", "M5 12a10 10 0 0 1 14 0", "M2 8.5a15 15 0 0 1 20 0"]
        out = f'<circle cx="12" cy="19" r="1.3" fill="{txt if nivel >= 1 else gris}" stroke="none"/>'
        for i, d in enumerate(arcos):
            out += f'<path d="{d}" stroke="{txt if nivel >= i + 2 else gris}"/>'
        return estado(out)

    def volumen(ondas, mudo=False):
        out = f'<path d="M4 9h4l5-4v14l-5-4H4z" stroke="{txt}"/>'
        if mudo:
            out += f'<path d="M16.5 9.5l5 5M21.5 9.5l-5 5" stroke="{MAG}"/>'
        else:
            if ondas >= 1:
                out += f'<path d="M16.5 9a4.2 4.2 0 0 1 0 6" stroke="{txt}"/>'
            if ondas >= 2:
                out += f'<path d="M18.8 6.8a7.5 7.5 0 0 1 0 10.4" stroke="{txt}"/>'
        return estado(out)

    micro = ('<rect x="9" y="3" width="6" height="11" rx="3" stroke="{c}"/>'
             '<path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21M9 21h6" stroke="{c}"/>')
    bt = '<path d="M7 7.5l10 9-5 4.5V3l5 4.5-10 9" stroke="{c}"/>'
    cable = ('<rect x="9" y="3" width="6" height="5" rx="1" stroke="{c}"/><rect x="3" y="16" width="6" height="5" rx="1" stroke="{c}"/>'
             '<rect x="15" y="16" width="6" height="5" rx="1" stroke="{c}"/><path d="M12 8v4M6 16v-4h12v4" stroke="{c}"/>')
    candado = '<rect x="6" y="11" width="12" height="9" rx="2" stroke="{c}"/><path d="M8.5 11V8a3.5 3.5 0 0 1 7 0v3" stroke="{c}"/>'
    b = {}
    for n, lv in [("00", 1), ("25", 2), ("50", 3), ("75", 4), ("100", 4)]:
        b["network-wireless-connected-" + n] = wifi(lv)
        b["nm-signal-" + n] = wifi(lv)
        b["network-wireless-signal-" + {"00": "none", "25": "weak", "50": "ok", "75": "good", "100": "excellent"}[n]] = wifi(lv)
    for n in ("network-wireless-hotspot", "nm-device-wireless", "network-wireless", "notify-wifi-avail-data"):
        b[n] = wifi(4)
    sin = estado(f'<path d="M3 3l18 18" stroke="{MAG}"/><path d="M5 12a10 10 0 0 1 4-2.5M19 12a10 10 0 0 0-5.5-2.8'
                 f'M8.5 15.5a5 5 0 0 1 7 0" stroke="{gris}"/><circle cx="12" cy="19" r="1.3" fill="{gris}" stroke="none"/>')
    for n in ("nm-no-connection", "network-offline", "network-wireless-offline", "network-wireless-disconnected"):
        b[n] = sin
    for n in ("nm-device-wired", "network-idle", "network-receive", "network-transmit", "network-transmit-receive", "network-wired"):
        b[n] = estado(cable.format(c=txt))
    for n in ("network-wireless-encrypted", "nm-secure-lock", "network-vpn-lock", "nm-vpn-active-lock"):
        b[n] = estado(candado.format(c=txt))
    b.update({
        "audio-volume-high": volumen(2), "audio-volume-medium": volumen(1), "audio-volume-low": volumen(0),
        "audio-volume-silent": volumen(0), "audio-volume-muted": volumen(0, mudo=True),
        "audio-input-microphone": estado(micro.format(c=txt)),
        "audio-input-microphone-high": estado(micro.format(c=txt)),
        "audio-input-mic-muted": estado(micro.format(c=txt) + f'<path d="M4 4l16 16" stroke="{MAG}"/>'),
        "audio-input-microphone-muted": estado(micro.format(c=txt) + f'<path d="M4 4l16 16" stroke="{MAG}"/>'),
        "bluetooth": estado(bt.format(c=txt)), "bluetooth-active": estado(bt.format(c=txt)),
        "bluetooth-online": estado(bt.format(c=txt)), "bluetooth-inactive": estado(bt.format(c=gris)),
        "bluetooth-offline": estado(bt.format(c=gris)), "bluetooth-disabled": estado(bt.format(c=gris)),
        "update-avail": estado(f'<path d="M12 4v11M7 10.5l5 4.5 5-4.5M5 19h14" stroke="{MAG}"/>'),
        "gui-updater": estado(f'<path d="M20 12a8 8 0 0 1-14 5.3M4 12a8 8 0 0 1 14-5.3M18 3v4h-4M6 21v-4h4" stroke="{txt}"/>'),
        "media-eject": estado(f'<path d="M5 18h14M12 5l7 8H5z" stroke="{txt}"/>'),
        "plugin-eject": estado(f'<path d="M5 18h14M12 5l7 8H5z" stroke="{txt}"/>'),
    })
    return b


TINTA = {"WAWA-Pro-Oscuro": ("#F4EEE6", "#6E6660"), "WAWA-Pro-Claro": ("#2E2A27", "#CFC5B8")}

for tema, (tela, papirus) in VARIANTES.items():
    dest = os.path.join(BASE, tema)
    shutil.rmtree(dest, ignore_errors=True)
    usados = set()
    for ctx, mapa in PROPIOS.items():
        d = os.path.join(dest, "scalable", ctx)
        os.makedirs(d, exist_ok=True)
        for nombre, archivo in mapa.items():
            shutil.copyfile(os.path.join(SRC, archivo), os.path.join(d, nombre + ".svg"))
        usados.add(ctx)
    for ctx, mapa in PRESTADOS.items():
        d = os.path.join(dest, "scalable", ctx)
        for nombre, origen in mapa.items():
            ruta = os.path.join(BASE, "Tela-wawa", "scalable", ctx, origen + ".svg")
            if os.path.exists(ruta):
                shutil.copyfile(os.path.realpath(ruta), os.path.join(d, nombre + ".svg"))
    d = os.path.join(dest, "scalable", "status")
    os.makedirs(d, exist_ok=True)
    for nombre, svg in bandeja(*TINTA[tema]).items():
        for n in (nombre, nombre + "-symbolic"):   # la barra puede pedir cualquiera de los dos
            with open(os.path.join(d, n + ".svg"), "w", encoding="utf-8") as f:
                f.write(svg)
    usados.add("status")
    herencia = [t for t in (tela, "Tela-wawa", papirus, "Papirus")
                if os.path.exists(os.path.join(BASE, t, "index.theme"))]
    herencia += ["Adwaita", "hicolor"]
    with open(os.path.join(dest, "index.theme"), "w", encoding="utf-8") as f:
        f.write(f"[Icon Theme]\nName={tema}\nComment=WAWA OS Pro: Tela magenta con la W de WAWA\n")
        f.write("Inherits=" + ",".join(dict.fromkeys(herencia)) + "\nExample=folder\n")
        f.write("Directories=" + ",".join(f"scalable/{c}" for c in sorted(usados)) + "\n\n")
        for c in sorted(usados):
            f.write(f"[scalable/{c}]\nSize=48\nMinSize=8\nMaxSize=512\nType=Scalable\nContext={CONTEXTOS[c]}\n\n")
    print(f"{tema}: hereda de {', '.join(dict.fromkeys(herencia))}")
