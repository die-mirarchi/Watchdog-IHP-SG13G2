"""Simulación lógica interactiva (estilo Logisim): botones 0/1 para las entradas y LEDs para las salidas.
Cada clic agrega un paso y se vuelve a simular todo el historial (así los latches guardan su estado).
Usa el mismo netlist, condición y cargas que la simulación analógica."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QVBoxLayout, QWidget)
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure

from .. import flujo

VERDE, GRIS, ROJO = "#22c55e", "#4b5563", "#ef4444"


class Logica(QWidget):
    def __init__(self, ventana):
        super().__init__()
        self.v = ventana
        self.historia: list[dict] = []
        self.estado: dict[str, int] = {}
        self.pendiente = False
        self.ocupado = False
        self.botones: dict[str, QPushButton] = {}
        self.leds: dict[str, QLabel] = {}

        lay = QVBoxLayout(self)
        fila = QHBoxLayout()
        fila.addWidget(QLabel("Netlist:"))
        self.cmb_red = QComboBox()
        self.cmb_red.addItems(["Esquemático", "PEX"])
        fila.addWidget(self.cmb_red)
        fila.addWidget(QLabel("Duración de cada paso:"))
        self.txt_paso = QLineEdit("20n")
        self.txt_paso.setMaximumWidth(80)
        self.txt_paso.setToolTip("Tiempo que se simula después de cada cambio (debe superar los retardos).")
        fila.addWidget(self.txt_paso)
        self.btn_iniciar = QPushButton("Iniciar / reiniciar")
        self.btn_iniciar.clicked.connect(self.iniciar)
        fila.addWidget(self.btn_iniciar)
        self.btn_paso = QPushButton("Siguiente paso ▶")
        self.btn_paso.setStyleSheet("font-weight: bold;")
        self.btn_paso.setToolTip("Simula un paso más con las entradas como están ahora (podés cambiar varias "
                                 "antes). Sin cambios, deja correr el tiempo un paso.")
        self.btn_paso.setEnabled(False)
        self.btn_paso.clicked.connect(self.siguiente_paso)
        fila.addWidget(self.btn_paso)
        self.chk_auto = QCheckBox("Simular en cada clic")
        self.chk_auto.setToolTip("Si está marcado, cada cambio de una entrada simula un paso al instante.")
        fila.addWidget(self.chk_auto)
        fila.addStretch(1)
        lay.addLayout(fila)
        ayuda = QLabel("Entradas: los puertos con fuente (DC, PULSE…) en la tabla de estímulos. Salidas: los "
                       "abiertos o con carga. Cambiá las entradas que quieras y apretá «Siguiente paso»: se "
                       "aplican todas juntas. Nivel lógico: tensión > VDD/2.")
        ayuda.setWordWrap(True)
        ayuda.setStyleSheet("color: #555;")
        lay.addWidget(ayuda)
        cuerpo = QHBoxLayout()
        self.grp_ent = QGroupBox("Entradas")
        self.grid_ent = QGridLayout(self.grp_ent)
        self.grp_sal = QGroupBox("Salidas")
        self.grid_sal = QGridLayout(self.grp_sal)
        cuerpo.addWidget(self.grp_ent)
        cuerpo.addWidget(self.grp_sal)
        lay.addLayout(cuerpo)
        self.lbl_estado = QLabel("Apretá «Iniciar» para armar los controles con la celda actual.")
        lay.addWidget(self.lbl_estado)
        self.fig = Figure(figsize=(7, 3))
        self.canvas = FigureCanvasQTAgg(self.fig)
        lay.addWidget(self.canvas, 1)

    # ------------------------------------------------------------ controles
    def iniciar(self):
        conf = self.v.conf_actual()
        if conf is None:
            return
        ent, sal = flujo.puertos_logicos(conf)
        if not ent:
            self.lbl_estado.setText("No hay entradas: poné DC (o PULSE…) en algún puerto de la tabla de estímulos.")
            return
        for grid in (self.grid_ent, self.grid_sal):
            while grid.count():
                grid.takeAt(0).widget().deleteLater()
        self.botones, self.leds = {}, {}
        self.estado = {p: 0 for p in ent}
        for i, p in enumerate(ent):
            b = QPushButton(f"{p} = 0")
            b.setCheckable(True)
            b.setMinimumHeight(36)
            b.toggled.connect(lambda on, p=p: self._cambiar(p, on))
            self._pintar_boton(b, 0)
            self.botones[p] = b
            self.grid_ent.addWidget(b, i // 3, i % 3)
        for i, p in enumerate(sal):
            led = QLabel(f"● {p}\n—")
            led.setAlignment(Qt.AlignCenter)
            led.setMinimumHeight(40)
            led.setStyleSheet(f"color: {GRIS}; font-weight: bold; font-size: 14px;")
            self.leds[p] = led
            self.grid_sal.addWidget(led, i // 3, i % 3)
        self.historia = [dict(self.estado)]
        self.btn_paso.setEnabled(True)
        self._simular()

    def _pintar_boton(self, b: QPushButton, nivel: int, cambiado: bool = False):
        color = VERDE if nivel else GRIS
        borde = "3px dashed #f59e0b" if cambiado else "1px solid #222"
        estilo = f"background: {color}; color: white; font-weight: bold; font-size: 14px; border: {borde};"
        # el estilo explícito para :checked evita que Qt pinte el botón apretado como deshabilitado
        b.setStyleSheet(f"QPushButton {{{estilo}}} QPushButton:checked {{{estilo}}}")

    def _marcar_pendientes(self):
        """Borde naranja en las entradas cambiadas que todavía no se simularon."""
        ultimo = self.historia[-1] if self.historia else {}
        hay = False
        for p, b in self.botones.items():
            cambiado = ultimo.get(p, 0) != self.estado[p]
            hay |= cambiado
            self._pintar_boton(b, self.estado[p], cambiado)
        self.btn_paso.setText("Siguiente paso ▶ (aplicar cambios)" if hay else "Siguiente paso ▶")

    def _cambiar(self, puerto: str, on: bool):
        self.estado[puerto] = int(on)
        self.botones[puerto].setText(f"{puerto} = {int(on)}")
        if self.chk_auto.isChecked():
            self.siguiente_paso()
        else:
            self._marcar_pendientes()

    def siguiente_paso(self):
        if not self.historia:
            return
        self.historia.append(dict(self.estado))
        self._marcar_pendientes()
        if self.ocupado:
            self.pendiente = True     # se simula al terminar la corrida en curso, con todo el historial
        else:
            self._simular()

    # ------------------------------------------------------------ simulación
    def _simular(self):
        conf = self.v.conf_actual()
        if conf is None:
            return
        self.ocupado = True
        self.lbl_estado.setText(f"Simulando paso {len(self.historia)}…")
        historia, red, paso, cfg = list(self.historia), self.cmb_red.currentText(), self.txt_paso.text(), self.v.cfg
        self.v.correr(lambda emitir: flujo.simular_logica(cfg, conf, red, historia, paso, emitir),
                      lambda r: self._fin(r, len(historia)), f"Lógica: paso {len(historia)}", silencioso=True,
                      al_fallar=self._fallo)

    def _fallo(self, msg: str):
        self.ocupado = False
        self.pendiente = False
        self.lbl_estado.setText(f"<span style='color:{ROJO}'>{'Cancelado.' if msg == 'cancelado' else 'Error: ' + msg}</span>")

    def _fin(self, resultado, n: int):
        self.ocupado = False
        ondas, niveles = resultado
        if not ondas.ok:
            self.lbl_estado.setText(f"<span style='color:{ROJO}'>{ondas.nota}</span>")
        elif niveles:
            ultimo = niveles[-1]
            for p, led in self.leds.items():
                if p in ultimo:
                    v, nivel = ultimo[p]
                    led.setText(f"● {p} = {nivel}\n{v:.3f} V".replace(".", ","))
                    led.setStyleSheet(f"color: {VERDE if nivel else GRIS}; font-weight: bold; font-size: 14px;")
            self.lbl_estado.setText(f"Paso {n} listo." + (" (de la caché)" if ondas.desde_cache else ""))
            self._graficar(ondas, niveles)
        if self.pendiente:
            self.pendiente = False
            self._simular()

    def _graficar(self, ondas, niveles):
        """Cronograma: una fila por puerto (entradas arriba, salidas abajo), como en Logisim."""
        conf = self.v.conf_actual()
        ent, sal = flujo.puertos_logicos(conf)
        nombres = ent + sal
        self.fig.clear()
        if not nombres:
            self.canvas.draw_idle()
            return
        axs = self.fig.subplots(len(nombres), 1, sharex=True)
        axs = axs if hasattr(axs, "__len__") else [axs]
        from ..tb import nodo
        for ax, p in zip(axs, nombres):
            y = ondas.datos.get(f"v({nodo(p)})")
            if y is not None:
                ax.plot(ondas.x * 1e9, y, color=("#0080ff" if p in ent else "#16a34a"), lw=1.2)
            ax.set_ylabel(p, rotation=0, ha="right", va="center", fontsize=8)
            ax.set_yticks([])
            ax.set_ylim(-0.1 * conf.condicion.vdd, 1.15 * conf.condicion.vdd)
            for s in ("top", "right"):
                ax.spines[s].set_visible(False)
        axs[-1].set_xlabel("t (ns)")
        self.fig.subplots_adjust(left=0.12, right=0.98, top=0.97, bottom=0.15, hspace=0.25)
        self.canvas.draw_idle()
