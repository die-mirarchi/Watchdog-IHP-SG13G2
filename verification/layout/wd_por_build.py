# wd_por completo: ubicación debajo de C1 y ruteo ortogonal. Figuras, tabla de redes y decisiones: docs/Watchdog_SG13G2.md §7.7.
# Uso (raíz del repo): python3 verification/layout/wd_por_build.py design/blocks/por/layout/wd_por.gds
#   o: klayout -b -r verification/layout/wd_por_build.py -rd out=<salida.gds>   (PDK_ROOT: /foss/pdks; -rd ruteo=0: solo ubicación)
# PISA el GDS: no volver a correrlo después de editarlo a mano.
#
# Origen: esquina inferior izquierda de la placa inferior de C1 (Metal5, 65,2 × 65,2 µm, a VSS). Todo va debajo de ella,
# salvo la bajada de DELAY (TopMetal1 no puede atravesar ese Metal5): TM1 → TM2 → TM1 → M3.
#   fila de abajo   R4 (VDD–X) 30 × 22,5, un dummy por extremo; empieza y termina arriba
#   fila de arriba  R1 (VDD–VD) 10 × 32, R2 (VD–VSS) 11 × 35, un dummy por extremo; R1 empieza y termina abajo
#   canal central   entre las dos filas: VDD, VD y X en Metal3
#   derecha         x1 (schmitt, espejado), x3 (buf_1), x2 (and2_1) y M3 en un solo pozo; M1 debajo y R3 (VOKB–DELAY) 2 × 32,5 encima
#   borde           anillo ptap de 0,30 µm, unido a la placa con 12 pilas M1→M5
#   barras ptap     una a la derecha de cada fila de resistores, espejo del anillo de la izquierda: los dummies quedan unidos
#                   a VSS por los dos extremos, en Metal1 horizontal y sin metal encima
# Vías: de a pares, con pads de 0,30 µm, el mismo ancho que las pistas de señal. Los pares van verticales (la pista de Metal2
# queda lisa) salvo donde el pin obliga a lo contrario.
# Ruteo: M1 horizontal, M2 vertical, M3 horizontal. Ningún metal pasa sobre el cuerpo de un resistor activo.
# Resistores en unidades rectas (§7.8). Propiedad 1: nombre del esquemático; los tramos son R1.1, R1.2… y los dummies,
# R1.D (Penguin → Link los reconoce, §9.8).
import os, sys
PDK = os.path.join(os.environ.get('PDK_ROOT', '/foss/pdks'), 'ihp-sg13g2')
P = PDK + '/libs.tech/klayout/python'
sys.path[:0] = [P, P + '/pycell4klayout-api/source/python']
import pya, sg13g2_pycell_lib
if not pya.Technology.has_technology('sg13g2'): pya.Technology.create_technology('sg13g2').dbu = 0.001
if 'out' in globals():                              # klayout -b -r <script> -rd out=... [-rd repo=...] [-rd ruteo=0]
    REPO = globals().get('repo', '.'); OUT = out; ROUTE = str(globals().get('ruteo', 1)) != '0'
else:                                                # python3 <script> [salida.gds] [repo]
    REPO = sys.argv[2] if len(sys.argv) > 2 else '.'; ROUTE = True
    OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, 'design/blocks/por/layout/wd_por.gds')
_sl = pya.Library(); _sl.layout().read(os.path.join(REPO, 'design/blocks/schmitt/layout/schmitt.gds'))
_sl.description = 'Watchdog: schmitt'; _sl.register('WD_schmitt')
if pya.Library.library_by_name('sg13g2_stdcell') is None:
    lib = pya.Library(); lib.layout().read(PDK + '/libs.ref/sg13g2_stdcell/gds/sg13g2_stdcell.gds'); lib.register('sg13g2_stdcell')
