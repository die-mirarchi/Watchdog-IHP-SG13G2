#!/usr/bin/env python3
"""Genera WDI_INPUT.gds completo: 4 celdas sg13g2_stdcell en una fila, ruteo y pines.

    STDCELL_GDS=<sg13g2_stdcell.gds> python verification/layout/wdi_input_build.py [--forzar]

Desde la raíz del repo. Sin STDCELL_GDS usa la librería de $PDK_ROOT (contenedor). Si el GDS ya existe y no es la
salida exacta de este script (alguien lo editó a mano), se detiene; --forzar lo pisa.

Fila: x1 · x2 · x4 (espejada) · x3, el orden de menor cableado entre las 384 combinaciones de orden y espejado.
M2 vertical y M3 horizontal. CLK y POR_B van de borde a borde a la misma altura que en one_bit: CLK queda sola arriba,
lejos de POR_B, que es un reset asíncrono. Cotas en nm; x = 0 es el borde izquierdo, y = 0 el riel VSS.
"""
import os
import sys

import klayout.db as k

OUT = 'design/blocks/wd_input/layout/WDI_INPUT.gds'
STD = os.environ.get('STDCELL_GDS') or os.path.join(
    os.environ.get('PDK_ROOT', '/foss/pdks'), 'ihp-sg13g2/libs.ref/sg13g2_stdcell/gds/sg13g2_stdcell.gds')
M1, V1, M2, V2, M3, BOUNDARY = (8, 0), (19, 0), (10, 0), (29, 0), (30, 0), (189, 4)
ROW = (('x1', 'dfrbpq_1', 12960, False), ('x2', 'dfrbpq_1', 12960, False), ('x4', 'and2_1', 2400, True),
       ('x3', 'dfrbp_1', 13920, False))                                  # instancia, celda, ancho, espejada
H, W, VIA, END = 3780, 200, 190, 150                 # fila, pista, vía, extensión del metal tras el centro de la vía
Y = dict(HIST_N=840, SYNC=1680, META=1680, POR_B=2100, CLK=3360)         # pistas M3
PIN = dict(dfrbpq_1=dict(D=(425, 1530), Q=(12490, 2400), CLK=(6690, 1680), RESET_B=(2450, 1750)),
           dfrbp_1=dict(D=(425, 1530), Q_N=(11540, 1260), CLK=(6690, 1680), RESET_B=(2450, 1750)),
           and2_1=dict(A=(465, 680), B=(975, 1650), X=(1995, 2650)))     # centro de la vía1 en cada pin


def build():
    ly = k.Layout()
    std = k.Layout()
    std.read(STD)
    top = ly.create_cell('WDI_INPUT')
    at, x = {}, 0
    for inst, name, width, mirror in ROW:
        c = ly.cell('sg13g2_' + name)
        if c is None:
            c = ly.create_cell('sg13g2_' + name)
            c.copy_tree(std.cell('sg13g2_' + name))
        t = k.Trans(2, True, x + width, 0) if mirror else k.Trans(0, False, x, 0)      # m90: espejo en x
        top.insert(k.CellInstArray(c.cell_index(), t)).set_property(1, inst)
        for p, (px, py) in PIN[name].items():
            q = t * k.Point(px, py)
            at[inst, p] = (q.x, q.y)
        x += width
    width = x

    def box(layer, x0, y0, x1, y1):
        top.shapes(ly.layer(*layer)).insert(k.Box(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))

    def via(layer, x, y):
        box(layer, x - VIA // 2, y - VIA // 2, x + VIA // 2, y + VIA // 2)

    def tap(inst, pin, track):                       # pin M1 -> vía1 -> M2 -> vía2 -> pista M3
        x, y = at[inst, pin]
        lo, hi = min(y, Y[track]) - END, max(y, Y[track]) + END
        if hi - lo < 740:                            # área mínima de M2 (M2.d)
            lo, hi = (lo + hi) // 2 - 370, (lo + hi) // 2 + 370
        via(V1, x, y)
        box(M2, x - W // 2, lo, x + W // 2, hi)
        via(V2, x, Y[track])
        return x

    def h(track, xa, xb):                            # pista M3 entre centros de vía
        box(M3, min(xa, xb) - END, Y[track] - W // 2, max(xa, xb) + END, Y[track] + W // 2)

    def pin(metal, name, x0, y0, x1, y1):            # forma de pin (datatype 2) y etiqueta (datatype 25)
        box((metal, 2), x0, y0, x1, y1)
        top.shapes(ly.layer(metal, 25)).insert(k.Text(name, k.Trans((x0 + x1) // 2, (y0 + y1) // 2)))

    h('META', tap('x1', 'Q', 'META'), tap('x2', 'D', 'META'))
    xs = [tap(*p, 'SYNC') for p in (('x2', 'Q'), ('x4', 'B'), ('x3', 'D'))]
    h('SYNC', min(xs), max(xs))
    h('HIST_N', tap('x4', 'A', 'HIST_N'), tap('x3', 'Q_N', 'HIST_N'))
    for net, p in (('CLK', 'CLK'), ('POR_B', 'RESET_B')):                # de borde a borde
        for inst in ('x1', 'x2', 'x3'):
            tap(inst, p, net)
        box(M3, 0, Y[net] - W // 2, width, Y[net] + W // 2)
        pin(30, net, 0, Y[net] - W // 2, 400, Y[net] + W // 2)
    x, y = at['x1', 'D']                             # WDI_IN sale por arriba y WDI_EDGE por abajo, en M2
    via(V1, x, y)
    box(M2, x - W // 2, y - END, x + W // 2, H + 220)
    pin(10, 'WDI_IN', x - W // 2, H - 180, x + W // 2, H + 220)
    x, y = at['x4', 'X']
    via(V1, x, y)
    box(M2, x - W // 2, -220, x + W // 2, y + END)
    pin(10, 'WDI_EDGE', x - W // 2, -220, x + W // 2, 180)
    pin(8, 'VSS', 0, -220, 1000, 220)                # rieles M1 de las celdas
    pin(8, 'VDD', 0, H - 220, 1000, H + 220)
    top.shapes(ly.layer(*BOUNDARY)).insert(k.Box(0, 0, width, H))
    return ly


def main():
    ly = build()
    tmp = OUT + '.tmp.gds'
    ly.write(tmp)
    new = k.Layout()
    new.read(tmp)
    if os.path.exists(OUT) and '--forzar' not in sys.argv:
        old = k.Layout()
        old.read(OUT)
        if not k.LayoutDiff().compare(old, new, k.LayoutDiff.SmartCellMapping | k.LayoutDiff.IgnoreDuplicates):
            os.remove(tmp)
            sys.exit(f'{OUT} es distinto de lo que genera este script (¿editado a mano?). Usar --forzar para pisarlo.')
    os.replace(tmp, OUT)
    print('WDI_INPUT:', new.top_cell().child_instances(), 'instancias ->', OUT, new.top_cell().dbbox())


if __name__ == '__main__':
    main()
