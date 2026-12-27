# Layout completo de wd_clkmon (03/12): ubicación con anillos, ruteo en M1–M3 (M1 H, M2 V, M3 H; por encima solo pilas de
# vías a las placas de CA/CB), pines (CLK, CLK_LOST, VDD, VSS) y prBoundary, a partir del arreglo propuesto por Diego:
#  - abajo CA | CB a tope (Metal5 a 0,66 µm) con RB rotada 180° debajo (terminales arriba, del lado del espejo);
#  - arriba a la izquierda MP1[9:0] | MP2[9:0] (paso 0,92 µm) en un NWell común con anillo ntap y pSD continuo;
#    [0] abajo (salida) y [9] arriba (VDD): A y B salen juntas en el centro inferior del espejo;
#  - lógica en dos filas verticales espalda con espalda (riel VDD compartido): xsb (+ MP0 debajo, con su ntap) a la
#    izquierda y xsa, xi2, xn, xi1 a la derecha; MN1/MN2 (hv) en una columna a la derecha;
#  - anillo ptap alrededor de todo. Las celdas estándar y el schmitt traen sus taps bajo los rieles.
# Uso (desde la raíz del repo): python3 verification/layout/wd_clkmon_place.py design/blocks/clkmon/layout/wd_clkmon.gds
#   o: klayout -b -r verification/layout/wd_clkmon_place.py -rd out=<gds> [-rd repo=<raíz>]   (PDK_ROOT: /foss/pdks)
import os, sys
PDK = os.path.join(os.environ.get('PDK_ROOT', '/foss/pdks'), 'ihp-sg13g2')
P = PDK + '/libs.tech/klayout/python'
sys.path[:0] = [P, P + '/pycell4klayout-api/source/python']
import pya, sg13g2_pycell_lib
if not pya.Technology.has_technology('sg13g2'): pya.Technology.create_technology('sg13g2').dbu = 0.001
if 'out' in globals():
    REPO = globals().get('repo', '.'); OUT = out
else:
    REPO = sys.argv[2] if len(sys.argv) > 2 else '.'
    OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, 'design/blocks/clkmon/layout/wd_clkmon.gds')
_sl = pya.Library(); _sl.layout().read(os.path.join(REPO, 'design/blocks/schmitt/layout/schmitt.gds'))
_sl.description = 'Watchdog: schmitt'; _sl.register('WD_schmitt')
if pya.Library.library_by_name('sg13g2_stdcell') is None:
    lib = pya.Library(); lib.layout().read(PDK + '/libs.ref/sg13g2_stdcell/gds/sg13g2_stdcell.gds'); lib.register('sg13g2_stdcell')
ly = pya.Layout(); ly.dbu = 0.001; ly.technology_name = 'sg13g2'
top = ly.create_cell('wd_clkmon')
L = lambda a, b=0: ly.layer(a, b)
ACT, PSD, M1L, NW = L(1), L(14), L(8), L(31)
g = lambda v: round(v / 0.005) * 0.005
def pc(name, p): return ly.create_cell(name, 'SG13_dev', p)
def put(cell, x, y, name, rot=0):
    i = top.insert(pya.DCellInstArray(cell.cell_index(), pya.DCplxTrans(1, rot, False, g(x), g(y))))
    i.set_property(1, name)
    return i
def box(layer, x0, y0, x1, y1): top.shapes(layer).insert(pya.DBox(g(min(x0, x1)), g(min(y0, y1)), g(max(x0, x1)), g(max(y0, y1))))
T = 0.30                                              # ancho de anillos y taps (Activ/M1), como en el resto del proyecto
_vs = {}
def vstack(nc, nr):
    k = (nc, nr)
    if k not in _vs: _vs[k] = pc('via_stack', {'b_layer': 'Activ', 't_layer': 'Metal1', 'vn_columns': nc, 'vn_rows': nr})
    return _vs[k]
