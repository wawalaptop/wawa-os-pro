#!/usr/bin/env python3
"""Íconos de estado de la Barra WAWA (Waybar), en oscuro y claro.

Uso: generar_iconos_barra.py DESTINO        (normalmente /usr/share/wawa/barra)
Crea DESTINO/oscuro/*.svg y DESTINO/claro/*.svg con los mismos trazos que los íconos
de bandeja de 0.0.2: Wi-Fi por niveles, volumen, batería por decenas, enchufe, rayo de
voltaje bajo, expulsar USB, actualizaciones, micrófono en uso, mesh y campana.
"""
import os
import sys

MAG, VER, AMA = "#E7287B", "#89BB60", "#FCBD1D"
COLORES = {"oscuro": ("#F4EEE6", "#6A615B"), "claro": ("#2E2A27", "#C9BFB3")}


def svg(cuerpo):
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" '
            'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' + cuerpo + "</svg>\n")


def juego(c, g):
    i = {}
    arcos = ["M8.5 15.5a5 5 0 0 1 7 0", "M5 12a10 10 0 0 1 14 0", "M2 8.5a15 15 0 0 1 20 0"]
    for nivel in range(5):          # 0 = conectado con señal muy baja … 4 = excelente
        out = f'<circle cx="12" cy="19" r="1.4" fill="{c}" stroke="none"/>'
        for k, d in enumerate(arcos):
            out += f'<path d="{d}" stroke="{c if nivel >= k + 2 else g}"/>'
        i[f"wifi-{nivel}"] = svg(out)
    i["wifi-sin"] = svg(f'<circle cx="12" cy="19" r="1.4" fill="{g}" stroke="none"/>' +
                        "".join(f'<path d="{d}" stroke="{g}"/>' for d in arcos))
    i["wifi-off"] = svg(f'<path d="M3 3l18 18" stroke="{MAG}"/><path d="M5 12a10 10 0 0 1 4-2.5M19 12a10 10 0 0 0-5.5-2.8'
                        f'M8.5 15.5a5 5 0 0 1 7 0" stroke="{g}"/><circle cx="12" cy="19" r="1.4" fill="{g}" stroke="none"/>')
    i["cable"] = svg(f'<rect x="9" y="3" width="6" height="5" rx="1" stroke="{c}"/><rect x="3" y="16" width="6" height="5" rx="1" stroke="{c}"/>'
                     f'<rect x="15" y="16" width="6" height="5" rx="1" stroke="{c}"/><path d="M12 8v4M6 16v-4h12v4" stroke="{c}"/>')
    base = f'<path d="M4 9h4l5-4v14l-5-4H4z" stroke="{c}"/>'
    i["vol-0"] = svg(base)
    i["vol-1"] = svg(base + f'<path d="M16.5 9a4.2 4.2 0 0 1 0 6" stroke="{c}"/>')
    i["vol-2"] = svg(base + f'<path d="M16.5 9a4.2 4.2 0 0 1 0 6" stroke="{c}"/><path d="M18.8 6.8a7.5 7.5 0 0 1 0 10.4" stroke="{c}"/>')
    i["vol-mudo"] = svg(base + f'<path d="M16.5 9.5l5 5M21.5 9.5l-5 5" stroke="{MAG}"/>')
    for pct in range(0, 101, 10):
        w = max(1.5, 12 * pct / 100)
        col = VER if pct > 20 else MAG
        cuerpo = (f'<rect x="2" y="7" width="17" height="10" rx="2.2" stroke="{c}"/><path d="M21.5 10.5v3" stroke="{c}"/>'
                  f'<rect x="4.4" y="9.4" width="{w:.1f}" height="5.2" rx="1" fill="{col}" stroke="none"/>')
        i[f"bat-{pct:03d}"] = svg(cuerpo)
        i[f"bat-{pct:03d}-carga"] = svg(cuerpo + f'<path d="M11.5 8.2 9 12.4h3l-1.2 3.6 3.4-4.6h-3z" fill="{c}" '
                                                 f'stroke="{"#1E1B1A" if c != "#2E2A27" else "#FFFFFF"}" stroke-width="0.8"/>')
    i["enchufe"] = svg(f'<path d="M9 3v4M15 3v4M7 7h10v4a5 5 0 0 1-10 0z" stroke="{c}"/><path d="M12 16v5" stroke="{c}"/>')
    i["rayo"] = svg(f'<path d="M13.5 2 5 13.5h6L9.8 22 19 10h-6.2z" fill="{AMA}" stroke="#B88400" stroke-width="1.2"/>')
    i["usb"] = svg(f'<path d="M5 14 12 6l7 8z" stroke="{c}"/><path d="M5 18.5h14" stroke="{c}"/>')
    i["actualizar"] = svg(f'<path d="M20 11a8 8 0 0 0-14.3-4.9M4 13a8 8 0 0 0 14.3 4.9" stroke="{c}"/>'
                          f'<path d="M5.5 2.5v4h4M18.5 21.5v-4h-4" stroke="{c}"/><circle cx="19" cy="5" r="3.2" fill="{MAG}" stroke="none"/>')
    i["mic"] = svg(f'<rect x="9" y="3" width="6" height="11" rx="3" stroke="{MAG}"/>'
                   f'<path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21M9 21h6" stroke="{MAG}"/>')
    i["mesh"] = svg(f'<circle cx="12" cy="5" r="2.2" stroke="{VER}"/><circle cx="5" cy="18" r="2.2" stroke="{VER}"/>'
                    f'<circle cx="19" cy="18" r="2.2" stroke="{VER}"/><path d="M11 7 6 16M13 7l5 9M7.2 18h9.6" stroke="{VER}"/>')
    i["bt"] = svg(f'<path d="M7 7.5l10 9-5 4.5V3l5 4.5-10 9" stroke="{c}"/>')
    i["campana"] = svg(f'<path d="M6 16V11a6 6 0 0 1 12 0v5l2 2H4z" stroke="{c}"/><path d="M10 20.5a2 2 0 0 0 4 0" stroke="{c}"/>')
    i["campana-nueva"] = svg(f'<path d="M6 16V11a6 6 0 0 1 12 0v5l2 2H4z" stroke="{c}"/><path d="M10 20.5a2 2 0 0 0 4 0" stroke="{c}"/>'
                             f'<circle cx="18.5" cy="5.5" r="3.6" fill="{MAG}" stroke="none"/>')
    return i


def main(destino):
    for tema, (c, g) in COLORES.items():
        d = os.path.join(destino, tema)
        os.makedirs(d, exist_ok=True)
        for nombre, contenido in juego(c, g).items():
            with open(os.path.join(d, nombre + ".svg"), "w", encoding="utf-8") as f:
                f.write(contenido)
    print("íconos de la barra en", destino)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "/usr/share/wawa/barra")
