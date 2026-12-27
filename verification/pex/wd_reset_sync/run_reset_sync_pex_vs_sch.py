#!/usr/bin/env python3
"""Esquemático vs PEX de wd_reset_sync. CLK de 5 ns (flancos de 50 ps): el retardo se mide en flancos, así que el tiempo
se puede comprimir. POR_B con 300 fF, la carga estimada en el top (counter17, WDI_INPUT y wd_control).

Pruebas (SYNC, EN, C4 y D0..D4 se comparan ciclo a ciclo con un modelo del contador):
  libera    POR_RAW_N sube, se cuentan los flancos hasta POR_B; después CLK se detiene y POR_RAW_N cae: POR_B tiene que
            bajar sin reloj (27 condiciones: mos tt, ss, ff x -40, 27, 85 C x 1,08, 1,2, 1,32 V)
  reinicio  POR_RAW_N cae 2 ns en medio de la cuenta: la cuenta vuelve a empezar completa (3 esquinas)
  fase      POR_RAW_N sube entre 100 ps antes y 100 ps después del flanco de CLK: 34 o 35 flancos (3 esquinas x 9)
  ruido     PEX con los drivers del top (and2_1 en POR_RAW_N, buf_4 en CLK): cuánto baja POR_RAW_N por el acople

Dentro del contenedor:  python3 run_reset_sync_pex_vs_sch.py [--jobs N] [--solo prueba]
Salida: resultados/reset_sync_pex_vs_sch_{libera,reinicio,fase,ruido,curvas}.csv (curvas: tt). out/ queda fuera de git
y se reutiliza si el banco y el netlist no cambiaron."""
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
LIB = PDK + '/libs.ref/sg13g2_stdcell/spice/sg13g2_stdcell.spice'
OUT, RES = os.path.join(HERE, 'out'), os.path.join(HERE, 'resultados')
NETS = {'sch': 'wd_reset_sync_sch.spice', 'pex': 'wd_reset_sync_pex.spice'}
TIPICO = ('tt', 27, 1.2)
CASOS = [('ss', -40, 1.08), TIPICO, ('ff', 85, 1.32)]
GRID = list(itertools.product(['tt', 'ss', 'ff'], [-40, 27, 85], [1.08, 1.2, 1.32]))
FASES = [-100, -75, -50, -25, 0, 25, 50, 75, 100]    # ps, POR_RAW_N respecto del flanco de CLK
T, TR, CL, N = 5.0, 0.05, '300f', 34                 # ns, ns, carga de POR_B, flancos esperados
PASO = dict(libera='20p', reinicio='20p', fase='10p', ruido='5p')
SIG = ['clk', 'por_raw_n', 'sync', 'en', 'c4', 'd0', 'd1', 'd2', 'd3', 'd4', 'por_b']
INT = SIG[2:-1]                                      # internas: en el esquemático van con el prefijo de la instancia


def plan(test, fase=0):
    """CLK (número de flancos), POR_RAW_N (ns, nivel) y duración. El flanco k de CLK arranca en 5·k − 1 ns."""
    if test == 'libera':                             # 34 flancos, 3 más con POR_B en alto y CLK queda en 0
        return 37, [(0, 0), (2, 1), (190, 0)], 193.0
    if test == 'reinicio':
        return 56, [(0, 0), (2, 1), (85.5, 0), (87.5, 1)], 268.0
    if test == 'fase':
        return 40, [(0, 0), (4 + fase * 1e-3, 1)], 184.0
    return 6, [(0, 0), (2, 1)], 26.0


def edges(n):
    return [4 + T * k for k in range(n)]


def level(points, t):
    return [lv for x, lv in points if x <= t][-1]


def model(n, por, end):
    """(SYNC, EN, C4, D0..D4, POR_B) esperados 2 ns después de cada flanco. Si POR_RAW_N cae en el medio,
    se mira 1,5 ns después de la caída (el borrado tarda hasta 0,6 ns en ss, -40 C, PEX) y antes de que vuelva a subir."""
    a = b = q = d = 0
    out = []
    for t in edges(n):
        if not level(por, t):
            a = b = q = d = 0
        else:
            en = b and not q
            c4 = en and d == 31
            a, b, q, d = 1, a, int(q or c4), (d + en) % 32
        if any(t < x <= t + 2 and lv == 0 for x, lv in por) or not level(por, t + 2):
            a = b = q = d = 0
        en = int(b and not q)
        te = max([t + 2] + [x + 1.5 for x, lv in por if lv == 0 and t < x <= t + 2])
        out.append((te, (b, en, int(en and d == 31), *[(d >> k) & 1 for k in range(5)], q)))
    return [x for x in out if x[0] < end]


