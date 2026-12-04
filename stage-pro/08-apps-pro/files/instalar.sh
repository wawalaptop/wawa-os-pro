#!/bin/bash
# WAWA OS Pro 0.0.2b: Menú WAWA, Centro de control, Software WAWA, Ajustes, Bienvenida,
# apagado con la W y tema oscuro/claro (0.0.2), más:
#   - Barra WAWA (Waybar) con el Centro de control junto al reloj y respaldo automático a la
#     barra de Raspberry Pi; notificaciones WAWA (mako); avisos de voltaje bajo, USB y
#     actualizaciones; Raspberry Pi Connect fuera de la barra.
#   - Menú WAWA y Centro de control siempre cargados: abren al instante.
#   - Menú ordenado (sin repetidos ni entradas del personal) y nombres en español.
#   - 0.0.2c: elegir la salida de sonido (HDMI 1/2, jack, USB/UAC, Bluetooth) y el micrófono,
#     en Ajustes › Sonido y en el Centro de control; calendario al tocar la fecha y hora.
#
# Lo usan las dos vías, con los mismos archivos:
#   - la construcción de la imagen (stage-pro/08-apps-pro/01-run.sh, dentro del chroot)
#   - el parche sobre un equipo ya grabado (parches/v0.0.2c.sh)
#
# Uso: instalar.sh CARPETA_STAGE_PRO USUARIO [build|parche]
set -uo pipefail
SRC="${1:?Falta la carpeta de stage-pro}"; EST="${2:-estudiante}"; MODO="${3:-parche}"
F8="$SRC/08-apps-pro/files"; F7="$SRC/07-tema/files"; F6="$SRC/06-escritorio/files"
FB="$F8/barra"
APP=/opt/wawa/app
VERSION=0.0.2c
paso() { printf '\n\033[1;35m==> %s\033[0m\n' "$*"; }
aviso() { echo "AVISO: $*"; }

paso "1/11 Componentes: Adwaita oscuro, paneles flotantes, Waybar y notificaciones"
faltan=()
for pkg in gnome-themes-extra gir1.2-gtklayershell-0.1 waybar mako-notifier libnotify-bin pulseaudio-utils iw; do
  dpkg -s "$pkg" >/dev/null 2>&1 || faltan+=("$pkg")
done
if [ "${#faltan[@]}" -gt 0 ]; then
  [ "$MODO" = parche ] && { apt-get update -q || aviso "no se pudo actualizar la lista de programas"; }
  for pkg in "${faltan[@]}"; do
    DEBIAN_FRONTEND=noninteractive apt-get install -y -q --no-install-recommends "$pkg" \
      || aviso "no se pudo instalar $pkg (se usa una alternativa)"
  done
fi

