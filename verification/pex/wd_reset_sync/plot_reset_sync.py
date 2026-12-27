#!/usr/bin/env python3
"""Figuras de wd_reset_sync, esquemático frente a PEX, con el formato del proyecto (scripts/plot/wd_style.py).
Lee resultados/*.csv y escribe en graphs/wd_reset_sync/pex/ (PDF y PNG). Uso: python plot_reset_sync.py"""
import csv
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.join(HERE, '..', '..', '..')
sys.path.insert(0, os.path.join(REPO, 'scripts', 'plot'))
import wd_style as wd  # noqa: E402

OUT = os.path.join(REPO, 'graphs', 'wd_reset_sync', 'pex')
CASOS = [('ss', '-40', '1.08'), ('tt', '27', '1.2'), ('ff', '85', '1.32')]
CONDS = ['ss\n−40 °C, 1.08 V', 'tt\n27 °C, 1.2 V', 'ff\n85 °C, 1.32 V']
VDD, T0, T = 1.2, 4.025, 5.0                         # primer flanco de CLK (mitad de la subida) y período, ns


def read(name):
    with open(os.path.join(HERE, 'resultados', f'reset_sync_pex_vs_sch_{name}.csv'), encoding='utf-8') as fh:
        return list(csv.DictReader(fh))


def curves(rows, net, test):
    r = [x for x in rows if x['netlist'] == net and x['prueba'] == test]
    return {k: np.array([float(x[k]) for x in r]) for k in r[0] if k not in ('netlist', 'prueba')}


def count(d):
    """Valor del contador, muestreado 1,4 ns después de cada flanco de CLK y de cada caída de POR_RAW_N (sin los
    transitorios del acarreo) y dibujado en el instante del flanco."""
    p = d['por_raw_n'] > VDD / 2
    t = np.sort(np.r_[np.arange(T0, d['t_ns'][-1] - 1.4, T), d['t_ns'][1:][p[:-1] & ~p[1:]]]) + 1.4
    return t - 1.4, sum((np.interp(t, d['t_ns'], d[f'd{k}']) > VDD / 2) * 2 ** k for k in range(5))


def sequence(s, p, name, marks, xlim):
    """CLK, POR_RAW_N, SYNC, contador y POR_B frente al número de flanco de CLK."""
    x = lambda t: (t - T0) / T + 1
    f, ax = wd.stack(['CLK', 'POR_RAW_N', 'SYNC', 'Count', 'POR_B'], figsize=(6.6, 3.9), ratios=[1, 1, 1, 1.9, 1])
    wd.dig(ax[0], x(s['t_ns']), s['clk'] / VDD, color=wd.GRAY, lw=0.8)
    wd.dig(ax[1], x(s['t_ns']), s['por_raw_n'] / VDD, color=wd.GRAY)
    for a, k in ((ax[2], 'sync'), (ax[4], 'por_b')):
        wd.dig(a, x(s['t_ns']), s[k] / VDD, label='Schematic')
        wd.dig(a, x(p['t_ns']), p[k] / VDD, color=wd.BLUE, ls='--', label='Post-layout (PEX)')
    for d, st in ((s, dict(color=wd.RED)), (p, dict(color=wd.BLUE, ls='--'))):
        t, c = count(d)
        ax[3].step(x(t), c, where='post', lw=1.1, **st)
    ax[3].set_ylim(-3, 37)
    ax[3].set_yticks([0, 16, 31])
    for i, at, text, ha in marks:
        ax[i].text(at, 0.5 if i != 3 else 16, text, ha=ha, va='center', fontsize=7.5)
    ax[0].legend(*ax[2].get_legend_handles_labels(), loc='lower right', bbox_to_anchor=(1.0, 0.98), ncol=2)
    ax[-1].set_xlim(*xlim)
    ax[-1].set_xlabel('CLK rising edge number')
    return f, ax