def pwl(points, v):
    return 'PWL(' + ' '.join([f'0 {points[0][1] * v}'] + [f'{t:.6g}n {a * v} {t + TR:.6g}n {b * v}'
                                                          for (_, a), (t, b) in zip(points, points[1:])]) + ')'


def netlist(net):
    """El extraído se ajusta para simular: sin los capacitores de valor 0 que escribe magic y con 1 GOhm a VSS en los
    nodos sin camino de continua (el poly de las celdas de relleno), que dejan la matriz singular."""
    with open(os.path.join(HERE, NETS[net])) as fh:
        s = fh.read()
    if net == 'sch':
        return s
    s = re.sub(r'(?m)^C\S+ \S+ \S+ 0(\.0*)?[a-z]*[ \t]*\n', '', s.replace('\n+', ' '))
    up = {}

    def root(n):
        while up.setdefault(n, n) != n:
            n = up[n]
        return n
    lines, gates, nodes = [x.split() for x in s.splitlines()], set(), set()
    for w in lines:
        if w and w[0][0] == 'X':                     # drenador, compuerta, fuente, sustrato
            up[root(w[1])] = root(w[3])
            gates.add(w[2])
            nodes |= set(w[1:5])
        elif w and w[0][0] in 'RC':
            nodes |= set(w[1:3])
            if w[0][0] == 'R':
                up[root(w[1])] = root(w[2])
    ok = {root(p) for p in re.search(r'(?m)^\.subckt\s+\S+\s+(.+)$', s).group(1).split()}
    loose = sorted(n for n in nodes if root(n) not in ok)
    assert not gates & set(loose), 'hay compuertas flotantes'
    return re.sub(r'(?m)^\.ends', ''.join(f'Rfill{i} {n} VSS 1g\n' for i, n in enumerate(loose)) + '.ends', s, count=1)


def deck(net, test, fase, m, t, v):
    tag = f'{net}_{test}' + (f'{fase:+d}' if test == 'fase' else '') + f'_{m}_{t}_{v}'
    n, por, end = plan(test, fase)
    ports = re.search(r'^\.subckt\s+wd_reset_sync\s+(.+)$', netlist(net).replace('\n+', ' '), re.M).group(1).split()
    inst = 'X1 ' + ' '.join(dict(VDD='vdd', VSS='0').get(p, p.lower()) for p in ports) + ' wd_reset_sync'
    vec = ' '.join(f'v(x1.{s})' if net == 'sch' and s in INT else f'v({s})' for s in SIG)
    clk = [(0, 0)] + [p for x in edges(n) for p in ((x, 1), (x + T / 2, 0))]
    src = f'VCLK clk 0 {pwl(clk, v)}\nVPOR por_raw_n 0 {pwl(por, v)}'
    if test == 'ruido':
        with open(LIB) as fh:
            lib = fh.read()
        src, add = src.replace('VCLK clk', 'VCLK clk_i').replace('VPOR por_raw_n', 'VPOR por_i'), f'\n.include {LIB}'
        for c, pins in (('sg13g2_buf_4', dict(A='clk_i', X='clk')), ('sg13g2_and2_1', dict(A='por_i', B='vdd', X='por_raw_n'))):
            order = re.search(rf'(?im)^\.subckt\s+{c}\s+(.+)$', lib).group(1).split()
            add += f'\nXd_{c} ' + ' '.join(dict(pins, VDD='vdd', VSS='0')[p.upper()] for p in order) + f' {c}'
        src += add
    return tag, end, f"""* wd_reset_sync {tag}
.lib {MOD}/cornerMOSlv.lib mos_{m}
.include {OUT}/{net}.spice
.temp {t}
.option method=gear maxord=2 reltol=1e-3 klu
{inst}
VDD vdd 0 {v}
{src}
CL por_b 0 {CL}
.control
set num_threads=1
pre_osdi {OSDI}/psp103.osdi
pre_osdi {OSDI}/psp103_nqs.osdi
set wr_singlescale
set wr_vecnames
save {vec} i(vdd)
tran 10p {end}n 0 {PASO[test]}
wrdata {OUT}/{tag}.txt {vec} i(vdd)
.endc
.end
"""


