#!/bin/bash
# WAWA OS Pro 0.0.2: Menú WAWA, Centro de control, Software WAWA, Ajustes, Bienvenida,
# apagado con la W, íconos WAWA en la bandeja de la barra y tema oscuro/claro más robusto.
#
# Lo usan las dos vías, con los mismos archivos:
#   - la construcción de la imagen (stage-pro/08-apps-pro/01-run.sh, dentro del chroot)
#   - el parche sobre un equipo ya grabado (parches/v0.0.2.sh)
#
# Uso: instalar.sh CARPETA_STAGE_PRO USUARIO [build|parche]
set -uo pipefail
SRC="${1:?Falta la carpeta de stage-pro}"; EST="${2:-estudiante}"; MODO="${3:-parche}"
F8="$SRC/08-apps-pro/files"; F7="$SRC/07-tema/files"; F6="$SRC/06-escritorio/files"
APP=/opt/wawa/app
paso() { printf '\n\033[1;35m==> %s\033[0m\n' "$*"; }
aviso() { echo "AVISO: $*"; }

paso "1/9 Componentes: Adwaita oscuro como archivo y paneles flotantes (layer-shell)"
for pkg in gnome-themes-extra gir1.2-gtklayershell-0.1; do
  dpkg -s "$pkg" >/dev/null 2>&1 || DEBIAN_FRONTEND=noninteractive apt-get install -y -q --no-install-recommends "$pkg" \
    || aviso "no se pudo instalar $pkg (se usa una alternativa)"
done

paso "2/9 Programas de WAWA OS Pro (/opt/wawa/app)"
install -d -m 755 "$APP/assets" /usr/local/sbin /etc/wawa /usr/share/wawa/gtk
install -m 644 "$F6"/app/*.py "$F8"/app/*.py "$APP/"
install -m 644 "$F6"/app/assets/*.png "$APP/assets/"
install -m 755 "$F6"/bin/* "$F8"/bin/* /usr/local/bin/
install -m 755 -o root -g root "$F8"/sbin/* /usr/local/sbin/
install -m 644 -o root -g root "$F8/config/software.json" /etc/wawa/software.json
install -m 644 "$F8"/desktop/*.desktop /usr/share/applications/
# "WAWA Apariencia" ahora es Ajustes › Fondo de escritorio: el acceso viejo se oculta
{ grep -v '^NoDisplay=' "$F6/desktop/wawa-apariencia.desktop"; echo "NoDisplay=true"; } > /usr/share/applications/wawa-apariencia.desktop
install -d -m 755 /usr/share/polkit-1/actions
install -m 644 "$F8/polkit/pe.wawa.software.policy" /usr/share/polkit-1/actions/
python3 -m py_compile "$APP"/*.py || aviso "revisar los .py de $APP"

paso "3/9 Temas GTK y de ventanas (oscuro y claro)"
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

paso "4/9 Íconos (W del menú, programas WAWA y bandeja de la barra)"
python3 "$F7/generar_iconos_pro.py" /usr/share/icons "$F7/iconos-wawa"
if command -v gtk-update-icon-cache >/dev/null; then
  for t in WAWA-Pro-Oscuro WAWA-Pro-Claro; do gtk-update-icon-cache -f -q "/usr/share/icons/$t" || true; done
fi

paso "5/9 Apagado con la W en lugar de \"Opciones de apagado\""
for viejo in /usr/bin/pishutdown /usr/bin/lxde-pi-shutdown-helper; do
  if [ -x "$viejo" ] && ! [ -e "$viejo.raspberrypi" ]; then
    dpkg-divert --local --rename --divert "$viejo.raspberrypi" --add "$viejo"
    printf '#!/bin/sh\n# WAWA OS Pro: el original quedó en %s.raspberrypi\nexec /usr/local/bin/wawa-apagar "$@"\n' "$viejo" > "$viejo"
    chmod 755 "$viejo"
    echo "$viejo ahora abre wawa-apagar"
  fi
done

paso "6/9 Barra: la W abre el Menú WAWA; Software WAWA y Centro de control"
install -m 755 "$F7/barra-pro.py" "$APP/barra_pro.py"
python3 "$APP/barra_pro.py" / "$EST"

paso "7/9 Menú ordenado"
install -d -m 755 /usr/local/share/applications /usr/local/share/desktop-directories
for d in scrcpy scrcpy-console gtk3-icon-browser gtk3-demo gtk3-widget-factory; do
  f="/usr/share/applications/$d.desktop"
  [ -f "$f" ] && { grep -v '^NoDisplay=' "$f"; echo "NoDisplay=true"; } > "/usr/local/share/applications/$d.desktop"
done
for f in /usr/share/desktop-directories/*.directory; do
  [ -f "$f" ] || continue
  if grep -q '^Name=Help$' "$f" && ! grep -q '^Name\[es\]=' "$f"; then
    sed 's/^Name=Help$/Name=Help\nName[es]=Ayuda/' "$f" > "/usr/local/share/desktop-directories/$(basename "$f")"
  fi
done

paso "8/9 Ajustes del usuario $EST"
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

paso "9/9 Versión"
if [ -f /etc/wawa/version ]; then
  sed -i 's/^WAWA_OS_VERSION=.*/WAWA_OS_VERSION=0.0.2/' /etc/wawa/version
fi
[ -f /usr/lib/os-release ] && sed -i -E 's/^PRETTY_NAME="WAWA OS Pro [0-9.]+/PRETTY_NAME="WAWA OS Pro 0.0.2/' /usr/lib/os-release
echo "WAWA OS Pro 0.0.2 instalado ($MODO)."
