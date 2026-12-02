import math

import numpy as np
import pytest

from wd_sim.medidas import medir


def _trapecio(T=1e-6, tr=10e-9, tf=20e-9, duty=0.3, n=5, v=1.2):
    x = np.linspace(0, n * T, 200001)
    fase = (x % T)
    y = np.where(fase < tr, fase / tr * v,
         np.where(fase < duty * T, v,
         np.where(fase < duty * T + tf, v * (1 - (fase - duty * T) / tf), 0.0)))
    return x, y


def test_periodo_frecuencia_duty_y_flancos():
    x, y = _trapecio()
    r = medir(x, y)
    assert r["periodo"] == pytest.approx(1e-6, rel=1e-3)
    assert r["frecuencia"] == pytest.approx(1e6, rel=1e-3)
    assert r["subida"] == pytest.approx(0.8 * 10e-9, rel=0.02)
    assert r["bajada"] == pytest.approx(0.8 * 20e-9, rel=0.02)
    # duty al 50 %: (0,3 T − tr/2 + tf/2) / T
    assert r["duty"] == pytest.approx((0.3e-6 - 5e-9 + 10e-9) / 1e-6 * 100, abs=0.2)
    assert r["max"] == pytest.approx(1.2) and r["min"] == pytest.approx(0) and r["pp"] == pytest.approx(1.2)


def test_seno_rms_y_tramo():
    x = np.linspace(0, 10e-3, 100001)
    y = 0.6 + 0.5 * np.sin(2 * math.pi * 1e3 * x)
    r = medir(x, y, 2e-3, 8e-3)
    assert r["frecuencia"] == pytest.approx(1e3, rel=1e-3)
    assert r["prom"] == pytest.approx(0.6, abs=1e-3)
    assert r["rms"] == pytest.approx(math.sqrt(0.6 ** 2 + 0.5 ** 2 / 2), rel=1e-3)


def test_dc_sin_flancos_y_eje_no_temporal():
    x = np.linspace(0, 1.2, 121)
    r = medir(x, x, es_tiempo=False)
    assert math.isnan(r["periodo"]) and r["max"] == pytest.approx(1.2)


def test_flanco_limitado_por_el_paso():
    x = np.array([0, 1e-6, 2e-6, 3e-6, 4e-6, 5e-6, 6e-6, 7e-6])
    y = np.array([0, 0, 0, 1.2, 1.2, 1.2, 0, 0])      # flancos de un solo paso
    r = medir(x, y)
    assert r["subida_lim"] and r["subida"] == pytest.approx(0.8e-6)
    x2, y2 = _trapecio()
    assert not medir(x2, y2)["subida_lim"]


def test_formato_ingenieria():
    from wd_sim.medidas import eng, eng_rango
    assert eng(1.159e-8, "s") == "11.59 ns"
    assert eng(999.96e-12, "s") == "1.000 ns"
    assert eng(float("nan"), "s") == "—"
    assert eng_rango(127.0838e-6, 127.0852e-6, "s") == "127.0838–127.0852 µs"


def test_flanco_con_pocas_muestras_se_marca():
    import numpy as np
    from wd_sim.medidas import medir
    x = np.array([0, 1, 2, 3, 4, 5, 6, 7], float) * 1e-10
    y = np.array([0, 0, 0, 0.6, 1.2, 1.2, 1.2, 1.2])
    r = medir(x, y)
    assert r["subida_lim"]                                             # 2 puntos en el 10–90 %
    xf = np.linspace(0, 7e-10, 701)
    r = medir(xf, np.interp(xf, x, y))
    assert not r["subida_lim"] and abs(r["subida"] - 0.8 * 2e-10) < 2e-12
