#!/bin/bash -e
# Programas de WAWA OS Pro: oficina, diseño, ciencia, ingeniería, electrónica y programación.
# Para agregar o quitar programas edita files/paquetes-pro.txt (y paquetes-pesados.txt).

install -d -m 755 "${ROOTFS_DIR}/etc/wawa"
grep -vE '^\s*(#|$)' files/paquetes-pro.txt > "${ROOTFS_DIR}/var/tmp/paquetes-pro.txt"
if [ "${WAWA_PAQUETES_PESADOS:-1}" = "1" ]; then
  grep -vE '^\s*(#|$)' files/paquetes-pesados.txt >> "${ROOTFS_DIR}/var/tmp/paquetes-pro.txt"
else
  log "Programas grandes omitidos (WAWA_PAQUETES_PESADOS=0)"
fi

# --- 0. trixie-backports (contrib) para scrcpy 3.x: ver y controlar el celular Android ---
cat > "${ROOTFS_DIR}/etc/apt/sources.list.d/wawa-backports.sources" <<'EOF'
Types: deb
URIs: http://deb.debian.org/debian
Suites: trixie-backports
Components: main contrib
Signed-By: /usr/share/keyrings/debian-archive-keyring.gpg
EOF

# --- 1. Instalación tolerante: un paquete que falte no detiene la construcción ---
on_chroot <<'EOF'
set +e
export DEBIAN_FRONTEND=noninteractive
apt-get update
: > /etc/wawa/paquetes-faltantes.txt
instalar() {   # instalar paquete [--no-install-recommends]
  apt-get install -y $2 "$1"
}
while read -r linea; do
  linea="$(echo "$linea" | xargs)"
  [ -z "$linea" ] && continue
  extra=""
  case "$linea" in "!"*) extra="--no-install-recommends"; linea="${linea#!}";; esac
  hecho=0
  IFS='|' read -ra opciones <<< "$linea"
  for pkg in "${opciones[@]}"; do
    echo ">>> Instalando ${pkg} ${extra}"
    if instalar "$pkg" "$extra"; then hecho=1; break; fi
  done
  if [ "$hecho" = 0 ]; then
    echo "$linea" >> /etc/wawa/paquetes-faltantes.txt
    echo "!!! AVISO: no se pudo instalar $linea"
  fi
done < /var/tmp/paquetes-pro.txt
rm -f /var/tmp/paquetes-pro.txt

# scrcpy: primero la versión nueva de backports; si no, la de trixie (contrib)
apt-get install -y -t trixie-backports scrcpy || apt-get install -y scrcpy || echo "scrcpy" >> /etc/wawa/paquetes-faltantes.txt

echo "=== Paquetes que faltaron ==="
cat /etc/wawa/paquetes-faltantes.txt
exit 0
EOF
log "Paquetes faltantes: $(tr '\n' ' ' < "${ROOTFS_DIR}/etc/wawa/paquetes-faltantes.txt")"

# --- 2. Grabador de pantalla (Botspot Screen Recorder, GPL-3.0), versión fija ---
on_chroot <<EOF
set -e
rm -rf /opt/botspot-screen-recorder
git clone "${WAWA_BSR_REPO}" /opt/botspot-screen-recorder
git -C /opt/botspot-screen-recorder checkout -q "${WAWA_BSR_COMMIT}"
rm -f /opt/botspot-screen-recorder/install.sh
chmod 755 /opt/botspot-screen-recorder/screen-recorder.sh
EOF

# BSR necesita wf-recorder 0.5.0 o superior; si Debian trae uno anterior, se compila aquí.
on_chroot <<'EOF'
set +e
v="$(wf-recorder -v 2>/dev/null | awk '{print $2}')"
if [ -z "$v" ] || dpkg --compare-versions "$v" lt 0.5.0; then
  echo ">>> Compilando wf-recorder (versión instalada: ${v:-ninguna})"
  apt-get install -y libwayland-dev wayland-protocols libavutil-dev libavfilter-dev \
    libavdevice-dev libavcodec-dev libavformat-dev libswscale-dev libpulse-dev \
    libgbm-dev libpipewire-0.3-dev libdrm-dev &&
  rm -rf /tmp/wf-recorder &&
  git clone --depth 1 --branch v0.5.0 https://github.com/ammen99/wf-recorder /tmp/wf-recorder &&
  cd /tmp/wf-recorder && meson setup build --prefix=/usr/local --buildtype=release &&
  ninja -C build && ninja -C build install || echo "wf-recorder" >> /etc/wawa/paquetes-faltantes.txt
  rm -rf /tmp/wf-recorder
fi
exit 0
EOF

install -m 755 files/wawa-captura "${ROOTFS_DIR}/usr/local/bin/wawa-captura"
install -m 644 files/wawa-captura.desktop "${ROOTFS_DIR}/usr/share/applications/wawa-captura.desktop"
install -m 644 files/wawa-grabador.desktop "${ROOTFS_DIR}/usr/share/applications/wawa-grabador.desktop"

# scrcpy: acceso en el menú con nombre claro (el paquete no siempre trae uno)
cat > "${ROOTFS_DIR}/usr/share/applications/wawa-celular.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Celular Android (scrcpy)
Comment=Ver y controlar tu celular Android por cable USB o Wi-Fi
TryExec=scrcpy
Exec=scrcpy
Icon=wawa-celular
Terminal=false
Categories=Utility;
EOF

# --- 3. VS Code: sin aceleración gráfica (más fluido en la Pi 4) y sin telemetría ---
for home in "${ROOTFS_DIR}/etc/skel" "${ROOTFS_DIR}/home/${FIRST_USER_NAME}"; do
  install -d -m 755 "${home}/.vscode" "${home}/.config/Code/User"
  install -m 644 files/vscode-argv.json "${home}/.vscode/argv.json"
  install -m 644 files/vscode-settings.json "${home}/.config/Code/User/settings.json"
done
on_chroot <<EOF
chown -R ${FIRST_USER_NAME}:${FIRST_USER_NAME} /home/${FIRST_USER_NAME}/.vscode /home/${FIRST_USER_NAME}/.config
EOF

# --- 4. Navegadores: privacidad básica ---
install -d -m 755 "${ROOTFS_DIR}/etc/chromium/policies/managed"
cat > "${ROOTFS_DIR}/etc/chromium/policies/managed/wawa.json" <<'EOF'
{
  "DefaultBrowserSettingEnabled": false,
  "MetricsReportingEnabled": false,
  "PasswordManagerEnabled": false
}
EOF

# --- 5. Limpieza para reducir el tamaño de la imagen ---
on_chroot <<'EOF'
apt-get -y autoremove --purge
apt-get clean
rm -rf /tmp/*
EOF
