#!/usr/bin/env python3
"""Centro de control de WAWA OS Pro (maqueta v5): panel a la derecha, sobre la barra.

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
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wawa_pro_ui as ui  # noqa: E402
from gi.repository import GLib, Gtk  # noqa: E402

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
    def __init__(self):
        self.dialogo = False
        self.win = ui.ventana("Centro de control", 400, 680, "wawa-control")
        flotante = ui.panel_flotante(self.win, derecha=True, abajo=True, arriba=True, margen=10)
        if not flotante:
            self.win.set_default_size(420, 720)
        ui.cerrar_al_salir(self.win, guardia=lambda: self.dialogo)
        self.win.connect("destroy", Gtk.main_quit)
        self.win.set_size_request(400, -1)

        self.pila = Gtk.Stack()
        self.pila.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT_RIGHT)
        self.win.add(self.pila)
        self.pila.add_named(self._principal(), "principal")
        self.pila.add_named(self._detalle(), "detalle")
        self._ignorar = False

    # -------- página principal (maqueta)
    def _principal(self):
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        for m in ("start", "end", "top", "bottom"):
            getattr(caja, "set_margin_" + m)(16)
        cab = Gtk.Box()
        cab.pack_start(ui.etiqueta("Centro de control", "titulo"), True, True, 0)
        ahora = datetime.datetime.now()
        cab.pack_end(ui.etiqueta(f"{DIAS[ahora.weekday()]} {ahora.day} {MESES[ahora.month - 1]} · {ahora:%H:%M}",
                                 "suave", "chico"), False, False, 0)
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
        self.brillo.connect("value-changed", self._cambiar_brillo)
        self.vol.connect("value-changed", self._cambiar_vol)
        caja.pack_start(t, False, False, 0)

        t = ui.clases(Gtk.Box(spacing=14), "tarjeta")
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
        vacio = ui.clases(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4), "tarjeta")
        vacio.pack_start(ui.etiqueta("Sin notificaciones nuevas", "negrita"), False, False, 0)
        vacio.pack_start(ui.etiqueta("Aquí aparecerán los mensajes de la red mesh y los avisos de EDUCAT IA.",
                                     "suave", max_chars=40), False, False, 0)
        caja.pack_start(vacio, False, False, 0)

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
                                lambda _r: GLib.timeout_add(2500, lambda: (self._recargar_det(), False)[1]))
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
        on, txt = mesh_estado()
        self._encendida(self.b_mesh, "on-ver", on, txt)
        self.b_mesh["raiz"].set_sensitive(on)
        self._encendida(self.b_educat, "on-mor", True, educat_estado())
        oscuro = ui.tema_actual() != "claro"
        self._encendida(self.b_oscuro, "on-mag", oscuro, "activado" if oscuro else "desactivado")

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
        if bat:
            self.pct = bat[0]
            self.bat_tit.set_text("Batería · cargando" if bat[1] else "Batería")
            horas = max(0.5, bat[0] / 100 * 4)
            self.bat_sub.set_text(f"Unas {horas:.0f} h de uso" if not bat[1] else "Conectada a la corriente")
        else:
            self.pct = None
            self.bat_tit.set_text("Conectado a la corriente")
            self.bat_sub.set_text("Sin batería detectada")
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
        ui.correr(sys.executable, os.path.join(APP, "wawa_apariencia.py"), "--tema", nuevo)
        # el panel se vuelve a abrir con los colores nuevos
        ui.lanzar(sys.executable, os.path.abspath(__file__))
        self.win.destroy()

    def _tocar_mic(self, _b):
        on = "on-mag" in self.b_mic["raiz"].get_style_context().list_classes()
        ui.correr("wpctl", "set-mute", "@DEFAULT_AUDIO_SOURCE@", "1" if on else "0")
        ui.en_segundo_plano(lambda: (sonido(), brillo(), bateria()), self._pintar_resto)

    def _cambiar_vol(self, esc):
        if not self._ignorar:
            ui.correr("wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0")
            ui.correr("wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{esc.get_value() / 100:.2f}")

    def _cambiar_brillo(self, esc):
        if not self._ignorar and getattr(self, "_bri", None):
            d, _, mx = self._bri
            try:
                open(os.path.join(d, "brightness"), "w").write(str(max(1, round(esc.get_value() * mx / 100))))
            except OSError:
                pass

    def _abrir(self, cmd):
        ui.lanzar(cmd)
        self.win.destroy()

    def mostrar(self):
        self.win.show_all()
        self.fila_brillo.hide()
        self.cargar()


def main():
    ui.aplicar_css()
    Centro().mostrar()
    Gtk.main()


if __name__ == "__main__":
    main()
