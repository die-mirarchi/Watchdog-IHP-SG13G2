#!/usr/bin/env python3
"""Esquemático vs PEX de counter17, CLK de 10 ns con flancos de 50 ps, 10 fF en T00, T01, T10 y Q10_N.

Pruebas (la cuenta se precarga fijando el nodo del latch esclavo de cada flip-flop con .ic):
  func     reset, 18 cuentas desde 0, borrado síncrono y reset asíncrono           (3 esquinas)
  t01, t00, t10   precarga N-2: cuenta N-1 y N (sube la toma), después CLR a 0      (3 esquinas)
  carry    precarga 65534: 65535 (el acarreo recorre los 17 bits) y 65536, y CLR    (27 condiciones)
Esquinas: ss/-40/1.08, tt/27/1.2, ff/85/1.32; condiciones: mos tt, ss, ff x -40, 27, 85 C x 1.08, 1.2, 1.32 V.

Dentro del contenedor:  python3 run_counter17_pex_vs_sch.py [--jobs N] [--prueba nombre] [--tipico] [--paso 10p]
Salida: resultados/counter17_pex_vs_sch_resumen.csv y _curvas_<prueba>.csv (esquina típica). out/ queda fuera de git y permite retomar."""
import concurrent.futures as cf
import csv
import itertools
import os
import re
import subprocess
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PDK = os.path.join(os.environ.get('PDK_ROOT', '/foss/pdks'), 'ihp-sg13g2')
MOD, OSDI = PDK + '/libs.tech/ngspice/models', PDK + '/libs.tech/ngspice/osdi'
OUT, RES = os.path.join(HERE, 'out'), os.path.join(HERE, 'resultados')
NETS = {'sch': 'counter17_sch.spice', 'pex': 'counter17_pex.spice'}
TIPICO = ('tt', 27, 1.2)
CASOS = [('ss', -40, 1.08), TIPICO, ('ff', 85, 1.32)]
GRID = list(itertools.product(['tt', 'ss', 'ff'], [-40, 27, 85], [1.08, 1.2, 1.32]))
PRE = {'t01': 1022, 't00': 10238, 't10': 102398, 'carry': 65534}
T, TR, CL = 10.0, 0.05, '10f'
QS = ['t01' if b == 10 else f'q{b}' for b in range(17)]
SIG = ['clk', 'clr', 'por_b', 'c16', 't00', 't10', 'q10_n', *QS]


