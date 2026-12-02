"""Zoom de flanco: misma corrida detenida en ta, tolerancias más finas y «resume» (sin transferir estado)."""
import numpy as np
import pytest

from wd_sim import flujo
from wd_sim.flujo import zoom_flanco
from wd_sim.sim import simular
from wd_sim.tb import Analisis, Config, Estimulo, direcciones, estimulos_por_defecto, subckt_principal

OSC = """* oscilador de relajación de comportamiento (sin PDK), Schmitt continuo como un CMOS
*.PININFO CLK:O
.subckt osc CLK VDD VSS
B1 Q VSS V = 0.6*(1 + tanh((0.4 + V(QD)/3 - V(C))/0.01))
R1 Q QD 1k
C1 QD VSS 1f
R2 Q C 100k
C2 C VSS 10p
B2 CLK VSS V = V(QD)
.ends
"""

LATCH_RD = """* latch con MOS de nivel 1 con RD/RS: ngspice crea nodos internos (m1#drain…), como los del PSP
*.PININFO S:I Q:O
.subckt latrd S Q VDD VSS
M5 QB S VSS VSS nm w=2u l=0.13u
M1 Q QB VDD VDD pm w=1u l=0.13u
M2 Q QB VSS VSS nm w=1u l=0.13u
M3 QB Q VDD VDD pm w=1u l=0.13u
M4 QB Q VSS VSS nm w=1u l=0.13u
C1 Q VSS 1f
C2 QB VSS 1f
.model nm nmos level=1 vto=0.4 kp=200u rd=200 rs=200 cbd=5f cbs=5f
.model pm pmos level=1 vto=-0.4 kp=100u rd=200 rs=200 cbd=5f cbs=5f
.ends
"""


def _conf(p, **an):
    n, ps = subckt_principal(p)
    c = Config(netlist=str(p), subckt=n, estimulos=estimulos_por_defecto(ps, direcciones(p)))
    c.analisis = Analisis(**an)
    return c, ps


def _cruces(x, y, desde=0.0):
    k = np.where((np.diff((y > 0.6).astype(int)) != 0) & (x[1:] > desde))[0]
    # instante del cruce por interpolación lineal entre los dos puntos
    return np.array([x[i] + (0.6 - y[i]) * (x[i + 1] - x[i]) / (y[i + 1] - y[i]) for i in k]), k


@pytest.fixture()
def zoom_tmp(tmp_path, monkeypatch):
    monkeypatch.setattr("wd_sim.flujo.carpeta_corridas", lambda cfg, s: tmp_path / "z")
    return tmp_path


def test_zoom_coincide_con_corrida_fina(pdk_vacio, rc, zoom_tmp):
    sch, _ = rc
    c, p = _conf(sch, tstop="40n", tmax="2p")                           # referencia: todo con paso fino
    c.estimulos[0] = Estimulo("IN", "PULSE", "0 {vdd} 1n 50p 50p 5n 10n")
    ref = simular(pdk_vacio, c, sch, p, zoom_tmp / "ref", "Esquemático")
    c.analisis = Analisis(tstop="40n", tmax="1n")                       # la corrida «normal», gruesa
    t0, t1 = 20.5e-9, 22.5e-9
    (oz,) = zoom_flanco(pdk_vacio, c, t0, t1, ["Esquemático"], avisar=lambda m: None)
    assert oz.ok, oz.nota
    assert oz.x[0] == pytest.approx(t0 - 0.25 * (t1 - t0), abs=1e-15) and oz.x[-1] >= t1
    tt = np.linspace(oz.x[0], t1, 300)
    for s in ("v(out)", "v(x1.mid)", "v(in)"):
        err = np.max(np.abs(np.interp(tt, oz.x, oz.datos[s]) - np.interp(tt, ref.x, ref.datos[s])))
        assert err < 0.02, (s, err)


def test_zoom_ventana_menor_que_el_paso_grueso(pdk_vacio, rc, zoom_tmp):
    sch, _ = rc
    c, p = _conf(sch, tstop="40n", tmax="1n")
    c.estimulos[0] = Estimulo("IN", "PULSE", "0 {vdd} 1n 50p 50p 5n 10n")
    t0, t1 = 20.98e-9, 21.3e-9                                         # 320 ps < 1 ns
    (oz,) = zoom_flanco(pdk_vacio, c, t0, t1, ["Esquemático"], avisar=lambda m: None)
    assert oz.ok, oz.nota
    assert oz.x[0] <= t0 and oz.x[-1] >= t1
    assert np.count_nonzero((oz.x > 21.0e-9) & (oz.x < 21.05e-9)) >= 5, "flanco de 50 ps resuelto"


