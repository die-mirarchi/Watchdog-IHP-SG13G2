"""Mediciones automáticas sobre una traza (como las de un osciloscopio): período, frecuencia, ciclo de trabajo,
tiempos de subida y bajada (10–90 %), máximo, mínimo, pico a pico, promedio y RMS.

Se calculan sobre el tramo de x que se pasa (en la GUI, el tramo visible). Nivel de cruce: punto medio entre
mínimo y máximo, con histéresis del 10 % de la excursión para no contar ruido como flancos."""
from __future__ import annotations

import math

import numpy as np


def _cruces(x: np.ndarray, y: np.ndarray, nivel: float, histeresis: float) -> tuple[list[float], list[float]]:
    """Instantes (interpolados) de los cruces de subida y de bajada por `nivel`."""
    sube, baja = [], []
    estado = None
    alto, bajo = nivel + histeresis / 2, nivel - histeresis / 2
    for i in range(1, len(y)):
        if y[i] >= alto:
            nuevo = 1
        elif y[i] <= bajo:
            nuevo = 0
        else:
            continue
        if estado is not None and nuevo != estado:
            # buscar hacia atrás el cruce por el nivel medio
            j = i
            while j > 0 and ((y[j - 1] - nivel) * (y[i] - nivel) > 0):
                j -= 1
            j = max(j, 1)
            y0, y1 = y[j - 1], y[j]
            t = x[j - 1] + (nivel - y0) * (x[j] - x[j - 1]) / (y1 - y0) if y1 != y0 else x[j]
            (sube if nuevo == 1 else baja).append(float(t))
        estado = nuevo
    return sube, baja


def _cruce_desde(x, y, nivel, t0, subiendo) -> float:
    """Primer cruce de `nivel` a partir de t0 en el sentido pedido."""
    k = np.searchsorted(x, t0)
    for i in range(max(k, 1), len(y)):
        if (subiendo and y[i - 1] < nivel <= y[i]) or (not subiendo and y[i - 1] > nivel >= y[i]):
            return float(x[i - 1] + (nivel - y[i - 1]) * (x[i] - x[i - 1]) / (y[i] - y[i - 1]))
    return math.nan


def medir(x: np.ndarray, y: np.ndarray, x0: float | None = None, x1: float | None = None,
          es_tiempo: bool = True) -> dict:
    """Mediciones en [x0, x1]. Las de tiempo (período, flancos…) solo si el eje x es el tiempo."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    if len(x) and x[0] > x[-1]:
        x, y = x[::-1], y[::-1]
    k = np.ones(len(x), bool)
    if x0 is not None:
        k &= x >= x0
    if x1 is not None:
        k &= x <= x1
    x, y = x[k], y[k]
    r = {k: math.nan for k in ("max", "min", "pp", "prom", "rms", "periodo", "frecuencia", "duty",
                               "subida", "bajada", "flancos")}
    if len(x) < 3:
        return r
    r["max"], r["min"] = float(y.max()), float(y.min())
    r["pp"] = r["max"] - r["min"]
    dur = x[-1] - x[0]
    if dur > 0:
        r["prom"] = float(np.trapezoid(y, x) / dur) if hasattr(np, "trapezoid") else float(np.trapz(y, x) / dur)
        integ = np.trapezoid(y * y, x) if hasattr(np, "trapezoid") else np.trapz(y * y, x)
        r["rms"] = float(math.sqrt(max(integ / dur, 0.0)))
    if not es_tiempo or r["pp"] <= 0:
        return r
    nivel = (r["max"] + r["min"]) / 2
    sube, baja = _cruces(x, y, nivel, 0.1 * r["pp"])
    r["flancos"] = len(sube) + len(baja)
    if len(sube) >= 2:
        per = np.diff(sube)
        r["periodo"] = float(per.mean())
    elif len(baja) >= 2:
        r["periodo"] = float(np.diff(baja).mean())
    if r["periodo"] == r["periodo"] and r["periodo"] > 0:
        r["frecuencia"] = 1.0 / r["periodo"]
        # ciclo de trabajo: tiempo en alto dentro de cada período completo
        altos = []
        for s in sube:
            b = [t for t in baja if t > s]
            sig = [t for t in sube if t > s]
            if b and sig and b[0] < sig[0]:
                altos.append((b[0] - s) / (sig[0] - s))
        if altos:
            r["duty"] = float(np.mean(altos) * 100)
    v10, v90 = r["min"] + 0.1 * r["pp"], r["min"] + 0.9 * r["pp"]
    if sube:
        t10 = _cruce_desde(x, y, v10, sube[0] - (r["periodo"] if r["periodo"] == r["periodo"] else dur), True)
        t90 = _cruce_desde(x, y, v90, t10 if t10 == t10 else x[0], True)
        if t10 == t10 and t90 == t90 and t90 >= t10:
            r["subida"] = t90 - t10
    if baja:
        t90 = _cruce_desde(x, y, v90, baja[0] - (r["periodo"] if r["periodo"] == r["periodo"] else dur), False)
        t10 = _cruce_desde(x, y, v10, t90 if t90 == t90 else x[0], False)
        if t10 == t10 and t90 == t90 and t10 >= t90:
            r["bajada"] = t10 - t90
    return r


# Nombre visible, clave y unidad (None = misma unidad que la traza)
FILAS = [("Período", "periodo", "s"), ("Frecuencia", "frecuencia", "Hz"), ("Ciclo de trabajo", "duty", "%"),
         ("Subida 10–90 %", "subida", "s"), ("Bajada 90–10 %", "bajada", "s"), ("Máximo", "max", None),
         ("Mínimo", "min", None), ("Pico a pico", "pp", None), ("Promedio", "prom", None), ("RMS", "rms", None)]
