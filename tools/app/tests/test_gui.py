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
