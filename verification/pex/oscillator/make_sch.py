#!/usr/bin/env python3
"""Convierte el netlist LVS de xschem del oscilador en netlist de simulación para ngspice (prefijo X en MOS, R, C y
diodos de IHP, que son subcircuitos en los modelos del PDK).
El netlist LVS de wd_oscillater.sch trae RR4 con l = l_lvs (106,875 µm, convención del deck de LVS); aquí se vuelve
al valor físico de la PCell y del modelo con un reemplazo explícito (por defecto RR4:l=104.70e-6).
Uso: python3 make_sch.py <xschem_lvs.spice> <salida_sch.spice> [INST:param=valor ...]"""
import re, sys
src, dst = sys.argv[1], sys.argv[2]
sets = sys.argv[3:] or ['RR4:l=104.70e-6']
ov = {}
for s in sets:
    i, kv = s.split(':', 1); k, v = kv.split('=', 1); ov.setdefault(i.upper(), {})[k] = v
raw = open(src).read().replace('\n+', ' ').split('\n')
out = [f'* wd_oscillater: netlist de simulación generado por make_sch.py desde {src}', f'* reemplazos: {" ".join(sets)}']
done = set(); depth = 0
for ln in raw:
    t = ln.split()
    if not t or ln.startswith('*'): out.append(ln); continue
    k = t[0].upper()
    if k == '.SUBCKT': depth += 1
    elif k == '.ENDS': depth -= 1
    elif k[0] == 'M':                                   # MM1 d g s b modelo params
        ln = 'X' + t[0] + ' ' + ' '.join(t[1:]) + ' m=1'
    elif k[0] == 'R':                                   # RR1 a b valor $SUB=n $[modelo] params
        sub = re.search(r'\$SUB=(\S+)', ln).group(1); mod = re.search(r'\$\[(\w+)\\?\]', ln).group(1)
        par = ' '.join(x for x in t[4:] if not x.startswith('$'))
        ln = f'X{t[0]} {t[1]} {t[2]} {sub} {mod} {par} m=1'
    elif k[0] == 'C':                                   # CC1 a b cap_cmim params
        ln = f'X{t[0]} ' + ' '.join(t[1:]) + ('' if 'm=' in ln else ' m=1')
    elif k[0] == 'D':                                   # DD1 a k modelo params
        ln = 'X' + ln
    if depth == 1 and t[0].upper() in ov:
        for p, v in ov[t[0].upper()].items():
            ln, n = re.subn(r'(\s)' + p + r'=\S+', lambda m: f'{m.group(1)}{p}={v}', ln, count=1)
            if not n: ln += f' {p}={v}'
        done.add(t[0].upper())
    out.append(ln)
if set(ov) - done: sys.exit(f'no encontradas: {sorted(set(ov) - done)}')
open(dst, 'w').write('\n'.join(out) + '\n'); print(dst, 'ok; reemplazados', sorted(done))
