#!/usr/bin/env python3
"""Post-procesa el netlist PEX de magic de wd_clkmon (adaptado de verification/pex/oscillator/prep_pex.py):
  1) RB (rhigh): magic lo extrae como una tira recta (l = 751,46 µm = 48 tramos de 14,5 µm + 47 codos de 1,18 µm, sin b).
     Se reemplaza por los parámetros de la PCell (l por tramo, b, ps), como en el esquemático.
  2) Ordena los puertos como el esquemático (CLK CLK_LOST VDD VSS).
  3) Limpieza numérica (efecto eléctrico despreciable, mejora la convergencia): une los nodos separados por R < RMIN
     (por defecto 1 Ω: tramos de mΩ de extresist en VDD/VSS, que vuelven rígida la matriz), borra C nulas, C entre
     nodos iguales y C hacia nodos que solo tienen capacidades (islas flotantes de las celdas de relleno: matriz
     singular en el punto de operación).
     Además, por defecto une todos los nodos de VDD (VDD.tN/.nN) en VDD y los de VSS en VSS: la red resistiva de
     alimentación y sustrato (decenas de Ω entre nodos de fF, constantes de tiempo de fs) trababa el transitorio (PEX ff
     detenido en 9,3 µs; PEX ss abortaba en el diodo de antena, con el ánodo en un nodo de sustrato a 71 Ω de VSS).
     Con 7,6 µA medios, esa red mueve VDD/VSS menos de 1 mV: lo que se verifica son las R y C de las señales.
     --rails-rc conserva la red de alimentación.
  4) Compara los dispositivos contra el netlist de simulación del esquemático (MOS: suma de W por modelo y L;
     rhigh: largo total por ancho, sin dummies; MIM: área por placa; diodos) y aborta si algo no coincide.
Uso: python3 prep_pex.py <magic.spice> <sch.spice> <salida_pex.spice> [--rmin 1] [--rails-rc]"""
import re, sys, collections as C
src, sch, dst = sys.argv[1:4]
RB = 'w=0.5e-6 l=14.5e-6 ps=0.18e-6 b=47 m=1'
def num(s):
    m = re.match(r'([-+0-9.eE]+)([a-zA-Z]*)', s); v = float(m.group(1)); u = m.group(2).lower()
    return v * {'': 1, 'f': 1e-15, 'p': 1e-12, 'n': 1e-9, 'u': 1e-6, 'm': 1e-3, 'k': 1e3, 'meg': 1e6}.get(u, 1)
def pars(t): return {k.lower(): v for k, v in (x.split('=', 1) for x in t if '=' in x)}
def is_vss(n): return n.split('.')[0].upper() == 'VSS'
lines = open(src).read().replace('\n+', ' ').split('\n'); out = []; nrt = 0
for ln in lines:
    t = ln.split()
    if t and t[0].lower() == '.subckt' and t[1] == 'wd_clkmon':
        assert sorted(t[2:]) == ['CLK', 'CLK_LOST', 'VDD', 'VSS'], t; ln = '.subckt wd_clkmon CLK CLK_LOST VDD VSS'
    elif t and t[0][0] in 'Xx' and len(t) > 4 and t[4] == 'rhigh':
        nrt += 1; out.append('* RB: parámetros de la PCell en lugar de los de magic (' + ' '.join(t[5:]) + ')'); ln = ' '.join(t[:5]) + ' ' + RB
    out.append(ln)
assert nrt == 1, f'se esperaba 1 rhigh, hay {nrt}'
# --- limpieza numérica
RMIN = float(sys.argv[sys.argv.index('--rmin') + 1]) if '--rmin' in sys.argv else 1.0
par_ = {}
def find(n):
    while par_.get(n, n) != n: n = par_[n]
    return n
def union(a, b):
    a, b = find(a), find(b)
    if a == b: return
    if '.' in a and '.' not in b: a, b = b, a                      # representante: el nombre sin sufijo .tN/.nN
    par_[b] = a
IDEAL = '--rails-rc' not in sys.argv                                  # por defecto: VDD/VSS ideales (ver docstring)
keep = []; nr = 0
if IDEAL:
    for ln in out:
        t = ln.split()
        if not t or t[0][0] in '*.': continue
        for x in t[1:]:
            b = x.split('.')[0]
            if '=' not in x and b in ('VDD', 'VSS') and x != b: union(b, x)
