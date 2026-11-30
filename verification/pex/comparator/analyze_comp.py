#!/usr/bin/env python3
"""comp_sup / comp_inf: post-proceso esquemático vs PEX. Uso: python3 analyze_comp.py out resultados [--tres]
  por defecto mos_tt × 3 T × 3 VDD; --tres: peor (ss/wcs, −40 °C, 1,08 V), típico (tt, 27 °C, 1,2 V), mejor (ff/bcs, 85 °C, 1,32 V)
vd = V(VP) − V(VN); OUT sube con vd > 0. Métricas por condición:
  thr_dc_mV   umbral estático (barrido DC, OUT = VDD/2 subiendo)
  err_up_mV   error de subida en la rampa de 5,5 mV/µs (pendiente de los bancos del .sch)
  err_dn_mV   error de bajada en la rampa
  tplh_ns     retardo vd −20 → +20 mV a OUT = VDD/2 (10 fF)
  tphl_ns     retardo vd +20 → −20 mV
  iq_uA       consumo del comparador (sin bias) con OUT en bajo"""
import sys, os, itertools, csv
import numpy as np
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
OUT, DST = sys.argv[1], sys.argv[2]; os.makedirs(DST, exist_ok=True)
COMPS = ['comp_sup', 'comp_inf']; NETS = ['sch', 'pex']
TRES = '--tres' in sys.argv
GRID = [('ss', -40, 1.08), ('tt', 27, 1.2), ('ff', 85, 1.32)] if TRES else list(itertools.product(['tt'], [-40, 27, 85], [1.08, 1.2, 1.32]))
NOM = ('tt', 27, 1.2)
GRUPOS = [slice(0, 3)] if TRES else [slice(3 * q, 3 * q + 3) for q in range(3)]
XLAB = ['peor\nss · −40 °C · 1,08 V', 'típico\ntt · 27 °C · 1,2 V', 'mejor\nff · 85 °C · 1,32 V'] if TRES else [f'{t} °C' for t in (-40, 27, 85)]
COL = {'sch': '#2a78d6', 'pex': '#eb6834'}; LS = {'sch': '-', 'pex': (0, (4, 2))}
LAB = {'sch': 'Esquemático', 'pex': 'PEX (R+C, magic)'}
SURF, INK, INK2, GR = '#fcfcfb', '#0b0b0b', '#52514e', '#e4e3df'
plt.rcParams.update({'figure.facecolor': SURF, 'axes.facecolor': SURF, 'savefig.facecolor': SURF, 'axes.edgecolor': '#b9b8b2',
    'axes.labelcolor': INK2, 'xtick.color': INK2, 'ytick.color': INK2, 'axes.grid': True, 'grid.color': GR, 'grid.linewidth': 0.6,
    'axes.spines.top': False, 'axes.spines.right': False, 'font.size': 9.5, 'axes.titlesize': 10, 'axes.titleweight': 'bold',
    'axes.titlecolor': INK, 'legend.frameon': False, 'lines.linewidth': 2})
def ld(c, n, m, t, v, k):
    a = np.genfromtxt(f'{OUT}/{c}_{n}_{m}_{t}_{v}_{k}.txt', names=True)
    return {nm: a[nm] for nm in a.dtype.names}, a.dtype.names[0]
def cross(x, y, lvl, rising, xmin=-np.inf):
    s = (y - lvl) if rising else (lvl - y)
    for i in range(1, len(x)):
        if x[i] >= xmin and s[i - 1] < 0 <= s[i]:
            return x[i - 1] + (x[i] - x[i - 1]) * (-s[i - 1]) / (s[i] - s[i - 1])
    return np.nan
def interp_at(x, y, x0):
    return float(np.interp(x0, x, y))
def metrics(c, n, m, t, v):
    dc, xd = ld(c, n, m, t, v, 'dc'); rp, _ = ld(c, n, m, t, v, 'rampa')
    # escalón: si existe la repetición con flancos de 10 ns (*_escalon10) se usa esa; cada retardo que falte ahí
    # (simulación abortada antes del flanco) se toma del escalón de 1 ns. El flanco cambia el retardo < 1 %.
    ks = [k for k in ('escalon10', 'escalon') if os.path.exists(f'{OUT}/{c}_{n}_{m}_{t}_{v}_{k}.txt')]
    h = v / 2
    r = dict(thr_dc_mV=cross(dc[xd], dc['vout'], h, True) * 1e3, iq_uA=abs(dc['ivddc'][0]) * 1e6)
    vd = rp['vvp'] - rp['vvn']
    tu = cross(rp['time'], rp['vout'], h, True, 2e-6); td = cross(rp['time'], rp['vout'], h, False, 5.636e-6)
    r['err_up_mV'] = interp_at(rp['time'], vd, tu) * 1e3; r['err_dn_mV'] = interp_at(rp['time'], vd, td) * 1e3
    r['tplh_ns'] = r['tphl_ns'] = np.nan; fl = []; st = None
    for k in ks:                                                  # retardo desde el cruce por cero de vd (mitad del flanco)
        a, _ = ld(c, n, m, t, v, k); sv = a['vvp'] - a['vvn']; st = st if st is not None else a
        for key, ri, t0, xm in (('tplh_ns', True, 1.9e-6, 2e-6), ('tphl_ns', False, 5.9e-6, 6e-6)):
            if np.isnan(r[key]):
                d = (cross(a['time'], a['vout'], h, ri, xm) - cross(a['time'], sv, 0.0, ri, t0)) * 1e9
                if np.isfinite(d): r[key] = d; fl.append(f'{key[:4]}:{k}')
    r['flanco'] = ' '.join(fl)
    r['ok'] = bool(all(np.isfinite([x for x in r.values() if not isinstance(x, str)])) and abs(r['thr_dc_mV']) < 10 and abs(r['err_up_mV']) < 15)
    return r, (dc, xd, rp, st)
