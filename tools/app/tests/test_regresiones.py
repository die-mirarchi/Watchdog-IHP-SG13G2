"""Regresiones de la cacería de bugs (dic-2026)."""
import pytest

from wd_sim import flujo
from wd_sim.backend import ErrorProceso
from wd_sim.sim import simular
from wd_sim.tb import (Analisis, Config, Estimulo, direcciones, estimulos_por_defecto, fuente_barrido,
                       subckt_principal)


def _conf(sch):
    n, p = subckt_principal(sch)
    return Config(netlist=str(sch), subckt=n, estimulos=estimulos_por_defecto(p, direcciones(sch))), p


def test_de_dict_ignora_claves_desconocidas():
    c = Config.de_dict({"subckt": "rc", "otra": 1, "analisis": {"tipo": "dc", "vieja": 1},
                        "condicion": {"temp": 85, "x": 0},
                        "estimulos": [{"puerto": "IN", "tipo": "PULSE", "valor": "0 1", "nueva": 2}, {"tipo": "DC"}]})
    assert c.analisis.tipo == "dc" and c.condicion.temp == 85
    assert [(e.puerto, e.tipo) for e in c.estimulos] == [("IN", "PULSE")]


def test_fuente_barrido_por_defecto_y_validacion(rc):
    c, _ = _conf(rc[0])
    c.analisis = Analisis(tipo="dc")
    assert fuente_barrido(c) == "IN"          # primera entrada DC, no el literal «VDD»
    c.analisis.fuente = "OUT"                  # abierto: no hay V_out
    with pytest.raises(ValueError, match="no tiene fuente"):
        fuente_barrido(c)


def test_dc_sobre_abierto_falla_antes_de_simular(pdk_vacio, rc):
    c, _ = _conf(rc[0])
    c.analisis = Analisis(tipo="dc", fuente="OUT", fin="1.2", paso="0.1")
    with pytest.raises(ErrorProceso, match="OUT"):
        flujo.simular_todo(pdk_vacio, c, ["Esquemático"], lambda *_: None)


def test_analisis_fallido_no_se_toma_como_resultado(pdk_vacio, rc, tmp_path):
    """Si ngspice no corre el análisis escribe el plot «constants»: antes la app lo daba por bueno y lo cacheaba."""
    c, p = _conf(rc[0])
    c.analisis = Analisis(tipo="dc", fuente="IN", fin="1", paso="0.1")
    from wd_sim import tb
    orig = tb.fuente_barrido
    tb.fuente_barrido = lambda conf: "NOEXISTE"
    try:
        o = simular(pdk_vacio, c, rc[0], p, tmp_path / "f", "Esquemático")
    finally:
        tb.fuente_barrido = orig
    assert not o.ok and not o.datos
    assert not (tmp_path / "f" / "rc_sch.huella").exists()


def test_desplazar_con_expresion_da_mensaje_claro():
    e = Estimulo("A", "PULSE", "0 {vdd} {td} 1n 1n 5n 10n")
    with pytest.raises(ValueError, match="tienen que ser números"):
        flujo.desplazar(e, 1e-6, Analisis())
    # la amplitud con {vdd} sí se acepta
    assert flujo.desplazar(Estimulo("A", "PULSE", "0 {vdd} 1n 1n 1n 5n 10n"), 12e-9, Analisis()).tipo == "PWL"
