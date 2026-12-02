"""Visor de formas de onda al estilo de LTspice: fondo negro, nombres de las trazas arriba en su color,
tensiones a la izquierda y corrientes a la derecha, selector de señales y dos cursores con lectura de
Δx, Δy y 1/Δx. Cada señal tiene un color; el esquemático va en línea llena, el PEX en guiones y el LVS en
puntos."""
from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QPushButton, QSplitter, QVBoxLayout, QWidget)
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT
from matplotlib.figure import Figure
from matplotlib.ticker import EngFormatter, Formatter

from ..flujo import nombre_bonito
from ..medidas import _PREFIJOS, FILAS, _exp3, medir

# Colores de traza en el orden en que los asigna LTspice (aproximación de su paleta por defecto).
COLORES = ["#00ff00", "#0080ff", "#ff0000", "#00ffff", "#ff00ff", "#ffff00", "#ff8000", "#80ff80",
           "#8080ff", "#ff8080", "#c0c0c0", "#008000"]
ESTILOS = {"Esquemático": "-", "PEX": "--", "LVS": ":"}
TEMA = {
    True: {"fondo": "black", "ejes": "#a0a0a0", "grilla": "#505050", "texto": "#d0d0d0", "cursor": "white"},
    False: {"fondo": "white", "ejes": "#404040", "grilla": "#c8c8c8", "texto": "#202020", "cursor": "black"},
}


def _eng(v: float, unidad: str) -> str:
    if v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v))):
        return "—"
    return EngFormatter(unit=unidad, places=4, sep="")(v).replace("u", "µ")


def _eng_pos(v: float, unidad: str, span: float) -> str:
    """Posición con los decimales justos para resolver span/1000 (un cursor en 127.0838 µs dentro de una
    ventana de 1 ns se lee 127.083812 µs, no 127.0838 µs)."""
    if v is None or not math.isfinite(v) or not span or not math.isfinite(span):
        return _eng(v, unidad)
    e = _exp3(v)
    dec = max(0, min(9, int(math.ceil(-math.log10(span / 1000 / 10 ** e)))))
    return f"{v / 10 ** e:.{dec}f}{_PREFIJOS[e]}{unidad}"


def origen_eje(lo: float, hi: float) -> float:
    """Origen redondo para las marcas del eje x cuando la ventana es diminuta frente al valor (zoom de flanco en
    127 µs con ventana de 1 ns); 0 si no hace falta."""
    lo, hi = min(lo, hi), max(lo, hi)
    span = hi - lo
    if not (span > 0) or max(abs(lo), abs(hi)) <= 200 * span:
        return 0.0
    paso = 10 ** math.ceil(math.log10(span))
    return math.floor(lo / paso) * paso


def texto_origen(lo: float, hi: float, unidad: str) -> str:
    o = origen_eje(lo, hi)
    if not o:
        return ""
    return "eje: t − " + _eng_pos(o, unidad, 10 ** math.ceil(math.log10(abs(hi - lo))) * 1000)


class FormatoEje(Formatter):
    """Eje de ingeniería; con ventana diminuta, las marcas van relativas a origen_eje (+200ps, +400ps…). El
    origen se escribe abajo a la izquierda del gráfico (texto_origen)."""

    def __init__(self, unidad: str):
        self.unidad = unidad
        self.base = EngFormatter(unit=unidad, sep="")
        self.origen = 0.0

    def set_locs(self, locs):
        super().set_locs(locs)
        self.base.set_axis(self.axis)
        if self.axis is not None:
            self.base.set_locs(locs)
            self.origen = origen_eje(*self.axis.get_view_interval())

    def __call__(self, x, pos=None):
        if not self.origen:
            return self.base(x, pos).replace("u", "µ")
        d = x - self.origen
        return ("+" if d >= 0 else "") + self.base(d, pos).replace("u", "µ")

    def get_offset(self):
        return ""


def _unidad(senal: str, eje: bool = False) -> str:
    if eje:
        return "s" if senal == "time" else "V"
    return "A" if senal.startswith("i(") else "V"


