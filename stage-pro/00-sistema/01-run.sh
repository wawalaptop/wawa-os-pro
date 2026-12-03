#!/bin/bash -e
# Identidad del sistema y herramientas de mantenimiento WAWA.

install -d -m 755 "${ROOTFS_DIR}/etc/wawa"
cat > "${ROOTFS_DIR}/etc/wawa/version" <<EOF
WAWA_OS_NOMBRE="WAWA OS Pro"
WAWA_OS_VERSION=${WAWA_PRO_VERSION:-0.0.1}
WAWA_OS_PERFIL=pro
WAWA_OS_FECHA=${IMG_DATE}
WAWA_OS_BASE=Raspberry Pi OS ${RELEASE} arm64
WAWA_OS_PIGEN=${GIT_HASH}
EOF

install -m 755 files/wawa-estado   "${ROOTFS_DIR}/usr/local/bin/wawa-estado"
install -m 755 files/wawa-proteger "${ROOTFS_DIR}/usr/local/bin/wawa-proteger"
install -m 755 files/wawa-medir    "${ROOTFS_DIR}/usr/local/bin/wawa-medir"

cat > "${ROOTFS_DIR}/etc/motd" <<EOF

  WAWA OS Pro ${WAWA_PRO_VERSION:-0.0.1} - WAWA Laptop / WAWA Box
  Comandos útiles:  wawa-estado   |   wawa-medir   |   wawa-proteger estado
  Mantenimiento (personal WAWA):  su -

EOF

# cloud-init viene en la base de Raspberry Pi OS; las WAWA no lo usan (arranque más rápido).
install -d -m 755 "${ROOTFS_DIR}/etc/cloud"
touch "${ROOTFS_DIR}/etc/cloud/cloud-init.disabled"

# Nombre del sistema para "Acerca de" (se conserva el os-release de Debian como base).
if [ -f "${ROOTFS_DIR}/usr/lib/os-release" ]; then
  sed -i -E 's/^PRETTY_NAME=.*/PRETTY_NAME="WAWA OS Pro '"${WAWA_PRO_VERSION:-0.0.1}"' (Raspberry Pi OS '"${RELEASE}"')"/' "${ROOTFS_DIR}/usr/lib/os-release"
fi
