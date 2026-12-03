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
        "wawa-menu", "start-here-kde", "start-here-kde-plasma", "view-app-grid")},
    "apps": {
        "wawa-educat-ia": "wawa-educat.svg", "wawa-educat": "wawa-educat.svg",
        "wawa-biblioteca": "wawa-wikipedia.svg", "wawa-wikipedia": "wawa-wikipedia.svg",
        "wawa-celular": "wawa-celular.svg", "scrcpy": "wawa-celular.svg",
        "kalzium": "wawa-tabla.svg", "org.kde.kalzium": "wawa-tabla.svg",
        "thonny": "wawa-thonny.svg", "org.thonny.Thonny": "wawa-thonny.svg",
        "wawa-ayuda": "wawa-ayuda.svg", "wawa-software": "wawa-software.svg",
        "wawa-mesh": "wawa-mesh.svg", "wawa-bloques": "wawa-bloques.svg",
    },
}
# íconos que se toman prestados de Tela con otro nombre
PRESTADOS = {"apps": {"wawa-grabador": "deepin-screen-recorder", "wawa-captura": "applets-screenshooter"}}

VARIANTES = {
    "WAWA-Pro-Oscuro": ("Tela-wawa-dark", "Papirus-Dark"),
    "WAWA-Pro-Claro": ("Tela-wawa-light", "Papirus-Light"),
}
CONTEXTOS = {"apps": "Applications", "places": "Places"}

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
