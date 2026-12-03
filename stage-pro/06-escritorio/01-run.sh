#!/bin/bash -e
# Escritorio WAWA OS Pro: lanzador de EDUCAT IA, Biblioteca, WAWA Apariencia (tema y fondos)
# y el guion de inicio de sesión. Sin ventana de inicio infantil ni Wawabot.

APP="/opt/wawa/app"
rm -rf "${ROOTFS_DIR}${APP}"
install -d -m 755 "${ROOTFS_DIR}${APP}/assets"
install -m 644 files/app/*.py "${ROOTFS_DIR}${APP}/"
install -m 644 files/app/assets/*.png "${ROOTFS_DIR}${APP}/assets/"
install -m 755 files/bin/* "${ROOTFS_DIR}/usr/local/bin/"

for d in educat-ia educat-ia-local wawa-apariencia; do
  install -m 644 "files/desktop/${d}.desktop" "${ROOTFS_DIR}/usr/share/applications/"
done

install -d -m 755 "${ROOTFS_DIR}/etc/xdg/autostart"
install -m 644 files/desktop/autostart-wawa-sesion.desktop "${ROOTFS_DIR}/etc/xdg/autostart/wawa-sesion.desktop"

on_chroot <<EOS
python3 -m py_compile ${APP}/*.py
EOS
