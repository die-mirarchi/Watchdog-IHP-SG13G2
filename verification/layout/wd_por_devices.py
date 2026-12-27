# Kit de dispositivos de wd_por (sin ruteo): todas las instancias del .sch, listas para ordenar y rutear a mano.
# Uso (desde la raíz del repo): python3 verification/layout/wd_por_devices.py design/blocks/por/layout/wd_por.gds
#   o: klayout -b -r verification/layout/wd_por_devices.py -rd out=design/blocks/por/layout/wd_por.gds   (PDK_ROOT: /foss/pdks)
# Resistores largos en unidades rectas según docs/Watchdog_SG13G2.md §7.8 (LVS suma en serie las de igual w, ps y b):
#   R1 (VDD–VD)   rhigh 0,5/320 → 10 × 32 µm     R2 (VD–VSS)  rhigh 0,5/385 → 11 × 35 µm
#   R4 (VDD–X)    rhigh 0,5/675 → 27 × 25 µm     R3 (VOKB–DELAY) rhigh 0,5/65, barra recta
#   Cada arreglo lleva un dummy de la misma unidad en cada extremo (terminales a una sola red → LVS con --purge_devices).
#   Paso de 1,40 µm: SalBlock/EXTBlock separados ≥ 0,5 µm (Sal.b 0,42, EXTB.b 0,31) sin rellenos; para bajarlo a 1,2 µm
#   rellenar los huecos como en el bias (docs/Watchdog_SG13G2.md §9.3).
# M1 nmos 0,3/9,9 · M3 pmos 2/0,13 · C1 cmim 64×64 · x1 schmitt (WD_schmitt) · x2 and2_1 · x3 buf_1.
# Cada instancia lleva su nombre del esquemático como propiedad 1; las unidades, R1.1…R1.10, etc., y los dummies R1.D…
# Sin taps ni anillos (DRC esperado solo LU.* hasta agregarlos).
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
    OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, 'design/blocks/por/layout/wd_por.gds')
_sl = pya.Library(); _sl.layout().read(os.path.join(REPO, 'design/blocks/schmitt/layout/schmitt.gds'))
_sl.description = 'Watchdog: schmitt'; _sl.register('WD_schmitt')
if pya.Library.library_by_name('sg13g2_stdcell') is None:
    lib = pya.Library(); lib.layout().read(PDK + '/libs.ref/sg13g2_stdcell/gds/sg13g2_stdcell.gds'); lib.register('sg13g2_stdcell')
ly = pya.Layout(); ly.dbu = 0.001; ly.technology_name = 'sg13g2'
top = ly.create_cell('wd_por')
g = lambda v: round(v / 0.005) * 0.005
def pc(name, p): return ly.create_cell(name, 'SG13_dev', p)
def put(cell, x, y, name, rot=0):
    i = top.insert(pya.DCellInstArray(cell.cell_index(), pya.DCplxTrans(1, rot, False, g(x), g(y))))
    i.set_property(1, name)
    return i
RU = lambda l: pc('rhigh', {'Calculate': 'R', 'w': '0.5u', 'l': f'{l}u', 'b': 0})
X0, Y0, RP, GAPA = 1.0, 1.0, 1.40, 3.0
x = X0 + 0.2                                       # bbox del tramo: −0,2…0,7 en x, −0,61…l+0,61 en y
def array(name, n, l):
    """Dummy + n unidades + dummy, verticales, paso RP. Devuelve la x siguiente."""
    global x
    u = RU(l)
    names = [f'{name}.D'] + [f'{name}.{k}' for k in range(1, n + 1)] + [f'{name}.D']
    for k, nm in enumerate(names):
        put(u, x + k * RP, Y0 + 0.61, nm)
    x += (n + 1) * RP + 0.9 + GAPA
for name, n, l in (('R1', 10, 32), ('R2', 11, 35), ('R4', 27, 25)):
    array(name, n, l)
put(RU(65), x, Y0 + 0.61, 'R3'); x += 0.9 + GAPA
# ---------------- C1
C1 = pc('cmim', {'Calculate': 'C', 'w': '64u', 'l': '64u'})
put(C1, x + 0.6, Y0 + 0.6, 'C1'); xc = x + 65.2 + GAPA
# ---------------- MOS y lógica, a la derecha de C1
M1 = pc('nmos', {'w': '0.3u', 'l': '9.9u'})
M3 = pc('pmos', {'w': '2u', 'l': '0.13u'})
put(M1, xc, Y0 + 0.18, 'M1')
put(M3, xc + 0.31, Y0 + 3.0, 'M3')
SCH = ly.create_cell('schmitt', 'WD_schmitt')
AND2, BUF1 = [ly.create_cell(n, 'sg13g2_stdcell') for n in ('sg13g2_and2_1', 'sg13g2_buf_1')]
xx = xc; yrow = Y0 + 8.0
for cell, name, wcell in ((SCH, 'x1', 4.80), (AND2, 'x2', 2.40), (BUF1, 'x3', 1.92)):
    put(cell, xx, yrow, name); xx += wcell + 2.5             # NWell ±0,24 → 2,02 µm entre pozos (NW.b1)
ly.write(OUT)
print('wd_por: %d instancias -> %s' % (top.child_instances(), OUT))
