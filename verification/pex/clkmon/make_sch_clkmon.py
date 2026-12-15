#!/usr/bin/env python3
"""wd_clkmon: netlist de simulación del esquemático a partir del netlist exportado por xschem
(design/blocks/clkmon/schematic/simulation/wd_clkmon.spice, formato LVS: M/R/C con modelo al final).
  - MOS y MIM: prefijo X (en el PDK son subcircuitos).
  - RB: X de tres terminales (cuerpo a VSS) con el valor físico de la PCell (l = 14,5 µm por tramo, b = 47);
    el netlist LVS trae l_lvs = 15,67 µm, que es el que extrae el deck y no el que se simula.
Uso: python3 make_sch_clkmon.py <wd_clkmon.spice de xschem> <wd_clkmon_sch.spice>"""
import re, sys
src, dst = sys.argv[1:3]
RB = 'w=0.5e-6 l=14.5e-6 ps=0.18e-6 b=47 m=1'
out = ['* wd_clkmon: esquemático para ngspice (make_sch_clkmon.py); RB con l = 14,5 µm (PCell)']
nrb = 0
for ln in open(src).read().replace('\n+', ' ').split('\n'):
    t = ln.split()
    if not t or ln.startswith('*'): out.append(ln); continue
    c = t[0][0].upper()
    if c == 'M':
        ln = 'X' + ln
    elif c == 'C' and 'cap_cmim' in ln:
        ln = 'X' + ln
    elif c == 'R' and 'rhigh' in ln:
        sub = re.search(r'\$SUB=(\S+)', ln).group(1)
        ln = f'X{t[0]} {t[1]} {t[2]} {sub} rhigh {RB}'; nrb += 1
    out.append(ln)
assert nrb == 1, f'se esperaba 1 rhigh, hay {nrb}'
open(dst, 'w').write('\n'.join(out) + '\n'); print(dst, 'ok')
