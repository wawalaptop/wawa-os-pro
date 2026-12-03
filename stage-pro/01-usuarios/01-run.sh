#!/bin/bash -e
# Modelo de usuarios WAWA:
#  - estudiante (FIRST_USER_NAME): única cuenta de uso diario, SIN sudo.
#  - root: solo personal de WAWA. Su contraseña se pide para instalar programas
#    o cambiar la configuración del sistema, desde el escritorio o la terminal.

EST_USER="${FIRST_USER_NAME}"
ROOT_PASS="${WAWA_ROOT_PASS:?Falta WAWA_ROOT_PASS en config (contraseña de root)}"

on_chroot <<EOF
set -e
# pi-gen agrega el primer usuario a "sudo" y "adm": se le quitan.
for g in sudo adm; do
  if id -nG "${EST_USER}" | tr ' ' '\n' | grep -qx "\$g"; then gpasswd -d "${EST_USER}" "\$g"; fi
done
# Por si existiera una regla de sudo sin contraseña para el primer usuario
grep -lr "^${EST_USER}\b" /etc/sudoers.d/ 2>/dev/null | xargs -r rm -f

# Grupos útiles para el estudiante (hardware, sonido, USB, impresoras)
for g in audio video plugdev input render netdev bluetooth lpadmin dialout gpio spi i2c; do
  if getent group "\$g" >/dev/null; then usermod -aG "\$g" "${EST_USER}"; fi
done
EOF

# Contraseña de root (pi-gen la deja bloqueada en stage2; aquí se activa).
# Se pasa por stdin para que no quede en el log de construcción.
printf 'root:%s\n' "${ROOT_PASS}" | on_chroot -c chpasswd

# Polkit: el "administrador" es root. Así, cuando el estudiante abra
# "Agregar/Quitar software" o la configuración del sistema, se pedirá la
# contraseña de root (la conoce solo el personal de WAWA).
install -d -m 755 "${ROOTFS_DIR}/etc/polkit-1/rules.d"
install -m 644 files/50-wawa-admin.rules "${ROOTFS_DIR}/etc/polkit-1/rules.d/50-wawa-admin.rules"
install -m 644 files/60-wawa-educat-ia.rules "${ROOTFS_DIR}/etc/polkit-1/rules.d/60-wawa-educat-ia.rules"

# Inicio de sesión automático en el escritorio como estudiante.
if [ "${WAWA_AUTOLOGIN_ESTUDIANTE:-1}" = "1" ]; then
  CONF="${ROOTFS_DIR}/etc/lightdm/lightdm.conf"
  if [ -f "${CONF}" ]; then
    if grep -qE '^#?autologin-user=' "${CONF}"; then
      sed -i -E "s/^#?autologin-user=.*/autologin-user=${EST_USER}/" "${CONF}"
    else
      sed -i -E "/^\[Seat:\*\]/a autologin-user=${EST_USER}" "${CONF}"
    fi
    log "Autologin configurado para ${EST_USER}"
  else
    log "AVISO: no existe ${CONF}; autologin no configurado (revisar gestor de sesión)"
  fi
fi
