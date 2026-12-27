#!/usr/bin/env python3
"""Analiza out/cm_*.txt (run_clkmon_pex_vs_sch.py) -> resultados/clkmon_pex_vs_sch_{metricas,resumen}.csv y las figuras.
Métricas (los flancos de CLK salen del mismo generador que el banco):
  det0 / det1: detección con CLK detenido en 0 (desde 1,5 ms) y en 1 (desde 7,5 ms): desde el último flanco hasta que
              CLK_LOST cruza VDD/2 en subida.
  rel0 / rel1: liberación: desde el primer flanco al reanudar (≈ 6 ms y ≈ 12 ms) hasta que CLK_LOST cruza VDD/2 en bajada.
  VAmax / VBmax: máximo de V(A) y V(B) con reloj (0,3 ms–último flanco de cada ventana): margen contra falsa detección.
  falsa: máximo de CLK_LOST con reloj (ventanas 0,2–1,5 ms y desde 70 µs después de reanudar).
  VG: V(G) media e IDD: corriente media, ambas en 0,5–1,5 ms.
Funcional (como wd_clkmon_pvt.py): det0 y det1 en 185–2500 µs, sin falsa detección, CLK_LOST alto antes de reanudar y
liberado al reanudar.
Uso: python3 analyze_clkmon.py [out] [resultados] [--graphs DIR]"""
import os, sys, glob, csv, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from run_clkmon_pex_vs_sch import clk_edges, CASOS
OUT = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('--') else os.path.join(HERE, 'out')
RES = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith('--') else os.path.join(HERE, 'resultados')
GR = sys.argv[sys.argv.index('--graphs') + 1] if '--graphs' in sys.argv else os.path.join(HERE, '..', '..', '..', 'graphs', 'wd_clkmon', 'pex')
os.makedirs(RES, exist_ok=True)
CASO = {'ss': 'lento (ss, R/C wcs, −40 °C, 1,08 V)', 'tt': 'típico (tt, 27 °C, 1,2 V)', 'ff': 'rápido (ff, R/C bcs, 85 °C, 1,32 V)'}
E = np.array(clk_edges())
LAST1, LAST2 = E[E < 1.5e-3].max(), E[E < 7.5e-3].max()
RES1, RES2 = E[E > 6e-3].min(), E[E > 12e-3].min()
TRAPZ = getattr(np, 'trapezoid', getattr(np, 'trapz', None))
def load(f):
    with open(f) as fh: hdr = fh.readline().split()
    d = np.loadtxt(f, skiprows=1); return {h.replace('(', '').replace(')', '').replace('.', '').lower(): d[:, i] for i, h in enumerate(hdr)}
def cross(t, y, thr, rising):
    s = y - thr; i = np.where((s[:-1] < 0) & (s[1:] >= 0))[0] if rising else np.where((s[:-1] > 0) & (s[1:] <= 0))[0]
    return t[i] + (t[i + 1] - t[i]) * (thr - y[i]) / (y[i + 1] - y[i])
def first_after(x, t0, t1):
    x = x[(x > t0) & (x < t1)]; return x[0] if len(x) else np.nan
