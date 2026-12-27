# klayout -b -r flatten.py : aplana one_bit.gds para magic, dejando solo las etiquetas del top (los puertos).
# Las etiquetas internas de las celdas estándar (A, X, VDD...) se borran: magic uniría redes por nombre.
import os
import pya

here = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(here, '../../../../design/blocks/counter_bit/layout/one_bit.gds')
ly = pya.Layout()
ly.read(src)
top = ly.cell('one_bit')
for cell in ly.each_cell():
    if cell.cell_index() != top.cell_index():
        for li in ly.layer_indexes():
            for s in [s for s in cell.shapes(li).each() if s.is_text()]:
                cell.shapes(li).erase(s)
top.flatten(-1, True)
for c in [c for c in ly.each_cell() if c.cell_index() != top.cell_index()]:
    ly.delete_cell(c.cell_index())
ly.write(os.path.join(here, 'one_bit_flat.gds'))
