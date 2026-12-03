#!/bin/bash -e
# EDUCAT IA offline: llama.cpp (llama-server) + modelo GGUF + servicio systemd.
# El servidor solo escucha en 127.0.0.1: nada sale de la laptop.

IA_DIR="/opt/wawa/ia"
MODELO="${WAWA_MODELO_ARCHIVO:?Falta WAWA_MODELO_ARCHIVO en config}"
CACHE="files/modelos/${MODELO}"

install -d -m 755 "${ROOTFS_DIR}${IA_DIR}/bin" "${ROOTFS_DIR}${IA_DIR}/modelos"
mkdir -p files/modelos   # la subida web de GitHub omite carpetas vacías

# --- 1. Modelo: se usa la copia local si existe; si no, se descarga (en el host,
#        más rápido que dentro del chroot emulado).
if [ ! -s "${CACHE}" ]; then
  log "Descargando modelo ${MODELO}"
  curl -fL --retry 5 --retry-delay 10 -o "${CACHE}.part" "${WAWA_MODELO_URL:?Falta WAWA_MODELO_URL}"
  mv "${CACHE}.part" "${CACHE}"
fi
if [ -n "${WAWA_MODELO_SHA256:-}" ]; then
  echo "${WAWA_MODELO_SHA256}  ${CACHE}" | sha256sum -c -
fi
log "SHA256 del modelo: $(sha256sum "${CACHE}" | cut -d' ' -f1)"
install -m 644 "${CACHE}" "${ROOTFS_DIR}${IA_DIR}/modelos/${MODELO}"
ln -sf "${MODELO}" "${ROOTFS_DIR}${IA_DIR}/modelos/modelo.gguf"

# --- 2. Compilar llama-server para la CPU de la Pi 4 (Cortex-A72).
#        GGML_NATIVE=OFF es obligatorio: si no, se optimiza para la máquina que
#        construye (p. ej. un servidor ARM moderno) y la Pi 4 fallaría con
#        "Illegal instruction".
on_chroot <<EOF
set -e
rm -rf /tmp/llama.cpp
git clone --depth 1 --branch "${WAWA_LLAMA_REF:-v1.1.0}" "${WAWA_LLAMA_REPO}" /tmp/llama.cpp
cmake -S /tmp/llama.cpp -B /tmp/llama.cpp/build \
  -DCMAKE_BUILD_TYPE=Release \
  -DGGML_NATIVE=OFF \
  -DGGML_CPU_ARM_ARCH="${WAWA_LLAMA_ARCH:-armv8-a}" \
  -DGGML_CCACHE=OFF \
  -DBUILD_SHARED_LIBS=OFF \
  -DLLAMA_BUILD_TESTS=OFF \
  -DLLAMA_BUILD_EXAMPLES=OFF \
  -DLLAMA_OPENSSL=OFF
cmake --build /tmp/llama.cpp/build --target llama-server -j "\$(nproc)"
install -m 755 /tmp/llama.cpp/build/bin/llama-server ${IA_DIR}/bin/llama-server
git -C /tmp/llama.cpp rev-parse HEAD > ${IA_DIR}/LLAMA_CPP_COMMIT
rm -rf /tmp/llama.cpp

# Usuario de sistema sin privilegios para el servicio
if ! id -u educat-ia >/dev/null 2>&1; then
  useradd --system --no-create-home --home-dir ${IA_DIR} --shell /usr/sbin/nologin educat-ia
fi
EOF

# --- 3. Configuración y servicio. El servicio NO arranca al encender: se enciende
#        solo cuando el estudiante abre EDUCAT IA en modo local (ver wawa-educat-ia,
#        etapa 06) y el modelo sale de la RAM tras WAWA_IA_REPOSO segundos sin uso.
install -d -m 755 "${ROOTFS_DIR}/etc/wawa"
install -m 644 files/educat-ia-ui.json "${ROOTFS_DIR}/etc/wawa/educat-ia-ui.json"
cat > "${ROOTFS_DIR}/etc/wawa/educat-ia.env" <<EOF
# Parámetros de EDUCAT IA. Editar como root.
#
# IA_MODO: auto | en-linea | local
#   auto -> menos de 6 GB de RAM: solo en línea; 6 GB o más: en línea si hay
#           internet, si no, modelo local.
IA_MODO=${WAWA_IA_MODO:-auto}
# Dirección web de EDUCAT IA en línea (ej. https://...). Vacía = sin modo en línea.
IA_URL=${WAWA_IA_URL:-}

