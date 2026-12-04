# Kit de dispositivos de wd_clkmon (sin ruteo): todas las instancias del .sch del 03/12, listas para ordenar y rutear a mano.
# Uso (desde la raíz del repo): python3 verification/layout/wd_clkmon_devices.py design/blocks/clkmon/layout/wd_clkmon.gds
#   o: klayout -b -r verification/layout/wd_clkmon_devices.py -rd out=design/blocks/clkmon/layout/wd_clkmon.gds   (PDK_ROOT: /foss/pdks)
# PCells de SG13_dev; celdas lógicas de sg13g2_stdcell; schmitt como referencia a la librería WD_schmitt.
# Cada instancia lleva su nombre del esquemático como propiedad 1 (Propiedades de la instancia en KLayout).
# Ubicación inicial (no es un floorplan):
#  - CA y CB (MIM 16×16) lado a lado, RB (rhigh plegada) debajo de los dos, como se decidió en el rediseño (§10.1).
#  - MP0 y las dos pilas MP1[9:0] / MP2[9:0] (0,15/10) en columnas, con el mismo sentido de canal.
#  - MN1/MN2 (sg13_hv_nmos, ThickGateOx) separadas de los lv; xi1, xi2, xsa, xsb, xn en una fila.
# Sin taps ni anillos: dependen del orden final (DRC esperado solo LU.* hasta agregarlos).
import os, sys
PDK = os.path.join(os.environ.get('PDK_ROOT', '/foss/pdks'), 'ihp-sg13g2')
P = PDK + '/libs.tech/klayout/python'
sys.path[:0] = [P, P + '/pycell4klayout-api/source/python']
import pya, sg13g2_pycell_lib
if not pya.Technology.has_technology('sg13g2'): pya.Technology.create_technology('sg13g2').dbu = 0.001
if 'out' in globals():                              # klayout -b -r <script> -rd out=... [-rd repo=...]
    REPO = globals().get('repo', '.'); OUT = out
else:                                                # python3 <script> [salida.gds] [repo]
    REPO = sys.argv[2] if len(sys.argv) > 2 else '.'
    OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, 'design/blocks/clkmon/layout/wd_clkmon.gds')
_sl = pya.Library(); _sl.layout().read(os.path.join(REPO, 'design/blocks/schmitt/layout/schmitt.gds'))
_sl.description = 'Watchdog: schmitt'; _sl.register('WD_schmitt')
if pya.Library.library_by_name('sg13g2_stdcell') is None:
    lib = pya.Library(); lib.layout().read(PDK + '/libs.ref/sg13g2_stdcell/gds/sg13g2_stdcell.gds'); lib.register('sg13g2_stdcell')
ly = pya.Layout(); ly.dbu = 0.001; ly.technology_name = 'sg13g2'
top = ly.create_cell('wd_clkmon')
g = lambda v: round(v / 0.005) * 0.005
def pc(name, p): return ly.create_cell(name, 'SG13_dev', p)
def put(cell, x, y, name, rot=0):
    i = top.insert(pya.DCellInstArray(cell.cell_index(), pya.DCplxTrans(1, rot, False, g(x), g(y))))
    i.set_property(1, name)
    return i
# ---------------- dispositivos (valores del wd_clkmon.sch del 03/12)
RB   = pc('rhigh', {'Calculate': 'R', 'w': '0.5u', 'l': '14.5u', 'b': 47})     # ≈ 2,15 MΩ, G–VSS
CMIM = pc('cmim',  {'Calculate': 'C', 'w': '16u', 'l': '16u'})                  # CA (A–VSS), CB (B–VSS)
MP0  = pc('pmos',  {'w': '3.0u', 'l': '2u'})                                    # diodo G
MPU  = pc('pmos',  {'w': '0.15u', 'l': '10u'})                                  # unidad de las pilas MP1/MP2
MNH  = pc('nmosHV', {'w': '0.3u', 'l': '0.45u'})                                # MN1/MN2, descarga de óxido grueso
INV, NAND = [ly.create_cell(n, 'sg13g2_stdcell') for n in ('sg13g2_inv_1', 'sg13g2_nand2_1')]
SCH = ly.create_cell('schmitt', 'WD_schmitt')
# ---------------- MIM y RB debajo
X0, Y0, GAPC = 1.0, 1.0, 1.2                       # GAPC: separación entre las placas Metal5 (bbox del cmim: −0,6…16,6)
put(CMIM, X0, Y0, 'CA')
xcb = X0 + 16.6 + GAPC + 0.6
put(CMIM, xcb, Y0, 'CB')
b = RB.dbbox(); cx = (X0 - 0.6 + xcb + 16.6) / 2; cy = Y0 + 8.0
put(RB, cx - (b.left + b.right) / 2, cy - (b.bottom + b.top) / 2, 'RB')
# ---------------- espejo: MP0 y pilas de 10 × 0,15/10 (fuente de cada unidad = drenador de la anterior)
xm = xcb + 16.6 + 4.0
put(MP0, xm + 0.31, Y0 + 0.31, 'MP0')
PITCH = 2.8                                         # NWell de cada unidad: −0,31…0,61 → 1,88 µm entre pozos: sin rutear son
                                                    # redes distintas (NW.b1 1,8 µm); con el bulk a VDD pueden juntarse (NW.b 0,62)
xp1 = xm + 3.3 + 3.0
for k in range(10):
    put(MPU, xp1 + 0.31, Y0 + 0.31 + k * PITCH, f'MP1[{9 - k}]')
xp2 = xp1 + 11.36 + 3.0
for k in range(10):
    put(MPU, xp2 + 0.31, Y0 + 0.31 + k * PITCH, f'MP2[{9 - k}]')
# ---------------- descargas HV y lógica
xl = xp2 + 11.36 + 4.0
put(MNH, xl + 0.27, Y0 + 0.52, 'MN1')
put(MNH, xl + 0.27 + 4.0, Y0 + 0.52, 'MN2')
yrow = Y0 + 5.0                                       # fila lógica (alto 3,78 µm); 2,5 µm entre celdas (NWell ±0,24 → 2,02 µm, NW.b1)
x = xl
for cell, name, wcell in ((INV, 'xi1', 1.44), (INV, 'xi2', 1.44), (SCH, 'xsa', 4.80), (SCH, 'xsb', 4.80), (NAND, 'xn', 1.92)):
    put(cell, x, yrow, name); x += wcell + 2.5
ly.write(OUT)
print('wd_clkmon: %d instancias -> %s' % (top.child_instances(), OUT))
