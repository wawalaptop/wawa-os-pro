#!/bin/bash
# WAWA OS Pro — parche 0.0.2b (sobre la 0.0.1 o la 0.0.2, sin volver a grabar la microSD)
#
#   curl -fsSL https://raw.githubusercontent.com/wawalaptop/wawa-os-pro/main/parches/v0.0.2b.sh | sudo bash
#
# Pide la contraseña de root. Necesita internet (descarga el repositorio, Waybar y mako).
# Al final, reinicia. Incluye todo lo de la 0.0.2, más:
#  - Barra WAWA: el Centro de control se abre desde la píldora junto al reloj (Wi-Fi, volumen,
#    batería), ventanas abiertas con nombre (solo ícono en pantallas pequeñas), avisos de
#    voltaje bajo, memoria USB, micrófono en uso y actualizaciones, y campana de notificaciones.
#    Si la Barra WAWA falla, vuelve sola la barra de Raspberry Pi (Ajustes › General).
#  - Notificaciones con el estilo WAWA, en oscuro y claro.
#  - Menú WAWA y Centro de control siempre cargados: abren al instante.
#  - Menú sin repetidos (un solo "Centro de control"), sin "Apagar"/"Cerrar sesión" sueltos ni
#    entradas del personal, y nombres en español. Raspberry Pi Connect sale de la barra.
#  - Software WAWA avisa e instala las actualizaciones del sistema (con la clave del personal).
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Ejecútalo con sudo (pide la contraseña de root)."; exit 1; }
REPO="${WAWA_REPO:-wawalaptop/wawa-os-pro}"; RAMA="${WAWA_RAMA:-main}"
EST="${WAWA_USUARIO:-estudiante}"
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT

echo "==> Descargando WAWA OS Pro ($REPO, rama $RAMA)"
curl -fsSL "https://codeload.github.com/$REPO/tar.gz/refs/heads/$RAMA" -o "$TMP/repo.tgz" \
  || { echo "No se pudo descargar (¿hay internet?)"; exit 1; }
tar -xzf "$TMP/repo.tgz" -C "$TMP"
SRC=$(find "$TMP" -maxdepth 2 -type d -name stage-pro | head -n1)
grep -q 'VERSION=0.0.2b' "$SRC/08-apps-pro/files/instalar.sh" 2>/dev/null \
  || { echo "El repositorio no tiene la 0.0.2b todavía (¿se subieron todos los archivos?)."; exit 1; }

bash "$SRC/08-apps-pro/files/instalar.sh" "$SRC" "$EST" parche

echo
echo "Listo: WAWA OS Pro 0.0.2b. Reinicia para estrenar la Barra WAWA:  sudo reboot"
echo "Si algo no se ve bien:  wawa-diagnostico  (y envía el resultado). Volver a la barra clásica:  wawa-barra clasica"
