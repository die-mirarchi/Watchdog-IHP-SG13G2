#!/usr/bin/env python3
"""bias: post-proceso esquemático vs PEX (mos_tt). Uso: python3 analyze_bias.py out resultados"""
import sys, os, itertools, csv
import numpy as np
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
OUT, DST = sys.argv[1], sys.argv[2]; os.makedirs(DST, exist_ok=True)
GRID = list(itertools.product(['tt'], [-40, 27, 85], [1.08, 1.2, 1.32])); NETS = ['sch', 'pex']
COL = {'sch': '#2a78d6', 'pex': '#eb6834'}; LS = {'sch': '-', 'pex': (0, (4, 2))}
LAB = {'sch': 'Esquemático', 'pex': 'PEX (R+C, magic)'}
SURF, INK, INK2, GR = '#fcfcfb', '#0b0b0b', '#52514e', '#e4e3df'
plt.rcParams.update({'figure.facecolor': SURF, 'axes.facecolor': SURF, 'savefig.facecolor': SURF, 'axes.edgecolor': '#b9b8b2',
    'axes.labelcolor': INK2, 'xtick.color': INK2, 'ytick.color': INK2, 'axes.grid': True, 'grid.color': GR, 'grid.linewidth': 0.6,
    'axes.spines.top': False, 'axes.spines.right': False, 'font.size': 9.5, 'axes.titlesize': 10, 'axes.titleweight': 'bold',
    'axes.titlecolor': INK, 'legend.frameon': False, 'lines.linewidth': 2})
ld = lambda n, m, t, v, k: np.genfromtxt(f'{OUT}/{n}_{m}_{t}_{v}_{k}.txt', names=True)
def metrics(n, m, t, v):
    tr, dc = ld(n, m, t, v, 'tran'), ld(n, m, t, v, 'dc')
    tt, vbn, vsg, idd = tr['time'], tr['vvbn'], tr['vvdd'] - tr['vvbp'], -tr['ivdd']
    fin = vbn[-1]; k50 = tt >= 50e-6
    out = np.where(np.abs(vbn - fin) > 0.01 * fin)[0]
    tset = tt[out[-1] + 1] if len(out) else 0.0
    r = dict(vbn_V=float(fin), vsg_p_V=float(vsg[-1]), idd_uA=float(idd[-1] * 1e6), drift_mV=float(abs(vbn[-1] - vbn[k50][0]) * 1e3),
             tset_us=float(tset * 1e6))
    r['ok'] = bool(0.3 < r['vbn_V'] < 0.7 and 0.3 < r['vsg_p_V'] < 0.75 and 1.0 < r['idd_uA'] < 4.0 and r['drift_mV'] < 2.0)
    return r, (tr, dc)
R, D = {}, {}
for n in NETS:
    for c in GRID: R[(n,) + c], D[(n,) + c] = metrics(n, *c)
