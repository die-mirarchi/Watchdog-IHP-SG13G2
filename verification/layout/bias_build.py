# Floorplan optimizado del bias (sin conexiones). PCells SG13_dev reales.
# Criterios: espejo M1/M3 con fuente compartida (unidad 2/4 igual a los comparadores), dummies de poly, R1 con dummies y sin nada encima,
# anillos de tap dibujados con Activ/M1 + via_stack (como el schmitt): ptap alrededor del bloque, ntap en anillo dentro del NWell de M2 (distancia canal-borde de pozo ≈ 2 µm),
# MIM fuera de las zonas de precisión.
import sys
P='/tmp/pdk/ihp-sg13g2/libs.tech/klayout/python'
sys.path[:0]=[P, P+'/pycell4klayout-api/source/python']
import pya, sg13g2_pycell_lib
if not pya.Technology.has_technology('sg13g2'): pya.Technology.create_technology('sg13g2').dbu = 0.001
ly = pya.Layout(); ly.dbu = 0.001; ly.technology_name = 'sg13g2'
top = ly.create_cell('bias')
L = lambda a, b=0: ly.layer(a, b)
TXT, BND, POLY, NW = L(63), L(189, 4), L(5), L(31)
def pc(name, p): return ly.create_cell(name, 'SG13_dev', p)
def put(cell, x, y, rot=0):
    top.insert(pya.DCellInstArray(cell.cell_index(), pya.DCplxTrans(1, rot, False, x, y)))
def txt(s, x, y): pass                           # sin TEXT explicativo en el GDS: las llamadas quedan como notas del código
def box(layer, x0, y0, x1, y1): top.shapes(layer).insert(pya.DBox(x0, y0, x1, y1))
g = lambda v: round(v / 0.005) * 0.005           # grilla de 5 nm
# celdas
NM = pc('nmos', {'w': '1u', 'l': '4u'})                      # dedo unitario de M1/M3 (2 por transistor)
PM = pc('pmos', {'w': '4u', 'l': '4u'})
RH = pc('rhigh', {'Calculate': 'R', 'w': '0.5u', 'l': '29.625u', 'b': 0})
CM = pc('cmim', {'Calculate': 'C', 'w': '26u', 'l': '26u'})
T, GAP = 0.30, 1.0                                 # ancho de anillo (Activ/M1 de 0,30 µm como los rieles del schmitt), separación
ACT, PSD, M1L = L(1), L(14), L(8)
_vs = {}
def vstack(nc, nr):
    k = (nc, nr)
    if k not in _vs: _vs[k] = pc('via_stack', {'b_layer': 'Activ', 't_layer': 'Metal1', 'vn_columns': nc, 'vn_rows': nr})
    return _vs[k]
