#!/usr/bin/env python3
"""Bienvenida a WAWA OS Pro: recorrido corto la primera vez que se entra.

  wawa_bienvenida.py           abre el recorrido
  wawa_bienvenida.py --inicio  solo si no se ha visto (lo llama el inicio de sesión)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wawa_pro_ui as ui  # noqa: E402
from gi.repository import Gtk  # noqa: E402

APP = os.path.dirname(os.path.abspath(__file__))
MARCA = os.path.join(ui.CFG, "bienvenida-vista")

PASOS = [
    ("logo", "Bienvenido a WAWA OS Pro",
     "Tu computadora para estudiar, crear y programar. Funciona con o sin internet.", None),
    ("preferences-desktop-theme", "Elige cómo se ve",
     "Tema oscuro o claro, y 12 fondos de escritorio. Lo cambias cuando quieras en Ajustes.",
     ("tema", None)),
    ("wawa-software", "Software WAWA",
     "Instala más programas con un clic: diseño, ciencia, ingeniería, electrónica y programación. "
     "Instalar pide la contraseña de administrador.", ("Abrir Software WAWA", "/usr/local/bin/wawa-software")),
    ("wawa-educat-ia", "EDUCAT IA",
     "Tu asistente de estudio. Con internet usa NOVA; sin internet, la IA que vive en este equipo, "
     "con Wikipedia sin conexión.", ("Probar EDUCAT IA", "/usr/local/bin/wawa-educat-ia")),
    ("preferences-system", "Centro de control",
     "Wi-Fi, Bluetooth, volumen, modo oscuro y batería en un solo lugar. Está en la barra, junto a tus programas.",
     ("Abrir el Centro de control", "/usr/local/bin/wawa-control")),
    ("start-here", "Todo empieza en la W",
     "La W de la barra abre el Menú WAWA: todos tus programas, tus archivos recientes y un buscador "
     "que también le pregunta a EDUCAT IA. Abajo están Ajustes y el botón de apagar.", ("Abrir el Menú WAWA", "/usr/local/bin/wawa-menu")),
]


class Bienvenida:
    def __init__(self):
        self.win = ui.ventana("Bienvenida a WAWA OS Pro", 640, 520, "start-here")
        self.win.set_resizable(False)
        self.win.connect("destroy", Gtk.main_quit)
        raiz = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        for m in ("start", "end", "top", "bottom"):
            getattr(raiz, "set_margin_" + m)(32)
        self.win.add(raiz)

        self.pila = Gtk.Stack()
        self.pila.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT_RIGHT)
        self.pila.set_transition_duration(250)
        for i, paso in enumerate(PASOS):
            self.pila.add_named(self._pagina(*paso), str(i))
        raiz.pack_start(self.pila, True, True, 0)

        puntos = Gtk.Box(spacing=8)
        puntos.set_halign(Gtk.Align.CENTER)
        self.puntos = []
        for _ in PASOS:
            p = Gtk.Box()
            ui.clases(p, "punto")
            puntos.pack_start(p, False, False, 0)
            self.puntos.append(p)
        raiz.pack_start(puntos, False, False, 0)

        pie = Gtk.Box(spacing=10)
        self.saltar = ui.boton("Saltar", "plano")
        self.saltar.connect("clicked", lambda *_: self.terminar())
        self.atras = ui.boton("Atrás")
        self.atras.connect("clicked", lambda *_: self.ir(self.i - 1))
        self.siguiente = ui.boton("Siguiente", "primario")
        self.siguiente.connect("clicked", lambda *_: self.ir(self.i + 1) if self.i < len(PASOS) - 1 else self.terminar())
        pie.pack_start(self.saltar, False, False, 0)
        pie.pack_end(self.siguiente, False, False, 0)
        pie.pack_end(self.atras, False, False, 0)
        raiz.pack_start(pie, False, False, 0)
        self.i = 0

    def _pagina(self, icono, titulo, texto, accion):
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        caja.set_valign(Gtk.Align.CENTER)
        caja.pack_start(ui.logo(90) if icono == "logo" else ui.icono_app(icono, 96), False, False, 0)
        caja.pack_start(ui.etiqueta(titulo, "titulo-grande", xalign=0.5), False, False, 0)
        caja.pack_start(ui.etiqueta(texto, "suave", xalign=0.5, max_chars=52), False, False, 0)
        if accion and accion[0] == "tema":
            fila = Gtk.Box(spacing=10, homogeneous=True)
            fila.set_halign(Gtk.Align.CENTER)
            for nombre, tema in (("Oscuro (recomendado)", "oscuro"), ("Claro", "claro")):
                b = ui.boton(nombre, "primario" if ui.tema_actual() == tema else "")
                b.connect("clicked", lambda _b, t=tema: ui.correr(sys.executable,
                                                                   os.path.join(APP, "wawa_apariencia.py"), "--tema", t))
                fila.pack_start(b, True, True, 0)
            caja.pack_start(fila, False, False, 8)
        elif accion:
            b = ui.boton(accion[0])
            b.set_halign(Gtk.Align.CENTER)
            b.connect("clicked", lambda *_: ui.lanzar(accion[1]))
            caja.pack_start(b, False, False, 8)
        return caja

    def ir(self, i):
        self.i = max(0, min(len(PASOS) - 1, i))
        self.pila.set_visible_child_name(str(self.i))
        for k, p in enumerate(self.puntos):
            ctx = p.get_style_context()
            (ctx.add_class if k == self.i else ctx.remove_class)("activo")
        self.atras.set_sensitive(self.i > 0)
        self.saltar.set_visible(self.i < len(PASOS) - 1)
        self.siguiente.get_child().get_children()[-1].set_text(
            "Empezar" if self.i == len(PASOS) - 1 else "Siguiente")

    def terminar(self):
        os.makedirs(ui.CFG, exist_ok=True)
        open(MARCA, "w").close()
        self.win.destroy()

    def mostrar(self):
        self.win.show_all()
        self.ir(0)


def main():
    if "--inicio" in sys.argv and os.path.exists(MARCA):
        return
    ui.aplicar_css()
    Bienvenida().mostrar()
    Gtk.main()


if __name__ == "__main__":
    main()
