"""Zoom de flanco: la corrida fina desde .ic tiene que coincidir con una corrida completa con paso fino."""
import numpy as np
import pytest

from wd_sim.flujo import desplazar, zoom_flanco
from wd_sim.sim import simular
from wd_sim.tb import Analisis, Config, Estimulo, direcciones, estimulos_por_defecto, subckt_principal


def test_desplazar_pulse_y_pwl():
    a = Analisis()
    e = desplazar(Estimulo("CLK", "PULSE", "0 {vdd} 0 100p 100p 50u 100u"), 249.9e-6, a, 250.2e-6)
    assert e.tipo == "PWL" and e.valor.startswith("0 {vdd} 1.001e-07 {vdd} 1.002e-07 0")
    e = desplazar(Estimulo("IN", "PWL", "0 0 1n 0 1.01n {vdd}"), 1.005e-9, a)
    assert e.valor.startswith("0 {(0)*0.5+(vdd)*0.5}")
    assert desplazar(Estimulo("A", "DC", "0.3"), 1e-6, a).valor == "0.3"


def test_zoom_coincide_con_corrida_fina(pdk_vacio, rc, tmp_path, monkeypatch):
    sch, _ = rc
    n, p = subckt_principal(sch)
    c = Config(netlist=str(sch), subckt=n, estimulos=estimulos_por_defecto(p, direcciones(sch)))
    c.estimulos[0] = Estimulo("IN", "PULSE", "0 {vdd} 1n 50p 50p 5n 10n")
    c.analisis = Analisis(tstop="40n", tmax="2p")                       # referencia: todo con paso fino
    ref = simular(pdk_vacio, c, sch, p, tmp_path / "ref", "Esquemático")
    c.analisis = Analisis(tstop="40n", tmax="1n")                       # la corrida «normal», gruesa
    monkeypatch.setattr("wd_sim.flujo.carpeta_corridas", lambda cfg, s: tmp_path / "z")
    t0, t1 = 20.5e-9, 22.5e-9                                          # flanco de subida en 21 ns
    (oz,) = zoom_flanco(pdk_vacio, c, t0, t1, ["Esquemático"], puntos=2000, avisar=lambda m: None)
    assert oz.ok, oz.nota
    # arranca en t0 − margen (25 % de la ventana) exacto y termina en t1
    assert oz.x[0] == pytest.approx(t0 - 0.25 * (t1 - t0), abs=1e-16) and oz.x[-1] == pytest.approx(t1, rel=1e-6)
    tt = np.linspace(oz.x[0] + 0.05e-9, t1, 200)
    for s in ("v(out)", "v(x1.mid)", "v(in)"):
        err = np.max(np.abs(np.interp(tt, oz.x, oz.datos[s]) - np.interp(tt, ref.x, ref.datos[s])))
        assert err < 0.02, (s, err)                                    # 20 mV sobre 1,2 V


def test_zoom_conserva_el_estado_de_un_latch(pdk_vacio, tmp_path, monkeypatch):
    from test_flujo import SR
    p = tmp_path / "sr.spice"
    p.write_text(SR)
    n, ps = subckt_principal(p)
    c = Config(netlist=str(p), subckt=n, estimulos=estimulos_por_defecto(ps, direcciones(p)))
    c.estimulos[0] = Estimulo("S", "PWL", "0 0 10n 0 10.1n 1.2 20n 1.2 20.1n 0")   # S: pulso 10–20 ns
    c.analisis = Analisis(tstop="100n", tmax="1n")
    monkeypatch.setattr("wd_sim.flujo.carpeta_corridas", lambda cfg, s: tmp_path / "z")
    (oz,) = zoom_flanco(pdk_vacio, c, 50e-9, 60e-9, ["Esquemático"], avisar=lambda m: None)
    assert oz.ok, oz.nota
    assert np.all(oz.datos["v(q)"] > 1.1), "Q quedó en 1 después del pulso de S y el zoom lo mantiene"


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


