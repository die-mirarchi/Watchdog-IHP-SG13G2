"""Banco, simulación real con ngspice (celda RC sin modelos del PDK) y lectura de formas de onda."""
import numpy as np
import pytest

from wd_sim.sim import simular
from wd_sim.tb import (Analisis, Config, Estimulo, direcciones, estimulos_por_defecto, instancia, numero,
                       subckt_principal)


def test_subckt_puertos_y_direcciones(rc):
    sch, pex = rc
    assert subckt_principal(sch) == ("rc", ["IN", "OUT", "VDD", "VSS"])
    assert direcciones(sch)["OUT"] == "O"
    e = estimulos_por_defecto(["IN", "OUT", "VDD", "VSS"], direcciones(sch))
    assert [x.tipo for x in e] == ["DC", "Abierto", "VDD", "GND"]


def test_instancia_mapea_por_nombre_y_extras(rc):
    _, pex = rc
    _, p = subckt_principal(pex)
    x1, _ = instancia("rc", p, ["IN", "OUT", "VDD", "VSS"])
    assert x1 == "X1 vss vdd in out p_mid rc"
    with pytest.raises(ValueError, match="faltan"):
        instancia("rc", ["IN", "VDD"], ["IN", "OUT", "VDD", "VSS"])


def test_directiva_como_ltspice():
    a = Analisis(tstop="100u", tmax="0.1u")
    assert a.directiva() == ".tran 0 100u 0 0.1u"
    assert a.directiva(ngspice=True).startswith(".tran 1e-07 100u")
    assert Analisis(tipo="dc", fuente="IN", fin="{vdd}", paso="1m").directiva() == ".dc V_in 0 {vdd} 1m"
    assert numero("10meg") == 1e7 and numero("1.5u") == pytest.approx(1.5e-6)


def _conf(sch):
    n, p = subckt_principal(sch)
    c = Config(netlist=str(sch), subckt=n, estimulos=estimulos_por_defecto(p, direcciones(sch)))
    c.estimulos[0] = Estimulo("IN", "PULSE", "0 {vdd} 1n 50p 50p 5n 10n")
    c.analisis = Analisis(tstop="20n")
    return c, p


def test_transitorio_sch_y_pex_con_ngspice(pdk_vacio, rc, tmp_path):
    sch, pex = rc
    c, p = _conf(sch)
    o_s = simular(pdk_vacio, c, sch, p, tmp_path / "run", "Esquemático")
    o_p = simular(pdk_vacio, c, pex, p, tmp_path / "run", "PEX")
    assert o_s.ok and o_p.ok, (o_s.nota, o_p.nota)
    assert o_s.eje == "time" and "v(out)" in o_s.datos and "v(x1.mid)" in o_s.datos
    assert "v(p_mid)" in o_p.datos, "el sondeo del PEX se mide en su nodo propio"
    # la C parásita en MID atrasa la salida: a 2 ns el PEX está más abajo
    v = lambda o: np.interp(2e-9, o.x, o.datos["v(out)"])
    assert v(o_p) < v(o_s)
    assert simular(pdk_vacio, c, sch, p, tmp_path / "run", "Esquemático").desde_cache


def test_barrido_dc(pdk_vacio, rc, tmp_path):
    sch, _ = rc
    c, p = _conf(sch)
    c.estimulos[0] = Estimulo("IN", "DC", "0")
    c.analisis = Analisis(tipo="dc", fuente="IN", inicio="0", fin="{vdd}", paso="10m")
    o = simular(pdk_vacio, c, sch, p, tmp_path / "run", "Esquemático")
    assert o.ok and len(o.x) == 121
    assert o.datos["v(out)"][-1] == pytest.approx(1.2, rel=1e-3)
