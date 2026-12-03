#!/bin/bash
# WAWA OS Pro — parche 0.0.2 (sobre un equipo con la 0.0.1, sin volver a grabar la microSD)
#
#   curl -fsSL https://raw.githubusercontent.com/wawalaptop/wawa-os-pro/main/parches/v0.0.2.sh | sudo bash
#
# Pide la contraseña de root. Necesita internet (descarga ~4 MB del repositorio y el tema
# Adwaita oscuro). Al final, reinicia.
#
# Qué agrega (en tema oscuro y claro, como las maquetas v5):
#  - Menú WAWA en la W de la barra, con buscador que también pregunta a EDUCAT IA.
#  - Centro de control: Wi-Fi, Red mesh, EDUCAT IA, Bluetooth, modo oscuro, micrófono,
#    volumen, batería y notificaciones.
#  - Software WAWA: tienda curada; instala con la clave del personal o deja el pedido.
#  - Ajustes: tema, fondos de escritorio, pantalla, sonido, energía y EDUCAT IA.
#  - Bienvenida: recorrido corto la primera vez que se entra.
#  - Apagar con la W de WAWA OS Pro, en lugar de "Opciones de apagado".
#  - Íconos WAWA en la bandeja de la barra (Wi-Fi, volumen, Bluetooth, micrófono...).
#  - Tema oscuro aplicado de forma más segura, y VS Code y Thonny en la barra.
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
[ -f "$SRC/08-apps-pro/files/instalar.sh" ] || { echo "El repositorio no tiene la 0.0.2 todavía."; exit 1; }

bash "$SRC/08-apps-pro/files/instalar.sh" "$SRC" "$EST" parche

echo
echo "Listo: WAWA OS Pro 0.0.2. Reinicia para ver los cambios:  sudo reboot"
echo "Al entrar se abre la Bienvenida. Si el tema no se ve oscuro, ejecuta  wawa-diagnostico  y envía el resultado."
