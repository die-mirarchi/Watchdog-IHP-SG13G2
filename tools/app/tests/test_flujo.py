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


def test_convierte_netlist_lvs_de_xschem(cfg, tmp_path):
    from wd_sim.flujo import preparar_sch
    p = tmp_path / "bias.spice"
    p.write_text(""".subckt bias VBP VBN VDD VSS
*.PININFO VBP:O VBN:O
MM1 VBN VBN VSS VSS sg13_lv_nmos w=2u l=4u ng=1
RR1 VDD VBN 701k $SUB=VSS $[rhigh] w=0.5e-6 l=237.0e-6 b=0
CC1 VBN VSS cap_cmim w=26.0e-6 l=26.0e-6
.ends
""")
    avisos = []
    out = preparar_sch(cfg, Config(netlist=str(p), subckt="bias"), avisos.append)
    txt = out.read_text()
    assert "XMM1 VBN VBN VSS VSS sg13_lv_nmos w=2u l=4u ng=1 m=1" in txt
    assert "XRR1 VDD VBN VSS rhigh w=0.5e-6 l=237.0e-6 b=0 m=1" in txt
    assert "XCC1 VBN VSS cap_cmim w=26.0e-6 l=26.0e-6 m=1" in txt
    assert avisos and "modo LVS" in avisos[0]
    sim = tmp_path / "sim.spice"
    sim.write_text(txt)
    assert preparar_sch(cfg, Config(netlist=str(sim), subckt="bias")) == sim, "ya listo: se usa tal cual"


SR = """* latch SR de comportamiento (fuentes B), para probar el modo lógico sin modelos del PDK
*.PININFO S:I R:I Q:O
.subckt sr S R Q VDD VSS
B1 QI VSS V = V(S) > 0.6 ? 1.2 : (V(R) > 0.6 ? 0 : V(QD))
R1 QI QD 1k
C1 QD VSS 1f
R2 QI Q 1
.ends
"""


def test_logica_guarda_estado(pdk_vacio, tmp_path):
    from wd_sim.flujo import puertos_logicos, simular_logica
    p = tmp_path / "sr.spice"
    p.write_text(SR)
    n, ps = subckt_principal(p)
    c = Config(netlist=str(p), subckt=n, estimulos=estimulos_por_defecto(ps, direcciones(p)))
    assert puertos_logicos(c) == (["S", "R"], ["Q"])
    historia = [{"S": 0, "R": 1}, {"S": 1, "R": 0}, {"S": 0, "R": 0}, {"S": 0, "R": 1}, {"S": 0, "R": 0}]
    o, niveles = simular_logica(pdk_vacio, c, "Esquemático", historia, "20n", lambda m: None)
    assert o.ok, o.nota
    assert [f["Q"][1] for f in niveles] == [0, 1, 1, 0, 0], "el latch recuerda sin entradas activas"


CONTADOR = """** sch_path: /workspace/design/blocks/counter_bit/schematic/counter2.sch
**.subckt counter2 T0 HI CLK VDD VSS
*.ipin CLK
*.ipin HI
*.opin T0
x1 net1 CLK HI VDD VSS bit
x2 T0 CLK net1 VDD VSS bit
**.ends
.subckt bit CO CLK CI VDD VSS
*.opin CO
*.ipin CLK
*.ipin CI
R1 CI CO 1k
C1 CO VSS 1f
.ends
.end
"""


def test_netlist_con_celda_de_nivel_superior(cfg, pdk_vacio, tmp_path):
    """xschem deja el .subckt de la celda comentado (**.subckt) y sus instancias sueltas."""
    from wd_sim.flujo import preparar_sch
    p = tmp_path / "counter2.spice"
    p.write_text(CONTADOR)
    assert subckt_principal(p) == ("counter2", ["T0", "HI", "CLK", "VDD", "VSS"])
    assert direcciones(p, "counter2") == {"CLK": "I", "HI": "I", "T0": "O"}
    c = Config(netlist=str(p), subckt="counter2",
               estimulos=estimulos_por_defecto(["T0", "HI", "CLK", "VDD", "VSS"], direcciones(p, "counter2")))
    assert [e.tipo for e in c.estimulos] == ["Abierto", "DC", "DC", "VDD", "GND"]
    listo = preparar_sch(cfg, c, lambda m: None)
    assert ".subckt counter2" in listo.read_text() and "**.subckt" not in listo.read_text()
    c.analisis = Analisis(tstop="10n")
    o = simular(pdk_vacio, c, listo, ["T0", "HI", "CLK", "VDD", "VSS"], tmp_path / "run", "Esquemático")
    assert o.ok, o.nota
    assert (tmp_path / "run" / "counter2_sch.raw").is_file(), "nombres de archivo sin acentos"


def test_end_en_el_medio_se_quita(cfg, pdk_vacio, tmp_path):
    from wd_sim.flujo import preparar_sch
    p = tmp_path / "rs.spice"
    p.write_text(".subckt rs A Y VDD VSS\nx1 A Y VDD VSS inv\n.ends\n.end\n.subckt inv A Y VDD VSS\nR1 A Y 1k\n.ends\n.end\n")
    c = Config(netlist=str(p), subckt="rs", estimulos=estimulos_por_defecto(["A", "Y", "VDD", "VSS"]))
    listo = preparar_sch(cfg, c, lambda m: None)
    assert "\n.end\n" not in listo.read_text()
    c.analisis = Analisis(tstop="1n")
    o = simular(pdk_vacio, c, listo, ["A", "Y", "VDD", "VSS"], tmp_path / "run", "Esquemático")
    assert o.ok, o.nota
