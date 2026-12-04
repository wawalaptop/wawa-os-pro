#!/usr/bin/env python3
"""Menú WAWA (maqueta v5): se abre con la W de la barra, abajo a la izquierda.

Buscador (apps; si no hay coincidencias, Enter pregunta a EDUCAT IA), usuario,
categorías, cuadrícula de programas, archivos recientes y barra inferior con
Ayuda WAWA, Ajustes y Apagar. Sigue el tema oscuro o claro.

Rápido (0.0.2b): con --residente queda cargado y oculto; la W solo lo muestra
(wawa-menu le manda la señal USR1). Los botones se crean una sola vez: buscar o
cambiar de categoría solo filtra. La lista se rehace sola si se instala o quita
un programa.
"""
import os
import pwd
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wawa_pro_ui as ui  # noqa: E402
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

# categoría del menú -> categorías freedesktop (en orden de prioridad)
CATEGORIAS = [
    ("Programación", ("Development", "IDE")),
    ("Electrónica", ("Electronics",)),
    ("Ingeniería y 3D", ("Engineering", "3DGraphics")),
    ("Ciencia y matemática", ("Science", "Math", "Education", "Astronomy", "Chemistry")),
    ("Oficina", ("Office", "WordProcessor", "Spreadsheet")),
    ("Video y audio", ("AudioVideo", "Audio", "Video")),
    ("Diseño y foto", ("Graphics", "Photography")),
    ("Internet", ("Network", "WebBrowser")),
    ("Herramientas", ("Utility", "System", "Settings", "FileManager", "TerminalEmulator")),
]
ORDEN_PRIORIDAD = ["Electrónica", "Ingeniería y 3D", "Programación", "Ciencia y matemática", "Oficina",
                   "Video y audio", "Diseño y foto", "Internet", "Herramientas"]
# carpetas cuyos archivos no se muestran en "Recientes" (los fondos que se eligen en Ajustes)
SIN_RECIENTES = ("/usr/share/wawa/fondos", "/usr/share/backgrounds", "/usr/share/rpd-wallpaper",
                 os.path.expanduser("~/Imágenes/Fondos"), os.path.expanduser("~/Pictures/Fondos"))


def categoria_de(info):
    cats = set((info.get_categories() or "").split(";"))
    for nombre in ORDEN_PRIORIDAD:
        if cats & set(dict(CATEGORIAS)[nombre]):
            return nombre
    return "Herramientas"


def programas():
    vistos, lista = set(), []
    for info in Gio.AppInfo.get_all():
        if not isinstance(info, Gio.DesktopAppInfo) or not info.should_show():
            continue
        nombre = info.get_display_name() or info.get_name()
        if not nombre or nombre in vistos:
            continue
        vistos.add(nombre)
        lista.append({"info": info, "nombre": nombre, "cat": categoria_de(info),
                      "buscar": " ".join(filter(None, [nombre, info.get_description() or "",
                                                       " ".join(info.get_keywords() or []),
                                                       info.get_executable() or ""])).lower()})
    lista.sort(key=lambda a: a["nombre"].lower())
    return lista


