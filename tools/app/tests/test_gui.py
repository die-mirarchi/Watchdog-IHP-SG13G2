import os

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def test_ventana_carga_netlist_y_grafica(qtbot, pdk_vacio, rc, monkeypatch, tmp_path):
    monkeypatch.setattr("wd_sim.gui.ventana.cargar_config", lambda: pdk_vacio)
    monkeypatch.setattr("wd_sim.flujo.CARPETA_CELDAS", tmp_path / "celdas")
    from wd_sim import flujo
    from wd_sim.gui.ventana import VentanaPrincipal
    v = VentanaPrincipal()
    qtbot.addWidget(v)
    sch, _ = rc
    v.txt_net.setText(str(sch))
    v._elegir_netlist(str(sch))
    assert v.conf.subckt == "rc" and v.tbl_est.rowCount() == 4
    assert [v.tbl_est.cellWidget(r, 1).currentText() for r in range(4)] == ["DC", "Abierto", "VDD", "GND"]
    v.tbl_est.cellWidget(0, 1).setCurrentText("PULSE")
    assert "{vdd}" in v.tbl_est.cellWidget(0, 2).text()
    v.conf.analisis.tstop = "20n"
    v.conf.estimulos = v._leer_estimulos()
    ondas = flujo.simular_todo(pdk_vacio, v.conf, ["Esquemático"], lambda m: None)
    v._fin_simular(ondas)
    assert "v(out)" in v.grafico.seleccion
    assert "Δx" in v.grafico.lbl_cursor.text() and "1/Δx" in v.grafico.lbl_cursor.text()
    flujo.guardar(v.conf)
    assert flujo.cargar("rc").estimulos[0].tipo == "PULSE"


def test_dialogo_analisis(qtbot):
    from wd_sim.gui.ventana import DialogoAnalisis
    from wd_sim.tb import Analisis
    d = DialogoAnalisis(Analisis(), ["IN", "VDD"])
    qtbot.addWidget(d)
    d.tabs.setCurrentIndex(1)
    d.fin.setText("1.2")
    assert d.analisis().tipo == "dc" and d.lbl.text() == ".dc V_in 0 1.2 1m"


def test_logica_interactiva(qtbot, pdk_vacio, monkeypatch, tmp_path):
    from test_flujo import SR
    monkeypatch.setattr("wd_sim.gui.ventana.cargar_config", lambda: pdk_vacio)
    monkeypatch.setattr("wd_sim.flujo.CARPETA_CELDAS", tmp_path / "celdas")
    from wd_sim.gui.ventana import VentanaPrincipal
    p = tmp_path / "sr.spice"
    p.write_text(SR)
    v = VentanaPrincipal()
    qtbot.addWidget(v)
    v.txt_net.setText(str(p))
    v._elegir_netlist(str(p))
    lg = v.logica
    lg.iniciar()
    assert set(lg.botones) == {"S", "R"} and set(lg.leds) == {"Q"}
    qtbot.waitUntil(lambda: not lg.ocupado, timeout=20000)
    lg.botones["S"].setChecked(True)          # sin «Siguiente paso» no simula
    assert len(lg.historia) == 1 and "aplicar" in lg.btn_paso.text()
    lg.siguiente_paso()
    qtbot.waitUntil(lambda: not lg.ocupado and "Q = 1" in lg.leds["Q"].text(), timeout=20000)
    lg.botones["S"].setChecked(False)       # S vuelve a 0: el latch mantiene Q = 1
    lg.siguiente_paso()
    qtbot.waitUntil(lambda: not lg.ocupado and len(lg.historia) == 3, timeout=20000)
    qtbot.wait(300)
    qtbot.waitUntil(lambda: not lg.ocupado, timeout=20000)
    assert "Q = 1" in lg.leds["Q"].text()
    lg.chk_auto.setChecked(True)            # modo «simular en cada clic»
    lg.botones["R"].setChecked(True)
    qtbot.waitUntil(lambda: not lg.ocupado and "Q = 0" in lg.leds["Q"].text(), timeout=20000)
    assert len(lg.historia) == 4


