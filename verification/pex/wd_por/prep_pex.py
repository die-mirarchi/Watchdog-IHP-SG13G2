#!/usr/bin/env python3
"""Post-procesa el netlist de magic de wd_por y arma el del esquemático.
  1) Une VDD.* en VDD y VSS.* en VSS: con ≈ 1 µA las R de alimentación mueven menos de 1 mV y traban la convergencia.
  2) Quita los dummies (tres terminales a VSS) y las C nulas o entre nodos iguales.
  3) Ordena los puertos como el esquemático y compara los dispositivos con él; aborta si algo no coincide.
  4) Reparte la C del cuerpo de cada tramo (nodo propio en magic, sin conexión de continua) por mitades entre sus extremos.
     Incluye la que da contra la placa de C1 (nodos «xres» del .ext, que magic no pasa al netlist).
  5) Informa la C parásita de cada red de señal.
Uso: python3 prep_pex.py   (lee extract/wd_por_pex.spice y ../../../design/blocks/por/schematic/wd_por_lvs.spice)"""
import collections, os, re, sys
H = os.path.dirname(os.path.abspath(__file__))
U = {'': 1, 'a': 1e-18, 'f': 1e-15, 'p': 1e-12, 'n': 1e-9, 'u': 1e-6, 'm': 1e-3, 'k': 1e3, 'meg': 1e6}
def num(s): m = re.match(r'([-+0-9.]+(?:e[-+]?\d+)?)([a-z]*)', s.lower()); return float(m[1]) * U[m[2]]
def par(t): return {k.lower(): num(v) for k, v in (x.split('=') for x in t if '=' in x)}
rail = lambda n: n.split('.')[0] if n.split('.')[0] in ('VDD', 'VSS') else n
out, cnet, res, units = [], collections.Counter(), [], []
for ln in open(f'{H}/extract/wd_por_pex.spice').read().replace('\n+', ' ').splitlines():
    t = ln.split(' ;')[0].split()
    if not t or t[0][0] in '*$': continue
    if t[0].lower() == '.subckt': out.append('.subckt wd_por POR_RAW_N VDD VSS'); continue
    if t[0][0] == '.': out.append(ln); continue
    i = next((k for k, x in enumerate(t) if '=' in x or x == '$'), len(t))
    n = len(t[:i]) - 1                                    # X: nodos + modelo; R y C: dos nodos + valor
    nodes = [rail(x) for x in t[1:n]]
    if t[0][0] in 'CR':
        if nodes[0] == nodes[1]: continue
        if t[0][0] == 'C':
            if num(t[3]) == 0: continue
            for x in nodes: cnet[x.split('.')[0]] += num(t[3]) * 1e15
        else: res.append((*nodes, num(t[3])))
        out.append(' '.join([t[0], *nodes, t[3]])); continue
    if t[n] == 'rhigh':
        units.append((nodes[0], nodes[1]))
        if set(nodes) == {'VSS'}: continue
        out.append(' '.join([t[0], *nodes, 'rhigh', *t[i:], 'm=1 b=0'])); continue
    out.append(' '.join([t[0], *nodes, t[n], *t[i:]]))
# ---------------- C de los cuerpos: cada uno va al tramo cuyos dos extremos son sus vecinos de mayor C
used = {x for ln in out for x in ln.split()[1:] if ln[0] in 'XR'}
cap, body = collections.defaultdict(lambda: collections.Counter()), {}
for ln in [l for l in out if l[0] == 'C']:
    t = ln.split()
    for p, q in ((t[1], t[2]), (t[2], t[1])):
        if p not in used and p not in ('VDD', 'VSS'): cap[p][q] += num(t[3])
xres = {}
for ln in open(f'{H}/extract/ext/wd_por.ext'):
    w = [x.strip('"') for x in ln.split()]
    if ln.startswith('node ') and w[6] == 'xres': xres[w[1]] = float(w[3]) * 1e-18