ly = pya.Layout(); ly.dbu = 0.001; ly.technology_name = 'sg13g2'
top = ly.create_cell('wd_por')
g = lambda v: round(v / 0.005) * 0.005
L = lambda l, d=0: top.shapes(ly.layer(l, d))
def box(layer, x0, y0, x1, y1, d=0): L(layer, d).insert(pya.DBox(g(min(x0, x1)), g(min(y0, y1)), g(max(x0, x1)), g(max(y0, y1))))
ACTIV, POLY, CONT, M1, M2, M3, M4, M5, TM1, PSD, NWELL = 1, 5, 6, 8, 10, 30, 50, 67, 126, 14, 31

def pc(name, p): return ly.create_cell(name, 'SG13_dev', p)
def put(cell, x, y, name, mirror=False):             # mirror: espejo en x (rot 180° + espejo en y)
    t = pya.DTrans(2, True, g(x), g(y)) if mirror else pya.DTrans(g(x), g(y))
    i = top.insert(pya.DCellInstArray(cell.cell_index(), t)); i.set_property(1, name)
    return i
RU = lambda l: pc('rhigh', {'Calculate': 'R', 'w': '0.5u', 'l': f'{l}u', 'b': 0})   # bbox: −0,2…0,7 en x, −0,61…l+0,61 en y

# ===================================================================== UBICACIÓN
PLATE, RING, GAP = 65.2, 0.30, 0.60                  # placa de C1, ancho del anillo ptap y su separación al contenido
IN = RING + GAP                                      # primer borde útil adentro del anillo
RP, HEAD = 1.40, 0.61                                # paso (SalBlock/EXTBlock a 0,5 µm) y cabezal de cada unidad
col = lambda k: IN + 0.2 + k * RP                    # x de la columna k
N1, N2, N4, L1, L2, L3, L4 = 10, 11, 30, 32, 35, 32.5, 22.5
yb = IN + HEAD                                       # origen de la fila de abajo
yt = PLATE - IN - HEAD - L2                          # origen de la fila de arriba (todas las unidades alineadas abajo)
low = [('R4.D', L4)] + [(f'R4.{i}', L4) for i in range(1, N4 + 1)] + [('R4.D', L4)]
high = [('R1.D', L1)] + [(f'R1.{i}', L1) for i in range(1, N1 + 1)] + [(f'R2.{i}', L2) for i in range(1, N2 + 1)] + [('R2.D', L2)]
for row, y in ((low, yb), (high, yt)):
    for k, (nm, l) in enumerate(row): put(RU(l), col(k), y, nm)
put(pc('cmim', {'Calculate': 'C', 'w': '64u', 'l': '64u'}), 0.6, 0.6, 'C1')
BAR = lambda k: col(k) + 0.70 + GAP                  # borde izquierdo de la barra ptap a la derecha del dummy k
BAR4, BAR2 = BAR(N4 + 1), BAR(N1 + N2 + 1)
# ---------------- lógica: IN de x1 a la altura del extremo de R4, para que X sea una recta
pad = lambda y, l=None: y - 0.28 if l is None else y + l + 0.28     # y del contacto de abajo / de arriba de una unidad
xl, yl = BAR4 + RING + 2.60, g(pad(yb, L4) - 1.01)
SCH = ly.create_cell('schmitt', 'WD_schmitt')
AND2, BUF1 = [ly.create_cell(n, 'sg13g2_stdcell') for n in ('sg13g2_and2_1', 'sg13g2_buf_1')]
x3, x2 = xl + 4.80, xl + 4.80 + 1.92
put(SCH, xl + 4.80, yl, 'x1', mirror=True); put(BUF1, x3, yl, 'x3'); put(AND2, x2, yl, 'x2')
xp, yp = x2 + 2.40 + 0.60, yl + 2.06
put(pc('pmos', {'w': '2u', 'l': '0.13u'}), xp, yp, 'M3')                # fuente (VDD) a la izquierda, drenador (DELAY) a la derecha
box(NWELL, xl - 0.24, yl + 1.75, xp + 1.12, yl + 4.37)                  # un solo pozo: M3 toma el ntap del riel VDD
xm, ym = BAR4 + RING + GAP, yl - 1.59
put(pc('nmos', {'w': '0.3u', 'l': '9.9u'}), xm, ym, 'M1')               # drenador (X) a la izquierda, fuente (VSS) a la derecha
# ---------------- R3 encima de la lógica: R3.2 en la misma recta que la entrada A de x2 (DELAY)
xA, xY = x2 + 0.415, x3 + 1.45                                          # A de x2 (DELAY) y salida de x3 (VOKB)
xr3 = [xA - 0.25 - RP, xA - 0.25]
for k in (0, 1): put(RU(L3), xr3[k], yt, f'R3.{k + 1}')
# ---------------- anillo ptap a VSS
bx = pya.DBox(0, 0, PLATE, PLATE)
def frame(outer, inner): return pya.Region(outer.to_itype(0.001)) - pya.Region(inner.to_itype(0.001))
for lay, e in ((ACTIV, 0), (M1, 0), (PSD, 0.1)):
    L(lay).insert(frame(bx.enlarged(e, e), bx.enlarged(-RING - e, -RING - e)))
