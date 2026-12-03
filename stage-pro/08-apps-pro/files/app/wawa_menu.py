#!/usr/bin/env python3
"""Menú WAWA (maqueta v5): se abre con la W de la barra, abajo a la izquierda.

Buscador (apps; si no hay coincidencias, Enter pregunta a EDUCAT IA), usuario,
categorías, cuadrícula de programas, archivos recientes y barra inferior con
Ayuda WAWA, Ajustes y Apagar. Sigue el tema oscuro o claro.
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


def categoria_de(info):
    cats = set((info.get_categories() or "").split(";"))
    for nombre in ORDEN_PRIORIDAD:
        claves = dict(CATEGORIAS)[nombre]
        if cats & set(claves):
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
    def __init__(self):
        self.apps = programas()
        self.cat = "Todas"
        self.win = ui.ventana("Menú WAWA", 740, 580, "start-here")
        if not ui.panel_flotante(self.win, izquierda=True, abajo=True, margen=10):
            self.win.set_position(Gtk.WindowPosition.CENTER)
        self.win.set_size_request(740, 580)
        ui.cerrar_al_salir(self.win)
        self.win.connect("destroy", Gtk.main_quit)

        raiz = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.win.add(raiz)

        arriba = Gtk.Box()
        for m, v in (("start", 20), ("end", 20), ("top", 18), ("bottom", 12)):
            getattr(arriba, "set_margin_" + m)(v)
        self.buscar = ui.clases(Gtk.SearchEntry(), "busqueda")
        self.buscar.set_placeholder_text("Escribe para buscar apps, archivos o preguntar a EDUCAT IA")
        self.buscar.connect("search-changed", lambda *_: self.dibujar())
        self.buscar.connect("activate", self._enter)
        arriba.pack_start(self.buscar, True, True, 0)
        raiz.pack_start(arriba, False, False, 0)

        medio = Gtk.Box()
        raiz.pack_start(medio, True, True, 0)

        # lateral: usuario y categorías
        lat = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        lat.set_size_request(210, -1)
        for m, v in (("start", 16), ("end", 10), ("bottom", 12)):
            getattr(lat, "set_margin_" + m)(v)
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
        lat.pack_start(u, False, False, 0)
        self.botones = {}
        presentes = {a["cat"] for a in self.apps}
        for nombre in ["Todas"] + [c for c, _ in CATEGORIAS if c in presentes]:
            b = ui.boton(None, "fila-lat")
            b.get_child().pack_start(ui.etiqueta(nombre), True, True, 0)
            b.get_child().set_halign(Gtk.Align.FILL)
            b.connect("clicked", lambda _b, n=nombre: self.elegir(n))
            b.connect("enter-notify-event", lambda _b, _e, n=nombre: self.elegir(n) if not self.buscar.get_text() else None)
            lat.pack_start(b, False, False, 0)
            self.botones[nombre] = b
        medio.pack_start(lat, False, False, 0)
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
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.add(self.flow)
        der.pack_start(scroll, True, True, 0)
        self.recientes = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        der.pack_start(self.recientes, False, False, 0)
        medio.pack_start(der, True, True, 0)

        # barra inferior
        pie = ui.clases(Gtk.Box(spacing=6), "pie")
        pie.set_size_request(-1, 54)
        marca = Gtk.Box(spacing=10)
        marca.set_margin_start(16)
        marca.pack_start(ui.logo(18), False, False, 0)
        marca.pack_start(ui.etiqueta("W A W A   O S   P r o", "suave", "chico", wrap=False), False, False, 0)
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

    # ------------------------------------------------------------
    def elegir(self, nombre):
        if self.cat == nombre and self.flow.get_children():
            return
        self.cat = nombre
        self.dibujar()

    def visibles(self):
        q = self.buscar.get_text().strip().lower()
        if q:
            return [a for a in self.apps if q in a["buscar"]]
        if self.cat == "Todas":
            return self.apps
        return [a for a in self.apps if a["cat"] == self.cat]

    def dibujar(self):
        for n, b in self.botones.items():
            (ui.clases if n == self.cat and not self.buscar.get_text() else ui.quitar_clase)(b, "activo")
        for h in self.flow.get_children():
            h.destroy()
        apps = self.visibles()
        q = self.buscar.get_text().strip()
        self.titulo.set_text(f"Resultados para «{q}»" if q else self.cat)
        self.cuenta.set_text(f"{len(apps)} apps")
        for a in apps:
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
            self.flow.add(b)
        if not apps and q:
            self.flow.add(ui.etiqueta(f"Sin programas. Pulsa Enter para preguntar a EDUCAT IA: «{q}»", "suave"))
        self.flow.show_all()
        self.recientes.set_visible(not q)

    def cargar_recientes(self):
        for h in self.recientes.get_children():
            h.destroy()
        items = [i for i in Gtk.RecentManager.get_default().get_items() if i.exists()]
        items.sort(key=lambda i: i.get_modified(), reverse=True)
        if not items:
            return
        self.recientes.pack_start(ui.etiqueta("RECIENTES", "seccion"), False, False, 6)
        rej = Gtk.Grid(column_spacing=6, row_spacing=2, column_homogeneous=True)
        ahora = time.time()
        for k, it in enumerate(items[:4]):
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
            carpeta = os.path.basename(os.path.dirname(GLib.filename_from_uri(it.get_uri())[0])) if it.get_uri().startswith("file:") else ""
            t.pack_start(nombre, False, False, 0)
            t.pack_start(ui.etiqueta(f"{carpeta} · {hace(ahora - it.get_modified())}", "suave", "chico", wrap=False), False, False, 0)
            f.pack_start(t, True, True, 0)
            b.add(f)
            b.connect("clicked", lambda _b, u=it.get_uri(): (Gio.AppInfo.launch_default_for_uri(u, None), self.win.destroy()))
            rej.attach(b, k % 2, k // 2, 1, 1)
        self.recientes.pack_start(rej, False, False, 0)
        self.recientes.show_all()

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
        self.win.destroy()

    def abrir_cmd(self, cmd):
        ui.lanzar(cmd)
        self.win.destroy()

    def mostrar(self):
        self.win.show_all()
        self.dibujar()
        self.cargar_recientes()
        self.buscar.grab_focus()


def main():
    ui.aplicar_css()
    Menu().mostrar()
    Gtk.main()


if __name__ == "__main__":
    main()
