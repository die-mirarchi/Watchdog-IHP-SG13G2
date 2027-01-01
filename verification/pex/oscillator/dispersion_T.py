#!/usr/bin/env python3
"""ΔT de wd_oscillater (PEX frente a esquemático) promediado sobre 8 combinaciones de chgtol y paso máximo.
Una sola corrida repite T con un desvío de ≈ 0,05 µs, comparable al margen que queda contra el criterio de 1 %.
Uso: PDK_ROOT=/foss/pdks python3 dispersion_T.py   (≈ 1 min)   -> resultados/osc_dispersion_T.csv
Las corridas que se traban en el arranque (20 s) o rebotan por un salto del simulador no entran al promedio; se cuentan."""
import csv, os, subprocess, concurrent.futures as cf, statistics as st
import run_osc_pex_vs_sch as r
RES = os.path.join(r.HERE, 'resultados')
VAR = [('1e-16', '0.09u'), ('1e-16', '0.12u'), ('2e-16', '0.1u'), ('3e-16', '0.11u'),
       ('5e-16', '0.09u'), ('5e-16', '0.12u'), ('1e-15', '0.1u'), ('1e-15', '0.11u')]
def T_us(tag, m):
    with open(f'{r.OUT}/{tag}.txt') as fh: H = fh.readline().split(); D = [[float(x) for x in l.split()] for l in fh if l.strip()]
    c, vh, h = H.index('v(x1.vc)'), H.index('v(x1.vh)'), r.CASOS[m][1] / 2
    ts = next(d[0] for d in D if d[0] > 12e-6 and d[c] >= d[vh] - 0.01)            # igual que analyze_osc.py
    F = [a[0] + (b[0] - a[0]) * (h - a[c]) / (b[c] - a[c]) for a, b in zip(D, D[1:]) if a[0] >= ts and a[c] > h >= b[c]]
    k = min(len(F) - 1, 2); return (F[k] - F[0]) / k * 1e6
def periodo(j):
    cq, tm, n, m = j; tag = f'{cq}_{tm[2:-1]}_{n}_{m}'; f = f'{r.OUT}/{tag}.sp'; open(f, 'w').write(r.deck(n, m, tm, tag, cq))
    if os.path.exists(f'{r.OUT}/{tag}.txt'): os.remove(f'{r.OUT}/{tag}.txt')
    with open(f'{r.OUT}/{tag}.log', 'w') as fh:
        try: subprocess.run(['ngspice', '-b', f], stdout=fh, stderr=subprocess.STDOUT, cwd=r.OUT, timeout=20, env={**os.environ, 'OMP_NUM_THREADS': '1'})
        except subprocess.TimeoutExpired: pass
    if not r.complete(tag, m): return 'trabada'
    return 'rebote' if r.rebotes(tag, m) else T_us(tag, m)
if __name__ == '__main__':
    r.OUT = os.path.join(r.HERE, 'out', 'dispersion'); os.makedirs(r.OUT, exist_ok=True)
    J = [(cq, tm, n, m) for m in ('ff', 'tt', 'ss') for n in ('sch', 'pex') for cq, tm in VAR]
    with cf.ThreadPoolExecutor(12) as ex: S = dict(zip(J, ex.map(periodo, J)))
    filas = []
    for m in ('ss', 'tt', 'ff'):
        e = {}
        for n in ('sch', 'pex'):
            v = [S[cq, tm, n, m] for cq, tm in VAR]; ok = [t for t in v if isinstance(t, float)]
            e[n] = (st.mean(ok), st.stdev(ok) / len(ok) ** .5)
            filas.append([m, n, f'{e[n][0]:.3f}', f'{st.stdev(ok):.3f}', len(ok), v.count('rebote'), v.count('trabada'), '', ''])
        (a, ea), (b, eb) = e['pex'], e['sch']
        filas[-1][-2:] = [f'{100 * (a / b - 1):+.3f}', f'{100 * ((ea / a) ** 2 + (eb / b) ** 2) ** .5:.3f}']
    H = ['caso', 'red', 'T_medio_us', 'desvio_us', 'corridas', 'rebotes', 'trabadas', 'dT_pct', 'error_dT_pct']
    with open(f'{RES}/osc_dispersion_T.csv', 'w', newline='') as fh: csv.writer(fh).writerows([H] + filas)
    for x in [H] + filas: print(*x, sep='  ')
