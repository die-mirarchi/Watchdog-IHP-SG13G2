#!/usr/bin/env python3
"""Comprueba que el netlist de magic conserve, red por red, la capacidad a sustrato que calculó el .ext.

    python3 check_ext_caps.py <celda.ext> <netlist.spice>

magic 8.3.681 con «ext2spice lvs» (modo jerárquico) reparte esa capacidad entre nodos equivocados: el total cierra,
pero las redes de señal quedan en cero. Se evita con «ext2spice hierarchy off». Sale con error si alguna red con
más de 0,3 fF difiere más de 5 %. Puede diferir el cuerpo de un resistor (xres), que se reparte entre sus extremos."""
import collections
import sys

UNIT = {'a': 1e-3, 'f': 1.0, 'p': 1e3}


def ext_caps(path):
    caps, sub = collections.Counter(), None
    with open(path) as fh:
        for line in fh:
            w = [x.strip('"') for x in line.split()]
            if line.startswith('node ') and w[6] != 'xres':
                caps[w[1]] += float(w[3]) * 1e-3
            elif line.startswith('substrate '):
                sub = w[1]
    return caps, sub


def spice_caps(path, sub):
    caps = collections.Counter()
    with open(path) as fh:
        for w in (line.split() for line in fh.read().replace('\n+', ' ').splitlines() if line[:1] == 'C'):
            v = float(w[3][:-1]) * UNIT[w[3][-1]] if w[3][-1] in UNIT else float(w[3]) * 1e15
            a, b = (x.split('.')[0] for x in w[1:3])
            if sub in (a, b):
                caps[b if a == sub else a] += v
    return caps


def main():
    want, sub = ext_caps(sys.argv[1])
    got = spice_caps(sys.argv[2], sub)
    bad = [(n, c, got[n]) for n, c in want.items() if c > 0.3 and got[n] < 0.95 * c]
    print(f'{sys.argv[2]}: {sum(c > 0.3 for c in want.values())} redes con más de 0,3 fF a sustrato, {len(bad)} mal')
    for n, c, g in sorted(bad, key=lambda x: -x[1])[:10]:
        print(f'  {n}: .ext {c:.2f} fF, netlist {g:.2f} fF')
    sys.exit(bool(bad))


if __name__ == '__main__':
    main()
