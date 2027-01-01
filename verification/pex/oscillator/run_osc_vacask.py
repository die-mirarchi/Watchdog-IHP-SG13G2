#!/usr/bin/env python3
"""wd_oscillater en VACASK: control independiente de los bancos de ngspice (mismos casos, estímulo, netlists y mediciones).
Usa el ejecutable y los modelos que trae la imagen iic-osic-tools (libs.tech/vacask), no el PDK del repo, que no los incluye.
Uso: python3 run_osc_vacask.py [--jobs N]   -> out/vacask/*.txt (formato wrdata) y resultados/osc_vacask.csv
Cada caso se repite con las combinaciones de VAR (método de integración, reltol, chgtol, paso máximo) para medir la dispersión
de T. Con vntol y abstol de fábrica (1 µV, 1 pA) el extraído se traba en el arranque: se usan 10 µV y 10 pA."""
import csv, os, re, subprocess, sys, time, concurrent.futures as cf, statistics as st, numpy as np
sys.path.append('/foss/tools/vacask/lib/vacask/python')
os.environ.setdefault('PDK_ROOT', '/foss/pdks'); os.environ.setdefault('PDK', 'ihp-sg13g2')     # los usa .vacaskrc.toml
from rawfile import rawread
import run_osc_pex_vs_sch as r
from dispersion_T import T_us
NET = r.HERE; r.OUT = os.path.join(r.HERE, 'out', 'vacask'); os.makedirs(r.OUT, exist_ok=True)
TOML = r.PDK + '/libs.tech/vacask/.vacaskrc.toml'
JOBS = int(sys.argv[sys.argv.index('--jobs') + 1]) if '--jobs' in sys.argv else 12
TMAX_S = 15                                                          # las corridas buenas tardan 1–5 s
VAR = [(q, rt, c, x) for q in ('trap', 'gear2') for rt in ('1e-3', '1e-4') for c, x in (('1e-16', '0.1u'), ('1e-16', '0.13u'), ('1e-15', '0.07u'))]
SEN = ['x1:vc', 'x1:vh', 'x1:vl', 'x1:set', 'x1:rst', 'x1:chg', 'clk']
nn = lambda x: re.sub(r'[^a-z0-9_]', '_', x.lower())
def tovc(sp):
    """Netlist SPICE (subcircuitos, X del PDK, C y R sueltos) -> sintaxis VACASK."""
    out = []
    for l in sp.replace('\n+', ' ').splitlines():
        f = re.split(r'\s;|\s\$\s', l)[0].split()
        if not f or f[0][0] in '*$': continue
        k = f[0].lower()
        if k == '.subckt': out.append(f'subckt {f[1]}({" ".join(nn(x) for x in f[2:])})')
        elif k == '.ends': out.append('ends')
        elif k[0] in 'cr' and len(f) == 4 and '=' not in l: out.append(f'{nn(k)} ({nn(f[1])} {nn(f[2])}) sg13g2_default_mod_{k[0]} {k[0]}={f[3]}')
        elif k[0] == 'x':
            pos = [x for x in f[1:] if '=' not in x]
            out.append(f'{nn(k)} ({" ".join(nn(x) for x in pos[:-1])}) {pos[-1]} ' + ' '.join(x for x in f if '=' in x))
        else: raise ValueError('línea sin traducir: ' + l[:120])
    return '\n'.join(out)
