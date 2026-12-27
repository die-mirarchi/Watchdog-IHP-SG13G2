#!/usr/bin/env python3
"""Genera counter17.gds completo: 17 one_bit + and2_1 + and3_2, ruteo y pines.

    STDCELL_GDS=<sg13g2_stdcell.gds> python verification/layout/counter17_build.py [--forzar]

Desde la raíz del repo. Sin STDCELL_GDS usa la librería de $PDK_ROOT (contenedor). Si el GDS ya existe y no es la
salida exacta de este script (alguien lo editó a mano), se detiene; --forzar lo pisa.

Floorplan: 2 columnas x 9 filas, en serpentina. Filas pares en R0 (el acarreo va de derecha a izquierda) e impares en
R180 (de izquierda a derecha), así CO y CI de filas vecinas quedan del mismo lado y los rieles se comparten.
Fila 8: bit 16 a la derecha y, a la izquierda, las compuertas de toma con relleno.
Metales: M3 horizontal, M2 vertical. Todas las cotas en nm; x = 0 es el borde izquierdo del bloque, y = 0 el riel VSS.
"""
import os
import sys

import klayout.db as k

ONE_BIT = 'design/blocks/counter_bit/layout/one_bit.gds'
OUT = 'design/blocks/counter_bit/layout/counter17.gds'
STD = os.environ.get('STDCELL_GDS') or os.path.join(
    os.environ.get('PDK_ROOT', '/foss/pdks'), 'ihp-sg13g2/libs.ref/sg13g2_stdcell/gds/sg13g2_stdcell.gds')
M1, V1, M2, V2, M3 = (8, 0), (19, 0), (10, 0), (29, 0), (30, 0)
M2PIN, M2TXT, BOUNDARY = (10, 2), (10, 25), (189, 4)
TW, H, ROWS, SITE = 24000, 3780, 9, 480              # baldosa, fila, filas, sitio
W, VIA, END = 200, 190, 150                          # pista, vía, extensión del metal tras el centro de la vía
OX = 10080                                           # borde izquierdo de one_bit respecto de su origen
Y = dict(CICO=840, CLR=1260, Q=1680, POR_B=2100, CLK=3360, LIBRE=2730)   # pistas M3 de one_bit y una libre
BOT, TOP = -220, ROWS * H + 220


