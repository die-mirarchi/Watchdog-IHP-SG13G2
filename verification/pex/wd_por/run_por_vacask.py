#!/usr/bin/env python3
"""wd_por en VACASK: esquemático frente a PEX. Usa los modelos de VACASK de la imagen iic-osic-tools (el PDK del repo no los trae).
Uso, en el contenedor: python3 run_por_vacask.py [--jobs N] [--uno]  ->  out/*.txt ; después: plot_por.py
  rampa  VDD 0 → VH en 1 ms, 0,2 ms fijo, VH → 0 en 1 ms: umbrales, histéresis y consumo.
         3 casos principales (lento, típico, rápido) y 45 esquinas (5 MOS × 3 T × 3 R) con VH = 1,2 V.
  rapido rampa de 1 µs en t = 5 µs, corte a 0 V de 10 µs en t = 30 µs (flancos de 1 µs) y caída de 10 µs en t = 60 µs
         hasta 80 mV por debajo del umbral de bajada.
Los casos principales se repiten con otro método de integración y otro paso para medir el ruido numérico."""
import os, re, subprocess, sys, time, concurrent.futures as cf, numpy as np
sys.path.append('/foss/tools/vacask/lib/vacask/python')
os.environ.setdefault('PDK_ROOT', '/foss/pdks'); os.environ.setdefault('PDK', 'ihp-sg13g2')
H = os.path.dirname(os.path.abspath(__file__)); OUT = H + '/out'
TOML = os.environ['PDK_ROOT'] + '/ihp-sg13g2/libs.tech/vacask/.vacaskrc.toml'
#         MOS   T    VDD   R      C
MAIN = {'ss': ('ss', -40, 1.08, 'wcs', 'wcs'), 'tt': ('tt', 27, 1.20, 'typ', 'typ'), 'ff': ('ff', 85, 1.32, 'bcs', 'bcs')}
SEN = ['x1:vd', 'x1:x', 'x1:vok', 'x1:vokb', 'x1:delay', 'por']
VAR = {'a': ('trap', 1), 'b': ('gear2', 1), 'c': ('trap', 0.5)}          # a: referencia; b y c: control numérico
JOBS = int(sys.argv[sys.argv.index('--jobs') + 1]) if '--jobs' in sys.argv else 10
nn = lambda x: re.sub(r'[^a-z0-9_]', '_', x.lower())
DIP = {1.08: .62, 1.20: .53, 1.32: .44}                                   # unos 80 mV por debajo del umbral de bajada de cada caso
def wave(test, v):
    if test == 'rampa': return [(0, 0), (1e-3, v), (1.2e-3, v), (2.2e-3, 0)], 2.2e-3, 0.5e-6
    return [(0, 0), (5e-6, 0), (6e-6, v), (30e-6, v), (31e-6, 0), (41e-6, 0), (42e-6, v), (60e-6, v), (61e-6, DIP[v]), (71e-6, DIP[v]), (72e-6, v), (85e-6, v)], 85e-6, 10e-9
def tovc(sp):
    """Netlist SPICE (subcircuitos, X del PDK, C y R sueltos) -> sintaxis VACASK."""
    o = []
    for l in sp.splitlines():
        f = l.split()
        if not f or f[0][0] == '*': continue
        k = f[0].lower()
        if k == '.subckt': o.append(f'subckt {f[1]}({" ".join(nn(x) for x in f[2:])})')
        elif k == '.ends': o.append('ends')
        elif k[0] in 'cr' and len(f) == 4: o.append(f'{nn(k)} ({nn(f[1])} {nn(f[2])}) sg13g2_default_mod_{k[0]} {k[0]}={f[3]}')
        elif k[0] == 'x':
            pos = [x for x in f[1:] if '=' not in x]
            o.append(f'{nn(k)} ({" ".join(nn(x) for x in pos[:-1])}) {pos[-1]} ' + ' '.join(x for x in f if '=' in x))
        else: raise ValueError('línea sin traducir: ' + l[:120])
    return '\n'.join(o)