def test_zoom_sigue_al_oscilador_en_fase(pdk_vacio, tmp_path, monkeypatch):
    """Con paso grueso por defecto (sin tmax), el flanco del zoom tiene que caer donde lo puso la corrida
    completa: la corrida hasta t0 repite el mismo paso que la original."""
    p = tmp_path / "osc.spice"
    p.write_text(OSC)
    n, ps = subckt_principal(p)
    c = Config(netlist=str(p), subckt=n, estimulos=estimulos_por_defecto(ps, direcciones(p)))
    c.analisis = Analisis(tstop="40u", uic=True)                       # sin tmax: paso de 40 ns; uic arranca
    monkeypatch.setattr("wd_sim.flujo.carpeta_corridas", lambda cfg, s: tmp_path / "z")
    completa = simular(pdk_vacio, c, p, ps, tmp_path / "full", "Esquemático")
    y = completa.datos["v(clk)"]
    k = np.where(np.diff((y > 0.6).astype(int)) != 0)[0]
    assert len(k) >= 4, "el oscilador de prueba oscila"
    te = completa.x[k[3] + 1]                                          # 4.º flanco
    avisos = []
    (oz,) = zoom_flanco(pdk_vacio, c, te - 0.3e-6, te + 0.3e-6, ["Esquemático"], avisar=avisos.append,
                        referencia={"Esquemático": completa})
    assert oz.ok, oz.nota
    assert not [a for a in avisos if "Atención" in a], "la corrida hasta t0 coincide con la completa"
    yz = oz.datos["v(clk)"]
    kz = np.where(np.diff((yz > 0.6).astype(int)) != 0)[0]
    assert len(kz) >= 1
    # el zoom integra fino los últimos 0,3 µs: difiere de la corrida gruesa en unos pocos pasos (40 ns), no en
    # una fracción de período como pasaba si la corrida hasta t0 usaba otro paso
    assert abs(oz.x[kz[0] + 1] - te) < 0.15e-6, (oz.x[kz[0] + 1], te)


# ---------------------------------------------------------------- ventana más chica que el paso grueso (dic-2026)

def test_zoom_ventana_menor_que_el_paso_grueso(pdk_vacio, rc, tmp_path, monkeypatch):
    """Antes fallaba con «la corrida gruesa terminó … fuera del tramo pedido»: el primer punto de la corrida
    gruesa después del cursor 1 caía después del cursor 2. Ahora arranca exactamente en t0."""
    sch, _ = rc
    n, p = subckt_principal(sch)
    c = Config(netlist=str(sch), subckt=n, estimulos=estimulos_por_defecto(p, direcciones(sch)))
    c.estimulos[0] = Estimulo("IN", "PULSE", "0 {vdd} 1n 50p 50p 5n 10n")
    c.analisis = Analisis(tstop="40n", tmax="1p")
    ref = simular(pdk_vacio, c, sch, p, tmp_path / "ref", "Esquemático")
    c.analisis = Analisis(tstop="40n", tmax="1n")                       # paso grueso de 1 ns
    orig = simular(pdk_vacio, c, sch, p, tmp_path / "orig", "Esquemático")
    monkeypatch.setattr("wd_sim.flujo.carpeta_corridas", lambda cfg, s: tmp_path / "z")
    t0, t1 = 20.98e-9, 21.3e-9                                         # 320 ps < 1 ns, flanco en 21 ns
    avisos = []
    (oz,) = zoom_flanco(pdk_vacio, c, t0, t1, ["Esquemático"], avisar=avisos.append,
                        referencia={"Esquemático": orig})
    assert oz.ok, oz.nota
    assert oz.x[0] == pytest.approx(t0 - 0.25 * (t1 - t0), abs=1e-16)
    assert oz.x[-1] == pytest.approx(t1, rel=1e-9)
    assert not [a for a in avisos if "Atención" in a], avisos
    assert np.max(np.diff(oz.x)) <= (t1 - t0) / 4000 * 1.001          # paso pedido
    tt = np.linspace(t0, t1, 300)
    for s in ("v(out)", "v(x1.mid)", "v(in)"):
        err = np.max(np.abs(np.interp(tt, oz.x, oz.datos[s]) - np.interp(tt, ref.x, ref.datos[s])))
        assert err < 0.02, (s, err)
    # la corrida gruesa sigue punto a punto a la original hasta t0 (ngspice agrega un quiebre en t0)
    from wd_sim.sim import leer_raw
    eje, d = leer_raw(tmp_path / "z" / "zoom" / "rc_sch_hasta_t0.raw")
    xg = d[eje]
    antes = xg[xg < t0 - 0.25 * (t1 - t0) - 1e-15]
    assert np.allclose(antes, orig.x[:len(antes)], rtol=0, atol=1e-18)


