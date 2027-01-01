#!/usr/bin/env python3
"""wd_oscillater: esquemático vs PEX en 3 casos + control de ruido numérico (7 transitorios).
Casos (R y C acompañan a la esquina MOS; en el oscilador RT·CT domina el período):
  peor   mos_ss, res_wcs, cap_wcs, dio_ss, −40 °C, 1,08 V   (T más largo)
  típico mos_tt, res_typ, cap_typ, dio_tt,  27 °C, 1,20 V
  mejor  mos_ff, res_bcs, cap_bcs, dio_ff,  85 °C, 1,32 V   (T más corto)
Estímulo: rampa de VDD de 10 µs (arranque incluido), CLK con 200 fF. Duración = 10 µs + 3,3·T_est: arranque
(≈ 0,8·T hasta VH) + 2 períodos medidos entre bajadas de VC + margen. Paso máximo 0,1 µs, reltol 1e-3 y chgtol 1e-16:
con el valor de fábrica (1e-14 C) los nodos del latch, de unos 5 fF, quedan sin control de error y el simulador puede
invertirlo solo. Si una corrida se traba en el arranque, o si CLK rebota sin que SET o RST lo pidan (rebotes), pasa a la
variante siguiente de VARIANTES; los intentos descartados se informan. Control: esquemático típico con 0,07 µs.
Uso: PDK_ROOT=/foss/pdks python3 run_osc_pex_vs_sch.py [--jobs N] [--solo tt]   -> ./out/
  --solo tt: solo el caso típico (sch y pex) para medir cuánto tarda antes de lanzar el resto.
  --rehacer pex|sch|todo: borra los resultados previos de esa red (p. ej. si cambió el netlist PEX).
Cada intento usa un hilo y tiene un límite de 90 s (los buenos tardan 15–60 s); su log queda en out/<corrida>_<variante>.log.
Si se corta, volver a correrlo: saltea lo ya simulado."""
import os, sys, subprocess, concurrent.futures as cf, time
HERE = os.path.dirname(os.path.abspath(__file__))
PDK = os.path.join(os.environ.get('PDK_ROOT', '/foss/pdks'), 'ihp-sg13g2'); MOD = PDK + '/libs.tech/ngspice/models'
JOBS = int(sys.argv[sys.argv.index('--jobs') + 1]) if '--jobs' in sys.argv else 7
VARIANTES = [('1e-16', '0.1u'), ('1e-15', '0.1u'), ('5e-16', '0.1u'), ('1e-16', '0.07u'), ('1e-16', '0.13u'), ('1e-15', '0.07u')]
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
def deck(net, m, tmax, tag, chgtol='1e-16'):
    t, v, res, cap, dio, test = CASOS[m]; tend = round(10 + 3.3 * test)
    return f"""* wd_oscillater {net} -- mos_{m}, {res}, {cap}, {t} C, VDD={v}, tmax={tmax}
.lib {MOD}/cornerMOSlv.lib mos_{m}
.lib {MOD}/cornerRES.lib {res}
.lib {MOD}/cornerCAP.lib {cap}
.lib {MOD}/cornerDIO.lib {dio}
.include {HERE}/wd_oscillater_{net}.spice
.temp {t}
.option method=gear maxord=2 reltol=1e-3 chgtol={chgtol}
VDD VDD 0 PWL(0 0 10u {v})
VSS VSS 0 0
X1 CLK VDD VSS wd_oscillater
CCLK CLK 0 200f
.control
set num_threads=1
set wr_singlescale
set wr_vecnames
tran 10n {tend}u 0 {tmax}
wrdata {OUT}/{tag}.txt v(x1.vc) v(x1.vh) v(x1.vl) v(x1.set) v(x1.rst) v(x1.chg) v(clk) i(vdd)
.endc
.end
"""
TMAX_S = 90                                                          # por intento
def sim(f):
    lg = f[:-3] + '.log'                                                # se escribe mientras corre (para ver dónde se traba)
    with open(lg, 'w') as fh:
        try: subprocess.run(['ngspice', '-b', f], stdout=fh, stderr=subprocess.STDOUT, cwd=OUT, timeout=TMAX_S,
                           env={**os.environ, 'OMP_NUM_THREADS': '1'})
        except subprocess.TimeoutExpired: fh.write(f'\nTIMEOUT ({TMAX_S} s)\n')
    return open(lg).read()
