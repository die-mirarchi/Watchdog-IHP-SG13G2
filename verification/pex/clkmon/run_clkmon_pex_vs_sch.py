#!/usr/bin/env python3
"""wd_clkmon: esquemático vs PEX en 3 casos + control de ruido numérico (7 transitorios).
Casos (los mismos extremos que usa design/top/schematic/simulation/wd_clkmon_pvt.py con MIM en esquina):
  lento  mos_ss, res_wcs, cap_wcs, −40 °C, 1,08 V   (menor corriente de carga: detección más lenta)
  típico mos_tt, res_typ, cap_typ,  27 °C, 1,20 V
  rápido mos_ff, res_bcs, cap_bcs,  85 °C, 1,32 V   (mayor corriente: detección más rápida y V_A/V_B más altas con reloj)
Estímulo: el de wd_clkmon_pvt.py. VDD con rampa de 10 µs; CLK ideal de T = 123 µs (el período más lento posible, peor
caso de falsa detección): 0–1,5 ms corre; 1,5–6 ms detenido en 0; 6–7,5 ms corre; 7,5–12 ms detenido en 1; 12–13 ms corre.
Paso máximo 0,5 µs, gear, reltol 1e-3; si aborta: 0,3 µs, 0,7 µs y por último reltol 1e-4 (como wd_clkmon_pvt.py).
Control de ruido numérico: esquemático típico con paso máximo 0,3 µs.
Uso (en el contenedor): PDK_ROOT=/foss/pdks python3 run_clkmon_pex_vs_sch.py [--jobs N] [--solo tt] [--rehacer pex|sch|todo]
  -> ./out/  (después: python3 analyze_clkmon.py out resultados --graphs ../../../graphs/wd_clkmon/pex)
Cada intento tiene un límite de 1200 s; el log queda en out/<corrida>_<intento>.log. Si se corta, volver a correrlo."""
import os, sys, subprocess, concurrent.futures as cf, time
HERE = os.path.dirname(os.path.abspath(__file__))
PDK = os.path.join(os.environ.get('PDK_ROOT', '/foss/pdks'), 'ihp-sg13g2'); MOD = PDK + '/libs.tech/ngspice/models'
JOBS = int(sys.argv[sys.argv.index('--jobs') + 1]) if '--jobs' in sys.argv else 4
OUT = os.path.join(HERE, 'out'); os.makedirs(OUT, exist_ok=True)
#        mos     T    VDD   res        cap
CASOS = {'ss': (-40, 1.08, 'res_wcs', 'cap_wcs'),
         'tt': (27, 1.20, 'res_typ', 'cap_typ'),
         'ff': (85, 1.32, 'res_bcs', 'cap_bcs')}
TEND = 13e-3
T_CLK, TR = 123e-6, 10e-9
SOLO = sys.argv[sys.argv.index('--solo') + 1] if '--solo' in sys.argv else None
GRID = [(n, m, '0.5u') for m in CASOS for n in ('sch', 'pex') if SOLO in (None, m)]
if SOLO in (None, 'tt'): GRID.append(('sch', 'tt', '0.3u'))              # control de ruido numérico
if '--rehacer' in sys.argv:
    _r = sys.argv[sys.argv.index('--rehacer') + 1]
    for _f in os.listdir(OUT):
        if _f.startswith('cm_') and (_r == 'todo' or _f.startswith(f'cm_{_r}_')): os.remove(os.path.join(OUT, _f))

def clk_edges():
    """Flancos de CLK (igual que wd_clkmon_pvt.py): ventana 1 termina en 0, ventana 2 termina en 1."""
    edges = []
    for i, (a, b) in enumerate([(0, 1.5e-3), (6e-3, 7.5e-3), (12e-3, 13e-3)]):
        t = a; e = []
        while t + T_CLK / 2 <= b - 1e-9:
            t += T_CLK / 2; e.append(t)
        if i == 0 and len(e) % 2: e = e[:-1]
        if i == 1 and (len(edges) + len(e)) % 2 == 0: e = e[:-1]
        edges += e
    return edges