def test_zoom_de_flanco_desde_la_ventana(qtbot, pdk_vacio, rc, monkeypatch, tmp_path):
    monkeypatch.setattr("wd_sim.gui.ventana.cargar_config", lambda: pdk_vacio)
    monkeypatch.setattr("wd_sim.flujo.CARPETA_CELDAS", tmp_path / "celdas")
    from wd_sim import flujo
    from wd_sim.gui.ventana import VentanaPrincipal
    v = VentanaPrincipal()
    qtbot.addWidget(v)
    sch, _ = rc
    v.txt_net.setText(str(sch))
    v._elegir_netlist(str(sch))
    v.tbl_est.cellWidget(0, 1).setCurrentText("PULSE")
    v.conf.analisis.tstop, v.conf.analisis.tmax = "40n", "1n"
    v.conf.estimulos = v._leer_estimulos()
    v._fin_simular(flujo.simular_todo(pdk_vacio, v.conf, ["Esquemático"], lambda m: None))
    assert v.grafico.btn_zoom.isEnabled()
    v.grafico.cursores = [20.5e-9, 22.5e-9]
    v.grafico._zoom()
    qtbot.waitUntil(lambda: any(o.etiqueta == "Esquemático (zoom)" for o in v.grafico.ondas), timeout=20000)
    assert v.grafico.ax.get_xlim()[0] < 20.5e-9 < v.grafico.ax.get_xlim()[1] < 23e-9
    assert v.grafico.cmb_traza.currentData()[1] == "Esquemático (zoom)"
    assert "(paso)" not in v.grafico.lbl_medidas.text(), "con el zoom el flanco queda resuelto"


def test_eje_relativo_en_ventana_diminuta():
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from wd_sim.gui.grafico import FormatoEje, _eng_pos
    fig = Figure()
    FigureCanvasAgg(fig)
    ax = fig.add_subplot(111)
    ax.plot([127.0838e-6, 127.0852e-6], [0, 1.2])
    ax.set_xlim(127.0838e-6, 127.0852e-6)
    f = FormatoEje("s")
    ax.xaxis.set_major_formatter(f)
    fig.canvas.draw()
    etiquetas = [t.get_text() for t in ax.get_xticklabels() if t.get_text()]
    assert len(set(etiquetas)) == len(etiquetas) and all(e.startswith("+") for e in etiquetas), etiquetas
    from wd_sim.gui.grafico import texto_origen
    assert texto_origen(127.0838e-6, 127.0852e-6, "s") == "eje: t − 127.08µs"
    assert texto_origen(0, 250e-6, "s") == ""
    ax.set_xlim(0, 250e-6)                                             # ventana normal: sin origen
    fig.canvas.draw()
    assert not any(t.get_text().startswith("+") for t in ax.get_xticklabels())
    assert _eng_pos(127.083812e-6, "s", 1.4e-9) == "127.083812µs"


def test_zoom_ventana_diminuta_desde_la_ventana(qtbot, pdk_vacio, rc, monkeypatch, tmp_path):
    """El caso del reporte: cursores a ~0,3 ns con corrida de paso 1 ns. Antes: «fuera del tramo pedido»."""
    monkeypatch.setattr("wd_sim.gui.ventana.cargar_config", lambda: pdk_vacio)
    monkeypatch.setattr("wd_sim.flujo.CARPETA_CELDAS", tmp_path / "celdas")
    from wd_sim import flujo
    from wd_sim.gui.ventana import VentanaPrincipal
    v = VentanaPrincipal()
    qtbot.addWidget(v)
    v.resize(1135, 770)
    sch, _ = rc
    v.txt_net.setText(str(sch))
    v._elegir_netlist(str(sch))
    v.tbl_est.cellWidget(0, 1).setCurrentText("PULSE")
    v.conf.analisis.tstop, v.conf.analisis.tmax = "40n", "1n"
    v.conf.estimulos = v._leer_estimulos()
    v._fin_simular(flujo.simular_todo(pdk_vacio, v.conf, ["Esquemático"], lambda m: None))
    v.grafico.cursores = [20.98e-9, 21.3e-9]
    v.grafico._zoom()
    qtbot.waitUntil(lambda: any(o.etiqueta == "Esquemático (zoom)" for o in v.grafico.ondas), timeout=20000)
    oz = next(o for o in v.grafico.ondas if o.etiqueta == "Esquemático (zoom)")
    assert oz.ok
    v.grafico.canvas.draw()
    etiquetas = [t.get_text() for t in v.grafico.ax.get_xticklabels() if t.get_text()]
    assert len(set(etiquetas)) == len(etiquetas), etiquetas
    if os.environ.get("WD_CAPTURA"):
        v.grab().save(os.environ["WD_CAPTURA"])
