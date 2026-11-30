#!/usr/bin/env python3
"""Post-proceso esquemático vs PEX del schmitt: métricas, CSV de curvas y gráfico comparativo."""
import sys, os, itertools, csv
import numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
OUT = sys.argv[1]; DST = sys.argv[2]; os.makedirs(DST, exist_ok=True)
GRID = list(itertools.product(['tt', 'ss'], [-40, 27, 85], [1.08, 1.2, 1.32]))
NETS = ['sch', 'pex']
COL = {'sch': '#2a78d6', 'pex': '#eb6834'}; LS = {'sch': '-', 'pex': (0, (4, 2))}
LAB = {'sch': 'Esquemático', 'pex': 'PEX (R+C, magic)'}
SURF = '#fcfcfb'; INK = '#0b0b0b'; INK2 = '#52514e'; GRIDC = '#e4e3df'
plt.rcParams.update({'figure.facecolor': SURF, 'axes.facecolor': SURF, 'savefig.facecolor': SURF,
    'axes.edgecolor': '#b9b8b2', 'axes.labelcolor': INK2, 'xtick.color': INK2, 'ytick.color': INK2,
    'axes.grid': True, 'grid.color': GRIDC, 'grid.linewidth': 0.6, 'axes.spines.top': False, 'axes.spines.right': False,
    'font.size': 9.5, 'axes.titlesize': 10, 'axes.titleweight': 'bold', 'axes.titlecolor': INK, 'legend.frameon': False,
    'lines.linewidth': 2})
ld = lambda n, m, t, v, k: np.genfromtxt(f'{OUT}/{n}_{m}_{t}_{v}_{k}.txt', names=True)
TIN_R, TIN_F = 1.025e-9, 6.025e-9

def cross(x, y, thr, rising, x0=None):
    """primer cruce de y por thr (interpolado), opcionalmente después de x0"""
    s = np.sign(y - thr); idx = np.where(np.diff(s) != 0)[0]
    for i in idx:
        if x0 is not None and x[i] < x0: continue
        if (y[i + 1] > y[i]) != rising: continue
        return float(x[i] + (thr - y[i]) * (x[i + 1] - x[i]) / (y[i + 1] - y[i]))
    return np.nan

def metrics(n, m, t, v):
    du, dd, st = (ld(n, m, t, v, k) for k in ('dcu', 'dcd', 'stp'))
    xu, xd = du[du.dtype.names[0]], dd[dd.dtype.names[0]]
    vtp = cross(xu, du['vouta'], v / 2, False); vtm = cross(xd, dd['vouta'], v / 2, True)
    tt, vo, i = st['time'], st['voutb'], -st['ivddb']
    tphl = cross(tt, vo, v / 2, False, 1e-9) - TIN_R
    tf = cross(tt, vo, 0.1 * v, False, 1e-9) - cross(tt, vo, 0.9 * v, False, 1e-9)
    tplh = cross(tt, vo, v / 2, True, 6e-9) - TIN_F
    tr = cross(tt, vo, 0.9 * v, True, 6e-9) - cross(tt, vo, 0.1 * v, True, 6e-9)
    k = (tt >= 0.9e-9); ileak = float(-du['ivdda'][0])
    q = np.trapezoid(i[k], tt[k]) - ileak * (tt[-1] - 0.9e-9)
    ipk = max(float((-du['ivdda']).max()), float((-dd['ivdda']).max()))
    return dict(vt_plus_V=vtp, vt_minus_V=vtm, hyst_mV=(vtp - vtm) * 1e3, tphl_ps=tphl * 1e12, tplh_ps=tplh * 1e12,
                tf_ps=tf * 1e12, tr_ps=tr * 1e12, e_cycle_fJ=q * v * 1e15, ipk_dc_uA=ipk * 1e6), (du, dd, st)

R = {}; D = {}
for n in NETS:
    for c in GRID:
        R[(n,) + c], D[(n,) + c] = metrics(n, *c)