n = int((PLATE - RING) / 0.36); mid = RING / 2
def cont(x, y): box(CONT, g(x) - 0.08, g(y) - 0.08, g(x) + 0.08, g(y) + 0.08)
for i in range(n + 1):
    c = mid + (PLATE - RING) * i / n
    cont(c, mid); cont(c, PLATE - mid)
    if 0 < i < n: cont(mid, c); cont(PLATE - mid, c)
for xb, y0, y1 in ((BAR4, 0, yb + L4 + HEAD), (BAR2, yt - HEAD, PLATE)):       # barras ptap de los dummies
    for lay, e in ((ACTIV, 0), (M1, 0), (PSD, 0.1)): box(lay, xb - e, max(y0 - e, 0), xb + RING + e, min(y1 + e, PLATE))
    a, b = (mid + 0.36, y1 - mid) if y0 == 0 else (y0 + mid, PLATE - mid - 0.36)
    for i in range(int((b - a) / 0.36) + 1): cont(xb + mid, a + (b - a) * i / int((b - a) / 0.36))
XE = PLATE + 2.55                                    # borde derecho: la bajada de DELAY entra justa
box(189, -0.1, -0.1, XE, PLATE + 0.1, d=4)

# ===================================================================== RUTEO
METALS = [M1, M2, M3, M4, M5]; VIAS = [19, 29, 49, 66]                  # Via1…Via4
VS, VP, EN = 0.19, 0.41, 0.055                                         # lado, paso y encierro de las vías
W, WP = VS + 2 * EN, VP + VS + 2 * EN                                   # 0,30 µm: pista y pad; 0,71 µm: pad de un par
def h(layer, xa, xb, y, w=W): box(layer, xa, y - w / 2, xb, y + w / 2)
def v(layer, x, ya, yb, w=W): box(layer, x - w / 2, ya, x + w / 2, yb)
def via(x, y, a=0, b=1, nx=1, ny=1, m1=EN):
    """Pila de METALS[a] a METALS[b] con nx × ny vías por nivel y el mismo pad en todas las capas (m1: encierro vertical en Metal1)."""
    sx, sy = (nx - 1) * VP + VS, (ny - 1) * VP + VS
    for k in range(a, b):
        for i in range(nx):
            for j in range(ny):
                x0, y0 = g(x + (i - (nx - 1) / 2) * VP - VS / 2), g(y + (j - (ny - 1) / 2) * VP - VS / 2)
                box(VIAS[k], x0, y0, x0 + VS, y0 + VS)
    for k in range(a, b + 1):
        ey = m1 if k == 0 else EN
        box(METALS[k], x - sx / 2 - EN, y - sy / 2 - ey, x + sx / 2 + EN, y + sy / 2 + ey)
