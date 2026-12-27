"""Formato único de los gráficos del proyecto: el de la sección Results de la presentación «entrevista».

Marco completo, marcas hacia adentro, Times, rótulos en negrita, sin grilla ni título, textos en inglés.
Esquemático en rojo con rombos; PEX en azul, rayado, con cuadrados huecos. Salida vectorial (PDF) + PNG.

Uso:  sys.path.insert(0, <repo>/scripts/plot); import wd_style as wd
"""
import os

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

RED, BLUE, GRAY, SHADE = '#E00000', '#1F4E9A', '#8A8A8A', '#F3D9D9'
plt.rcParams.update({
    'font.family': 'serif', 'font.serif': ['Times New Roman', 'DejaVu Serif'], 'mathtext.fontset': 'stix',
    'font.size': 9, 'axes.labelsize': 9.5, 'axes.labelweight': 'bold', 'axes.linewidth': 0.8,
    'xtick.direction': 'in', 'ytick.direction': 'in', 'xtick.top': True, 'ytick.right': True,
    'xtick.major.size': 4, 'ytick.major.size': 4, 'xtick.minor.size': 2, 'ytick.minor.size': 2,
    'legend.fontsize': 8, 'legend.frameon': False, 'lines.linewidth': 1.1, 'savefig.bbox': 'tight',
    'savefig.pad_inches': 0.03, 'pdf.fonttype': 42})
SCH = dict(color=RED, ls='-', marker='D', ms=3.6, label='Schematic')
PX = dict(color=BLUE, ls='--', marker='s', ms=3.2, mfc='white', mew=0.9, label='Post-layout (PEX)')
W1, H1 = 3.25, 2.45                                  # panel de media diapositiva (pulgadas)
CORNERS = ('Slow', 'Typical', 'Fast')


def fig(w=W1, h=H1):
    f, a = plt.subplots(figsize=(w, h))
    a.minorticks_on()
    return f, a


def every(x, n=11, off=0.0):
    """Índices de n marcadores repartidos a lo largo del eje x (desfasados por off, fracción del paso)."""
    x = np.asarray(x)
    lo, hi = np.nanmin(x), np.nanmax(x)
    step = (hi - lo) / n
    return sorted({int(np.argmin(np.abs(x - (lo + (k + 0.5 + off) * step)))) for k in range(n)})


def pair(a, xs, ys, xp, yp, n=11, label=True):
    """Esquemático y PEX con marcadores desfasados para que no se tapen."""
    a.plot(xs, ys, markevery=every(xs, n, -0.2), **(SCH if label else {**SCH, 'label': None}))
    a.plot(xp, yp, markevery=every(xp, n, 0.2), **(PX if label else {**PX, 'label': None}))


def corners(a, sch, pex, conditions, ylabel, fmt='{:.0f}', ylim=None):
    """Una métrica en las esquinas lenta, típica y rápida, con el valor de cada punto.
    conditions: texto bajo cada esquina, p. ej. 'ss\\n−40 °C, 1.08 V'."""
    x = np.arange(3)
    for y, st in ((sch, SCH), (pex, PX)):
        a.plot(x, y, **{**st, 'ms': st['ms'] + 1.2})
    a.set_xticks(x, [f'{n}\n{c}' for n, c in zip(CORNERS, conditions)], fontsize=8)
    a.tick_params(axis='x', which='minor', bottom=False, top=False)
    a.set_xlim(-0.55, 2.55)
    a.set_ylabel(ylabel)
    rising = sch[-1] > sch[0]
    if ylim is None:
        ylim = (0, 1.3 * max(max(sch), max(pex)))
    a.set_ylim(ylim)
    d = 0.025 * (ylim[1] - ylim[0])
    sp, ss = (-1, 1) if rising else (1, -1)          # lado (x) del rótulo de PEX y del esquemático
    for i in x:
        for val, side, color, va, dy in ((pex[i], sp, BLUE, 'bottom', d), (sch[i], ss, RED, 'top', -d)):
            a.text(i + 0.09 * side, val + dy, fmt.format(val), color=color, fontsize=8,
                   ha='left' if side > 0 else 'right', va=va)
    a.legend(loc='upper left' if rising else 'upper right')


def stack(labels, figsize=(6.6, 3.7), ratios=None):
    """Formas de onda apiladas a ancho completo, con el nombre de cada señal a la izquierda."""
    f, ax = plt.subplots(len(labels), 1, figsize=figsize, sharex=True,
                         gridspec_kw=dict(hspace=0.12, height_ratios=ratios or [1] * len(labels)))
    for a, lab in zip(ax, labels):
        a.set_ylabel(lab, rotation=0, ha='right', va='center', fontsize=8.5, labelpad=4)
        a.tick_params(axis='x', which='both', labelbottom=False)
    ax[-1].tick_params(axis='x', which='both', labelbottom=True)
    ax[-1].minorticks_on()
    return f, ax


def dig(a, t, y, color=RED, **kw):
    """Señal lógica normalizada a VDD."""
    a.plot(t, y, color=color, **{'lw': 1.1, **kw})
    a.set_ylim(-0.3, 1.55)
    a.set_yticks([])


def save(f, folder, name):
    os.makedirs(folder, exist_ok=True)
    f.savefig(os.path.join(folder, name + '.pdf'))
    f.savefig(os.path.join(folder, name + '.png'), dpi=300)
    plt.close(f)
    print('  ', name)
