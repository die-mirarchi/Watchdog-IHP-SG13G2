# Layout ruteado de comp_sup (M1/M2). PCells SG13_dev + schmitt como celda de librería (WD_schmitt).
# Uso: python3 comp_sup_build.py <salida.gds> [schmitt.gds]
# Criterios (docs/layout/buenas_practicas_analogico.md):
#  - Par de entrada XM4 (VP) / XM5 (VN), 20/2 ng=4: centroide común 1D A A B B B B A A en UNA difusión, fuente común (net2)
#    compartida; dedos de 5/2 µm; dummies de poly L = 2 µm en los extremos.
#  - XM6 (cola) / XM7 (fuente 2.ª etapa), 2/4 sin partir (misma unidad que M1 de bias): fuente VSS compartida, poly dummies.
#  - Carga XM2 (diodo) / XM3, pmos 2/4: fuente VDD compartida, simétrica sobre el eje del par; poly dummies.
#  - XM1 pmos 4/4 partido en 2 dedos 2/4 (unidad de la carga) a ambos lados de XM2/XM3.
#  - schmitt abajo a la derecha, junto a net4. Anillo ntap dentro del NWell (canal-borde de pozo ≥ 2 µm), anillo ptap general.
import sys
import os
P = os.path.join(os.environ.get('PDK_ROOT', '/foss/pdks'), 'ihp-sg13g2/libs.tech/klayout/python')
sys.path[:0] = [P, P + '/pycell4klayout-api/source/python']
import pya, sg13g2_pycell_lib
if not pya.Technology.has_technology('sg13g2'): pya.Technology.create_technology('sg13g2').dbu = 0.001
ly = pya.Layout(); ly.dbu = 0.001; ly.technology_name = 'sg13g2'
top = ly.create_cell('comp_sup')
L = lambda a, b=0: ly.layer(a, b)
TXT, BND, POLY, NW, ACT, PSD, M1L = L(63), L(189, 4), L(5), L(31), L(1), L(14), L(8)
g = lambda v: round(v / 0.005) * 0.005
def pc(name, p): return ly.create_cell(name, 'SG13_dev', p)
def put(cell, x, y, rot=0): top.insert(pya.DCellInstArray(cell.cell_index(), pya.DCplxTrans(1, rot, False, g(x), g(y))))
def txt(s, x, y): pass                     # sin textos explicativos en el GDS
def box(layer, x0, y0, x1, y1): top.shapes(layer).insert(pya.DBox(g(x0), g(y0), g(x1), g(y1)))
T, GAP = 0.30, 1.0
_vs = {}
def vstack(nc, nr):
    k = (nc, nr)
    if k not in _vs: _vs[k] = pc('via_stack', {'b_layer': 'Activ', 't_layer': 'Metal1', 'vn_columns': nc, 'vn_rows': nr})
    return _vs[k]
