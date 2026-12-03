#!/bin/bash -e
# Tema WAWA OS Pro: íconos Tela en magenta WAWA con la W en el botón del menú, tema oscuro
# (por defecto) y claro para ventanas y controles, barra abajo con accesos Pro y sudo con
# la contraseña de root.

EST_USER="${FIRST_USER_NAME}"
TEMA_DEF="${WAWA_TEMA_DEFECTO:-oscuro}"
case "${TEMA_DEF}" in oscuro|claro) ;; *) TEMA_DEF="oscuro" ;; esac
if [ "${TEMA_DEF}" = "oscuro" ]; then NOMBRE_DEF="WAWA-Pro-Oscuro"; OSCURO=true; ESQUEMA="prefer-dark"
else NOMBRE_DEF="WAWA-Pro-Claro"; OSCURO=false; ESQUEMA="default"; fi

# --- 1. Papirus: respaldo para los íconos que Tela no tenga (tolerante) ---
on_chroot <<'EOF'
apt-get install -y --no-install-recommends papirus-icon-theme || echo "AVISO: papirus-icon-theme no disponible"
EOF

# --- 2. Tela (GPL-3.0) en magenta WAWA: Tela-wawa, Tela-wawa-dark, Tela-wawa-light ---
on_chroot <<EOF
set +e
rm -rf /var/tmp/tela
if git clone --quiet "${WAWA_TELA_REPO}" /var/tmp/tela && git -C /var/tmp/tela checkout -q "${WAWA_TELA_COMMIT}"; then
  cd /var/tmp/tela
  # Se agrega el color "wawa" (#E7287B) en lugar de "pink"
  sed -i 's/"pink"/"wawa"/; s/^\(\s*\)pink)$/\1wawa)/; s/#f06292/#e7287b/' install.sh
  bash ./install.sh -d /usr/share/icons -n Tela wawa
  for t in /usr/share/icons/Tela-wawa*; do
    [ -f "\$t/index.theme" ] && sed -i 's/^Name=Tela wawa/Name=Tela WAWA/' "\$t/index.theme"
  done
  install -d -m 755 /usr/share/doc/wawa-os-pro
  cp -f COPYING /usr/share/doc/wawa-os-pro/Tela-icon-theme.COPYING 2>/dev/null
  cd / && rm -rf /var/tmp/tela
else
  echo "AVISO: no se pudo descargar Tela; los íconos usarán Papirus"
fi
exit 0
EOF