def test_zoom_sin_referencia_tambien_arranca_antes(pdk_vacio, rc, tmp_path, monkeypatch):
    sch, _ = rc
    n, p = subckt_principal(sch)
    c = Config(netlist=str(sch), subckt=n, estimulos=estimulos_por_defecto(p, direcciones(sch)))
    c.estimulos[0] = Estimulo("IN", "PULSE", "0 {vdd} 1n 50p 50p 5n 10n")
    c.analisis = Analisis(tstop="40n")                                  # sin tmax: paso 40 ps… tstop/1000
    monkeypatch.setattr("wd_sim.flujo.carpeta_corridas", lambda cfg, s: tmp_path / "z")
    (oz,) = zoom_flanco(pdk_vacio, c, 20.99e-9, 21.01e-9, ["Esquemático"], avisar=lambda m: None)
    assert oz.ok, oz.nota
    assert oz.x[0] == pytest.approx(20.99e-9 - 0.25 * 0.02e-9, abs=1e-16)


def test_zoom_oscilador_ventana_diminuta(pdk_vacio, tmp_path, monkeypatch):
    """El caso del CLK del PEX: .tran sin tmax (paso de 40 ns) y ventana de pocos ns sobre un flanco."""
    p = tmp_path / "osc.spice"
    p.write_text(OSC)
    n, ps = subckt_principal(p)
    c = Config(netlist=str(p), subckt=n, estimulos=estimulos_por_defecto(ps, direcciones(p)))
    c.analisis = Analisis(tstop="40u", uic=True)
    monkeypatch.setattr("wd_sim.flujo.carpeta_corridas", lambda cfg, s: tmp_path / "z")
    completa = simular(pdk_vacio, c, p, ps, tmp_path / "full", "Esquemático")
    y = completa.datos["v(clk)"]
    k = np.where(np.diff((y > 0.6).astype(int)) != 0)[0]
    te = completa.x[k[3] + 1]
    # ventana ancha (la que ya andaba) y ventana diminuta sobre el flanco que ella muestra
    (ow,) = zoom_flanco(pdk_vacio, c, te - 0.3e-6, te + 0.3e-6, ["Esquemático"], avisar=lambda m: None,
                        referencia={"Esquemático": completa})
    yw = ow.datos["v(clk)"]
    kw = np.where(np.diff((yw > 0.6).astype(int)) != 0)[0]
    tw = ow.x[kw[0] + 1]
    avisos = []
    (oz,) = zoom_flanco(pdk_vacio, c, tw - 2e-9, tw + 3e-9, ["Esquemático"], avisar=avisos.append,
                        referencia={"Esquemático": completa})
    assert oz.ok, oz.nota
    assert oz.x[0] == pytest.approx(tw - 2e-9 - 0.25 * 5e-9, abs=1e-16)
    yz = oz.datos["v(clk)"]
    kz = np.where(np.diff((yz > 0.6).astype(int)) != 0)[0]
    assert len(kz) >= 1, "el flanco está dentro de la ventana diminuta"
    # mismo flanco que la ventana ancha (la diminuta arranca desde la corrida original, no desde la ancha)
    assert abs(oz.x[kz[0] + 1] - tw) < 1.5e-9, (oz.x[kz[0] + 1], tw)