def hace(segundos):
    m = int(segundos // 60)
    if m < 60:
        return f"hace {max(1, m)} min"
    h = m // 60
    if h < 24:
        return f"hace {h} h"
    d = h // 24
    return "ayer" if d == 1 else f"hace {d} días"


class Menu:
    def __init__(self, residente=False):
        self.residente = residente
        self.cat = "Todas"
        self._oculto_en = 0.0
        self._pendiente_cat = None
        self._sucio = False
        self.win = ui.ventana("Menú WAWA", 740, 580, "start-here")
        if not ui.panel_flotante(self.win, izquierda=True, abajo=True, margen=10):
            self.win.set_position(Gtk.WindowPosition.CENTER)
        self.win.set_size_request(740, 580)
        ui.cerrar_al_salir(self.win, cerrar=self.ocultar)
        if residente:
            self.win.connect("delete-event", lambda *_: (self.ocultar(), True)[1])
        else:
            self.win.connect("destroy", Gtk.main_quit)

        raiz = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.win.add(raiz)

        arriba = Gtk.Box()
        for m, v in (("start", 20), ("end", 20), ("top", 18), ("bottom", 12)):
            getattr(arriba, "set_margin_" + m)(v)
        self.buscar = ui.clases(Gtk.SearchEntry(), "busqueda")
        self.buscar.set_placeholder_text("Escribe para buscar apps, archivos o preguntar a EDUCAT IA")
        self.buscar.connect("search-changed", lambda *_: self.filtrar())
        self.buscar.connect("activate", self._enter)
        arriba.pack_start(self.buscar, True, True, 0)
        raiz.pack_start(arriba, False, False, 0)

        medio = Gtk.Box()
        raiz.pack_start(medio, True, True, 0)

        # lateral: usuario y categorías
        self.lat = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.lat.set_size_request(210, -1)
        for m, v in (("start", 16), ("end", 10), ("bottom", 12)):
            getattr(self.lat, "set_margin_" + m)(v)
        usuario = pwd.getpwuid(os.getuid()).pw_name
        u = Gtk.Box(spacing=10)
        u.set_margin_bottom(12)
        av = ui.clases(Gtk.Box(), "avatar")
        letra = Gtk.Label(label=usuario[:1].upper())
        letra.set_hexpand(True)
        av.pack_start(letra, True, True, 0)
        u.pack_start(av, False, False, 0)
        tu = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
        tu.pack_start(ui.etiqueta(usuario, "negrita"), False, False, 0)
        tu.pack_start(ui.etiqueta("WAWA OS Pro", "suave", "chico"), False, False, 0)
        u.pack_start(tu, False, False, 0)
        self.lat.pack_start(u, False, False, 0)
        self.caja_cats = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.lat.pack_start(self.caja_cats, False, False, 0)
        medio.pack_start(self.lat, False, False, 0)
        medio.pack_start(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL), False, False, 0)

        # derecha: título, cuadrícula y recientes
        der = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        for m, v in (("start", 18), ("end", 18), ("bottom", 10)):
            getattr(der, "set_margin_" + m)(v)
        cab = Gtk.Box()
        self.titulo = ui.etiqueta("Todas", "titulo")
        self.cuenta = ui.etiqueta("", "suave", "chico")
        cab.pack_start(self.titulo, True, True, 0)
        cab.pack_end(self.cuenta, False, False, 0)
        der.pack_start(cab, False, False, 0)
        self.flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True,
                                min_children_per_line=6, max_children_per_line=6, row_spacing=2, column_spacing=2)
        self.flow.set_filter_func(self._visible)
        self.scroll = Gtk.ScrolledWindow()
        self.scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.scroll.add(self.flow)
        der.pack_start(self.scroll, True, True, 0)
        self.sin_resultados = ui.etiqueta("", "suave")
        der.pack_start(self.sin_resultados, False, False, 0)
        self.recientes = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        der.pack_start(self.recientes, False, False, 0)
        medio.pack_start(der, True, True, 0)

        # barra inferior
        pie = ui.clases(Gtk.Box(spacing=6), "pie")
        pie.set_size_request(-1, 54)
        marca = Gtk.Box(spacing=10)
        marca.set_margin_start(16)
        marca.pack_start(ui.logo(18), False, False, 0)
        marca.pack_start(ui.etiqueta("WAWA OS Pro", "negrita", "chico", wrap=False), False, False, 0)
        pie.pack_start(marca, False, False, 0)
        apagar = ui.boton(None, "primario", icono="system-shutdown-symbolic")
        apagar.set_tooltip_text("Apagar")
        apagar.connect("clicked", lambda *_: self.abrir_cmd("/usr/local/bin/wawa-apagar"))
        apagar.set_margin_end(14)
        pie.pack_end(apagar, False, False, 0)
        for texto, icono, cmd in (("Ajustes", "preferences-system", "/usr/local/bin/wawa-ajustes"),
                                  ("Ayuda WAWA", "wawa-ayuda", "/usr/local/bin/wawa-bienvenida")):
            b = ui.boton(texto, "plano", icono=icono)
            b.connect("clicked", lambda _b, c=cmd: self.abrir_cmd(c))
            pie.pack_end(b, False, False, 0)
        for h in pie.get_children():
            h.set_valign(Gtk.Align.CENTER)
        raiz.pack_end(pie, False, False, 0)

        self.construir()
        # si se instala o quita un programa, la lista se rehace la próxima vez que se abra
        self._monitor = Gio.AppInfoMonitor.get()
        self._monitor.connect("changed", lambda *_: setattr(self, "_sucio", True))
        raiz.show_all()

    # ------------------------------------------------------------ botones (una sola vez)
    def construir(self):
        self.apps = programas()
        for h in self.caja_cats.get_children():
            h.destroy()
        self.botones = {}
        presentes = {a["cat"] for a in self.apps}
        for nombre in ["Todas"] + [c for c, _ in CATEGORIAS if c in presentes]:
            b = ui.boton(None, "fila-lat")
            b.get_child().pack_start(ui.etiqueta(nombre), True, True, 0)
            b.get_child().set_halign(Gtk.Align.FILL)
            b.connect("clicked", lambda _b, n=nombre: self.elegir(n))
            b.connect("enter-notify-event", lambda _b, _e, n=nombre: self._pasar(n))
            b.connect("leave-notify-event", lambda *_: setattr(self, "_pendiente_cat", None))
            self.caja_cats.pack_start(b, False, False, 0)
            self.botones[nombre] = b
        self.caja_cats.show_all()
        for h in self.flow.get_children():
            h.destroy()
        for a in self.apps:
            b = ui.clases(Gtk.Button(), "plano")
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            icono = a["info"].get_icon()
            img = Gtk.Image.new_from_gicon(icono, Gtk.IconSize.DIALOG) if icono else ui.icono_app(None, 44)
            img.set_pixel_size(44)
            v.pack_start(img, False, False, 0)
            lb = ui.etiqueta(a["nombre"], "chico", xalign=0.5, max_chars=12)
            lb.set_justify(Gtk.Justification.CENTER)
            lb.set_lines(2)
            lb.set_ellipsize(3)
            v.pack_start(lb, False, False, 0)
            b.add(v)
            b.connect("clicked", lambda _b, i=a["info"]: self.abrir(i))
            hijo = Gtk.FlowBoxChild()
            hijo.add(b)
            hijo.app = a
            self.flow.add(hijo)
        self.flow.show_all()
        self._sucio = False

    def _visible(self, hijo):
        a = getattr(hijo, "app", None)
        if a is None:
            return True
        q = self.buscar.get_text().strip().lower()
        if q:
            return q in a["buscar"]
        return self.cat == "Todas" or a["cat"] == self.cat

    def visibles(self):
        return [h.app for h in self.flow.get_children() if self._visible(h)]

    def filtrar(self):
        q = self.buscar.get_text().strip()
        for n, b in self.botones.items():
            (ui.clases if n == self.cat and not q else ui.quitar_clase)(b, "activo")
        self.flow.invalidate_filter()
        n = len(self.visibles())
        self.titulo.set_text(f"Resultados para «{q}»" if q else self.cat)
        self.cuenta.set_text(f"{n} apps")
        self.sin_resultados.set_text(f"Sin programas. Pulsa Enter para preguntar a EDUCAT IA: «{q}»" if q and not n else "")
        self.sin_resultados.set_visible(bool(q and not n))
        self.recientes.set_visible(not q)
        self.scroll.get_vadjustment().set_value(0)

    def elegir(self, nombre):
        self._pendiente_cat = None
        if self.cat != nombre or self.buscar.get_text():
            self.cat = nombre
            if self.buscar.get_text():
                self.buscar.set_text("")
            self.filtrar()

    def _pasar(self, nombre):
        """Pasar el mouse cambia de categoría tras una pausa corta (no en cada roce)."""
        if self.buscar.get_text():
            return False
        self._pendiente_cat = nombre
        GLib.timeout_add(160, lambda: (self.elegir(nombre) if self._pendiente_cat == nombre else None, False)[1])
        return False

    # ------------------------------------------------------------ recientes
    def cargar_recientes(self):
        for h in self.recientes.get_children():
            h.destroy()
        items = []
        for i in Gtk.RecentManager.get_default().get_items():
            uri = i.get_uri()
            if not uri.startswith("file:") or not i.exists():
                continue
            ruta = GLib.filename_from_uri(uri)[0]
            if ruta.startswith(SIN_RECIENTES):
                continue
            items.append((i, ruta))
        items.sort(key=lambda x: x[0].get_modified(), reverse=True)
        if not items:
            return False
        self.recientes.pack_start(ui.etiqueta("RECIENTES", "seccion"), False, False, 6)
        rej = Gtk.Grid(column_spacing=6, row_spacing=2, column_homogeneous=True)
        ahora = time.time()
        for k, (it, ruta) in enumerate(items[:4]):
            b = ui.clases(Gtk.Button(), "plano")
            f = Gtk.Box(spacing=10)
            gicon = it.get_gicon()
            img = Gtk.Image.new_from_gicon(gicon, Gtk.IconSize.LARGE_TOOLBAR) if gicon else ui.icono_app("text-x-generic", 28)
            img.set_pixel_size(28)
            f.pack_start(img, False, False, 0)
            t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            nombre = ui.etiqueta(it.get_display_name(), wrap=False)
            nombre.set_ellipsize(3)
            nombre.set_max_width_chars(22)
            carpeta = os.path.basename(os.path.dirname(ruta))
            t.pack_start(nombre, False, False, 0)
            t.pack_start(ui.etiqueta(f"{carpeta} · {hace(ahora - it.get_modified())}", "suave", "chico", wrap=False), False, False, 0)
            f.pack_start(t, True, True, 0)
            b.add(f)
            b.connect("clicked", lambda _b, u=it.get_uri(): (Gio.AppInfo.launch_default_for_uri(u, None), self.ocultar()))
            rej.attach(b, k % 2, k // 2, 1, 1)
        self.recientes.pack_start(rej, False, False, 0)
        self.recientes.show_all()
        self.recientes.set_visible(not self.buscar.get_text())
        return False

    # ------------------------------------------------------------ acciones
    def _enter(self, _e):
        apps = self.visibles()
        q = self.buscar.get_text().strip()
        if apps:
            self.abrir(apps[0]["info"])
        elif q:
            # la pregunta queda copiada para pegarla en EDUCAT IA
            Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(q, -1)
            self.abrir_cmd("/usr/local/bin/wawa-educat-ia")

    def abrir(self, info):
        try:
            info.launch([], None)
        except GLib.Error:
            pass
        self.ocultar()

    def abrir_cmd(self, cmd):
        ui.lanzar(cmd)
        self.ocultar()

    # ------------------------------------------------------------ mostrar / ocultar
    def mostrar(self):
        if self.win.get_visible():
            self.win.present()
            return
        if self._sucio:
            self.construir()
        self.cat = "Todas"
        self.buscar.set_text("")
        self.filtrar()
        self.win.show()
        self.win.present()
        self.buscar.grab_focus()
        GLib.idle_add(self.cargar_recientes)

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
            # (si se acaba de ocultar por el mismo clic en la W, no se vuelve a abrir)
            self.mostrar()


def main(args):
    ui.aplicar_css()
    residente = "--residente" in args
    menu = Menu(residente)
    if residente:
        ui.residente("menu", menu.alternar, menu.mostrar)
        if "--mostrar" in args:
            menu.mostrar()
    else:
        menu.mostrar()
    Gtk.main()


if __name__ == "__main__":
    main(sys.argv[1:])