def test_zoom_es_la_misma_corrida_hasta_ta(pdk_vacio, zoom_tmp):
    """Oscilador con paso grueso (sin tmax): hasta ta el zoom es la corrida completa; el flanco fino cae entre
    los dos puntos de la completa que lo encierran (no se desfasa)."""
    p = zoom_tmp / "osc.spice"
    p.write_text(OSC)
    c, ps = _conf(p, tstop="40u", uic=True)
    completa = simular(pdk_vacio, c, p, ps, zoom_tmp / "full", "Esquemático")
    tc, k = _cruces(completa.x, completa.datos["v(clk)"], 5e-6)
    assert len(tc) >= 3, "el oscilador de prueba oscila"
    a, b = completa.x[k[2]], completa.x[k[2] + 1]                      # puntos que encierran el 3.er flanco
    t0, t1 = a - 0.1 * (b - a), b + 0.1 * (b - a)
    avisos = []
    (oz,) = zoom_flanco(pdk_vacio, c, t0, t1, ["Esquemático"], avisar=avisos.append,
                        referencia={"Esquemático": completa})
    assert oz.ok, oz.nota
    assert not [m for m in avisos if "no es de la configuración actual" in m], avisos
    # al arrancar (ta) coincide con la completa
    y0 = float(np.interp(oz.x[0], completa.x, completa.datos["v(c)"] if "v(c)" in completa.datos else completa.datos["v(x1.c)"]))
    yz = float(oz.datos["v(x1.c)"][0])
    assert abs(yz - y0) < 0.01
    tz, _ = _cruces(oz.x, oz.datos["v(clk)"])
    assert len(tz) == 1 and a <= tz[0] <= b, (tz, a, b)
    assert np.count_nonzero(np.abs(oz.x - tz[0]) < 2e-9) >= 10, "el flanco tiene puntos finos"


def test_zoom_conserva_el_estado_de_un_latch(pdk_vacio, zoom_tmp):
    from test_flujo import SR
    p = zoom_tmp / "sr.spice"
    p.write_text(SR)
    c, ps = _conf(p, tstop="100n", tmax="1n")
    c.estimulos[0] = Estimulo("S", "PWL", "0 0 10n 0 10.1n 1.2 20n 1.2 20.1n 0")
    (oz,) = zoom_flanco(pdk_vacio, c, 50e-9, 60e-9, ["Esquemático"], avisar=lambda m: None)
    assert oz.ok, oz.nota
    assert np.all(oz.datos["v(q)"] > 1.1)


def test_zoom_no_pierde_el_estado_por_los_nodos_internos(pdk_vacio, zoom_tmp):
    """Regresión del CLK del PEX: los nodos internos de los transistores no se pueden transferir con .ic; el
    zoom ahora no transfiere nada (misma corrida + resume)."""
    p = zoom_tmp / "lat.spice"
    p.write_text(LATCH_RD)
    c, ps = _conf(p, tstop="200n", tmax="5n")
    c.estimulos[[e.puerto for e in c.estimulos].index("S")] = Estimulo("S", "PWL", "0 0 10n 0 10.1n 1.2 20n 1.2 20.1n 0")
    completa = simular(pdk_vacio, c, p, ps, zoom_tmp / "full", "Esquemático")
    (oz,) = zoom_flanco(pdk_vacio, c, 100e-9, 110e-9, ["Esquemático"], avisar=lambda m: None,
                        referencia={"Esquemático": completa})
    assert oz.ok, oz.nota
    assert np.max(np.abs(oz.datos["v(q)"] - completa.datos["v(q)"][-1])) < 0.01
    assert np.max(np.abs(oz.datos["v(x1.qb)"] - completa.datos["v(x1.qb)"][-1])) < 0.01


def test_zoom_avisa_si_la_corrida_mostrada_es_de_otra_configuracion(pdk_vacio, rc, zoom_tmp):
    sch, _ = rc
    c, p = _conf(sch, tstop="40n", tmax="1n")
    vieja = simular(pdk_vacio, c, sch, p, zoom_tmp / "vieja", "Esquemático")
    c.condicion.temp = 85                                              # cambió algo después de simular
    avisos = []
    (oz,) = zoom_flanco(pdk_vacio, c, 20e-9, 21e-9, ["Esquemático"], avisar=avisos.append,
                        referencia={"Esquemático": vieja})
    assert oz.ok
    assert [m for m in avisos if "no es de la configuración actual" in m]


def test_zoom_cursor_despues_del_final(pdk_vacio, rc, zoom_tmp):
    sch, _ = rc
    c, p = _conf(sch, tstop="40n")
    with pytest.raises(ValueError, match="después del final"):
        zoom_flanco(pdk_vacio, c, 30e-9, 50e-9, ["Esquemático"], avisar=lambda m: None)


def test_zoom_respaldo_si_ngspice_falla(pdk_vacio, rc, zoom_tmp, monkeypatch):
    sch, _ = rc
    c, p = _conf(sch, tstop="40n", tmax="1n")
    real = flujo.simular
    llamadas = []

    def falla_la_primera(*a, **k):
        llamadas.append(k.get("sufijo"))
        if len(llamadas) == 1:
            from wd_sim.sim import Ondas
            return Ondas(etiqueta="Esquemático", nota="timestep too small")
        return real(*a, **k)
    monkeypatch.setattr(flujo, "simular", falla_la_primera)
    avisos = []
    (oz,) = zoom_flanco(pdk_vacio, c, 20e-9, 21e-9, ["Esquemático"], avisar=avisos.append)
    assert oz.ok and llamadas == ["_zoom", "_zoom_b"]
    assert [m for m in avisos if "reintento" in m]
