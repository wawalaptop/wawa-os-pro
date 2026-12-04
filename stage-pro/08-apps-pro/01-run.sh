#!/bin/bash -e
# WAWA OS Pro 0.0.2b: Software WAWA, Centro de control, Bienvenida, apagado con la W, Barra WAWA
# (Waybar) con respaldo a la clásica y paneles que abren al instante. El mismo instalador lo usa
# el parche (parches/v0.0.2b.sh) en equipos ya grabados.
T="${ROOTFS_DIR}/var/tmp/wawa-pro-src"
rm -rf "${T}"
install -d "${T}"
cp -a ../06-escritorio ../07-tema ../08-apps-pro "${T}/"
on_chroot <<EOS
bash /var/tmp/wawa-pro-src/08-apps-pro/files/instalar.sh /var/tmp/wawa-pro-src ${FIRST_USER_NAME} build
rm -rf /var/tmp/wawa-pro-src
EOS
