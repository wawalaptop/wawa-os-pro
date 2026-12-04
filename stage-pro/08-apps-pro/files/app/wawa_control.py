#!/usr/bin/env python3
"""Centro de control de WAWA OS Pro (maqueta v5): se abre desde la píldora de la Barra WAWA,
abajo a la derecha. Con --residente queda cargado y abre al instante (wawa-control).

Baldosas: Wi-Fi, Red mesh, EDUCAT IA, Bluetooth, Modo oscuro y Micrófono.
Deslizadores de brillo (si la pantalla lo permite) y volumen, tarjeta de batería y
notificaciones. Tocar una baldosa la enciende o apaga; la flecha › abre la lista
(redes Wi-Fi, dispositivos Bluetooth). Sin contraseña: nmcli, bluetoothctl y wpctl.
"""
import datetime
import glob
import os
import re
import socket
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wawa_pro_ui as ui  # noqa: E402
import wawa_audio as au  # noqa: E402
from gi.repository import Gio, GLib, Gtk  # noqa: E402

APP = os.path.dirname(os.path.abspath(__file__))
DIAS = ["lun.", "mar.", "mié.", "jue.", "vie.", "sáb.", "dom."]
MESES = ["ene.", "feb.", "mar.", "abr.", "may.", "jun.", "jul.", "ago.", "sep.", "oct.", "nov.", "dic."]


# ---------------------------------------------------------------- consultas
def wifi_estado():
    _, radio = ui.correr("nmcli", "-t", "radio", "wifi")
    enc = radio.strip().startswith("enabled")
    redes, actual = [], ""
    if enc:
        _, out = ui.correr("nmcli", "-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY", "dev", "wifi", "list", timeout=20)
        vistas = set()
        for linea in out.splitlines():
            p = re.split(r"(?<!\\):", linea)
            if len(p) < 4 or not p[1] or p[1] in vistas:
                continue
            ssid = p[1].replace("\\:", ":")
            vistas.add(p[1])
            if p[0].strip() == "*":
                actual = ssid
            redes.append((ssid, int(p[2] or 0), p[3] not in ("", "--")))
        redes.sort(key=lambda r: (r[0] != actual, -r[1]))
    return enc, actual, redes[:14]


def bt_estado():
    _, out = ui.correr("bluetoothctl", "show")
    enc = "Powered: yes" in out
    disp = []
    if enc:
        _, lista = ui.correr("bluetoothctl", "devices", "Paired")
        if "Missing" in lista or "Invalid" in lista or not lista.strip():
            _, lista = ui.correr("bluetoothctl", "paired-devices")
        for l in lista.splitlines():
            m = re.match(r"Device ([0-9A-F:]{17}) (.+)", l.strip())
            if m:
                _, info = ui.correr("bluetoothctl", "info", m.group(1))
                disp.append((m.group(1), m.group(2), "Connected: yes" in info))
    return enc, disp


def sonido():
    _, out = ui.correr("wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@")
    m = re.search(r"([0-9.]+)", out)
    _, mic = ui.correr("wpctl", "get-volume", "@DEFAULT_AUDIO_SOURCE@")
    return (float(m.group(1)) if m else 0.5), "MUTED" in out, "MUTED" in mic, "Volume" in mic


def brillo():
    """(ruta, actual, máximo) de la pantalla si se puede regular sin root; si no, None."""
    for d in glob.glob("/sys/class/backlight/*"):
        try:
            if os.access(os.path.join(d, "brightness"), os.W_OK):
                return d, int(open(os.path.join(d, "brightness")).read()), int(open(os.path.join(d, "max_brightness")).read())
        except (OSError, ValueError):
            pass
    return None


def bateria():
    """(porcentaje, cargando) del PiSugar (pisugar-server, puerto 8423) o None."""
    try:
        with socket.create_connection(("127.0.0.1", 8423), timeout=0.5) as s:
            s.sendall(b"get battery\n")
            pct = re.search(r"battery:\s*([0-9.]+)", s.recv(128).decode(errors="ignore"))
            s.sendall(b"get battery_power_plugged\n")
            enchufado = "true" in s.recv(128).decode(errors="ignore")
            return (round(float(pct.group(1))), enchufado) if pct else None
    except OSError:
        return None


