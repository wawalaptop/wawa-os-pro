#!/usr/bin/env python3
"""Barra de WAWA OS Pro (wf-panel-pi): abajo y con los accesos directos Pro.

Uso: barra-pro.py RAIZ USUARIO
  - Cambia el .ini del sistema si existe.
  - Para /etc/skel y el usuario: si no tienen .ini propio, copia el del sistema (o crea uno
    mínimo; las opciones que falten toman su valor por defecto) y lo ajusta.
  - Solo pone accesos de programas que estén instalados.
"""
import os
import re
import shutil
import sys

RAIZ, USUARIO = sys.argv[1], sys.argv[2]
ACCESOS = ["pcmanfm", "chromium", "lxterminal", "educat-ia", "code", "libreoffice-writer", "thonny"]
CAMBIOS = {"position": "bottom"}

apps = os.path.join(RAIZ, "usr/share/applications")
lanzadores = [a for a in ACCESOS if os.path.exists(os.path.join(apps, a + ".desktop"))]
CAMBIOS["launchers"] = " ".join(lanzadores)

SISTEMA = [os.path.join(RAIZ, p) for p in ("etc/xdg/wf-panel-pi/wf-panel-pi.ini", "etc/xdg/wf-panel-pi.ini")]


def ajustar(ruta):
    x = open(ruta, encoding="utf-8").read() if os.path.exists(ruta) else ""
    if not re.search(r"^\[panel\]", x, re.M):
        x = "[panel]\n" + x
    for k, v in CAMBIOS.items():
        if re.search(rf"^{k}\s*=", x, re.M):
            x = re.sub(rf"^{k}\s*=.*$", f"{k}={v}", x, count=1, flags=re.M)
        else:
            x = re.sub(r"^\[panel\]\s*$", f"[panel]\n{k}={v}", x, count=1, flags=re.M)
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    open(ruta, "w", encoding="utf-8").write(x)
    print("barra:", ruta, "->", CAMBIOS)


base = None
for s in SISTEMA:
    if os.path.exists(s):
        ajustar(s)
        base = base or s
if not base:
    print("barra: AVISO, no hay .ini del sistema; se crea uno mínimo para el usuario")

for home in (os.path.join(RAIZ, "etc/skel"), os.path.join(RAIZ, "home", USUARIO)):
    destino = os.path.join(home, ".config/wf-panel-pi/wf-panel-pi.ini")
    viejo = os.path.join(home, ".config/wf-panel-pi.ini")
    for r in (destino, viejo):
        if os.path.exists(r):
            ajustar(r)
    if not os.path.exists(destino) and not os.path.exists(viejo):
        if base:
            os.makedirs(os.path.dirname(destino), exist_ok=True)
            shutil.copyfile(base, destino)
        ajustar(destino)
