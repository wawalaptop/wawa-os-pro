#!/usr/bin/env python3
"""Ajustes de WAWA OS Pro (maqueta v5).

  wawa_ajustes.py            abre en General
  wawa_ajustes.py --fondo    abre en Fondo de escritorio
"""
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wawa_pro_ui as ui  # noqa: E402
import wawa_apariencia as ap  # noqa: E402
from gi.repository import GdkPixbuf, GLib, Gtk  # noqa: E402

GRUPOS = {
    "Andes": ("cordillera", "andenes", "topografico", "lago"),
    "Espacio": ("cosmos", "via-lactea", "planeta"),
    "Abstractos": ("grafito", "diagonales", "bruma", "dunas"),
}
MIAS = os.path.expanduser("~/Imágenes/Fondos")
PAGINAS = [("General", "preferences-system"), ("Fondo de escritorio", "preferences-desktop-wallpaper"),
           ("Pantalla", "video-display"), ("Sonido", "audio-volume-high"), ("Red e internet", "network-wireless"),
           ("Red mesh", "wawa-mesh"), ("Energía", "battery"), ("EDUCAT IA", "wawa-educat-ia")]


def nombre_fondo(ruta):
    n = ap.nombre_bonito(os.path.basename(ruta))
    return n.replace("Cordillera noche", "Cordillera · noche").replace("Cordillera día", "Cordillera · día") \
            .replace("Lago", "Lago al amanecer") if n.startswith(("Cordillera", "Lago")) else n


