#!/usr/bin/env python3
"""Genera wd_reset_sync.gds completo: 5 one_bit, 3 flip-flops, 3 compuertas, relleno, ruteo y pines.

    STDCELL_GDS=<sg13g2_stdcell.gds> python verification/layout/wd_reset_sync_build.py [--forzar]

Desde la raíz del repo. Sin STDCELL_GDS usa la librería de $PDK_ROOT (contenedor). Si el GDS ya existe y no es la
salida exacta de este script (alguien lo editó a mano), se detiene; --forzar lo pisa.

Floorplan: 5 filas x 37,92 µm. A la derecha los 5 one_bit apilados (bit 0 abajo), filas impares volteadas en y: CO y
CI de bits vecinos quedan a 1,6 µm. A la izquierda, de abajo hacia arriba: x1, x2, x3 con x11, x10 y x9.
CLK y POR_RAW_N van por las pistas M3 de one_bit, que siguen sobre los flip-flops; sus troncos M2 están a 33 µm.
M2 vertical y M3 horizontal. Cotas en nm; x = 0 es el borde izquierdo, y = 0 el riel VSS.
"""
import os
import sys

import klayout.db as k

ONE_BIT = 'design/blocks/counter_bit/layout/one_bit.gds'
OUT = 'design/blocks/por/layout/wd_reset_sync.gds'
STD = os.environ.get('STDCELL_GDS') or os.path.join(
    os.environ.get('PDK_ROOT', '/foss/pdks'), 'ihp-sg13g2/libs.ref/sg13g2_stdcell/gds/sg13g2_stdcell.gds')
V1, M2, V2, M3, M2PIN, M2TXT, BOUNDARY = (19, 0), (10, 0), (29, 0), (30, 0), (10, 2), (10, 25), (189, 4)
H, ROWS, SITE, FF, BX = 3780, 5, 480, 13920, 24000   # fila, filas, sitio, ancho de la columna de FF, origen x de one_bit
W, VIA, END, MINL = 200, 190, 150, 740               # pista, vía, extensión tras el centro de la vía, largo mínimo de M2
Y = dict(CICO=840, LO=1260, POR=2100, CLK=3360)      # pistas M3 de one_bit
XT = dict(POR=2450, LO=10560, CLK=35200, EN=14820)   # troncos M2
XCO, XCI = BX - 9705, BX - 8100                      # columnas M2 de CO y de CI dentro de one_bit
BOT, TOP = -220, ROWS * H + 220