def ring(x0, y0, x1, y1, ptype):
    sides = [(x0, y0, x1, y0 + T), (x0, y1 - T, x1, y1), (x0, y0, x0 + T, y1), (x1 - T, y0, x1, y1)]
    for (a, b, c, d) in sides:
        box(ACT, a, b, c, d); box(M1L, a, b, c, d)
        if ptype: box(PSD, a - 0.03, b - 0.03, c + 0.03, d + 0.03)
    m = 0.6
    for horiz, (a, b, c, d) in zip((1, 1, 0, 0), sides):
        ln = (c - a if horiz else d - b) - 2 * m
        n = int((ln + 0.18) // 0.34)
        top.insert(pya.DCellInstArray((vstack(n, 1) if horiz else vstack(1, n)).cell_index(),
                                      pya.DTrans(pya.DVector(g((a + c) / 2), g((b + d) / 2)))))
# ---- celdas
NA = pc('nmos', {'w': '10u', 'l': '2u', 'ng': 2})      # A = XM4 (VP): 2 dedos de 5/2
NB = pc('nmos', {'w': '20u', 'l': '2u', 'ng': 4})      # B = XM5 (VN): 4 dedos de 5/2
N24 = pc('nmos', {'w': '2u', 'l': '4u'})
P24 = pc('pmos', {'w': '2u', 'l': '4u'})
P44 = pc('pmos', {'w': '4u', 'l': '4u'})
# schmitt como librería: la instancia queda como referencia a WD_schmitt (KLayout la actualiza si la librería cambia)
_sl = pya.Library(); _sl.layout().read(sys.argv[2] if len(sys.argv) > 2 else 'design/blocks/schmitt/layout/schmitt.gds')
_sl.description = 'Watchdog: schmitt'; _sl.register('WD_schmitt')
SCH = ly.create_cell('schmitt', 'WD_schmitt')
DG = 0.45                                  # separación dummy de poly - Activ (igual que en bias, DRC OK)
FP = 2.38                                  # paso de dedo con L = 2 µm (0,30 S/D + 0,08 + L)
# ---- fila del par (referencia del eje de simetría)
xp = 7.0; yp = 0.0                          # se corre al final
WP = 2 * FP * 2 + 4 * FP + 0.30             # 19,34 µm
xc = None
rows = {}
def pair_row(x, y):
    put(NA, x, y); put(NB, x + 2 * FP, y); put(NA, x + 6 * FP, y)
    for xd in (x - DG - 2.0, x + WP + DG): box(POLY, xd, y - 0.18, xd + 2.0, y + 5.18); txt('dummy poly', xd + 0.1, y + 5.3)
    gate = lambda k: x + 0.34 + k * FP + 1.0
    for k, n in enumerate('AABBBBAA'): txt('XM4 (VP)' if n == 'A' else 'XM5 (VN)', gate(k) - 0.8, y + 2.5)
    for k, n in enumerate(['S', 'D4', 'S', 'D5', 'S', 'D5', 'S', 'D4', 'S']):
        txt({'S': 'S net2', 'D4': 'D net1', 'D5': 'D net3'}[n], x + 0.07 + k * FP, y - 0.5)
def two24(cell, x, y, names, dummy=True, hgt=2.0):
    put(cell, x, y); put(cell, x + 4.38, y)
    txt(names[0], x + 1.6, y + 0.9); txt(names[1], x + 4.38 + 1.6, y + 0.9)
    txt(names[2], x + 0.05, y + hgt + 0.25); txt(names[3], x + 4.40, y + hgt + 0.25); txt(names[4], x + 8.80, y + hgt + 0.25)
    if dummy:
        for xd in (x - DG - 4.0, x + 9.06 + DG): box(POLY, xd, y - 0.18, xd + 4.0, y + hgt + 0.18); txt('dummy poly', xd + 0.2, y + hgt + 0.3)
# ---- Coordenadas (compactado): fila inferior XM6/XM7 + schmitt; par encima; NWell (carga + XM1) arriba
GAP = 0.6                                    # anillo ptap - dispositivos
y_ring = 0.5
xp = y_ring + T + GAP + 2.45                 # dummy izquierdo del par a GAP del anillo
xc = xp + WP / 2                             # eje de simetría del par y de la carga
yb = y_ring + T + GAP + 0.18 + 0.2           # Activ de XM6/XM7
xb = xp - 2.0 + 4.0   # fila inferior alineada a la izquierda con el par (dummy en x = xp - 2,45); deja lugar al schmitt
two24(N24, xb, yb, ['XM6 (cola)', 'XM7', 'D net2', 'S VSS', 'D net4'])
xs = g(xb + 9.06 + DG + 4.0 + 1.0 + 0.24)    # schmitt a la derecha de la fila inferior (IN junto a net4)
ys = g(y_ring + T + GAP + 0.22)
put(SCH, xs, ys); txt('schmitt (IN = net4, OUT)', xs, ys + 4.4)
yp = g(max(yb + 2.0 + 2.6, ys + 4.0 + 0.24 + 1.3))   # par por encima del schmitt: bajo el par van el bus net2 (M1) y VP, sobre el riel VDD del schmitt
pair_row(xp, yp)
# NWell: una fila de pmos 2/4 (unidad única), simétrica respecto del eje del par:
#   [net4 | XM1a | VDD | XM2 | net1]  hueco  [net3 | XM3 | VDD | XM1b | net4]
# XM1 (4/4) se parte en 2 dedos 2/4 iguales a la carga: la relación XM1/XM3 = 2 queda por unidades (cancela el offset
# sistemático) y los dedos de XM1 hacen de vecinos (dummies activos) de XM2/XM3. LVS: --combine_devices.
ynw = yp + 5.18 + 1.3                        # canal de 1,3 µm sobre la poly del par
ypl = ynw + 2.0
GG = 0.8                                     # hueco entre los dos grupos (net1 | net3)
xl = xc - GG / 2 - 9.06                      # grupo izquierdo
put(P24, xl, ypl); put(P24, xl + 4.38, ypl)
xr2 = xc + GG / 2
put(P24, xr2, ypl); put(P24, xr2 + 4.38, ypl)
for nm, x in (('XM1a', xl), ('XM2 (diodo)', xl + 4.38), ('XM3', xr2), ('XM1b', xr2 + 4.38)): txt(nm, x + 1.4, ypl + 0.9)
for nm, x in (('net4', xl), ('VDD', xl + 4.38), ('net1', xl + 8.76), ('net3', xr2), ('VDD', xr2 + 4.38), ('net4', xr2 + 8.76)):
    txt(nm, x + 0.05, ypl + 2.25)
x1m = xr2 + 4.38                              # para el cálculo del anillo
EN = 2.0 - 0.31 - T                          # hueco Activ - anillo ntap para 2,0 µm hasta el borde del NWell
rx0 = g(xl - EN - T); rx1 = g(xr2 + 9.06 + EN + T)
ry0 = g(ynw + 0.31); ry1 = g(ypl + 2.0 + EN + T)
ring(rx0, ry0, rx1, ry1, False); box(NW, rx0 - 0.31, ry0 - 0.31, rx1 + 0.31, ry1 + 0.31)
txt('anillo ntap (VDD)', rx0 + 0.4, ry1 + 0.1)
X1 = g(max(rx1 + 0.31, xs + 5.04, xp + WP + DG + 2.0) + GAP + T); Y1 = g(ry1 + 0.31 + GAP + T)
ring(y_ring, y_ring, X1, Y1, True); txt('anillo ptap (VSS)', 1.0, 0.1)
txt('VP, VN (izq.)', 0.0, yp + 2.5); txt('VBN (abajo izq.)', 0.0, yb + 1.0); txt('OUT (der.)', X1 + 0.3, ys + 1.7)

# =====================================================================
# RUTEO: solo Metal1 y Metal2, ancho mínimo 0,20 µm (corrientes de µA)
# =====================================================================
M2L = L(10); W = 0.20
def m1(x0_, y0_, x1_, y1_): box(M1L, min(x0_, x1_), min(y0_, y1_), max(x0_, x1_), max(y0_, y1_))
def m2(x0_, y0_, x1_, y1_): box(M2L, min(x0_, x1_), min(y0_, y1_), max(x0_, x1_), max(y0_, y1_))
def hm1(xa, xb_, y): m1(min(xa, xb_) - W/2, y - W/2, max(xa, xb_) + W/2, y + W/2)
def vm1(x, ya, yb_): m1(x - W/2, min(ya, yb_) - W/2, x + W/2, max(ya, yb_) + W/2)
def hm2(xa, xb_, y): m2(min(xa, xb_) - W/2, y - W/2, max(xa, xb_) + W/2, y + W/2)
def vm2(x, ya, yb_): m2(x - W/2, min(ya, yb_) - W/2, x + W/2, max(ya, yb_) + W/2)
VIA12 = pc('via_stack', {'b_layer': 'Metal1', 't_layer': 'Metal2', 'vn_columns': 1, 'vn_rows': 1})
PCON = pc('via_stack', {'b_layer': 'GatPoly', 't_layer': 'Metal1', 'vn_columns': 1, 'vn_rows': 1})
def m1pad(x, y): box(M1L, x - 0.15, y - 0.17, x + 0.15, y + 0.17)   # M1.d: área mínima 0,09 µm² en contactos de compuerta aislados
def via(c, x, y): top.insert(pya.DCellInstArray(c.cell_index(), pya.DTrans(pya.DVector(g(x), g(y)))))
# --- columnas de S/D
kx = lambda k: xp + 0.15 + k * FP                       # par: k par = net2 (S); 1, 7 = net1; 3, 5 = net3
gx = lambda k: xp + 0.34 + k * FP                       # borde izquierdo de la compuerta k
cD6, cS67, cD7 = xb + 0.15, xb + 4.53, xb + 8.91        # fila inferior
c0, c1, c2 = xl + 0.15, xl + 4.53, xl + 8.91            # fila pmos: net4 | VDD | net1
c3, c4, c5 = xr2 + 0.15, xr2 + 4.53, xr2 + 8.91         #            net3 | VDD | net4
pB, pL, pR = y_ring + T/2, y_ring + T/2, X1 - T/2       # ejes del anillo ptap
nB, nR = ry0 + T/2, rx1 - T/2                           # ejes del anillo ntap (lado inferior y derecho)
y1 = ynw + 0.92; y2 = y1 + 0.50                         # pistas M1 dentro del anillo ntap: net1 (y1), net3 (y2)
# --- compuertas del par: VP abajo (dedos 0-1 y 6-7), VN arriba (dedos 2-5), contactos simétricos
box(POLY, gx(0), yp - 0.50, gx(1) + 2.0, yp - 0.17); box(POLY, gx(6), yp - 0.50, gx(7) + 2.0, yp - 0.17)
box(POLY, gx(2), yp + 5.17, gx(5) + 2.0, yp + 5.50)
yVP = yp - 0.62; yVN = yp + 5.62
for k in (1, 7): via(PCON, kx(k), yVP); via(VIA12, kx(k), yVP); m1pad(kx(k), yVP)
via(PCON, kx(4), yVN)
# --- VP: M2 bajo el par, de k7 al pin izquierdo
hm2(0.1, kx(7), yVP)
# --- VN: M1 sobre el par (entre el par y el NWell) hasta el dummy izquierdo; ahí sube a M2 y sale al pin
xdl = xp - DG - 1.0                                     # centro del dummy de poly izquierdo del par
hm1(xdl, kx(4), yVN); via(VIA12, xdl, yVN); hm2(0.1, xdl, yVN)
# --- net2: fuentes del par a un bus M1 bajo el par, y bajada al drenador de XM6
yN2 = yp - 1.20
for k in (0, 2, 4, 6, 8): vm1(kx(k), yp + 0.2, yN2)
hm1(kx(0), kx(8), yN2); vm1(cD6, yb + 1.8, yN2)
# --- VBN: barra de poly sobre XM6/XM7, contacto centrado, M2 al pin izquierdo
box(POLY, xb + 0.34, yb + 2.17, xb + 8.72, yb + 2.50)
yVB = yb + 2.62; via(PCON, cS67, yVB); via(VIA12, cS67, yVB); m1pad(cS67, yVB); hm2(0.1, cS67, yVB)
# --- VSS: fuente común de XM6/XM7 y dummies al anillo ptap
vm1(cS67, pB, yb + 0.3)
for xd in (xb - DG - 2.0, xb + 9.06 + DG + 2.0):        # dummies de la fila inferior (L = 4)
    via(PCON, xd, yb + 1.0); vm1(xd, pB, yb + 1.0)
via(PCON, xdl, yp + 2.5); hm1(pL, xdl, yp + 2.5)        # dummy izquierdo del par
xdr = xp + WP + DG + 1.0; via(PCON, xdr, yp + 2.5); hm1(xdr, pR, yp + 2.5)   # dummy derecho del par
for xx in (xs + 0.6, xs + 4.2): vm1(xx, pB, ys - 0.1)   # riel VSS del schmitt al anillo
# --- drenadores del par: vía M1->M2 dentro de la tira y subida en M2 cruzando el anillo ntap
yDv = yp + 4.85
for k, yy in ((1, y1), (7, y1), (3, y2), (5, y2)):
    via(VIA12, kx(k), yDv); vm2(kx(k), yDv, yy); via(VIA12, kx(k), yy)
hm1(kx(1), kx(7), y1)                                   # net1
hm1(kx(3), kx(5), y2)                                   # net3
# carga: net3 -> drenador de XM3 (c3 baja en M1 hasta y2); net1 -> drenador de XM2 (c2 baja en M2 hasta y1)
vm1(c3, ypl + 0.3, y2)
via(VIA12, c2, ypl + 0.15); vm2(c2, ypl + 0.15, y1); via(VIA12, c2, y1)
# --- VDD: fuentes de la fila pmos al lado inferior del anillo ntap (en M2, cruzando net1/net3)
for cc in (c1, c4): via(VIA12, cc, ypl + 0.15); vm2(cc, ypl + 0.15, nB); via(VIA12, cc, nB)
# --- compuertas pmos: net1 (XM2 + XM3, barra centrada) y net3 (XM1a, XM1b)
yPT = ypl + 2.62
box(POLY, xl + 4.72, ypl + 2.17, xr2 + 4.34, ypl + 2.50); via(PCON, xc, yPT)
vm1(c2, ypl + 1.8, yPT); hm1(c2, xc, yPT)               # diodo XM2: compuerta -> drenador
box(POLY, xl + 0.34, ypl + 2.17, xl + 4.34, ypl + 2.50); box(POLY, xr2 + 4.72, ypl + 2.17, xr2 + 8.72, ypl + 2.50)
xg1a, xg1b = xl + 2.34, xr2 + 6.72
for xx in (xg1a, xg1b): via(PCON, xx, yPT); via(VIA12, xx, yPT); m1pad(xx, yPT)
via(VIA12, c3, ypl + 1.85); vm2(c3, ypl + 1.85, yPT); hm2(xg1a, xg1b, yPT)   # net3 a las compuertas de XM1
# --- net4: drenadores de XM1a/XM1b (M1 arriba de la fila), baja en M2 por la derecha a XM7 y al IN del schmitt
yN4 = ypl + 3.10; xN4 = xs + 3.155
vm1(c0, ypl + 1.8, yN4); vm1(c5, ypl + 1.8, yN4); hm1(c0, xN4, yN4); via(VIA12, xN4, yN4)
yIN = ys + 1.08
vm2(xN4, yIN, yN4); via(VIA12, xN4, yIN)
via(VIA12, cD7, yIN); hm2(cD7, xN4, yIN)
# --- OUT del schmitt: M2 al pin derecho por debajo de la vía de IN
yOUT = ys + 0.62; xOUT = xs + 2.39
via(VIA12, xOUT, yOUT); hm2(xOUT, X1 + 0.4, yOUT)
# --- VDD del schmitt y pin VDD: M2 por el eje del lado derecho del anillo ntap
yVDDp = ypl + 1.0
via(VIA12, nR, ys + 3.78); vm2(nR, ys + 3.78, yVDDp); via(VIA12, nR, yVDDp); hm2(nR, X1 + 0.4, yVDDp)
# --- pines
PIN2, TXT2, PIN1, TXT1 = L(10, 2), L(10, 25), L(8, 2), L(8, 25)
def pin2(name, x0_, x1_, yy):
    box(PIN2, x0_, yy - 0.1, x1_, yy + 0.1); top.shapes(TXT2).insert(pya.DText(name, pya.DTrans(pya.DVector(g((x0_ + x1_) / 2), g(yy)))))
for name, yy in (('VP', yVP), ('VN', yVN), ('VBN', yVB)): pin2(name, 0.0, 0.5, yy)
for name, yy in (('OUT', yOUT), ('VDD', yVDDp)): pin2(name, X1, X1 + 0.5, yy)
box(PIN1, 0.5, Y1 / 2 - 0.3, 0.8, Y1 / 2 + 0.3); top.shapes(TXT1).insert(pya.DText('VSS', pya.DTrans(pya.DVector(0.65, g(Y1 / 2)))))
box(BND, 0, 0, g(X1 + 0.5), g(Y1 + 0.5))
ly.write(sys.argv[1])
bb = top.dbbox(); print('bbox', bb, 'area', round(bb.width() * bb.height(), 1), 'xc', xc)
