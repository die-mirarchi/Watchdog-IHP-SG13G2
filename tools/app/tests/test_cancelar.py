"""Cancelar corta ngspice en curso y bloquea los pasos siguientes hasta rearmar()."""
import threading
import time

import pytest

from wd_sim.backend import Cancelado, cancelar, ejecutar, rearmar
from wd_sim.sim import simular
from wd_sim.tb import Analisis, Config, Estimulo, direcciones, estimulos_por_defecto, subckt_principal


def test_cancelar_corta_ngspice(pdk_vacio, rc, tmp_path):
    sch, _ = rc
    n, p = subckt_principal(sch)
    c = Config(netlist=str(sch), subckt=n, estimulos=estimulos_por_defecto(p, direcciones(sch)))
    c.estimulos[0] = Estimulo("IN", "PULSE", "0 {vdd} 1n 50p 50p 5n 10n")
    c.analisis = Analisis(tstop="2m", tmax="1p")          # tarda muchísimo
    rearmar()
    resultado = {}

    def correr():
        try:
            resultado["o"] = simular(pdk_vacio, c, sch, p, tmp_path / "run", "Esquemático")
        except Cancelado as e:
            resultado["e"] = e

    h = threading.Thread(target=correr)
    t0 = time.time()
    h.start()
    time.sleep(1.0)
    assert cancelar() >= 1
    h.join(15)
    assert not h.is_alive() and "e" in resultado, resultado
    assert time.time() - t0 < 10
    with pytest.raises(Cancelado):
        ejecutar(["true"])                                  # bloqueado hasta rearmar
    rearmar()
    assert ejecutar(["true"])[0] == 0