def bar(x0, y0, x1, y1, ptype, horiz):
    box(ACT, x0, y0, x1, y1); box(M1L, x0, y0, x1, y1)
    if ptype: box(PSD, x0 - 0.03, y0 - 0.03, x1 + 0.03, y1 + 0.03)
    n = int(((x1 - x0 if horiz else y1 - y0) - 1.2 + 0.18) // 0.34)
    if n > 0:
        top.insert(pya.DCellInstArray((vstack(n, 1) if horiz else vstack(1, n)).cell_index(),
                                      pya.DTrans(pya.DVector(g((x0 + x1) / 2), g((y0 + y1) / 2)))))
def ring(x0, y0, x1, y1, ptype):
    bar(x0, y0, x1, y0 + T, ptype, True); bar(x0, y1 - T, x1, y1, ptype, True)
    bar(x0, y0, x0 + T, y1, ptype, False); bar(x1 - T, y0, x1, y1, ptype, False)
RB   = pc('rhigh', {'Calculate': 'R', 'w': '0.5u', 'l': '14.5u', 'b': 47})
CMIM = pc('cmim',  {'Calculate': 'C', 'w': '16u', 'l': '16u'})
MP0  = pc('pmos',  {'w': '3.0u', 'l': '2u'})
MPU  = pc('pmos',  {'w': '0.15u', 'l': '10u'})
MNH  = pc('nmosHV', {'w': '0.3u', 'l': '0.45u'})
INV, NAND = [ly.create_cell(n, 'sg13g2_stdcell') for n in ('sg13g2_inv_1', 'sg13g2_nand2_1')]
SCH = ly.create_cell('schmitt', 'WD_schmitt')
GR = 0.6                                              # anillo ptap → dispositivos
X1 = T + GR                                           # borde útil izquierdo / inferior
# ================= MIM + RB
M5GAP = 0.66
xca = X1 + 0.6; yca = X1 + 0.6
xcb = xca + 16.0 + 0.6 + M5GAP + 0.6
put(CMIM, xca, yca, 'CA'); put(CMIM, xcb, yca, 'CB')
m5L, m5B, m5R, m5T = xca - 0.6, yca - 0.6, xcb + 16.6, yca + 16.6
irb = put(RB, 0, 0, 'RB', 180)                        # RB rotada: terminales arriba; 1,1 µm desde el borde izquierdo de M5
b = irb.dbbox(); irb.transform(pya.DTrans(pya.DVector(g(m5L + 1.1 - b.left), g(m5B - b.bottom))))
# ================= espejo: NWell común + anillo ntap + pSD continuo
yU = m5T + 0.45                                       # canal sobre los MIM (terminales de RB)
P0 = 0.92                                             # paso de las unidades
nw0x, nw0y = X1, yU
ox = nw0x + 0.31 + T + 0.40 + 0.18                    # origen de las unidades: NW.e, anillo, 0,40 µm pSD–ntap, pSD
oy = nw0y + 0.31 + T + 0.40 + 0.225
GAPC = 0.94                                           # Activ–Activ entre columnas (como lo dejó Diego)
x2 = ox + 10.74 + GAPC
for k in range(10):                                   # [0] abajo (drenador = A/B, cerca de los MIM) … [9] arriba (fuente = VDD).
    put(MPU, ox, oy + k * P0, f'MP1[{k}]')            # Unidades iguales con la compuerta común: el orden en la cadena no cambia
    put(MPU, x2, oy + k * P0, f'MP2[{k}]')            # el circuito ni el LVS (nodos internos sin nombre).
box(PSD, ox - 0.18, oy - 0.225, x2 + 10.92, oy + 9 * P0 + 0.525)     # une los pSD de las unidades (pSD.b)
nw1x = x2 + 10.74 + 0.18 + 0.40 + T + 0.31
nw1y = oy + 9 * P0 + 0.525 + 0.40 + T + 0.31
box(NW, nw0x, nw0y, nw1x, nw1y)
ring(nw0x + 0.31, nw0y + 0.31, nw1x - 0.31, nw1y - 0.31, False)
# ================= lógica: dos filas verticales con el riel VDD compartido
Lo = nw1x + 1.00 + 0.22                               # origen de la fila izquierda (rot 270): riel VSS a la izquierda
Ro = Lo + 7.56                                        # fila derecha (rot 90): mismo riel VDD en x = Lo + 3,78
ytop = nw1y - 0.24 - (nw1y - nw0y - 9.6 - 0.48) / 2   # filas centradas en la altura del espejo
y = ytop - 9.6
for cell, nm, wc in ((SCH, 'xsa', 4.80), (INV, 'xi2', 1.44), (NAND, 'xn', 1.92), (INV, 'xi1', 1.44)):
    put(cell, Ro, y, nm, 90); y += wc
put(SCH, Lo, ytop, 'xsb', 270)
# MP0 debajo de xsb, en su NWell con ntap propio debajo
xm0 = Lo + 2.77 - 2.99                                # NWell de MP0 a 0,62 µm del NWell de xsa (misma red, VDD)
ym0 = ytop - 4.80 - 0.24 - 0.70 - 3.31
put(MP0, xm0, ym0, 'MP0')
bar(xm0, ym0 - 1.00, xm0 + 2.68, ym0 - 0.70, False, True)
box(NW, xm0 - 0.31, ym0 - 1.31, xm0 + 2.99, ym0 + 3.31)
# Un solo pozo para MP0, xsb y xsa (los tres a VDD): sin ranuras entre pozos ni escalones junto a los taps (NW.d)
nwr = Ro - 3.78 - 0.24                                # borde interior del NWell de xsa
box(NW, Lo + 1.75, ym0 + 3.31, nwr, ytop - 4.80 - 0.24)
box(NW, xm0 + 2.99, ytop - 9.60 - 0.24, nwr, ytop - 4.80 - 0.24)
# ================= descargas hv a la derecha: MN1 abajo (junto a xsa: A, y a xi2: CLKP),
# MN2 arriba (junto a xi1: CLKN, y del lado de xsb: B); intercambiadas respecto del arreglo original
xh = Ro + 0.22 + 0.80 + 0.52                          # bbox rotado del nmosHV: −0,82…0,52 en x
put(MNH, xh, ytop - 9.00, 'MN1', 90)
put(MNH, xh, ytop - 1.80, 'MN2', 90)
# ================= anillo ptap exterior
bb = top.dbbox()
W = g(max(bb.right, m5R) + GR + T); H = g(max(bb.top, nw1y) + GR + T)
ring(0, 0, W, H, True)
# ================= ruteo del espejo MP1/MP2 entre sí (03/12) y pines del bloque
GP, M2L, M3L = L(5), L(10), L(30)
def vs(bl, tl): return pc('via_stack', {'b_layer': bl, 't_layer': tl, 'vn_columns': 1, 'vn_rows': 1})
def vs2(bl, tl, nc, nr): return pc('via_stack', {'b_layer': bl, 't_layer': tl, 'vn_columns': nc, 'vn_rows': nr})
V12, V13, V23 = vs('Metal1', 'Metal2'), vs('Metal1', 'Metal3'), vs('Metal2', 'Metal3')
VG3 = pc('via_stack', {'b_layer': 'GatPoly', 't_layer': 'Metal3', 'vn_columns': 2, 'vn_rows': 1})   # G: contacto doble
def pad2(x, y, d=0):                                  # M2 de 0,30 x 0,50 µm para una pila M1-M3 (M2.d); d: hacia arriba o abajo
    box(M2L, x - 0.15, y - 0.25 + d * 0.15, x + 0.15, y + 0.25 + d * 0.15)
def via(cell, x, y): top.insert(pya.DCellInstArray(cell.cell_index(), pya.DTrans(pya.DVector(g(x), g(y)))))
# Unidad 0,15/10 en (x0, y0): contactos S/D centrados en x0 + 0,15 y x0 + 10,59, y0 + 0,15 (M1 de 0,16 × 0,26);
# poly de x0 + 0,37 a x0 + 10,37 y de y0 − 0,105 a y0 + 0,405.
xL1, xR1, xL2, xR2 = ox + 0.15, ox + 10.59, x2 + 0.15, x2 + 10.59
yc = lambda k: oy + k * P0 + 0.15
WS = 0.20                                             # M1 de las uniones
def link(x, k): box(M1L, x - WS / 2, yc(k) - 0.13, x + WS / 2, yc(k + 1) + 0.13)
# Serpentinas (netlist: MPx[k].S = MPx[k+1].D): exteriores [0]-[1], [2]-[3] … [8]-[9]; interiores [1]-[2] … [7]-[8].
for k in range(0, 9, 2): link(xL1, k); link(xR2, k)
for k in range(1, 8, 2): link(xR1, k); link(xL2, k)
# VDD: fuentes de MP1[9] y MP2[9] (extremos interiores) unidas y tronco de 0,64 µm al anillo ntap superior
xa = (xR1 + xL2) / 2                                  # eje de simetría del espejo
y9 = yc(9); yrt = nw1y - 0.31                         # borde superior del anillo ntap
box(M1L, xR1 - WS / 2, y9 - 0.13, xL2 + WS / 2, y9 + 0.13)
box(M1L, xa - 0.32, y9 - 0.13, xa + 0.32, yrt)
# G: una espina de poly de 0,30 µm por columna (simétricas respecto del eje), contacto doble arriba de [9] y M3 común.
# Sin corriente DC: 213 Ω de espina × 0,23 pF de compuertas ≈ 25 ps, contra τ(G) ≈ 1 µs; ensancharla no cambia nada.
DXS = 1.65
ygc = oy + 9 * P0 + 0.405 + 0.15                      # pad de contacto apoyado sobre el poly de [9] (sin muesca: Gat.b)
for xs in (xa - DXS, xa + DXS):
    box(GP, xs - 0.15, oy - 0.105, xs + 0.15, ygc + 0.15)
    via(VG3, xs, ygc)                                             # 2 contactos + 2 vías: un contacto abierto no deja 10 compuertas flotando
    box(M1L, xs - 0.35, ygc - 0.15, xs + 0.35, ygc + 0.15)
    box(M2L, xs - 0.35, ygc - 0.20, xs + 0.35, ygc + 0.20)        # M2.d
XOUT = nw1x + 0.30                                    # fin de los tramos de salida (canal entre espejo y MP0/xsb)
box(M3L, xa - DXS - 0.35, ygc - 0.15, XOUT, ygc + 0.15)
# A = MP1[0].D (interior) y B = MP2[0].D (interior): bajan en M1, una vía cada una a M2 y a M3, y salen a la derecha
# en M3 paralelas (A abajo, B arriba). Mismas capas y vías en las dos ramas.
yv = oy - 0.255                                       # vías bajo la unidad [0] (M1 a 0,20 µm del anillo ntap)
yA = yv - 0.53
for x in (xR1, xL2):
    box(M1L, x - WS / 2, yv, x + WS / 2, yc(0) + 0.13)
    box(M1L, x - 0.15, yv - 0.17, x + 0.15, yv + 0.17)            # M1.d
via(V12, xR1, yv); via(V23, xR1, yA)
box(M2L, xR1 - 0.20, yA - 0.20, xR1 + 0.20, yv + 0.20)
via(V13, xL2, yv)
box(M2L, xL2 - 0.20, yv - 0.20, xL2 + 0.20, yv + 0.20)
box(M3L, xR1 - 0.15, yA - 0.15, XOUT, yA + 0.15)
box(M3L, xL2 - 0.15, yv - 0.15, XOUT, yv + 0.15)
# Bus VDD en M3 sobre el borde superior: anillo ntap del espejo → riel VDD de la lógica → pin
yb0, yb1 = yrt + 0.11 - 0.15, yrt + 0.46             # bus de 0,50 µm entre el anillo ntap y el anillo ptap
yvv = yrt + 0.11
box(M1L, xa - 0.35, yrt - T, xa + 0.35, nw1y)         # M1 del anillo extendido hasta el borde del NWell para las vías
box(M2L, xa - 0.35, yvv - 0.20, xa + 0.35, yvv + 0.20)
for dx in (-0.205, 0.205): via(V13, xa + dx, yvv)
xvr = Lo + 3.78                                       # riel VDD compartido de las dos filas lógicas
box(M1L, xvr - 0.22, ytop - 0.10, xvr + 0.22, yb1)   # riel VDD extendido sobre las celdas (terminan en ytop)
box(M1L, xvr - 0.32, ytop + 0.33, xvr + 0.32, yb1)    # ensanchado arriba de las celdas para dos vías
ybv = (yb0 + yb1) / 2
box(M2L, xvr - 0.35, ybv - 0.20, xvr + 0.35, ybv + 0.20)
for dx in (-0.205, 0.205): via(V13, xvr + dx, ybv)
box(M3L, xa - 0.35, yb0, xvr + 0.35, yb1)
# Pines (forma .pin dentro del dibujo + etiqueta .text, como en schmitt): borde superior
def pin(layer, name, x0, y0, x1, y1):
    box(ly.layer(layer, 0), x0, y0, x1, y1); box(ly.layer(layer, 2), x0, y0, x1, y1)
    t = pya.DText(name, pya.DTrans(pya.DVector(g((x0 + x1) / 2), g((y0 + y1) / 2)))); t.size = 0.2
    top.shapes(ly.layer(layer, 25)).insert(t)
def term(name, lab):                                  # caja de M1 del terminal 'lab' de la instancia 'name'
    inst = next(i for i in top.each_inst() if i.property(1) == name)
    c = inst.cell
    p = next(s.dtext.trans.disp for s in c.shapes(ly.layer(8, 25)).each() if s.is_text() and s.text_string == lab)
    b = next(s.dbbox() for s in c.shapes(ly.layer(8, 2)).each() if s.dbbox().contains(pya.DPoint(p.x, p.y)))
    return inst.dcplx_trans * b
bA = term('xi1', 'A'); xc = bA.center().x             # CLK: entrada de xi1, M2 vertical al borde
via(V12, xc, bA.center().y)
box(M2L, xc - 0.10, bA.center().y - 0.15, xc + 0.10, H); pin(10, 'CLK', xc - 0.10, H - T, xc + 0.10, H)
bY = term('xn', 'Y'); xy = bY.left + 0.28             # CLK_LOST: salida de xn, M2 vertical al borde
via(V12, xy, bY.center().y)
box(M2L, xy - 0.10, bY.center().y - 0.15, xy + 0.10, H); pin(10, 'CLK_LOST', xy - 0.10, H - T, xy + 0.10, H)
xvp = xvr - 1.20                                      # VDD: del bus (M3 horizontal) baja una vía y sube en M2 (vertical)
via(V23, xvp, ybv)
box(M2L, xvp - 0.20, ybv - 0.25, xvp + 0.20, H); pin(10, 'VDD', xvp - 0.20, H - T, xvp + 0.20, H)
pin(8, 'VSS', W - 2.00, H - T, W - 1.40, H)           # VSS: sobre el anillo ptap
# ================= ruteo del resto (03/12): solo M1–M3 (M1 H, M2 V, M3 H). Por encima de M3 solo las pilas de vías
# hacia las placas superiores de CA/CB (con su toma TM1) y las pilas M1→M5 de las placas inferiores.
CNT, M4L, TM1L = L(6), L(50), L(126)
def h1(xa, xb, y, w=WS): box(M1L, min(xa, xb), y - w / 2, max(xa, xb), y + w / 2)
def v2(x, ya, yb, w=WS): box(M2L, x - w / 2, min(ya, yb), x + w / 2, max(ya, yb))
def h3(xa, xb, y, w=WS): box(M3L, min(xa, xb), y - w / 2, max(xa, xb), y + w / 2)
V12H, V23H = vs2('Metal1', 'Metal2', 2, 1), vs2('Metal2', 'Metal3', 2, 1)
V15 = vs2('Metal1', 'Metal5', 1, 2)
V3T = vs2('Metal3', 'TopMetal1', 1, 1)
def inst(name): return next(i for i in top.each_inst() if i.property(1) == name)
def m1of(name):
    i = inst(name); r = pya.Region(i.cell.begin_shapes_rec(ly.layer(8, 0))).merged().transformed(i.cplx_trans)
    return sorted([p.bbox().to_dtype(ly.dbu) for p in r.each()], key=lambda b: (b.left, b.bottom))
def at(name, x, y): return inst(name).dcplx_trans * pya.DPoint(x, y)
def out_pad(name):                                    # schmitt OUT: M1 de 0,16 µm; pad de 0,30 µm en (2,39; 2,80) de la celda,
    c = at(name, 2.39, 2.80)                          # a ≥ 0,28 µm de todo M1 interno
    box(M1L, c.x - 0.15, c.y - 0.15, c.x + 0.15, c.y + 0.15); return c
def ctr(b): return b.center()
# --- terminales
pIA, pIB = ctr(term('xsa', 'IN')), ctr(term('xsb', 'IN'))
pSA, pSB = out_pad('xsa'), out_pad('xsb')
pA2, pY2 = ctr(term('xi2', 'A')), term('xi2', 'Y')
pnA, pnB, pY1 = ctr(term('xn', 'A')), ctr(term('xn', 'B')), term('xi1', 'Y')
mp0 = m1of('MP0'); xD0, xS0 = mp0[0].center().x, mp0[-1].center().x    # MP0: izquierda = D (G), derecha = S (VDD)
rbL, rbR = m1of('RB')[0], m1of('RB')[-1]              # RB: izquierda = VSS, derecha = G
def mn(name):                                         # nmosHV rot 90: terminal de abajo / arriba, poly de compuerta
    t = sorted(m1of(name), key=lambda b: b.bottom)
    g = pya.Region(inst(name).cell.begin_shapes_rec(ly.layer(5, 0))).merged().transformed(inst(name).cplx_trans).bbox().to_dtype(ly.dbu)
    return t[0], t[-1], g
mn1b, mn1t, mn1g = mn('MN1'); mn2b, mn2t, mn2g = mn('MN2')
def gate_contact(g):                                  # contacto de compuerta hv a la izquierda, dentro del ThickGateOx
    x, y = g.left - 0.17, g.center().y
    box(GP, x - 0.15, y - 0.15, g.left + 0.01, y + 0.15); box(CNT, x - 0.08, y - 0.08, x + 0.08, y + 0.08)
    box(M1L, x - 0.15, y - 0.17, x + 0.15, y + 0.17); return pya.DPoint(x, y)
def term_pad(b):                                      # terminal M1 de 0,16 µm de alto: pad para la vía
    box(M1L, b.left, b.center().y - 0.165, b.right, b.center().y + 0.165); return b.center()
# --- G: M3 (y = 28,62) → M2 x = 26,0 → MP0 (D y compuerta) → M3 y = 18,3 → M2 → RB derecho. Vías dobles (red de un solo camino)
xG, yG3 = XOUT, 18.30
via(V23H, xG, ygc); v2(xG, ygc, yG3)
yD0 = 21.30; h1(xG - 0.35, xD0 + 0.08, yD0, 0.30); via(V12H, xG, yD0)
xm, ym = mp0[0].left, mp0[0].top                       # compuerta de MP0: contacto doble sobre el borde superior del Activ
xc1, xc2, yc0 = xm0 + 0.49, xm0 + 0.83, ym + 0.22
box(GP, xm0 + 0.34, yc0 - 0.15, xc2 + 0.15, yc0 + 0.15)
for xc in (xc1, xc2): box(CNT, xc - 0.08, yc0 - 0.08, xc + 0.08, yc0 + 0.08)
box(M1L, xm, yc0 - 0.15, xc2 + 0.15, yc0 + 0.15); box(M1L, xm, ym - 0.05, xm + 0.16, yc0)   # compuerta = drenador
via(V23H, xG, yG3); h3(xG, rbR.center().x, yG3)
via(V23H, rbR.center().x, yG3); v2(rbR.center().x, yG3, rbR.center().y)
box(M1L, rbR.center().x - 0.35, rbR.bottom, rbR.center().x + 0.35, rbR.top + 0.04); via(V12H, rbR.center().x, rbR.center().y)
# --- MP0: S y barra ntap al riel VDD de la lógica
for yy in (mp0[-1].bottom + 0.40, mp0[-1].top - 0.40): h1(xS0 - 0.08, xvr, yy, 0.30)
box(M1L, mp0[-1].left, ym0 - 0.70, mp0[-1].left + 0.23, mp0[-1].bottom + 0.25)
# --- A: M3 y = 19,00 → CA (pila M3→TM1), xsa.IN (M2 x = 33,47) y MN1 (D = terminal de abajo)
xAi, xMN = pIA.x, mn1b.center().x
h3(xR1 - 0.15 - 0.70, xMN + 0.145, yA, 0.30)
via(V23, xAi, yA); v2(xAi, yA, pIA.y); via(V12, xAi, pIA.y)
pd = term_pad(mn1b); via(V23, xMN, yA); v2(xMN, yA, pd.y); via(V12, xMN, pd.y)
# --- B: M3 y = 19,53 → CB (pila M3→TM1), M2 x = xsb.IN hasta xsb.IN y MN2 (D = terminal de arriba, M3 y = 28,055)
xBi = pIB.x; pdB = term_pad(mn2t)
h3(XOUT, xBi + 0.145, yv, 0.30); via(V23, xBi, yv); v2(xBi, yv, pdB.y); via(V12, xBi, pIB.y)
via(V23, xBi, pdB.y); h3(xBi, xMN, pdB.y); via(V13, xMN, pdB.y); pad2(xMN, pdB.y, 1)
# --- placas superiores: pila M3→TM1 fuera del Metal5 (≥ 0,6 µm) y toma TM1 vertical hasta la placa
for xt, yt in ((12.00, yA + 0.05), (20.70, yv)):      # tomas TM1 dentro del borde de la placa (TM1.a)
    via(V3T, xt, yt); box(M4L, xt - 0.20, yt - 0.20, xt + 0.20, yt + 0.20)
    box(TM1L, xt - 0.82, m5T - 1.20, xt + 0.82, yt + 0.82)
# --- SA: xsa.OUT → M3 → M2 x = 32,20 → M3 → xn.A
xSA = 32.20
via(V13, pSA.x, pSA.y); pad2(pSA.x, pSA.y); h3(pSA.x, xSA, pSA.y); via(V23, xSA, pSA.y); v2(xSA, pSA.y, pnA.y)
via(V23, xSA, pnA.y); h3(xSA, pnA.x, pnA.y); via(V13, pnA.x, pnA.y); pad2(pnA.x, pnA.y)
# --- SB: xsb.OUT → M3 → M2 (x = 30,45) → M3 → xn.B
xSB = 30.45
via(V13, pSB.x, pSB.y); pad2(pSB.x, pSB.y); h3(pSB.x, xSB, pSB.y); via(V23, xSB, pSB.y); v2(xSB, pSB.y, pnB.y)
via(V23, xSB, pnB.y); h3(xSB, pnB.x, pnB.y); via(V13, pnB.x, pnB.y); pad2(pnB.x, pnB.y)
# --- CLKN: xi1.Y ↔ xi2.A ↔ compuerta de MN2 (M2 x = 33,55)
xCN = 33.55; g2 = gate_contact(mn2g)
via(V12, xCN, pY1.center().y); v2(xCN, pY1.center().y, pA2.y); via(V23, xCN, pA2.y)
h3(pA2.x, xCN, pA2.y); via(V13, pA2.x, pA2.y); pad2(pA2.x, pA2.y, -1)
via(V23, xCN, g2.y); h3(xCN, g2.x, g2.y); via(V13, g2.x, g2.y); pad2(g2.x, g2.y, -1)
# --- CLKP: xi2.Y → M3 → M2 → compuerta de MN1
xCP = 32.875; g1 = gate_contact(mn1g); yCP = pY2.center().y
via(V13, xCP, yCP); pad2(xCP, yCP, 1); h3(xCP, g1.x, yCP); via(V23, g1.x, yCP); v2(g1.x, yCP, g1.y); via(V12, g1.x, g1.y)
# --- VSS: fuentes de MN1/MN2 al anillo derecho; rieles VSS de las filas al anillo superior; placas inferiores y RB
for b in (mn1t, mn2b): box(M1L, b.left, b.center().y - 0.13, W - T, b.center().y + 0.13)
for xr in (Lo, Ro): box(M1L, xr - 0.22, ytop - 0.10, xr + 0.22, H - T)
for xs, ring_x in ((m5L + 0.30, T), (m5R - 0.30, W - T)):
    for yy in (3.0, 9.0, 15.0):
        via(V15, xs, yy); h1(ring_x, xs, yy, 0.30)
        for lay in (M2L, M3L, M4L): box(lay, xs - 0.15, yy - 0.35, xs + 0.15, yy + 0.35)
yRB = rbL.center().y
via(V15, m5L + 0.30, yRB); h1(T, rbL.right, yRB, 0.30)
for lay in (M2L, M3L, M4L): box(lay, m5L + 0.15, yRB - 0.35, m5L + 0.45, yRB + 0.35)
bnd = top.dbbox()                                     # prBoundary: contorno de la celda para ubicarla en el top (como el oscilador);
box(L(189, 4), bnd.left, bnd.bottom, bnd.right, bnd.top)   # abarca todo, incluido el pSD del anillo (0,03 µm afuera)
ly.write(OUT)
print('wd_clkmon: %d instancias, %.2f x %.2f um = %.0f um2 -> %s' % (top.child_instances(), W, H, W * H, OUT))
