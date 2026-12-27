#!/usr/bin/env python3
"""Esquemático vs PEX de WDI_INPUT, CLK de 10 ns con flancos de 50 ps y 10 fF en WDI_EDGE.

Pruebas (cada una compara META, SYNC, HIST y EDGE con un modelo de tres registros, y cuenta los pulsos de EDGE):
  func   pulso largo, pulso de un solo período, reset asíncrono con EDGE en alto y WDI en alto al salir del reset
         (27 condiciones: mos tt, ss, ff x -40, 27, 85 C x 1,08, 1,2, 1,32 V)
  fase   WDI_IN sube entre 200 ps antes y 100 ps después del flanco de CLK (3 esquinas x 9 posiciones): puede tomarlo
         en ese flanco o en el siguiente, pero siempre tiene que salir un solo pulso de un período.

Dentro del contenedor:  python3 run_wdi_input_pex_vs_sch.py [--jobs N]
Salida: resultados/wdi_input_pex_vs_sch_{resumen,fase,curvas}.csv (curvas: esquina típica). out/ queda fuera de git."""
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
MOD, OSDI = PDK + '/libs.tech/ngspice/models', PDK + '/libs.tech/ngspice/osdi'
OUT, RES = os.path.join(HERE, 'out'), os.path.join(HERE, 'resultados')
JOBS = int(sys.argv[sys.argv.index('--jobs') + 1]) if '--jobs' in sys.argv else 4
NETS = {'sch': 'WDI_INPUT_sch.spice', 'pex': 'WDI_INPUT_pex.spice'}
TIPICO = ('tt', 27, 1.2)
CASOS = [('ss', -40, 1.08), TIPICO, ('ff', 85, 1.32)]
GRID = list(itertools.product(['tt', 'ss', 'ff'], [-40, 27, 85], [1.08, 1.2, 1.32]))
FASES = [-200, -100, -50, -25, 0, 25, 50, 75, 100]    # ps, WDI_IN respecto del flanco de CLK
T, TR, CL = 10.0, 0.05, '10f'                         # ns, ns
SIG = ['clk', 'por_b', 'wdi_in', 'meta', 'sync', 'hist', 'wdi_edge']
SCH = dict(meta='x1.wdi_meta', sync='x1.wdi_sync', hist='x1.hist')