def release(s, p):
    f, ax = sequence(s, p, 'release', [(3, 35.9, 'CLK\nstopped', 'center'), (4, 33.2, '34 edges after release', 'right')], (0.2, 38.8))
    for a in ax:
        a.axvspan(37.6, 38.8, color=wd.SHADE, lw=0, zorder=0)
        a.axvline(34, color='k', ls=':', lw=0.7)
    wd.save(f, OUT, 'reset_sync_release')


def restart(s, p):
    f, ax = sequence(s, p, 'restart', [(1, 18.2, 'dip while counting', 'left'), (4, 50.2, '34 edges after the last release', 'right')], (0.2, 53.8))
    for a in ax:
        a.axvspan(17.3, 17.7, color=wd.SHADE, lw=0, zorder=0)
        a.axvline(51, color='k', ls=':', lw=0.7)
    wd.save(f, OUT, 'reset_sync_restart')


def assertion(s, p):
    """Caída de POR_B sin reloj."""
    f, a = wd.fig()
    t0 = 190.025
    ts, tp = s['t_ns'] - t0, p['t_ns'] - t0
    m, mp = (ts > -0.2) & (ts < 1.45), (tp > -0.2) & (tp < 1.45)
    a.plot(ts[m], s['por_raw_n'][m], color=wd.GRAY, lw=0.9, label='POR_RAW_N')
    wd.pair(a, ts[m], s['por_b'][m], tp[mp], p['por_b'][mp], 10)
    a.set(xlim=(-0.2, 1.45), ylim=(-0.05, 1.75), xlabel='Time (ns)', ylabel='Output voltage, POR_B (V)')
    a.legend(loc='upper right')
    a.text(0.3, 0.1, 'CLK stopped', transform=a.transAxes, fontsize=7.5)
    wd.save(f, OUT, 'reset_sync_assert')


def phase(rows):
    """Flancos hasta POR_B según el instante de liberación, en la esquina típica."""
    f, a = wd.fig()
    for n, st, dy in (('sch', wd.SCH, 0.02), ('pex', wd.PX, -0.02)):
        r = sorted((int(x['fase_ps']), int(x['flancos'])) for x in rows if x['netlist'] == n and x['mos'] == 'tt')
        a.plot([q[0] for q in r], [q[1] + dy for q in r], **{**st, 'ls': '-' if n == 'sch' else '--'})
    a.axvline(0, color='k', ls=':', lw=0.7)
    a.text(3, 33.4, 'CLK edge', fontsize=7.5)
    a.set(xlim=(-115, 115), ylim=(33.2, 36), xlabel='Release time vs. CLK edge (ps)', ylabel='CLK edges to POR_B high')
    a.set_yticks([34, 35, 36])
    a.tick_params(axis='y', which='minor', left=False, right=False)
    a.legend(loc='upper left')
    wd.save(f, OUT, 'reset_sync_phase')


def by_corner(rows, metric, ylabel, name, scale=1.0, fmt='{:.2f}'):
    y = {n: [scale * float(next(r for r in rows if (r['netlist'], r['mos'], r['T_C'], r['VDD_V']) == (n, *c))[metric])
             for c in CASOS] for n in ('sch', 'pex')}
    f, a = wd.fig()
    wd.corners(a, y['sch'], y['pex'], CONDS, ylabel, fmt=fmt)
    wd.save(f, OUT, name)


def main():
    c, rows = read('curvas'), read('libera')
    s, p = curves(c, 'sch', 'libera'), curves(c, 'pex', 'libera')
    release(s, p)
    assertion(s, p)
    restart(curves(c, 'sch', 'reinicio'), curves(c, 'pex', 'reinicio'))
    phase(read('fase'))
    by_corner(rows, 'tbaja_ps', 'POR_B falling delay (ns)', 'reset_sync_tassert', 1e-3)
    by_corner(rows, 'e_cuenta_fJ', 'Energy per cycle, counting (fJ)', 'reset_sync_energy', fmt='{:.0f}')


if __name__ == '__main__':
    main()
