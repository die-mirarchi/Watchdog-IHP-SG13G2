# Layout ruteado de wd_oscillater. Uso (desde la raíz del repo): python3 verification/layout/wd_oscillater_build.py <salida.gds> [repo]
# Bloques cerrados como celdas de librería (WD_bias, WD_comp_sup, WD_comp_inf, y WD_schmitt dentro de los comparadores);
# celdas lógicas como celdas de la librería sg13g2_stdcell; divisor, RT, CT, C1 y C3 como PCells de SG13_dev.
# Ruteo con dirección preferida por capa: Metal1 horizontal, Metal2 vertical, Metal3 horizontal, TopMetal1 vertical
# (Metal5 solo como placa inferior de los MIM). Ancho 0,20 µm (corrientes de µA).
# Floorplan:
#  - Columna 1: bias abajo; divisor R1–R3 encima (32 tramos rhigh 1/45 µm, D (A B C C B A)×5 D, anillo ptap).
#    Uniones del divisor en Metal3 (3 pistas arriba y 3 abajo, dentro del anillo); nada pasa sobre los tramos.
#  - Canal izquierdo (Metal2 vertical): VDD, VH, VL, VBN, VBP, VC.
#  - Columna 2: fila lógica (nor2, nor2, buf_1, buf_4) con 5 pistas Metal3 encima; comp_inf, canal de VC, comp_sup; C3, C1.
#  - Canal derecho (Metal2 vertical): SET, RST, VDD, VC.
#  - Columna 3: CT = 4 × cmim 64×64 (2×2) con RT debajo (terminales a la izquierda: DRIVE abajo, VC arriba).
#  - Alimentación de 1 µm con vías dobles. VDD: tronco izquierdo (pin, bias, comp_inf, divisor) y bus M3 inferior al tronco
#    derecho (comp_sup); la lógica toma VDD por una rama propia junto al pin. VSS: banda Metal1 inferior de 1 µm (anillos del
#    bias y de CT, riel de la lógica, bajadas M2 de los demás anillos); pin VSS junto a la lógica. Pines en el borde inferior.
import sys, os
PDK = os.path.join(os.environ.get('PDK_ROOT', '/foss/pdks'), 'ihp-sg13g2')
P = PDK + '/libs.tech/klayout/python'
sys.path[:0] = [P, P + '/pycell4klayout-api/source/python']
import pya, sg13g2_pycell_lib
if not pya.Technology.has_technology('sg13g2'): pya.Technology.create_technology('sg13g2').dbu = 0.001
REPO = sys.argv[2] if len(sys.argv) > 2 else '.'
for name, rel in (('schmitt', 'schmitt/layout/schmitt.gds'), ('bias', 'bias/layout/bias.gds'),
                  ('comp_sup', 'comparator/layout/comp_sup.gds'), ('comp_inf', 'comparator/layout/comp_inf.gds')):
    lib = pya.Library(); lib.layout().read(os.path.join(REPO, 'design/blocks', rel)); lib.description = 'Watchdog: ' + name
    lib.register('WD_' + name)
if pya.Library.library_by_name('sg13g2_stdcell') is None:
    lib = pya.Library(); lib.layout().read(PDK + '/libs.ref/sg13g2_stdcell/gds/sg13g2_stdcell.gds'); lib.register('sg13g2_stdcell')
ly = pya.Layout(); ly.dbu = 0.001; ly.technology_name = 'sg13g2'
top = ly.create_cell('wd_oscillater')
L = lambda a, b=0: ly.layer(a, b)
BND, ACT, PSD, M1L, M2L, M3L, M5L, TM1 = L(189, 4), L(1), L(14), L(8), L(10), L(30), L(67), L(126)
g = lambda v: round(v / 0.005) * 0.005
def pc(name, p): return ly.create_cell(name, 'SG13_dev', p)
def put(cell, x, y, rot=0):
    top.insert(pya.DCellInstArray(cell.cell_index(), pya.DCplxTrans(1, rot, False, g(x), g(y))))