def hh(x, y, a=0, b=1): via(x, y, a, b, 2, 1)        # par horizontal
def vv(x, y, a=0, b=1): via(x, y, a, b, 1, 2)        # par vertical
def hc(x, y, b=1): via(x, y, 0, b, 2, 1, 0.035)      # par horizontal sobre un cabezal de resistor: Metal1 de 0,26 µm, como el PCell
cx = lambda k: col(k) + 0.25                         # eje de la columna k
def strap(ka, kb, y): box(M1, col(ka) + 0.02, y - 0.13, col(kb) + 0.48, y + 0.13)      # puente entre dos cabezales

def route():
    bot, topl = pad(yb), pad(yb, L4)                 # fila de abajo: contactos de abajo y de arriba
    hb, t1, t2 = pad(yt), pad(yt, L1), pad(yt, L2)   # fila de arriba: contactos de abajo, y de arriba de R1 y de R2
    # ---------------- serpentinas en Metal1
    for i in range(1, N4): strap(i, i + 1, bot if i % 2 else topl)
    for i in range(1, N1): strap(i, i + 1, t1 if i % 2 else hb)
    for i in range(1, N2): strap(N1 + i, N1 + i + 1, t2 if i % 2 else hb)
    box(M1, xr3[0] + 0.02, pad(yt, L3) - 0.13, xr3[1] + 0.48, pad(yt, L3) + 0.13)
    # ---------------- VSS: anillo, placa de C1, extremo de R2, dummies, riel de la lógica y fuente de M1
    for c in (11, 32.6, 54):
        for x, y, nx, ny in ((mid, c, 1, 4), (PLATE - mid, c, 1, 4), (c, mid, 4, 1), (c, PLATE - mid, 4, 1)): via(x, y, 0, 4, nx, ny)
    kd4, kd2 = N4 + 1, N1 + N2 + 1                   # dummies de la derecha
    for y in (bot, topl, hb, t1): box(M1, mid, y - 0.13, col(0) + 0.48, y + 0.13)       # los dos extremos de cada dummy → anillo
    for k, y, xb in ((kd4, bot, BAR4), (kd4, topl, BAR4), (kd2, hb, BAR2), (kd2 - 1, t2, BAR2)):   # … o barra; el último toma también R2.11
        box(M1, col(k) + 0.02, y - 0.13, xb + mid, y + 0.13)
    h(M1, x2 + 2.3, PLATE - mid, yl, 0.44)                                             # riel VSS → anillo
    h(M1, xm + 10.35, PLATE - mid, ym + 0.15)                                          # fuente de M1 → anillo
    yss = yl - 0.5; vv(PLATE - mid, yss, 0, 2); h(M3, PLATE - RING, XE, yss, 1.0)      # pin VSS
    # ---------------- VDD: una recta de Metal3 sobre el riel de la lógica, del pin a R1 y R4
    yvd = yl + 3.78; xv = cx(1)
    h(M3, xv - WP / 2, XE, yvd, 0.50)
    for x in (xl + 1.0, xl + 3.8): hh(x, yvd, 0, 2)
    v(M2, xv, topl - W / 2, hb + W / 2, WP); hc(xv, topl); hc(xv, hb); hh(xv, yvd, 1, 2)
    h(M1, x2 + 2.3, xp + 0.29, yvd, 0.44)                                              # fuente de M3
    xg = xp + 0.16; yg = yp + 2.28                                                     # compuerta de M3 a VDD
    box(POLY, xg - 0.15, yg - 0.15, xp + 0.47, yg + 0.15); cont(xg, yg); v(M1, xg, yvd, yg + 0.15, 0.26)
    # ---------------- VD: unión R1–R2 → compuerta de M1
    yvdn, xu, xgm = 25.70, (cx(N1) + cx(N1 + 1)) / 2, xm + 1.20
    strap(N1, N1 + 1, hb); vv(xu, hb - 0.225); v(M2, xu, yvdn - WP / 2, hb + 0.13)
    h(M3, xu - W / 2, xgm + W / 2, yvdn); vv(xu, yvdn, 1, 2); vv(xgm, yvdn, 1, 2)
    yc = ym + 0.62; box(POLY, xgm - 0.36, ym + 0.40, xgm + 0.36, yc + 0.15)
    for s in (-0.205, 0.205): cont(xgm + s, yc)
    hh(xgm, yc); v(M2, xgm, yc - W / 2, yvdn + WP / 2)
    # ---------------- X: extremo de R4 → IN de x1 y drenador de M1
    xin, xd = xl + 4.80 - 3.155 - 0.205, xm + 0.15
    hc(cx(N4), topl, 2); h(M3, cx(N4) - WP / 2, xin + WP / 2, topl); hh(xin, topl, 0, 2)
    vv(xd, topl, 1, 2); v(M2, xd, ym, topl + WP / 2); vv(xd, ym + WP / 2)
    # ---------------- VOK: OUT de x1 → A de x3 y B de x2
    yk, xo, xa3, xb2 = yl + 1.515, xl + 4.80 - 2.39, x3 + 0.325, x2 + 0.925
    h(M3, xo - W / 2, xb2 + W / 2, yk); vv(xo, yk, 0, 2); vv(xb2, yk, 0, 2)
    ya3 = yl + 2.095; hh(xa3, ya3); hh(xa3, yk, 1, 2); v(M2, xa3, yk - W / 2, ya3 + W / 2, WP)
    # ---------------- VOKB: X de x3 → R3.1
    yx3 = yl + 2.50; vv(xY, yx3); v(M2, xY, yx3 - WP / 2, hb + 0.13)
    box(M1, xr3[0] + 0.02, hb - 0.13, xY + W / 2, hb + 0.13); vv(xY, hb - 0.225)
    # ---------------- DELAY: R3.2, A de x2, drenador de M3 y placa superior de C1
    ydl, xdn, xst = yvd + 0.83, xp + 0.66, PLATE + 1.49
    yA = yl + 0.64; hh(xA, yA); vv(xA, hb - 0.225); v(M2, xA, yA - W / 2, hb + 0.13)
    h(M3, xA - W / 2, xst + W / 2, ydl); vv(xA, ydl, 1, 2)
    vv(xdn, yp + 1.2); v(M2, xdn, yp + 1.2 - WP / 2, ydl + WP / 2); vv(xdn, ydl, 1, 2)
    vv(xst, ydl, 2, 4)                                                                 # M3 → M5, fuera de la placa (Mn.f: 0,6 µm)
    box(M5, xst - 0.31, ydl - 0.73, xst + 0.31, ydl + 0.73)
    for s in (-0.63, 0.21): box(125, xst - 0.21, ydl + s, xst + 0.21, ydl + s + 0.42)
    # Antena: la placa (3969 µm²) da 20 684 veces el área de compuerta de x2.A y el límite es 20 000. Por eso no se une en
    # TopMetal1 sino con un puente de TopMetal2: mientras se graba la placa, la compuerta todavía no está conectada.
    yt2 = (ydl + 1.80, ydl + 1.80 + 1.96)                                              # dos vías por lado (TV2.b: 1,06 µm)
    box(TM1, xst - 0.95, ydl - 1.05, xst + 0.95, yt2[1] + 0.95)                        # a 1,64 µm de la placa (TM1.b)
    for x in (PLATE - 2.5, xst):
        for y in yt2: box(133, x - 0.45, y - 0.45, x + 0.45, y + 0.45)
    box(134, PLATE - 3.5, yt2[0] - 1.0, xst + 1.0, yt2[1] + 1.0)
    # ---------------- POR_RAW_N
    xq, yq = x2 + 2.025, yl + 2.65
    vv(xq, yq, 0, 2); h(M3, xq - W / 2, XE, yq)
    # ---------------- pines en Metal3, borde derecho
    for name, y, w in (('VDD', yvd, 0.50), ('VSS', yss, 1.0), ('POR_RAW_N', yq, W)):
        box(M3, XE - 0.5, y - w / 2, XE, y + w / 2, d=2)
        L(M3, 25).insert(pya.DText(name, pya.DTrans(g(XE - 0.25), g(y))))

if ROUTE: route()
ly.write(OUT)
print('wd_por: %d instancias, %s -> %s' % (top.child_instances(), top.dbbox(), OUT))