def deck(net, m, tag, met, rt, cq, tm):
    t, v, res, cap, dio, test = r.CASOS[m]
    return f"""wd_oscillater {net} mos_{m}, {res}, {cap}, {t} C, VDD={v}
ground 0
include "sg13g2_vacask_common.lib"
include "cornerMOSlv.lib" section=mos_{m}
include "cornerRES.lib" section={res}
include "cornerCAP.lib" section={cap}
include "cornerDIO.lib" section={dio}
model vsource vsource
{tovc(open(f'{NET}/wd_oscillater_{net}.spice', encoding='utf-8').read())}
vdd (vdd 0) vsource type="pwl" wave=[0,0,10u,{v}]
vss (vss 0) vsource dc=0
x1 (clk vdd vss) wd_oscillater
cclk (clk 0) sg13g2_default_mod_c c=200f
control
  abort always
  options temp={t} reltol={rt} vntol=1e-5 abstol=1e-11 chgtol={cq} tran_method="{met}" rawfile="binary"
  save {' '.join(f"v('{s}')" for s in SEN)} i(vdd)
  analysis {tag} tran step=10n stop={round(10 + 3.3 * test)}u maxstep={tm}
endc
"""
def run(j):
    net, m, (met, rt, cq, tm) = j; tag = f'{met}_{rt[-1]}_{cq[-2:]}_{tm[2:-1]}_{net}_{m}'; f = f'{r.OUT}/{tag}'; t0 = time.time()
    for e in ('.txt', '.raw'):
        if os.path.exists(f + e): os.remove(f + e)
    open(f + '.sim', 'w').write(deck(net, m, tag, met, rt, cq, tm))
    with open(f + '.log', 'w') as fh:
        try: subprocess.run(['vacask', '-qp', '--extra-tomlfile', TOML, tag + '.sim'], cwd=r.OUT, stdout=fh, stderr=subprocess.STDOUT, timeout=TMAX_S)
        except subprocess.TimeoutExpired: return j, 'trabada', time.time() - t0
    if not os.path.exists(f + '.raw'): return j, 'trabada', time.time() - t0
    o = rawread(f + '.raw').get(); os.remove(f + '.raw')
    np.savetxt(f + '.txt', np.column_stack([o[s] for s in ['time'] + SEN + ['vdd:flow(br)']]), fmt='%.9e', comments='',
               header='time v(x1.vc) v(x1.vh) v(x1.vl) v(x1.set) v(x1.rst) v(x1.chg) v(clk) i(vdd)')
    if not r.complete(tag, m): return j, 'trabada', time.time() - t0
    return j, 'rebote' if r.rebotes(tag, m) else T_us(tag, m), time.time() - t0
if __name__ == '__main__':
    J = [(n, m, q) for m in ('ff', 'tt', 'ss') for n in ('sch', 'pex') for q in VAR]
    if '--uno' in sys.argv: J = [(n, 'tt', VAR[1]) for n in ('sch', 'pex')]                # prueba corta
    S = {}
    with cf.ThreadPoolExecutor(JOBS) as ex:
        for j, t, dt in ex.map(run, J): S[j] = t; print(*j[:2], *j[2], t if isinstance(t, str) else f'T = {t:.3f} µs', f'({dt:.0f} s)', flush=True)
    if '--uno' in sys.argv: sys.exit()
    filas = []
    for m in ('ss', 'tt', 'ff'):
        e = {}
        for n in ('sch', 'pex'):
            v = [S[n, m, q] for q in VAR]; ok = [t for t in v if isinstance(t, float)]
            e[n] = (st.mean(ok), st.stdev(ok) / len(ok) ** .5) if len(ok) > 1 else (np.nan, np.nan)
            filas.append([m, n, f'{e[n][0]:.3f}', f'{st.stdev(ok) if len(ok) > 1 else np.nan:.3f}', len(ok), v.count('rebote'), v.count('trabada'), '', ''])
        (a, ea), (b, eb) = e['pex'], e['sch']
        filas[-1][-2:] = [f'{100 * (a / b - 1):+.3f}', f'{100 * ((ea / a) ** 2 + (eb / b) ** 2) ** .5:.3f}']
    H = ['caso', 'red', 'T_medio_us', 'desvio_us', 'corridas', 'rebotes', 'trabadas', 'dT_pct', 'error_dT_pct']
    with open(f'{NET}/resultados/osc_vacask.csv', 'w', newline='') as fh: csv.writer(fh).writerows([H] + filas)
    for x in [H] + filas: print(*x, sep='  ')
