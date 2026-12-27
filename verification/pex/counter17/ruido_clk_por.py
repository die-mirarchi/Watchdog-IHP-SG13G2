#!/usr/bin/env python3
"""Ruido de CLK sobre POR_B en counter17 (PEX) con los drivers del top: buf_4 en CLK, la salida de un dfrbp_1 en
POR_B (igual a inv_1) y buf_2 en CLR. Con fuentes ideales en los pines este acople no se ve.

Dentro del contenedor, después de la extracción:  python3 ruido_clk_por.py      (2 corridas, < 1 min)"""
import concurrent.futures as cf
import os
import re
import subprocess

import numpy as np

import run_counter17_pex_vs_sch as r

LIB = r.PDK + '/libs.ref/sg13g2_stdcell/spice/sg13g2_stdcell.spice'
DRIVERS = (('sg13g2_buf_4', 'clk', dict(A='clk_i', X='clk')), ('sg13g2_inv_1', 'por_b', dict(A='0', Y='por_b')),
           ('sg13g2_buf_2', 'clr', dict(A='clr_i', X='clr')))


def go(c):
    m, t, v = c
    tag, d = r.deck('pex', 'carry', m, t, v)
    with open(LIB) as fh:
        lib = fh.read()
    add = f'.include {LIB}\n'
    for cell, net, pins in DRIVERS:
        ports = re.search(rf'(?im)^\.subckt\s+{cell}\s+(.+)$', lib).group(1).split()
        pins = dict(pins, VDD='vdd', VSS='0')
        add += f'Xdrv_{net} ' + ' '.join(pins[p.upper()] for p in ports) + f' {cell}\n'
        d = re.sub(rf'(?m)^V{net} {net} ', f'V{net} {net}_i ', d)
    d = d.replace('\nVDD vdd', '\n' + add + 'VDD vdd', 1).replace('34.5n', '12n').replace(tag, 'ruido_' + tag)
    d = re.sub(r'(?m)^(wrdata \S+) .*$', r'\1 v(clk) v(por_b) v(clr)', d)
    with open(f'{r.OUT}/ruido_{tag}.sp', 'w') as fh:
        fh.write(d)
    subprocess.run(['ngspice', '-b', f'ruido_{tag}.sp'], cwd=r.OUT, capture_output=True, timeout=300,
                   env=dict(os.environ, OMP_NUM_THREADS='1'))
    a = np.loadtxt(f'{r.OUT}/ruido_{tag}.txt', skiprows=1)
    a = a[a[:, 0] > 3e-9]
    return f'mos_{m} {t} C {v} V: POR_B baja {1e3 * (v - a[:, 2].min()):.0f} mV, CLR sube {1e3 * a[:, 3].max():.0f} mV'


if __name__ == '__main__':
    os.makedirs(r.OUT, exist_ok=True)
    with open(f'{r.OUT}/pex.spice', 'w') as fh:
        fh.write(r.tie_floating(r.TEXT['pex'])[0] + '\n')
    with cf.ThreadPoolExecutor(2) as ex:
        print(*ex.map(go, [r.TIPICO, ('ff', -40, 1.32)]), sep='\n')
