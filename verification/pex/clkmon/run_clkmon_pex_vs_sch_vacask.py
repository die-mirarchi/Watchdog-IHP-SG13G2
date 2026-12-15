#!/usr/bin/env python3
"""wd_clkmon: esquemático vs PEX con VACASK (mismo banco y casos que run_clkmon_pex_vs_sch.py, que usa ngspice).
Para usar fuera del contenedor, donde ngspice no carga OSDI 0.5: pip install vacask (trae openvaf-r) y
PDK convertido con `python3 -m vacask.sg13g2tovc` (método de clkmon_resistor_02-12/vacask/vc.py).
Escribe out/cm_<red>_<caso>_<T>_<VDD>[_t03].txt con las mismas columnas que wrdata de ngspice, así
analyze_clkmon.py sirve para los dos simuladores.
Uso: PDK_ROOT=<pdk con libs.tech/vacask> python3 run_clkmon_pex_vs_sch_vacask.py [--jobs N] [--solo tt]"""
import os, re, sys, tempfile, time, numpy as np, concurrent.futures as cf
import vacask, vacask.rawfile as rf
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from run_clkmon_pex_vs_sch import CASOS, clk_edges, TEND, TR
P = os.path.join(os.environ.get('PDK_ROOT', '/foss/pdks'), 'ihp-sg13g2')
OUT = os.path.join(HERE, 'out'); os.makedirs(OUT, exist_ok=True)
JOBS = int(sys.argv[sys.argv.index('--jobs') + 1]) if '--jobs' in sys.argv else 2
SOLO = sys.argv[sys.argv.index('--solo') + 1] if '--solo' in sys.argv else None
vacask.setup()
vacask.simulator.prependIncludePath([P + '/libs.tech/vacask/models', P + '/libs.ref/sg13g2_stdcell/vacask'])
vacask.simulator.prependModulePath([P + '/libs.tech/vacask/osdi', os.path.join(os.path.dirname(vacask.__file__), 'mod')])

def sim(net, analyses, opts=None):
    st = vacask.Status(); tab = vacask.ParserTables('t'); p = vacask.Parser(tab)
    if not p.parseNetlistString(net): raise RuntimeError('parse ' + st.message())
    tab.defaultGround()
    if not tab.verify(st): raise RuntimeError('verify ' + st.message())
    c = vacask.Circuit(tab, vacask.OpenvafCompilerBuiltin(), st)
    if opts: c.setOptions(p.parseParameters(opts))
    if not c.elaborate(status=st): raise RuntimeError('elab ' + st.message())
    out = {}
    for name, typ, par in analyses:
        an = vacask.PTAnalysis(name, typ)
        an.add(p.parseParameters(' '.join(f'{k}={v}' for k, v in par.items())))
        a = vacask.Analysis.create(an, c, st)
        if a is None: raise RuntimeError('create ' + st.message())
        ok = a.run(st)
        if not ok[0]: raise RuntimeError('run ' + name + ' ' + st.message())
        g = rf.rawread(name + '.raw').get(); out[name] = {n: np.array(g[n]) for n in g.names}
    return out

def nn(x): return re.sub(r'[^a-z0-9_]', '_', x.lower())
def tovc(sp):
    """Netlist SPICE (subcircuitos, X de PDK, C sueltos) -> sintaxis VACASK."""
    out = []
    for l in sp.splitlines():
        l = l.strip()
        if not l or l[0] in '*$': continue
        l = l.split(' $ ')[0]
        f = l.split()
        if f[0].lower() == '.subckt': out.append(f'subckt {f[1]}({" ".join(nn(x) for x in f[2:])})'); continue
        if f[0].lower() == '.ends': out.append('ends'); continue
        if f[0][0] in 'Cc' and len(f) == 4 and '=' not in l:          # C parásita de magic
            out.append(f'{nn(f[0])} ({nn(f[1])} {nn(f[2])}) sg13g2_default_mod_c c={f[3]}'); continue
        prm = [x for x in f if '=' in x and not x.startswith('mm_ok')]
        pos = [x for x in f[1:] if '=' not in x]
        out.append(f'{nn(f[0])} ({" ".join(nn(x) for x in pos[:-1])}) {pos[-1]} ' + ' '.join(prm))
    return '\n'.join(out)