def arg(name, default):
    return type(default)(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default


def pwl(points, vdd):
    out = [f'0 {points[0][1] * vdd}']
    for (_, a), (t, b) in zip(points, points[1:]):
        out.append(f'{t}n {a * vdd} {t + TR}n {b * vdd}')
    return 'PWL(' + ' '.join(out) + ')'


def plan(test):
    """Estímulos, duración (ns) y cuentas esperadas [(t_ns, valor)] justo antes del flanco siguiente."""
    if test == 'func':                              # flancos en 5, 15, ...; 18 cuentas, CLR en el 19, 2 más, POR
        n = 21
        seq = list(range(1, 19)) + [0, 1, 2]
        clr, por = [(0, 0), (181, 1), (191, 0)], [(0, 0), (2, 1), (211, 0)]
        exp = [(5 + T * i + 9, c) for i, c in enumerate(seq)][:-1] + [(210.5, 2), (214, 0)]
        end = 215.0
    else:
        n, p = 3, PRE[test]
        clr, por, end = [(0, 0), (21, 1)], [(0, 1)], 34.5
        exp = [(4, p), (14, p + 1), (24, p + 2), (34, 0)]
    clk = [(0, 0)] + [(t, lv) for i in range(n) for t, lv in ((5 + T * i, 1), (10 + T * i, 0))]
    return dict(clk=clk, clr=clr, por_b=por), end, exp


def netlist(net):
    with open(os.path.join(HERE, NETS[net])) as fh:
        return re.sub(r'\n\+', ' ', fh.read())


def tie_floating(text):
    """Nodos sin camino de continua (el poly de las 7 celdas de relleno): 1 GOhm a VSS, o la matriz es singular."""
    ports, up = re.search(r'^\.subckt\s+\S+\s+(.+)$', text, re.M).group(1).split(), {}

    def root(n):
        up.setdefault(n, n)
        while up[n] != n:
            n = up[n]
        return n
    for w in (line.split() for line in text.splitlines()):
        if w and w[0][0] == 'X':
            root(w[2]), root(w[4])
            up[root(w[1])] = root(w[3])
        elif w and w[0][0] in 'RC':
            a, b = root(w[1]), root(w[2])
            if w[0][0] == 'R':
                up[a] = b
    ok = {root(p) for p in ports}
    gates = {w[2] for w in (line.split() for line in text.splitlines()) if w and w[0][0] == 'X'}
    loose = sorted(n for n in up if root(n) not in ok)
    assert not gates & set(loose), 'hay compuertas flotantes'
    text = re.sub(r'^C\d+ \S+ \S+ 0\n', '', text, flags=re.M)     # magic escribe ~2800 capacitores nulos
    ties = ''.join(f'Rfill{i} {n} VSS 1g\n' for i, n in enumerate(loose))
    return re.sub(r'^\.ends', ties + '.ends', text, count=1, flags=re.M), len(loose)


def latches(net, text):
    """Nodos del latch esclavo (net2 del dfrbp_1) de cada bit: es la compuerta del inversor que maneja Q_N."""
    if net == 'sch':
        return [[f'x1.x{b + 1}.x1.net2'] for b in range(17)]
    base = lambda n: n.split('.')[0]
    mos = [w.split()[1:5] for w in text.splitlines() if w.startswith('X') and 'sg13_lv_nmos' in w]
    nodes = {}
    for line in text.splitlines():
        if line[:1] in 'XRC':
            for n in line.split()[1:5]:
                nodes.setdefault(base(n), set()).add(n)
    out = []
    for b in range(17):
        qn = 'Q10_N' if b == 10 else f'QN{b}'
        g = {base(m[1]) for m in mos if qn in (base(m[0]), base(m[2]))}
        g = {x for x in g if x not in ('Q11', 'CLK')}
        assert len(g) == 1, (qn, g)
        out.append([f'x1.{n}'.lower() for n in sorted(nodes[g.pop()])])
    return out


TEXT = {n: netlist(n) for n in NETS} if all(os.path.exists(os.path.join(HERE, f)) for f in NETS.values()) else {}


def deck(net, test, m, t, v):
    tag = f'{net}_{test}_{m}_{t}_{v}'
    stim, end, _ = plan(test)
    ports = re.search(r'^\.subckt\s+counter17\s+(.+)$', TEXT[net], re.M | re.I).group(1).split()
    fixed = dict(VDD='vdd', VSS='0', HI='vdd')
    inst = 'X1 ' + ' '.join(fixed.get(p, p.lower()) for p in ports) + ' counter17'
    # en el esquemático los nodos internos se leen por jerarquía
    name = (lambda s: s) if net == 'pex' else \
        (lambda s: f'x1.{s}' if re.fullmatch(r'q\d+', s) else 'x1.net16' if s == 'c16' else s)
    ic = ''
    if test in PRE:
        for b, nodes in enumerate(latches(net, TEXT[net])):
            ic += '.ic ' + ' '.join(f'v({n})={(PRE[test] >> b & 1) * v}' for n in nodes) + '\n'
    src = '\n'.join(f'V{s} {s} 0 {pwl(p, v)}' for s, p in stim.items())
    load = '\n'.join(f'CL{i} {n} 0 {CL}' for i, n in enumerate(('t00', 't01', 't10', 'q10_n')))
    step = arg('--paso', '40p' if test == 'func' else '10p')      # con 20p los retardos suben 1,3 %
    return tag, f"""* counter17 {net} {test} -- mos_{m}, {t} C, VDD={v}
.lib {MOD}/cornerMOSlv.lib mos_{m}
.include {OUT}/{net}.spice
.temp {t}
.option method=gear maxord=2 reltol=1e-3 klu
{inst}
VDD vdd 0 {v}
{src}
{load}
{ic}.save {' '.join(f'v({name(s)})' for s in SIG)} i(vdd)
.control
set num_threads=1
pre_osdi {OSDI}/psp103.osdi
pre_osdi {OSDI}/psp103_nqs.osdi
set wr_singlescale
set wr_vecnames
tran {step} {end}n 0 {step}
wrdata {OUT}/{tag}.txt {' '.join(f'v({name(s)})' for s in SIG)} i(vdd)
.endc
.end
"""


def cross(t, y, th, rising, after):
    s = y - th
    i = np.where((s[:-1] < 0) & (s[1:] >= 0) if rising else (s[:-1] > 0) & (s[1:] <= 0))[0]
    i = i[t[i + 1] >= after]
    if not len(i):
        return np.nan
    k = i[0]
    return t[k] + (t[k + 1] - t[k]) * (-s[k]) / (s[k + 1] - s[k])


def measure(test, d, v):
    t, h = d[:, 0] * 1e9, v / 2                     # ns
    s = {n: d[:, 1 + i] for i, n in enumerate(SIG)}
    idd = -d[:, 1 + len(SIG)]
    bad = []
    for te, want in plan(test)[2]:
        k = min(np.searchsorted(t, te), len(t) - 1)
        got = sum(int(s[q][k] > h) << b for b, q in enumerate(QS))
        bit = lambda b: want >> b & 1
        taps = (int(s['t00'][k] > h), int(s['t10'][k] > h), int(s['q10_n'][k] > h))
        if got != want or taps != (bit(13) & bit(11), bit(12) & bit(15) & bit(16), 1 - bit(10)):
            bad.append(f'{te:g} ns: {got} (esperado {want}), tomas {taps}')
    d_ps = lambda sig, rising, edge: (cross(t, s[sig], h, rising, edge - 1) - (edge + TR / 2)) * 1e3
    r = dict(tcq0_ps=np.nan, tcarry_ps=np.nan, tcq16_ps=np.nan, ttap_ps=np.nan, tpor_ps=np.nan, e_ciclo_fJ=np.nan)
    if test == 'carry':
        r.update(tcq0_ps=d_ps('q0', True, 5), tcarry_ps=d_ps('c16', True, 5), tcq16_ps=d_ps('q16', True, 15))
    elif test in PRE:
        r.update(ttap_ps=d_ps(test, True, 15))
    else:
        w = (t >= 14) & (t <= 174)                  # 16 ciclos seguidos: cuentas 2 a 17
        r.update(tcq0_ps=d_ps('q0', True, 5), tpor_ps=d_ps('q1', False, 211),
                 e_ciclo_fJ=v * np.trapezoid(idd[w], t[w]) / 16 * 1e6)
    r['funcion'] = 'OK' if not bad else ' | '.join(bad)
    return r


def reusable(sp, txt, text, net):
    """Una corrida interrumpida se retoma: vale el resultado si no cambiaron ni el banco ni el netlist."""
    if not (os.path.exists(sp) and os.path.exists(txt)) or os.path.getmtime(txt) < os.path.getmtime(net):
        return False
    with open(sp) as fh:
        return fh.read() == text


def run(job):
    net, test, (m, t, v) = job
    tag, text = deck(net, test, m, t, v)
    sp, txt = f'{OUT}/{tag}.sp', f'{OUT}/{tag}.txt'
    full = (plan(test)[1] - 0.1) * 1e-9
    if reusable(sp, txt, text, f'{OUT}/{net}.spice'):
        data = np.loadtxt(txt, skiprows=1)
        if data[-1, 0] >= full:
            return job, data, 0
    with open(sp, 'w') as fh:
        fh.write(text)
    if os.path.exists(txt):
        os.remove(txt)
    t0 = time.time()
    p = subprocess.run(['ngspice', '-b', sp], capture_output=True, text=True, cwd=OUT, timeout=900,
                       env=dict(os.environ, OMP_NUM_THREADS='1'))
    with open(f'{OUT}/{tag}.log', 'w') as fh:
        fh.write(p.stdout + p.stderr)
    data = np.loadtxt(txt, skiprows=1) if os.path.exists(txt) else np.zeros((1, 2))
    if data[-1, 0] < full:
        raise RuntimeError(f'{tag}: transitorio incompleto, ver out/{tag}.log')
    return job, data, time.time() - t0


def main():
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(RES, exist_ok=True)
    only, typ = arg('--prueba', ''), '--tipico' in sys.argv
    jobs = [(n, p, c) for p in ('func', 'carry', 't01', 't00', 't10') if only in ('', p)
            for c in ([TIPICO] if typ else GRID if p == 'carry' else CASOS) for n in ('pex', 'sch')]
    for net in NETS:                                # copias que se simulan
        text, n = tie_floating(TEXT[net]) if net == 'pex' else (TEXT[net], 0)
        assert n in (0, 7), f'{n} nodos flotantes; se esperaban los 7 rellenos'
        path, text = f'{OUT}/{net}.spice', text + '\n'
        if not os.path.exists(path) or open(path).read() != text:
            with open(path, 'w') as fh:
                fh.write(text)
    rows, slow = [], 0
    with cf.ThreadPoolExecutor(arg('--jobs', 4)) as ex:
        for (net, test, (m, t, v)), d, dt in ex.map(run, jobs):
            rows.append(dict(netlist=net, prueba=test, mos=m, T_C=t, VDD_V=v, **measure(test, d, v)))
            slow = max(slow, dt)
            if (m, t, v) == TIPICO:
                g = np.arange(0, plan(test)[1], 0.05 if test == 'func' else 0.01 if test in ('carry', 't10') else 0.02)
                np.savez_compressed(f'{OUT}/curva_{net}_{test}.npz', t_ns=g,
                                    **{s: np.interp(g * 1e-9, d[:, 0], d[:, 1 + i]) for i, s in enumerate(SIG)})
    parcial = '_parcial' if only or typ else ''
    with open(f'{RES if not parcial else OUT}/counter17_pex_vs_sch_resumen{parcial}.csv', 'w', newline='') as fh:
        w = csv.DictWriter(fh, rows[0].keys())
        w.writeheader()
        for r in rows:
            w.writerow({k: ('' if np.isnan(x) else f'{x:.5g}') if k.endswith(('_ps', '_fJ')) else x for k, x in r.items()})
    if not parcial:
        for test in ('func', *PRE):
            with open(f'{RES}/counter17_pex_vs_sch_curvas_{test}.csv', 'w', newline='') as fh:
                w = csv.writer(fh)
                w.writerow(['netlist', 't_ns', *SIG])
                for net in NETS:
                    z = dict(np.load(f'{OUT}/curva_{net}_{test}.npz'))
                    w.writerows([net, f'{z["t_ns"][k]:.2f}', *(f'{z[s][k]:.3f}' for s in SIG)] for k in range(len(z['t_ns'])))
    bad = [r for r in rows if r['funcion'] != 'OK']
    print(f'{len(rows)} corridas (la más lenta {slow:.0f} s), función incorrecta en {len(bad)}')
    for r in bad[:8]:
        print('  ', r['netlist'], r['prueba'], r['mos'], r['T_C'], r['VDD_V'], r['funcion'][:200])
    for test in ('func', 'carry', *PRE):
        for k in ('tcq0_ps', 'tcarry_ps', 'tcq16_ps', 'ttap_ps', 'tpor_ps', 'e_ciclo_fJ'):
            a, b = ({(r['mos'], r['T_C'], r['VDD_V']): r[k] for r in rows if (r['netlist'], r['prueba']) == (n, test)}
                    for n in ('sch', 'pex'))
            if not a or np.isnan(list(a.values())).all() or (test == 'carry' and k == 'ttap_ps'):
                continue
            d = [(b[c] / a[c] - 1) * 100 for c in a]
            nom = f'{a[TIPICO]:.1f} -> {b[TIPICO]:.1f}' if TIPICO in a else ''
            print(f'{test:6s}{k:11s} sch {min(a.values()):7.1f}..{max(a.values()):7.1f} pex {min(b.values()):7.1f}..'
                  f'{max(b.values()):7.1f}  delta {min(d):+.1f}..{max(d):+.1f} %  | nominal {nom}')


if __name__ == '__main__':
    main()
