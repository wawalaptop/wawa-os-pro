#!/usr/bin/env python3
"""Ordena el menú de WAWA OS Pro sin tocar los archivos de los paquetes.

Uso: ordenar_menu.py [ORIGEN] [DESTINO]
     (por defecto /usr/share/applications -> /usr/local/share/applications)

Escribe copias corregidas en DESTINO, que el sistema lee antes que ORIGEN:
  - oculta lo repetido o lo que es solo del personal WAWA: "Apagar" y "Cerrar sesión"
    (ya están en el botón de apagado), "Add / Remove Software" y "Recommended Software"
    (se instala desde Software WAWA), los programas "(as root)", demos de GTK, scrcpy;
  - el "Centro de Control" de Raspberry Pi pasa a llamarse "Configuración de Raspberry Pi"
    (así no se confunde con el Centro de control WAWA) y va a Herramientas;
  - traduce al español los nombres que vienen solo en inglés.
"""
import os
import re
import sys

ORIGEN = sys.argv[1] if len(sys.argv) > 1 else "/usr/share/applications"
DESTINO = sys.argv[2] if len(sys.argv) > 2 else "/usr/local/share/applications"

OCULTAR_ID = {"scrcpy", "scrcpy-console", "gtk3-icon-browser", "gtk3-demo", "gtk3-widget-factory",
              "wawa-apagar", "wawa-menu-grilla"}
OCULTAR_EXEC = re.compile(r"(pishutdown|lxde-pi-shutdown-helper|lxde-pi-logout|lxsession-logout|labwc\s+--exit|"
                          r"wawa-apagar|\bpkexec\b|gksu|pi-packages|gpk-application|rp-prefapps|pipanel\b)")
OCULTAR_NOMBRE = re.compile(r"^(shutdown|shut down|log ?out|apagar|cerrar sesi[oó]n|reiniciar|reboot|"
                            r"add\s*/\s*remove software|a[ñn]adir\s*/\s*quitar software|recommended software|"
                            r"software recomendado)$|\((as root|como root|como administrador)\)", re.I)
CONTROL_RPI = re.compile(r"^(control cent(re|er)|centro de control)$", re.I)
TRADUCIR = {
    "Calculator": "Calculadora", "Bookshelf": "Libros de Raspberry Pi", "Archiver": "Comprimir archivos",
    "Text Editor": "Editor de texto", "Task Manager": "Administrador de tareas", "Image Viewer": "Visor de imágenes",
    "Screen Configuration": "Pantallas", "Raspberry Pi Configuration": "Configuración de Raspberry Pi",
    "Main Menu Editor": "Editor del menú", "Appearance Settings": "Apariencia", "Keyboard and Mouse": "Teclado y mouse",
    "Printers": "Impresoras", "Bluetooth Manager": "Bluetooth", "Screenshot": "Captura de pantalla",
    "File Manager PCManFM": "Archivos", "Help": "Ayuda", "Raspberry Pi Diagnostics": "Diagnóstico de Raspberry Pi",
}


def leer(ruta):
    return open(ruta, encoding="utf-8", errors="ignore").read().splitlines()


def entrada(lineas):
    """Claves de la sección [Desktop Entry]."""
    datos, dentro = {}, False
    for l in lineas:
        if l.startswith("["):
            dentro = l.strip() == "[Desktop Entry]"
            continue
        if dentro and "=" in l and not l.startswith("#"):
            k, v = l.split("=", 1)
            datos.setdefault(k.strip(), v.strip())
    return datos


def con_cambios(lineas, cambios):
    """Devuelve las líneas con las claves de [Desktop Entry] cambiadas (o añadidas al final de la sección)."""
    out, dentro, hecho = [], False, False
    for l in lineas:
        if l.startswith("["):
            if dentro and not hecho:
                out += [f"{k}={v}" for k, v in cambios.items()]
                hecho = True
            dentro = l.strip() == "[Desktop Entry]"
            out.append(l)
            continue
        if dentro and "=" in l and l.split("=", 1)[0].strip() in cambios:
            continue
        out.append(l)
    if dentro and not hecho:
        out += [f"{k}={v}" for k, v in cambios.items()]
    return out


def main():
    os.makedirs(DESTINO, exist_ok=True)
    resumen = {"ocultos": [], "renombrados": []}
    for archivo in sorted(os.listdir(ORIGEN)):
        if not archivo.endswith(".desktop"):
            continue
        ruta = os.path.join(ORIGEN, archivo)
        lineas = leer(ruta)
        d = entrada(lineas)
        ident = archivo[:-8]
        nombre, nombre_es = d.get("Name", ""), d.get("Name[es]", "")
        exe = d.get("Exec", "")
        cambios = {}
        if "wawa" not in exe and (CONTROL_RPI.match(nombre) or CONTROL_RPI.match(nombre_es)):
            cambios.update({"Name": "Configuración de Raspberry Pi", "Name[es]": "Configuración de Raspberry Pi",
                            "Categories": "Settings;System;"})
            resumen["renombrados"].append(f"{nombre_es or nombre} -> Configuración de Raspberry Pi")
        elif (ident in OCULTAR_ID or OCULTAR_EXEC.search(exe) or OCULTAR_NOMBRE.search(nombre)
                or (nombre_es and OCULTAR_NOMBRE.search(nombre_es))):
            if d.get("NoDisplay", "").lower() != "true":
                cambios["NoDisplay"] = "true"
                resumen["ocultos"].append(nombre_es or nombre)
        elif nombre in TRADUCIR and not nombre_es:
            cambios["Name[es]"] = TRADUCIR[nombre]
            resumen["renombrados"].append(f"{nombre} -> {TRADUCIR[nombre]}")
        destino = os.path.join(DESTINO, archivo)
        if cambios:
            with open(destino, "w", encoding="utf-8") as f:
                f.write("\n".join(con_cambios(lineas, cambios)) + "\n")
    print("menú: ocultos:", ", ".join(resumen["ocultos"]) or "ninguno")
    print("menú: nombres:", "; ".join(resumen["renombrados"]) or "ninguno")


if __name__ == "__main__":
    main()
