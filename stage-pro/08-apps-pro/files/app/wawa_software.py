#!/usr/bin/env python3
"""Software WAWA (maqueta v5): tienda curada de WAWA OS Pro.

Lateral con Destacados, categorías e Instalados; buscador; colección destacada; tarjetas
con Instalar / Instalado; panel de detalle con origen, lo que necesita y la clave del
personal WAWA (contraseña de root, vía sudo). Sin la clave, se puede dejar un pedido que
el personal instala en su próxima visita.
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wawa_pro_ui as ui  # noqa: E402
from gi.repository import GLib, Gtk  # noqa: E402

CATALOGO = "/etc/wawa/software.json"
AYUDANTE = "/usr/local/sbin/wawa-software-root"
PEDIDOS = os.path.join(ui.CFG, "pedidos.json")
PIAPPS = os.path.expanduser("~/pi-apps")
ORIGEN = {"debian": "Debian", "raspberrypi": "Raspberry Pi", "pi-apps": "Pi-Apps"}


def cargar():
    try:
        with open(CATALOGO, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"categorias": [], "apps": []}


def instalados():
    _, salida = ui.correr("dpkg-query", "-W", "-f=${Package} ${db:Status-Abbrev}\n", timeout=30)
    return {l.split()[0] for l in salida.splitlines() if len(l.split()) > 1 and l.split()[1].startswith("ii")}


def esta(app, inst):
    if app.get("origen") == "pi-apps":
        return False
    return any(g and all(p in inst for p in g) for g in (app.get("paquetes", []), app.get("alternativa", [])))


def actualizaciones():
    """Cuántas actualizaciones del sistema hay (las cuenta un temporizador del sistema)."""
    try:
        return int(open("/var/lib/wawa/actualizaciones").read().strip() or 0)
    except (OSError, ValueError):
        return 0


def leer_pedidos():
    try:
        return json.load(open(PEDIDOS, encoding="utf-8"))
    except Exception:
        return []


def guardar_pedidos(lista):
    os.makedirs(ui.CFG, exist_ok=True)
    json.dump(lista, open(PEDIDOS, "w", encoding="utf-8"))


class Tienda:
    def __init__(self):
        self.datos = cargar()
        self.apps = {a["id"]: a for a in self.datos.get("apps", [])}
        self.inst = set()
        self.ocupado = False
        self.vista = "Destacados"
        self.texto = ""
        self.elegida = None

        self.win = ui.ventana("Software WAWA", 1220, 700, "wawa-software")
        self.win.connect("destroy", Gtk.main_quit)
        raiz = Gtk.Box()
        self.win.add(raiz)

        # lateral
        lat = ui.clases(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2), "lateral")
        lat.set_size_request(220, -1)
        for m in ("start", "end", "top"):
            getattr(lat, "set_margin_" + m)(0)
        cab = Gtk.Box(spacing=10)
        for m in ("start", "top", "bottom"):
            getattr(cab, "set_margin_" + m)(16)
        cab.pack_start(ui.icono_app("wawa-software", 30), False, False, 0)
        cab.pack_start(ui.etiqueta("Software WAWA", "negrita"), False, False, 0)
        lat.pack_start(cab, False, False, 0)
        self.botones_lat = {}
        for nombre in ["Destacados"] + self.datos.get("categorias", []) + ["Instalados"]:
            b = ui.boton(None, "fila-lat")
            b.get_child().pack_start(ui.etiqueta(nombre), True, True, 0)
            b.get_child().set_halign(Gtk.Align.FILL)
            b.set_margin_start(10)
            b.set_margin_end(10)
            b.connect("clicked", lambda _b, n=nombre: self.ir(n))
            lat.pack_start(b, False, False, 0)
            self.botones_lat[nombre] = b
        raiz.pack_start(lat, False, False, 0)

        # centro
        centro = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        for m in ("start", "end", "top", "bottom"):
            getattr(centro, "set_margin_" + m)(18)
        self.buscar = ui.clases(Gtk.SearchEntry(), "busqueda")
        self.buscar.set_placeholder_text("Buscar programas (p. ej. «impresión 3D»)")
        self.buscar.connect("search-changed", self._buscar)
        centro.pack_start(self.buscar, False, False, 0)
        self.cuerpo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.add(self.cuerpo)
        centro.pack_start(scroll, True, True, 0)
        raiz.pack_start(centro, True, True, 0)

        # detalle
        self.det = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.det.set_size_request(320, -1)
        for m in ("start", "end", "top", "bottom"):
            getattr(self.det, "set_margin_" + m)(18)
        raiz.pack_start(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL), False, False, 0)
        raiz.pack_start(self.det, False, False, 0)

    # ------------------------------------------------------------ navegación
    def ir(self, vista):
        self.vista = vista
        for n, b in self.botones_lat.items():
            (ui.clases if n == vista else ui.quitar_clase)(b, "activo")
        self.dibujar()

    def _buscar(self, e):
        self.texto = e.get_text().strip().lower()
        self.dibujar()

    def lista_actual(self):
        apps = self.datos.get("apps", [])
        if self.texto:
            return [a for a in apps if self.texto in (a["nombre"] + " " + a["desc"] + " " + a["cat"]).lower()]
        if self.vista == "Destacados":
            return [self.apps[i] for i in self.datos.get("destacados", []) if i in self.apps]
        if self.vista == "Instalados":
            return [a for a in apps if esta(a, self.inst)]
        return [a for a in apps if a["cat"] == self.vista]

    def dibujar(self):
        for h in self.cuerpo.get_children():
            h.destroy()
        if self.vista == "Destacados" and not self.texto:
            self._actualizaciones()
            self._pedidos_pendientes()
            self._coleccion()
        titulo = ("Resultados" if self.texto else self.vista)
        self.cuerpo.pack_start(ui.etiqueta(titulo, "titulo"), False, False, 0)
        flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True,
                           min_children_per_line=2, max_children_per_line=3,
                           column_spacing=12, row_spacing=12)
        apps = self.lista_actual()
        for a in apps:
            flow.add(self.tarjeta(a))
        if not apps:
            flow.add(ui.etiqueta("No hay programas que coincidan.", "suave"))
        self.cuerpo.pack_start(flow, False, False, 0)
        self.cuerpo.show_all()
        if self.elegida is None and apps:
            self.detalle(apps[0])

    def _coleccion(self):
        col = self.datos.get("coleccion")
        if not col:
            return
        b = ui.clases(Gtk.Box(spacing=16), "banner")
        iconos = Gtk.Box(spacing=8)
        for i in col["apps"]:
            if i in self.apps:
                iconos.pack_start(ui.icono_app(self.apps[i]["icono"], 44), False, False, 0)
        b.pack_start(iconos, False, False, 0)
        tx = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        tx.set_valign(Gtk.Align.CENTER)
        tx.pack_start(ui.etiqueta(col["titulo"], "titulo"), False, False, 0)
        tx.pack_start(ui.etiqueta(col["texto"], "chico"), False, False, 0)
        b.pack_start(tx, True, True, 0)
        linea = Gtk.Box(spacing=6, valign=Gtk.Align.CENTER)
        for color, ancho in ((ui.MAG, 40), (ui.VER, 22)):
            d = Gtk.DrawingArea()
            d.set_size_request(ancho, 4)
            d.connect("draw", lambda w, cr, c=color: (cr.set_source_rgb(*[int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]),
                                                      cr.paint()))
            linea.pack_start(d, False, False, 0)
        b.pack_end(linea, False, False, 0)
        self.cuerpo.pack_start(b, False, False, 0)

    def _actualizaciones(self):
        n = actualizaciones()
        if n <= 0:
            return
        caja = ui.clases(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8), "aviso")
        caja.pack_start(ui.etiqueta(f"Hay {n} actualizaciones del sistema", "negrita"), False, False, 0)
        caja.pack_start(ui.etiqueta("Mejoras y arreglos de seguridad. Las instala el personal WAWA; "
                                    "conviene tener el equipo enchufado e internet estable.", "suave"), False, False, 0)
        fila = Gtk.Box(spacing=8)
        clave = Gtk.Entry(visibility=False, placeholder_text="Clave del personal WAWA")
        fila.pack_start(clave, True, True, 0)
        b = ui.boton("Actualizar el sistema", "primario")
        b.connect("clicked", lambda *_: self.operar("actualizar", ["sistema"], clave.get_text()))
        fila.pack_start(b, False, False, 0)
        caja.pack_start(fila, False, False, 0)
        self.cuerpo.pack_start(caja, False, False, 0)

    def _pedidos_pendientes(self):
        pedidos = [p for p in leer_pedidos() if p in self.apps and not esta(self.apps[p], self.inst)]
        if not pedidos:
            return
        caja = ui.clases(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8), "aviso")
        nombres = ", ".join(self.apps[p]["nombre"] for p in pedidos)
        caja.pack_start(ui.etiqueta(f"Pedidos pendientes para el personal WAWA: {nombres}", "negrita"), False, False, 0)
        fila = Gtk.Box(spacing=8)
        clave = Gtk.Entry(visibility=False, placeholder_text="Clave del personal WAWA")
        fila.pack_start(clave, True, True, 0)
        b = ui.boton("Instalar pedidos", "primario")
        b.connect("clicked", lambda *_: self.instalar_varios(pedidos, clave.get_text()))
        fila.pack_start(b, False, False, 0)
        caja.pack_start(fila, False, False, 0)
        self.cuerpo.pack_start(caja, False, False, 0)

    # ------------------------------------------------------------ tarjetas y detalle
    def tarjeta(self, app):
        ev = Gtk.EventBox()
        caja = ui.clases(Gtk.Box(spacing=12), "tarjeta-app")
        if self.elegida and self.elegida["id"] == app["id"]:
            ui.clases(caja, "elegida")
        caja.pack_start(ui.icono_app(app.get("icono"), 48), False, False, 0)
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        v.pack_start(ui.etiqueta(app["nombre"], "negrita"), False, False, 0)
        d = ui.etiqueta(app["desc"], "suave", "chico", max_chars=26)
        d.set_lines(2)
        d.set_ellipsize(3)
        v.pack_start(d, False, False, 0)
        fila = Gtk.Box()
        if esta(app, self.inst):
            ok = ui.clases(Gtk.Box(), "ok")
            ok.pack_start(Gtk.Label(label="Instalado"), False, False, 0)
            fila.pack_start(ok, False, False, 0)
        else:
            b = ui.boton("Ver" if app.get("origen") == "pi-apps" else "Instalar", "pildora")
            b.connect("clicked", lambda *_: self.detalle(app))
            fila.pack_start(b, False, False, 0)
        v.pack_start(fila, False, False, 4)
        caja.pack_start(v, True, True, 0)
        ev.add(caja)
        ev.connect("button-press-event", lambda *_: self.detalle(app))
        return ev

    def detalle(self, app):
        self.elegida = app
        for h in self.det.get_children():
            h.destroy()
        cab = Gtk.Box(spacing=14)
        cab.pack_start(ui.icono_app(app.get("icono"), 56), False, False, 0)
        tx = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER)
        tx.pack_start(ui.etiqueta(app["nombre"], "titulo"), False, False, 0)
        tx.pack_start(ui.etiqueta(app["cat"], "suave", "chico"), False, False, 0)
        cab.pack_start(tx, True, True, 0)
        self.det.pack_start(cab, False, False, 0)
        self.det.pack_start(ui.etiqueta(app["desc"], "suave", max_chars=36), False, False, 0)

        chips = Gtk.Box(spacing=8, homogeneous=True)
        instalado = esta(app, self.inst)
        necesita = "nada más" if instalado else ("internet" + (f" · {app['peso']}" if app.get("peso") else ""))
        for t, v in (("Origen", ORIGEN.get(app.get("origen", "debian"), "Debian")), ("Necesita", necesita)):
            c = ui.clases(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2), "tarjeta")
            c.pack_start(ui.etiqueta(t, "suave", "chico"), False, False, 0)
            c.pack_start(ui.etiqueta(v, "negrita", "chico"), False, False, 0)
            chips.pack_start(c, True, True, 0)
        self.det.pack_start(chips, False, False, 0)

        if app.get("origen") == "pi-apps":
            self.det.pack_start(ui.etiqueta("Este programa se instala desde Pi-Apps, la tienda comunitaria "
                                            "para Raspberry Pi.", "suave", max_chars=36), False, False, 0)
            b = ui.boton("Abrir en Pi-Apps", "primario")
            b.connect("clicked", lambda *_: self.pi_apps(app))
            self.det.pack_start(b, False, False, 0)
        elif instalado:
            if app.get("abrir"):
                b = ui.boton("Abrir", "primario")
                b.connect("clicked", lambda *_: ui.lanzar("gtk-launch", app["abrir"]))
                self.det.pack_start(b, False, False, 0)
            self._zona_clave(app, "quitar")
        else:
            self._zona_clave(app, "instalar")
        self.estado = ui.etiqueta("", "suave", max_chars=36)
        self.barra = Gtk.ProgressBar()
        self.det.pack_end(self.barra, False, False, 0)
        self.det.pack_end(self.estado, False, False, 0)
        self.det.show_all()
        self.barra.set_visible(self.ocupado)
        # marcar la tarjeta elegida
        if not self.ocupado:
            GLib.idle_add(self._remarcar)

    def _remarcar(self):
        for flow in [h for h in self.cuerpo.get_children() if isinstance(h, Gtk.FlowBox)]:
            for hijo in flow.get_children():
                ev = hijo.get_child()
                caja = ev.get_child() if isinstance(ev, Gtk.EventBox) else None
                if caja is None:
                    continue
                nombre = caja.get_children()[1].get_children()[0].get_text()
                (ui.clases if nombre == self.elegida["nombre"] else ui.quitar_clase)(caja, "elegida")
        return False

    def _zona_clave(self, app, accion):
        aviso = ui.clases(Gtk.Box(), "aviso")
        verbo = "instalar" if accion == "instalar" else "quitar"
        aviso.pack_start(ui.etiqueta(f"Para {verbo} se necesita la clave del personal WAWA. "
                                     + ("Si no está, puedes dejar el pedido y se instala en la próxima visita."
                                        if accion == "instalar" else ""), max_chars=34), True, True, 0)
        self.det.pack_start(aviso, False, False, 0)
        self.det.pack_start(ui.etiqueta("Clave del personal WAWA", "chico"), False, False, 0)
        clave = Gtk.Entry(visibility=False)
        self.det.pack_start(clave, False, False, 0)
        b = ui.boton("Instalar" if accion == "instalar" else "Quitar", "primario" if accion == "instalar" else "secundario")
        b.connect("clicked", lambda *_: self.operar(accion, [app["id"]], clave.get_text()))
        clave.connect("activate", lambda *_: b.clicked())
        self.det.pack_start(b, False, False, 0)
        if accion == "instalar":
            ya = app["id"] in leer_pedidos()
            p = ui.boton("Pedido enviado ✓" if ya else "Dejar pedido al personal", "secundario")
            p.set_sensitive(not ya)
            p.connect("clicked", lambda *_: self.pedir(app, p))
            self.det.pack_start(p, False, False, 0)

    # ------------------------------------------------------------ acciones
    def pedir(self, app, boton):
        lista = leer_pedidos()
        if app["id"] not in lista:
            lista.append(app["id"])
            guardar_pedidos(lista)
        boton.get_child().get_children()[-1].set_text("Pedido enviado ✓")
        boton.set_sensitive(False)
        self.estado.set_text("Listo: aparecerá en Destacados para el personal WAWA.")

    def instalar_varios(self, ids, clave):
        self.operar("instalar", ids, clave)

    def operar(self, accion, ids, clave):
        if self.ocupado:
            return
        if not clave:
            self.estado.set_text("Escribe la clave del personal WAWA.")
            return
        self.ocupado = True
        self._ids = ids
        nombres = ", ".join(self.apps.get(i, {}).get("nombre", "el sistema") for i in ids)
        verbo = {"instalar": "Instalando ", "quitar": "Quitando ", "actualizar": "Actualizando "}[accion]
        self.estado.set_text(verbo + nombres + "…")
        self.barra.show()
        self._pulso = GLib.timeout_add(120, lambda: (self.barra.pulse(), True)[1])
        ui.en_segundo_plano(self._ejecutar, self._fin, accion, ids, clave)

    def _ejecutar(self, accion, ids, clave):
        resultado = (0, "")
        for i in ids:
            proc = subprocess.Popen(["sudo", "-S", "-k", "-p", "", AYUDANTE, accion, i], stdin=subprocess.PIPE,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            proc.stdin.write(clave + "\n")
            proc.stdin.close()
            ultima = ""
            for linea in proc.stdout:
                linea = linea.strip()
                if linea:
                    ultima = linea
                    GLib.idle_add(self.estado.set_text, linea[:90])
            codigo = proc.wait()
            if codigo != 0:
                return codigo, ultima
            resultado = (0, ultima)
        return resultado

    def _fin(self, res):
        GLib.source_remove(self._pulso)
        self.ocupado = False
        codigo, ultima = res if isinstance(res, tuple) else (1, str(res))
        txt = ultima.lower()
        if codigo == 0:
            msg = "Listo."
            pend = [p for p in leer_pedidos() if p not in getattr(self, "_ids", [])]
            guardar_pedidos(pend)
        elif "incorrect" in txt or "sorry" in txt or "password" in txt or "contraseña" in txt:
            msg = "La clave no es correcta."
        else:
            msg = f"No se pudo completar: {ultima[:70]}. ¿Hay internet?"
        app = self.elegida

        def tras(inst):
            self.inst = inst if isinstance(inst, set) else self.inst
            self.dibujar()
            if app:
                self.detalle(app)
            self.estado.set_text(msg)
        ui.en_segundo_plano(instalados, tras)

    def pi_apps(self, app):
        nombre = app.get("piapps", "")
        if os.path.exists(os.path.join(PIAPPS, "gui")):
            ui.lanzar(os.path.join(PIAPPS, "gui"))
            if nombre:
                self.estado.set_text(f"En Pi-Apps busca «{nombre}» y pulsa Instalar.")
            return
        orden = ("echo 'Instalando Pi-Apps (necesita internet)…'; "
                 "wget -qO- https://raw.githubusercontent.com/Botspot/pi-apps/master/install | bash; "
                 "echo; read -p 'Listo. Pulsa Enter para cerrar.' x")
        ui.lanzar("lxterminal", "-e", "bash", "-c", orden) or ui.lanzar("x-terminal-emulator", "-e", "bash", "-c", orden)

    def mostrar(self):
        self.win.show_all()
        self.ir("Destacados")
        ui.en_segundo_plano(instalados, lambda inst: (setattr(self, "inst", inst if isinstance(inst, set) else set()),
                                                      self.dibujar(), self.elegida and self.detalle(self.elegida)))


def main():
    ui.aplicar_css()
    Tienda().mostrar()
    Gtk.main()


if __name__ == "__main__":
    main()
