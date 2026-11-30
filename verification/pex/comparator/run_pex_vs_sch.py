#!/usr/bin/env python3
"""comp_sup y comp_inf: esquemático vs PEX en mos_tt × (−40, 27, 85 °C) × (1,08, 1,2, 1,32 V), R/C típicos.
Cada comparador se polariza con el bias de esquemático (igual en las dos versiones: la diferencia es solo el layout
del comparador) y carga 10 fF en OUT. Entrada diferencial vd = V(VP) − V(VN) (OUT sube con vd > 0):
  comp_sup: VN = 2/3·VDD fijo, VP = VN + vd      comp_inf: VP = VDD/3 fijo, VN = VP − vd
Pruebas:
  1) DC: vd de −20 a +20 mV (paso 0,05 mV) -> umbral estático.
  2) Rampa a 5,5 mV/µs (pendiente de los bancos del .sch): vd −10 → +10 mV y vuelta -> error de subida y de bajada.
  3) Escalón: vd −20 → +20 mV (1 ns) en 2 µs y vuelta en 6 µs -> t_pLH, t_pHL.
Duración acotada (≈ 13 µs y 10 µs): el cruce ocurre con |vd| < 2 mV y el retardo es de cientos de ns.
Uso: PDK_ROOT=/foss/pdks python3 run_pex_vs_sch.py [--jobs N] [--tres]   -> ./out/
  por defecto: mos_tt × 3 T × 3 VDD (36 corridas)
  --tres: peor caso (mos_ss, res_wcs, −40 °C, 1,08 V), típico (mos_tt, res_typ, 27 °C, 1,2 V) y
          mejor caso (mos_ff, res_bcs, 85 °C, 1,32 V): corriente de bias mínima / nominal / máxima (12 corridas)
  --escalon10 <celda>_<mos>_<T>_<VDD> (p. ej. comp_sup_ss_-40_1.08): repite solo el escalón de ese caso, en sch y pex,
          con flancos de 10 ns (-> *_escalon10.txt). Para casos en que el flanco de 1 ns da «Timestep too small»."""
import os, sys, subprocess, itertools, concurrent.futures as cf, time
HERE = os.path.dirname(os.path.abspath(__file__))
PDK = os.path.join(os.environ.get('PDK_ROOT', '/foss/pdks'), 'ihp-sg13g2'); MOD = PDK + '/libs.tech/ngspice/models'
JOBS = int(sys.argv[sys.argv.index('--jobs') + 1]) if '--jobs' in sys.argv else 4
OUT = os.path.join(HERE, 'out'); os.makedirs(OUT, exist_ok=True)
RES = {'tt': 'res_typ', 'ss': 'res_wcs', 'ff': 'res_bcs'}             # resistor del bias acompañando a la esquina MOS
CASOS = [('ss', -40, 1.08), ('tt', 27, 1.2), ('ff', 85, 1.32)] if '--tres' in sys.argv else \
        list(itertools.product(['tt'], [-40, 27, 85], [1.08, 1.2, 1.32]))
GRID = [(c, n) + k for c in ('comp_sup', 'comp_inf') for n in ('sch', 'pex') for k in CASOS]
TESTS = ('dc', 'rampa', 'escalon')
if '--escalon10' in sys.argv:
    _c = sys.argv[sys.argv.index('--escalon10') + 1].split('_')         # comp_sup_ss_-40_1.08
    GRID = [('_'.join(_c[:2]), n, _c[2], int(_c[3]), float(_c[4])) for n in ('sch', 'pex')]; TESTS = ('escalon10',)