def ring(x0, y0, x1, y1, ptype):
    """Anillo de tap: Activ + M1 de ancho T (4 rectángulos solapados) y via_stack Activ->M1 en cada lado.
    ptype=True: ptap (agrega pSD, encierra 0,03 µm); False: ntap (debe quedar dentro de un NWell)."""
    sides = [(x0, y0, x1, y0 + T), (x0, y1 - T, x1, y1), (x0, y0, x0 + T, y1), (x1 - T, y0, x1, y1)]
    for (a, b, c, d) in sides:
        box(ACT, a, b, c, d); box(M1L, a, b, c, d)
        if ptype: box(PSD, a - 0.03, b - 0.03, c + 0.03, d + 0.03)
    m = 0.6                                       # contactos lejos de las esquinas
    for horiz, (a, b, c, d) in zip((1, 1, 0, 0), sides):
        ln = (c - a if horiz else d - b) - 2 * m
        n = int((ln + 0.18) // 0.34)
        cx, cy = g((a + c) / 2), g((b + d) / 2)
        top.insert(pya.DCellInstArray(vstack(n, 1).cell_index() if horiz else vstack(1, n).cell_index(), pya.DTrans(pya.DVector(cx, cy))))
# ---------------- R1: 8 tramos + 2 dummies (horizontales, mismo sentido)
x0 = 0.5 + T + GAP; y0 = 0.5 + T + GAP
RP = 1.2
for k in range(10):
    put(RH, x0 + 30.235, y0 + 0.2 + k * RP, 90)
    txt('R1 dummy (a VSS)' if k in (0, 9) else f'R1.{k}', x0, y0 + 0.45 + k * RP)
xR1 = x0 + 30.845; yR1 = y0 + 9 * RP + 0.9
# DRC (maximal): SalBlock (Sal.b 0,42) y EXTBlock (EXTB.b 0,31) entre tramos vecinos quedan a 0,30 µm.
# Se rellena el hueco para que formen un bloque continuo (mismo ancho en x, no toca contactos ni el tamaño del arreglo).
for k in range(9):
    yb0 = g(y0 + 0.9 + k * RP - 0.05); yb1 = g(y0 + (k + 1) * RP + 0.05)   # solapa 0,05 µm con cada tramo
    box(L(28), g(x0 + 0.61), yb0, g(x0 + 30.235), yb1)       # SalBlock (x 2,41..32,035)
    box(L(111), g(x0), yb0, g(x0 + 30.845), yb1)              # EXTBlock (x 1,80..32,645)
# ---------------- M1/M3: un dedo 2/4 µm cada uno (misma unidad W/L que los espejos de los comparadores),
# fuente compartida en el centro y drenadores hacia afuera: [D M1 = VBN | S = VSS | D M3 = VBP]
NM2 = pc('nmos', {'w': '2u', 'l': '4u'})
xq0 = g(xR1 + 2.0)
DP = 4.0; DG = 0.45                                 # dummy de poly (mismo L) y separación al Activ
xr = g(xq0 + DG + DP); yr1 = g(y0 + 0.5); yr2 = yr1  # una sola fila
put(NM2, xr, yr1); put(NM2, xr + 4.38, yr1)
txt('M1 (diodo)', xr + 1.6, yr1 + 0.9); txt('M3', xr + 4.38 + 1.6, yr1 + 0.9)
txt('D M1 (VBN)', xr + 0.05, yr1 + 2.25); txt('S (VSS)', xr + 4.40, yr1 + 2.25); txt('D M3 (VBP)', xr + 8.80, yr1 + 2.25)
xq1 = xr + 9.06
for xd in (xr - DG - DP, xq1 + DG):
    box(POLY, xd, yr1 - 0.18, xd + DP, yr1 + 2.18); txt('dummy poly (a VSS)', xd + 0.2, yr1 + 2.3)
yr2 = yr1 + 1.0                                     # para que la ubicación de M2 de abajo quede igual de separada
xNend = xq1 + DG + DP
# ---------------- M2 en su NWell con anillo de ntap (distancia Activ-borde de NWell ≈ 2,1 µm)
G2 = 1.48
cw = 4.68 + 2 * (G2 + T + 0.31); ch = 4.0 + 2 * (G2 + T + 0.31)
nw_x0 = g((xq0 + xNend) / 2 - cw / 2); nw_y0 = g(yr2 + 1.18 + 1.6)
ax = g(nw_x0 + 0.31 + T + G2); ay = g(nw_y0 + 0.31 + T + G2)
put(PM, ax, ay); txt('M2 (diodo, VBP)', ax + 0.2, ay + 2.0)
rx0, ry0 = nw_x0 + 0.31, nw_y0 + 0.31; rx1, ry1 = rx0 + 2 * (T + G2) + 4.68, ry0 + 2 * (T + G2) + 4.0
ring(g(rx0), g(ry0), g(rx1), g(ry1), False)
box(NW, nw_x0, nw_y0, g(nw_x0 + cw), g(nw_y0 + ch)); txt('anillo ntap (VDD)', rx0, ry1 + 0.15)
# ---------------- anillo de ptap alrededor de todo el bloque de dispositivos
X1 = g(max(xNend, nw_x0 + cw) + GAP + T); Y1 = g(max(yR1, nw_y0 + ch) + GAP + T)
ring(0.5, 0.5, X1, Y1, True)
txt('anillo ptap (VSS)', 1.0, 0.0)
# ---------------- MIM (fuera de R1 y del espejo): C1 VBN-VSS a la izquierda, C2 VDD-VBP sobre M2
yc = g(Y1 + 3.2)                                    # canal de 3,2 µm para las conexiones a las placas
xc1 = 1.1                                            # Metal5 de C1 desde x = 0,5 (alineado con el anillo)
xc2 = g(xc1 + 27.2 + 1.4)                            # C2 a la derecha, encima de la columna de M2
put(CM, xc1, yc); txt('C1 (VBN-VSS)', xc1, yc + 26.8)
put(CM, xc2, yc); txt('C2 (VDD-VBP)', xc2, yc + 26.8)

# =====================================================================
# RUTEO: solo Metal1 y Metal2 (las placas de los MIM se alcanzan con pilas verticales de vías)
# =====================================================================
M2L = L(10)
W1, W2 = 0.20, 0.20
def m1(x0_, y0_, x1_, y1_): box(M1L, g(min(x0_, x1_)), g(min(y0_, y1_)), g(max(x0_, x1_)), g(max(y0_, y1_)))
def m2(x0_, y0_, x1_, y1_): box(M2L, g(min(x0_, x1_)), g(min(y0_, y1_)), g(max(x0_, x1_)), g(max(y0_, y1_)))
def hm1(xa, xb, y): m1(min(xa,xb) - W1/2, y - W1/2, max(xa,xb) + W1/2, y + W1/2)
def vm1(x, ya, yb): m1(x - W1/2, min(ya,yb) - W1/2, x + W1/2, max(ya,yb) + W1/2)
def hm2(xa, xb, y): m2(min(xa,xb) - W2/2, y - W2/2, max(xa,xb) + W2/2, y + W2/2)
def vm2(x, ya, yb): m2(x - W2/2, min(ya,yb) - W2/2, x + W2/2, max(ya,yb) + W2/2)
VIA12 = pc('via_stack', {'b_layer': 'Metal1', 't_layer': 'Metal2', 'vn_columns': 1, 'vn_rows': 1})
PCON  = pc('via_stack', {'b_layer': 'GatPoly', 't_layer': 'Metal1', 'vn_columns': 1, 'vn_rows': 1})
STK5  = pc('via_stack', {'b_layer': 'Metal2', 't_layer': 'Metal5', 'vn_columns': 1, 'vn_rows': 1})
STKT  = pc('via_stack', {'b_layer': 'Metal2', 't_layer': 'TopMetal1', 'vn_columns': 1, 'vn_rows': 1})
def via(c, x, y): top.insert(pya.DCellInstArray(c.cell_index(), pya.DTrans(pya.DVector(g(x), g(y)))))
TM1, M5L = L(126), L(67)
def stk_pads(x, y):                                           # Mn.d: área mínima 0,144 µm² en M3/M4 de las pilas
    for ln in (30, 50): box(L(ln), g(x - 0.2), g(y - 0.2), g(x + 0.2), g(y + 0.2))
# --- coordenadas de terminales
OX = x0 + 30.235
def rpad(k, side):                       # centro del pad M1 del tramo k (side 'R' derecha, 'L' izquierda)
    oy = y0 + 0.2 + k * RP
    return ((OX + 0.28) if side == 'R' else (OX - 29.905)), oy + 0.25
cD1, cS, cD3 = xr + 0.15, xr + 4.53, xr + 8.91            # columnas M1/M3
yA0, yA1 = yr1, yr1 + 2.0                                   # Activ de M1/M3
cPS, cPD = ax + 0.15, ax + 4.53                             # columnas de M2 (S = VDD, D = VBP)
ringL, ringR, ringT = rx0 + T/2, rx1 - T/2, ry1 - T/2       # ejes del anillo ntap
pB, pT, pL, pR = 0.5 + T/2, Y1 - T/2, 0.5 + T/2, X1 - T/2   # ejes del anillo ptap
yMIM = yc                                                   # borde inferior de los MIM
ych = Y1 + 0.55                                             # pista de Metal2 del canal
ystk = yMIM - 1.25                                          # centro de las pilas a TopMetal1
XE = None                                                   # borde derecho del bloque (se fija al final)
# ---------------- VSS
vm1(cS, pB, yA0 + 0.3)                                       # fuente común de M1/M3 al anillo
for xd in (xr - DG - DP / 2, xq1 + DG + DP / 2):             # dummies de poly
    via(PCON, xd, yr1 - 0.18 + 0.15 + 0.05); vm1(xd, pB, yr1 + 0.1)
for k in (0, 9):                                             # dummies de R1: los dos terminales a VSS
    xl, yy = rpad(k, 'L'); hm1(pL, xl + 0.1, yy)
    xrr, _ = rpad(k, 'R'); vm1(xrr, pB if k == 0 else yy, yy if k == 0 else pT)
xs1 = xc1 + 5.0                                              # C1 placa inferior (Metal5) -> VSS
box(M5L, g(xs1 - 0.3), g(ych + 0.35), g(xs1 + 0.3), g(yMIM - 0.5)); via(STK5, xs1, ych + 0.6); stk_pads(xs1, ych + 0.6)
vm2(xs1, pT, ych + 0.7); via(VIA12, xs1, pT)
# ---------------- VDD
hm1(ringL, cPS, ay + 2.0)                                    # fuente de M2 al anillo ntap
xp8, yp8 = rpad(8, 'R'); hm1(xp8 - 0.1, ringL, yp8)          # R1.8 -> VDD (anillo ntap)
xvt = rx0 + 1.6                                              # C2 placa superior (TopMetal1) -> VDD
via(STKT, xvt, ystk); stk_pads(xvt, ystk); box(TM1, g(xvt - 0.82), g(ystk - 0.82), g(xvt + 0.82), g(yMIM + 1.2))
vm2(xvt, ringT, ystk); via(VIA12, xvt, ringT)
yvdd = ay + 3.0; via(VIA12, ringR, yvdd)                     # salida VDD por la derecha
# ---------------- VBN
box(POLY, g(xr + 0.34), g(yA1 + 0.17), g(xr + 8.72), g(yA1 + 0.50))   # barra que une las compuertas de M1 y M3
via(PCON, cS, yA1 + 0.62)                                    # contacto a poly centrado (simétrico)
hm1(cD1, cS, yA1 + 0.62); vm1(cD1, yA1 - 0.2, yA1 + 0.72)    # diodo: compuerta -> drenador de M1
xp1, yp1 = rpad(1, 'R'); hm1(xp1 - 0.1, cD1, yp1)            # R1.1 -> drenador de M1
for k in range(1, 8):                                        # serpentina de R1: extremos alternados
    side = 'L' if k % 2 else 'R'
    xa_, ya_ = rpad(k, side); _, yb_ = rpad(k + 1, side); vm1(xa_, ya_, yb_)
xvn = xR1 + 1.0                                              # sube por el hueco entre R1 y el dummy de poly
via(VIA12, xvn, yp1); vm2(xvn, yp1, ych)
xs2 = xc1 + 20.0; hm2(xs2, xvn, ych)                         # canal hasta debajo de C1
via(STKT, xs2, ystk); stk_pads(xs2, ystk); box(TM1, g(xs2 - 0.82), g(ystk - 0.82), g(xs2 + 0.82), g(yMIM + 1.2))
vm2(xs2, ych, ystk)
via(VIA12, cD1, yA0 + 0.3); yvbn = pB + 0.85; vm2(cD1, yvbn, yA0 + 0.3)   # salida VBN por abajo de los MOS
# ---------------- VBP
via(VIA12, cD3, yA0 + 1.0); yv = ry0 - 0.55                  # drenador de M3
vm2(cD3, yA0 + 1.0, yv)
xt = ax + 4.68 + 0.75                                        # tronco dentro del anillo ntap, fuera del canal de M2
hm2(xt, cD3, yv); vm2(xt, yv, ych + 0.6)
via(VIA12, cPD, ay + 2.0); hm2(cPD, xt, ay + 2.0)            # drenador de M2
box(POLY, g(ax + 3.85), g(ay + 4.17), g(ax + 4.34), g(ay + 4.75)); via(PCON, ax + 4.0, ay + 4.6)
hm1(ax + 4.0, cPD, ay + 4.6); vm1(cPD, ay + 3.8, ay + 4.7)   # diodo: compuerta -> drenador de M2
box(M5L, g(xt - 0.3), g(ych + 0.35), g(xt + 0.3), g(yMIM - 0.5)); via(STK5, xt, ych + 0.6); stk_pads(xt, ych + 0.6)   # C2 placa inferior -> VBP
yvbp = yv

bb = top.dbbox(); XE = g(bb.right + 0.5)
hm2(cD1, XE, yvbn); hm2(cD3, XE, yvbp); hm2(ringR, XE, yvdd)       # salidas en Metal2 por la derecha
PIN2, TXT2, PIN1, TXT1 = L(10, 2), L(10, 25), L(8, 2), L(8, 25)
for name, yy in (('VBN', yvbn), ('VBP', yvbp), ('VDD', yvdd)):
    box(PIN2, XE - 0.6, g(yy - 0.1), XE, g(yy + 0.1)); top.shapes(TXT2).insert(pya.DText(name, pya.DTrans(pya.DVector(XE - 0.3, yy))))
box(PIN1, 0.5, 4.0, 0.8, 4.6); top.shapes(TXT1).insert(pya.DText('VSS', pya.DTrans(pya.DVector(0.65, 4.3))))
bb = top.dbbox()
box(BND, g(min(0, bb.left)), 0, XE, g(bb.top + 0.5))
ly.write(sys.argv[1])
print('bbox', top.dbbox(), 'area', round(top.dbbox().width() * top.dbbox().height(), 1), 'X1,Y1', X1, Y1)
