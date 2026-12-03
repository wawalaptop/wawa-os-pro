#!/usr/bin/env bash
# =============================================================================
#  Construye la imagen WAWA OS Pro usando pi-gen (herramienta oficial de Raspberry Pi).
#
#  Uso:
#    ./construir.sh                 # construcción completa con Docker
#    CONTINUAR=1 ./construir.sh     # reanuda tras un error (CONTINUE=1 de pi-gen)
#    SIN_DOCKER=1 ./construir.sh    # build nativo en Debian/Raspberry Pi OS (requiere sudo)
#
#  Recomendado: correrlo en una máquina arm64 (Raspberry Pi 4/5 con 64 bits, o
#  runner arm64 de GitHub). En x86 funciona vía emulación qemu, pero es varias
#  veces más lento (sobre todo la compilación de llama.cpp).
# =============================================================================
set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TRABAJO="${RAIZ}/.build"
PIGEN_DIR="${TRABAJO}/pi-gen"
PIGEN_REPO="${PIGEN_REPO:-https://github.com/RPi-Distro/pi-gen.git}"
# Rama arm64 = imágenes de 64 bits. Se fija un commit para builds reproducibles.
PIGEN_RAMA="${PIGEN_RAMA:-arm64}"
PIGEN_COMMIT="${PIGEN_COMMIT:-c0d2c9f2cffc08bc56850b0a3eb23178f4226e8a}"

mkdir -p "${TRABAJO}" "${RAIZ}/salida"

if [ ! -d "${PIGEN_DIR}/.git" ]; then
  echo ">> Clonando pi-gen (${PIGEN_RAMA})"
  git clone --branch "${PIGEN_RAMA}" "${PIGEN_REPO}" "${PIGEN_DIR}"
fi
git -C "${PIGEN_DIR}" fetch --quiet origin "${PIGEN_RAMA}"
git -C "${PIGEN_DIR}" checkout --quiet "${PIGEN_COMMIT}"

echo ">> Copiando la capa WAWA Pro y la configuración"
rm -rf "${PIGEN_DIR}/stage-pro"
cp -a "${RAIZ}/stage-pro" "${PIGEN_DIR}/stage-pro"
find "${PIGEN_DIR}/stage-pro" -name '*.sh' -exec chmod +x {} +
cp "${RAIZ}/config" "${PIGEN_DIR}/config"

# No exportar imágenes intermedias (Lite y escritorio estándar): solo la final de WAWA OS Pro.
touch "${PIGEN_DIR}/stage2/SKIP_IMAGES" "${PIGEN_DIR}/stage4/SKIP_IMAGES"

cd "${PIGEN_DIR}"
if [ "${SIN_DOCKER:-0}" = "1" ]; then
  echo ">> Build nativo (sudo ./build.sh)"
  sudo CONTINUE="${CONTINUAR:-0}" ./build.sh
else
  echo ">> Build con Docker (./build-docker.sh)"
  CONTINUE="${CONTINUAR:-0}" PRESERVE_CONTAINER="${PRESERVAR:-0}" ./build-docker.sh
fi

cp -v "${PIGEN_DIR}"/deploy/* "${RAIZ}/salida/" 2>/dev/null || true
echo
echo ">> Listo. Imagen en: ${RAIZ}/salida/"
ls -lh "${RAIZ}/salida/"
