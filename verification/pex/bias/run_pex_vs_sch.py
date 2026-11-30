#!/usr/bin/env python3
"""bias: esquemático vs PEX en mos_tt × (−40, 27, 85 °C) × (1,08, 1,2, 1,32 V), R/C típicos.
Pruebas (iguales a pvt_tt_ss): arranque con rampa de VDD 0→VDD en 10 µs (60 µs en total) y barrido DC de VDD.
Uso: PDK_ROOT=/foss/pdks python3 run_pex_vs_sch.py [--jobs N]   -> ./out/"""
import os, sys, subprocess, itertools, concurrent.futures as cf, time
HERE = os.path.dirname(os.path.abspath(__file__))
PDK = os.path.join(os.environ.get('PDK_ROOT', '/foss/pdks'), 'ihp-sg13g2'); MOD = PDK + '/libs.tech/ngspice/models'
JOBS = int(sys.argv[sys.argv.index('--jobs') + 1]) if '--jobs' in sys.argv else 4
OUT = os.path.join(HERE, 'out'); os.makedirs(OUT, exist_ok=True)
NETS = {'sch': 'bias_sch.spice', 'pex': 'bias_pex.spice'}
GRID = list(itertools.product(['tt'], [-40, 27, 85], [1.08, 1.2, 1.32]))
def deck(net, m, t, v):
    tg = f'{net}_{m}_{t}_{v}'
    return tg, f"""* bias {net} -- mos_{m}, {t} C, VDD={v}
.lib {MOD}/cornerMOSlv.lib mos_{m}
.lib {MOD}/cornerRES.lib res_typ
.lib {MOD}/cornerCAP.lib cap_typ
.include {HERE}/{NETS[net]}
.temp {t}
.option method=gear maxord=2 reltol=1e-3
XB VBP VBN VDD VSS bias
VDD VDD 0 PWL(0 0 10u {v})
VSS VSS 0 0
.control
set wr_singlescale
set wr_vecnames
tran 10n 60u 0 50n
wrdata {OUT}/{tg}_tran.txt v(vdd) v(vbn) v(vbp) i(vdd)
dc VDD 0 {v} 5m
wrdata {OUT}/{tg}_dc.txt v(vbn) v(vbp) i(vdd)
.endc
.end
"""
def sim(f):
    try:
        r = subprocess.run(['ngspice', '-b', f], capture_output=True, text=True, cwd=OUT, timeout=900); return r.stdout + r.stderr
    except subprocess.TimeoutExpired: return 'TIMEOUT (900 s)'
def run(job):
    net, (m, t, v) = job; tg, d = deck(net, m, t, v)
    f = f'{OUT}/{tg}.sp'; open(f, 'w').write(d); log = sim(f)
    if 'Unknown model type psp103va' in log:
        od = PDK + '/libs.tech/ngspice/osdi'
        d = d.replace('set wr_singlescale', f'pre_osdi {od}/psp103.osdi\npre_osdi {od}/r3_cmc.osdi\nset wr_singlescale'); open(f, 'w').write(d); log = sim(f)
    open(f[:-3] + '.log', 'w').write(log)
    return tg, all(os.path.exists(f'{OUT}/{tg}_{k}.txt') for k in ('tran', 'dc'))
if __name__ == '__main__':
    jobs = [(n, c) for n in NETS for c in GRID]; t0 = time.time(); res = []
    with cf.ThreadPoolExecutor(JOBS) as ex:
        for fut in cf.as_completed([ex.submit(run, j) for j in jobs]):
            tg, ok = fut.result(); res.append((tg, ok))
            print(f"[{len(res):2d}/{len(jobs)}  {time.time()-t0:5.0f} s] {tg}: {'OK' if ok else 'FALLO (ver out/' + tg + '.log)'}", flush=True)
    print(f"{sum(ok for _, ok in res)}/{len(res)} corridas OK")
