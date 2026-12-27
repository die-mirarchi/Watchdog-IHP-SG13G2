#!/usr/bin/env python3
"""Esquemático vs PEX de one_bit: secuencia funcional de 102 ns (reset, cuenta, retención, borrado síncrono
y reset asíncrono) con flancos de 50 ps y 10 fF en Q, Q_N y CO.
Esquinas mos_tt/mos_ss/mos_ff x (-40, 27, 85 C) x (1.08, 1.2, 1.32 V), 54 corridas.

Uso, dentro del contenedor:  python3 run_one_bit_pex_vs_sch.py [--jobs N]
Salida: resultados/one_bit_pex_vs_sch_resumen.csv (una fila por corrida) y _curvas.csv (formas de onda de la esquina
típica). Los archivos de ngspice quedan en out/ (fuera de git)."""
import concurrent.futures as cf
import csv
import itertools
import os
import re
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PDK = os.path.join(os.environ.get('PDK_ROOT', '/foss/pdks'), 'ihp-sg13g2')
MOD = PDK + '/libs.tech/ngspice/models'
OSDI = PDK + '/libs.tech/ngspice/osdi'
OUT = os.path.join(HERE, 'out')
RES = os.path.join(HERE, 'resultados')
JOBS = int(sys.argv[sys.argv.index('--jobs') + 1]) if '--jobs' in sys.argv else 4
NETS = {'sch': 'one_bit_sch.spice', 'pex': 'one_bit_pex.spice'}
GRID = list(itertools.product(['tt', 'ss', 'ff'], [-40, 27, 85], [1.08, 1.2, 1.32]))
TIPICO = ('tt', 27, 1.2)                                           # única esquina de la que se guardan las curvas
CL, TR, TEND = '10f', 0.05, 102.0                                   # carga, flanco (ns), duración (ns)
SIG = ('clk', 'ci', 'clr', 'por_b', 'q', 'q_n', 'co')

# Estímulos: (instante en ns, nivel). CLK: flancos ascendentes en 5, 15, ..., 95 ns.
STIM = {
    'clk': [(0, 0)] + [(t, lv) for k in range(10) for t, lv in ((5 + 10 * k, 1), (10 + 10 * k, 0))],
    'ci': [(0, 1), (32, 0), (52, 1)],
    'clr': [(0, 0), (70, 1), (80, 0)],
    'por_b': [(0, 0), (2, 1), (92, 0), (98, 1)],
}
# Q esperado 4 ns después de cada flanco de reloj, y de CO = CI·Q en ese instante
CHECK = [(9, 1, 1), (19, 0, 0), (29, 1, 1), (39, 1, 0), (49, 1, 0), (59, 0, 0), (69, 1, 1), (79, 0, 0), (89, 1, 1),
         (97, 0, 0)]


def pwl(points, vdd):
    out, prev = [], None
    for t, lv in points:
        if prev is None:
            out.append(f'0 {lv * vdd}')
        else:
            out.append(f'{t}n {prev * vdd} {t + TR}n {lv * vdd}')
        prev = lv
    return 'PWL(' + ' '.join(out) + ')'


def ports(net):
    with open(os.path.join(HERE, NETS[net])) as fh:
        m = re.search(r'^\.subckt\s+one_bit\s+(.+)$', fh.read(), re.M | re.I)
    return m.group(1).split()


def deck(net, m, t, v):
    tg = f'{net}_{m}_{t}_{v}'
    node = dict(VDD='vdd', VSS='0', CLK='clk', POR_B='por_b', CI='ci', CLR='clr', Q='q', Q_N='q_n', CO='co')
    inst = 'X1 ' + ' '.join(node[p.upper()] for p in ports(net)) + ' one_bit'
    src = '\n'.join(f'V{s} {s} 0 {pwl(p, v)}' for s, p in STIM.items())
    return tg, f"""* one_bit {net} -- mos_{m}, {t} C, VDD={v}
.lib {MOD}/cornerMOSlv.lib mos_{m}
.include {HERE}/{NETS[net]}
.temp {t}
.option method=gear maxord=2 reltol=1e-3
{inst}
VDD vdd 0 {v}
{src}
CQ q 0 {CL}
CQN q_n 0 {CL}
CCO co 0 {CL}
.control
set num_threads=1
pre_osdi {OSDI}/psp103.osdi
pre_osdi {OSDI}/psp103_nqs.osdi
set wr_singlescale
set wr_vecnames
tran 5p {TEND}n 0 5p
wrdata {OUT}/{tg}.txt {' '.join(f'v({s})' for s in SIG)} i(vdd)
.endc
.end
"""


def cross(t, y, th, rising, after):
    """Primer cruce de th después de 'after' (s), interpolado."""
    s = y - th
    i = np.where((s[:-1] < 0) & (s[1:] >= 0) if rising else (s[:-1] > 0) & (s[1:] <= 0))[0]
    i = i[t[i + 1] >= after]
    if not len(i):
        return np.nan
    k = i[0]
    return t[k] + (t[k + 1] - t[k]) * (-s[k]) / (s[k + 1] - s[k])