def test_zoom_con_tramo_intermedio(pdk_vacio, rc, tmp_path, monkeypatch):
    """Si ngspice no dejara un punto en t0 (otra versión), el último punto ≤ t0 cae hasta un paso grueso antes:
    el tramo intermedio lleva el estado hasta t0 exacto sin perder precisión."""
    import wd_sim.flujo as fl
    sch, _ = rc
    n, p = subckt_principal(sch)
    c = Config(netlist=str(sch), subckt=n, estimulos=estimulos_por_defecto(p, direcciones(sch)))
    c.estimulos[0] = Estimulo("IN", "PULSE", "0 {vdd} 1n 50p 50p 5n 10n")
    c.analisis = Analisis(tstop="40n", tmax="1p")
    ref = simular(pdk_vacio, c, sch, p, tmp_path / "ref", "Esquemático")
    c.analisis = Analisis(tstop="40n", tmax="1n")
    t0, t1 = 20.98e-9, 21.3e-9
    real = fl.simular
    sufijos = []

    def sin_quiebre(*a, **k):
        o = real(*a, **k)
        sufijos.append(k.get("sufijo", ""))
        if k.get("sufijo") == "_hasta_t0" and o.ok:          # saco los puntos de los últimos 0,8 ns antes del margen
            ta = t0 - 0.25 * (t1 - t0)
            m = ~((o.x > ta - 0.8e-9) & (o.x <= ta + 1e-15))
            o.datos = {s: v[m] for s, v in o.datos.items()}
        return o
    monkeypatch.setattr(fl, "simular", sin_quiebre)
    monkeypatch.setattr(fl, "carpeta_corridas", lambda cfg, s: tmp_path / "z")
    (oz,) = zoom_flanco(pdk_vacio, c, t0, t1, ["Esquemático"], avisar=lambda m: None)
    assert oz.ok, oz.nota
    assert "_tramo" in sufijos
    assert oz.x[0] == pytest.approx(t0 - 0.25 * (t1 - t0), abs=1e-16)
    tt = np.linspace(t0, t1, 300)
    for s in ("v(out)", "v(x1.mid)", "v(in)"):
        err = np.max(np.abs(np.interp(tt, oz.x, oz.datos[s]) - np.interp(tt, ref.x, ref.datos[s])))
        assert err < 0.02, (s, err)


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


def test_zoom_no_pierde_el_estado_por_los_nodos_internos(pdk_vacio, tmp_path, monkeypatch):
    """Regresión del CLK del PEX: con «uic», los nodos internos de los transistores (que no se pueden fijar con
    .ic) arrancaban en 0 V y el circuito cambiaba de estado al empezar el zoom. Ahora .ic sin uic."""
    p = tmp_path / "lat.spice"
    p.write_text(LATCH_RD)
    n, ps = subckt_principal(p)
    c = Config(netlist=str(p), subckt=n, estimulos=estimulos_por_defecto(ps, direcciones(p)))
    c.estimulos[[e.puerto for e in c.estimulos].index("S")] = Estimulo("S", "PWL", "0 0 10n 0 10.1n 1.2 20n 1.2 20.1n 0")
    c.analisis = Analisis(tstop="200n", tmax="5n")
    monkeypatch.setattr("wd_sim.flujo.carpeta_corridas", lambda cfg, s: tmp_path / "z")
    completa = simular(pdk_vacio, c, p, ps, tmp_path / "full", "Esquemático")
    q_final = float(completa.datos["v(q)"][-1])
    assert q_final > 1.1, "S puso el latch en 1"
    avisos = []
    (oz,) = zoom_flanco(pdk_vacio, c, 100e-9, 110e-9, ["Esquemático"], avisar=avisos.append,
                        referencia={"Esquemático": completa})
    assert oz.ok, oz.nota
    assert not [a for a in avisos if "salta" in a or "Atención" in a], avisos
    assert np.max(np.abs(oz.datos["v(q)"] - q_final)) < 0.05