def build():
    ly = k.Layout()
    ly.read(ONE_BIT)
    bit = ly.top_cell()
    std = k.Layout()
    std.read(STD)
    top = ly.create_cell('counter17')

    def cell(name):
        name = 'sg13g2_' + name
        c = ly.cell(name)
        if c is None:
            c = ly.create_cell(name)
            c.copy_tree(std.cell(name))
        return c

    def place(c, trans, name):
        top.insert(k.CellInstArray(c.cell_index(), trans)).set_property(1, name)

    def box(layer, x0, y0, x1, y1):
        top.shapes(ly.layer(*layer)).insert(k.Box(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))

    def via(layer, x, y):
        box(layer, x - VIA // 2, y - VIA // 2, x + VIA // 2, y + VIA // 2)

    def h(y, xa, xb):                                # M3 entre centros de vía
        box(M3, min(xa, xb) - END, y - W // 2, max(xa, xb) + END, y + W // 2)

    def v(x, ya, yb, e0=END, e1=END):                # M2 entre centros de vía
        box(M2, x - W // 2, min(ya, yb) - e0, x + W // 2, max(ya, yb) + e1)

    def pad(x, y):                                   # M2 mínimo entre vía1 y vía2 (área M2.d)
        v(x, y, y, 370, 370)

    def pin(name, x, edge, w=W):                     # pin M2 de 0,40 µm en el borde inferior o superior
        y0, y1 = (BOT, BOT + 400) if edge == 'abajo' else (TOP - 400, TOP)
        box(M2PIN, x - w // 2, y0, x + w // 2, y1)
        top.shapes(ly.layer(*M2TXT)).insert(k.Text(name, k.Trans(x, (y0 + y1) // 2)))

    def col_of(b):                                   # columna de la baldosa del bit b
        return (1 - b % 2) if (b // 2) % 2 == 0 else b % 2

    def gy(row, y):                                  # y local de one_bit -> y del bloque
        return row * H + (y if row % 2 == 0 else H - y)

    def gx(col, row, x):                             # x local de one_bit -> x del bloque
        return col * TW + (OX + x if row % 2 == 0 else TW - OX - x)

    # ---------------------------------------------------------------- ubicación
    for b in range(17):
        row, col = b // 2, col_of(b)
        t = k.Trans(0, False, col * TW + OX, row * H) if row % 2 == 0 else \
            k.Trans(2, False, (col + 1) * TW - OX, (row + 1) * H)
        place(bit, t, f'x{b + 1}')
    y8, site = 8 * H, 0
    AND2, AND3 = 37 * SITE, 42 * SITE
    for n, name, inst in ((8, 'fill_8', 'F1'), (8, 'fill_8', 'F2'), (8, 'fill_8', 'F3'), (8, 'fill_8', 'F4'),
                          (4, 'fill_4', 'F5'), (1, 'fill_1', 'F6'), (5, 'and2_1', 'x18'), (7, 'and3_2', 'x19'),
                          (1, 'fill_1', 'F7')):
        place(cell(name), k.Trans(site * SITE, y8), inst)
        site += n
    assert site * SITE == TW

    # ---------------------------------------------------------------- alimentación: M2 de 1 µm, 2 vías por riel
    for col in (0, 1):
        for name, x, first in (('VSS', 14180, 0), ('VDD', 10080, 1)):
            x += col * TW
            box(M2, x - 500, BOT, x + 500, TOP)
            for r in range(first, ROWS + 1, 2):
                via(V1, x - 240, r * H)
                via(V1, x + 240, r * H)
            pin(name, x, 'abajo', 1000)

    # ---------------------------------------------------------------- globales: CLK lejos de POR_B y CLR
    for name, x in (('CLK', TW + 3860), ('CLR', TW + 19680), ('POR_B', TW + 20280)):
        ys = [gy(r, Y[name]) for r in range(ROWS)]
        box(M2, x - W // 2, BOT, x + W // 2, ys[-1] + END)
        for y in ys:
            via(V2, x, y)
        pin(name, x, 'abajo')

    # ---------------------------------------------------------------- acarreo entre filas
    for r in range(ROWS - 1):
        ya, yb = gy(r, Y['CICO']), gy(r + 1, Y['CICO'])
        if r % 2 == 0:                               # lado izquierdo, riel VDD compartido (5,88 µm)
            x = 150
            box(M2, x - 100, ya - END, x + 100, yb + END)
            box(M2, x - 100, ya - END, 475, gy(r, 2550))           # se une al M2 de CO sin dejar muesca
            via(V2, x, yb)
        else:                                        # lado derecho, riel VSS compartido (1,68 µm)
            x = gx(1, r, -9705)
            v(x, ya, yb)
            via(V2, x, yb)
    x = 2 * TW - 320                                 # HI = CI del bit 0
    box(M2, x - 100, BOT, x + 100, Y['CICO'] + END)
    via(V2, x, Y['CICO'])
    pin('HI', x, 'abajo')

    # ---------------------------------------------------------------- tomas
    q = gy(8, Y['Q'])
    ya2, yb2, ya3 = y8 + 680, y8 + 1650, y8 + 760    # pines and2.A, and2.B, and3.A

    def q_out(b):
        """Prolonga el M2 propio de Q (baldosa derecha) hasta la pista libre y devuelve (x, y) de esa vía2."""
        r = b // 2
        x = gx(1, r, -8655 if r % 2 == 0 else 13355)
        v(x, gy(r, Y['Q']), gy(r, Y['LIBRE']))
        via(V2, x, gy(r, Y['LIBRE']))
        return x, gy(r, Y['LIBRE'])

    # Q11 -> and2.A
    c = AND2 + 670
    x, y = q_out(11); h(y, x, c); via(V2, c, y); v(c, y, ya2); via(V1, c, ya2)
    # Q13 -> and2.B (baja en su propia pista Q y cruza en M3 sobre la compuerta)
    c, p = 19680, AND2 + 975
    via(V2, c, gy(6, Y['Q'])); v(c, gy(6, Y['Q']), yb2); via(V2, c, yb2); h(yb2, p, c)
    via(V2, p, yb2); pad(p, yb2); via(V1, p, yb2)
    # Q12 -> and3.A
    c = AND3 + 1410
    x, y = q_out(12); h(y, x, c); via(V2, c, y); v(c, y, ya3); via(V1, c, ya3)
    # Q15 -> and3.B
    c, p = 20630, AND3 + 1340
    x, y = q_out(15); h(y, x, c); via(V2, c, y); v(c, y, q); via(V2, c, q); h(q, c, p)
    via(V2, p, q); pad(p, q); via(V1, p, q)
    # Q16 -> and3.C, prolongando su pista
    p = AND3 + 1910
    h(q, p, TW + 1400); via(V2, p, q); pad(p, q); via(V1, p, q)
    # T01 = Q10
    c = 20160
    via(V2, c, gy(5, Y['Q'])); box(M2, c - 100, gy(5, Y['Q']) - END, c + 100, TOP); pin('T01', c, 'arriba')
    # Q10_N
    p, c = gx(0, 5, 11540), 12980
    yp, yt = gy(5, 1250), gy(5, 420)
    via(V1, p, yp); v(p, yp, yt); via(V2, p, yt); h(yt, p, c); via(V2, c, yt)
    box(M2, c - 100, yt - END, c + 100, TOP); pin('Q10_N', c, 'arriba')
    # salidas de las compuertas
    for name, x, yp in (('T00', AND2 + 1970, 2600), ('T10', AND3 + 2880, 2200)):
        via(V1, x, y8 + yp); box(M2, x - 100, y8 + yp - END, x + 100, TOP); pin(name, x, 'arriba')

    top.shapes(ly.layer(*BOUNDARY)).insert(k.Box(0, 0, 2 * TW, ROWS * H))
    for c in [c for c in ly.top_cells() if c.cell_index() != top.cell_index()]:
        c.prune_cell()
    return ly


def same(a, b):
    diff = k.LayoutDiff()
    return diff.compare(a, b, k.LayoutDiff.SmartCellMapping | k.LayoutDiff.IgnoreDuplicates)


def main():
    ly = build()
    ly.write(OUT + '.tmp.gds')
    new = k.Layout(); new.read(OUT + '.tmp.gds')
    if os.path.exists(OUT) and '--forzar' not in sys.argv:
        old = k.Layout(); old.read(OUT)
        if not same(old, new):
            os.remove(OUT + '.tmp.gds')
            sys.exit(f'{OUT} es distinto de lo que genera este script (¿editado a mano?). Usar --forzar para pisarlo.')
    os.replace(OUT + '.tmp.gds', OUT)
    print('counter17:', new.top_cell().child_instances(), 'instancias ->', OUT, new.top_cell().dbbox())


if __name__ == '__main__':
    main()
