#!/usr/bin/env python3
"""Esquemático vs PEX del schmitt: DC subida/bajada + escalón de 50 ps con 10 fF.
Esquinas mos_tt/mos_ss x (-40, 27, 85 C) x (1.08, 1.2, 1.32 V), R/C típicos (igual que pvt_tt_ss).
Uso: PDK_ROOT=/foss/pdks python3 run_pex_vs_sch.py [--jobs N] [--osdi DIR]  (reanuda: reusa los DC ya simulados y rehace los transitorios)   -> resultados en ./out/"""
import os, sys, subprocess, itertools, concurrent.futures as cf
HERE = os.path.dirname(os.path.abspath(__file__))
PDK = os.path.join(os.environ.get('PDK_ROOT', '/foss/pdks'), 'ihp-sg13g2')
MOD = PDK + '/libs.tech/ngspice/models'
OSDI = sys.argv[sys.argv.index('--osdi') + 1] if '--osdi' in sys.argv else None
JOBS = int(sys.argv[sys.argv.index('--jobs') + 1]) if '--jobs' in sys.argv else 4
OUT = os.path.join(HERE, 'out'); os.makedirs(OUT, exist_ok=True)
NETS = {'sch': 'schmitt_sch.spice', 'pex': 'schmitt_pex.spice'}
GRID = list(itertools.product(['tt', 'ss'], [-40, 27, 85], [1.08, 1.2, 1.32]))
CL = '10f'

def deck(net, m, t, v):
    tg = f'{net}_{m}_{t}_{v}'
    have_dc = all(os.path.exists(f'{OUT}/{tg}_{k}.txt') for k in ('dcu', 'dcd'))
    dcblk = '' if have_dc else (f"dc VINA 0 {v} 0.5m\nwrdata {OUT}/{tg}_dcu.txt v(outa) i(vdda)\n"
                                f"dc VINA {v} 0 -0.5m\nwrdata {OUT}/{tg}_dcd.txt v(outa) i(vdda)\n")
    pre = ''.join(f"pre_osdi {OSDI}/{f}\n" for f in ('psp103.osdi',)) if OSDI else ''
    return tg, f"""* schmitt {net} -- mos_{m}, {t} C, VDD={v}
.lib {MOD}/cornerMOSlv.lib mos_{m}
.lib {MOD}/cornerRES.lib res_typ
.lib {MOD}/cornerCAP.lib cap_typ
.include {HERE}/{NETS[net]}
.temp {t}
.option method=gear maxord=2 reltol=1e-3
XA INA OUTA VDDA VSS schmitt
XB INB OUTB VDDB VSS schmitt
CLB OUTB 0 {CL}
VDDA VDDA 0 {v}
VDDB VDDB 0 {v}
VSS VSS 0 0
VINA INA 0 0
VINB INB 0 PWL(0 0 1n 0 1.05n {v} 6n {v} 6.05n 0)
.control
{pre}set wr_singlescale
set wr_vecnames
{dcblk}tran 1p 12n 0 1p
wrdata {OUT}/{tg}_stp.txt v(inb) v(outb) i(vddb)
.endc
.end
"""

def sim(f):
    try:
        r = subprocess.run(['ngspice', '-b', f], capture_output=True, text=True, cwd=OUT, timeout=900)
        return r.stdout + r.stderr
    except subprocess.TimeoutExpired:
        return 'TIMEOUT (900 s)'

def run(job):
    net, (m, t, v) = job
    tg, d = deck(net, m, t, v)
    if os.path.exists(f'{OUT}/{tg}_stp.txt'): os.remove(f'{OUT}/{tg}_stp.txt')   # el transitorio se rehace siempre (mismo paso en sch y pex)
    f = f'{OUT}/{tg}.sp'; open(f, 'w').write(d)
    log = sim(f)
    if 'Unknown model type psp103va' in log and not OSDI:   # sin .spiceinit con OSDI: cargarlo explícito
        od = PDK + '/libs.tech/ngspice/osdi'
        d = d.replace('set wr_singlescale', f'pre_osdi {od}/psp103.osdi\npre_osdi {od}/psp103_nqs.osdi\nset wr_singlescale')
        open(f, 'w').write(d)
        log = sim(f)
    open(f[:-3] + '.log', 'w').write(log)
    ok = all(os.path.exists(f'{OUT}/{tg}_{k}.txt') for k in ('dcu', 'dcd', 'stp'))
    return tg, ok

if __name__ == '__main__':
    jobs = [(n, c) for n in NETS for c in GRID]
    import time; t0 = time.time(); res = []
    with cf.ThreadPoolExecutor(JOBS) as ex:
        for fut in cf.as_completed([ex.submit(run, j) for j in jobs]):
            tg, ok = fut.result(); res.append((tg, ok))
            print(f"[{len(res):2d}/{len(jobs)}  {time.time()-t0:5.0f} s] {tg}: {'OK' if ok else 'FALLO (ver out/' + tg + '.log)'}", flush=True)
    print(f"{sum(ok for _, ok in res)}/{len(res)} corridas OK")
