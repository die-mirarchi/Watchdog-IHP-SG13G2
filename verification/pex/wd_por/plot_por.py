"""Métricas y gráficos de wd_por, esquemático frente a PEX (out/ de run_por_vacask.py). Formato: scripts/plot/wd_style.py.
Uso (Windows): tools\\app\\.venv\\Scripts\\python.exe verification\\pex\\wd_por\\plot_por.py  ->  resultados/*.csv y graphs/wd_por/pex/
  vup, vdn  VDD en el que VOK (salida del Schmitt) cruza VDD/2 en la rampa de 1 ms, subiendo y bajando
  tdel      de VOK a POR_RAW_N en la rampa de 1 µs (carga de DELAY); tdel2, lo mismo después del corte de 10 µs
  tlow      del regreso de VDD después del corte (VDD/2 nominal) a la liberación: ancho útil del reinicio
  tres      caída de VDD hasta 80 mV por debajo de vdn: desde que VDD cruza vdn hasta la aserción de POR_RAW_N
  delta_sin_C: la misma diferencia con el extraído sin capacidades, o sea solo por partir los resistores en tramos
  idd       corriente media con VDD fija;  blip  máximo de POR_RAW_N antes de liberar, en la rampa lenta"""
import csv, os, sys, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(H + '/../../..'); sys.path.insert(0, ROOT + '/scripts/plot')
import wd_style as wd
G = ROOT + '/graphs/wd_por/pex'; os.makedirs(H + '/resultados', exist_ok=True)


def load(tag):
    f = f'{H}/out/{tag}.txt'
    with open(f) as fh: names = fh.readline().split()
    return dict(zip(names, np.loadtxt(f, skiprows=1).T))


def cross(t, y, up):
    """Instantes en los que y cruza cero, interpolados."""
    i = np.where((y[:-1] < 0) & (y[1:] >= 0) if up else (y[:-1] > 0) & (y[1:] <= 0))[0]
    return t[i] - y[i] * (t[i + 1] - t[i]) / (y[i + 1] - y[i])


def ramp(tag):
    d = load(tag); t, v = d['time'], d['vdd']
    up = [x for x in cross(t, d['vok'] - v / 2, True) if x < 1.1e-3 and np.interp(x, t, v) > .3]
    dn = [x for x in cross(t, d['vok'] - v / 2, False) if x > 1.1e-3 and np.interp(x, t, v) > .3]
    rel = [x for x in cross(t, d['por'] - v / 2, True) if x < 1.1e-3 and np.interp(x, t, v) > .3]
    w = (t > 1.05e-3) & (t < 1.2e-3); s = np.trapezoid(-d['ivdd'][w], t[w]) / (t[w][-1] - t[w][0])
    m = dict(vup=np.interp(up[-1], t, v), vdn=np.interp(dn[0], t, v), idd=s * 1e6, n_up=len(up), n_dn=len(dn),
             blip=d['por'][t < rel[-1] - 1e-6].max() * 1e3)
    m['hys'] = m['vup'] - m['vdn']
    return m


def fast(tag, vdn):
    d = load(tag); t, v = d['time'], d['vdd']; n = {}
    for k, a, b in (('tdel', 5e-6, 30e-6), ('tdel2', 41e-6, 60e-6)):
        w = (t > a) & (t < b); vo, po = (cross(t[w], (d[s] - v / 2)[w], True) for s in ('vok', 'por')); n[k] = (po[-1] - vo[-1]) * 1e6
    w = (t > 35e-6) & (t < 59e-6)
    n['tlow'] = (cross(t[w], (d['por'] - v / 2)[w], True)[-1] - cross(t[w], v[w] - v.max() / 2, True)[0]) * 1e6
    w = (t > 60e-6) & (t < 71e-6)
    n['tres'] = (cross(t[w], (d['por'] - v / 2)[w], False)[0] - cross(t[w], v[w] - vdn, False)[0]) * 1e6
    return n


C = ('ss', 'tt', 'ff'); COND = ('ss, −40 °C\n1.08 V', 'tt, 27 °C\n1.20 V', 'ff, 85 °C\n1.32 V')
M = {(n, c, q): {**(m := ramp(f'rampa_{n}_{c}_{q}')), **fast(f'rapido_{n}_{c}_{q}', m['vdn'])} for n in ('sch', 'pex', 'dev') for c in C for q in ('a' if n == 'dev' else 'abc')}
KEYS = [('vup', 'V', 4), ('vdn', 'V', 4), ('hys', 'V', 4), ('tdel', 'µs', 4), ('tdel2', 'µs', 4), ('tlow', 'µs', 4), ('tres', 'µs', 4),
        ('idd', 'µA', 4), ('blip', 'mV', 1)]
rows = [['caso', 'metrica', 'unidad', 'sch', 'pex', 'delta', 'delta_pct', 'delta_sin_C', 'ruido_numerico']]
for c in C:
    for k, u, nd in KEYS:
        a, b = M['sch', c, 'a'][k], M['pex', c, 'a'][k]
        noise = max(abs(M[n, c, q][k] - M[n, c, 'a'][k]) for n in ('sch', 'pex') for q in 'bc')
        rows.append([c, k, u, f'{a:.{nd}f}', f'{b:.{nd}f}', f'{b - a:+.{nd + 1}f}', f'{100 * (b / a - 1):+.2f}', f'{M["dev", c, "a"][k] - a:+.{nd + 1}f}', f'{noise:.{nd + 1}f}'])