def clk_pwl(v):
    pts = [(0, 0)]; lvl = 0
    for e in clk_edges():
        pts.append((e, lvl)); lvl ^= 1; pts.append((e + TR, lvl))
    return ' '.join(f'{x:.9g} {y * v:.4g}' for x, y in pts)

def deck(net, m, tmax, reltol, tag):
    t, v, res, cap = CASOS[m]
    return f"""* wd_clkmon {net} -- mos_{m}, {res}, {cap}, {t} C, VDD={v}, tmax={tmax}, reltol={reltol}
.lib {MOD}/cornerMOSlv.lib mos_{m}
.lib {MOD}/cornerMOShv.lib mos_{m}
.lib {MOD}/cornerRES.lib {res}
.lib {MOD}/cornerCAP.lib {cap}
.include {HERE}/wd_clkmon_{net}.spice
.temp {t}
.option method=gear maxord=2 reltol={reltol}
VDD VDD 0 PWL(0 0 10u {v})
VSS VSS 0 0
VCK CLK 0 PWL({clk_pwl(v)})
X1 CLK CLK_LOST VDD VSS wd_clkmon
.control
set num_threads=1
set wr_singlescale
set wr_vecnames
tran 0.5u {TEND * 1e3:g}m 0 {tmax}
wrdata {OUT}/{tag}.txt v(clk) v(clk_lost) v(x1.a) v(x1.b) v(x1.g) i(vdd)
.endc
.end
"""

TMAX_S = 1200
def sim(f):
    lg = f[:-3] + '.log'
    with open(lg, 'w') as fh:
        try: subprocess.run(['ngspice', '-b', f], stdout=fh, stderr=subprocess.STDOUT, cwd=OUT, timeout=TMAX_S)
        except subprocess.TimeoutExpired: fh.write(f'\nTIMEOUT ({TMAX_S} s)\n')
    return open(lg).read()

def complete(tag):
    try:
        with open(f'{OUT}/{tag}.txt') as fh: last = fh.read().rstrip().rsplit('\n', 1)[-1].split()
        return float(last[0]) > TEND - 1e-6
    except Exception: return False

def run(job):
    net, m, tmax = job; t, v = CASOS[m][:2]
    tag = f'cm_{net}_{m}_{t}_{v}' + ('' if tmax == '0.5u' else '_t' + tmax.replace('.', '').replace('u', ''))
    if complete(tag): return tag, True, 'ya simulado', 0
    t0 = time.time()
    intentos = [(tmax, '1e-3')] if tmax != '0.5u' else [('0.5u', '1e-3'), ('0.3u', '1e-3'), ('0.7u', '1e-3'), ('0.5u', '1e-4')]
    for tm, rt in intentos:
        f = f'{OUT}/{tag}.sp'; d = deck(net, m, tm, rt, tag); open(f, 'w').write(d); log = sim(f)
        if 'unknown model type' in log.lower():                         # sin .spiceinit del PDK: cargar OSDI a mano
            od = PDK + '/libs.tech/ngspice/osdi'
            d = d.replace('set wr_singlescale', f'pre_osdi {od}/psp103.osdi\npre_osdi {od}/r3_cmc.osdi\nset wr_singlescale')
            open(f, 'w').write(d); log = sim(f)
        os.replace(f[:-3] + '.log', f'{OUT}/{tag}_{tm.replace(".", "")}_{rt}.log')
        if complete(tag): return tag, True, f'tmax {tm}, reltol {rt}', time.time() - t0
    return tag, False, 'abortó en los 4 intentos', time.time() - t0

if __name__ == '__main__':
    t0 = time.time(); res = []
    with cf.ThreadPoolExecutor(JOBS) as ex:
        for fut in cf.as_completed([ex.submit(run, j) for j in GRID]):
            tag, ok, why, dt = fut.result(); res.append((tag, ok))
            print(f"[{len(res)}/{len(GRID)}  {time.time()-t0:5.0f} s] {tag}: {'OK' if ok else 'FALLO'} ({why}, {dt:.0f} s)", flush=True)
    print(f"{sum(ok for _, ok in res)}/{len(res)} corridas OK")
