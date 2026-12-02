"""Ventana única de wd_sim: elegir la celda, fijar la condición, los estímulos y el análisis (como en LTspice),
simular esquemático, PEX y LVS en la misma condición y ver las formas de onda."""
from __future__ import annotations

import datetime
import sys
from pathlib import Path

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog, QFormLayout,
    QGridLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMainWindow, QMessageBox,
    QPlainTextEdit, QProgressBar, QPushButton, QScrollArea, QSplitter, QTabWidget, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from .. import flujo
from ..backend import cancelado, cancelar, rearmar
from ..config import cargar_config
from ..medidas import eng_rango
from ..tb import (AYUDA_TIPO, FUENTES_V, PRESETS, TIPOS, Analisis, Condicion, Config, Estimulo, direcciones,
                  estimulos_por_defecto, nodo, subckt_principal)
from .grafico import Grafico
from .logica import Logica

ESQUINAS = {"mos": ["tt", "ss", "ff"], "res": ["typ", "wcs", "bcs"], "cap": ["typ", "wcs", "bcs"],
            "dio": ["tt", "ss", "ff"]}
VALOR_TIPO = {"VDD": "{vdd}", "GND": "0", "DC": "0", "PULSE": "0 {vdd} 1n 50p 50p 5n 10n",
              "SIN": "{vdd/2} {vdd/2} 1meg", "PWL": "0 0 1n {vdd}", "Carga C": "10f", "Carga R": "100k",
              "Abierto": ""}
NOMBRE_ESQUINA = {"mos": "Transistores", "res": "Resistencias", "cap": "Capacitores", "dio": "Diodos"}


class Trabajo(QThread):
    """Corre una función larga en otro hilo. fn(emitir) devuelve el resultado."""
    terminado = Signal(object)
    fallo = Signal(str)
    progreso = Signal(str)

    def __init__(self, fn):
        super().__init__()
        self.fn = fn

    def run(self):
        try:
            self.terminado.emit(self.fn(self.progreso.emit))
        except Exception as e:  # la ventana no debe cerrarse por un error de simulación
            self.fallo.emit(str(e) or type(e).__name__)


# ---------------------------------------------------------------- diálogo de análisis (como LTspice)

class DialogoAnalisis(QDialog):
    """«Edit Simulation Command» de LTspice: pestañas Transient y DC sweep, con la directiva a la vista."""

    def __init__(self, an: Analisis, puertos: list[str], parent=None, preferidos: tuple = ()):
        super().__init__(parent)
        self.setWindowTitle("Análisis (como «Edit Simulation Command» de LTspice)")
        self.resize(520, 330)
        lay = QVBoxLayout(self)
        self.tabs = QTabWidget()
        # Transient
        t = QWidget()
        f = QFormLayout(t)
        self.tstop = QLineEdit(an.tstop)
        self.tstart = QLineEdit(an.tstart)
        self.tmax = QLineEdit(an.tmax)
        self.tmax.setPlaceholderText("automático")
        self.arranque = QCheckBox("Arrancar las fuentes de alimentación en 0 V (rampa de VDD)")
        self.arranque.setChecked(an.arranque)
        self.t_rampa = QLineEdit(an.t_rampa)
        self.uic = QCheckBox("Saltear el punto de operación inicial (uic)")
        self.uic.setChecked(an.uic)
        self.guardar_todo = QCheckBox("Guardar también los nodos internos de las subceldas (archivos grandes)")
        self.guardar_todo.setChecked(an.guardar == "todo")
        self.guardar_todo.setToolTip("Por defecto se guardan los puertos y las redes del primer nivel de la "
                                     "celda: el archivo es chico y se puede usar un paso fino en simulaciones "
                                     "largas.")
        f.addRow("Stop time:", self.tstop)
        f.addRow("Time to start saving data:", self.tstart)
        f.addRow("Maximum timestep:", self.tmax)
        f.addRow("", self.arranque)
        f.addRow("Duración de la rampa:", self.t_rampa)
        f.addRow("", self.uic)
        f.addRow("", self.guardar_todo)
        self.tabs.addTab(t, "Transient")
        # DC sweep
        d = QWidget()
        g = QFormLayout(d)
        self.fuente = QComboBox()
        for p in puertos:
            self.fuente.addItem(p)
        i = self.fuente.findText(an.fuente)
        if i < 0:   # la guardada no es de esta celda: preferir una entrada DC, después la alimentación
            i = next((self.fuente.findText(p) for p in preferidos if p in puertos), 0)
        self.fuente.setCurrentIndex(max(0, i))
        self.inicio = QLineEdit(an.inicio)
        self.fin = QLineEdit(an.fin)
        self.paso = QLineEdit(an.paso)
        g.addRow("Fuente a barrer (puerto):", self.fuente)
        g.addRow("Start value:", self.inicio)
        g.addRow("Stop value:", self.fin)
        g.addRow("Increment:", self.paso)
        g.addRow(QLabel("Se puede usar {vdd}, p. ej. Stop value = {vdd}."))
        self.tabs.addTab(d, "DC sweep")
        self.tabs.setCurrentIndex(1 if an.tipo == "dc" else 0)
        lay.addWidget(self.tabs)
        self.lbl = QLabel()
        self.lbl.setStyleSheet("font-family: Consolas, monospace; color: #0000a0; padding: 6px;")
        lay.addWidget(QLabel("Directiva SPICE:"))
        lay.addWidget(self.lbl)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        for w in (self.tstop, self.tstart, self.tmax, self.t_rampa, self.inicio, self.fin, self.paso):
            w.textChanged.connect(self._ver)
        for w in (self.arranque, self.uic):
            w.toggled.connect(self._ver)
        self.fuente.currentIndexChanged.connect(self._ver)
        self.tabs.currentChanged.connect(self._ver)
        self._ver()

    def analisis(self) -> Analisis:
        return Analisis(tipo="dc" if self.tabs.currentIndex() == 1 else "tran",
                        tstop=self.tstop.text().strip(), tstart=self.tstart.text().strip() or "0",
                        tmax=self.tmax.text().strip(), arranque=self.arranque.isChecked(),
                        t_rampa=self.t_rampa.text().strip() or "20u", uic=self.uic.isChecked(),
                        fuente=self.fuente.currentText(), inicio=self.inicio.text().strip(),
                        fin=self.fin.text().strip(), paso=self.paso.text().strip(),
                        guardar="todo" if self.guardar_todo.isChecked() else "nivel1")

    def _ver(self, *_):
        self.lbl.setText(self.analisis().directiva())