def netlist(net):
    """sch, pex, o «dev»: el extraído sin capacidades (separa el efecto de partir los resistores del de los parásitos)."""
    s = open(f'{H}/wd_por_{"pex" if net == "dev" else net}.spice', encoding='utf-8').read()
    return '\n'.join(l for l in s.splitlines() if l[:1] != 'C') if net == 'dev' else s
def deck(tag, net, test, cond, var):
    m, t, v, r, c = cond; pts, stop, mx = wave(test, v); met, k = VAR[var]
    return f"""wd_por {net} {test} {cond}
ground 0
include "sg13g2_vacask_common.lib"
include "cornerMOSlv.lib" section=mos_{m}
include "cornerRES.lib" section=res_{r}
include "cornerCAP.lib" section=cap_{c}
model vsource vsource
{tovc(netlist(net))}
vdd (vdd 0) vsource type="pwl" wave=[{','.join(f'{a:.9g},{b:.6g}' for a, b in pts)}]
vss (vss 0) vsource dc=0
x1 (por vdd vss) wd_por
cl (por 0) sg13g2_default_mod_c c=10f
control
  abort always
  options temp={t} reltol=1e-4 vntol=1e-6 abstol=1e-13 chgtol=1e-16 tran_method="{met}" rawfile="binary"
  save v(vdd) {' '.join(f"v('{s}')" for s in SEN)} i(vdd)
  analysis {tag} tran step={mx / 100:.3g} stop={stop:.6g} maxstep={mx * k:.3g}
endc
"""
def run(j):
    from rawfile import rawread
    net, test, name, cond, var = j; tag = f'{test}_{net}_{name}_{var}'; f = f'{OUT}/{tag}'; t0 = time.time()
    for e in ('.txt', '.raw'):
        if os.path.exists(f + e): os.remove(f + e)
    open(f + '.sim', 'w').write(deck(tag, net, test, cond, var))
    with open(f + '.log', 'w') as fh:
        try: subprocess.run(['vacask', '-qp', '--extra-tomlfile', TOML, tag + '.sim'], cwd=OUT, stdout=fh, stderr=subprocess.STDOUT, timeout=60)
        except subprocess.TimeoutExpired: return tag, 'TIEMPO', time.time() - t0
    if not os.path.exists(f + '.raw'): return tag, 'FALLO ' + open(f + '.log').read()[-200:], time.time() - t0
    o = rawread(f + '.raw').get(); os.remove(f + '.raw')
    d = np.column_stack([o[s] for s in ['time', 'vdd'] + SEN + ['vdd:flow(br)']])
    if d[-1, 0] < wave(test, cond[2])[1] * 0.999: return tag, f'CORTADA en {d[-1, 0]:.3g} s', time.time() - t0
    np.savetxt(f + '.txt', d, fmt='%.8e', comments='', header='time vdd vd x vok vokb delay por ivdd')
    return tag, 'OK', time.time() - t0
if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    J = [(n, t, c, MAIN[c], q) for t in ('rampa', 'rapido') for c in MAIN for n in ('sch', 'pex') for q in VAR]
    J += [(n, 'rampa', f'{m}_{t}_{r}'.replace('-', 'm'), (m, t, 1.2, r, 'typ'), 'a') for m in ('tt', 'ss', 'ff', 'sf', 'fs') for t in (-40, 27, 85) for r in ('typ', 'wcs', 'bcs') for n in ('sch', 'pex')]
    J += [('dev', t, c, MAIN[c], 'a') for t in ('rampa', 'rapido') for c in MAIN]
    if '--uno' in sys.argv: J = [j for j in J if j[2] == 'tt' and j[4] == 'a']
    t0 = time.time(); bad = 0
    with cf.ThreadPoolExecutor(JOBS) as ex:
        for tag, st, dt in ex.map(run, J):
            if st != 'OK' or '--uno' in sys.argv: print(tag, st, f'({dt:.1f} s)', flush=True)
            bad += st != 'OK'
    print(f'{len(J) - bad} de {len(J)} corridas bien, {time.time() - t0:.0f} s'); sys.exit(bool(bad))