RAMP = 'PWL(0 -0.01 2u -0.01 5.636u 0.01 7.636u 0.01 11.273u -0.01 13.3u -0.01)'
STEP = 'PWL(0 -0.02 2u -0.02 2.001u 0.02 6u 0.02 6.001u -0.02 10u -0.02)'
STEP10 = 'PWL(0 -0.02 2u -0.02 2.01u 0.02 6u 0.02 6.01u -0.02 10u -0.02)'
def deck(comp, net, m, t, v, test):
    tg = f'{comp}_{net}_{m}_{t}_{v}'
    if comp == 'comp_sup':
        ref, inst = f'VREF VN 0 {2 * v / 3:.6f}', 'XC VBN VP VN OUT VDDC 0 comp_sup'
    else:
        ref, inst = f'VREF VP 0 {v / 3:.6f}', 'XC VBP VP VN OUT VDDC 0 comp_inf'
    src = {'dc': 'DC -0.02', 'rampa': f'DC -0.01 {RAMP}', 'escalon': f'DC -0.02 {STEP}', 'escalon10': f'DC -0.02 {STEP10}'}[test]
    ana = {'dc': f'dc VD -0.02 0.02 0.05m\nwrdata {OUT}/{tg}_dc.txt v(out) i(vddc)',
           'rampa': f'tran 10n 13.3u 0 10n\nwrdata {OUT}/{tg}_rampa.txt v(vp) v(vn) v(out) i(vddc)',
           'escalon': f'tran 5n 10u 0 5n\nwrdata {OUT}/{tg}_escalon.txt v(vp) v(vn) v(out)',
           'escalon10': f'tran 5n 10u 0 5n\nwrdata {OUT}/{tg}_escalon10.txt v(vp) v(vn) v(out)'}[test]
    return tg, f"""* {comp} {net} -- mos_{m}, {t} C, VDD={v}, prueba {test}
.lib {MOD}/cornerMOSlv.lib mos_{m}
.lib {MOD}/cornerRES.lib {RES[m]}
.lib {MOD}/cornerCAP.lib cap_typ
.include {HERE}/bias_sch.spice
.include {HERE}/{comp}_{net}.spice
.temp {t}
.option method=gear maxord=2 reltol={'1e-4' if test == 'dc' else '1e-3'}
XB VBP VBN VDDB 0 bias
VDDB VDDB 0 {v}
VDDC VDDC 0 {v}
{ref}
VD VP VN {src}
{inst}
CL OUT 0 10f
.control
set wr_singlescale
set wr_vecnames
{ana}
.endc
.end
"""
def sim(f):
    try:
        r = subprocess.run(['ngspice', '-b', f], capture_output=True, text=True, cwd=OUT, timeout=900); return r.stdout + r.stderr
    except subprocess.TimeoutExpired: return 'TIMEOUT (900 s)'
def run(job):
    comp, net, m, t, v = job; ok = True
    for test in TESTS:
        tg, d = deck(comp, net, m, t, v, test)
        if os.path.exists(f'{OUT}/{tg}_{test}.txt'): continue           # ya simulado
        f = f'{OUT}/{tg}_{test}.sp'; open(f, 'w').write(d); log = sim(f)
        if 'Unknown model type psp103va' in log:
            od = PDK + '/libs.tech/ngspice/osdi'
            d = d.replace('set wr_singlescale', f'pre_osdi {od}/psp103.osdi\npre_osdi {od}/r3_cmc.osdi\nset wr_singlescale')
            open(f, 'w').write(d); log = sim(f)
        open(f[:-3] + '.log', 'w').write(log)
        ok &= os.path.exists(f'{OUT}/{tg}_{test}.txt')
    return tg, ok
if __name__ == '__main__':
    t0 = time.time(); res = []
    with cf.ThreadPoolExecutor(JOBS) as ex:
        for fut in cf.as_completed([ex.submit(run, j) for j in GRID]):
            tg, ok = fut.result(); res.append((tg, ok))
            print(f"[{len(res):2d}/{len(GRID)}  {time.time()-t0:5.0f} s] {tg}: {'OK' if ok else 'FALLO (ver out/' + tg + '_*.log)'}", flush=True)
    print(f"{sum(ok for _, ok in res)}/{len(res)} corridas OK")
