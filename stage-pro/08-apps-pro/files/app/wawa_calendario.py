#!/usr/bin/env python3
"""Calendario de WAWA OS Pro: se abre al tocar la fecha y hora de la Barra WAWA.

Mes con la semana empezando en lunes, el día de hoy en magenta y flechas para ir de
un mes a otro; "Hoy" vuelve al mes actual. En español, sin depender del idioma del
sistema. Con --residente queda cargado y abre al instante (wawa-calendario).
"""
import calendar
import datetime
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wawa_pro_ui as ui  # noqa: E402
from gi.repository import GLib, Gtk  # noqa: E402

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
CORTOS = ["L", "M", "M", "J", "V", "S", "D"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
         "octubre", "noviembre", "diciembre"]
CSS_EXTRA = """
.wp .cal-dia {{ min-width: 38px; min-height: 34px; border-radius: 17px; padding: 0; background-color: transparent; }}
.wp .cal-dia label {{ font-size: 13px; }}
.wp .cal-dia.fuera label {{ color: {gris}; opacity: 0.55; }}
.wp .cal-dia.finde label {{ color: {gris}; }}
.wp .cal-dia.hoy {{ background-color: #E7287B; }}
.wp .cal-dia.hoy label {{ color: #FFFFFF; font-weight: bold; }}
.wp .cal-cab label {{ font-size: 11px; color: {gris}; font-weight: bold; }}
.wp .cal-hora {{ font-family: "URW Gothic", "Questrial", sans-serif; font-size: 34px; }}
"""


class Calendario:
    def __init__(self, residente=False):
        self.residente = residente
        self._oculto_en = 0.0
        hoy = datetime.date.today()
        self.anio, self.mes = hoy.year, hoy.month
        self.win = ui.ventana("Calendario", 340, 380, "x-office-calendar")
        # abajo a la derecha, sobre la hora de la barra
        if not ui.panel_flotante(self.win, derecha=True, abajo=True, margen=8):
            self.win.set_position(Gtk.WindowPosition.CENTER)
        ui.cerrar_al_salir(self.win, cerrar=self.ocultar)
        if residente:
            self.win.connect("delete-event", lambda *_: (self.ocultar(), True)[1])
        else:
            self.win.connect("destroy", Gtk.main_quit)

        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        for m in ("start", "end", "top", "bottom"):
            getattr(caja, "set_margin_" + m)(18)
        self.hora = ui.etiqueta("", "cal-hora")
        self.fecha = ui.etiqueta("", "suave")
        caja.pack_start(self.hora, False, False, 0)
        caja.pack_start(self.fecha, False, False, 0)
        caja.pack_start(Gtk.Separator(), False, False, 4)

        nav = Gtk.Box(spacing=6)
        self.titulo = ui.etiqueta("", "negrita")
        nav.pack_start(self.titulo, True, True, 0)
        for texto, paso in (("‹", -1), ("›", 1)):
            b = ui.boton(texto, "plano")
            b.connect("clicked", lambda _b, p=paso: self.mover(p))
            nav.pack_start(b, False, False, 0)
        hoy_b = ui.boton("Hoy", "secundario")
        hoy_b.connect("clicked", lambda *_: self.ir_hoy())
        nav.pack_start(hoy_b, False, False, 0)
        caja.pack_start(nav, False, False, 0)

        self.rejilla = Gtk.Grid(column_spacing=2, row_spacing=2, column_homogeneous=True)
        caja.pack_start(self.rejilla, False, False, 0)
        self.win.add(caja)
        caja.show_all()
        GLib.timeout_add_seconds(20, self._tic)

    def _tic(self):
        if self.win.get_visible():
            self.pintar_hora()
        return True

    def pintar_hora(self):
        ahora = datetime.datetime.now()
        self.hora.set_text(f"{ahora:%H:%M}")
        self.fecha.set_text(f"{DIAS[ahora.weekday()].capitalize()}, {ahora.day} de {MESES[ahora.month - 1]} de {ahora.year}")

    def pintar_mes(self):
        for h in self.rejilla.get_children():
            h.destroy()
        self.titulo.set_text(f"{MESES[self.mes - 1].capitalize()} {self.anio}")
        for c, d in enumerate(CORTOS):
            lb = ui.clases(Gtk.Label(label=d), "cal-cab")
            self.rejilla.attach(lb, c, 0, 1, 1)
        hoy = datetime.date.today()
        semanas = calendar.Calendar(firstweekday=0).monthdatescalendar(self.anio, self.mes)
        for f, semana in enumerate(semanas, start=1):
            for c, dia in enumerate(semana):
                cls = ["cal-dia"]
                if dia.month != self.mes:
                    cls.append("fuera")
                elif c >= 5:
                    cls.append("finde")
                if dia == hoy:
                    cls.append("hoy")
                b = ui.clases(Gtk.Button(label=str(dia.day)), *cls)
                b.set_relief(Gtk.ReliefStyle.NONE)
                b.set_can_focus(False)
                self.rejilla.attach(b, c, f, 1, 1)
        self.rejilla.show_all()

    def mover(self, paso):
        m = self.mes - 1 + paso
        self.anio += m // 12
        self.mes = m % 12 + 1
        self.pintar_mes()

    def ir_hoy(self):
        hoy = datetime.date.today()
        self.anio, self.mes = hoy.year, hoy.month
        self.pintar_mes()

    def mostrar(self):
        if self.win.get_visible():
            self.win.present()
            return
        self.ir_hoy()
        self.pintar_hora()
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


def css_extra():
    from gi.repository import Gdk
    p = ui.PALETA["claro" if ui.tema_actual() == "claro" else "oscuro"]
    prov = Gtk.CssProvider()
    prov.load_from_data(CSS_EXTRA.format(**p).encode())
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov,
                                             Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)


def main(args):
    ui.aplicar_css()
    css_extra()
    residente = "--residente" in args
    cal = Calendario(residente)
    if residente:
        ui.residente("calendario", cal.alternar, cal.mostrar)
        if "--mostrar" in args:
            cal.mostrar()
    else:
        cal.mostrar()
    Gtk.main()


if __name__ == "__main__":
    main(sys.argv[1:])
