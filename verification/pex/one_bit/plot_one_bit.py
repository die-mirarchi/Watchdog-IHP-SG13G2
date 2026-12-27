"""Gráficos esquemático vs PEX de one_bit (formato de scripts/plot/wd_style.py) -> graphs/one_bit/pex/.
Desde la raíz del repo:  tools/app/.venv/Scripts/python.exe verification/pex/one_bit/plot_one_bit.py"""
import csv
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(REPO, 'scripts', 'plot'))
import wd_style as wd                                # noqa: E402

OUT = os.path.join(REPO, 'graphs', 'one_bit', 'pex')
RES = os.path.join(HERE, 'resultados')
CASOS = (('ss', '-40', '1.08'), ('tt', '27', '1.2'), ('ff', '85', '1.32'))          # lenta, típica, rápida
TYP = CASOS[1]
CONDS = [f'{m}\n{t.replace("-", "−")} °C, {v} V' for m, t, v in CASOS]


def read(name):
    with open(os.path.join(RES, name), encoding='utf-8') as fh:
        return list(csv.DictReader(fh))


def waves(rows, net, case):
    """Columnas de un netlist en una esquina; las señales quedan normalizadas a VDD."""
    r = [x for x in rows if (x['netlist'], x['mos'], x['T_C'], x['VDD_V']) == (net, *case)]
    d = {k: np.array([float(x[k]) for x in r]) for k in r[0] if k not in ('netlist', 'mos', 'T_C', 'VDD_V')}
    return {k: (v if k == 't_ns' else v / float(case[2])) for k, v in d.items()}


def functional(s, p):
    f, ax = wd.stack(['CLK', 'CI', 'CLR', 'POR_B', 'Q', 'CO'], figsize=(6.6, 3.9))
    for a, k in zip(ax[:4], ('clk', 'ci', 'clr', 'por_b')):
        wd.dig(a, s['t_ns'], s[k], color=wd.GRAY)
    for a, k in zip(ax[4:], ('q', 'co')):
        wd.dig(a, s['t_ns'], s[k], label='Schematic')
        wd.dig(a, p['t_ns'], p[k], color=wd.BLUE, ls='--', label='Post-layout (PEX)')
    for a in ax:
        a.axvspan(70, 80, color=wd.SHADE, lw=0, zorder=0)
        a.axvspan(92, 98, color=wd.SHADE, lw=0, zorder=0)
    ax[2].text(69, 0.55, 'synchronous clear', ha='right', va='center', fontsize=7.5)
    ax[3].text(91, 0.55, 'async reset', ha='right', va='center', fontsize=7.5)
    ax[1].text(42, 0.55, 'hold', ha='center', va='center', fontsize=7.5)
    ax[0].legend(*ax[4].get_legend_handles_labels(), loc='lower right', bbox_to_anchor=(1.0, 0.98), ncol=2)
    ax[-1].set_xlim(0, 102)
    ax[-1].set_xlabel('Time (ns)')
    wd.save(f, OUT, 'one_bit_func')


def step(s, p, vdd, edge_ns, src, src_label, out, out_label, name, loc):
    f, a = wd.fig()
    ts, tp = (s['t_ns'] - edge_ns) * 1e3, (p['t_ns'] - edge_ns) * 1e3
    m, mp = (ts > -100) & (ts < 500), (tp > -100) & (tp < 500)
    a.plot(ts[m], s[src][m] * vdd, color=wd.GRAY, lw=0.9, label=src_label)
    wd.pair(a, ts[m], s[out][m] * vdd, tp[mp], p[out][mp] * vdd, 10)
    a.set(xlim=(-100, 500), ylim=(-0.05, 1.3), xlabel='Time (ps)', ylabel=f'{out_label} (V)')
    a.legend(loc=loc)
    wd.save(f, OUT, name)


def by_corner(summary, metric, ylabel, name, fmt='{:.0f}'):
    y = {n: [float(next(r for r in summary if (r['netlist'], r['mos'], r['T_C'], r['VDD_V']) == (n, *c))[metric])
             for c in CASOS] for n in ('sch', 'pex')}
    f, a = wd.fig()
    wd.corners(a, y['sch'], y['pex'], CONDS, ylabel, fmt=fmt)
    wd.save(f, OUT, name)


def main():
    curves, summary = read('one_bit_pex_vs_sch_curvas.csv'), read('one_bit_pex_vs_sch_resumen.csv')
    s, p = waves(curves, 'sch', TYP), waves(curves, 'pex', TYP)
    vdd = float(TYP[2])
    functional(s, p)
    # los estímulos cruzan VDD/2 a mitad del flanco de 50 ps
    step(s, p, vdd, 25.025, 'clk', 'CLK', 'q', 'Output voltage, Q', 'one_bit_clkq', 'lower right')
    step(s, p, vdd, 52.025, 'ci', 'CI', 'co', 'Output voltage, CO', 'one_bit_cico', 'lower right')
    by_corner(summary, 'tclkq_r_ps', 'CLK→Q delay, rising (ps)', 'one_bit_tclkq')
    by_corner(summary, 'tcico_r_ps', 'CI→CO delay, rising (ps)', 'one_bit_tcico')
    by_corner(summary, 'e_ciclo_fJ', 'Energy per clock cycle (fJ)', 'one_bit_energy', fmt='{:.1f}')


if __name__ == '__main__':
    main()