R, D = {}, {}
for c in COMPS:
    for n in NETS:
        for g in GRID: R[(c, n) + g], D[(c, n) + g] = metrics(c, n, *g)
K = [('thr_dc_mV', 'mV', False), ('err_up_mV', 'mV', False), ('err_dn_mV', 'mV', False),
     ('tplh_ns', 'ns', True), ('tphl_ns', 'ns', True), ('iq_uA', 'µA', True)]
with open(f'{DST}/comp_pex_vs_sch_metricas.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['celda', 'mos', 'T_C', 'VDD_V'] + [f'{k}_{s}' for k, _, _ in K for s in ('sch', 'pex', 'delta')] + ['ok_sch', 'ok_pex'])
    for c in COMPS:
        for g in GRID:
            row = [c] + list(g)
            for k, _, rel in K:
                a, b = R[(c, 'sch') + g][k], R[(c, 'pex') + g][k]
                row += [f'{a:.6g}', f'{b:.6g}', f'{((b / a - 1) * 100 if rel else b - a):.4g}']
            w.writerow(row + [R[(c, 'sch') + g]['ok'], R[(c, 'pex') + g]['ok']])
SUM = []
for c in COMPS:
    for k, u, rel in K:
        a = np.array([R[(c, 'sch') + g][k] for g in GRID]); b = np.array([R[(c, 'pex') + g][k] for g in GRID])
        d = (b / a - 1) * 100 if rel else b - a
        SUM.append((c, k, u, a.min(), a.max(), b.min(), b.max(), d.min(), d.max(), float(d.mean()), '%' if rel else u))
with open(f'{DST}/comp_pex_vs_sch_resumen.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['celda', 'metrica', 'unidad', 'sch_min', 'sch_max', 'pex_min', 'pex_max', 'delta_min', 'delta_max', 'delta_medio', 'delta_en'])
    for r in SUM: w.writerow([r[0], r[1], r[2]] + [f'{x:.5g}' for x in r[3:10]] + [r[10]])
with open(f'{DST}/comp_pex_vs_sch_curvas.csv', 'w', newline='') as f:     # curvas nominales (27 °C, 1,2 V)
    w = csv.writer(f); w.writerow(['celda', 'netlist', 'prueba', 'x', 'vd_V', 'OUT_V'])
    for c in COMPS:
        for n in NETS:
            dc, xd, rp, st = D[(c, n) + NOM]
            for j in range(len(dc[xd])): w.writerow([c, n, 'dc', f'{dc[xd][j]:.6f}', f'{dc[xd][j]:.6f}', f'{dc["vout"][j]:.5f}'])
            for nm, a in (('rampa', rp), ('escalon', st)):
                for j in range(0, len(a['time']), 2 if nm == 'rampa' else 4):
                    w.writerow([c, n, nm, f'{a["time"][j]:.4e}', f'{a["vvp"][j] - a["vvn"][j]:.6f}', f'{a["vout"][j]:.5f}'])
# ---------------- figura
fig = plt.figure(figsize=(12.5, 7.6)); gs = fig.add_gridspec(2, 3, hspace=0.48, wspace=0.30)
TIT = {'comp_sup': 'comp_sup', 'comp_inf': 'comp_inf'}
for j, c in enumerate(COMPS):                                   # a, b) escalón nominal
    ax = fig.add_subplot(gs[0, j])
    for n in NETS:
        st = D[(c, n) + NOM][3]; ax.plot((st['time'] - 2e-6) * 1e9, st['vout'], color=COL[n], ls=LS[n])
    tl = [R[(c, n) + NOM]['tplh_ns'] for n in NETS]
    ax.set(xlim=(-50, max(tl) * 2.2 + 50), xlabel='t − t_escalón (ns)', ylabel='OUT (V)',
           title=f'{"ab"[j]}) {TIT[c]}: escalón vd −20 → +20 mV')
    ax.text(0.97, 0.12, f't_pLH: {tl[0]:.0f} / {tl[1]:.0f} ns\n(esq. / PEX)', transform=ax.transAxes, ha='right', fontsize=8.3, color=INK2)
ax = fig.add_subplot(gs[0, 2])                                  # c) DC nominal (zoom alrededor del umbral)
for c, mk in zip(COMPS, ('', '')):
    for n in NETS:
        dc, xd, _, _ = D[(c, n) + NOM]; ax.plot(dc[xd] * 1e3, dc['vout'], color=COL[n], ls=LS[n], lw=1.6 if c == 'comp_inf' else 2.2)
th = [R[(c, n) + NOM]['thr_dc_mV'] for c in COMPS for n in NETS]
ax.set(xlim=(min(th) - 0.5, max(th) + 1.9), xlabel='vd = VP − VN (mV)', ylabel='OUT (V)', title='c) Barrido DC (27 °C, 1,2 V)')
ax.text(0.97, 0.55, 'umbral esq. / PEX\n' + '\n'.join(f"{c}: {R[(c, 'sch') + NOM]['thr_dc_mV']:+.2f} / {R[(c, 'pex') + NOM]['thr_dc_mV']:+.2f} mV" for c in COMPS)
        + '\n(trazo grueso: comp_sup)', transform=ax.transAxes, fontsize=8, color=INK2, va='top', ha='right')
xs = np.arange(len(GRID))
for j, (k, tit, un) in enumerate((('err_up_mV', 'd) Error de subida (rampa 5,5 mV/µs)', 'mV'), ('tplh_ns', 'e) t_pLH (vd ±20 mV, 10 fF)', 'ns'), ('tphl_ns', 'f) t_pHL', 'ns'))):
    ax = fig.add_subplot(gs[1, j])
    for c, mk in zip(COMPS, ('o', 's')):
        for n in NETS:
            y = np.array([R[(c, n) + g][k] for g in GRID])
            for sl in GRUPOS: ax.plot(xs[sl], y[sl], color=COL[n], ls=LS[n], marker=mk, ms=4.2, lw=1.3)
    ax.set_xticks(xs if TRES else xs[1::3]); ax.set_xticklabels(XLAB, fontsize=7.5 if TRES else 8)
    lo, hi = ax.get_ylim(); ax.set_ylim(lo, hi + 0.25 * (hi - lo)); ax.set(ylabel=un, title=tit)
    txt = []
    for c in COMPS:
        a = np.array([R[(c, 'sch') + g][k] for g in GRID]); b = np.array([R[(c, 'pex') + g][k] for g in GRID])
        d, u = ((b / a - 1) * 100, '%') if un == 'ns' else (b - a, 'mV')
        txt.append(f'{c[5:]}: {d.min():+.2f} … {d.max():+.2f} {u}')
    ax.text(0.02, 0.97, 'PEX − esq.\n' + '\n'.join(txt), transform=ax.transAxes, va='top', fontsize=7.8, color=INK2)
h = [Line2D([], [], color=COL[n], ls=LS[n], lw=2, label=LAB[n]) for n in NETS] + \
    [Line2D([], [], color=INK2, marker=m, ls='none', label=c) for c, m in zip(COMPS, ('o', 's'))]
fig.legend(handles=h, loc='upper right', ncol=4, bbox_to_anchor=(0.99, 1.0), fontsize=9)
fig.suptitle('comp_sup y comp_inf · esquemático vs post-layout (PEX) · ' + ('peor / típico / mejor caso' if TRES else 'mos_tt'), x=0.01, y=1.0, ha='left', fontsize=12, fontweight='bold', color=INK)
fig.text(0.01, 0.955, ('Fila superior: típico (tt, 27 °C, 1,2 V). Fila inferior: peor / típico / mejor caso (MOS + resistor del bias, T, VDD). ' if TRES else
         'Fila superior: 27 °C, VDD = 1,2 V. Fila inferior: −40, 27 y 85 °C; en cada grupo VDD = 1,08 / 1,2 / 1,32 V. ') +
         'Bias de esquemático en ambos casos; 10 fF en OUT.', fontsize=8.5, color=INK2)
fig.savefig(f'{DST}/comp_pex_vs_sch.png', dpi=160, bbox_inches='tight'); plt.close(fig)
for r in SUM: print(f'{r[0]} {r[1]:10s} sch {r[3]:.4g}..{r[4]:.4g}  pex {r[5]:.4g}..{r[6]:.4g}  delta {r[7]:+.4g}..{r[8]:+.4g} (medio {r[9]:+.4g}) {r[10]}')
for c in COMPS: print(c, 'OK sch', sum(R[(c, 'sch') + g]['ok'] for g in GRID), f'/{len(GRID)}  OK pex', sum(R[(c, 'pex') + g]['ok'] for g in GRID), f'/{len(GRID)}')