def box(layer, x0, y0, x1, y1): top.shapes(layer).insert(pya.DBox(g(min(x0, x1)), g(min(y0, y1)), g(max(x0, x1)), g(max(y0, y1))))
W = 0.20
WP = 1.0                                                         # VDD/VSS: troncos y bandas de 1 µm
def h1(xa, xb, y, w=W): box(M1L, min(xa, xb) - w/2, y - w/2, max(xa, xb) + w/2, y + w/2)
def v2(x, ya, yb, w=W): box(M2L, x - w/2, min(ya, yb) - w/2, x + w/2, max(ya, yb) + w/2)
def h3(xa, xb, y, w=W): box(M3L, min(xa, xb) - w/2, y - w/2, max(xa, xb) + w/2, y + w/2)
M4L = L(50)
def pad(layers, x, y, w, h):                                     # Mx.d: área mínima en pads intermedios de las pilas
    for ly_ in layers: box(ly_, x - w/2, y - h/2, x + w/2, y + h/2)
def vs(b, t, nc=1, nr=1):
    return pc('via_stack', {'b_layer': b, 't_layer': t, 'vn_columns': nc, 'vn_rows': nr})
V12, V23, V13, V3T, V15 = vs('Metal1', 'Metal2'), vs('Metal2', 'Metal3'), vs('Metal1', 'Metal3'), vs('Metal3', 'TopMetal1'), vs('Metal1', 'Metal5')
# alimentación: vías dobles (H = dos columnas, sobre tramos horizontales; V = dos filas, sobre tramos verticales)
V12H, V12V, V23H, V23V, V15H = vs('Metal1', 'Metal2', 2, 1), vs('Metal1', 'Metal2', 1, 2), vs('Metal2', 'Metal3', 2, 1), vs('Metal2', 'Metal3', 1, 2), vs('Metal1', 'Metal5', 2, 1)
T, GAP = 0.30, 0.60
_vs = {}
def vstack(nc, nr):
    k = (nc, nr)
    if k not in _vs: _vs[k] = pc('via_stack', {'b_layer': 'Activ', 't_layer': 'Metal1', 'vn_columns': nc, 'vn_rows': nr})
    return _vs[k]