class Ajustes:
    def __init__(self, pagina="General"):
        self.win = ui.ventana("Ajustes", 1000, 660, "preferences-system")
        self.win.connect("destroy", Gtk.main_quit)
        raiz = Gtk.Box()
        self.win.add(raiz)
        lat = ui.clases(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2), "lateral")
        lat.set_size_request(220, -1)
        lat.set_margin_top(0)
        espacio = Gtk.Box()
        espacio.set_size_request(-1, 16)
        lat.pack_start(espacio, False, False, 0)
        self.botones = {}
        for nombre, icono in PAGINAS:
            b = ui.boton(None, "fila-lat")
            caja = b.get_child()
            caja.set_halign(Gtk.Align.FILL)
            caja.pack_start(Gtk.Image.new_from_icon_name(icono + "-symbolic", Gtk.IconSize.MENU), False, False, 0)
            caja.pack_start(ui.etiqueta(nombre), True, True, 0)
            b.set_margin_start(10)
            b.set_margin_end(10)
            b.connect("clicked", lambda _b, n=nombre: self.ir(n))
            lat.pack_start(b, False, False, 0)
            self.botones[nombre] = b
        raiz.pack_start(lat, False, False, 0)
        self.pila = Gtk.Stack()
        self.pila.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        raiz.pack_start(self.pila, True, True, 0)
        constructores = {"General": self.p_general, "Fondo de escritorio": self.p_fondo, "Pantalla": self.p_pantalla,
                         "Sonido": self.p_sonido, "Red e internet": self.p_red, "Red mesh": self.p_mesh,
                         "Energía": self.p_energia, "EDUCAT IA": self.p_educat}
        for nombre, _ in PAGINAS:
            self.pila.add_named(self._pagina(nombre, constructores[nombre]), nombre)
        self.inicial = pagina

    def _pagina(self, titulo, construir):
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        for m in ("start", "end", "top", "bottom"):
            getattr(caja, "set_margin_" + m)(24)
        cab = Gtk.Box()
        cab.pack_start(ui.etiqueta(titulo, "titulo-grande"), True, True, 0)
        self._cab_extra = cab
        caja.pack_start(cab, False, False, 0)
        construir(caja)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.add(caja)
        return scroll

    def ir(self, nombre):
        for n, b in self.botones.items():
            (ui.clases if n == nombre else ui.quitar_clase)(b, "activo")
        self.pila.set_visible_child_name(nombre)

    def _fila_interruptor(self, padre, texto, activo, al_cambiar):
        f = Gtk.Box(spacing=10)
        sw = Gtk.Switch(active=activo, valign=Gtk.Align.CENTER)
        sw.connect("state-set", lambda _s, v: (al_cambiar(v), False)[1])
        f.pack_start(sw, False, False, 0)
        f.pack_start(ui.etiqueta(texto), False, False, 0)
        padre.pack_start(f, False, False, 0)
        return f

    # ------------------------------------------------------------ páginas
    def p_general(self, caja):
        e = ap.estado()
        t = ui.clases(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10), "tarjeta")
        t.pack_start(ui.etiqueta("Tema", "negrita"), False, False, 0)
        t.pack_start(ui.etiqueta("El oscuro es el recomendado: más sobrio y cansa menos la vista.", "suave"), False, False, 0)
        fila = Gtk.Box(spacing=10)
        actual = e.get("tema", ap.tema_defecto())
        for nombre, tema in (("Oscuro", "oscuro"), ("Claro", "claro")):
            b = ui.boton(nombre, "primario" if actual == tema else "secundario")
            b.set_size_request(140, -1)
            b.connect("clicked", lambda _b, tm=tema: self._tema(tm))
            fila.pack_start(b, False, False, 0)
        t.pack_start(fila, False, False, 0)
        self._fila_interruptor(t, "Oscuro de noche, claro de día", e.get("auto_tema", False),
                               lambda v: ap.guardar_estado(auto_tema=v))
        caja.pack_start(t, False, False, 0)
        if os.path.exists("/usr/local/bin/wawa-barra"):
            caja.pack_start(self._tarjeta_barra(), False, False, 0)

        t = ui.clases(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6), "tarjeta")
        t.pack_start(ui.etiqueta("Este equipo", "negrita"), False, False, 0)
        version = "WAWA OS Pro"
        try:
            datos = dict(l.strip().split("=", 1) for l in open("/etc/wawa/version") if "=" in l)
            version = f'{datos.get("WAWA_OS_NOMBRE", "WAWA OS Pro").strip(chr(34))} {datos.get("WAWA_OS_VERSION", "")}'
        except OSError:
            pass
        modelo = ""
        try:
            modelo = open("/proc/device-tree/model").read().strip("\x00")
        except OSError:
            pass
        mem = ""
        try:
            kb = int(next(l for l in open("/proc/meminfo") if l.startswith("MemTotal")).split()[1])
            mem = f"{kb / 1024 / 1024:.0f} GB de memoria"
        except Exception:
            pass
        du = shutil.disk_usage("/")
        for linea in (version, modelo, mem, f"{du.free / 1e9:.1f} GB libres de {du.total / 1e9:.0f} GB en la microSD"):
            if linea:
                t.pack_start(ui.etiqueta(linea, "suave"), False, False, 0)
        caja.pack_start(t, False, False, 0)
        b = ui.boton("Ver la Bienvenida otra vez", "secundario")
        b.set_halign(Gtk.Align.START)
        b.connect("clicked", lambda *_: ui.lanzar("/usr/local/bin/wawa-bienvenida"))
        caja.pack_start(b, False, False, 0)

    def p_fondo(self, caja):
        e = ap.estado()
        self.fondo_actual = e.get("fondo", ap.fondo_defecto())
        self._cab_extra.pack_end(ui.etiqueta("12 fondos WAWA", "suave", "chico"), False, False, 0)
        chips = Gtk.Box(spacing=8)
        self.chips = {}
        for nombre in ("Todos", "Andes", "Espacio", "Abstractos", "Mis imágenes"):
            b = ui.boton(nombre, "chip")
            b.connect("clicked", lambda _b, n=nombre: self._filtrar(n))
            chips.pack_start(b, False, False, 0)
            self.chips[nombre] = b
        caja.pack_start(chips, False, False, 0)
        self.rejilla = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True,
                                   min_children_per_line=4, max_children_per_line=4, column_spacing=12, row_spacing=12)
        caja.pack_start(self.rejilla, False, False, 0)
        pie = Gtk.Box(spacing=24)
        self._fila_interruptor(pie, "Cambiar cada día", e.get("cambiar_dia", False),
                               lambda v: ap.guardar_estado(cambiar_dia=v))
        self._fila_interruptor(pie, "Oscuro de noche, claro de día", e.get("auto_tema", False),
                               lambda v: ap.guardar_estado(auto_tema=v))
        mia = ui.boton("Usar una foto mía…", "secundario")
        mia.connect("clicked", self._foto_mia)
        pie.pack_end(mia, False, False, 0)
        caja.pack_start(pie, False, False, 6)
        self.aviso_fondo = ui.etiqueta("", "suave")
        caja.pack_start(self.aviso_fondo, False, False, 0)
        self._filtrar("Todos")

    def _rutas(self, grupo):
        wawa = sorted(os.path.join(ap.FONDOS, f) for f in os.listdir(ap.FONDOS)
                      if f.lower().endswith((".jpg", ".jpeg", ".png"))) if os.path.isdir(ap.FONDOS) else []
        if grupo == "Mis imágenes":
            return sorted(os.path.join(MIAS, f) for f in os.listdir(MIAS)) if os.path.isdir(MIAS) else []
        if grupo == "Todos":
            return wawa
        return [r for r in wawa if any(k in os.path.basename(r) for k in GRUPOS[grupo])]

    def _filtrar(self, grupo):
        for n, b in self.chips.items():
            (ui.clases if n == grupo else ui.quitar_clase)(b, "activo")
        for h in self.rejilla.get_children():
            h.destroy()
        rutas = self._rutas(grupo)
        self.pendientes = []
        for r in rutas:
            celda = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            boton = ui.clases(Gtk.Button(), "fondo", "elegido" if r == self.fondo_actual else "")
            sobre = Gtk.Overlay()
            img = Gtk.Image()
            img.set_size_request(176, 99)
            sobre.add(img)
            if r == self.fondo_actual:
                marca = ui.clases(ui.etiqueta(" ✓ ", "negrita"), "ok")
                marca.set_halign(Gtk.Align.END)
                marca.set_valign(Gtk.Align.START)
                marca.set_margin_top(6)
                marca.set_margin_end(6)
                sobre.add_overlay(marca)
            boton.add(sobre)
            boton.connect("clicked", lambda _b, ruta=r: self._poner_fondo(ruta))
            celda.pack_start(boton, False, False, 0)
            celda.pack_start(ui.etiqueta(nombre_fondo(r), "chico"), False, False, 0)
            self.rejilla.add(celda)
            self.pendientes.append((img, r))
        if not rutas:
            self.rejilla.add(ui.etiqueta("Todavía no hay fotos tuyas. Usa «Usar una foto mía…».", "suave"))
        self.rejilla.show_all()
        GLib.idle_add(self._miniatura)

    def _miniatura(self):
        if not getattr(self, "pendientes", None):
            return False
        img, r = self.pendientes.pop(0)
        try:
            img.set_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(r, 176, 99, False))
        except Exception:
            pass
        return True

    def _poner_fondo(self, ruta):
        if ap.aplicar_fondo(ruta):
            self.fondo_actual = ruta
            self.aviso_fondo.set_text("Fondo aplicado.")
            activo = next((n for n, b in self.chips.items() if "activo" in b.get_style_context().list_classes()), "Todos")
            self._filtrar(activo)
        else:
            self.aviso_fondo.set_text("No se pudo cambiar el fondo.")

    def _foto_mia(self, _b):
        d = Gtk.FileChooserDialog(title="Elige una foto", transient_for=self.win, action=Gtk.FileChooserAction.OPEN)
        d.add_buttons("Cancelar", Gtk.ResponseType.CANCEL, "Usar", Gtk.ResponseType.OK)
        f = Gtk.FileFilter()
        f.set_name("Imágenes")
        for t in ("image/jpeg", "image/png", "image/webp"):
            f.add_mime_type(t)
        d.add_filter(f)
        if d.run() == Gtk.ResponseType.OK:
            origen = d.get_filename()
            os.makedirs(MIAS, exist_ok=True)
            destino = os.path.join(MIAS, os.path.basename(origen))
            if os.path.abspath(origen) != os.path.abspath(destino):
                shutil.copyfile(origen, destino)
            self._poner_fondo(destino)
            self._filtrar("Mis imágenes")
        d.destroy()

    def p_pantalla(self, caja):
        caja.pack_start(ui.etiqueta("Resolución, orientación y varias pantallas se ajustan con la herramienta "
                                    "de pantallas del sistema.", "suave"), False, False, 0)
        b = ui.boton("Abrir configuración de pantallas", "primario")
        b.set_halign(Gtk.Align.START)
        b.connect("clicked", lambda *_: ui.lanzar("raindrop") or ui.lanzar("wdisplays") or ui.lanzar("rc_gui"))
        caja.pack_start(b, False, False, 0)

    def p_sonido(self, caja):
        import wawa_audio as au
        self._au = au
        t = ui.clases(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10), "tarjeta")
        t.pack_start(ui.etiqueta("Volumen", "negrita"), False, False, 0)
        _, out = ui.correr("wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@")
        try:
            vol = float(out.split()[1]) * 100
        except (IndexError, ValueError):
            vol = 50
        esc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        esc.set_draw_value(False)
        esc.set_value(vol)
        esc.connect("value-changed", lambda e: (ui.correr("wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0"),
                                                ui.correr("wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@",
                                                          f"{e.get_value() / 100:.2f}"),
                                                ui.lanzar("pkill", "-RTMIN+8", "-x", "waybar")))
        t.pack_start(esc, False, False, 0)
        caja.pack_start(t, False, False, 0)

        t = ui.clases(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8), "tarjeta")
        cab = Gtk.Box()
        cab.pack_start(ui.etiqueta("Salida de sonido", "negrita"), True, True, 0)
        probar = ui.boton("Probar sonido", "secundario", icono="audio-volume-high-symbolic")
        probar.connect("clicked", lambda *_: au.probar_sonido())
        cab.pack_end(probar, False, False, 0)
        t.pack_start(cab, False, False, 0)
        t.pack_start(ui.etiqueta("Elige por dónde sale el sonido: HDMI (monitor o TV), el jack de 3,5 mm, "
                                 "una tarjeta USB o audífonos Bluetooth.", "suave", max_chars=70), False, False, 0)
        self.caja_salidas = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        t.pack_start(self.caja_salidas, False, False, 0)
        caja.pack_start(t, False, False, 0)

        t = ui.clases(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8), "tarjeta")
        t.pack_start(ui.etiqueta("Micrófono", "negrita"), False, False, 0)
        self.caja_entradas = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        t.pack_start(self.caja_entradas, False, False, 0)
        caja.pack_start(t, False, False, 0)
        self._cargar_audio()

    def _cargar_audio(self):
        au = self._au
        ui.en_segundo_plano(lambda: (au.salidas(), au.entradas()), self._pintar_audio)

    def _pintar_audio(self, r):
        if isinstance(r, Exception):
            r = ([], [])
        sal, ent = r
        for caja, lista, elegir, vacio in ((self.caja_salidas, sal, self._elegir_salida, "No se encontró ninguna salida de sonido."),
                                           (self.caja_entradas, ent, self._elegir_entrada, "No hay micrófono conectado.")):
            for h in caja.get_children():
                h.destroy()
            if not lista:
                caja.pack_start(ui.etiqueta(vacio, "suave"), False, False, 0)
            for item in lista:
                b = ui.clases(Gtk.Button(), "fila-lat", "activo" if item["activa"] else "")
                f = Gtk.Box(spacing=12)
                img = Gtk.Image.new_from_icon_name(item["icono"] + "-symbolic", Gtk.IconSize.LARGE_TOOLBAR)
                f.pack_start(img, False, False, 0)
                f.pack_start(ui.etiqueta(item["nombre"], wrap=False), True, True, 0)
                f.pack_end(ui.etiqueta("En uso" if item["activa"] else "Usar", "chico" if item["activa"] else "suave"),
                           False, False, 0)
                b.add(f)
                b.connect("clicked", lambda _b, it=item, el=elegir: el(it))
                caja.pack_start(b, False, False, 0)
            caja.show_all()

    def _elegir_salida(self, item):
        au = self._au
        ui.en_segundo_plano(lambda: au.elegir_salida(item),
                            lambda ok: (self._cargar_audio(), au.probar_sonido() if ok is True else None,
                                        ui.lanzar("pkill", "-RTMIN+8", "-x", "waybar")))

    def _elegir_entrada(self, item):
        au = self._au
        ui.en_segundo_plano(lambda: au.elegir_entrada(item), lambda _r: self._cargar_audio())

    def p_red(self, caja):
        caja.pack_start(ui.etiqueta("Wi-Fi y Bluetooth están en el Centro de control, en la barra.", "suave"),
                        False, False, 0)
        b = ui.boton("Abrir el Centro de control", "primario")
        b.set_halign(Gtk.Align.START)
        b.connect("clicked", lambda *_: (ui.lanzar("/usr/local/bin/wawa-control"), self.win.destroy()))
        caja.pack_start(b, False, False, 0)

    def p_mesh(self, caja):
        t = ui.clases(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8), "aviso")
        t.pack_start(ui.etiqueta("La red mesh llega en WAWA OS Pro 0.0.3", "negrita"), False, False, 0)
        t.pack_start(ui.etiqueta("Necesita el módulo RAK6421 con su radio. Sin el módulo, el equipo funciona igual. "
                                 "Con él podrás chatear con celulares y otras WAWA, aunque no haya internet.",
                                 max_chars=60), False, False, 0)
        caja.pack_start(t, False, False, 0)

    def p_energia(self, caja):
        import wawa_control as wc
        bat = wc.bateria()
        t = ui.clases(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6), "tarjeta")
        if bat:
            t.pack_start(ui.etiqueta(f"Batería: {bat[0]} %", "negrita"), False, False, 0)
            t.pack_start(ui.etiqueta("Cargando" if bat[1] else "Usando la batería", "suave"), False, False, 0)
        else:
            t.pack_start(ui.etiqueta("Conectado a la corriente", "negrita"), False, False, 0)
            t.pack_start(ui.etiqueta("No se detectó batería (PiSugar).", "suave"), False, False, 0)
        caja.pack_start(t, False, False, 0)
        b = ui.boton("Apagar o reiniciar…", "secundario")
        b.set_halign(Gtk.Align.START)
        b.connect("clicked", lambda *_: ui.lanzar("/usr/local/bin/wawa-apagar"))
        caja.pack_start(b, False, False, 0)

    def p_educat(self, caja):
        import wawa_control as wc
        t = ui.clases(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6), "tarjeta")
        t.pack_start(ui.etiqueta(f"Modo: {wc.educat_estado()}", "negrita"), False, False, 0)
        t.pack_start(ui.etiqueta("Con internet usa NOVA; sin internet, la IA local de este equipo con la "
                                 "Wikipedia guardada. El modo lo cambia el personal WAWA.", "suave", max_chars=60),
                     False, False, 0)
        caja.pack_start(t, False, False, 0)
        b = ui.boton("Abrir EDUCAT IA", "primario")
        b.set_halign(Gtk.Align.START)
        b.connect("clicked", lambda *_: ui.lanzar("/usr/local/bin/wawa-educat-ia"))
        caja.pack_start(b, False, False, 0)

    # ------------------------------------------------------------ barra de tareas
    def _tarjeta_barra(self):
        t = ui.clases(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10), "tarjeta")
        t.pack_start(ui.etiqueta("Barra de tareas", "negrita"), False, False, 0)
        t.pack_start(ui.etiqueta("La Barra WAWA tiene el Centro de control junto al reloj y los íconos WAWA. "
                                 "La clásica es la original de Raspberry Pi. El cambio es inmediato, sin reiniciar.",
                                 "suave", max_chars=70), False, False, 0)
        fallo = os.path.expanduser("~/.config/wawa/barra-fallo")
        if os.path.exists(fallo):
            t.pack_start(ui.clases(ui.etiqueta("La Barra WAWA se cerró por un error y volvió la clásica. "
                                               "Pulsa «Barra WAWA» para intentarlo de nuevo.", max_chars=70), "aviso"),
                         False, False, 0)
        fila = Gtk.Box(spacing=10)
        self.b_barra = {}
        for nombre, valor in (("Barra WAWA", "wawa"), ("Barra clásica", "clasica")):
            b = ui.boton(nombre, "secundario")
            b.set_size_request(160, -1)
            b.connect("clicked", lambda _b, v=valor: self._barra(v))
            fila.pack_start(b, False, False, 0)
            self.b_barra[valor] = b
        t.pack_start(fila, False, False, 0)
        self.barra_estado = ui.etiqueta("", "suave", "chico")
        t.pack_start(self.barra_estado, False, False, 0)
        self._marcar_barra(self._barra_preferida())
        return t

    def _barra_preferida(self):
        for ruta in (os.path.expanduser("~/.config/wawa/barra.conf"), "/etc/wawa/barra"):
            try:
                v = open(ruta).read().strip()
                if v in ("wawa", "clasica"):
                    return v
            except OSError:
                pass
        return "wawa"

    def _marcar_barra(self, valor):
        for v, b in self.b_barra.items():
            ui.quitar_clase(b, "primario")
            ui.quitar_clase(b, "secundario")
            ui.clases(b, "primario" if v == valor else "secundario")

    def _barra(self, valor):
        self._marcar_barra(valor)
        self.barra_estado.set_text("Cambiando la barra…")
        orden = "probar" if valor == "wawa" else "clasica"
        ui.en_segundo_plano(lambda: ui.correr("/usr/local/bin/wawa-barra", orden, timeout=20),
                            lambda r: self.barra_estado.set_text(
                                "Listo." if isinstance(r, tuple) and r[0] == 0 else "No se pudo cambiar la barra."))

    def _tema(self, tema):
        ap.aplicar_tema(tema)
        ui.lanzar(sys.executable, os.path.abspath(__file__))   # se reabre con los colores nuevos
        self.win.destroy()

    def mostrar(self):
        self.win.show_all()
        self.ir(self.inicial)


def main():
    ui.aplicar_css()
    pagina = "Fondo de escritorio" if "--fondo" in sys.argv else ("Sonido" if "--sonido" in sys.argv else "General")
    Ajustes(pagina).mostrar()
    Gtk.main()


if __name__ == "__main__":
    main()
