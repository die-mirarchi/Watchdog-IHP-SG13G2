# Layout ruteado de comp_inf (Metal1/Metal2). PCells SG13_dev + schmitt como celda de librería (WD_schmitt).
# Uso: python3 comp_inf_build.py <salida.gds> [schmitt.gds]
# Criterios (docs/layout/buenas_practicas_analogico.md), espejo de comp_sup:
#  - Par PMOS XM7 (VP) / XM8 (VN), 20/1 ng=4: centroide común A A B B B B A A en una difusión, fuente común net3,
#    dummies de poly L = 1 µm; dentro de un NWell rectangular con anillo ntap (canal - borde de NWell >= 2 µm).
#  - XM1 (cola) / XM2 (fuente 2.ª etapa), pmos 4/4 sin partir (unidad de M2 del bias, sin dummies como en el bias),
#    fuente VDD compartida, en el mismo NWell.
#  - Carga NMOS 1/8 en dos filas con la unidad 1/8: [XM9 (diodo) | VSS | XM10] y [XM3a | VSS | XM3b]
#    (XM3 2/8 = 2 dedos: relación 2:1 por unidades). Ejes de simetría alineados con el del par.
#  - schmitt a la derecha del NWell, entre net2 de XM2 (abajo) y de XM3 (arriba).
import sys
import os
P = os.path.join(os.environ.get('PDK_ROOT', '/foss/pdks'), 'ihp-sg13g2/libs.tech/klayout/python')
sys.path[:0] = [P, P + '/pycell4klayout-api/source/python']
import pya, sg13g2_pycell_lib
if not pya.Technology.has_technology('sg13g2'): pya.Technology.create_technology('sg13g2').dbu = 0.001
SCH_GDS = sys.argv[2] if len(sys.argv) > 2 else 'design/blocks/schmitt/layout/schmitt.gds'
# schmitt como librería: la instancia queda como referencia a WD_schmitt (KLayout la actualiza si la librería cambia)
_sl = pya.Library(); _sl.layout().read(SCH_GDS); _sl.description = 'Watchdog: schmitt'; _sl.register('WD_schmitt')
ly = pya.Layout(); ly.dbu = 0.001; ly.technology_name = 'sg13g2'
top = ly.create_cell('comp_inf')
L = lambda a, b=0: ly.layer(a, b)
BND, POLY, NW, ACT, PSD, M1L, M2L = L(189, 4), L(5), L(31), L(1), L(14), L(8), L(10)
g = lambda v: round(v / 0.005) * 0.005
def pc(name, p): return ly.create_cell(name, 'SG13_dev', p)
def put(cell, x, y): top.insert(pya.DCellInstArray(cell.cell_index(), pya.DTrans(pya.DVector(g(x), g(y)))))
def box(layer, x0, y0, x1, y1): top.shapes(layer).insert(pya.DBox(g(min(x0, x1)), g(min(y0, y1)), g(max(x0, x1)), g(max(y0, y1))))
T, GAP, W = 0.30, 0.60, 0.20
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
    for horiz, (a, b, c, d) in zip((1, 1, 0, 0), sides):
        n = int(((c - a if horiz else d - b) - 1.2 + 0.18) // 0.34)
        top.insert(pya.DCellInstArray((vstack(n, 1) if horiz else vstack(1, n)).cell_index(),
                                      pya.DTrans(pya.DVector(g((a + c) / 2), g((b + d) / 2)))))
def hm1(xa, xb_, y): box(M1L, min(xa, xb_) - W/2, y - W/2, max(xa, xb_) + W/2, y + W/2)
def vm1(x, ya, yb_): box(M1L, x - W/2, min(ya, yb_) - W/2, x + W/2, max(ya, yb_) + W/2)
def hm2(xa, xb_, y): box(M2L, min(xa, xb_) - W/2, y - W/2, max(xa, xb_) + W/2, y + W/2)
def vm2(x, ya, yb_): box(M2L, x - W/2, min(ya, yb_) - W/2, x + W/2, max(ya, yb_) + W/2)
VIA12 = pc('via_stack', {'b_layer': 'Metal1', 't_layer': 'Metal2', 'vn_columns': 1, 'vn_rows': 1})
PCON = pc('via_stack', {'b_layer': 'GatPoly', 't_layer': 'Metal1', 'vn_columns': 1, 'vn_rows': 1})
def m1pad(x, y): box(M1L, x - 0.15, y - 0.17, x + 0.15, y + 0.17)   # M1.d: área mínima 0,09 µm² en contactos de compuerta aislados
def via(c, x, y): put(c, x, y)
# ---- celdas
PA = pc('pmos', {'w': '10u', 'l': '1u', 'ng': 2})      # A = XM7 (VP): 2 dedos de 5/1
PB = pc('pmos', {'w': '20u', 'l': '1u', 'ng': 4})      # B = XM8 (VN): 4 dedos de 5/1
P44 = pc('pmos', {'w': '4u', 'l': '4u'})
N18 = pc('nmos', {'w': '1u', 'l': '8u'})
SCH = ly.create_cell('schmitt', 'WD_schmitt')           # proxy de librería
FP, DG, DPW = 1.38, 0.45, 1.0                           # paso de dedo (L = 1), dummy-Activ, ancho del dummy (L)
WP = 8 * FP + 0.30                                      # 11,34 µm
WL = 2 * 8.68 - 0.30                                    # fila de carga: 17,06 µm
# ---- coordenadas
y_ring = 0.5
xl = y_ring + T + GAP                                   # Activ de las filas de carga (izquierda)
xc = xl + WL / 2                                        # eje de simetría común
xp = xc - WP / 2
nwx0 = g(xc - WP / 2 - DG - DPW - 0.4 - T - 0.31); nwx1 = g(xc + WP / 2 + DG + DPW + 0.4 + T + 0.31)
rx0, rx1 = nwx0 + 0.31, nwx1 - 0.31
nwy0 = y_ring + T + GAP
ry0 = nwy0 + 0.31
yb = nwy0 + 2.0                                         # Activ de XM1/XM2 (WPE)
yp = yb + 4.0 + 2.0                                     # Activ del par
nwy1 = yp + 5.0 + 2.0
ry1 = nwy1 - 0.31
y1 = nwy1; y2 = y1 + 0.5                                # pistas M1: net4 (y1), net1 (y2)
yl2 = y2 + 0.6                                          # fila XM9 | XM10
yl1 = yl2 + 1.0 + 1.8                                   # fila XM3a | XM3b
xs = g(nwx1 + 1.0 + 0.24); ys = yp                      # schmitt
X1 = g(max(xs + 5.04, xl + WL) + GAP + T); Y1 = g(yl1 + 1.0 + 0.18 + GAP + T)
# ---- dispositivos
xb = xc - 9.06 / 2
put(P44, xb, yb); put(P44, xb + 4.38, yb)                       # [net3 | XM1 | VDD | XM2 | net2]
put(PA, xp, yp); put(PB, xp + 2 * FP, yp); put(PA, xp + 6 * FP, yp)
for xd in (xp - DG - DPW, xp + WP + DG): box(POLY, xd, yp - 0.18, xd + DPW, yp + 5.18)
put(N18, xl, yl2); put(N18, xl + 8.38, yl2)                     # [net4 | XM9 | VSS | XM10 | net1]
put(N18, xl, yl1); put(N18, xl + 8.38, yl1)                     # [net2 | XM3a | VSS | XM3b | net2]
put(SCH, xs, ys)
ring(rx0, ry0, rx1, ry1, False); box(NW, nwx0, nwy0, nwx1, nwy1)
ring(y_ring, y_ring, X1, Y1, True)
# ---- columnas
kx = lambda k: xp + 0.15 + k * FP                       # par: k par = net3; 1, 7 = net4 (XM7); 3, 5 = net1 (XM8)
gx = lambda k: xp + 0.34 + k * FP
cD1, cS12, cD2 = xb + 0.15, xb + 4.53, xb + 8.91
d9, sL, d10 = xl + 0.15, xl + 8.53, xl + 16.91          # columnas de las filas de carga (iguales en ambas filas)
nL, nR, nB = rx0 + T/2, rx1 - T/2, ry0 + T/2            # ejes del anillo ntap
pL, pR, pT = y_ring + T/2, X1 - T/2, Y1 - T/2           # ejes del anillo ptap
# ---- VBP: barra bajo XM1/XM2, contacto en XM1, M2 al pin izquierdo
box(POLY, xb + 0.34, yb - 0.50, xb + 8.72, yb - 0.17)
yVBP = yb - 0.62; xVBP = xb + 2.34
via(PCON, xVBP, yVBP); via(VIA12, xVBP, yVBP); m1pad(xVBP, yVBP); hm2(0.1, xVBP, yVBP)
# ---- VDD: fuente común de XM1/XM2 al anillo ntap; dummies del par a VDD; pin a la izquierda
vm1(cS12, nB, yb + 0.3)
xdl, xdr = xp - DG - DPW / 2, xp + WP + DG + DPW / 2
via(PCON, xdl, yp + 2.5); hm1(nL, xdl, yp + 2.5)
via(PCON, xdr, yp + 2.5); hm1(xdr, nR, yp + 2.5)
yVDD = yb + 2.0; via(VIA12, nL, yVDD); hm2(0.1, nL, yVDD)
# ---- compuertas del par: VP abajo (dedos 0-1 y 6-7), VN arriba (dedos 2-5, contacto centrado)
box(POLY, gx(0), yp - 0.50, gx(1) + 1.0, yp - 0.17); box(POLY, gx(6), yp - 0.50, gx(7) + 1.0, yp - 0.17)
box(POLY, gx(2), yp + 5.17, gx(5) + 1.0, yp + 5.50)
yVP, yVN = yp - 0.62, yp + 5.62
for k in (1, 7): via(PCON, kx(k), yVP); via(VIA12, kx(k), yVP); m1pad(kx(k), yVP)
hm2(0.1, kx(7), yVP)
via(PCON, kx(4), yVN); hm1(xdl, kx(4), yVN); via(VIA12, xdl, yVN); hm2(0.1, xdl, yVN)
# ---- net3: fuentes del par a un bus M1 bajo el par y bajada al drenador de XM1
yN3 = yp - 1.20
for k in (0, 2, 4, 6, 8): vm1(kx(k), yp + 0.2, yN3)
hm1(kx(0), kx(8), yN3); vm1(cD1, yb + 3.8, yN3)
# ---- drenadores del par: vía dentro de la tira, suben en M2 cruzando el anillo ntap, se unen en M1 sobre el NWell
yDv = yp + 4.85
for k, yy in ((1, y1), (7, y1), (3, y2), (5, y2)):
    via(VIA12, kx(k), yDv); vm2(kx(k), yDv, yy); via(VIA12, kx(k), yy)
hm1(d9, kx(7), y1); vm1(d9, y1, yl2 + 0.3)              # net4 -> drenador de XM9
hm1(kx(3), d10, y2); vm1(d10, y2, yl2 + 0.3)            # net1 -> drenador de XM10
# ---- fila XM9 | XM10: compuertas net4 (barra arriba), diodo a XM9
box(POLY, xl + 0.34, yl2 + 1.17, xl + 16.72, yl2 + 1.50)
yG2 = yl2 + 1.62; xG2 = xl + 4.34
via(PCON, xG2, yG2); hm1(d9, xG2, yG2); vm1(d9, yl2 + 0.7, yG2)
# ---- fila XM3a | XM3b: compuertas net1 (barra abajo), contacto en XM3b unido al drenador de XM10
box(POLY, xl + 0.34, yl1 - 0.50, xl + 16.72, yl1 - 0.17)
yG1 = yl1 - 0.62; xG1 = xl + 12.72
via(PCON, xG1, yG1); hm1(xG1, d10, yG1); vm1(d10, yl2 + 0.7, yG1)
# ---- VSS: fuentes centrales de las dos filas de carga al anillo ptap; schmitt al anillo
vm1(sL, yl2 + 0.3, pT)
box(M1L, xs + 4.8, ys - 0.22, pR, ys + 0.22)
# ---- net2: drenadores de XM3a/XM3b (M2 sobre la fila), tronco M2 a la izquierda del schmitt, IN y drenador de XM2
xT = g(nwx1 + 0.8); yN2 = yl1 + 1.35
for cc in (d9, d10): via(VIA12, cc, yl1 + 0.85); vm2(cc, yl1 + 0.85, yN2)
hm2(d9, xT, yN2); vm2(xT, yb + 3.5, yN2)
via(VIA12, cD2, yb + 3.5); hm2(cD2, xT, yb + 3.5)
xIN, yIN = xs + 3.155, ys + 1.08
via(VIA12, xIN, yIN); hm2(xT, xIN, yIN)
# ---- schmitt: VDD por M1 desde el lado derecho del anillo ntap; OUT en M2 al pin derecho
box(M1L, nR - T/2, ys + 3.56, xs + 0.5, ys + 4.0)
xOUT, yOUT = xs + 2.39, ys + 0.62
via(VIA12, xOUT, yOUT); hm2(xOUT, X1 + 0.4, yOUT)
# ---- pines
PIN2, TXT2, PIN1, TXT1 = L(10, 2), L(10, 25), L(8, 2), L(8, 25)
def pin2(name, x0_, x1_, yy):
    box(PIN2, x0_, yy - 0.1, x1_, yy + 0.1); top.shapes(TXT2).insert(pya.DText(name, pya.DTrans(pya.DVector(g((x0_ + x1_) / 2), g(yy)))))
for name, yy in (('VBP', yVBP), ('VDD', yVDD), ('VP', yVP), ('VN', yVN)): pin2(name, 0.0, 0.5, yy)
pin2('OUT', X1, X1 + 0.5, yOUT)
box(PIN1, 0.5, Y1 / 2 - 0.3, 0.8, Y1 / 2 + 0.3); top.shapes(TXT1).insert(pya.DText('VSS', pya.DTrans(pya.DVector(0.65, g(Y1 / 2)))))
box(BND, 0, 0, X1 + 0.5, Y1 + 0.5)
ly.write(sys.argv[1])
bb = top.dbbox(); print('bbox', bb, 'area', round(bb.width() * bb.height(), 1))