def run(job):
    net, test, fase, (m, t, v) = job
    tag, end, text = deck(net, test, fase, m, t, v)
    sp, txt = f'{OUT}/{tag}.sp', f'{OUT}/{tag}.txt'

    def load():
        d = np.loadtxt(txt, skiprows=1) if os.path.exists(txt) else np.zeros((1, 2))
        return d if d.ndim == 2 and d[-1, 0] * 1e9 >= end - 0.1 else None
    if os.path.exists(sp) and os.path.exists(txt) and os.path.getmtime(txt) > os.path.getmtime(os.path.join(HERE, NETS[net])):
        with open(sp) as fh:
            if fh.read() == text and (d := load()) is not None:
                return job, d
    with open(sp, 'w') as fh:
        fh.write(text)
    if os.path.exists(txt):
        os.remove(txt)
    p = subprocess.run(['ngspice', '-b', sp], capture_output=True, text=True, cwd=OUT, timeout=900,
                       env=dict(os.environ, OMP_NUM_THREADS='1'))
    with open(f'{OUT}/{tag}.log', 'w') as fh:
        fh.write(p.stdout + p.stderr)
    if (d := load()) is None:
        raise RuntimeError(f'{tag}: transitorio incompleto, ver out/{tag}.log')
    return job, d


def split(d):
    return d[:, 0] * 1e9, {n: d[:, 1 + i] for i, n in enumerate(SIG)}, -d[:, 1 + len(SIG)]


def crossings(t, y, th, rising):
    s = y - th
    i = np.where((s[:-1] < 0) & (s[1:] >= 0) if rising else (s[:-1] > 0) & (s[1:] <= 0))[0]
    return t[i] + (t[i + 1] - t[i]) * (-s[i]) / (s[i + 1] - s[i])


def check(d, v, test):
    """Diferencias con el modelo, ciclo a ciclo."""
    t, s, _ = split(d)
    bad = []
    for te, want in model(*plan(test)):
        k = np.searchsorted(t, te)
        got = tuple(int(s[x][k] > v / 2) for x in SIG[2:])
        if got != want:
            bad.append(f'{te:g} ns: {got} (esperado {want})')
    return bad


def flancos(rel, up, n):
    """Flancos de CLK entre la liberación y la subida de POR_B, incluido el que la produce."""
    return sum(rel < e + TR / 2 < up for e in edges(n))


def measure(test, d, v, fase):
    t, s, idd = split(d)
    n, por, end = plan(test, fase)
    h = v / 2
    up, dn = crossings(t, s['por_b'], h, True), crossings(t, s['por_b'], h, False)
    if test == 'ruido':
        w = t > 3
        return dict(baja_mV=1e3 * (v - s['por_raw_n'][w].min()))
    if test == 'fase':
        r = dict(subidas=len(up), bajadas=len(dn), flancos=flancos(por[1][0] + TR / 2 - 1e-6, up[0], n) if len(up) else -1)
        k = crossings(t, s['sync'], h, True)
        r['flancos_sync'] = flancos(por[1][0] + TR / 2 - 1e-6, k[0], n) if len(k) == 1 else -1
        r['ok'] = r['subidas'] == 1 and r['bajadas'] == 0 and r['flancos'] in (34, 35) and r['flancos'] == r['flancos_sync'] + 32
        return r
    bad = check(d, v, test)
    if test == 'reinicio':
        rel = por[-1][0]
        k = flancos(rel, up[0], n) if len(up) == 1 else -1
        return dict(flancos=k, sin_pulsos=len(up) == 1 and len(dn) == 0, funcion='OK' if not bad and k == N else ' | '.join(bad) or 'mal')
    if len(up) != 1 or len(dn) != 1:
        return dict(flancos=-1, funcion=f'{len(up)} subidas y {len(dn)} bajadas de POR_B')
    k = flancos(por[1][0], up[0], n)
    y = s['por_b']
    e = lambda a, b: v * np.trapezoid(idd[(t >= a) & (t <= b)], t[(t >= a) & (t <= b)]) * 1e6
    sl = crossings(t, y, 0.1 * v, False)[-1] - crossings(t, y, 0.9 * v, False)[0]
    r = dict(flancos=k, tclk_porb_ps=(up[0] - edges(n)[k - 1] - TR / 2) * 1e3, tbaja_ps=(dn[0] - por[2][0] - TR / 2) * 1e3,
             tcaida_ps=sl * 1e3, tcarry_ps=(crossings(t, s['c4'], h, True)[-1] - edges(n)[32] - TR / 2) * 1e3,
             e_cuenta_fJ=e(edges(n)[2] - 1, edges(n)[18] - 1) / 16, e_reposo_fJ=e(edges(n)[35] - 1, edges(n)[36] - 1))
    r['funcion'] = 'OK' if not bad and k == N else ' | '.join(bad) or 'mal'
    return r