for ln in out:
    t = ln.split()
    if IDEAL and t and t[0][0] in 'Rr' and find(t[1]) == find(t[2]): nr += 1; continue
    t = ln.split()
    if t and t[0][0] in 'Rr' and num(t[3]) < RMIN: union(t[1], t[2]); nr += 1; continue
    keep.append(ln)
def ren(ln):
    t = ln.split()
    if not t or t[0][0] in '*.' : return ln
    return ' '.join([t[0]] + [x if '=' in x or x == '$' else find(x) for x in t[1:]]) if '$' not in ln else \
           ' '.join([t[0]] + [find(x) if i < 5 else x for i, x in enumerate(t[1:], 1)])
keep = [ren(ln) for ln in keep]
kinds = C.defaultdict(set)
for ln in keep:
    t = ln.split()
    if not t or t[0][0] in '*.': continue
    nodes = t[1:3] if t[0][0] in 'RrCc' else [x for x in t[1:] if '=' not in x][:-1]
    for n in nodes: kinds[n].add(t[0][0].upper())
flot = {n for n, k in kinds.items() if k == {'C'}}
out = []; nc0 = ncs = ncf = 0
for ln in keep:
    t = ln.split()
    if t and t[0][0] in 'Cc':
        if num(t[3]) == 0: nc0 += 1; continue
        if t[1] == t[2]: ncs += 1; continue
        if t[1] in flot or t[2] in flot: ncf += 1; continue
    out.append(ln)
print(f'limpieza: {nr} R unidas (< {RMIN:g} Ω' + (' o dentro de VDD/VSS' if IDEAL else '') + f'), {nc0} C nulas, {ncs} C entre nodos iguales, {ncf} C a nodos flotantes {sorted(flot)}')
def inventory(lines, flat_sch):
    inv = C.Counter()
    for ln in lines:
        t = ln.split()
        if not t or t[0][0] not in 'Xx': continue
        mods = [x for x in t if x in ('sg13_lv_nmos', 'sg13_lv_pmos', 'sg13_hv_nmos', 'rhigh', 'rppd', 'cap_cmim', 'dantenna', 'dpantenna')]
        if not mods: continue
        mod = mods[0]; i = t.index(mod); nodes = t[1:i]; p = pars(t[i + 1:]); m = float(p.get('m', 1))
        w, l = num(p['w']), num(p['l'])
        if mod.startswith('sg13'): inv[(mod, round(l * 1e9))] += w * m * 1e6
        elif mod == 'rhigh':
            if all(is_vss(n) for n in nodes): continue          # dummies (los dos terminales y el cuerpo a VSS)
            inv[(mod, round(w * 1e9))] += l * m * 1e6
        elif mod == 'cap_cmim': inv[(mod, round(w * 1e8), round(l * 1e8))] += m
        else: inv[(mod,)] += m
    return inv
# esquemático: aplanar contando instancias de cada subcircuito
s = open(sch).read().split('\n'); subs = {}; cur = None
for ln in s:
    t = ln.split()
    if t and t[0].lower() == '.subckt': cur = t[1]; subs[cur] = []
    elif t and t[0].lower() == '.ends': cur = None
    elif cur and t and not ln.startswith('*'): subs[cur].append(ln)
def flat(name, k=1):
    res = []
    for ln in subs[name]:
        t = ln.split()
        if t[0][0] in 'xX' and t[-1] in subs: res += flat(t[-1])
        else: res.append(ln)
    return res
inv_s = inventory(flat('wd_clkmon'), True); inv_p = inventory(out, False)
bad = []
for k in sorted(set(inv_s) | set(inv_p), key=str):
    a, b = inv_s.get(k, 0), inv_p.get(k, 0); ok = abs(a - b) <= 1e-3 * max(abs(a), 1)
    print(f"{'ok ' if ok else 'MAL'} {str(k):40s} sch={a:10.4g}  pex={b:10.4g}"); bad += [] if ok else [k]
if bad: sys.exit(f'dispositivos distintos entre esquemático y PEX: {bad}')
hdr = [f'* wd_clkmon: PEX (magic, R+C; sin C de cuerpo de resistores a sustrato, que ya está en el modelo r3_cmc) post-procesado por prep_pex.py: RB con parámetros de la PCell, puertos CLK CLK_LOST VDD VSS, R < {RMIN:g} Ω unidas' + (', VDD/VSS ideales' if IDEAL else '') + ', sin C nulas ni islas flotantes']
open(dst, 'w').write('\n'.join(hdr + out) + '\n'); print(dst, 'ok')
