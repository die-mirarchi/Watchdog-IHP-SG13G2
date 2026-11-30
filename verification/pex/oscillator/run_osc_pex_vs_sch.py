#!/usr/bin/env python3
"""wd_oscillater: esquemático vs PEX en 3 casos + control de ruido numérico (7 transitorios).
Casos (R y C acompañan a la esquina MOS; en el oscilador RT·CT domina el período):
  peor   mos_ss, res_wcs, cap_wcs, dio_ss, −40 °C, 1,08 V   (T más largo)
  típico mos_tt, res_typ, cap_typ, dio_tt,  27 °C, 1,20 V
  mejor  mos_ff, res_bcs, cap_bcs, dio_ff,  85 °C, 1,32 V   (T más corto)
Estímulo: rampa de VDD de 10 µs (arranque incluido), CLK con 200 fF. Duración = 10 µs + 3,3·T_est: arranque
(≈ 0,8·T hasta VH) + 2 períodos medidos entre bajadas de VC + margen. Paso máximo 0,1 µs, reltol 1e-3; si una corrida
aborta se repite con 0,07 y 0,13 µs (como el banco v4). Control: esquemático típico con paso máximo 0,07 µs.
Uso: PDK_ROOT=/foss/pdks python3 run_osc_pex_vs_sch.py [--jobs N] [--solo tt]   -> ./out/
  --solo tt: solo el caso típico (sch y pex) para medir cuánto tarda antes de lanzar el resto.
  --rehacer pex|sch|todo: borra los resultados previos de esa red (p. ej. si cambió el netlist PEX).
Cada intento tiene un límite de 1200 s; el log de cada intento queda en out/<corrida>_<tmax>.log y se escribe mientras corre.
Si se corta, volver a correrlo: saltea lo ya simulado."""
import os, sys, subprocess, concurrent.futures as cf, time
HERE = os.path.dirname(os.path.abspath(__file__))
PDK = os.path.join(os.environ.get('PDK_ROOT', '/foss/pdks'), 'ihp-sg13g2'); MOD = PDK + '/libs.tech/ngspice/models'
JOBS = int(sys.argv[sys.argv.index('--jobs') + 1]) if '--jobs' in sys.argv else 4
OUT = os.path.join(HERE, 'out'); os.makedirs(OUT, exist_ok=True)
#        mos   T    VDD   res       cap       dio     T_est (µs, esquemático 29/11)
CASOS = {'ss': (-40, 1.08, 'res_wcs', 'cap_wcs', 'dio_ss', 125.0),
         'tt': (27, 1.20, 'res_typ', 'cap_typ', 'dio_tt', 99.0),
         'ff': (85, 1.32, 'res_bcs', 'cap_bcs', 'dio_ff', 77.0)}
SOLO = sys.argv[sys.argv.index('--solo') + 1] if '--solo' in sys.argv else None
GRID = [(n, m, '0.1u') for m in CASOS for n in ('sch', 'pex') if SOLO in (None, m)]
if SOLO in (None, 'tt'): GRID.append(('sch', 'tt', '0.07u'))          # control de ruido numérico
if '--rehacer' in sys.argv:                                          # --rehacer pex|sch|todo: borra resultados previos
    _r = sys.argv[sys.argv.index('--rehacer') + 1]
    for _f in os.listdir(OUT):
        if _f.startswith('osc_') and (_r == 'todo' or _f.startswith(f'osc_{_r}_')): os.remove(os.path.join(OUT, _f))
def deck(net, m, tmax, tag):
    t, v, res, cap, dio, test = CASOS[m]; tend = round(10 + 3.3 * test)
    return f"""* wd_oscillater {net} -- mos_{m}, {res}, {cap}, {t} C, VDD={v}, tmax={tmax}
.lib {MOD}/cornerMOSlv.lib mos_{m}
.lib {MOD}/cornerRES.lib {res}
.lib {MOD}/cornerCAP.lib {cap}
.lib {MOD}/cornerDIO.lib {dio}
.include {HERE}/wd_oscillater_{net}.spice
.temp {t}
.option method=gear maxord=2 reltol=1e-3
VDD VDD 0 PWL(0 0 10u {v})
VSS VSS 0 0
X1 CLK VDD VSS wd_oscillater
CCLK CLK 0 200f
.control
set wr_singlescale
set wr_vecnames
tran 10n {tend}u 0 {tmax}
wrdata {OUT}/{tag}.txt v(x1.vc) v(x1.vh) v(x1.vl) v(x1.set) v(x1.rst) v(x1.chg) v(clk) i(vdd)
.endc
.end
"""
TMAX_S = 1200                                                        # por intento: el típico tarda ≈ 2 min
def sim(f):
    lg = f[:-3] + '.log'                                                # se escribe mientras corre (para ver dónde se traba)
    with open(lg, 'w') as fh:
        try: subprocess.run(['ngspice', '-b', f], stdout=fh, stderr=subprocess.STDOUT, cwd=OUT, timeout=TMAX_S)
        except subprocess.TimeoutExpired: fh.write(f'\nTIMEOUT ({TMAX_S} s)\n')
    return open(lg).read()
def complete(tag, m):
    try:
        with open(f'{OUT}/{tag}.txt') as fh: last = fh.read().rstrip().rsplit('\n', 1)[-1].split()
        return float(last[0]) * 1e6 > 10 + 3.3 * CASOS[m][5] - 1
    except Exception: return False
def run(job):
    net, m, tmax = job; t, v = CASOS[m][:2]
    tag = f'osc_{net}_{m}_{t}_{v}' + ('' if tmax == '0.1u' else '_t' + tmax.replace('.', '').replace('u', ''))
    if complete(tag, m): return tag, True, 'ya simulado', 0
    t0 = time.time()
    for tm in ([tmax] if tmax != '0.1u' else ['0.1u', '0.07u', '0.13u']):
        f = f'{OUT}/{tag}.sp'; d = deck(net, m, tm, tag); open(f, 'w').write(d); log = sim(f)
        if 'Unknown model type psp103va' in log or 'unknown model type' in log.lower():
            od = PDK + '/libs.tech/ngspice/osdi'
            d = d.replace('set wr_singlescale', f'pre_osdi {od}/psp103.osdi\npre_osdi {od}/r3_cmc.osdi\nset wr_singlescale')
            open(f, 'w').write(d); log = sim(f)
        os.replace(f[:-3] + '.log', f'{OUT}/{tag}_{tm.replace(".", "")}.log')
        if complete(tag, m): return tag, True, f'tmax {tm}', time.time() - t0
    return tag, False, 'abortó con 0,1/0,07/0,13 µs', time.time() - t0
if __name__ == '__main__':
    t0 = time.time(); res = []
    with cf.ThreadPoolExecutor(JOBS) as ex:
        for fut in cf.as_completed([ex.submit(run, j) for j in GRID]):
            tag, ok, why, dt = fut.result(); res.append((tag, ok))
            print(f"[{len(res)}/{len(GRID)}  {time.time()-t0:5.0f} s] {tag}: {'OK' if ok else 'FALLO'} ({why}, {dt:.0f} s)", flush=True)
    print(f"{sum(ok for _, ok in res)}/{len(res)} corridas OK")