K = ['vbn_V', 'vsg_p_V', 'idd_uA', 'drift_mV', 'tset_us']
with open(f'{DST}/bias_pex_vs_sch_metricas.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['mos', 'T_C', 'VDD_V'] + [f'{k}_{s}' for k in K for s in ('sch', 'pex', 'delta')] + ['ok_sch', 'ok_pex'])
    for c in GRID:
        row = list(c)
        for k in K: a, b = R[('sch',) + c][k], R[('pex',) + c][k]; row += [f'{a:.6g}', f'{b:.6g}', f'{b - a:.4g}']
        w.writerow(row + [R[('sch',) + c]['ok'], R[('pex',) + c]['ok']])
SUM = []
for k, u, rel in (('vbn_V', 'V', False), ('vsg_p_V', 'V', False), ('idd_uA', 'µA', True), ('drift_mV', 'mV', False), ('tset_us', 'µs', False)):
    a = [R[('sch',) + c][k] for c in GRID]; b = [R[('pex',) + c][k] for c in GRID]
    d = [(y / x - 1) * 100 if rel else (y - x) for x, y in zip(a, b)]
    SUM.append((k, u, min(a), max(a), min(b), max(b), min(d), max(d), float(np.mean(d)), '%' if rel else u))
with open(f'{DST}/bias_pex_vs_sch_resumen.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['metrica', 'unidad', 'sch_min', 'sch_max', 'pex_min', 'pex_max', 'delta_min', 'delta_max', 'delta_medio', 'delta_en'])
    for r in SUM: w.writerow([r[0], r[1]] + [f'{x:.5g}' for x in r[2:9]] + [r[9]])
with open(f'{DST}/bias_pex_vs_sch_curvas.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['netlist', 'mos', 'T_C', 'VDD_V', 'analisis', 'x', 'VDD_V_inst', 'VBN_V', 'VBP_V', 'IDD_A'])
    for (n, m, t, v), (tr, dc) in D.items():
        for j in range(len(tr)): w.writerow([n, m, t, v, 'arranque', f'{tr["time"][j]:.4e}', f'{tr["vvdd"][j]:.5f}', f'{tr["vvbn"][j]:.6f}', f'{tr["vvbp"][j]:.6f}', f'{-tr["ivdd"][j]:.5e}'])
        x = dc[dc.dtype.names[0]]
        for j in range(len(x)): w.writerow([n, m, t, v, 'dc_vdd', f'{x[j]:.4f}', f'{x[j]:.4f}', f'{dc["vvbn"][j]:.6f}', f'{dc["vvbp"][j]:.6f}', f'{-dc["ivdd"][j]:.5e}'])
NOM = ('tt', 27, 1.2)
fig = plt.figure(figsize=(12.5, 7.4)); gs = fig.add_gridspec(2, 3, hspace=0.45, wspace=0.28)
ax = fig.add_subplot(gs[0, 0])
for n in NETS:
    tr = D[(n,) + NOM][0]; ax.plot(tr['time'] * 1e6, tr['vvbn'], color=COL[n], ls=LS[n]); ax.plot(tr['time'] * 1e6, tr['vvdd'] - tr['vvbp'], color=COL[n], ls=LS[n])
tr = D[('sch',) + NOM][0]; ax.plot(tr['time'] * 1e6, tr['vvdd'], color='#b9b8b2', lw=1.2, zorder=0)
ax.text(22, 1.13, 'VDD', color=INK2, fontsize=8); ax.text(40, R[('sch',) + NOM]['vbn_V'] - 0.08, 'VBN', color=INK2, fontsize=8)
ax.text(40, R[('sch',) + NOM]['vsg_p_V'] + 0.03, 'VDD − VBP', color=INK2, fontsize=8)
ax.set(xlabel='t (µs)', ylabel='V', title='a) Arranque (rampa de VDD de 10 µs)')
ax = fig.add_subplot(gs[0, 1])
for n in NETS:
    tr = D[(n,) + NOM][0]; ax.plot(tr['time'] * 1e6, -tr['ivdd'] * 1e6, color=COL[n], ls=LS[n])
r0, r1 = R[('sch',) + NOM], R[('pex',) + NOM]
ax.set(xlabel='t (µs)', ylabel='µA', title='b) I_DD en el arranque', ylim=(0, None))
ax.text(0.97, 0.12, f"final: {r0['idd_uA']:.3f} / {r1['idd_uA']:.3f} µA\n(esq. / PEX)", transform=ax.transAxes, ha='right', fontsize=8.3, color=INK2)
ax = fig.add_subplot(gs[0, 2])
for n in NETS:
    dc = D[(n,) + NOM][1]; x = dc[dc.dtype.names[0]]
    ax.plot(x, dc['vvbn'], color=COL[n], ls=LS[n]); ax.plot(x, x - dc['vvbp'], color=COL[n], ls=LS[n])
ax.set(xlabel='VDD (V)', ylabel='V', title='c) Barrido DC de VDD')
ax.text(0.95, 0.27, 'VBN', color=INK2, fontsize=8, ha='left', va='top'); ax.text(0.62, 0.48, 'VDD − VBP', color=INK2, fontsize=8)
xs = np.arange(9)
for j, (k, tit, un, sc, fmt) in enumerate((('vbn_V', 'd) VBN final', 'mV', 1e3, 'mV'), ('idd_uA', 'e) I_DD final', 'µA', 1, '%'), ('tset_us', 'f) Establecimiento de VBN (1 %)', 'µs', 1, 'µs'))):
    ax = fig.add_subplot(gs[1, j])
    for n in NETS:
        y = np.array([R[(n,) + c][k] for c in GRID]) * sc
        for g in range(3): sl = slice(3 * g, 3 * g + 3); ax.plot(xs[sl], y[sl], color=COL[n], ls=LS[n], marker='o', ms=4.5, lw=1.4)
    ax.set_xticks(xs[1::3]); ax.set_xticklabels([f'{t} °C' for t in (-40, 27, 85)], fontsize=8)
    lo, hi = ax.get_ylim(); ax.set_ylim(lo, hi + 0.18 * (hi - lo)); ax.set(ylabel=un, title=tit)
    a = np.array([R[('sch',) + c][k] for c in GRID]); b = np.array([R[('pex',) + c][k] for c in GRID])
    d = (b / a - 1) * 100 if fmt == '%' else (b - a) * sc
    ax.text(0.02, 0.97, f'PEX − esq.: {d.min():+.2f} … {d.max():+.2f} {fmt}', transform=ax.transAxes, va='top', fontsize=8.3, color=INK2)
fig.legend(handles=[Line2D([], [], color=COL[n], ls=LS[n], lw=2, label=LAB[n]) for n in NETS], loc='upper right', ncol=2, bbox_to_anchor=(0.99, 1.0), fontsize=9)
fig.suptitle('bias · esquemático vs post-layout (PEX) · mos_tt', x=0.01, y=1.0, ha='left', fontsize=12, fontweight='bold', color=INK)
fig.text(0.01, 0.955, 'Fila superior: 27 °C, VDD = 1,2 V. Fila inferior: −40, 27 y 85 °C; en cada grupo VDD = 1,08 / 1,2 / 1,32 V. R/C típicos.', fontsize=8.5, color=INK2)
fig.savefig(f'{DST}/bias_pex_vs_sch.png', dpi=160, bbox_inches='tight'); plt.close(fig)
for r in SUM: print(f'{r[0]:9s} sch {r[2]:.4g}..{r[3]:.4g}  pex {r[4]:.4g}..{r[5]:.4g}  delta {r[6]:+.4g}..{r[7]:+.4g} (medio {r[8]:+.4g}) {r[9]}')
print('PASS sch', sum(R[('sch',) + c]['ok'] for c in GRID), '/9  PASS pex', sum(R[('pex',) + c]['ok'] for c in GRID), '/9')
