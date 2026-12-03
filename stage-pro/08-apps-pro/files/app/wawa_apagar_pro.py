#!/usr/bin/env python3
"""Apagar WAWA OS Pro: reemplaza "Opciones de apagado" de Raspberry Pi.

Muestra la W, pregunta qué hacer y, al apagar o reiniciar, deja un aviso
"Apagando WAWA OS Pro…" mientras el sistema se cierra.
"""
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wawa_pro_ui as ui  # noqa: E402
from gi.repository import Gdk, GLib, Gtk  # noqa: E402


def cerrar_sesion():
    if os.environ.get("LABWC_PID") and ui.lanzar("labwc", "--exit"):
        return
    sid = os.environ.get("XDG_SESSION_ID")
    if sid:
        ui.lanzar("loginctl", "terminate-session", sid)
    else:
        ui.lanzar("loginctl", "terminate-user", os.environ.get("USER", ""))


class Apagar:
    def __init__(self):
        self.win = ui.ventana("Apagar WAWA OS Pro", 460, 420, "system-shutdown")
        self.win.set_resizable(False)
        self.win.set_keep_above(True)
        self.win.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.win.connect("destroy", Gtk.main_quit)
        self.win.connect("key-press-event", self._tecla)
        self.pila = Gtk.Stack()
        self.pila.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.win.add(self.pila)
        self.pila.add_named(self._pregunta(), "pregunta")
        self.pila.add_named(self._aviso(), "aviso")

    def _pregunta(self):
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        for m in ("start", "end", "top", "bottom"):
            getattr(caja, "set_margin_" + m)(32)
        caja.pack_start(ui.logo(70), False, False, 6)
        caja.pack_start(ui.etiqueta("¿Qué quieres hacer?", "titulo", xalign=0.5), False, False, 0)
        caja.pack_start(ui.etiqueta("Guarda tus trabajos antes de apagar.", "suave", xalign=0.5),
                        False, False, 0)
        botones = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        botones.set_margin_top(14)
        apagar = ui.boton("Apagar", "primario", icono="system-shutdown")
        apagar.connect("clicked", lambda *_: self._salir("Apagando WAWA OS Pro…", ["systemctl", "poweroff"]))
        reiniciar = ui.boton("Reiniciar", icono="system-reboot")
        reiniciar.connect("clicked", lambda *_: self._salir("Reiniciando WAWA OS Pro…", ["systemctl", "reboot"]))
        sesion = ui.boton("Cerrar sesión", icono="system-log-out")
        sesion.connect("clicked", lambda *_: (cerrar_sesion(), self.win.destroy()))
        cancelar = ui.boton("Cancelar", "plano")
        cancelar.connect("clicked", lambda *_: self.win.destroy())
        for b in (apagar, reiniciar, sesion, cancelar):
            botones.pack_start(b, False, False, 0)
        caja.pack_start(botones, False, False, 0)
        self.boton_apagar = apagar
        return caja

    def _aviso(self):
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        caja.set_valign(Gtk.Align.CENTER)
        caja.pack_start(ui.logo(90), False, False, 0)
        self.texto_aviso = ui.etiqueta("", "titulo", xalign=0.5)
        caja.pack_start(self.texto_aviso, False, False, 0)
        caja.pack_start(ui.etiqueta("Hasta pronto.", "suave", xalign=0.5), False, False, 0)
        spin = Gtk.Spinner()
        spin.start()
        caja.pack_start(spin, False, False, 6)
        return caja

    def _salir(self, texto, cmd):
        self.texto_aviso.set_text(texto)
        self.pila.set_visible_child_name("aviso")
        # un instante para que se vea el aviso; luego la pantalla de Plymouth toma el relevo
        GLib.timeout_add(900, lambda: (subprocess.Popen(cmd), False)[1])

    def _tecla(self, _w, ev):
        if ev.keyval == Gdk.KEY_Escape and self.pila.get_visible_child_name() == "pregunta":
            self.win.destroy()

    def mostrar(self):
        self.win.show_all()
        self.boton_apagar.grab_focus()


def main():
    ui.aplicar_css()
    Apagar().mostrar()
    Gtk.main()


if __name__ == "__main__":
    main()