def write(name, rows):
    with open(f'{RES}/reset_sync_pex_vs_sch_{name}.csv', 'w', newline='') as fh:
        w = csv.DictWriter(fh, max(rows, key=len).keys())
        w.writeheader()
        for r in rows:
            w.writerow({k: f'{x:.5g}' if isinstance(x, (float, np.floating)) and k.endswith(('_ps', '_fJ', '_mV')) else x
                        for k, x in r.items()})


def main():
    arg = lambda k, d: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
    jobs, solo = int(arg('--jobs', 4)), arg('--solo', None)
    for p in (OUT, RES):
        os.makedirs(p, exist_ok=True)
    for n in NETS:
        with open(f'{OUT}/{n}.spice', 'w') as fh:
            fh.write(netlist(n))
    J = [(n, 'libera', 0, c) for n in NETS for c in GRID] + [(n, 'reinicio', 0, c) for n in NETS for c in CASOS] \
        + [(n, 'fase', f, c) for n in NETS for c in CASOS for f in FASES] \
        + [('pex', 'ruido', 0, c) for c in (TIPICO, ('ff', -40, 1.32))]
    J = [j for j in J if solo in (None, j[1])]
    rows, curves = {}, []
    with cf.ThreadPoolExecutor(jobs) as ex:
        for (net, test, f, (m, t, v)), d in ex.map(run, J):
            head = dict(netlist=net, mos=m, T_C=t, VDD_V=v)
            if test == 'fase':
                head['fase_ps'] = f
            rows.setdefault(test, []).append(dict(head, **measure(test, d, v, f)))
            if (m, t, v) == TIPICO and test in ('libera', 'reinicio'):
                ts, s, _ = split(d)
                g = np.arange(0, plan(test)[2], 0.05)
                if test == 'libera':
                    g = np.unique(np.round(np.r_[g, np.arange(189.8, 191.5, 0.005), np.arange(168.8, 171, 0.005)], 3))
                curves += [dict(netlist=net, prueba=test, t_ns=f'{x:.3f}', **{n: f'{y:.3g}' for n, y in zip(SIG, row)})
                           for x, row in zip(g, np.array([np.interp(g, ts, s[n]) for n in SIG]).T)]
    for k, r in rows.items():
        write(k, r)
    if curves:
        write('curvas', curves)
    for k in ('libera', 'reinicio'):
        r = rows.get(k, [])
        print(f"{k}: {len(r)} corridas, mal {sum(x['funcion'] != 'OK' for x in r)}, flancos {sorted({x['flancos'] for x in r})}")
        for x in [x for x in r if x['funcion'] != 'OK'][:4]:
            print('  ', str(x)[:600])
    r = rows.get('fase', [])
    print(f"fase: {len(r)} corridas, mal {sum(not x['ok'] for x in r)}")
    for n, c in itertools.product(NETS, CASOS):
        print('  ', n, c[0], ' '.join(f"{x['fase_ps']:+d}:{x['flancos']}" for x in r if (x['netlist'], x['mos']) == (n, c[0])))
    for x in rows.get('ruido', []):
        print(f"ruido {x['mos']}: POR_RAW_N baja {x['baja_mV']:.0f} mV")
    r = rows.get('libera', [])
    if r and all(x['funcion'] == 'OK' for x in r):
        for k in [k for k in r[0] if k.endswith(('_ps', '_fJ'))]:
            a, b = ({(x['mos'], x['T_C'], x['VDD_V']): x[k] for x in r if x['netlist'] == n} for n in NETS)
            d = [(b[c] / a[c] - 1) * 100 for c in a]
            print(f'{k:13s} sch {min(a.values()):7.1f}..{max(a.values()):7.1f} pex {min(b.values()):7.1f}..{max(b.values()):7.1f}'
                  f'  delta {min(d):+.1f}..{max(d):+.1f} % | tt {a[TIPICO]:.1f} -> {b[TIPICO]:.1f}')


if __name__ == '__main__':
    main()
