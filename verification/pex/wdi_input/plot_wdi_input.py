#!/usr/bin/env python3
"""Figuras de WDI_INPUT, esquemático frente a PEX, con el formato del proyecto (scripts/plot/wd_style.py).
Lee resultados/*.csv y escribe en graphs/WDI_INPUT/pex/ (PDF y PNG). Uso: python plot_wdi_input.py"""
import csv
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.join(HERE, '..', '..', '..')
sys.path.insert(0, os.path.join(REPO, 'scripts', 'plot'))
import wd_style as wd  # noqa: E402

OUT = os.path.join(REPO, 'graphs', 'WDI_INPUT', 'pex')
CASOS = [('ss', '-40', '1.08'), ('tt', '27', '1.2'), ('ff', '85', '1.32')]
CONDS = ['ss\n−40 °C, 1.08 V', 'tt\n27 °C, 1.2 V', 'ff\n85 °C, 1.32 V']
VDD = 1.2


def read(name):
    with open(os.path.join(HERE, 'resultados', f'wdi_input_pex_vs_sch_{name}.csv'), encoding='utf-8') as fh:
        return list(csv.DictReader(fh))


def functional(s, p):
    f, ax = wd.stack(['CLK', 'POR_B', 'WDI_IN', 'SYNC', 'WDI_EDGE'], figsize=(6.6, 3.5))
    for a, k in zip(ax[:3], ('clk', 'por_b', 'wdi_in')):
        wd.dig(a, s['t_ns'], s[k] / VDD, color=wd.GRAY)
    for a, k in zip(ax[3:], ('sync', 'wdi_edge')):
        wd.dig(a, s['t_ns'], s[k] / VDD, label='Schematic')
        wd.dig(a, p['t_ns'], p[k] / VDD, color=wd.BLUE, ls='--', label='Post-layout (PEX)')
    for a in ax:
        a.axvspan(118, 121, color=wd.SHADE, lw=0, zorder=0)
    ax[1].text(117, 0.5, 'async reset', ha='right', va='center', fontsize=7.5)
    ax[2].text(32, 0.5, 'long pulse', ha='center', va='center', fontsize=7.5)
    ax[2].text(92, 0.5, 'one period', ha='center', va='center', fontsize=7.5)
    ax[2].text(123, 0.5, 'high at reset release', ha='left', va='center', fontsize=7.5)
    ax[0].legend(*ax[3].get_legend_handles_labels(), loc='lower right', bbox_to_anchor=(1.0, 0.98), ncol=2)
    ax[-1].set_xlim(0, 170)
    ax[-1].set_xlabel('Time (ns)')
    wd.save(f, OUT, 'wdi_input_func')


def step(s, p):
    f, a = wd.fig()
    ts, tp = (s['t_ns'] - 25.025) * 1e3, (p['t_ns'] - 25.025) * 1e3      # CLK cruza VDD/2 a mitad de su flanco
    m, mp = (ts > -100) & (ts < 800), (tp > -100) & (tp < 800)
    a.plot(ts[m], s['clk'][m], color=wd.GRAY, lw=0.9, label='CLK')
    wd.pair(a, ts[m], s['wdi_edge'][m], tp[mp], p['wdi_edge'][mp], 10)
    a.set(xlim=(-100, 800), ylim=(-0.05, 1.3), xlabel='Time (ps)', ylabel='Output voltage, WDI_EDGE (V)')
    a.legend(loc='lower right')
    wd.save(f, OUT, 'wdi_input_edge')


def by_corner(rows, metric, ylabel, name, fmt='{:.0f}'):
    y = {n: [float(next(r for r in rows if (r['netlist'], r['mos'], r['T_C'], r['VDD_V']) == (n, *c))[metric])
             for c in CASOS] for n in ('sch', 'pex')}
    f, a = wd.fig()
    wd.corners(a, y['sch'], y['pex'], CONDS, ylabel, fmt=fmt)
    wd.save(f, OUT, name)


def main():
    curves, rows = read('curvas'), read('resumen')
    s, p = ({k: np.array([float(r[k]) for r in curves if r['netlist'] == n]) for k in curves[0] if k != 'netlist'}
            for n in ('sch', 'pex'))
    functional(s, p)
    step(s, p)
    by_corner(rows, 'tedge_r_ps', 'CLK→WDI_EDGE delay, rising (ps)', 'wdi_input_tedge')
    by_corner(rows, 'e_reposo_fJ', 'Idle energy per clock cycle (fJ)', 'wdi_input_energy')


if __name__ == '__main__':
    main()