# ---------------------------------------------------------------- estado del entorno

class DialogoEntorno(QDialog):
    def __init__(self, ventana: "VentanaPrincipal"):
        super().__init__(ventana)
        self.v = ventana
        self.setWindowTitle("Entorno de esta PC")
        self.resize(900, 360)
        lay = QVBoxLayout(self)
        self.tbl = QTableWidget(0, 3)
        self.tbl.setHorizontalHeaderLabels(["Componente", "Estado", "Detalle"])
        self.tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.tbl.horizontalHeader().setStretchLastSection(True)
        self.tbl.setEditTriggers(QTableWidget.NoEditTriggers)
        lay.addWidget(self.tbl)
        fila = QHBoxLayout()
        b = QPushButton("Compilar modelos OSDI")
        b.clicked.connect(self._osdi)
        fila.addWidget(b)
        b2 = QPushButton("Revisar de nuevo")
        b2.clicked.connect(self._llenar)
        fila.addWidget(b2)
        fila.addStretch(1)
        lay.addLayout(fila)
        self._llenar()

    def _llenar(self):
        self.tbl.setRowCount(0)
        for nombre, ok, detalle in self.v.cfg.estado():
            r = self.tbl.rowCount()
            self.tbl.insertRow(r)
            self.tbl.setItem(r, 0, QTableWidgetItem(nombre))
            opcional = "opcional" in nombre.lower() or "PEX" in nombre
            it = QTableWidgetItem("Listo" if ok else ("Falta (solo PEX)" if "PEX" in nombre else
                                                      "Opcional" if opcional else "Falta"))
            it.setForeground(Qt.darkGreen if ok else (Qt.darkYellow if opcional else Qt.darkRed))
            self.tbl.setItem(r, 1, it)
            d = QTableWidgetItem(detalle)
            d.setToolTip(detalle)
            self.tbl.setItem(r, 2, d)

    def _osdi(self):
        def tarea(emitir):
            from ..osdi import compilar
            return compilar(self.v.cfg, forzar=False, emitir=emitir)
        self.v.correr(tarea, lambda r: (self.v.log(f"Modelos OSDI: {r[0]} listos, {r[1]} con error."),
                                        self._llenar()), "Compilando modelos OSDI…")