def win(t, a, b): return (t >= a) & (t <= b)
def metrics(f):
    tag = os.path.basename(f)[:-4]; v = float(tag.split('_')[4]); half = v / 2
    d = load(f); t = d['time']; cl, va, vb = d['vclk_lost'], d['vx1a'], d['vx1b']
    if t[-1] < 13e-3 - 1e-6: return dict(ok=False, nota=f'termina en {t[-1]*1e3:.3f} ms')
    up, dn = cross(t, cl, half, True), cross(t, cl, half, False)
    det0 = first_after(up, 1.5e-3, 6e-3) - LAST1; det1 = first_after(up, 7.5e-3, 12e-3) - LAST2
    rel0 = first_after(dn, RES1, 7.5e-3) - RES1; rel1 = first_after(dn, RES2, 13e-3) - RES2
    w1, w2 = win(t, 0.3e-3, LAST1), win(t, 6.3e-3, LAST2)
    falsa = max(cl[win(t, 0.2e-3, 1.5e-3)].max(), cl[win(t, RES1 + 70e-6, 7.5e-3)].max(), cl[win(t, RES2 + 70e-6, 13e-3)].max())
    wa = win(t, 0.5e-3, 1.5e-3)
    s0 = np.interp(RES1 - 0.1e-3, t, cl); s1 = np.interp(RES2 - 0.1e-3, t, cl)
    m = dict(ok=True, det0_us=det0 * 1e6, det1_us=det1 * 1e6, rel0_us=rel0 * 1e6, rel1_us=rel1 * 1e6,
             VAmax_mV=max(va[w1].max(), va[w2].max()) * 1e3, VBmax_mV=max(vb[w1].max(), vb[w2].max()) * 1e3,
             falsa_V=falsa, VG_V=d['vx1g'][wa].mean(), IDD_nA=-TRAPZ(d['ivdd'][wa], t[wa]) / 1e-3 * 1e9, nota='')
    m['funcional'] = bool(185 < m['det0_us'] < 2500 and 185 < m['det1_us'] < 2500 and falsa < half and s0 > half and s1 > half
                          and np.isfinite(rel0) and np.isfinite(rel1))
    return m
rows = []
for f in sorted(glob.glob(f'{OUT}/cm_*.txt')):
    tag = os.path.basename(f)[:-4]; p = tag.split('_')
    m = metrics(f); m.update(tag=tag, net=p[1], caso=p[2], ctrl=tag.endswith('_t03')); rows.append(m)
KEYS = ['det0_us', 'det1_us', 'rel0_us', 'rel1_us', 'VAmax_mV', 'VBmax_mV', 'falsa_V', 'VG_V', 'IDD_nA']
with open(f'{RES}/clkmon_pex_vs_sch_metricas.csv', 'w', newline='') as fh:
    w = csv.writer(fh); w.writerow(['tag', 'red', 'caso', 'ok', 'funcional'] + KEYS + ['nota'])
    for r in rows: w.writerow([r['tag'], r['net'], r['caso'], r['ok'], r.get('funcional', '')] + [f"{r.get(k, np.nan):.6g}" for k in KEYS] + [r.get('nota', '')])
get = lambda net, c, ctrl=False: next((r for r in rows if r['net'] == net and r['caso'] == c and r['ctrl'] == ctrl and r['ok']), None)
ctrl, base = get('sch', 'tt', True), get('sch', 'tt')
ruido = max(abs(ctrl[k] / base[k] - 1) * 100 for k in ('det0_us', 'det1_us')) if ctrl and base else np.nan
# Criterios PEX − esquemático. Esperado: C de A/B ≈ +2,7 % (≈ 10,7 fF sobre ≈ 0,39 pF) -> detección ≈ +2–3 %.
lim = dict(det0_us=('rel', 5.0), det1_us=('rel', 5.0), rel0_us=('abs', 1.0), rel1_us=('abs', 1.0),
           VAmax_mV=('rel', 5.0), VBmax_mV=('rel', 5.0), VG_V=('abs', 2e-3), IDD_nA=('rel', 2.0))
UNI = {'VAmax_mV', 'VBmax_mV'}     # unilateral: que baje en el PEX da más margen contra falsa detección; solo falla si sube
with open(f'{RES}/clkmon_pex_vs_sch_resumen.csv', 'w', newline='') as fh:
    w = csv.writer(fh); w.writerow(['caso', 'metrica', 'sch', 'pex', 'delta', 'unidad_delta', 'criterio', 'ok'])
    for c in CASOS:
        s, p = get('sch', c), get('pex', c)
        if not (s and p): w.writerow([c, 'FALTA', '', '', '', '', '', False]); continue
        for k in KEYS:
            typ, L = lim.get(k, (None, None))
            dl = (p[k] / s[k] - 1) * 100 if typ == 'rel' else p[k] - s[k]
            ok = '' if typ is None else bool(dl <= L if k in UNI else abs(dl) <= L)
            w.writerow([c, k, f'{s[k]:.6g}', f'{p[k]:.6g}', f'{dl:.4g}', '%' if typ == 'rel' else 'abs', '' if L is None else (f'≤ +{L}' if k in UNI else f'±{L}'), ok])
        w.writerow([c, 'funcional (PEX)', '', '', '', '', 'det 185–2500 µs, sin falsa detección, alto al detener, liberado al reanudar', p['funcional']])
    w.writerow(['tt', 'ruido numérico (máx |det(0,3 µs)/det(0,5 µs) − 1|, esquemático)', '', '', f'{ruido:.4g}', '%', '', ''])