def measure(d, v):
    t, h = d[:, 0], v / 2
    s = {n: d[:, 1 + i] for i, n in enumerate(SIG)}
    idd = -d[:, 1 + len(SIG)]

    def delay(a, ra, b, rb, at):                    # ns: estímulo nominal 'at', respuesta de b
        t0 = cross(t, s[a], h, ra, (at - 1) * 1e-9)
        return (cross(t, s[b], h, rb, t0) - t0) * 1e12

    win = (t >= 4e-9) & (t <= 24e-9)                # dos ciclos de CLK con Q conmutando
    r = dict(
        tclkq_r_ps=delay('clk', True, 'q', True, 25), tclkq_f_ps=delay('clk', True, 'q', False, 15),
        tclkco_r_ps=delay('clk', True, 'co', True, 25), tcico_r_ps=delay('ci', True, 'co', True, 52),
        tcico_f_ps=delay('ci', False, 'co', False, 32), tporq_ps=delay('por_b', False, 'q', False, 92),
        e_ciclo_fJ=v * np.trapezoid(idd[win], t[win]) / 2 * 1e15)
    bad = []
    for tc, q, co in CHECK:
        k = np.searchsorted(t, tc * 1e-9)
        if (s['q'][k] > h) != q or (s['q_n'][k] > h) == q or (s['co'][k] > h) != co:
            bad.append(tc)
    r['funcion'] = 'OK' if not bad else 'FALLA en ' + ' '.join(map(str, bad)) + ' ns'
    return r


def run(job):
    net, (m, t, v) = job
    tg, d = deck(net, m, t, v)
    sp, txt = f'{OUT}/{tg}.sp', f'{OUT}/{tg}.txt'
    with open(sp, 'w') as fh:
        fh.write(d)
    if os.path.exists(txt):
        os.remove(txt)
    p = subprocess.run(['ngspice', '-b', sp], capture_output=True, text=True, cwd=OUT, timeout=600,
                       env=dict(os.environ, OMP_NUM_THREADS='1'))            # sin esto, las corridas en paralelo se traban
    with open(f'{OUT}/{tg}.log', 'w') as fh:
        fh.write(p.stdout + p.stderr)
    data = np.loadtxt(txt, skiprows=1)
    if data[-1, 0] < (TEND - 0.1) * 1e-9:
        raise RuntimeError(f'{tg}: transitorio incompleto')
    return job, data


def main():
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(RES, exist_ok=True)
    jobs = [(n, c) for n in NETS for c in GRID]
    rows, curves = [], {}
    with cf.ThreadPoolExecutor(JOBS) as ex:
        for job, data in ex.map(run, jobs):
            net, (m, t, v) = job
            rows.append(dict(netlist=net, mos=m, T_C=t, VDD_V=v, **measure(data, v)))
            if (m, t, v) == TIPICO:
                curves[job] = data
    with open(f'{RES}/one_bit_pex_vs_sch_resumen.csv', 'w', newline='') as fh:
        w = csv.DictWriter(fh, rows[0].keys())
        w.writeheader()
        for r in rows:
            w.writerow({k: f'{x:.4g}' if isinstance(x, (float, np.floating)) and k.endswith(('_ps', '_fJ')) else x
                        for k, x in r.items()})
    with open(f'{RES}/one_bit_pex_vs_sch_curvas.csv', 'w', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['netlist', 'mos', 'T_C', 'VDD_V', 't_ns', *SIG])
        for (net, (m, t, v)), d in curves.items():
            # rejilla común de 10 ps, suficiente para las figuras
            g = np.arange(0, TEND, 0.01)
            cols = [np.interp(g * 1e-9, d[:, 0], d[:, 1 + i]) for i in range(len(SIG))]
            for k, tg in enumerate(g):
                w.writerow([net, m, t, v, f'{tg:.2f}', *(f'{c[k]:.4f}' for c in cols)])
    bad = [r for r in rows if r['funcion'] != 'OK']
    print(f'{len(rows)} corridas, función incorrecta en {len(bad)}')
    for r in bad[:10]:
        print(' ', r['netlist'], r['mos'], r['T_C'], r['VDD_V'], r['funcion'])
    for k in [k for k in rows[0] if k.endswith(('_ps', '_fJ'))]:
        a = {(r['mos'], r['T_C'], r['VDD_V']): r[k] for r in rows if r['netlist'] == 'sch'}
        b = {(r['mos'], r['T_C'], r['VDD_V']): r[k] for r in rows if r['netlist'] == 'pex'}
        d = [(b[c] / a[c] - 1) * 100 for c in a]
        print(f'{k:12s} sch {min(a.values()):6.1f}..{max(a.values()):6.1f}  pex {min(b.values()):6.1f}..'
              f'{max(b.values()):6.1f}  delta {min(d):+.1f}..{max(d):+.1f} %  | nominal {a[("tt", 27, 1.2)]:.1f} -> '
              f'{b[("tt", 27, 1.2)]:.1f}')


if __name__ == '__main__':
    main()
