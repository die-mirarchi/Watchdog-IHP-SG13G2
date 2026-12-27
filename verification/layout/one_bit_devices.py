# Celdas de one_bit (sin floorplan ni ruteo): las 5 instancias de one_bit.sch, listas para ordenar y rutear a mano.
# Uso (desde la raíz del repo): klayout -b -r verification/layout/one_bit_devices.py -rd out=design/blocks/counter_bit/layout/one_bit.gds
#   o: python3 verification/layout/one_bit_devices.py [salida.gds]   (PDK_ROOT: /foss/pdks; STDCELL_GDS pisa la ruta)
# Cada instancia lleva su nombre del esquemático como propiedad 1. Fila provisoria con 2,5 µm entre celdas.
# Sobrescribe la salida: no volver a correr después de editar el GDS a mano.
import os, sys
try:
    import pya
except ImportError:
    import klayout.db as pya
GDS = os.environ.get('STDCELL_GDS') or os.path.join(os.environ.get('PDK_ROOT', '/foss/pdks'),
    'ihp-sg13g2/libs.ref/sg13g2_stdcell/gds/sg13g2_stdcell.gds')
OUT = globals().get('out') or (sys.argv[1] if len(sys.argv) > 1 else 'design/blocks/counter_bit/layout/one_bit.gds')
if pya.Library.library_by_name('sg13g2_stdcell') is None:
    lib = pya.Library(); lib.layout().read(GDS); lib.register('sg13g2_stdcell')
ly = pya.Layout(); ly.dbu = 0.001
top = ly.create_cell('one_bit')
x = 0.0
for name, cell in (('x1', 'dfrbp_1'),   # D, CLK, RESET_B=POR_B -> Q, Q_N
                   ('x2', 'and2_1'),    # D = INC · NCLR
                   ('x3', 'xor2_1'),    # INC = Q ^ CI
                   ('x4', 'inv_1'),     # NCLR = !CLR
                   ('x5', 'and2_1')):   # CO = CI · Q
    c = ly.create_cell('sg13g2_' + cell, 'sg13g2_stdcell')
    i = top.insert(pya.DCellInstArray(c.cell_index(), pya.DTrans(pya.DVector(x, 0.0))))
    i.set_property(1, name)
    x += round(c.dbbox().right + 2.5, 2)
ly.write(OUT)
print('one_bit: %d instancias -> %s' % (top.child_instances(), OUT))
