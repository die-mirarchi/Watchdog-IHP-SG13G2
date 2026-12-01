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