class Grafico(QWidget):
    pedir_zoom = Signal(float, float)     # t0, t1: simular fino el tramo entre los cursores

    def __init__(self, parent=None):
        super().__init__(parent)
        self.ondas = []
        self.colores: dict[str, str] = {}
        self.seleccion: list[str] = []
        self.cursores = [None, None]      # posición x
        self._lineas_cursor, self._textos_cursor = [], []
        self._arrastre = None
        self.oscuro = True

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        division = QSplitter(Qt.Horizontal)
        izq = QWidget()
        li = QVBoxLayout(izq)
        li.setContentsMargins(0, 0, 0, 0)
        self.fig = Figure(figsize=(7, 4.5))
        self.canvas = FigureCanvasQTAgg(self.fig)
        self.toolbar = NavigationToolbar2QT(self.canvas, self)
        li.addWidget(self.toolbar)
        li.addWidget(self.canvas, 1)
        self.lbl_cursor = QLabel()
        self.lbl_cursor.setTextFormat(Qt.RichText)
        self.lbl_cursor.setStyleSheet("font-family: Consolas, monospace; padding: 4px;")
        li.addWidget(self.lbl_cursor)
        division.addWidget(izq)

        der = QWidget()
        ld = QVBoxLayout(der)
        ld.setContentsMargins(4, 0, 0, 0)
        ld.addWidget(QLabel("<b>Señales</b> (tildar para graficar)"))
        self.txt_filtro = QLineEdit()
        self.txt_filtro.setPlaceholderText("Filtrar, p. ej. out o x1.")
        self.txt_filtro.textChanged.connect(self._filtrar)
        ld.addWidget(self.txt_filtro)
        self.lista = QListWidget()
        self.lista.itemChanged.connect(self._cambio_lista)
        ld.addWidget(self.lista, 1)
        fila = QHBoxLayout()
        fila.addWidget(QLabel("Cursores sobre:"))
        self.cmb_traza = QComboBox()
        self.cmb_traza.currentIndexChanged.connect(lambda *_: self._actualizar_cursores())
        fila.addWidget(self.cmb_traza, 1)
        ld.addLayout(fila)
        self.chk_cursores = QCheckBox("Mostrar cursores (arrastrar las líneas)")
        self.chk_cursores.setChecked(True)
        self.chk_cursores.toggled.connect(lambda *_: self.redibujar())
        ld.addWidget(self.chk_cursores)
        ld.addWidget(QLabel("<b>Mediciones</b> (traza de los cursores, tramo visible)"))
        self.lbl_medidas = QLabel()
        self.lbl_medidas.setTextFormat(Qt.RichText)
        self.lbl_medidas.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.lbl_medidas.setStyleSheet("font-family: Consolas, monospace;")
        ld.addWidget(self.lbl_medidas)
        ayuda = QLabel("Teclas sobre el gráfico: 1 y 2 llevan cada cursor al mouse.")
        ayuda.setWordWrap(True)
        ayuda.setStyleSheet("color: #666;")
        ld.addWidget(ayuda)
        self.btn_zoom = QPushButton("Zoom de flanco: simular fino entre cursores 1 y 2")
        self.btn_zoom.setToolTip("Corrida gruesa hasta el cursor 1, foto de todos los nodos y corrida fina solo "
                                 "hasta el cursor 2 (pasos de ps). Para medir flancos sin simular todo fino.")
        self.btn_zoom.setEnabled(False)
        self.btn_zoom.clicked.connect(self._zoom)
        ld.addWidget(self.btn_zoom)
        self.chk_oscuro = QCheckBox("Fondo negro (LTspice)")
        self.chk_oscuro.setChecked(True)
        self.chk_oscuro.toggled.connect(self._tema)
        ld.addWidget(self.chk_oscuro)
        division.addWidget(der)
        division.setSizes([800, 230])
        lay.addWidget(division)

        self.canvas.setFocusPolicy(Qt.StrongFocus)
        self.canvas.mpl_connect("figure_enter_event", lambda e: self.canvas.setFocus())
        self.canvas.mpl_connect("key_press_event", self._tecla)
        self.canvas.mpl_connect("button_press_event", self._presionar)
        self.canvas.mpl_connect("motion_notify_event", self._mover)
        self.canvas.mpl_connect("button_release_event", lambda e: setattr(self, "_arrastre", None))
        self.redibujar()

    # ------------------------------------------------------------ datos
    def cargar(self, ondas: list, seleccion_inicial: list[str] | None = None):
        self.ondas = [o for o in ondas if o.ok]
        nombres = []
        for o in self.ondas:
            for s in o.senales():
                if s not in nombres:
                    nombres.append(s)
        nombres.sort(key=lambda s: (s.startswith("i("), "." in s, s))
        if not any(s in nombres for s in self.seleccion):
            self.seleccion = [s for s in (seleccion_inicial or []) if s in nombres] or nombres[:1]
        self.lista.blockSignals(True)
        self.lista.clear()
        for s in nombres:
            it = QListWidgetItem(nombre_bonito(s))
            it.setData(Qt.UserRole, s)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if s in self.seleccion else Qt.Unchecked)
            self.lista.addItem(it)
        self.lista.blockSignals(False)
        self._filtrar(self.txt_filtro.text())
        self._xlim = None
        x = self.ondas[0].x if self.ondas else np.array([])
        if len(x):
            self.cursores = [x[0] + 0.25 * (x[-1] - x[0]), x[0] + 0.75 * (x[-1] - x[0])]
        self._llenar_combo()
        self.redibujar()

    def agregar(self, ondas: list, xlim: tuple[float, float] | None = None):
        """Suma ondas (p. ej. las del zoom de flanco) a las que ya hay, reemplazando las de igual etiqueta."""
        nuevas = [o for o in ondas if o.ok]
        etiquetas = {o.etiqueta for o in nuevas}
        self.ondas = [o for o in self.ondas if o.etiqueta not in etiquetas] + nuevas
        if xlim:
            self._xlim = xlim
        actual = self.cmb_traza.currentData()
        self._llenar_combo()
        if actual and nuevas:   # mediciones y cursores pasan a la traza fina de la misma señal
            for i in range(self.cmb_traza.count()):
                if tuple(self.cmb_traza.itemData(i)) == (actual[0], nuevas[0].etiqueta):
                    self.cmb_traza.setCurrentIndex(i)
                    break
        self.redibujar()

    def _zoom(self):
        if None not in self.cursores:
            t0, t1 = sorted(self.cursores)
            self.pedir_zoom.emit(float(t0), float(t1))

    def _filtrar(self, texto: str):
        t = texto.lower().strip()
        for i in range(self.lista.count()):
            it = self.lista.item(i)
            it.setHidden(bool(t) and t not in it.text().lower())

    def _cambio_lista(self, it):
        s = it.data(Qt.UserRole)
        if it.checkState() == Qt.Checked and s not in self.seleccion:
            self.seleccion.append(s)
        elif it.checkState() != Qt.Checked and s in self.seleccion:
            self.seleccion.remove(s)
        self._llenar_combo()
        self.redibujar()

    def _llenar_combo(self):
        actual = self.cmb_traza.currentData()
        self.cmb_traza.blockSignals(True)
        self.cmb_traza.clear()
        for s in self.seleccion:
            for o in self.ondas:
                if s in o.datos:
                    self.cmb_traza.addItem(f"{nombre_bonito(s)} [{o.etiqueta}]", (s, o.etiqueta))
        i = next((k for k in range(self.cmb_traza.count())
                  if actual is not None and tuple(self.cmb_traza.itemData(k)) == tuple(actual)), 0)
        self.cmb_traza.setCurrentIndex(i)
        self.cmb_traza.blockSignals(False)

    def _tema(self, oscuro: bool):
        self.oscuro = oscuro
        self.redibujar()

    def _color(self, s: str) -> str:
        if s not in self.colores:
            self.colores[s] = COLORES[len(self.colores) % len(COLORES)]
        return self.colores[s]

    # ------------------------------------------------------------ dibujo
    def redibujar(self):
        t = TEMA[self.oscuro]
        self.fig.clear()
        self.fig.set_facecolor(t["fondo"])
        ax = self.fig.add_subplot(111)
        self.ax = ax
        self.ax_i = None
        for a in (ax,):
            a.set_facecolor(t["fondo"])
        if not self.ondas:
            ax.axis("off")
            ax.text(0.5, 0.5, "Configurá la celda y apretá «Simular».\nAcá aparece la simulación, como en LTspice.",
                    ha="center", va="center", color=t["texto"], transform=ax.transAxes)
            self.canvas.draw_idle()
            self.lbl_cursor.setText("")
            return
        eje = self.ondas[0].eje
        hay_i = any(s.startswith("i(") for s in self.seleccion)
        if hay_i:
            self.ax_i = ax.twinx()
        etiquetas = []
        for s in self.seleccion:
            for o in self.ondas:
                if s not in o.datos:
                    continue
                destino = self.ax_i if s.startswith("i(") else ax
                zoom = o.etiqueta.endswith("(zoom)")
                destino.plot(o.x, o.datos[s], ESTILOS.get(o.etiqueta.split(" (")[0], "-"), color=self._color(s),
                             lw=2.4 if zoom else 1.2, alpha=0.9 if zoom else 1.0)
            etiquetas.append((nombre_bonito(s), self._color(s)))
        for a in [ax] + ([self.ax_i] if self.ax_i else []):
            a.tick_params(colors=t["ejes"], labelsize=8)
            for lado in a.spines.values():
                lado.set_color(t["ejes"])
            a.grid(True, color=t["grilla"], ls=":", lw=0.7)
        ax.xaxis.set_major_formatter(FormatoEje(_unidad(eje, True)))
        ax.yaxis.set_major_formatter(EngFormatter(unit="V", sep=""))
        if self.ax_i:
            self.ax_i.yaxis.set_major_formatter(EngFormatter(unit="A", sep=""))
        x = self.ondas[0].x
        if getattr(self, "_xlim", None):
            ax.set_xlim(*self._xlim)          # se conserva el zoom al tildar o destildar señales
        elif len(x):
            ax.set_xlim(x[0], x[-1])
        # nombres de las trazas arriba, en su color (como LTspice)
        n = max(len(etiquetas), 1)
        for k, (nombre, color) in enumerate(etiquetas):
            self.fig.text(0.08 + 0.86 * (k + 0.5) / n, 0.965, nombre, color=color, ha="center", va="top",
                          fontsize=9, fontweight="bold")
        estilos = "   ".join(f"{e}: {'───' if s == '-' else '- - -' if s == '--' else '·····'}"
                             for e, s in ESTILOS.items() if any(o.etiqueta == e for o in self.ondas))
        if any(o.etiqueta.endswith("(zoom)") for o in self.ondas):
            estilos += "   zoom fino: trazo grueso"
        self.fig.text(0.99, 0.01, estilos, color=t["texto"], ha="right", va="bottom", fontsize=8)
        ancho = max(self.fig.get_size_inches()[0] * self.fig.dpi, 300)
        izq, der = 62 / ancho, 62 / ancho                    # márgenes en píxeles: «800mV» no se corta
        self.fig.subplots_adjust(left=izq, right=1 - (der if self.ax_i else 28 / ancho), top=0.91, bottom=0.1)
        self._lineas_cursor, self._textos_cursor = [], []
        if self.chk_cursores.isChecked() and None not in self.cursores:
            for k, xc in enumerate(self.cursores):
                self._lineas_cursor.append(ax.axvline(xc, color=t["cursor"], lw=0.9, ls="-." if k else "--"))
                self._textos_cursor.append(ax.text(xc, 1.0, f" {k + 1}", color=t["cursor"],
                                                   transform=ax.get_xaxis_transform(), va="bottom", fontsize=8))
        # origen del eje x abajo a la izquierda (a la derecha va la leyenda de estilos)
        self._txt_origen = self.fig.text(0.01, 0.01, texto_origen(*ax.get_xlim(), _unidad(eje, True)),
                                         color=t["texto"], ha="left", va="bottom", fontsize=8)

        def zoom(a):
            self._xlim = a.get_xlim()
            self._txt_origen.set_text(texto_origen(*self._xlim, _unidad(eje, True)))
            self._actualizar_medidas()
        ax.callbacks.connect("xlim_changed", zoom)
        self.btn_zoom.setEnabled(eje == "time" and None not in self.cursores)
        self.canvas.draw_idle()
        self._actualizar_cursores()

    # ------------------------------------------------------------ mediciones
    def _actualizar_medidas(self):
        if not self.ondas:
            self.lbl_medidas.setText("")
            return
        s, o = self._traza_cursor()
        if s is None:
            self.lbl_medidas.setText("Tildá una señal.")
            return
        x0, x1 = self.ax.get_xlim()
        es_t = o.eje == "time"
        r = medir(o.x, o.datos[s], min(x0, x1), max(x0, x1), es_tiempo=es_t)
        uy = _unidad(s)
        filas = []
        for nombre, clave, u in FILAS:
            if not es_t and clave in ("periodo", "frecuencia", "duty", "subida", "bajada"):
                continue
            v = r[clave]
            texto = (f"{v:.2f} %".replace(".", ",") if (u == "%" and v == v) else
                     _eng(v, u or uy))
            if r.get(clave + "_lim"):
                texto = (f"<span style='color:#d97706' title='El flanco quedó entre menos de 3 puntos: "
                         f"bajá «Maximum timestep» en el análisis'>≤ {texto} (paso)</span>")
            filas.append(f"<tr><td>{nombre}</td><td align='right'>&nbsp;{texto}</td></tr>")
        self.lbl_medidas.setText(f"{nombre_bonito(s)} [{o.etiqueta}]<table>{''.join(filas)}</table>")

    # ------------------------------------------------------------ cursores
    def _traza_cursor(self):
        d = self.cmb_traza.currentData()
        if not d:
            return None, None
        s, et = d
        o = next((o for o in self.ondas if o.etiqueta == et), None)
        return s, o

    def _valor(self, o, s, xc):
        x, y = o.x, o.datos[s]
        if len(x) < 2:
            return math.nan
        orden = np.argsort(x) if x[0] > x[-1] else slice(None)
        return float(np.interp(xc, x[orden], y[orden]))

    def _actualizar_cursores(self):
        self._actualizar_medidas()
        if not self.ondas or not self.chk_cursores.isChecked() or None in self.cursores:
            self.lbl_cursor.setText("")
            return
        s, o = self._traza_cursor()
        eje = self.ondas[0].eje
        ux = _unidad(eje, True)
        if s is None:
            self.lbl_cursor.setText("Tildá una señal para leerla con los cursores.")
            return
        uy = _unidad(s)
        x1, x2 = self.cursores
        y1, y2 = self._valor(o, s, x1), self._valor(o, s, x2)
        dx, dy = x2 - x1, y2 - y1
        lo, hi = self.ax.get_xlim() if getattr(self, "ax", None) is not None else (x1, x2)
        span = abs(hi - lo) or abs(dx)
        inv = 1 / dx if dx else math.nan
        pend = dy / dx if dx else math.nan
        self.lbl_cursor.setText(
            f"<b>{nombre_bonito(s)} [{o.etiqueta}]</b> &nbsp; "
            f"Cursor 1: {_eng_pos(x1, ux, span)} · {_eng(y1, uy)} &nbsp;|&nbsp; "
            f"Cursor 2: {_eng_pos(x2, ux, span)} · {_eng(y2, uy)}"
            f"<br>Diferencia: Δx = {_eng(dx, ux)} &nbsp; Δy = {_eng(dy, uy)} &nbsp; "
            f"1/Δx = {_eng(inv, 'Hz' if ux == 's' else '/V')} &nbsp; Δy/Δx = {_eng(pend, uy + '/' + ux)}")

    def _mover_linea(self, k: int, x: float):
        if getattr(self, "_lineas_cursor", None):
            self._lineas_cursor[k].set_xdata([x, x])
            self._textos_cursor[k].set_x(x)
            self.canvas.draw_idle()

    def _tecla(self, ev):
        """«1» / «2»: lleva ese cursor a la posición del mouse."""
        if ev.key not in ("1", "2") or ev.xdata is None or ev.inaxes is None or None in self.cursores:
            return
        if not self.chk_cursores.isChecked():
            self.chk_cursores.setChecked(True)
        k = int(ev.key) - 1
        self.cursores[k] = ev.xdata
        self._mover_linea(k, ev.xdata)
        self._actualizar_cursores()

    def _presionar(self, ev):
        if ev.inaxes is None or ev.xdata is None or not self.chk_cursores.isChecked() or self.toolbar.mode:
            return
        if None in self.cursores:
            return
        # el cursor más cercano (en píxeles); si está lejos, se lleva igual el más cercano al clic
        px = [abs(self.ax.transData.transform((c, 0))[0] - ev.x) for c in self.cursores]
        self._arrastre = int(np.argmin(px))
        self._mover(ev)

    def _mover(self, ev):
        if self._arrastre is None or ev.xdata is None or ev.inaxes is None:
            return
        self.cursores[self._arrastre] = ev.xdata
        self._mover_linea(self._arrastre, ev.xdata)
        self._actualizar_cursores()