# Modelo local (llama.cpp). Tras cambiar algo: systemctl restart educat-ia
IA_MODELO=${IA_DIR}/modelos/modelo.gguf
IA_PUERTO=${WAWA_IA_PUERTO:-8080}
IA_CONTEXTO=${WAWA_IA_CONTEXTO:-4096}
IA_HILOS=${WAWA_IA_HILOS:-4}
IA_REPOSO=${WAWA_IA_REPOSO:-600}
EOF

install -m 644 files/educat-ia.service "${ROOTFS_DIR}/etc/systemd/system/educat-ia.service"
# Qwen 3.5 responde directo (sin "pensar" en voz alta). Si este llama.cpp no conoce
# la opción, se quita para que el servicio no falle.
on_chroot <<EOF
if ! ${IA_DIR}/bin/llama-server --help 2>&1 | grep -- '--chat-template-kwargs' >/dev/null; then
  sed -i '/--chat-template-kwargs/d' /etc/systemd/system/educat-ia.service
fi
EOF
install -d -m 755 "${ROOTFS_DIR}/usr/share/wawa"
install -m 644 files/educat-ia.svg "${ROOTFS_DIR}/usr/share/wawa/educat-ia.svg"

on_chroot <<EOF
systemctl disable educat-ia.service 2>/dev/null || true
EOF

# --- 4. EDUCAT IA sin conexión (v0.7): chat con Wikipedia, inglés y voz.
#        Servidor local en Python (solo escucha en 127.0.0.1:8093).
EDU="/opt/wawa/educat"
rm -rf "${ROOTFS_DIR}${EDU}/web" "${ROOTFS_DIR}${EDU}/servidor.py"
install -d -m 755 "${ROOTFS_DIR}${EDU}/web"
install -m 644 files/educat/servidor.py "${ROOTFS_DIR}${EDU}/servidor.py"
install -m 644 files/educat/web/index.html "${ROOTFS_DIR}${EDU}/web/index.html"
on_chroot <<EOF
set -e
rm -rf ${EDU}/lib
python3 -m pip install --quiet --no-cache-dir --break-system-packages --target ${EDU}/lib "${WAWA_LIBZIM:-libzim==4.1.0}"
EOF

# Datos de los estudiantes (SQLite) siempre en la microSD, incluso con wawa-proteger activo
install -m 755 files/wawa-datos "${ROOTFS_DIR}/usr/local/sbin/wawa-datos"
install -m 644 files/wawa-datos.service "${ROOTFS_DIR}/etc/systemd/system/wawa-datos.service"
install -d -m 755 "${ROOTFS_DIR}/var/lib/wawa"
on_chroot <<EOF
install -d -m 750 -o ${FIRST_USER_NAME} -g ${FIRST_USER_NAME} /var/lib/wawa/educat
systemctl enable wawa-datos.service
EOF

# Voz: Piper + una voz en español y otra en inglés (se descargan en el host, con caché)
VOZ_CACHE="files/voz"
mkdir -p "${VOZ_CACHE}"
bajar() {  # url destino
  [ -s "$2" ] && return 0
  log "Descargando $(basename "$2")"
  curl -fL --retry 5 --retry-delay 10 -o "$2.part" "$1" && mv "$2.part" "$2"
}
bajar "${WAWA_PIPER_URL}" "${VOZ_CACHE}/piper_linux_aarch64.tar.gz"
bajar "${WAWA_VOZ_ES}" "${VOZ_CACHE}/$(basename "${WAWA_VOZ_ES}")"
bajar "${WAWA_VOZ_ES}.json" "${VOZ_CACHE}/$(basename "${WAWA_VOZ_ES}").json"
bajar "${WAWA_VOZ_EN}" "${VOZ_CACHE}/$(basename "${WAWA_VOZ_EN}")"
bajar "${WAWA_VOZ_EN}.json" "${VOZ_CACHE}/$(basename "${WAWA_VOZ_EN}").json"
rm -rf "${ROOTFS_DIR}/opt/wawa/voz"
install -d -m 755 "${ROOTFS_DIR}/opt/wawa/voz/voces"
tar -xzf "${VOZ_CACHE}/piper_linux_aarch64.tar.gz" -C "${ROOTFS_DIR}/opt/wawa/voz"
install -m 644 "${VOZ_CACHE}"/*.onnx "${VOZ_CACHE}"/*.onnx.json "${ROOTFS_DIR}/opt/wawa/voz/voces/"
