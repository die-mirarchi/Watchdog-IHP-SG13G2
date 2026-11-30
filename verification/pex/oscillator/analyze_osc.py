#!/usr/bin/env python3
"""Analiza out/osc_*.txt (run_osc_pex_vs_sch.py) -> resultados/osc_pex_vs_sch_{metricas,resumen}.csv y el PNG.
Métricas (a partir del arranque = primera vez que VC llega a VH − 10 mV):
  T: promedio de 2 períodos entre bajadas de VC por VDD/2 (VC es una rampa suave, inmune a artefactos del latch)
  duty (fracción en subida de VC), T de CLK (control: debe coincidir con T), arranque, sobrepaso de VC sobre VH y bajo VL,
  ancho de pulsos SET/RST, VH/VL promedio, I_DD promedio sobre 2 períodos exactos.
Uso: python3 analyze_osc.py [out] [resultados] [--graphs DIR]"""
import os, sys, glob, csv, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('--') else os.path.join(HERE, 'out')
RES = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith('--') else os.path.join(HERE, 'resultados')
GR = sys.argv[sys.argv.index('--graphs') + 1] if '--graphs' in sys.argv else None
os.makedirs(RES, exist_ok=True)
CASO = {'ss': 'peor (ss, R/C wcs, −40 °C, 1,08 V)', 'tt': 'típico (tt, 27 °C, 1,2 V)', 'ff': 'mejor (ff, R/C bcs, 85 °C, 1,32 V)'}
def load(f):
    with open(f) as fh: hdr = fh.readline().split()
    d = np.loadtxt(f, skiprows=1); return {h.replace('(', '').replace(')', '').replace('.', '').lower(): d[:, i] for i, h in enumerate(hdr)}
def cross(t, y, thr, rising):
    s = y - thr; i = np.where((s[:-1] < 0) & (s[1:] >= 0))[0] if rising else np.where((s[:-1] > 0) & (s[1:] <= 0))[0]
    return t[i] + (t[i + 1] - t[i]) * (thr - y[i]) / (y[i + 1] - y[i])
def pulses(t, y, thr):
    up, dn = cross(t, y, thr, True), cross(t, y, thr, False)
    return np.array([dn[dn > u][0] - u for u in up if np.any(dn > u)])
def metrics(f):
    d = load(f); t = d['time']; vc, vh, vl = d['vx1vc'], d['vx1vh'], d['vx1vl']
    v = float(os.path.basename(f).split('_')[4].replace('.txt', '')); half = v / 2
    k0 = np.where((t > 12e-6) & (vc >= vh - 0.01))[0]
    if not len(k0): return dict(ok=False, nota='no arranca')
    ts = t[k0[0]]; k = t >= ts
    fall = cross(t[k], vc[k], half, False); rise = cross(t[k], vc[k], half, True)
    if len(fall) < 2: return dict(ok=False, nota='menos de 1 período tras el arranque', tstart_us=ts * 1e6)
    n = min(len(fall) - 1, 2); T = (fall[n] - fall[0]) / n
    r = rise[(rise > fall[0]) & (rise < fall[1])]; duty = (fall[1] - r[0]) / T if len(r) else np.nan
    a, b = fall[0], fall[n]; w = (t >= a) & (t <= b)
    cu = cross(t[w], d['vclk'][w], half, True); Tclk = np.mean(np.diff(cu)) if len(cu) >= 2 else np.nan
    pk = t >= a                                                        # sobrepasos medidos en períodos completos
    ia = -getattr(np, "trapezoid", getattr(np, "trapz", None))(d['ivdd'][w], t[w]) / (b - a)
    ps, pr = pulses(t[pk], d['vx1set'][pk], half), pulses(t[pk], d['vx1rst'][pk], half)
    return dict(ok=True, nper=n, T_us=T * 1e6, duty_pct=duty * 100, Tclk_us=Tclk * 1e6, tstart_us=ts * 1e6,
                dVH_mV=(vc[w].max() - vh[w].mean()) * 1e3, dVL_mV=(vc[w].min() - vl[w].mean()) * 1e3,
                VH_V=vh[w].mean(), VL_V=vl[w].mean(), pwSET_ns=ps.min() * 1e9 if len(ps) else np.nan,
                pwRST_ns=pr.min() * 1e9 if len(pr) else np.nan, IDD_uA=ia * 1e6, tfin_us=t[-1] * 1e6, nota='')
rows = []
for f in sorted(glob.glob(f'{OUT}/osc_*.txt')):
    tag = os.path.basename(f)[:-4]; p = tag.split('_')
    m = metrics(f); m.update(tag=tag, net=p[1], caso=p[2], ctrl=tag.endswith('_t007')); rows.append(m)
KEYS = ['T_us', 'duty_pct', 'Tclk_us', 'tstart_us', 'dVH_mV', 'dVL_mV', 'VH_V', 'VL_V', 'pwSET_ns', 'pwRST_ns', 'IDD_uA']
with open(f'{RES}/osc_pex_vs_sch_metricas.csv', 'w', newline='') as fh:
    w = csv.writer(fh); w.writerow(['tag', 'red', 'caso', 'ok', 'nper'] + KEYS + ['nota'])
    for r in rows: w.writerow([r['tag'], r['net'], r['caso'], r['ok'], r.get('nper', '')] + [f"{r.get(k, np.nan):.6g}" for k in KEYS] + [r.get('nota', '')])
