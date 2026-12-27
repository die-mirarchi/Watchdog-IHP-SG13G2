#!/usr/bin/env python3
"""Rutea one_bit sobre el GDS ya ubicado (celdas y etiquetas de pines) y quita las guías 63/0.

    python verification/layout/one_bit_build.py            (desde la raíz del repo)

Se niega a correr si el top ya tiene ruteo, para no pisar ediciones hechas a mano.

Criterio: baldosa apilable para counter17. CLK, POR_B y CLR son pistas M3 de borde a borde y CO/CI comparten
altura (CO sale por el borde izquierdo, CI entra por el derecho): dos baldosas pegadas quedan conectadas.
CLK va sola en la pista de arriba: pegada a Q le acoplaba 2,4 fF y pegada a POR_B, 47 fF en los 17 bits de counter17.
M3 horizontal y M2 vertical; dos excepciones: D va en M1 y NCLR en un tramo corto de M2.
"""
import sys
import klayout.db as k

GDS = 'design/blocks/counter_bit/layout/one_bit.gds'
M1, V1, M2, V2, M3 = (8, 0), (19, 0), (10, 0), (29, 0), (30, 0)
W, VIA = 200, 190                                   # ancho de pista y lado de vía (nm)
X0, X1 = -10080, 13920                              # bordes de la baldosa
Y = dict(INC=420, CICO=840, CLR=1260, Q=1680, POR_B=2100, CLK=3360)      # centros de las pistas M3


def main():
    ly = k.Layout(); ly.read(GDS); top = ly.top_cell()
    for key in (M1, V1, M2, V2, M3):
        i = ly.find_layer(*key)
        if i is not None and not top.shapes(i).is_empty():
            sys.exit(f'El top ya tiene formas en {key}: no se toca.')
    guides = ly.find_layer(63, 0)
    if guides is not None:
        top.shapes(guides).clear()

    def box(layer, x0, y0, x1, y1):
        top.shapes(ly.layer(*layer)).insert(k.Box(x0, y0, x1, y1))

    def h(layer, y, xa, xb):                        # pista horizontal
        box(layer, xa, y - W // 2, xb, y + W // 2)

    def v(layer, x, ya, yb):                        # pista vertical
        box(layer, x - W // 2, ya, x + W // 2, yb)

    def via(layer, x, y):
        box(layer, x - VIA // 2, y - VIA // 2, x + VIA // 2, y + VIA // 2)

    def stub(x, ya, yb):                            # M2 vertical, largo mínimo 0,74 µm (M2.d)
        lo, hi = min(ya, yb) - 150, max(ya, yb) + 150
        if hi - lo < 740:
            c = (lo + hi) // 2
            lo, hi = c - 370, c + 370
        v(M2, x, lo, hi)

    def tap(x, y_pin, net, y_via2=None):            # pin M1 -> vía1 -> M2 -> vía2 -> pista M3
        yt = y_via2 or Y[net]
        via(V1, x, y_pin); stub(x, y_pin, yt); via(V2, x, yt)

    # D: x2.X -> x1.D, adyacentes: un puente de M1
    h(M1, 1200, -200, 300)

    # NCLR: x4.Y -> x2.B, tramo corto en M2
    via(V1, -2870, 1680); via(V1, -1425, 1680); h(M2, 1680, -3020, -1275)

    # INC: x3.X -> x2.A
    tap(-4100, 2400, 'INC')
    tap(-1955, 650, 'INC')
    h(M3, Y['INC'], -4250, -1805)

    # Q: x1.Q -> x3.A, x5.B
    for x, yp in ((13355, 2400), (-7170, 1680), (-8655, 1680)):
        tap(x, yp, 'Q')
    h(M3, Y['Q'], -8805, 13505)

    # CI: x5.A, x3.B y entrada por el borde derecho
    tap(-8100, Y['CICO'], 'CICO')
    tap(-5250, 1690, 'CICO')
    h(M3, Y['CICO'], -8250, X1)

    # CO: x5.X al borde izquierdo, a la misma altura que CI
    tap(-9705, 2400, 'CICO')
    h(M3, Y['CICO'], X0, -9355)            # ≥ 0,72 µm de largo (M3.d)

    # Pistas pasantes compartidas por los 17 bits
    for net, x, yp in (('CLR', -3370, 1680), ('CLK', 6720, 1680), ('POR_B', 2450, 1750)):
        tap(x, yp, net)
        h(M3, Y[net], X0, X1)

    ly.write(GDS)
    print('ruteado:', GDS)


if __name__ == '__main__':
    main()
