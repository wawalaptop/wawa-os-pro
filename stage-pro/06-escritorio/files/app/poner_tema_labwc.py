#!/usr/bin/env python3
"""Pone <theme><name>TEMA</name></theme> en los rc.xml de labwc que existan.

Uso: poner-tema-labwc.py TEMA rc.xml [rc.xml ...]
Los archivos que no existen se omiten (no se crea un rc.xml que pueda tapar el de Raspberry Pi).
"""
import os
import re
import sys

tema, rutas = sys.argv[1], sys.argv[2:]
for i, ruta in enumerate(rutas):
    if not os.path.exists(ruta):
        print("no existe (se omite):", ruta)
        continue
    x = open(ruta, encoding="utf-8").read()
    m = re.search(r"<theme\b[^>]*>(.*?)</theme>", x, re.S)
    if m:
        bloque = m.group(1)
        if re.search(r"<name>.*?</name>", bloque, re.S):
            nuevo = re.sub(r"<name>.*?</name>", f"<name>{tema}</name>", bloque, count=1, flags=re.S)
        else:
            nuevo = f"\n    <name>{tema}</name>" + bloque
        x = x[:m.start(1)] + nuevo + x[m.end(1):]
    elif re.search(r"<theme\s*/>", x):
        x = re.sub(r"<theme\s*/>", f"<theme><name>{tema}</name></theme>", x, count=1)
    else:
        x = re.sub(r"(<labwc_config[^>]*>)", r"\1\n  <theme>\n    <name>" + tema + "</name>\n  </theme>", x, count=1)
    open(ruta, "w", encoding="utf-8").write(x)
    print("tema", tema, "en", ruta)
