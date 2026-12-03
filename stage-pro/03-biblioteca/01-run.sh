#!/bin/bash -e
# Biblioteca offline con Kiwix: Wikipedia, Wikilibros, cursos, etc. en archivos .zim.
# Los .zim colocados en files/zim/ antes de construir quedan precargados.
# Para desactivar esta etapa: crear un archivo vacío llamado SKIP en esta carpeta.

BIB="/srv/wawa/biblioteca"
install -d -m 755 "${ROOTFS_DIR}${BIB}"

shopt -s nullglob
for z in files/zim/*.zim; do
  log "Precargando $(basename "$z")"
  install -m 644 "$z" "${ROOTFS_DIR}${BIB}/"
done
shopt -u nullglob

install -m 644 files/wawa-biblioteca.service "${ROOTFS_DIR}/etc/systemd/system/wawa-biblioteca.service"
install -m 755 files/wawa-contenido         "${ROOTFS_DIR}/usr/local/bin/wawa-contenido"
install -m 644 files/biblioteca.desktop     "${ROOTFS_DIR}/usr/share/applications/wawa-biblioteca.desktop"

on_chroot <<EOF
systemctl enable wawa-biblioteca.service
EOF