KEYS = list(next(iter(R.values())).keys())
# ---------- tabla completa por condición
with open(f'{DST}/schmitt_pex_vs_sch_metricas.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['mos', 'T_C', 'VDD_V'] + [f'{k}_{s}' for k in KEYS for s in ('sch', 'pex', 'delta')])
    for c in GRID:
        row = list(c)
        for k in KEYS:
            a, b = R[('sch',) + c][k], R[('pex',) + c][k]; row += [f'{a:.6g}', f'{b:.6g}', f'{b - a:.4g}']
        w.writerow(row)
# ---------- resumen (rango de 18 condiciones y delta)
def rng(n, k): x = [R[(n,) + c][k] for c in GRID]; return min(x), max(x)
def dl(k, rel):
    x = [(R[('pex',) + c][k] - R[('sch',) + c][k]) / (R[('sch',) + c][k] if rel else 1) * (100 if rel else 1) for c in GRID]
    return min(x), max(x), float(np.mean(x))
SUM = []
for k, unit, rel in [('vt_plus_V', 'V', False), ('vt_minus_V', 'V', False), ('hyst_mV', 'mV', False), ('tphl_ps', 'ps', True),
                     ('tplh_ps', 'ps', True), ('tf_ps', 'ps', True), ('tr_ps', 'ps', True), ('e_cycle_fJ', 'fJ', True), ('ipk_dc_uA', 'µA', True)]:
    SUM.append((k, unit, rng('sch', k), rng('pex', k), dl(k, rel), rel))
with open(f'{DST}/schmitt_pex_vs_sch_resumen.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['metrica', 'unidad', 'sch_min', 'sch_max', 'pex_min', 'pex_max', 'delta_min', 'delta_max', 'delta_medio', 'delta_en'])
    for k, u, a, b, d, rel in SUM: w.writerow([k, u, *[f'{x:.5g}' for x in (*a, *b, *d)], '%' if rel else u])
# ---------- curvas (formato largo)
with open(f'{DST}/schmitt_pex_vs_sch_curvas_DC.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['netlist', 'mos', 'T_C', 'VDD_V', 'sentido', 'VIN_V', 'VOUT_V', 'IDD_A'])
    for (n, m, t, v), (du, dd, st) in D.items():
        for s, a in (('subida', du), ('bajada', dd)):
            x = a[a.dtype.names[0]]
            for j in range(len(x)): w.writerow([n, m, t, v, s, f'{x[j]:.5f}', f'{a["vouta"][j]:.6f}', f'{-a["ivdda"][j]:.5e}'])
TG = np.arange(0.8e-9, 7.5e-9, 1e-12)
with open(f'{DST}/schmitt_pex_vs_sch_curvas_escalon.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['netlist', 'mos', 'T_C', 'VDD_V', 't_s', 'VIN_V', 'VOUT_V', 'IDD_A'])
    for (n, m, t, v), (du, dd, st) in D.items():
        vi, vo, ii = (np.interp(TG, st['time'], st[k]) for k in ('vinb', 'voutb', 'ivddb'))
        for j in range(len(TG)): w.writerow([n, m, t, v, f'{TG[j]:.4e}', f'{vi[j]:.5f}', f'{vo[j]:.5f}', f'{-ii[j]:.5e}'])
# ---------- gráfico
NOM = ('tt', 27, 1.2)
fig = plt.figure(figsize=(12.5, 7.6))
gs = fig.add_gridspec(2, 3, height_ratios=[1, 1], hspace=0.42, wspace=0.26)
ax = fig.add_subplot(gs[0, 0])
for n in NETS:
    du, dd, st = D[(n,) + NOM]
    ax.plot(du[du.dtype.names[0]], du['vouta'], color=COL[n], ls=LS[n]); ax.plot(dd[dd.dtype.names[0]], dd['vouta'], color=COL[n], ls=LS[n])
r0, r1 = R[('sch',) + NOM], R[('pex',) + NOM]
ax.set(xlabel='V(IN) (V)', ylabel='V(OUT) (V)', title='a) Transferencia DC (subida y bajada)')
ax.text(0.80, 0.62, f"esq. / PEX\nVT+ {r0['vt_plus_V']*1e3:.1f} / {r1['vt_plus_V']*1e3:.1f} mV\nVT− {r0['vt_minus_V']*1e3:.1f} / {r1['vt_minus_V']*1e3:.1f} mV\n(superpuestas)",
        ha='left', va='center', fontsize=8, color=INK2)
for j, (t0, a, b, tit, key) in enumerate(((TIN_R, -60, 260, 'b) IN ↑ → OUT ↓', 'tphl_ps'), (TIN_F, -60, 260, 'c) IN ↓ → OUT ↑', 'tplh_ps'))):
    ax = fig.add_subplot(gs[0, 1 + j])
    for n in NETS:
        st = D[(n,) + NOM][2]; k = (st['time'] > t0 + a * 1e-12) & (st['time'] < t0 + b * 1e-12)
        if n == 'sch': ax.plot((st['time'][k] - t0) * 1e12, st['vinb'][k], color='#b9b8b2', lw=1.2, zorder=0)
        ax.plot((st['time'][k] - t0) * 1e12, st['voutb'][k], color=COL[n], ls=LS[n])
    ax.set(xlabel='t − 50 % de IN (ps)', ylabel='V (V)' if j == 0 else None, title=tit + ' (10 fF)')
    ax.text(0.97, 0.5 if j == 0 else 0.42, f"{'t_pHL' if j == 0 else 't_pLH'}\n{r0[key]:.1f} → {r1[key]:.1f} ps\n({(r1[key]/r0[key]-1)*100:+.1f} %)",
            transform=ax.transAxes, ha='right', fontsize=8.5, color=INK2)
    ax.text(-55, 0.12 if j == 0 else 1.05, 'IN', color=INK2, fontsize=8)
xs = np.arange(len(GRID)); labels = [f'{t}\n{v}' for (_, t, v) in GRID]
for j, (key, tit, unit) in enumerate((('tphl_ps', 'd) t_pHL en las 18 condiciones', 'ps'), ('tplh_ps', 'e) t_pLH en las 18 condiciones', 'ps'), ('hyst_mV', 'f) Histéresis en las 18 condiciones', 'mV'))):
    ax = fig.add_subplot(gs[1, j])
    for n in NETS:
        y = np.array([R[(n,) + c][key] for c in GRID])
        for g in range(6):   # une solo los 3 VDD de una misma esquina/temperatura
            sl = slice(3 * g, 3 * g + 3)
            ax.plot(xs[sl], y[sl], color=COL[n], ls=LS[n], marker='o', ms=4.5, lw=1.4)
    ax.axvline(8.5, color='#b9b8b2', lw=0.8)
    lo, hi = ax.get_ylim(); ax.set_ylim(lo, hi + 0.16 * (hi - lo))
    ax.set_xticks(xs[::3]); ax.set_xticks(xs[1::3]); ax.set_xticklabels([f'{GRID[i][0]}\n{GRID[i][1]} °C' for i in range(0, 18, 3)], fontsize=7.5)
    ax.set(ylabel=unit, title=tit)
    if j < 2:
        d = [(R[('pex',) + c][key] / R[('sch',) + c][key] - 1) * 100 for c in GRID]
        ax.text(0.02, 0.97, f'PEX − esq.: {min(d):+.1f} … {max(d):+.1f} %', transform=ax.transAxes, va='top', fontsize=8.3, color=INK2)
    else:
        d = [R[('pex',) + c][key] - R[('sch',) + c][key] for c in GRID]
        ax.text(0.02, 0.97, f'PEX − esq.: |Δ| < {max(1e-3, max(abs(x) for x in d)):.3f} mV', transform=ax.transAxes, va='top', fontsize=8.3, color=INK2)
h = [Line2D([], [], color=COL[n], ls=LS[n], lw=2, label=LAB[n]) for n in NETS]
fig.legend(handles=h, loc='upper right', ncol=2, bbox_to_anchor=(0.99, 1.0), fontsize=9)
fig.suptitle('schmitt_m1 · esquemático vs post-layout (PEX)', x=0.01, y=1.0, ha='left', fontsize=12, fontweight='bold', color=INK)
fig.text(0.01, 0.955, 'Fila superior: mos_tt, 27 °C, VDD = 1,2 V. Fila inferior: mos_tt y mos_ss × (−40, 27, 85 °C); en cada grupo de 3 puntos VDD = 1,08 / 1,2 / 1,32 V. '
         'Escalón de entrada de 50 ps, carga 10 fF.', fontsize=8.5, color=INK2)
fig.savefig(f'{DST}/schmitt_pex_vs_sch.png', dpi=160, bbox_inches='tight'); plt.close(fig)
for k, u, a, b, d, rel in SUM: print(f'{k:12s} sch {a[0]:.4g}..{a[1]:.4g}  pex {b[0]:.4g}..{b[1]:.4g}  delta {d[0]:+.3g}..{d[1]:+.3g} (medio {d[2]:+.3g}) {"%" if rel else u}')
