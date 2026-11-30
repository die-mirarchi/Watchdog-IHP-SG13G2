#!/usr/bin/env python3
"""Genera el netlist de LVS a partir del netlist LVS de xschem, corrigiendo parámetros de instancias puntuales.

Motivo: con resistores rppd/rhigh/rsil con dobleces (b > 0) el deck de LVS de KLayout de IHP
  1) extrae l = (arista mínima del cuerpo) + w, que no coincide con el l por tira de la PCell y del modelo
     (leff = (b+1)·l + (2/kappa·weff + ps)·b); y
  2) extrae ps, que el lvs_format de los símbolos de xschem no escribe (queda 0).
El esquemático y la simulación conservan los valores físicos; solo el netlist de LVS lleva los del deck.

Uso:
  python3 scripts/lvs/lvs_netlist_fix.py ENTRADA.spice SALIDA.spice INST:param=valor [INST:param=valor ...]
Ejemplo (oscilador):
  python3 scripts/lvs/lvs_netlist_fix.py design/blocks/oscillator/schematic/simulation/wd_oscillater.spice \\
      /tmp/wd_oscillater_lvs.spice RR4:l=106.875e-6 RR4:ps=0.18e-6
(El oscilador ya no lo necesita: R4 lleva un lvs_format de instancia en wd_oscillater.sch.)
"""
import re, sys

def main(src, dst, sets):
    ov = {}
    for s in sets:
        inst, kv = s.split(':', 1); k, v = kv.split('=', 1)
        ov.setdefault(inst.upper(), {})[k] = v
    lines = open(src).read().split('\n')
    done = set(); out = []; depth = 0
    for ln in lines:
        t = ln.split()
        if t and t[0].lower() == '.subckt': depth += 1
        elif t and t[0].lower() == '.ends': depth -= 1
        elif t and depth == 1 and t[0].upper() in ov:            # solo en el subcircuito superior
            for k, v in ov[t[0].upper()].items():
                pat = re.compile(r'(\s)' + re.escape(k) + r'=\S+')
                if pat.search(ln): ln = pat.sub(lambda m: m.group(1) + f'{k}={v}', ln, count=1)
                else:                                              # parámetro ausente: se agrega antes de b= si existe
                    ln = re.sub(r'(\sb=)', f' {k}={v}\\1', ln, count=1) if re.search(r'\sb=', ln) else ln + f' {k}={v}'
            done.add(t[0].upper())
        out.append(ln)
    falt = set(ov) - done
    if falt: sys.exit(f'instancias no encontradas en el subcircuito superior: {sorted(falt)}')
    hdr = f'* netlist LVS generado por lvs_netlist_fix.py desde {src}\n* correcciones: {" ".join(sets)} (ver docstring del script)\n'
    open(dst, 'w').write(hdr + '\n'.join(out))
    print(f'{dst}: corregidas {sorted(done)}')

if __name__ == '__main__':
    if len(sys.argv) < 4: sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