for p in xres:
    near = cap[p]; near['VSS'] = max(near['VSS'], 1.9e-17)        # el extremo a VSS no figura: es la red del sustrato
    pair = max(units, key=lambda u: (min(near[u[0]], near[u[1]]), near[u[0]] + near[u[1]])); body[p] = pair
    assert min(near[pair[0]], near[pair[1]]) > 1.5e-17, (p, pair, near)
assert not set(cap) - set(xres) and sorted(body.values()) == sorted(units), 'hay cuerpos sin tramo'
keep, k, cplate = [], 0, 0
def emit(a, b, c):
    global k
    if a == b: return
    k += 1; keep.append(f'Cb{k} {a} {b} {c * 1e15:.6g}f')
for ln in out:
    t = ln.split()
    if ln.startswith('.ends'):
        for p, c in xres.items():
            cplate += c
            for e in body[p]: emit(e, 'VSS', c / 2)
    if t[0][0] == 'C' and (t[1] in body or t[2] in body):
        A, B = body.get(t[1], (t[1],)), body.get(t[2], (t[2],))
        for a in A:
            for b in B: emit(a, b, num(t[3]) / len(A) / len(B))
        continue
    keep.append(ln)
out = keep
# ---------------- esquemático: el netlist LVS con los modelos de simulación
sch = []
for ln in open(f'{H}/../../../design/blocks/por/schematic/wd_por_lvs.spice').read().replace('\n+', ' ').splitlines():
    t = ln.split(' ;')[0].split()
    if not t or t[0][0] == '*': continue
    if t[0][:2] == 'RR': t = ['X' + t[0][1:], t[1], t[2], 'VSS', 'rhigh', *[x for x in t[4:] if '=' in x and '$' not in x], 'm=1']
    elif t[0][:2] in ('MM', 'CC'): t[0] = 'X' + t[0][1:]
    sch.append(' '.join(t))
def inventory(lines, top='wd_por'):
    subs, cur = collections.defaultdict(list), None
    for ln in lines:
        t = ln.split()
        if t[0].lower() == '.subckt': cur = t[1]
        elif t[0][0] != '.': subs[cur].append(t)
    inv = collections.Counter()
    def walk(c):
        for t in subs[c]:
            if t[0][0] in 'RC': continue
            pos = [x for x in t[1:] if '=' not in x]; p = par(t)
            if pos[-1] in subs: walk(pos[-1]); continue
            if pos[-1] == 'rhigh': inv['rhigh', round(p['w'] * 1e9)] += round(p['l'] * 1e6, 3)
            else: inv[pos[-1], round(p['w'] * 1e9), round(p['l'] * 1e9)] += 1
    walk(top); return inv
a, b = inventory(sch), inventory(out)
for k in sorted(set(a) | set(b), key=str): print('ok ' if abs(a[k] - b[k]) < 1e-3 else 'MAL', *k, 'sch', a[k], 'pex', b[k])
if any(abs(a[k] - b[k]) > 1e-3 for k in set(a) | set(b)): sys.exit('los dispositivos no coinciden')
print('C por red (fF):', ', '.join(f'{k} {cnet[k]:.2f}' for k in ('VD', 'X', 'VOK', 'VOKB', 'DELAY', 'POR_RAW_N')), '| en los tramos', f"{sum(v for k, v in cnet.items() if k[:2] == 'a_'):.1f}, de ellos {cplate * 1e15:.1f} entre cuerpos y placa")
print('R de señal (ohm):', [(x, y, round(r, 2)) for x, y, r in res][:12])
for nm, tx, ls in (('sch', 'esquemático (del netlist LVS)', sch), ('pex', 'extraído con magic (R + C, sin C de cuerpo de resistores), por prep_pex.py', out)):
    open(f'{H}/wd_por_{nm}.spice', 'w', encoding='utf-8', newline='\n').write(f'* wd_por: {tx}\n' + '\n'.join(ls) + '\n')