def build():
    ly = k.Layout()
    ly.read(ONE_BIT)
    bit = ly.top_cell()
    std = k.Layout()
    std.read(STD)
    top = ly.create_cell('wd_reset_sync')

    def cell(name):
        name = 'sg13g2_' + name
        c = ly.cell(name)
        if c is None:
            c = ly.create_cell(name)
            c.copy_tree(std.cell(name))
        return c

    def place(c, name, row, x, width=0, mirror=False):
        """Fila par: R0 (o espejada en x). Fila impar: volteada en y (o girada 180° si además va espejada)."""
        flip = row % 2
        t = k.Trans(2 if mirror else 0, bool(flip) != mirror, x + (width if mirror else 0), (row + flip) * H)
        top.insert(k.CellInstArray(c.cell_index(), t)).set_property(1, name)

    def gy(row, y):                                  # y local de la fila -> y del bloque
        return row * H + (H - y if row % 2 else y)

    def box(layer, x0, y0, x1, y1):
        top.shapes(ly.layer(*layer)).insert(k.Box(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))

    def via(layer, x, y):
        box(layer, x - VIA // 2, y - VIA // 2, x + VIA // 2, y + VIA // 2)

    def h(y, xa, xb):                                # M3 entre centros de vía
        box(M3, min(xa, xb) - END, y - W // 2, max(xa, xb) + END, y + W // 2)

    def v(x, ya, yb):                                # M2 entre centros de vía, con el área mínima (M2.d)
        lo, hi = min(ya, yb) - END, max(ya, yb) + END
        if hi - lo < MINL:
            lo, hi = (lo + hi - MINL) // 2, (lo + hi + MINL) // 2
        box(M2, x - W // 2, lo, x + W // 2, hi)

    def pin(name, x, edge, w=W):                     # pin M2 de 0,40 µm en el borde
        y0, y1 = (BOT, BOT + 400) if edge == 'abajo' else (TOP - 400, TOP)
        box(M2PIN, x - w // 2, y0, x + w // 2, y1)
        top.shapes(ly.layer(*M2TXT)).insert(k.Text(name, k.Trans(x, (y0 + y1) // 2)))

    # ---------------------------------------------------------------- ubicación
    for b in range(5):
        place(bit, f'x{b + 4}', b, BX)
    place(cell('dfrbp_1'), 'x1', 0, 0, FF, True)
    place(cell('dfrbp_1'), 'x2', 1, 0)
    place(cell('dfrbp_1'), 'x10', 3, 0)
    fills = 0
    for row, cells in ((2, ('fill_8', 'fill_8', 'fill_2', 'fill_1', 'tielo', 'fill_1', 'and2_1')),
                       (4, ('fill_8', 'fill_8', 'fill_4', 'fill_2', 'fill_1', 'or2_1', 'fill_1'))):
        x = 0
        for name in cells:
            w = {'tielo': 4, 'and2_1': 5, 'or2_1': 5}.get(name) or int(name[5:])
            inst = {'tielo': 'x11', 'and2_1': 'x3', 'or2_1': 'x9'}.get(name)
            if inst is None:
                fills += 1
                inst = f'F{fills}'
            place(cell(name), inst, row, x, w * SITE, name == 'or2_1')
            x += w * SITE
        assert x == FF

    # ---------------------------------------------------------------- alimentación: M2 de 1 µm, 2 vías por riel
    for name, x, first in (('VSS', 4400, 0), ('VDD', 8700, 1), ('VSS', BX + 4100, 0), ('VDD', BX + 8700, 1)):
        box(M2, x - 500, BOT, x + 500, TOP)
        for r in range(first, ROWS + 1, 2):
            via(V1, x - 240, r * H)
            via(V1, x + 240, r * H)
        pin(name, x, 'abajo', 1000)
    via(V1, 13495, 1530)                             # x1.D = VDD
    via(V1, 13495, H)
    v(13495, 1530, H)

    # ---------------------------------------------------------------- CLK, POR_RAW_N y LO
    box(M2, XT['CLK'] - 100, BOT, XT['CLK'] + 100, gy(4, Y['CLK']) + END)
    pin('CLK', XT['CLK'], 'abajo')
    box(M2, XT['POR'] - 100, BOT, XT['POR'] + 100, gy(4, Y['POR']) + END)
    pin('POR_RAW_N', XT['POR'], 'abajo')
    v(XT['LO'], gy(0, Y['LO']), gy(4, Y['LO']))
    via(V1, XT['LO'], gy(2, 860))                    # salida de x11
    for r in range(ROWS):
        via(V2, XT['CLK'], gy(r, Y['CLK']))
        via(V2, XT['POR'], gy(r, Y['POR']))
        h(gy(r, Y['POR']), XT['POR'], FF)
        via(V2, XT['LO'], gy(r, Y['LO']))
        h(gy(r, Y['LO']), XT['LO'], FF)
    for r, xc in ((0, FF - 6690), (1, 6690), (3, 6690)):
        y = gy(r, Y['CLK'])
        h(y, xc, FF)
        via(V1, xc, gy(r, 1680))
        v(xc, gy(r, 1680), y)
        via(V2, xc, y)
    via(V1, XT['POR'], gy(1, 1750))                  # RESET_B de x2 y x10, sobre el tronco
    via(V1, XT['POR'], gy(3, 1750))
    x = FF - 2450                                    # RESET_B de x1
    via(V1, x, 1750)
    v(x, 1750, Y['POR'])
    via(V2, x, Y['POR'])

    # ---------------------------------------------------------------- acarreo: CO de cada bit al CI del siguiente
    for r in range(ROWS - 1):
        own, jump, ci = (2400, 2940, 1060) if r % 2 == 0 else (840, 300, 620)      # riel VDD / riel VSS compartido
        y = gy(r + 1, jump)
        v(XCO, gy(r, own), y)
        via(V2, XCO, y)
        h(y, XCO, XCI)
        via(V2, XCI, y)
        v(XCI, y, gy(r + 1, ci))

    # ---------------------------------------------------------------- señales
    v(490, 2400, gy(1, 1530))                        # net1: x1.Q -> x2.D, recto
    via(V1, 490, 2400)
    via(V1, 490, gy(1, 1530))
    # SYNC: x2.Q -> x3.A
    y, xa = gy(1, Y['CICO']), 11985
    via(V1, 13340, gy(1, 2400)); v(13340, gy(1, 2400), y); via(V2, 13340, y)
    h(y, xa, 13340); via(V2, xa, y); v(xa, y, gy(2, 680)); via(V1, xa, gy(2, 680))
    # EN: x3.X -> CI del bit 0
    y, xx = gy(2, 2940), 13515
    via(V1, xx, gy(2, 2650)); v(xx, gy(2, 2650), y); via(V2, xx, y)
    h(y, xx, XT['EN']); via(V2, XT['EN'], y); v(XT['EN'], y, 300); via(V2, XT['EN'], 300)
    h(300, XT['EN'], XCI); via(V2, XCI, 300); v(XCI, 300, 620)
    # DONE_N: x10.Q_N -> x3.B
    xb = 12495
    via(V1, 11540, gy(3, 1260)); v(11540, gy(3, 1260), y); via(V2, 11540, y)
    h(y, 11540, xb); via(V2, xb, y); v(xb, y, gy(2, 1650)); via(V1, xb, gy(2, 1650))
    # C4: CO del bit 4 -> x9.A
    xab, y = 12480, gy(4, Y['CICO'])
    h(y, xab, FF); via(V2, xab, y); v(xab, y, gy(4, 1695)); via(V1, xab, gy(4, 1695))
    # DN: x9.X -> x10.D
    xx, y = 11465, gy(4, 420)
    via(V1, xx, gy(4, 2800)); v(xx, gy(4, 2800), y); via(V2, xx, y)
    h(y, 425, xx); via(V2, 425, y); v(425, y, gy(3, 1530)); via(V1, 425, gy(3, 1530))
    # POR_B: x10.Q -> x9.B y pin
    y = gy(4, 2640)
    via(V1, 13340, gy(3, 2400)); v(13340, gy(3, 2400), y); via(V2, 13340, y)
    h(y, xab, 13340); via(V2, xab, y); via(V1, xab, gy(4, 2400))
    box(M2, xab - 100, gy(4, 2400) - END, xab + 100, TOP)
    pin('POR_B', xab, 'arriba')

    top.shapes(ly.layer(*BOUNDARY)).insert(k.Box(0, 0, FF + 24000, ROWS * H))
    for c in [c for c in ly.top_cells() if c.cell_index() != top.cell_index()]:
        c.prune_cell()
    return ly


def main():
    tmp = OUT + '.tmp.gds'
    build().write(tmp)
    new = k.Layout()
    new.read(tmp)
    if os.path.exists(OUT) and '--forzar' not in sys.argv:
        old = k.Layout()
        old.read(OUT)
        if not k.LayoutDiff().compare(old, new, k.LayoutDiff.SmartCellMapping | k.LayoutDiff.IgnoreDuplicates):
            os.remove(tmp)
            sys.exit(f'{OUT} es distinto de lo que genera este script (¿editado a mano?). Usar --forzar para pisarlo.')
    os.replace(tmp, OUT)
    print('wd_reset_sync:', new.top_cell().child_instances(), 'instancias ->', OUT, new.top_cell().dbbox())


if __name__ == '__main__':
    main()