get = lambda net, c, ctrl=False: next((r for r in rows if r['net'] == net and r['caso'] == c and r['ctrl'] == ctrl and r['ok']), None)
ctrl, base = get('sch', 'tt', True), get('sch', 'tt')
ruido = abs(ctrl['T_us'] / base['T_us'] - 1) * 100 if ctrl and base else np.nan
lim = dict(T_us=('rel', 1.0), duty_pct=('abs', 1.0), IDD_uA=('rel', 2.0), VH_V=('abs', 1e-3), VL_V=('abs', 1e-3),
           dVH_mV=('abs', 5.0), dVL_mV=('abs', 5.0), tstart_us=('rel', 5.0))
res = []
with open(f'{RES}/osc_pex_vs_sch_resumen.csv', 'w', newline='') as fh:
    w = csv.writer(fh); w.writerow(['caso', 'metrica', 'sch', 'pex', 'delta', 'unidad_delta', 'criterio', 'ok'])
    for c in ('ss', 'tt', 'ff'):
        s, p = get('sch', c), get('pex', c)
        if not (s and p): w.writerow([c, 'FALTA', '', '', '', '', '', False]); continue
        chk = {'T = 100 µs −22/+26 %': -0.22 <= p['T_us'] / 100 - 1 <= 0.26, 'duty 45–55 %': 45 <= p['duty_pct'] <= 55,
               'arranque ≤ 150 µs': p['tstart_us'] <= 150, 'sobrepaso ≤ 20 mV': abs(p['dVH_mV']) <= 20 and abs(p['dVL_mV']) <= 20,
               'pulsos ≥ 20 ns': min(p['pwSET_ns'], p['pwRST_ns']) >= 20, 'T_CLK = T': abs(p['Tclk_us'] / p['T_us'] - 1) < 0.01}
        spec = all(chk.values()); falla = [k for k, v in chk.items() if not v]
        for k in KEYS:
            typ, L = lim.get(k, (None, None))
            dl = (p[k] / s[k] - 1) * 100 if typ == 'rel' else p[k] - s[k]
            ok = '' if typ is None else abs(dl) <= L
            w.writerow([c, k, f'{s[k]:.6g}', f'{p[k]:.6g}', f'{dl:.4g}', '%' if typ == 'rel' else 'abs', '' if L is None else f'±{L}', ok])
            res.append((c, k, s[k], p[k], dl, ok))
        w.writerow([c, 'especificaciones del banco v4 (PEX)', '', '', '', '', 'T−22/+26 %, duty 45–55 %, arranque ≤150 µs, sobrepaso ≤20 mV, pulsos ≥20 ns, T_CLK=T', spec])
        if falla: w.writerow([c, 'no cumple (PEX)', '', '', '; '.join(falla), '', f"esquemático: T = {s['T_us']:.2f} µs ({100*(s['T_us']/100-1):+.1f} %)", False])
    w.writerow(['tt', 'ruido numérico (|T(0,07 µs)/T(0,1 µs) − 1|, esquemático)', '', '', f'{ruido:.4g}', '%', '', ''])
print(f'ruido numérico de T (esquemático típico, paso 0,1 vs 0,07 µs): {ruido:.4f} %')
for c in ('ss', 'tt', 'ff'):
    s, p = get('sch', c), get('pex', c)
    if s and p:
        print(f"{c}: T sch {s['T_us']:.3f} µs  pex {p['T_us']:.3f} µs  ΔT {100*(p['T_us']/s['T_us']-1):+.3f} %  | duty {s['duty_pct']:.2f}/{p['duty_pct']:.2f} % | "
              f"arranque {s['tstart_us']:.1f}/{p['tstart_us']:.1f} µs | IDD {s['IDD_uA']:.3f}/{p['IDD_uA']:.3f} µA | "
              f"sobrepaso VH {s['dVH_mV']:.1f}/{p['dVH_mV']:.1f} mV, VL {s['dVL_mV']:.1f}/{p['dVL_mV']:.1f} mV | pulsos SET {p['pwSET_ns']:.0f} ns RST {p['pwRST_ns']:.0f} ns")
    else: print(c, 'incompleto:', [(r['tag'], r.get('nota')) for r in rows if r['caso'] == c and not r['ok']])
# gráfico: VC completo (arriba) y un período de CLK (abajo), sch vs pex por caso
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
cs = [c for c in ('ss', 'tt', 'ff') if get('sch', c) and get('pex', c)]
if cs:
    fig, ax = plt.subplots(2, len(cs), figsize=(4.2 * len(cs), 6.2), squeeze=False)
    for j, c in enumerate(cs):
        for net, col, ls in (('sch', '#2b2b2b', '-'), ('pex', '#d1495b', '--')):
            r = get(net, c); d = load(f"{OUT}/{r['tag']}.txt"); t = d['time'] * 1e6
            ax[0, j].plot(t, d['vx1vc'], color=col, ls=ls, lw=1.1, label=f"{net}: T = {r['T_us']:.2f} µs")
            a = r['tstart_us'] + 0.25 * r['T_us']; k = (t > a) & (t < a + 1.05 * r['T_us'])
            ax[1, j].plot(t[k] - a, d['vclk'][k], color=col, ls=ls, lw=1.1, label=net)
        ax[0, j].set(title=CASO[c], xlabel='t (µs)', ylabel='VC (V)'); ax[0, j].legend(fontsize=8, loc='lower right')
        ax[1, j].set(title='CLK, un período desde arranque + T/4', xlabel='t (µs)', ylabel='CLK (V)'); ax[1, j].legend(fontsize=8)
    fig.suptitle(f'wd_oscillater · esquemático vs PEX · ruido numérico de T {ruido:.3f} %', x=0.01, ha='left', fontweight='bold')
    fig.tight_layout(); png = f'{RES}/osc_pex_vs_sch.png'; fig.savefig(png, dpi=130)
    if GR: os.makedirs(GR, exist_ok=True); fig.savefig(f'{GR}/osc_pex_vs_sch.png', dpi=130)
    print('gráfico:', png)