# ---------------------------------------------------------------- ventana

class VentanaPrincipal(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("wd_sim · simulación esquemático / PEX (IHP SG13G2)")
        self.resize(1400, 860)
        self.cfg = cargar_config()
        self.conf = Config()
        self.puertos: list[str] = []
        self.trabajo: Trabajo | None = None
        self._construir()
        self.log(f"Lista. Corridas en {self.cfg.carpeta_corridas}")
        guardadas = flujo.celdas_guardadas()
        if guardadas:
            self._abrir_guardada(guardadas[0])

    # ------------------------------------------------------------ armado
    def _construir(self):
        menu = self.menuBar().addMenu("Herramientas")
        menu.addAction("Entorno de esta PC (ngspice, OSDI, KLayout, kpex)…", lambda: DialogoEntorno(self).exec())
        menu.addAction("Abrir la carpeta de corridas", self._abrir_corridas)

        division = QSplitter(Qt.Horizontal)
        panel = QWidget()
        lp = QVBoxLayout(panel)
        lp.addWidget(self._grupo_celda())
        lp.addWidget(self._grupo_condicion())
        lp.addWidget(self._grupo_estimulos(), 1)
        lp.addWidget(self._grupo_simular())
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(panel)
        scroll.setMinimumWidth(560)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        division.addWidget(scroll)

        der = QWidget()
        ld = QVBoxLayout(der)
        ld.setContentsMargins(0, 0, 0, 0)
        self.tabs_der = QTabWidget()
        self.grafico = Grafico()
        self.logica = Logica(self)
        self.grafico.pedir_zoom.connect(self._zoom_flanco)
        self.tabs_der.addTab(self.grafico, "Simulación (DC / transitorio)")
        self.tabs_der.addTab(self.logica, "Lógica interactiva")
        ld.addWidget(self.tabs_der, 4)
        self.progreso = QProgressBar()
        self.progreso.setRange(0, 0)
        self.progreso.setVisible(False)
        ld.addWidget(self.progreso)
        self.registro = QPlainTextEdit()
        self.registro.setReadOnly(True)
        self.registro.setMaximumBlockCount(3000)
        self.registro.setMaximumHeight(140)
        ld.addWidget(self.registro)
        division.addWidget(der)
        division.setSizes([570, 830])
        self.setCentralWidget(division)
        self.statusBar().showMessage("Listo")

    def _fila_archivo(self, etiqueta: str, filtro: str, ayuda: str, al_cambiar=None):
        h = QWidget()
        hl = QHBoxLayout(h)
        hl.setContentsMargins(0, 0, 0, 0)
        txt = QLineEdit()
        txt.setToolTip(ayuda)
        txt.setPlaceholderText(ayuda)
        b = QPushButton("…")
        b.setFixedWidth(30)

        def elegir():
            ruta, _ = QFileDialog.getOpenFileName(self, etiqueta, txt.text() or str(flujo.REPO), filtro)
            if ruta:
                txt.setText(ruta)
                if al_cambiar:
                    al_cambiar(ruta)
        b.clicked.connect(elegir)
        if al_cambiar:
            txt.editingFinished.connect(lambda: al_cambiar(txt.text()))
        hl.addWidget(txt, 1)
        hl.addWidget(b)
        return txt, h

    def _grupo_celda(self) -> QGroupBox:
        g = QGroupBox("1 · Celda")
        f = QFormLayout(g)
        self.cmb_guardadas = QComboBox()
        self.cmb_guardadas.addItem("(elegir una celda ya configurada)", "")
        for n in flujo.celdas_guardadas():
            self.cmb_guardadas.addItem(n, n)
        self.cmb_guardadas.activated.connect(lambda i: self._abrir_guardada(self.cmb_guardadas.itemData(i)))
        f.addRow("Guardadas:", self.cmb_guardadas)
        self.txt_net, w = self._fila_archivo("Netlist de xschem", "Netlist (*.spice *.cir *.sp)",
                                             "Netlist de simulación exportado de xschem (.spice)",
                                             self._elegir_netlist)
        f.addRow("Netlist (.spice):", w)
        self.txt_gds, w = self._fila_archivo("Layout", "GDS (*.gds *.gds.gz)",
                                             "Se busca solo en el repo; solo hace falta para el PEX")
        f.addRow("Layout (.gds):", w)
        self.txt_lvs, w = self._fila_archivo("Netlist del LVS", "Netlist (*.cir *.spice)",
                                             "Opcional: solo para simular el LVS sin parásitos")
        f.addRow("LVS (opcional):", w)
        self.lbl_subckt = QLabel("—")
        f.addRow("Subcircuito:", self.lbl_subckt)
        return g

    def _grupo_condicion(self) -> QGroupBox:
        g = QGroupBox("2 · Condición (igual para todas las corridas)")
        v = QVBoxLayout(g)
        fila = QHBoxLayout()
        for texto, clave in (("Peor", "peor"), ("Típico", "tipico"), ("Mejor", "mejor")):
            b = QPushButton(texto)
            c = PRESETS[clave]
            b.setToolTip(f"{c.mos}, R {c.res}, C {c.cap}, {c.temp:g} °C, {c.vdd:g} V")
            b.clicked.connect(lambda _=False, k=clave: self._poner_condicion(PRESETS[k]))
            fila.addWidget(b)
        v.addLayout(fila)
        grid = QGridLayout()
        self.cmb = {}
        for i, k in enumerate(ESQUINAS):
            grid.addWidget(QLabel(NOMBRE_ESQUINA[k]), i // 2, (i % 2) * 2)
            c = QComboBox()
            c.addItems(ESQUINAS[k])
            self.cmb[k] = c
            grid.addWidget(c, i // 2, (i % 2) * 2 + 1)
        grid.addWidget(QLabel("Temperatura"), 2, 0)
        self.spn_temp = QDoubleSpinBox()
        self.spn_temp.setRange(-55, 150)
        self.spn_temp.setDecimals(0)
        self.spn_temp.setSuffix(" °C")
        grid.addWidget(self.spn_temp, 2, 1)
        grid.addWidget(QLabel("VDD"), 2, 2)
        self.spn_vdd = QDoubleSpinBox()
        self.spn_vdd.setRange(0.5, 2.0)
        self.spn_vdd.setDecimals(2)
        self.spn_vdd.setSingleStep(0.01)
        self.spn_vdd.setSuffix(" V")
        grid.addWidget(self.spn_vdd, 2, 3)
        v.addLayout(grid)
        self._poner_condicion(PRESETS["tipico"])
        return g

    def _grupo_estimulos(self) -> QGroupBox:
        g = QGroupBox("3 · Estímulos por puerto")
        v = QVBoxLayout(g)
        self.tbl_est = QTableWidget(0, 3)
        self.tbl_est.setHorizontalHeaderLabels(["Puerto", "Fuente / carga", "Valor (sintaxis LTspice)"])
        self.tbl_est.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.tbl_est.verticalHeader().setVisible(False)
        v.addWidget(self.tbl_est)
        ayuda = QLabel("VDD y VSS se completan solos. PULSE: V1 V2 Tdelay Trise Tfall Ton Tperiod. "
                       "Se puede usar {vdd}.")
        ayuda.setWordWrap(True)
        ayuda.setStyleSheet("color: #555;")
        v.addWidget(ayuda)
        return g

    def _grupo_simular(self) -> QGroupBox:
        g = QGroupBox("4 · Análisis y simulación")
        v = QVBoxLayout(g)
        fila = QHBoxLayout()
        self.lbl_directiva = QLabel()
        self.lbl_directiva.setStyleSheet("font-family: Consolas, monospace; color: #0000a0;")
        fila.addWidget(self.lbl_directiva, 1)
        b = QPushButton("Editar análisis…")
        b.clicked.connect(self._editar_analisis)
        fila.addWidget(b)
        v.addLayout(fila)
        fila = QHBoxLayout()
        self.chk_sch = QCheckBox("Esquemático")
        self.chk_sch.setChecked(True)
        self.chk_pex = QCheckBox("PEX (kpex; se extrae solo si hace falta)")
        self.chk_pex.setChecked(True)
        self.chk_lvs = QCheckBox("LVS (sin parásitos)")
        for c in (self.chk_sch, self.chk_pex, self.chk_lvs):
            fila.addWidget(c)
        v.addLayout(fila)
        self.btn_simular = QPushButton("Simular")
        self.btn_simular.setMinimumHeight(40)
        self.btn_simular.setStyleSheet("font-weight: bold; font-size: 14px;")
        self.btn_simular.clicked.connect(self._simular)
        self.btn_cancelar = QPushButton("Cancelar")
        self.btn_cancelar.setMinimumHeight(40)
        self.btn_cancelar.setEnabled(False)
        self.btn_cancelar.setToolTip("Corta ngspice y kpex en curso (también la extracción del PEX).")
        self.btn_cancelar.clicked.connect(self.cancelar)
        fila_b = QHBoxLayout()
        fila_b.addWidget(self.btn_simular, 3)
        fila_b.addWidget(self.btn_cancelar, 1)
        v.addLayout(fila_b)
        self._mostrar_directiva()
        return g

    # ------------------------------------------------------------ celda
    def _elegir_netlist(self, ruta: str):
        if not ruta or not Path(ruta).is_file():
            return
        try:
            nombre, puertos = subckt_principal(ruta, Path(ruta).stem.removesuffix("_sch"))
        except ValueError as e:
            QMessageBox.warning(self, "Netlist", str(e))
            return
        guardada = flujo.cargar(nombre)
        if guardada and guardada.subckt != self.conf.subckt:
            self._aplicar_conf(guardada, rutas=False)
        if nombre != self.conf.subckt:
            self.txt_gds.clear()
            self.txt_lvs.clear()
        self.conf.subckt = nombre
        self.conf.netlist = str(ruta)
        if guardada:
            self.txt_gds.setText(self.txt_gds.text() or guardada.gds)
            self.txt_lvs.setText(self.txt_lvs.text() or guardada.lvs)
        d = flujo.detectar(nombre)
        for txt, k in ((self.txt_gds, "gds"), (self.txt_lvs, "lvs")):
            if d[k] and not txt.text().strip():
                txt.setText(d[k])
        self.log(f"Celda {nombre}: GDS {'encontrado' if self.txt_gds.text() else 'no encontrado (elegilo para el PEX)'}"
                 + (", LVS encontrado" if self.txt_lvs.text() else "") + ".")
        self.puertos = puertos
        self.lbl_subckt.setText(f"{nombre} · puertos: {' '.join(puertos)}")
        previos = {e.puerto.upper(): e for e in (guardada.estimulos if guardada else self._leer_estimulos())}
        defecto = estimulos_por_defecto(puertos, direcciones(ruta, nombre))
        self._llenar_estimulos([previos.get(e.puerto.upper(), e) for e in defecto])

    def _abrir_guardada(self, nombre: str):
        if not nombre:
            return
        c = flujo.cargar(nombre)
        if c:
            self._aplicar_conf(c, rutas=True)
            self.log(f"Celda {nombre} cargada.")

    def _aplicar_conf(self, c: Config, rutas: bool):
        if rutas:
            self.txt_net.setText(c.netlist)
            self.txt_gds.setText(c.gds)
            self.txt_lvs.setText(c.lvs)
        self.conf = c
        self._poner_condicion(c.condicion)
        self._mostrar_directiva()
        if rutas and c.netlist and Path(c.netlist).is_file():
            _, self.puertos = subckt_principal(c.netlist, c.subckt)
            self.lbl_subckt.setText(f"{c.subckt} · puertos: {' '.join(self.puertos)}")
            previos = {e.puerto.upper(): e for e in c.estimulos}
            self._llenar_estimulos([previos.get(e.puerto.upper(), e)
                                    for e in estimulos_por_defecto(self.puertos, direcciones(c.netlist, c.subckt))])

    def _llenar_estimulos(self, est: list[Estimulo]):
        self.tbl_est.setRowCount(0)
        for e in est:
            r = self.tbl_est.rowCount()
            self.tbl_est.insertRow(r)
            it = QTableWidgetItem(e.puerto)
            it.setFlags(Qt.ItemIsEnabled)
            self.tbl_est.setItem(r, 0, it)
            cb = QComboBox()
            cb.addItems(TIPOS)
            cb.setCurrentText(e.tipo)
            self.tbl_est.setCellWidget(r, 1, cb)
            val = QLineEdit(e.valor)
            val.setToolTip(AYUDA_TIPO.get(e.tipo, ""))
            val.setPlaceholderText(AYUDA_TIPO.get(e.tipo, ""))
            self.tbl_est.setCellWidget(r, 2, val)

            def cambio(tipo, v=val):
                v.setToolTip(AYUDA_TIPO.get(tipo, ""))
                v.setPlaceholderText(AYUDA_TIPO.get(tipo, ""))
                v.setText(VALOR_TIPO.get(tipo, ""))
            cb.currentTextChanged.connect(cambio)
        self.tbl_est.resizeColumnsToContents()
        self.tbl_est.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)

    def _leer_estimulos(self) -> list[Estimulo]:
        out = []
        for r in range(self.tbl_est.rowCount()):
            out.append(Estimulo(self.tbl_est.item(r, 0).text(), self.tbl_est.cellWidget(r, 1).currentText(),
                                self.tbl_est.cellWidget(r, 2).text().strip()))
        return out

    # ------------------------------------------------------------ condición y análisis
    def _poner_condicion(self, c: Condicion):
        for k in ESQUINAS:
            self.cmb[k].setCurrentText(getattr(c, k))
        self.spn_temp.setValue(c.temp)
        self.spn_vdd.setValue(c.vdd)

    def _leer_condicion(self) -> Condicion:
        return Condicion(*(self.cmb[k].currentText() for k in ESQUINAS), self.spn_temp.value(),
                         self.spn_vdd.value())

    def _mostrar_directiva(self):
        self.lbl_directiva.setText(self.conf.analisis.directiva())

    def _editar_analisis(self):
        est = self._leer_estimulos()
        # Sólo se puede barrer un puerto que tenga fuente de tensión (un abierto o una carga no tiene V_…)
        con_v = [e.puerto for e in est if e.tipo in FUENTES_V] or self.puertos or ["VDD"]
        pref = tuple(e.puerto for e in est if e.tipo == "DC") + tuple(e.puerto for e in est if e.tipo == "VDD")
        d = DialogoAnalisis(self.conf.analisis, con_v, self, pref)
        if d.exec():
            self.conf.analisis = d.analisis()
            self._mostrar_directiva()

    # ------------------------------------------------------------ simular
    def conf_actual(self) -> Config | None:
        """La configuración tal como está en la pantalla (para la lógica interactiva)."""
        c = self.conf
        c.netlist = self.txt_net.text().strip()
        c.gds, c.lvs = self.txt_gds.text().strip(), self.txt_lvs.text().strip()
        c.condicion = self._leer_condicion()
        c.estimulos = self._leer_estimulos()
        if not c.subckt or not c.estimulos:
            QMessageBox.warning(self, "Falta la celda", "Elegí el netlist (.spice) de xschem.")
            return None
        return c

    def _simular(self):
        c = self.conf
        c.netlist = self.txt_net.text().strip()
        c.gds, c.lvs = self.txt_gds.text().strip(), self.txt_lvs.text().strip()
        c.condicion = self._leer_condicion()
        c.estimulos = self._leer_estimulos()
        que = [n for n, chk in (("Esquemático", self.chk_sch), ("PEX", self.chk_pex), ("LVS", self.chk_lvs))
               if chk.isChecked()]
        if not c.subckt or not c.estimulos:
            QMessageBox.warning(self, "Falta la celda", "Elegí el netlist (.spice) de xschem.")
            return
        if not que:
            QMessageBox.warning(self, "Nada que simular", "Tildá al menos una: esquemático, PEX o LVS.")
            return
        if "PEX" in que and not c.gds:
            QMessageBox.warning(self, "Falta el layout", "Para el PEX hace falta el .gds.")
            return
        flujo.guardar(c)
        if self.cmb_guardadas.findData(c.subckt) < 0:
            self.cmb_guardadas.addItem(c.subckt, c.subckt)
        cfg = self.cfg
        self.correr(lambda emitir: flujo.simular_todo(cfg, c, que, emitir), self._fin_simular,
                    f"Simulando {', '.join(que)}…")

    def _fin_simular(self, ondas):
        for o in ondas:
            if o.ok:
                self.log(f"{o.etiqueta}: {len(o.x)} puntos" + (" (de la caché)" if o.desde_cache else ""))
            else:
                self.log(f"{o.etiqueta}: FALLÓ — {o.nota}")
        if not any(o.ok for o in ondas):
            QMessageBox.warning(self, "Sin resultados", "\n".join(f"{o.etiqueta}: {o.nota}" for o in ondas))
            return
        sup = {e.puerto for e in self.conf.estimulos if e.tipo in ("VDD", "GND")}
        inicial = [f"v({nodo(p)})" for p in self.puertos if p not in sup]
        self.grafico.cargar(ondas, inicial)

    def _zoom_flanco(self, t0: float, t1: float):
        c = self.conf_actual()
        if c is None:
            return
        if c.analisis.tipo != "tran":
            QMessageBox.information(self, "Zoom de flanco", "Es para análisis transitorio.")
            return
        que = sorted({o.etiqueta for o in self.grafico.ondas if not o.etiqueta.endswith("(zoom)")})
        if not que:
            return
        cfg = self.cfg

        def fin(ondas):
            for o in ondas:
                self.log(f"{o.etiqueta}: {len(o.x)} puntos" if o.ok else f"{o.etiqueta}: FALLÓ — {o.nota}")
            w = t1 - t0
            self.grafico.agregar(ondas, (t0 - 0.3 * w, t1 + 0.05 * w))   # incluye el margen previo del zoom
        ref = {o.etiqueta: o for o in self.grafico.ondas}
        self.correr(lambda emitir: flujo.zoom_flanco(cfg, c, t0, t1, que, avisar=emitir, referencia=ref), fin,
                    f"Zoom de flanco {eng_rango(t0, t1, 's')} ({', '.join(que)})…")

    # ------------------------------------------------------------ utilidades
    def correr(self, fn, al_terminar, texto: str, silencioso: bool = False, al_fallar=None):
        if self.trabajo is not None and self.trabajo.isRunning():
            if not silencioso:
                QMessageBox.information(self, "Ocupado", "Esperá a que termine lo que está corriendo.")
            elif al_fallar:
                al_fallar("hay otra simulación en curso")
            return
        self._ocupar(True, texto)
        if not silencioso:
            self.log(texto)
        rearmar()
        self.trabajo = Trabajo(fn)
        self.trabajo.progreso.connect(self.log)
        self.trabajo.terminado.connect(lambda r: (self._ocupar(False), al_terminar(r)))
        if al_fallar:
            self.trabajo.fallo.connect(lambda m: (self._ocupar(False),
                                                  self.log("Cancelado." if cancelado() else "Error: " + m),
                                                  al_fallar("cancelado" if cancelado() else m)))
        else:
            self.trabajo.fallo.connect(self._fallo)
        self.trabajo.start()

    def cancelar(self):
        n = cancelar()
        self.log(f"Cancelando… ({n} proceso(s) cortados)")
        self.statusBar().showMessage("Cancelando…")

    def _ocupar(self, ocupado: bool, texto: str = ""):
        self.btn_simular.setEnabled(not ocupado)
        self.btn_cancelar.setEnabled(ocupado)
        self.progreso.setVisible(ocupado)
        self.statusBar().showMessage(texto if ocupado else "Listo")

    def _fallo(self, msg: str):
        self._ocupar(False)
        if cancelado():
            self.log("Simulación cancelada.")
            return
        self.log("Error: " + msg)
        QMessageBox.critical(self, "Algo salió mal", msg)

    def log(self, msg: str):
        self.registro.appendPlainText(f"[{datetime.datetime.now():%H:%M:%S}] {msg}")

    def _abrir_corridas(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        self.cfg.carpeta_corridas.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.cfg.carpeta_corridas)))

    def closeEvent(self, ev):
        if self.trabajo is not None and self.trabajo.isRunning():
            r = QMessageBox.question(self, "Todavía corre", "Hay una simulación en curso. ¿Cancelarla y cerrar?")
            if r != QMessageBox.Yes:
                ev.ignore()
                return
            self.cancelar()
            self.trabajo.wait(5000)
        ev.accept()


def _registrar_errores(ventana: VentanaPrincipal) -> None:
    """Un error no previsto se muestra en una ventana y queda en corridas/errores_gui.log."""
    import traceback

    def gancho(tipo, valor, tb):
        texto = "".join(traceback.format_exception(tipo, valor, tb))
        sys.__stderr__ and sys.__stderr__.write(texto)
        log = None
        try:
            log = ventana.cfg.carpeta_corridas / "errores_gui.log"
            log.parent.mkdir(parents=True, exist_ok=True)
            with open(log, "a", encoding="utf-8") as f:
                f.write(f"--- {datetime.datetime.now():%Y-%m-%d %H:%M:%S}\n{texto}\n")
        except OSError:
            pass
        QMessageBox.critical(ventana, "Error inesperado", f"{tipo.__name__}: {valor}\n\nDetalle en {log}")
    sys.excepthook = gancho


def lanzar() -> int:
    print("Abriendo wd_sim… (esta consola muestra los errores; no la cierres)")
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("wd_sim")
    v = VentanaPrincipal()
    _registrar_errores(v)
    v.show()
    v.raise_()
    v.activateWindow()
    return app.exec()