def plan(test, fase=0):
    """Estímulos (ns, nivel) y duración."""
    if test == 'func':
        wdi, por, end = [(0, 0), (12, 1), (52, 0), (72, 1), (82, 0), (102, 1), (152, 0)], [(0, 0), (2, 1), (118, 0), (121, 1)], 170.0
    else:
        wdi, por, end = [(0, 0), (15 + fase * 1e-3, 1)], [(0, 0), (2, 1)], 54.0
    n = int(end // T)
    return dict(clk=[(0, 0)] + [(t, lv) for i in range(n) for t, lv in ((5 + T * i, 1), (10 + T * i, 0))], por_b=por, wdi_in=wdi), end


def level(points, t):
    return [lv for x, lv in points if x <= t][-1]


def model(stim, end):
    """Estado esperado (META, SYNC, HIST, EDGE) 9 ns después de cada flanco ascendente de CLK."""
    m = s = h = 0
    out = []
    for i in range(int((end - 5) // T) + 1):
        t = 5 + T * i
        if t + 9 > end:
            break
        m, s, h = level(stim['wdi_in'], t), m, s
        if not level(stim['por_b'], t):
            m = s = h = 0
        if any(t < x <= t + 9 and lv == 0 for x, lv in stim['por_b']):       # reset dentro del ciclo
            m = s = h = 0
        out.append((t + 9, (m, s, h, int(s and not h))))
    return out


def pwl(points, vdd):
    return 'PWL(' + ' '.join([f'0 {points[0][1] * vdd}'] + [f'{t}n {a * vdd} {t + TR}n {b * vdd}'
                                                          for (_, a), (t, b) in zip(points, points[1:])]) + ')'


def deck(net, test, fase, m, t, v):
    tag = f'{net}_{test}{fase:+d}_{m}_{t}_{v}' if test == 'fase' else f'{net}_{test}_{m}_{t}_{v}'
    stim, end = plan(test, fase)
    with open(os.path.join(HERE, NETS[net])) as fh:
        ports = re.search(r'^\.subckt\s+WDI_INPUT\s+(.+)$', fh.read().replace('\n+', ' '), re.M).group(1).split()
    inst = 'X1 ' + ' '.join(dict(VDD='vdd', VSS='0').get(p, p.lower()) for p in ports) + ' WDI_INPUT'
    vec = ' '.join(f'v({SCH.get(s, s) if net == "sch" else s})' for s in SIG)
    src = '\n'.join(f'V{s} {s} 0 {pwl(p, v)}' for s, p in stim.items())
    return tag, f"""* WDI_INPUT {tag}
.lib {MOD}/cornerMOSlv.lib mos_{m}
.include {HERE}/{NETS[net]}
.temp {t}
.option method=gear maxord=2 reltol=1e-3 klu
{inst}
VDD vdd 0 {v}
{src}
CL wdi_edge 0 {CL}
.control
set num_threads=1
pre_osdi {OSDI}/psp103.osdi
pre_osdi {OSDI}/psp103_nqs.osdi
set wr_singlescale
set wr_vecnames
tran 10p {end}n 0 10p
wrdata {OUT}/{tag}.txt {vec} i(vdd)
.endc
.end
"""


def crossings(t, y, th, rising):
    s = y - th
    i = np.where((s[:-1] < 0) & (s[1:] >= 0) if rising else (s[:-1] > 0) & (s[1:] <= 0))[0]
    return t[i] + (t[i + 1] - t[i]) * (-s[i]) / (s[i + 1] - s[i])


def reusable(sp, txt, text, net, end):
    """La corrida guardada sirve si es del mismo banco, posterior al netlist y llegó al final."""
    if not (os.path.exists(sp) and os.path.exists(txt)) or os.path.getmtime(txt) < os.path.getmtime(os.path.join(HERE, NETS[net])):
        return None
    with open(sp) as fh:
        if fh.read() != text:
            return None
    d = np.loadtxt(txt, skiprows=1)
    return d if d.ndim == 2 and d[-1, 0] * 1e9 >= end - 0.1 else None


def run(job):
    net, test, fase, (m, t, v) = job
    tag, text = deck(net, test, fase, m, t, v)
    sp, txt = f'{OUT}/{tag}.sp', f'{OUT}/{tag}.txt'
    d = reusable(sp, txt, text, net, plan(test, fase)[1])
    if d is not None:
        return job, d
    with open(sp, 'w') as fh:
        fh.write(text)
    if os.path.exists(txt):
        os.remove(txt)
    p = subprocess.run(['ngspice', '-b', sp], capture_output=True, text=True, cwd=OUT, timeout=600,
                       env=dict(os.environ, OMP_NUM_THREADS='1'))
    with open(f'{OUT}/{tag}.log', 'w') as fh:
        fh.write(p.stdout + p.stderr)
    d = np.loadtxt(txt, skiprows=1) if os.path.exists(txt) else np.zeros((1, 2))
    if d[-1, 0] * 1e9 < plan(test, fase)[1] - 0.1:
        raise RuntimeError(f'{tag}: transitorio incompleto, ver out/{tag}.log')
    return job, d


def split(d):
    return d[:, 0] * 1e9, {n: d[:, 1 + i] for i, n in enumerate(SIG)}, -d[:, 1 + len(SIG)]


def measure_func(d, v):
    t, s, idd = split(d)
    h, (stim, end) = v / 2, plan('func')
    bad = []
    for te, want in model(stim, end):
        k = np.searchsorted(t, te)
        got = tuple(int(s[n][k] > h) for n in ('meta', 'sync', 'hist', 'wdi_edge'))
        if got != want:
            bad.append(f'{te:g} ns: {got} (esperado {want})')
    up, dn = crossings(t, s['wdi_edge'], h, True), crossings(t, s['wdi_edge'], h, False)
    if len(up) != 4 or len(dn) != 4:
        bad.append(f'{len(up)} pulsos de EDGE (esperados 4)')
        return dict(funcion=' | '.join(bad))
    edge = lambda at: at + TR / 2
    r = dict(tcq_meta_ps=(crossings(t, s['meta'], h, True)[0] - edge(15)) * 1e3, tedge_r_ps=(up[0] - edge(25)) * 1e3,
             tedge_f_ps=(dn[0] - edge(35)) * 1e3, tpor_ps=(dn[2] - edge(118)) * 1e3, ancho_ns=dn[0] - up[0])
    w = (t >= 60) & (t <= 70)                        # reposo: WDI quieto, solo conmuta CLK
    r['e_reposo_fJ'] = v * np.trapezoid(idd[w], t[w]) * 1e6
    r['funcion'] = 'OK' if not bad else ' | '.join(bad)
    return r


def measure_fase(d, v):
    t, s, _ = split(d)
    up, dn = crossings(t, s['wdi_edge'], v / 2, True), crossings(t, s['wdi_edge'], v / 2, False)
    if len(up) != 1 or len(dn) != 1:
        return dict(pulsos=len(up), ancho_ns=np.nan, ciclo=-1, tcq_meta_ps=np.nan, ok=False)
    ciclo = int((up[0] - 25) // T)                   # 0: lo tomó el flanco de 15 ns; 1: el siguiente
    tm = (crossings(t, s['meta'], v / 2, True)[-1] - (15 + T * ciclo + TR / 2)) * 1e3
    w = dn[0] - up[0]
    return dict(pulsos=1, ancho_ns=w, ciclo=ciclo, tcq_meta_ps=tm, ok=ciclo in (0, 1) and abs(w - T) < 0.1)


def write(name, rows):
    with open(f'{RES}/wdi_input_pex_vs_sch_{name}.csv', 'w', newline='') as fh:
        w = csv.DictWriter(fh, rows[0].keys())
        w.writeheader()
        for r in rows:
            w.writerow({k: f'{x:.5g}' if isinstance(x, (float, np.floating)) and k.endswith(('_ps', '_fJ', '_ns')) else x
                        for k, x in r.items()})


def main():
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(RES, exist_ok=True)
    jobs = [(n, 'func', 0, c) for n in NETS for c in GRID] + [(n, 'fase', f, c) for n in NETS for c in CASOS for f in FASES]
    func, fase, curves = [], [], []
    with cf.ThreadPoolExecutor(JOBS) as ex:
        for (net, test, f, (m, t, v)), d in ex.map(run, jobs):
            head = dict(netlist=net, mos=m, T_C=t, VDD_V=v)
            if test == 'func':
                func.append(dict(head, **measure_func(d, v)))
                if (m, t, v) == TIPICO:
                    ts, s, _ = split(d)
                    g = np.arange(0, plan('func')[1], 0.01)
                    curves += [dict(netlist=net, t_ns=f'{x:.2f}', **{n: f'{y:.3f}' for n, y in zip(SIG, row)})
                               for x, row in zip(g, np.array([np.interp(g, ts, s[n]) for n in SIG]).T)]
            else:
                fase.append(dict(head, fase_ps=f, **measure_fase(d, v)))
    write('resumen', func)
    write('fase', fase)
    write('curvas', curves)
    bad = [r for r in func if r['funcion'] != 'OK']
    print(f'func: {len(func)} corridas, función incorrecta en {len(bad)}')
    for r in bad[:6]:
        print('  ', r)
    print(f'fase: {len(fase)} corridas, {sum(not r["ok"] for r in fase)} mal')
    for r in [r for r in fase if not r['ok']][:6]:
        print('  ', r)
    for n in NETS:
        for m, t, v in CASOS:
            print('  ', n, m, ' '.join(f"{r['fase_ps']:+d}:{r['ciclo']}({r['tcq_meta_ps']:.0f})" for r in fase if (r['netlist'], r['mos']) == (n, m)))
    if not bad:
        for k in [k for k in func[0] if k.endswith(('_ps', '_fJ', '_ns'))]:
            a, b = ({(r['mos'], r['T_C'], r['VDD_V']): r[k] for r in func if r['netlist'] == n} for n in ('sch', 'pex'))
            d = [(b[c] / a[c] - 1) * 100 for c in a]
            print(f'{k:12s} sch {min(a.values()):7.2f}..{max(a.values()):7.2f} pex {min(b.values()):7.2f}..{max(b.values()):7.2f}'
                  f'  delta {min(d):+.1f}..{max(d):+.1f} % | nominal {a[TIPICO]:.2f} -> {b[TIPICO]:.2f}')


if __name__ == '__main__':
    main()
