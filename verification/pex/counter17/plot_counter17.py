"""Gráficos esquemático vs PEX de counter17 (formato de scripts/plot/wd_style.py) -> graphs/counter17/pex/.
Desde la raíz del repo:  tools/app/.venv/Scripts/python.exe verification/pex/counter17/plot_counter17.py"""
import csv
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(REPO, 'scripts', 'plot'))
import wd_style as wd                                # noqa: E402

OUT, RES = os.path.join(REPO, 'graphs', 'counter17', 'pex'), os.path.join(HERE, 'resultados')
CASOS = (('ss', '-40', '1.08'), ('tt', '27', '1.2'), ('ff', '85', '1.32'))          # lenta, típica, rápida
CONDS = [f'{m}\n{t.replace("-", "−")} °C, {v} V' for m, t, v in CASOS]
VDD = 1.2                                            # las curvas guardadas son de la esquina típica


def curves(test):
    with open(os.path.join(RES, f'counter17_pex_vs_sch_curvas_{test}.csv'), encoding='utf-8') as fh:
        rows = list(csv.DictReader(fh))
    return [{k: np.array([float(r[k]) for r in rows if r['netlist'] == n]) for k in rows[0] if k != 'netlist'}
            for n in ('sch', 'pex')]


def both(a, s, p, k):
    wd.dig(a, s['t_ns'], s[k] / VDD, label='Schematic')
    wd.dig(a, p['t_ns'], p[k] / VDD, color=wd.BLUE, ls='--', label='Post-layout (PEX)')


def finish(f, ax, src, name, xlim):
    ax[0].legend(*ax[src].get_legend_handles_labels(), loc='lower right', bbox_to_anchor=(1.0, 0.98), ncol=2)
    ax[-1].set_xlim(*xlim)
    ax[-1].set_xlabel('Time (ns)')
    wd.save(f, OUT, name)


def functional():
    s, p = curves('func')
    f, ax = wd.stack(['CLK', 'CLR', 'POR_B', 'Q0', 'Q1', 'Q2', 'Q3', 'Q4'], figsize=(6.6, 4.4))
    for a, k in zip(ax, ('clk', 'clr', 'por_b')):
        wd.dig(a, s['t_ns'], s[k] / VDD, color=wd.GRAY)
    for a, k in zip(ax[3:], ('q0', 'q1', 'q2', 'q3', 'q4')):
        both(a, s, p, k)
    for a in ax:
        a.axvspan(181, 191, color=wd.SHADE, lw=0, zorder=0)
        a.axvspan(211, 215, color=wd.SHADE, lw=0, zorder=0)
    ax[1].text(179, 0.55, 'synchronous clear', ha='right', va='center', fontsize=7.5)
    ax[2].text(209, 0.55, 'async reset', ha='right', va='center', fontsize=7.5)
    finish(f, ax, 3, 'counter17_func', (0, 215))


def taps():
    """Las tres tomas, cada una en su simulación con la cuenta precargada dos antes."""
    f, ax = wd.stack(['CLK', 'T01', 'T00', 'T10', 'CLR'], figsize=(6.6, 3.4))
    for a, test, n in zip(ax[1:4], ('t01', 't00', 't10'), (1024, 10240, 102400)):
        s, p = curves(test)
        both(a, s, p, test)
        a.text(14.4, 0.55, f'count = {n}', ha='right', va='center', fontsize=7.5)
    wd.dig(ax[0], s['t_ns'], s['clk'] / VDD, color=wd.GRAY)
    wd.dig(ax[4], s['t_ns'], s['clr'] / VDD, color=wd.GRAY)
    finish(f, ax, 1, 'counter17_taps', (0, 34.5))


def step(test, edge, sig, ylabel, name, xlim, loc):
    s, p = curves(test)
    f, a = wd.fig()
    ts, tp = (s['t_ns'] - edge) * 1e3, (p['t_ns'] - edge) * 1e3
    m, mp = (ts > xlim[0]) & (ts < xlim[1]), (tp > xlim[0]) & (tp < xlim[1])
    a.plot(ts[m], s['clk'][m], color=wd.GRAY, lw=0.9, label='CLK')
    wd.pair(a, ts[m], s[sig][m], tp[mp], p[sig][mp], 10)
    a.set(xlim=xlim, ylim=(-0.05, 1.3), xlabel='Time after CLK edge (ps)', ylabel=ylabel)
    a.legend(loc=loc)
    wd.save(f, OUT, name)


def by_corner(test, metric, ylabel, name, scale=1.0, fmt='{:.0f}'):
    with open(os.path.join(RES, 'counter17_pex_vs_sch_resumen.csv'), encoding='utf-8') as fh:
        rows = [r for r in csv.DictReader(fh) if r['prueba'] == test]
    y = {n: [scale * float(next(r for r in rows if (r['netlist'], r['mos'], r['T_C'], r['VDD_V']) == (n, *c))[metric])
             for c in CASOS] for n in ('sch', 'pex')}
    f, a = wd.fig()
    wd.corners(a, y['sch'], y['pex'], CONDS, ylabel, fmt=fmt)
    wd.save(f, OUT, name)


if __name__ == '__main__':
    functional()
    taps()
    step('carry', 5.025, 'c16', 'Carry into bit 16 (V)', 'counter17_carry', (-200, 4800), 'lower right')
    step('t10', 15.025, 't10', 'Output voltage, T10 (V)', 'counter17_t10', (-100, 1400), 'lower right')
    by_corner('carry', 'tcarry_ps', 'CLK→carry into bit 16 (ns)', 'counter17_tcarry', 1e-3, '{:.2f}')
    by_corner('func', 'e_ciclo_fJ', 'Energy per clock cycle (pJ)', 'counter17_energy', 1e-3, '{:.2f}')