def complete(tag, m):
    try:
        with open(f'{OUT}/{tag}.txt') as fh: last = fh.read().rstrip().rsplit('\n', 1)[-1].split()
        return float(last[0]) * 1e6 > 10 + 3.3 * CASOS[m][5] - 1
    except Exception: return False
def rebotes(tag, m):
    """Pares de flancos de CLK a menos de 5 µs en los que CLK sube sin SET o baja sin RST (±20 ns): salto del simulador.
    Un rebote provocado por SET o RST no se cuenta aquí: llega al análisis y no cumple T_CLK = T."""
    with open(f'{OUT}/{tag}.txt') as fh: hdr = fh.readline().split(); D = [[float(x) for x in l.split()] for l in fh if l.strip()]
    c, s, r = (hdr.index(n) for n in ('v(clk)', 'v(x1.set)', 'v(x1.rst)')); h = CASOS[m][1] / 2
    fl = [i for i in range(1, len(D)) if D[i - 1][0] > 45e-6 and (D[i][c] - h) * (D[i - 1][c] - h) < 0]
    solo = lambda i: not any(d[s if D[i][c] > h else r] > h for d in D if abs(d[0] - D[i][0]) < 20e-9)
    return sum(D[b][0] - D[a][0] < 5e-6 and (solo(a) or solo(b)) for a, b in zip(fl, fl[1:]))
def run(job):
    net, m, tmax = job; t, v = CASOS[m][:2]
    tag = f'osc_{net}_{m}_{t}_{v}' + ('' if tmax == '0.1u' else '_t' + tmax.replace('.', '').replace('u', ''))
    if complete(tag, m): return tag, True, 'ya simulado', 0
    t0 = time.time(); malos = []
    for cq, tm in ([(q, tmax) for q in ('1e-16', '1e-15', '5e-16')] if tmax != '0.1u' else VARIANTES):
        f = f'{OUT}/{tag}.sp'; d = deck(net, m, tm, tag, cq); open(f, 'w').write(d); log = sim(f)
        if 'Unknown model type psp103va' in log or 'unknown model type' in log.lower():
            od = PDK + '/libs.tech/ngspice/osdi'
            d = d.replace('set wr_singlescale', f'pre_osdi {od}/psp103.osdi\npre_osdi {od}/r3_cmc.osdi\nset wr_singlescale')
            open(f, 'w').write(d); log = sim(f)
        va = f'{cq}/{tm}'; os.replace(f[:-3] + '.log', f'{OUT}/{tag}_{va.replace("/", "_").replace(".", "")}.log')
        if not complete(tag, m): malos.append(va + ' no termina')
        elif rebotes(tag, m): malos.append(va + ' rebota sin SET/RST')
        else: return tag, True, f'chgtol/tmax {va}' + (f'; descartados: {", ".join(malos)}' if malos else ''), time.time() - t0
        if os.path.exists(f'{OUT}/{tag}.txt'): os.remove(f'{OUT}/{tag}.txt')     # que el análisis no lea un intento descartado
    return tag, False, 'descartados: ' + ', '.join(malos), time.time() - t0
if __name__ == '__main__':
    t0 = time.time(); res = []
    with cf.ThreadPoolExecutor(JOBS) as ex:
        for fut in cf.as_completed([ex.submit(run, j) for j in GRID]):
            tag, ok, why, dt = fut.result(); res.append((tag, ok))
            print(f"[{len(res)}/{len(GRID)}  {time.time()-t0:5.0f} s] {tag}: {'OK' if ok else 'FALLO'} ({why}, {dt:.0f} s)", flush=True)
    print(f"{sum(ok for _, ok in res)}/{len(res)} corridas OK")
