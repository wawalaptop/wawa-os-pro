#!/bin/bash -e
# Identidad visual de WAWA OS Pro: 12 fondos de escritorio, fuentes y pantalla de arranque.

# --- Fondos (1920x1080, sobrios: cordillera, grafito, diagonales, cosmos...) ---
install -d -m 755 "${ROOTFS_DIR}/usr/share/wawa/fondos"
install -m 644 files/fondos/*.jpg "${ROOTFS_DIR}/usr/share/wawa/fondos/"
# Fondo con el que arranca el escritorio (WAWA Apariencia lo cambia por usuario)
echo "/usr/share/wawa/fondos/${WAWA_FONDO_DEFECTO:-01-cordillera-noche.jpg}" > "${ROOTFS_DIR}/etc/wawa/fondo"
echo "${WAWA_TEMA_DEFECTO:-oscuro}" > "${ROOTFS_DIR}/etc/wawa/tema"
# Para que otros programas (selector de fondos de Raspberry Pi) también los vean
install -d -m 755 "${ROOTFS_DIR}/usr/share/backgrounds"
ln -sfn /usr/share/wawa/fondos "${ROOTFS_DIR}/usr/share/backgrounds/wawa"

# --- Fuentes del manual de marca: Century Gothic -> URW Gothic, Arial -> Liberation Sans ---
install -m 644 files/60-wawa-fuentes.conf "${ROOTFS_DIR}/etc/fonts/conf.d/60-wawa-fuentes.conf"

# --- Pantalla de arranque (Plymouth), solo si el sistema la usa ---
install -d -m 755 "${ROOTFS_DIR}/usr/share/plymouth/themes/wawa-pro"
install -m 644 files/plymouth/* "${ROOTFS_DIR}/usr/share/plymouth/themes/wawa-pro/"
on_chroot <<'EOS'
set +e
if command -v plymouth-set-default-theme >/dev/null; then
  plymouth-set-default-theme wawa-pro
  if [ -x /usr/sbin/update-initramfs ] && ls /boot/initrd.img-* >/dev/null 2>&1; then
    update-initramfs -u -k all
  fi
  echo "Tema de arranque WAWA OS Pro activado"
else
  echo "AVISO: plymouth no está instalado; se mantiene el arranque estándar"
fi
exit 0
EOS