paso "2/11 Programas de WAWA OS Pro (/opt/wawa/app)"
install -d -m 755 "$APP/assets" /usr/local/sbin /etc/wawa /usr/share/wawa/gtk
install -m 644 "$F6"/app/*.py "$F8"/app/*.py "$APP/"
install -m 644 "$F6"/app/assets/*.png "$APP/assets/"
install -m 755 "$F6"/bin/* "$F8"/bin/* /usr/local/bin/
install -m 755 -o root -g root "$F8"/sbin/* /usr/local/sbin/
install -m 755 "$FB/wawa-barra-estado" "$FB/wawa-expulsar" /usr/local/bin/
install -m 755 -o root -g root "$FB/wawa-buscar-actualizaciones" /usr/local/sbin/
install -d -m 755 /etc/xdg/autostart
install -m 644 "$F8/autostart/wawa-residentes.desktop" /etc/xdg/autostart/
install -m 644 -o root -g root "$F8/config/software.json" /etc/wawa/software.json
install -m 644 "$F8"/desktop/*.desktop /usr/share/applications/
# "WAWA Apariencia" ahora es Ajustes › Fondo de escritorio: el acceso viejo se oculta
{ grep -v '^NoDisplay=' "$F6/desktop/wawa-apariencia.desktop"; echo "NoDisplay=true"; } > /usr/share/applications/wawa-apariencia.desktop
install -d -m 755 /usr/share/polkit-1/actions
install -m 644 "$F8/polkit/pe.wawa.software.policy" /usr/share/polkit-1/actions/
# compilado una vez aquí: Python no lo vuelve a compilar al abrir cada ventana
rm -rf "$APP/__pycache__"
python3 -m compileall -q "$APP" || aviso "revisar los .py de $APP"

paso "3/11 Temas GTK y de ventanas (oscuro y claro)"
install -m 644 "$F7/gtk/pro-comun.css" /usr/share/wawa/gtk/pro-acentos.css
base_claro=""
for c in PiXtrix PiXflat; do [ -f "/usr/share/themes/$c/gtk-3.0/gtk.css" ] && { base_claro=$c; break; }; done
for var in oscuro claro; do
  if [ "$var" = oscuro ]; then nombre=WAWA-Pro-Oscuro; else nombre=WAWA-Pro-Claro; fi
  dir="/usr/share/themes/$nombre"
  install -d -m 755 "$dir/gtk-3.0" "$dir/gtk-4.0" "$dir/labwc"
  if [ "$var" = oscuro ]; then
    if [ -f /usr/share/themes/Adwaita-dark/gtk-3.0/gtk.css ]; then imp='@import url("../../Adwaita-dark/gtk-3.0/gtk.css");'
    else imp='@import url("resource:///org/gtk/libgtk/theme/Adwaita/gtk-contained-dark.css");'; fi
  else
    if [ -n "$base_claro" ]; then imp="@import url(\"../../$base_claro/gtk-3.0/gtk.css\");"
    else imp='@import url("resource:///org/gtk/libgtk/theme/Adwaita/gtk-contained.css");'; fi
  fi
  { echo "$imp"; cat "$F7/gtk/pro-comun.css" "$F7/gtk/pro-$var.css"; } > "$dir/gtk-3.0/gtk.css"
  cp "$dir/gtk-3.0/gtk.css" "$dir/gtk-3.0/gtk-dark.css"
  cat "$F7/gtk/pro-comun.css" "$F7/gtk/pro-$var.css" > "$dir/gtk-4.0/gtk.css"
  install -m 644 "$F7/labwc/themerc-$var" "$dir/labwc/themerc"
  printf '[Desktop Entry]\nType=X-GNOME-Metatheme\nName=%s\nEncoding=UTF-8\n\n[X-GNOME-Metatheme]\nGtkTheme=%s\nIconTheme=%s\n' \
    "$nombre" "$nombre" "$nombre" > "$dir/index.theme"
  echo "$nombre: $imp"
done

paso "4/11 Íconos (W del menú, programas WAWA, bandeja y Barra WAWA)"
python3 "$F7/generar_iconos_pro.py" /usr/share/icons "$F7/iconos-wawa"
python3 "$F7/generar_iconos_barra.py" /usr/share/wawa/barra
if command -v gtk-update-icon-cache >/dev/null; then
  for t in WAWA-Pro-Oscuro WAWA-Pro-Claro; do gtk-update-icon-cache -f -q "/usr/share/icons/$t" || true; done
fi

paso "5/11 Apagado con la W en lugar de \"Opciones de apagado\""
for viejo in /usr/bin/pishutdown /usr/bin/lxde-pi-shutdown-helper; do
  if [ -x "$viejo" ] && ! [ -e "$viejo.raspberrypi" ]; then
    dpkg-divert --local --rename --divert "$viejo.raspberrypi" --add "$viejo"
    printf '#!/bin/sh\n# WAWA OS Pro: el original quedó en %s.raspberrypi\nexec /usr/local/bin/wawa-apagar "$@"\n' "$viejo" > "$viejo"
    chmod 755 "$viejo"
    echo "$viejo ahora abre wawa-apagar"
  fi
done

paso "6/11 Barra clásica de Raspberry Pi (respaldo): W con el Menú WAWA, sin Raspberry Pi Connect"
install -m 755 "$F7/barra-pro.py" "$APP/barra_pro.py"
python3 "$APP/barra_pro.py" / "$EST"

paso "7/11 Barra WAWA (Waybar), con respaldo a la clásica"
# /usr/bin/wf-panel-pi pasa a ser panel-wawa, que elige la barra; el original queda en .real
if [ -x /usr/bin/wf-panel-pi ] || [ -x /usr/bin/wf-panel-pi.real ]; then
  if ! dpkg-divert --list /usr/bin/wf-panel-pi | grep -q wf-panel-pi.real; then
    dpkg-divert --local --rename --divert /usr/bin/wf-panel-pi.real --add /usr/bin/wf-panel-pi
  fi
  install -m 755 "$FB/panel-wawa" /usr/bin/wf-panel-pi
  if command -v waybar >/dev/null; then
    [ -f /etc/wawa/barra ] || echo wawa > /etc/wawa/barra
    echo "Barra WAWA lista (preferida: $(cat /etc/wawa/barra)). Cambiar: Ajustes › General o  wawa-barra clasica"
  else
    echo clasica > /etc/wawa/barra
    aviso "Waybar no se pudo instalar: se mantiene la barra clásica"
  fi
else
  aviso "no se encontró wf-panel-pi; la Barra WAWA no se activa"
fi

paso "8/11 Menú ordenado: sin repetidos, sin entradas del personal y en español"
install -d -m 755 /usr/local/share/applications /usr/local/share/desktop-directories
python3 "$F7/ordenar_menu.py" /usr/share/applications /usr/local/share/applications
for f in /usr/share/desktop-directories/*.directory; do
  [ -f "$f" ] || continue
  if grep -q '^Name=Help$' "$f" && ! grep -q '^Name\[es\]=' "$f"; then
    sed 's/^Name=Help$/Name=Help\nName[es]=Ayuda/' "$f" > "/usr/local/share/desktop-directories/$(basename "$f")"
  fi
done

paso "9/11 Aviso de actualizaciones (temporizador del sistema)"
install -m 644 "$FB/wawa-actualizaciones.service" "$FB/wawa-actualizaciones.timer" /etc/systemd/system/
install -d -m 755 /var/lib/wawa
[ -f /var/lib/wawa/actualizaciones ] || echo 0 > /var/lib/wawa/actualizaciones
chmod 644 /var/lib/wawa/actualizaciones
if [ "$MODO" = parche ]; then
  systemctl daemon-reload && systemctl enable --now wawa-actualizaciones.timer || aviso "no se activó el temporizador"
else
  systemctl enable wawa-actualizaciones.timer || aviso "no se activó el temporizador"
fi

paso "10/11 Ajustes del usuario $EST"
H="/home/$EST"
if [ -d "$H" ]; then
  for v in gtk-3.0 gtk-4.0; do
    install -d -m 755 "$H/.config/$v" /etc/skel/.config/$v
    install -m 644 /usr/share/wawa/gtk/pro-acentos.css "$H/.config/$v/gtk.css"
    install -m 644 /usr/share/wawa/gtk/pro-acentos.css "/etc/skel/.config/$v/gtk.css"
    # oscuro preferido para programas que lo respetan (se ajusta solo al cambiar de tema)
    for ini in "$H/.config/$v/settings.ini" "/etc/skel/.config/$v/settings.ini" "/etc/$v/settings.ini"; do
      [ -f "$ini" ] && ! grep -q '^gtk-application-prefer-dark-theme' "$ini" && \
        sed -i '/^\[Settings\]/a gtk-application-prefer-dark-theme=true' "$ini"
    done
  done
  chown -R "$EST:$EST" "$H/.config"
fi

paso "11/11 Versión"
if [ -f /etc/wawa/version ]; then
  sed -i "s/^WAWA_OS_VERSION=.*/WAWA_OS_VERSION=$VERSION/" /etc/wawa/version
fi
[ -f /usr/lib/os-release ] && sed -i -E "s/^PRETTY_NAME=\"WAWA OS Pro [0-9.]+[a-z]?/PRETTY_NAME=\"WAWA OS Pro $VERSION/" /usr/lib/os-release
echo "WAWA OS Pro $VERSION instalado ($MODO)."