def voltaje():
    """(bajo_ahora, hubo_desde_que_encendio) según el firmware de la Raspberry Pi."""
    t = os.environ.get("WAWA_THROTTLED", "")   # para probar el aviso
    try:
        t = t or open("/sys/devices/platform/soc/soc:firmware/get_throttled").read().strip()
    except OSError:
        _, out = ui.correr("vcgencmd", "get_throttled", timeout=3)
        t = out.split("=")[-1].strip() if "=" in out else ""
    try:
        v = int(t, 16)
    except ValueError:
        return False, False
    return bool(v & 0x1), bool(v & 0x10000)


def notificaciones():
    """Historial de mako (las notificaciones ya vistas): [(id, app, título, texto)], más reciente primero."""
    lista = []
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        r = bus.call_sync("org.freedesktop.Notifications", "/fr/emersion/Mako", "fr.emersion.Mako", "ListHistory",
                          None, GLib.VariantType.new("(aa{sv})"), Gio.DBusCallFlags.NONE, 1500, None)
        for d in r.unpack()[0]:
            lista.append((int(d.get("id", 0)), d.get("app-name", ""), d.get("summary", ""), d.get("body", "")))
    except Exception:
        _, out = ui.correr("makoctl", "history", timeout=3)
        actual = None
        for linea in out.splitlines():
            m = re.match(r"Notification (\d+): (.*)", linea)
            if m:
                actual = [int(m.group(1)), "", m.group(2), ""]
                lista.append(actual)
            elif actual and linea.strip().startswith("App name:"):
                actual[1] = linea.split(":", 1)[1].strip()
        lista = [tuple(x) for x in lista]
    lista.sort(key=lambda x: -x[0])
    return lista


def avisar_barra(senal):
    """Pide a la Barra WAWA que actualice un ícono (8 volumen, 9 Wi-Fi, 12 campana)."""
    ui.lanzar("pkill", f"-RTMIN+{senal}", "-x", "waybar")


def mesh_estado():
    """La red mesh llega en la 0.0.3: hoy solo se avisa si el servicio existe."""
    if os.path.exists("/etc/meshtasticd/config.yaml"):
        return True, "radio lista"
    return False, "sin radio"


def educat_estado():
    modo = "auto"
    try:
        for l in open("/etc/wawa/educat-ia.env"):
            if l.startswith("IA_MODO="):
                modo = l.split("=", 1)[1].strip().strip('"')
    except OSError:
        pass
    return {"auto": "automático", "local": "modo local", "en-linea": "en línea"}.get(modo, modo)