print(f'ruido numérico de la detección (esquemático típico, paso 0,5 vs 0,3 µs): {ruido:.4f} %')
for c in CASOS:
    s, p = get('sch', c), get('pex', c)
    if s and p:
        print(f"{c}: det0 {s['det0_us']:.1f}/{p['det0_us']:.1f} µs ({100*(p['det0_us']/s['det0_us']-1):+.2f} %) | det1 {s['det1_us']:.1f}/{p['det1_us']:.1f} µs "
              f"({100*(p['det1_us']/s['det1_us']-1):+.2f} %) | VA,VB máx {s['VAmax_mV']:.1f},{s['VBmax_mV']:.1f}/{p['VAmax_mV']:.1f},{p['VBmax_mV']:.1f} mV | "
              f"VG {s['VG_V']*1e3:.1f}/{p['VG_V']*1e3:.1f} mV | IDD {s['IDD_nA']:.1f}/{p['IDD_nA']:.1f} nA | funcional sch {s['funcional']} pex {p['funcional']}")
    else: print(c, 'incompleto:', [(r['tag'], r.get('nota')) for r in rows if r['caso'] == c and not r['ok']])
# Figuras con el formato de la sección Results de «entrevista» (PDF y PNG)
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'scripts', 'plot'))
import wd_style as wd
if all(get(n, c) for n in ('sch', 'pex') for c in CASOS):
    cs = ('ss', 'tt', 'ff')
    f, a = wd.fig()
    wd.corners(a, [get('sch', c)['det0_us'] for c in cs], [get('pex', c)['det0_us'] for c in cs],
               ['ss, R/C max\n−40 °C, 1.08 V', 'tt, R/C typ\n27 °C, 1.2 V', 'ff, R/C min\n85 °C, 1.32 V'], 'Detection time (µs)')
    wd.save(f, GR, 'clkmon_det')
    s, p = (load(f"{OUT}/{get(n, 'tt')['tag']}.txt") for n in ('sch', 'pex'))
    f, a = wd.fig()
    t0, t1 = 1.2, 2.4
    ck = [(0.0, 0.0)] + [(e * 1e3, i % 2) for i, e in enumerate(E, 1) if e < 1.5e-3]
    lv = [y for x, y in ck if x <= t0][-1]
    ck = [(t0, lv)] + [q for q in ck if q[0] > t0] + [(t1, ck[-1][1])]
    a.step([x for x, _ in ck], [1.48 + 0.25 * y for _, y in ck], where='post', color=wd.GRAY, lw=0.9)
    ms, mp = win(s['time'], t0 * 1e-3, t1 * 1e-3), win(p['time'], t0 * 1e-3, t1 * 1e-3)
    wd.pair(a, s['time'][ms] * 1e3, s['vx1a'][ms], p['time'][mp] * 1e3, p['vx1a'][mp], 10)
    a.plot(s['time'][ms] * 1e3, s['vclk_lost'][ms], color=wd.RED)
    a.plot(p['time'][mp] * 1e3, p['vclk_lost'][mp], color=wd.BLUE, ls='--')
    a.axvline(1.5, color='k', ls=':', lw=0.7)
    a.text(1.56, 1.6, 'CLK', color=wd.GRAY, va='center', fontsize=8)
    a.text(2.38, 1.25, 'CLK_LOST', ha='right', fontsize=8)
    a.text(1.97, 0.45, r'V$_A$', fontsize=8)
    a.set(xlim=(t0, t1), ylim=(-0.05, 1.82), xlabel='Time (ms)', ylabel='Voltage (V)')
    a.legend(loc='upper left', bbox_to_anchor=(0, 0.75))
    wd.save(f, GR, 'clkmon_wave')