with open(H + '/resultados/por_pex_vs_sch.csv', 'w', newline='', encoding='utf-8') as fh: csv.writer(fh).writerows(rows)
for r in rows: print('  '.join(f'{x:>10s}' for x in r))
names = [f'{m}_{t}_{r}' for m in ('tt', 'ss', 'ff', 'sf', 'fs') for t in ('m40', '27', '85') for r in ('typ', 'wcs', 'bcs')]
E = {(n, c): ramp(f'rampa_{n}_{c}_a') for n in ('sch', 'pex') for c in names}
with open(H + '/resultados/por_45_esquinas.csv', 'w', newline='', encoding='utf-8') as fh:
    w = csv.writer(fh); w.writerow(['esquina', 'vup_sch', 'vup_pex', 'vdn_sch', 'vdn_pex', 'idd_sch_uA', 'idd_pex_uA'])
    for c in names: w.writerow([c] + [f'{E[n, c][k]:.5f}' for k in ('vup', 'vdn', 'idd') for n in ('sch', 'pex')])
for k in ('vup', 'vdn', 'hys', 'idd'):
    a, b = (np.array([E[n, c][k] for c in names]) for n in ('sch', 'pex'))
    print(f'45 esquinas {k}: sch {a.min():.3f}…{a.max():.3f}  pex {b.min():.3f}…{b.max():.3f}  delta {1e3 * (b - a).min():+.2f}…{1e3 * (b - a).max():+.2f} (×1e-3)')
print('una sola conmutación por rampa:', all(x['n_up'] == x['n_dn'] == 1 for x in (*M.values(), *E.values())))

# ---------------- gráficos
S, P = load('rampa_sch_tt_a'), load('rampa_pex_tt_a')
f, a = wd.fig()
for up in (True, False):
    xy = []
    for d in (S, P):
        w = d['time'] < 1.1e-3 if up else d['time'] > 1.1e-3
        xy += [d['vdd'][w], d['por'][w]]
    wd.pair(a, *xy, n=9, label=up)
for k, s, ha, dx in (('vup', 'rising', 'left', .02), ('vdn', 'falling', 'right', -.02)):
    x = M['pex', 'tt', 'a'][k]; a.text(x + dx, .30, f'{s}\n{x:.3f} V', ha=ha, va='center', fontsize=8)
a.set(xlabel='VDD (V)', ylabel='POR_RAW_N (V)', xlim=(0, 1.2), ylim=(-.05, 1.45)); a.legend(loc='upper left'); wd.save(f, G, 'por_hysteresis')

S, P = load('rapido_sch_tt_a'), load('rapido_pex_tt_a')
sig = (('vdd', 'VDD'), ('vd', 'VD'), ('x', 'X'), ('delay', 'DELAY'), ('por', 'POR_RAW_N'))
f, ax = wd.stack([s for _, s in sig], figsize=(6.6, 4.2))
for a, (k, _) in zip(ax, sig):
    a.plot(S['time'] * 1e6, S[k], color=wd.RED, label='Schematic'); a.plot(P['time'] * 1e6, P[k], color=wd.BLUE, ls='--', label='Post-layout (PEX)')
    a.set_ylim(-.15, .85 if k == 'vd' else 1.45); a.set_yticks([0, .6] if k == 'vd' else [0, 1.2]); a.set_xlim(0, 85)
ax[0].legend(loc='lower center', bbox_to_anchor=(.5, 1.0), ncol=2); ax[-1].set_xlabel('Time (µs)'); wd.save(f, G, 'por_transient')

f, a = wd.fig()
for k in ('delay', 'por'):
    xy = []
    for d in (S, P):
        w = (d['time'] > 5e-6) & (d['time'] < 9e-6); xy += [(d['time'][w] - 5e-6) * 1e6, d[k][w]]
    wd.pair(a, *xy, n=10, label=k == 'delay')
a.text(1.05, .62, 'DELAY', fontsize=8, ha='right'); a.text(2.35, .25, 'POR_RAW_N', fontsize=8)
a.set(xlabel='Time from VDD ramp start (µs)', ylabel='Voltage (V)', xlim=(0, 4), ylim=(-.05, 1.6)); a.legend(loc='upper left', ncol=2, columnspacing=1)
wd.save(f, G, 'por_release')

for k, lab, name in (('vup', 'Rising threshold (V)', 'vth_rise'), ('vdn', 'Falling threshold (V)', 'vth_fall'),
                     ('tdel', 'Release delay (µs)', 'tdelay'), ('idd', 'Supply current (µA)', 'idd')):
    f, a = wd.fig(); wd.corners(a, *[[M[n, c, 'a'][k] for c in C] for n in ('sch', 'pex')], COND, lab, '{:.3f}'); wd.save(f, G, 'por_' + name)

f, a = wd.fig(6.6, 2.7); o = sorted(names, key=lambda c: E['sch', c]['vup']); x = np.arange(len(o))
for k in ('vup', 'vdn'):
    lb = k == 'vup'
    a.plot(x, [E['sch', c][k] for c in o], ls='none', marker='D', ms=3.4, color=wd.RED, label='Schematic' if lb else None)
    a.plot(x, [E['pex', c][k] for c in o], ls='none', marker='s', ms=6.0, mfc='none', mew=.9, color=wd.BLUE, label='Post-layout (PEX)' if lb else None)
a.axhline(1.08, color=wd.GRAY, lw=.9, ls='--'); a.text(.5, 1.095, 'Minimum VDD, 1.08 V', fontsize=8, color=wd.GRAY)
a.text(30, .93, 'rising', fontsize=8, ha='right'); a.text(33, .60, 'falling', fontsize=8)
a.set(xlabel='PVT corner (5 MOS × 3 T × 3 R), sorted by rising threshold', ylabel='Threshold (V)', xlim=(-1, 45), ylim=(.3, 1.2))
a.legend(loc='lower right'); wd.save(f, G, 'por_vth_45')