# ---------------------------------------------------------------- panel
class Centro:
    def __init__(self, residente=False):
        self.dialogo = False
        self.residente = residente
        self._oculto_en = 0.0
        self.win = ui.ventana("Centro de control", 384, 560, "wawa-control")
        flotante = ui.panel_flotante(self.win, derecha=True, abajo=True, margen=8)
        if not flotante:
            self.win.set_default_size(400, 640)
        ui.cerrar_al_salir(self.win, guardia=lambda: self.dialogo, cerrar=self.ocultar)
        if residente:
            self.win.connect("delete-event", lambda *_: (self.ocultar(), True)[1])
        else:
            self.win.connect("destroy", Gtk.main_quit)
        self.win.set_size_request(384, -1)

        self.pila = Gtk.Stack()
        self.pila.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT_RIGHT)
        # en pantallas bajas el panel se desplaza en lugar de salirse por arriba
        desl = Gtk.ScrolledWindow()
        desl.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        desl.set_propagate_natural_height(True)
        try:
            alto = self.win.get_screen().get_display().get_monitor(0).get_geometry().height
        except Exception:
            alto = 768
        self._alto_max = max(400, alto - 70)
        desl.set_max_content_height(self._alto_max)
        desl.add(self.pila)
        self.desl = desl
        self.win.add(desl)
        self.pila.add_named(self._principal(), "principal")
        self.pila.add_named(self._detalle(), "detalle")
        self._ignorar = False
        self._vol_pendiente = None
        self.win.get_child().show_all()
        self.fila_brillo.hide()

    # -------- página principal (maqueta)
    def _principal(self):
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        for m in ("start", "end", "top", "bottom"):
            getattr(caja, "set_margin_" + m)(16)
        cab = Gtk.Box()
        cab.pack_start(ui.etiqueta("Centro de control", "titulo"), True, True, 0)
        self.fecha = ui.etiqueta("", "suave", "chico")
        cab.pack_end(self.fecha, False, False, 0)
        caja.pack_start(cab, False, False, 0)

        rejilla = Gtk.Grid(column_spacing=8, row_spacing=8, column_homogeneous=True)
        self.b_wifi = self._baldosa("network-wireless", "Wi-Fi", lambda *_: self._ver_wifi(), True)
        self.b_mesh = self._baldosa("wawa-mesh", "Red mesh", None)
        self.b_educat = self._baldosa("wawa-educat-ia", "EDUCAT IA", lambda *_: self._abrir("/usr/local/bin/wawa-educat-ia"))
        self.b_bt = self._baldosa("bluetooth", "Bluetooth", lambda *_: self._ver_bt(), True)
        self.b_oscuro = self._baldosa("weather-clear-night", "Modo oscuro", self._tocar_oscuro)
        self.b_mic = self._baldosa("audio-input-microphone", "Micrófono", self._tocar_mic)
        for i, b in enumerate((self.b_wifi, self.b_mesh, self.b_educat, self.b_bt, self.b_oscuro, self.b_mic)):
            rejilla.attach(b["raiz"], i % 3, i // 3, 1, 1)
        caja.pack_start(rejilla, False, False, 0)

        t = ui.clases(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12), "tarjeta")
        self.fila_brillo, self.brillo = self._deslizador("display-brightness", t)
        self.fila_vol, self.vol = self._deslizador("audio-volume-high", t)
        mas = ui.boton("›", "plano")
        mas.set_tooltip_text("Elegir por dónde sale el sonido")
        mas.connect("clicked", lambda *_: self._ver_sonido())
        self.fila_vol.pack_end(mas, False, False, 0)
        self.vol_salida = ui.etiqueta("", "suave", "chico", wrap=False)
        self.vol_salida.set_ellipsize(3)
        t.pack_start(self.vol_salida, False, False, 0)
        self.brillo.connect("value-changed", self._cambiar_brillo)
        self.vol.connect("value-changed", self._cambiar_vol)
        caja.pack_start(t, False, False, 0)

        self.t_energia = t = ui.clases(Gtk.Box(spacing=14), "tarjeta")
        self.anillo = Gtk.DrawingArea()
        self.anillo.set_size_request(46, 46)
        self.anillo.connect("draw", self._dibujar_anillo)
        self.pct = None
        t.pack_start(self.anillo, False, False, 0)
        tx = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        tx.set_valign(Gtk.Align.CENTER)
        self.bat_tit = ui.etiqueta("Energía", "negrita")
        self.bat_sub = ui.etiqueta("…", "suave")
        tx.pack_start(self.bat_tit, False, False, 0)
        tx.pack_start(self.bat_sub, False, False, 0)
        t.pack_start(tx, True, True, 0)
        caja.pack_start(t, False, False, 0)

        fila = Gtk.Box()
        fila.pack_start(ui.etiqueta("NOTIFICACIONES", "seccion"), True, True, 0)
        caja.pack_start(fila, False, False, 0)
        self.notis = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        caja.pack_start(self.notis, False, False, 0)

        accesos = Gtk.Box(spacing=8, homogeneous=True)
        for texto, icono, cmd in (("Software", "wawa-software", "/usr/local/bin/wawa-software"),
                                  ("Ajustes", "preferences-system", "/usr/local/bin/wawa-ajustes"),
                                  ("Apagar", "system-shutdown", "/usr/local/bin/wawa-apagar")):
            b = ui.clases(Gtk.Button(), "plano")
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            v.pack_start(ui.icono_app(icono, 26), False, False, 0)
            v.pack_start(ui.etiqueta(texto, "chico", xalign=0.5), False, False, 0)
            b.add(v)
            b.connect("clicked", lambda _b, c=cmd: self._abrir(c))
            accesos.pack_start(b, True, True, 0)
        caja.pack_end(accesos, False, False, 0)
        return caja

    def _baldosa(self, icono, nombre, al_tocar, al_ver=None):
        boton = ui.clases(Gtk.Button(), "baldosa")
        boton.set_size_request(118, 96)
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        arriba = Gtk.Box()
        img = Gtk.Image.new_from_icon_name(icono + "-symbolic", Gtk.IconSize.LARGE_TOOLBAR)
        arriba.pack_start(img, False, False, 0)
        flecha = None
        if al_ver:
            flecha = Gtk.Label(label="›")
            arriba.pack_end(flecha, False, False, 0)
        v.pack_start(arriba, False, False, 0)
        titulo = ui.etiqueta(nombre, "negrita", wrap=False)
        estado = ui.etiqueta("…", "chico", wrap=False)
        estado.set_ellipsize(3)
        v.pack_start(titulo, False, False, 0)
        v.pack_start(estado, False, False, 0)
        boton.add(v)
        if al_tocar:
            boton.connect("clicked", al_tocar)
        return {"raiz": boton, "estado": estado}

    def _encendida(self, b, color, on, texto):
        for c in ("on-mag", "on-ver", "on-mor"):
            ui.quitar_clase(b["raiz"], c)
        if on:
            ui.clases(b["raiz"], color)
        b["estado"].set_text(texto)

    def _deslizador(self, icono, padre):
        fila = Gtk.Box(spacing=12)
        fila.pack_start(Gtk.Image.new_from_icon_name(icono + "-symbolic", Gtk.IconSize.MENU), False, False, 0)
        esc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        esc.set_draw_value(False)
        fila.pack_start(esc, True, True, 0)
        num = ui.etiqueta("", "suave", "chico")
        num.set_width_chars(5)
        esc.connect("value-changed", lambda e: num.set_text(f"{int(e.get_value())} %"))
        fila.pack_start(num, False, False, 0)
        padre.pack_start(fila, False, False, 0)
        return fila, esc

    def _dibujar_anillo(self, area, cr):
        w, h = area.get_allocated_width(), area.get_allocated_height()
        r = min(w, h) / 2 - 3
        oscuro = ui.tema_actual() != "claro"
        cr.set_line_width(6)
        cr.set_source_rgba(*((0.23, 0.21, 0.2, 1) if oscuro else (0.93, 0.9, 0.86, 1)))
        cr.arc(w / 2, h / 2, r, 0, 6.2832)
        cr.stroke()
        if self.pct == -1:   # voltaje bajo: rayo amarillo
            cr.set_source_rgb(0.988, 0.741, 0.114)
            cx, cy = w / 2, h / 2
            for i, (x, y) in enumerate(((2, -10), (-6, 1), (0, 1), (-2, 10), (6, -1), (0, -1))):
                (cr.move_to if i == 0 else cr.line_to)(cx + x, cy + y)
            cr.close_path()
            cr.fill()
            return
        if self.pct is not None:
            cr.set_source_rgb(0.537, 0.733, 0.376)
            cr.arc(w / 2, h / 2, r, -1.5708, -1.5708 + 6.2832 * self.pct / 100)
            cr.stroke()
            texto = f"{self.pct}%"
        else:   # sin batería: un rayo (enchufado)
            cr.set_source_rgb(0.537, 0.733, 0.376)
            cx, cy = w / 2, h / 2
            for i, (x, y) in enumerate(((2, -9), (-5, 1), (0, 1), (-2, 9), (5, -1), (0, -1))):
                (cr.move_to if i == 0 else cr.line_to)(cx + x, cy + y)
            cr.close_path()
            cr.fill()
            return
        cr.set_source_rgba(*((0.96, 0.93, 0.9, 1) if oscuro else (0.18, 0.16, 0.15, 1)))
        cr.select_font_face("Sans", 0, 1)
        cr.set_font_size(11)
        ext = cr.text_extents(texto)
        cr.move_to(w / 2 - ext.width / 2 - ext.x_bearing, h / 2 + ext.height / 2)
        cr.show_text(texto)

    # -------- página de detalle (listas)
    def _detalle(self):
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        for m in ("start", "end", "top", "bottom"):
            getattr(caja, "set_margin_" + m)(16)
        cab = Gtk.Box(spacing=8)
        atras = ui.boton("‹ Volver", "plano")
        atras.connect("clicked", lambda *_: self.pila.set_visible_child_name("principal"))
        cab.pack_start(atras, False, False, 0)
        self.det_titulo = ui.etiqueta("", "titulo")
        cab.pack_start(self.det_titulo, True, True, 0)
        caja.pack_start(cab, False, False, 0)
        fila = ui.clases(Gtk.Box(spacing=10), "tarjeta")
        self.det_fila = fila
        self.det_estado = ui.etiqueta("", "suave")
        fila.pack_start(self.det_estado, True, True, 0)
        self.det_sw = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.det_sw.connect("state-set", self._det_cambiar)
        fila.pack_end(self.det_sw, False, False, 0)
        caja.pack_start(fila, False, False, 0)
        self.det_tipo = None
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.det_lista = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        scroll.add(self.det_lista)
        caja.pack_start(scroll, True, True, 0)
        self.det_extra = Gtk.Box(spacing=8)
        caja.pack_end(self.det_extra, False, False, 0)
        return caja

    def _det_cambiar(self, _sw, estado):
        if self._ignorar:
            return False
        if self.det_tipo == "wifi":
            self.det_estado.set_text("Encendiendo…" if estado else "Apagando…")
            ui.en_segundo_plano(lambda: ui.correr("nmcli", "radio", "wifi", "on" if estado else "off"),
                                lambda _r: (avisar_barra(9), GLib.timeout_add(2500, lambda: (self._recargar_det(), False)[1])))
        elif self.det_tipo == "bt":
            def cambiar():
                if estado:
                    ui.correr("rfkill", "unblock", "bluetooth")
                return ui.correr("bluetoothctl", "power", "on" if estado else "off")
            ui.en_segundo_plano(cambiar, lambda _r: GLib.timeout_add(1200, lambda: (self._recargar_det(), False)[1]))
        return False

    def _recargar_det(self):
        f = wifi_estado if self.det_tipo == "wifi" else bt_estado
        destino = self._pintar_wifi if self.det_tipo == "wifi" else self._pintar_bt
        ui.en_segundo_plano(f, lambda r: (destino(r), self._ver_wifi() if self.det_tipo == "wifi" else self._ver_bt()))

    def _det_abrir(self, titulo, estado, tipo=None, encendido=False):
        self.det_tipo = tipo
        self._ignorar = True
        self.det_sw.set_active(encendido)
        self._ignorar = False
        self.det_titulo.set_text(titulo)
        self.det_estado.set_text(estado)
        self.det_sw.set_visible(tipo in ("wifi", "bt"))
        for h in self.det_lista.get_children() + self.det_extra.get_children():
            h.destroy()
        self.pila.set_visible_child_name("detalle")

    def _fila(self, texto, derecha, al_tocar):
        b = ui.clases(Gtk.Button(), "tarjeta")
        f = Gtk.Box(spacing=8)
        f.pack_start(ui.etiqueta(texto, wrap=False), True, True, 0)
        f.pack_end(ui.etiqueta(derecha, "suave", wrap=False), False, False, 0)
        b.add(f)
        b.connect("clicked", al_tocar)
        self.det_lista.pack_start(b, False, False, 0)

    # -------- carga
    def cargar(self):
        ui.en_segundo_plano(wifi_estado, self._pintar_wifi)
        ui.en_segundo_plano(bt_estado, self._pintar_bt)
        ui.en_segundo_plano(lambda: (sonido(), brillo(), bateria()), self._pintar_resto)
        ui.en_segundo_plano(notificaciones, self._pintar_notis)
        ui.en_segundo_plano(au.salidas, self._pintar_salida)
        self._volt = voltaje()
        ahora = datetime.datetime.now()
        self.fecha.set_text(f"{DIAS[ahora.weekday()]} {ahora.day} {MESES[ahora.month - 1]} · {ahora:%H:%M}")
        on, txt = mesh_estado()
        self._encendida(self.b_mesh, "on-ver", on, txt)
        self.b_mesh["raiz"].set_sensitive(on)
        self._encendida(self.b_educat, "on-mor", True, educat_estado())
        oscuro = ui.tema_actual() != "claro"
        self._encendida(self.b_oscuro, "on-mag", oscuro, "activado" if oscuro else "desactivado")

    def _ajustar_alto(self):
        """El panel toma la altura de su contenido, sin pasar del alto de la pantalla."""
        _, natural = self.pila.get_preferred_height()
        self.desl.set_min_content_height(min(natural, self._alto_max))
        return False

    def _pintar_salida(self, r):
        activa = next((x for x in r if x["activa"]), None) if isinstance(r, list) else None
        self.vol_salida.set_text(f"Sale por: {activa['nombre']}" if activa else "Elige por dónde sale el sonido  ›")

    # -------- sonido: elegir salida y micrófono
    def _ver_sonido(self):
        self._det_abrir("Sonido", "Elige por dónde sale el sonido", "sonido")
        self.det_lista.pack_start(ui.etiqueta("Cargando…", "suave"), False, False, 0)
        probar = ui.boton("Probar sonido", "primario")
        probar.connect("clicked", lambda *_: au.probar_sonido())
        self.det_extra.pack_start(probar, True, True, 0)
        self.det_lista.show_all()
        self.det_extra.show_all()
        ui.en_segundo_plano(lambda: (au.salidas(), au.entradas()), self._pintar_sonido)

    def _pintar_sonido(self, r):
        if self.det_tipo != "sonido":
            return
        sal, ent = r if isinstance(r, tuple) else ([], [])
        for h in self.det_lista.get_children():
            h.destroy()
        self.det_lista.pack_start(ui.etiqueta("SALIDA", "seccion"), False, False, 2)
        if not sal:
            self.det_lista.pack_start(ui.etiqueta("No se encontró ninguna salida de sonido.", "suave"), False, False, 0)
        for it in sal:
            self._fila(it["nombre"], "✓ En uso" if it["activa"] else "Usar", lambda _b, x=it: self._elegir_salida(x))
        self.det_lista.pack_start(ui.etiqueta("MICRÓFONO", "seccion"), False, False, 8)
        if not ent:
            self.det_lista.pack_start(ui.etiqueta("No hay micrófono conectado.", "suave"), False, False, 0)
        for it in ent:
            self._fila(it["nombre"], "✓ En uso" if it["activa"] else "Usar", lambda _b, x=it: self._elegir_entrada(x))
        self.det_lista.show_all()
        GLib.idle_add(self._ajustar_alto)

    def _elegir_salida(self, item):
        self.det_estado.set_text(f"Cambiando a {item['nombre']}…")

        def fin(ok):
            self.det_estado.set_text(f"El sonido sale por {item['nombre']}" if ok is True
                                     else "No se pudo usar esa salida")
            if ok is True:
                au.probar_sonido()
            avisar_barra(8)
            self._ver_sonido()
            ui.en_segundo_plano(au.salidas, self._pintar_salida)
        ui.en_segundo_plano(lambda: au.elegir_salida(item), fin)

    def _elegir_entrada(self, item):
        ui.en_segundo_plano(lambda: au.elegir_entrada(item), lambda _r: self._ver_sonido())

    def _pintar_notis(self, r):
        for h in self.notis.get_children():
            h.destroy()
        lista = r if isinstance(r, list) else []
        if not lista:
            vacio = ui.clases(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4), "tarjeta")
            vacio.pack_start(ui.etiqueta("Sin notificaciones nuevas", "negrita"), False, False, 0)
            vacio.pack_start(ui.etiqueta("Aquí aparecerán los avisos del sistema, de EDUCAT IA y de la red mesh.",
                                         "suave", max_chars=40), False, False, 0)
            self.notis.pack_start(vacio, False, False, 0)
        for _id, app, titulo, texto in lista[:2]:
            t = ui.clases(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2), "tarjeta")
            t.pack_start(ui.etiqueta(titulo or app or "Aviso", "negrita", max_chars=40), False, False, 0)
            if texto or app:
                t.pack_start(ui.etiqueta(texto or app, "suave", max_chars=44), False, False, 0)
            self.notis.pack_start(t, False, False, 0)
        self.notis.show_all()
        GLib.idle_add(self._ajustar_alto)
        # quedan como vistas: la campana de la barra deja de marcar nuevas
        try:
            todas = [x[0] for x in lista]
            _, act = ui.correr("makoctl", "list", timeout=2)
            todas += [int(m) for m in re.findall(r"^Notification (\d+):", act, re.M)]
            if todas:
                os.makedirs(os.path.expanduser("~/.cache/wawa"), exist_ok=True)
                with open(os.path.expanduser("~/.cache/wawa/notis-vistas"), "w") as f:
                    f.write(str(max(todas)))
                avisar_barra(12)
        except Exception:
            pass

    def _pintar_wifi(self, r):
        if isinstance(r, Exception):
            return self._encendida(self.b_wifi, "on-mag", False, "sin datos")
        enc, actual, redes = r
        self.redes = redes
        self._encendida(self.b_wifi, "on-mag", enc, actual or ("sin conexión" if enc else "apagado"))

    def _pintar_bt(self, r):
        if isinstance(r, Exception):
            return self._encendida(self.b_bt, "on-mag", False, "sin datos")
        enc, disp = r
        self.disp = disp
        con = [n for _, n, c in disp if c]
        self._encendida(self.b_bt, "on-mag", enc, con[0] if con else ("encendido" if enc else "apagado"))

    def _pintar_resto(self, r):
        if isinstance(r, Exception):
            return
        (vol, mudo, mic_mudo, hay_mic), bri, bat = r
        self._ignorar = True
        self.vol.set_value(0 if mudo else round(vol * 100))
        self._bri = bri
        self.fila_brillo.set_visible(bri is not None)
        if bri:
            self.brillo.set_value(round(bri[1] * 100 / max(1, bri[2])))
        self._ignorar = False
        self._encendida(self.b_mic, "on-mag", hay_mic and not mic_mudo,
                        "sin micrófono" if not hay_mic else ("apagado" if mic_mudo else "activo"))
        bajo, hubo = getattr(self, "_volt", (False, False))
        ui.quitar_clase(self.t_energia, "aviso")
        if bajo:
            self.pct = -1
            ui.clases(self.t_energia, "aviso")
            self.bat_tit.set_text("Voltaje bajo")
            self.bat_sub.set_text("La Raspberry Pi recibe menos energía de la que necesita. Usa un cargador de "
                                  "5,1 V y 3 A con cables cortos y gruesos.")
        elif bat:
            self.pct = bat[0]
            self.bat_tit.set_text("Batería · cargando" if bat[1] else "Batería")
            horas = max(0.5, bat[0] / 100 * 4)
            self.bat_sub.set_text(f"Unas {horas:.0f} h de uso" if not bat[1] else "Conectada a la corriente")
        else:
            self.pct = None
            self.bat_tit.set_text("Conectado a la corriente")
            self.bat_sub.set_text("Sin batería detectada")
        if hubo and not bajo:
            self.bat_sub.set_text(self.bat_sub.get_text() + ". Desde que se encendió hubo voltaje bajo: "
                                  "revisa el cargador y los cables.")
        self.bat_sub.set_max_width_chars(36)
        self.anillo.queue_draw()

    # -------- acciones
    def _ver_wifi(self):
        enc = "on-mag" in self.b_wifi["raiz"].get_style_context().list_classes()
        self._det_abrir("Wi-Fi", "Elige una red" if enc else "Apagado", "wifi", enc)
        for ssid, senal, segura in getattr(self, "redes", []):
            barras = "▂▄▆█"[: max(1, min(4, senal // 25 + 1))]
            self._fila(ssid, barras + (" · 🔒" if segura else ""), lambda _b, s=ssid, g=segura: self._conectar(s, g))
        if not getattr(self, "redes", []):
            self.det_estado.set_text("Apagado" if not enc else "Buscando redes…")
        self.det_lista.show_all()

    def _conectar(self, ssid, segura):
        clave = None
        if segura:
            _, conocidas = ui.correr("nmcli", "-t", "-f", "NAME", "connection", "show")
            if ssid not in conocidas.splitlines():
                clave = self._pedir_clave(ssid)
                if clave is None:
                    return
        self.det_estado.set_text(f"Conectando a {ssid}…")
        cmd = ["nmcli", "dev", "wifi", "connect", ssid] + (["password", clave] if clave else [])

        def fin(r):
            ok = isinstance(r, tuple) and r[0] == 0
            self.det_estado.set_text(f"Conectado a {ssid}" if ok else "No se pudo conectar: revisa la contraseña")
            avisar_barra(9)
            self.cargar()
        ui.en_segundo_plano(lambda: ui.correr(*cmd, timeout=40), fin)

    def _pedir_clave(self, ssid):
        self.dialogo = True
        d = Gtk.Dialog(title=f"Conectar a {ssid}", transient_for=self.win, modal=True)
        ui.clases(d, "wp")
        d.add_buttons("Cancelar", Gtk.ResponseType.CANCEL, "Conectar", Gtk.ResponseType.OK)
        d.set_default_response(Gtk.ResponseType.OK)
        e = Gtk.Entry(visibility=False, activates_default=True, placeholder_text="Contraseña del Wi-Fi")
        area = d.get_content_area()
        area.set_spacing(10)
        for m in ("start", "end", "top", "bottom"):
            getattr(area, "set_margin_" + m)(14)
        area.add(ui.etiqueta(f"Escribe la contraseña de «{ssid}»"))
        area.add(e)
        d.show_all()
        r = d.run()
        clave = e.get_text()
        d.destroy()
        self.dialogo = False
        self.win.present()
        return clave if r == Gtk.ResponseType.OK and clave else None

    def _ver_bt(self):
        enc = "on-mag" in self.b_bt["raiz"].get_style_context().list_classes()
        self._det_abrir("Bluetooth", "Encendido" if enc else "Apagado", "bt", enc)
        for mac, nombre, con in getattr(self, "disp", []):
            self._fila(nombre, "Desconectar" if con else "Conectar",
                       lambda _b, m=mac, c=con: self._bt_conectar(m, c))
        if enc:
            buscar = ui.boton("Buscar dispositivos", "primario")
            buscar.connect("clicked", self._bt_buscar)
            self.det_extra.pack_start(buscar, True, True, 0)
        self.det_lista.show_all()
        self.det_extra.show_all()

    def _bt_conectar(self, mac, con):
        self.det_estado.set_text("Desconectando…" if con else "Conectando…")
        ui.en_segundo_plano(lambda: ui.correr("bluetoothctl", "disconnect" if con else "connect", mac, timeout=20),
                            lambda _r: (self.cargar(), self._ver_bt()))

    def _bt_buscar(self, _b):
        self.det_estado.set_text("Buscando dispositivos cercanos (10 s)…")

        def buscar():
            ui.correr("bluetoothctl", "--timeout", "10", "scan", "on", timeout=15)
            _, out = ui.correr("bluetoothctl", "devices")
            return [m.groups() for m in re.finditer(r"Device ([0-9A-F:]{17}) (.+)", out)]

        def pintar(res):
            for h in self.det_lista.get_children():
                h.destroy()
            res = [] if isinstance(res, Exception) else [(m, n) for m, n in res if not re.fullmatch(r"[0-9A-F-]{17}", n)]
            self.det_estado.set_text("Toca uno para vincularlo" if res else "No se encontró ningún dispositivo")
            for mac, nombre in res:
                self._fila(nombre, "Vincular", lambda _b, m=mac: self._vincular(m))
            self.det_lista.show_all()
        ui.en_segundo_plano(buscar, pintar)

    def _vincular(self, mac):
        self.det_estado.set_text("Vinculando…")

        def vincular():
            ui.correr("bluetoothctl", "pair", mac, timeout=30)
            ui.correr("bluetoothctl", "trust", mac)
            return ui.correr("bluetoothctl", "connect", mac, timeout=20)
        ui.en_segundo_plano(vincular, lambda _r: (self.cargar(), self._ver_bt()))

    def _tocar_oscuro(self, _b):
        nuevo = "claro" if ui.tema_actual() != "claro" else "oscuro"
        self.b_oscuro["estado"].set_text("cambiando…")
        # aplica el tema; luego los paneles residentes se recargan con los colores nuevos
        # y este Centro de control se vuelve a abrir solo
        subprocess.Popen([sys.executable, os.path.join(APP, "wawa_apariencia.py"), "--tema", nuevo,
                          "--reabrir", "control"], start_new_session=True)
        if not self.residente:
            GLib.timeout_add(1500, lambda: (self.win.destroy(), False)[1])

    def _tocar_mic(self, _b):
        on = "on-mag" in self.b_mic["raiz"].get_style_context().list_classes()
        ui.correr("wpctl", "set-mute", "@DEFAULT_AUDIO_SOURCE@", "1" if on else "0")
        ui.en_segundo_plano(lambda: (sonido(), brillo(), bateria()), self._pintar_resto)

    def _cambiar_vol(self, esc):
        if not self._ignorar:
            ui.correr("wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0")
            ui.correr("wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{esc.get_value() / 100:.2f}")
            if self._vol_pendiente:
                GLib.source_remove(self._vol_pendiente)
            self._vol_pendiente = GLib.timeout_add(250, lambda: (avisar_barra(8), setattr(self, "_vol_pendiente", None),
                                                                 False)[2])

    def _cambiar_brillo(self, esc):
        if not self._ignorar and getattr(self, "_bri", None):
            d, _, mx = self._bri
            try:
                open(os.path.join(d, "brightness"), "w").write(str(max(1, round(esc.get_value() * mx / 100))))
            except OSError:
                pass

    def _abrir(self, cmd):
        ui.lanzar(cmd)
        self.ocultar()

    # -------- mostrar / ocultar
    def mostrar(self):
        if self.win.get_visible():
            if os.path.exists(os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "wawa-control.pagina")):
                self.win.hide()       # se vuelve a abrir en la página pedida
            else:
                self.win.present()
                return
        self.pila.set_visible_child_name("principal")
        # los avisos flotantes se guardan: quedan en la lista de notificaciones del panel
        ui.lanzar("makoctl", "dismiss", "--all")
        self.cargar()
        pedido = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "wawa-control.pagina")
        try:
            pagina = open(pedido).read().strip()
            os.remove(pedido)
        except OSError:
            pagina = ""
        if pagina == "sonido":
            self._ver_sonido()
        self._ajustar_alto()
        self.win.show()
        self.win.present()

    def ocultar(self):
        if not self.residente:
            self.win.destroy()
            return
        if self.win.get_visible():
            self.win.hide()
            self._oculto_en = time.monotonic()

    def alternar(self):
        if self.win.get_visible():
            self.ocultar()
        elif time.monotonic() - self._oculto_en > 0.4:
            self.mostrar()


def main(args):
    ui.aplicar_css()
    residente = "--residente" in args
    centro = Centro(residente)
    if residente:
        ui.residente("control", centro.alternar, centro.mostrar)
        if "--mostrar" in args:
            centro.mostrar()
    else:
        centro.mostrar()
    Gtk.main()


if __name__ == "__main__":
    main(sys.argv[1:])