def subckts(path, names):
    t = open(path).read().replace('\n+', ' ')
    return '\n'.join(re.search(r'^\.subckt ' + n + r' .*?^\.ends', t, re.S | re.M | re.I).group(0) for n in names)

NETS = {'sch': tovc(subckts(f'{HERE}/wd_clkmon_sch.spice', ['wd_clkmon', 'schmitt'])),      # inv_1/nand2_1: stdcell.inc
        'pex': tovc(subckts(f'{HERE}/wd_clkmon_pex.spice', ['wd_clkmon']))}

def deck(net, m):
    t, v, res, cap = CASOS[m]; pts = [(0, 0)]; lvl = 0
    for e in clk_edges(): pts.append((e, lvl)); lvl ^= 1; pts.append((e + TR, lvl))
    wave = ','.join(f'{x:.9g},{y * v:.4g}' for x, y in pts)
    return f'''wd_clkmon {net}
include "sg13g2_vacask_common.lib"
include "cornerMOSlv.lib" section=mos_{m}
include "cornerMOShv.lib" section=mos_{m}
include "cornerCAP.lib" section={cap}
include "cornerRES.lib" section={res}
include "sg13g2_stdcell.inc"
model vsource vsource
{NETS[net]}
vdd (vdd 0) vsource type="pwl" wave=[0,0,10u,{v}]
vck (clk 0) vsource type="pwl" wave=[{wave}]
x1 (clk clk_lost vdd 0) wd_clkmon
'''

def run(job):
    net, m, ms = job; t, v = CASOS[m][:2]
    tag = f'cm_{net}_{m}_{t}_{v}' + ('' if ms == '0.5u' else '_t' + ms.replace('.', '').replace('u', ''))
    f = f'{OUT}/{tag}.txt'
    if os.path.exists(f): return tag, True, 'ya simulado', 0
    t0 = time.time(); d = tempfile.mkdtemp(); cwd = os.getcwd(); os.chdir(d); o = None; err = ''
    try:
        for temp in ([t, t + 0.01] if t == 27 else [t]):              # VACASK no convergía a 27,00 °C en esta celda (02/12)
            for mx in ([ms] if ms != '0.5u' else ['0.5u', '0.25u']):
                try:
                    o = sim(deck(net, m), [('tr', 'tran', {'step': '0.5u', 'stop': f'{TEND*1e3:g}m', 'maxstep': mx})],
                            opts=f'temp={temp} tran_maxord=2')['tr']; why = f'maxstep {mx}, {temp} °C'; break
                except Exception as ex: err = str(ex)[:300]
            if o is not None: break
    finally: os.chdir(cwd)
    if o is None: return tag, False, err, time.time() - t0
    g = lambda k: o[k] if k in o else o[k.replace(':', '.')]
    cols = [o['time'], o['clk'], o['clk_lost'], g('x1:a'), g('x1:b'), g('x1:g'), o['vdd:flow(br)']]
    np.savetxt(f, np.column_stack(cols), fmt='%.9e', comments='',
               header=' time v(clk) v(clk_lost) v(x1.a) v(x1.b) v(x1.g) i(vdd)')
    return tag, True, why, time.time() - t0

if __name__ == '__main__':
    GRID = [(n, m, '0.5u') for m in CASOS for n in ('sch', 'pex') if SOLO in (None, m)]
    if SOLO in (None, 'tt'): GRID.append(('sch', 'tt', '0.3u'))
    t0 = time.time(); res = []
    with cf.ProcessPoolExecutor(JOBS) as ex:
        for fut in cf.as_completed([ex.submit(run, j) for j in GRID]):
            tag, ok, why, dt = fut.result(); res.append(ok)
            print(f"[{len(res)}/{len(GRID)} {time.time()-t0:5.0f} s] {tag}: {'OK' if ok else 'FALLO'} ({why}, {dt:.0f} s)", flush=True)
    print(f'{sum(res)}/{len(res)} corridas OK')