def ring(x0, y0, x1, y1):                                     # anillo ptap (Activ + pSD + M1 + contactos)
    sides = [(x0, y0, x1, y0 + T), (x0, y1 - T, x1, y1), (x0, y0, x0 + T, y1), (x1 - T, y0, x1, y1)]
    for (a, b, c, d) in sides:
        box(ACT, a, b, c, d); box(M1L, a, b, c, d); box(PSD, a - 0.03, b - 0.03, c + 0.03, d + 0.03)
    for horiz, (a, b, c, d) in zip((1, 1, 0, 0), sides):
        n = int(((c - a if horiz else d - b) - 1.2 + 0.18) // 0.34)
        top.insert(pya.DCellInstArray((vstack(n, 1) if horiz else vstack(1, n)).cell_index(),
                                      pya.DTrans(pya.DVector(g((a + c) / 2), g((b + d) / 2)))))
# ---------------- celdas
BIAS = ly.create_cell('bias', 'WD_bias'); CSUP = ly.create_cell('comp_sup', 'WD_comp_sup'); CINF = ly.create_cell('comp_inf', 'WD_comp_inf')
NOR2, BUF1, BUF4, FILL1, ANT = [ly.create_cell(n, 'sg13g2_stdcell') for n in ('sg13g2_nor2_1', 'sg13g2_buf_1', 'sg13g2_buf_4', 'sg13g2_fill_1', 'sg13g2_antennanp')]
RU = pc('rhigh', {'Calculate': 'R', 'w': '1u', 'l': '45u', 'b': 0})
RT = pc('rppd', {'Calculate': 'R', 'w': '1u', 'l': '104.7u', 'b': 99})
C64 = pc('cmim', {'Calculate': 'C', 'w': '64u', 'l': '64u'})
C20 = pc('cmim', {'Calculate': 'C', 'w': '20u', 'l': '20u'})
WDC, LDC = 93.6, 30.6                                           # C5: desacople VDD–VSS arriba a la izquierda
CDC = pc('cmim', {'Calculate': 'C', 'w': f'{WDC}u', 'l': f'{LDC}u'})
M = 0.5
YS = 1.15                                                        # eje de la banda VSS (M1) y del riel VSS de la fila lógica
# ================= columna 1: bias
put(BIAS, M, M)                                                  # pines (abs): VBN (57,4; 2,0), VBP (6,34), VDD (11,67)
xbp = M + 56.9 - 0.3                                             # punto de vía sobre los pines del bias
# ================= columnas y canales
t0 = 61.12                                                       # canal izquierdo: VDD (1 µm), VH, VL, VBN, VBP, VC
t1, t2, t3, t4, t5 = [62.12 + 0.7 * k for k in range(5)]
x2 = t5 + 0.70                                                   # borde izquierdo de comparadores / fila lógica
yinf0 = 9.0; ysup0 = yinf0 + 22.88 + 3.0                         # comp_inf, canal de VC (3 µm), comp_sup
r0, r1 = x2 + 27.64, x2 + 28.34                                  # canal derecho: SET, RST, VDD (1 µm), VC
r2, r3 = r1 + 0.95, r1 + 1.90
yCHG, yNCHG, ySET, yRST, yDRV = 5.9, 6.6, 7.3, 8.0, 8.7          # pistas M3 sobre la fila lógica
# ================= divisor
yVL, yVH, yVDDd = ysup0 + 12.78 - 0.70, ysup0 + 12.78, ysup0 + 12.78 + 0.70   # pistas M3 del canal bias–divisor
PR, NSTR = 1.82, 32
rdx0, rdy0 = M, g(yVDDd + 0.64)
sx0 = rdx0 + T + GAP + 0.2
sy0 = g(rdy0 + 3.18)
rdx1 = g(sx0 + (NSTR - 1) * PR + 1.2 + GAP + T); rdy1 = g(sy0 + 48.13)
ring(rdx0, rdy0, rdx1, rdy1)
for i in range(NSTR): put(RU, sx0 + i * PR, sy0)
cx = lambda i: sx0 + i * PR + 0.5                                # centro del tramo i
ypb, ypt = sy0 - 0.28, sy0 + 45.28                               # centros de los terminales inferior / superior
trk_b = [ypb - 0.65 - 0.7 * k for k in range(3)]
trk_t = [ypt + 0.65 + 0.7 * k for k in range(3)]
seq = ['D'] + ['A', 'B', 'C', 'C', 'B', 'A'] * 5 + ['D']
pos = {n: [i for i, s in enumerate(seq) if s == n] for n in 'ABC'}
def link(i, j, ypad, ytrk):
    for k in (i, j): put(V12, cx(k), ypad); v2(cx(k), ypad, ytrk); put(V23, cx(k), ytrk)
    h3(cx(i), cx(j), ytrk)
for n, tk in (('A', 2), ('B', 1), ('C', 0)):                     # serie: uniones alternadas arriba / abajo
    p = pos[n]
    for k in range(len(p) - 1):
        if k % 2 == 0: link(p[k], p[k + 1], ypt, trk_t[tk])
        else:          link(p[k], p[k + 1], ypb, trk_b[tk])
# extremos (todos abajo): A 1 = VDD, A 30 + B 29 = VH, B 2 + C 3 = VL, C 28 = VSS; dummies 0 y 31 a VSS
h1(cx(2), cx(3), ypb); h1(cx(29), cx(30), ypb)
for i, yy in ((2, yVL), (30, yVH)):
    put(V12, cx(i), ypb); v2(cx(i), ypb, yy); put(V23, cx(i), yy)
put(V12H, cx(1), ypb); v2(cx(1), ypb, yVDDd, 0.6); put(V23H, cx(1), yVDDd)
rb, rt_ = rdy0 + T / 2, rdy1 - T / 2
for i, ends in ((28, ('b',)), (0, ('b', 't')), (31, ('b', 't'))):
    for e in ends:
        yp, yr = (ypb, rb) if e == 'b' else (ypt, rt_)
        put(V12, cx(i), yp); v2(cx(i), yp, yr); put(V12, cx(i), yr)
h3(cx(1), t0, yVDDd, 0.6); put(V23V, t0, yVDDd)                  # VDD del divisor al tronco VDD
h3(cx(2), t2, yVL); put(V23, t2, yVL)                            # VL al tronco VL
h3(cx(30), x2 + 0.25, yVH); put(V23, x2 + 0.25, yVH); put(V23, t1, yVH)   # VH directo a VN de comp_sup (misma altura)
put(V12H, 1.15, rb); v2(1.15, rb, 8.0, 0.4); put(V12V, 1.15, 8.0)   # anillo del divisor al anillo del bias
# ================= columna 2: fila lógica
xr = x2 + 2.0; yr0 = YS
# un fill_1 (0,48 µm) tras cada nor2: deja la columna libre por donde sale B (B e Y comparten columna en nor2_1)
# sg13g2_antennanp al final de la fila: diodo de antena de VC (ver más abajo)
cells = [(NOR2, 0.0), (FILL1, 1.92), (NOR2, 2.40), (FILL1, 4.32), (BUF1, 4.80), (BUF4, 6.72), (ANT, 10.56)]
for c, dx in cells: put(c, xr + dx, yr0)
pA4, pB4, pY4 = (xr + 0.515, yr0 + 1.685), (xr + 1.41, yr0 + 1.685), (xr + 1.41, yr0 + 2.90)
pA5, pB5, pY5 = (xr + 2.40 + 0.515, yr0 + 1.685), (xr + 2.40 + 1.41, yr0 + 1.685), (xr + 2.40 + 1.41, yr0 + 2.90)
pA6, pX6 = (xr + 4.80 + 0.48, yr0 + 2.095), (xr + 4.80 + 1.45, yr0 + 2.60)
pX7, pA7 = (xr + 6.72 + 0.66, yr0 + 1.68), (xr + 6.72 + 2.925, yr0 + 1.68)
def up(p, ytrk):                                                 # pin M1 -> M2 vertical -> pista M3
    put(V12, *p); v2(p[0], p[1], ytrk); put(V23, p[0], ytrk)
up(pA4, ySET); up(pY4, yNCHG); up(pA5, yRST); up(pY5, yCHG); up(pA6, yCHG); up(pX6, yDRV); up(pA7, yCHG)
cB4, cB5 = xr + 2.16, xr + 4.545                                   # B y Y comparten columna: B sale en M3 a una columna libre
put(V13, *pB4); pad((M2L,), *pB4, 0.30, 0.50); h3(pB4[0], cB4, pB4[1]); put(V23, cB4, pB4[1]); v2(cB4, pB4[1], yCHG); put(V23, cB4, yCHG)
put(V13, *pB5); pad((M2L,), *pB5, 0.30, 0.50); h3(pB5[0], cB5, pB5[1]); put(V23, cB5, pB5[1]); v2(cB5, pB5[1], yNCHG); put(V23, cB5, yNCHG)
h3(cB4, pA7[0], yCHG); h3(pY4[0], cB5, yNCHG)
put(V12, *pX7); v2(pX7[0], pX7[1], 0.1)                          # CLK al borde inferior
# ================= comparadores
put(CINF, x2, yinf0); put(CSUP, x2, ysup0)
xpl, xpr_i, xpr_s = x2 + 0.25, x2 + 25.74 - 0.25, x2 + 27.04 - 0.25
def pin_left(y, trunk):
    put(V23, xpl, y); h3(trunk, xpl, y); put(V23, trunk, y)
pin_left(yinf0 + 2.78, t4); pin_left(yinf0 + 8.78, t2); pin_left(yinf0 + 15.02, t5)
put(V23H, xpl, yinf0 + 5.40); h3(t0, xpl, yinf0 + 5.40, 0.6); put(V23V, t0, yinf0 + 5.40)   # VDD de comp_inf
pin_left(ysup0 + 4.40, t3); pin_left(ysup0 + 6.54, t5)
for y, tr in ((M + 1.5, t3), (M + 5.84, t4)):                    # bias -> troncos
    put(V23, xbp, y); h3(xbp, tr, y); put(V23, tr, y)
put(V23H, xbp, M + 11.17); h3(xbp, t0, M + 11.17, 0.6); put(V23V, t0, M + 11.17)   # VDD del bias
yVDDr = yr0 + 3.78
v2(t0, WP / 2, yVDDd, WP)                                           # VDD: pin inferior, bias, comp_inf, riel, divisor
v2(t3, M + 1.5, ysup0 + 4.40); v2(t4, M + 5.84, yinf0 + 2.78)    # VBN, VBP
v2(t5, yinf0 + 15.02, ysup0 + 6.54)                              # VC local
yVC = yinf0 + 22.88 + 1.5; put(V23, t5, yVC); h3(t5, r3, yVC); put(V23, r3, yVC)   # VC por el canal entre comparadores
# diodo de antena en VC (Ant.b: las placas de CT en TopMetal1 superan 200 × el área de compuerta de los pares de entrada):
# sg13g2_antennanp (n+/psub a VSS y p+/nwell a VDD, ambos en inverso con VC = 0,4–0,8 V) al final de la fila lógica;
# A sube en M2, va en M3 hasta el tronco VC del canal derecho (r3) y r3 se prolonga hacia abajo
yVCa = 6.6; pAa = (xr + 10.56 + 0.68, yr0 + 2.38)
up(pAa, yVCa); h3(pAa[0], r3, yVCa); put(V23, r3, yVCa); v2(r3, yVCa, yVC)
box(M1L, t0, yVDDr - 0.30, xr + 0.2, yVDDr + 0.30); put(V12V, t0, yVDDr)   # riel VDD de la lógica: rama propia hasta el tronco, junto al pin
yBUS = 0.45; h3(t0, r2, yBUS, 0.6); put(V23H, t0, yBUS); put(V23H, r2, yBUS)   # VDD analógico del lado derecho (comp_sup), sin pasar por el riel de la lógica
for y, tr, yt, xp in ((yinf0 + 10.02, r0, ySET, xpr_i), (ysup0 + 2.24, r1, yRST, xpr_s)):   # SET y RST
    put(V23, xp, y); h3(xp, tr, y); put(V23, tr, y); v2(tr, y, yt); put(V23, tr, yt)
h3(pA4[0], r0, ySET); h3(pA5[0], r1, yRST)
put(V23H, xpr_s, ysup0 + 16.64); h3(xpr_s, r2, ysup0 + 16.64, 0.6); put(V23V, r2, ysup0 + 16.64); v2(r2, yBUS + 0.05, ysup0 + 16.64, WP)
xv = x2 + 1.0                                                    # VSS: comp_sup -> comp_inf -> banda
put(V12H, xv, ysup0 + 0.65); v2(xv, ysup0 + 0.65, yinf0 + 22.23, 0.6); put(V12H, xv, yinf0 + 22.23)
put(V12H, xv, yinf0 + 0.65); v2(xv, yinf0 + 0.65, YS, 0.6); put(V12H, xv, YS)
# ================= C3 (VL) y C1 (VH) sobre comp_sup
ytop_s = ysup0 + 21.04
yst3 = ytop_s + 1.40; yc3 = yst3 + 1.68
yst1 = yc3 + 20.6 + 1.40; yc1 = yst1 + 1.68
xcm = x2 + 0.6
for ycap, yst, tr in ((yc3, yst3, t2), (yc1, yst1, t1)):
    put(C20, xcm, ycap)
    put(V3T, xcm + 3.0, yst); pad((M4L,), xcm + 3.0, yst, 0.40, 0.40); box(TM1, xcm + 3.0 - 0.82, yst - 0.82, xcm + 3.0 + 0.82, ycap + 1.2)
    h3(tr, xcm + 3.0, yst); put(V23, tr, yst)
v2(t2, yinf0 + 8.78, yst3); v2(t1, yVH, yst1)
box(M5L, xcm + 14.0, ytop_s - 0.92, xcm + 17.0, yc3); box(M5L, xcm + 14.0, yc3 + 20.0, xcm + 17.0, yc1)
put(V15H, xcm + 15.5, ysup0 + 20.39); pad((M2L, M3L, M4L), xcm + 15.5, ysup0 + 20.39, 0.70, 0.30)
# ================= C5: desacople VDD–VSS en la zona libre sobre el divisor
# placa inferior (M5) a VSS: franja M5 hasta el lado superior del anillo ptap del divisor, con pilas M1→M5
# placa superior (TopMetal1) a VDD: el tronco VDD (t0) sube hasta una toma M3→TopMetal1 bajo la esquina inferior derecha
xdc, ydc = M + 0.6, 104.2
put(CDC, xdc, ydc)
yrg = rdy1 - T / 2                                                # eje del lado superior del anillo del divisor
box(M5L, 5.0, yrg - 0.15, 55.0, ydc - 0.6 + 0.1)
for k in range(6): put(V15H, 7.0 + k * 9.2, yrg); pad((M2L, M3L, M4L), 7.0 + k * 9.2, yrg, 0.70, 0.30)
# M5.f: la placa M5 de C1 (borde yc1 + 20,6) queda a 0,32 µm de la de C5 y harían falta 0,60; las dos son VSS y se unen
box(M5L, xcm - 0.6, yc1 + 20.6 - 0.28, xcm + 20.6, ydc - 0.6 + 0.3)
ytdc = ydc - 1.68
v2(t0, yVDDd, ytdc, WP); put(V23V, t0, ytdc); put(V3T, t0, ytdc); pad((M4L,), t0, ytdc, 0.40, 0.40)
box(TM1, t0 - 0.82, ytdc - 0.82, t0 + 0.82, ydc + 1.2)
# ================= columna 3: CT 2×2 con RT debajo
cx0, cy0 = g(r3 + 0.76), YS - T / 2
mx0, my0 = cx0 + T + GAP + 0.6, cy0 + T + GAP + 0.6
PM = 64.0 + 1.2
for i in range(2):
    for j in range(2): put(C64, mx0 + i * PM, my0 + j * PM)
m5x1, m5y1 = mx0 + PM + 64.6, my0 + PM + 64.6
cx1, cy1 = g(m5x1 + GAP + T), g(m5y1 + GAP + T)
ring(cx0, cy0, cx1, cy1)
xo = g(mx0 - 0.6 + 2.71); yo = g(yDRV + 117.32)                  # RT girado 270°: pad inferior a la altura de DRIVE
put(RT, xo, yo, 270)
xrt = xo - 0.33; yrt_b, yrt_t = yo - 117.32, yo - 0.50
put(V13, xrt, yrt_b); pad((M2L,), xrt, yrt_b, 0.30, 0.50); h3(pX6[0], xrt, yDRV)                      # DRIVE
put(V13, xrt, yrt_t); pad((M2L,), xrt, yrt_t, 0.30, 0.50); h3(r3, xrt, yrt_t); put(V23, r3, yrt_t)    # VC desde RT
ystk = cy1 + 1.40
for i in range(2):
    xm = mx0 + i * PM
    box(TM1, xm + 20.0, my0 + 63.5 - 0.2, xm + 44.0, my0 + PM + 0.5 + 0.2)          # puente TM1 entre filas
    xs = xm + 32.0
    put(V3T, xs, ystk); pad((M4L,), xs, ystk, 0.40, 0.40); box(TM1, xs - 0.82, my0 + PM + 63.0, xs + 0.82, ystk)      # toma de placa superior
h3(r3, mx0 + PM + 32.0, ystk); put(V23, r3, ystk); v2(r3, yVC, ystk)
box(M5L, mx0 + 10, cy0, mx0 + PM + 54, my0 - 0.6 + 0.1)          # placa inferior de CT al anillo
for k in range(6): put(V15H, mx0 + 12 + k * 18.0, cy0 + T / 2); pad((M2L, M3L, M4L), mx0 + 12 + k * 18.0, cy0 + T / 2, 0.70, 0.30)
# ================= banda VSS (M1) y pines
xrowe = xr + 10.56 + 1.44
box(M1L, M, YS - WP / 2, xr, YS + WP / 2); box(M1L, xrowe, YS - WP / 2, cx0 + T, YS + WP / 2)   # banda VSS de 1 µm (bajo la fila lógica la continúa su riel)
X1, Y1 = g(cx1 + M), g(ystk + 0.82 + M)
PIN1, TXT1, PIN2, TXT2 = L(8, 2), L(8, 25), L(10, 2), L(10, 25)
def pin(layer, tl, name, x0, y0, x1, y1):
    box(layer, x0, y0, x1, y1); top.shapes(tl).insert(pya.DText(name, pya.DTrans(pya.DVector(g((x0 + x1) / 2), g((y0 + y1) / 2)))))
pin(PIN1, TXT1, 'VSS', t2 - 0.5, YS - WP / 2, t2 + 0.5, YS + WP / 2)   # pin junto a la fila lógica: su retorno no recorre el anillo del bias
pin(PIN2, TXT2, 'VDD', t0 - WP / 2, 0.0, t0 + WP / 2, 0.4)
pin(PIN2, TXT2, 'CLK', pX7[0] - 0.1, 0.0, pX7[0] + 0.1, 0.4)
box(BND, 0, 0, X1, Y1)
ly.write(sys.argv[1])
print('bbox', top.dbbox(), 'area', round(X1 * Y1), 'µm²')