# --- 3. Capas WAWA-Pro-Oscuro / WAWA-Pro-Claro (W del menú e íconos propios) ---
install -d -m 755 "${ROOTFS_DIR}/var/tmp/wawa-iconos"
install -m 644 files/iconos-wawa/*.svg files/generar_iconos_pro.py "${ROOTFS_DIR}/var/tmp/wawa-iconos/"
on_chroot <<'EOF'
python3 /var/tmp/wawa-iconos/generar_iconos_pro.py /usr/share/icons /var/tmp/wawa-iconos
if command -v gtk-update-icon-cache >/dev/null; then
  for t in WAWA-Pro-Oscuro WAWA-Pro-Claro; do gtk-update-icon-cache -f -q "/usr/share/icons/$t" || true; done
fi
rm -rf /var/tmp/wawa-iconos
EOF

# --- 4. Temas GTK y de ventanas: WAWA-Pro-Oscuro y WAWA-Pro-Claro ---
buscar_base() {   # primer tema de la lista que tenga gtk-3.0
  for cand in "$@"; do
    if [ -f "${ROOTFS_DIR}/usr/share/themes/${cand}/gtk-3.0/gtk.css" ]; then echo "${cand}"; return; fi
  done
}
BASE_OSCURO="$(buscar_base PiXnoir PiXtrix-dark PiXnixx PiXtrix_dark)"
BASE_CLARO="$(buscar_base PiXtrix PiXflat)"
log "Base del tema oscuro: ${BASE_OSCURO:-Adwaita oscuro}; claro: ${BASE_CLARO:-Adwaita}"

crear_tema() {   # crear_tema NOMBRE BASE variante(oscuro|claro)
  local nombre="$1" base="$2" var="$3" dir="${ROOTFS_DIR}/usr/share/themes/$1"
  rm -rf "${dir}"
  install -d -m 755 "${dir}/gtk-3.0" "${dir}/gtk-4.0" "${dir}/labwc"
  {
    if [ -n "${base}" ]; then echo "@import url(\"../../${base}/gtk-3.0/gtk.css\");"
    elif [ "${var}" = "oscuro" ]; then echo '@import url("resource:///org/gtk/libgtk/theme/Adwaita/gtk-contained-dark.css");'
    else echo '@import url("resource:///org/gtk/libgtk/theme/Adwaita/gtk-contained.css");'; fi
    cat files/gtk/pro-comun.css "files/gtk/pro-${var}.css"
  } > "${dir}/gtk-3.0/gtk.css"
  {
    if [ -n "${base}" ] && [ -f "${ROOTFS_DIR}/usr/share/themes/${base}/gtk-4.0/gtk.css" ]; then
      echo "@import url(\"../../${base}/gtk-4.0/gtk.css\");"
    fi
    cat files/gtk/pro-comun.css "files/gtk/pro-${var}.css"
  } > "${dir}/gtk-4.0/gtk.css"
  install -m 644 "files/labwc/themerc-${var}" "${dir}/labwc/themerc"
  cat > "${dir}/index.theme" <<EOF
[Desktop Entry]
Type=X-GNOME-Metatheme
Name=${nombre}
Comment=WAWA OS Pro (${var})
Encoding=UTF-8

[X-GNOME-Metatheme]
GtkTheme=${nombre}
IconTheme=${nombre}
EOF
}
crear_tema WAWA-Pro-Oscuro "${BASE_OSCURO}" oscuro
crear_tema WAWA-Pro-Claro "${BASE_CLARO}" claro

# --- 5. Tema por defecto (sistema, /etc/skel y usuario) ---
for d in gtk-3.0 gtk-4.0; do
  install -d -m 755 "${ROOTFS_DIR}/etc/${d}"
  cat > "${ROOTFS_DIR}/etc/${d}/settings.ini" <<EOF
[Settings]
gtk-theme-name=${NOMBRE_DEF}
gtk-icon-theme-name=${NOMBRE_DEF}
gtk-application-prefer-dark-theme=${OSCURO}
EOF
done

install -d -m 755 "${ROOTFS_DIR}/etc/dconf/profile" "${ROOTFS_DIR}/etc/dconf/db/local.d"
printf 'user-db:user\nsystem-db:local\n' > "${ROOTFS_DIR}/etc/dconf/profile/user"
rm -f "${ROOTFS_DIR}/etc/dconf/db/local.d/00-wawa"
cat > "${ROOTFS_DIR}/etc/dconf/db/local.d/00-wawa-pro" <<EOF
[org/gnome/desktop/interface]
gtk-theme='${NOMBRE_DEF}'
icon-theme='${NOMBRE_DEF}'
color-scheme='${ESQUEMA}'
EOF
on_chroot <<'EOF'
if command -v dconf >/dev/null; then dconf update || true; fi
EOF

install -d -m 755 "${ROOTFS_DIR}/var/tmp/wawa-labwc"
install -m 755 "${ROOTFS_DIR}/opt/wawa/app/poner_tema_labwc.py" "${ROOTFS_DIR}/var/tmp/wawa-labwc/"
on_chroot <<EOF
python3 /var/tmp/wawa-labwc/poner_tema_labwc.py ${NOMBRE_DEF} /etc/xdg/labwc/rc.xml /etc/skel/.config/labwc/rc.xml /home/${EST_USER}/.config/labwc/rc.xml
rm -rf /var/tmp/wawa-labwc
EOF

for home in "${ROOTFS_DIR}/etc/skel" "${ROOTFS_DIR}/home/${EST_USER}"; do
  install -d -m 755 "${home}/.config/gtk-3.0" "${home}/.config/gtk-4.0" "${home}/.config/labwc" "${home}/.config/xsettingsd"
  cp "${ROOTFS_DIR}/etc/gtk-3.0/settings.ini" "${home}/.config/gtk-3.0/settings.ini"
  cp "${ROOTFS_DIR}/etc/gtk-4.0/settings.ini" "${home}/.config/gtk-4.0/settings.ini"
  install -m 644 "files/labwc/themerc-${TEMA_DEF}" "${home}/.config/labwc/themerc-override"
  cat > "${home}/.config/xsettingsd/xsettingsd.conf" <<EOF
Net/ThemeName "${NOMBRE_DEF}"
Net/IconThemeName "${NOMBRE_DEF}"
EOF
done

# Fondo por defecto también en la configuración del escritorio (antes de que corra wawa-sesion)
FONDO="/usr/share/wawa/fondos/${WAWA_FONDO_DEFECTO:-01-cordillera-noche.jpg}"
for conf in "${ROOTFS_DIR}"/etc/xdg/pcmanfm/*/desktop-items-*.conf; do
  [ -f "${conf}" ] || continue
  sed -i -E "s|^wallpaper=.*|wallpaper=${FONDO}|; s|^wallpaper_mode=.*|wallpaper_mode=crop|" "${conf}"
  log "Fondo por defecto en ${conf#${ROOTFS_DIR}}"
done

# --- 6. Barra abajo con los accesos Pro (el botón del menú muestra la W) ---
install -m 755 files/barra-pro.py "${ROOTFS_DIR}/opt/wawa/app/barra_pro.py"
on_chroot <<EOF
python3 /opt/wawa/app/barra_pro.py / ${EST_USER}
chown -R ${EST_USER}:${EST_USER} /home/${EST_USER}/.config
EOF

# --- 7. Accesos repetidos que se ocultan del menú (scrcpy ya tiene "Celular Android") ---
install -d -m 755 "${ROOTFS_DIR}/usr/local/share/applications"
for d in scrcpy scrcpy-console; do
  f="${ROOTFS_DIR}/usr/share/applications/${d}.desktop"
  if [ -f "${f}" ]; then
    { cat "${f}"; echo "NoDisplay=true"; } > "${ROOTFS_DIR}/usr/local/share/applications/${d}.desktop"
  fi
done

# --- 8. sudo para el usuario, pero pidiendo la contraseña de ROOT (como en WAWA OS) ---
cat > "${ROOTFS_DIR}/etc/sudoers.d/50-wawa-estudiante" <<EOF
# WAWA OS Pro: el usuario puede usar sudo, pero se le pide la contraseña de root.
Defaults:${EST_USER} rootpw
Defaults:${EST_USER} passprompt="Contraseña de administrador (root): "
Defaults:${EST_USER} badpass_message="Esa no es la contraseña de administrador. Pide ayuda al personal de WAWA."
${EST_USER} ALL=(ALL:ALL) ALL
EOF
chmod 440 "${ROOTFS_DIR}/etc/sudoers.d/50-wawa-estudiante"
on_chroot <<'EOF'
visudo -cf /etc/sudoers.d/50-wawa-estudiante || { echo "ERROR en sudoers; se elimina"; rm -f /etc/sudoers.d/50-wawa-estudiante; }
EOF
