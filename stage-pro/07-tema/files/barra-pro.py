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
# cada acceso: nombres posibles de su archivo .desktop (el primero que exista)
ACCESOS = [["wawa-menu"], ["pcmanfm"], ["chromium", "chromium-browser"], ["lxterminal"], ["educat-ia"],
           ["code", "com.visualstudio.code", "visual-studio-code", "vscode"],
           ["libreoffice-writer"], ["org.thonny.Thonny", "thonny", "Thonny"],
           ["wawa-software"], ["wawa-control"]]
CAMBIOS = {"position": "bottom"}

carpetas = [os.path.join(RAIZ, d) for d in ("usr/share/applications", "usr/local/share/applications")]
lanzadores = []
for opciones in ACCESOS:
    for n in opciones:
        if any(os.path.exists(os.path.join(c, n + ".desktop")) for c in carpetas):
            lanzadores.append(n)
            break
CAMBIOS["launchers"] = " ".join(lanzadores)

SISTEMA = [os.path.join(RAIZ, p) for p in ("etc/xdg/wf-panel-pi/wf-panel-pi.ini", "etc/xdg/wf-panel-pi.ini")]


def quitar_menu_raspberry(x):
    """Saca el menú de Raspberry Pi (smenu): la W abre el Menú WAWA. Solo si la lista de
    complementos está escrita en el archivo; si no, se deja como está."""
    m = re.search(r"^(widgets_left\s*=)(.*)$", x, re.M)
    if not m:
        return x, False
    if "smenu" not in m.group(2).split():
        return x, True          # ya se había quitado
    resto = [w for w in m.group(2).split() if w != "smenu"]
    return x[:m.start(2)] + " ".join(resto) + x[m.end(2):], True


def quitar_connect(x):
    """Raspberry Pi Connect sale de la barra (0.0.2b): se maneja desde Ajustes si hace falta."""
    m = re.search(r"^(widgets_right\s*=)(.*)$", x, re.M)
    if not m or "connect" not in m.group(2).split():
        return x
    resto = m.group(2).split()
    i = resto.index("connect")
    del resto[i]
    if i < len(resto) and resto[i].startswith("spacing") and i > 0 and resto[i - 1].startswith("spacing"):
        del resto[i]          # no deja dos separadores seguidos
    return x[:m.start(2)] + " ".join(resto) + x[m.end(2):]


def ajustar(ruta):
    x = open(ruta, encoding="utf-8").read() if os.path.exists(ruta) else ""
    x = quitar_connect(x)
    x, quitado = quitar_menu_raspberry(x)
    lanz = CAMBIOS["launchers"].split()
    if not quitado and "wawa-menu" in lanz:
        # el menú de Raspberry Pi sigue: el Menú WAWA entra con su ícono de cuadrícula
        lanz = ["wawa-menu-grilla" if n == "wawa-menu" else n for n in lanz]
    cambios = dict(CAMBIOS, launchers=" ".join(lanz))
    if not re.search(r"^\[panel\]", x, re.M):
        x = "[panel]\n" + x
    for k, v in cambios.items():
        if re.search(rf"^{k}\s*=", x, re.M):
            x = re.sub(rf"^{k}\s*=.*$", f"{k}={v}", x, count=1, flags=re.M)
        else:
            x = re.sub(r"^\[panel\]\s*$", f"[panel]\n{k}={v}", x, count=1, flags=re.M)
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    open(ruta, "w", encoding="utf-8").write(x)
    print("barra:", ruta, "->", cambios, "(menú WAWA en la W)" if quitado else "(menú de Raspberry Pi conservado)")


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
