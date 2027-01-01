# klayout -b -r flatten.py : aplana wd_por.gds para magic, sin las etiquetas de las subceldas (magic uniría redes por
# nombre), y nombra las redes internas VD, X, VOK, VOKB y DELAY para medirlas. El GDS del bloque no se toca.
import os
import pya

here = os.path.dirname(os.path.abspath(__file__))
ly = pya.Layout()
ly.read(os.path.join(here, '../../../../design/blocks/por/layout/wd_por.gds'))
top = ly.cell('wd_por')
for cell in ly.each_cell():
    if cell.cell_index() != top.cell_index():
        for li in ly.layer_indexes():
            for s in [s for s in cell.shapes(li).each() if s.is_text()]:
                cell.shapes(li).erase(s)
        cell.shapes(ly.layer(8, 2)).clear()
for name, x, y in (('VD', 30, 25.70), ('X', 47, 24.29), ('VOK', 52, 24.80), ('DELAY', 62, 27.89)):       # pistas de Metal3
    p = pya.DPoint(x, y)
    hit = [s for s in top.shapes(ly.layer(30, 0)).each() if s.dbbox().contains(p)]
    assert hit, f'{name}: no hay Metal3 en {p}'
    top.shapes(ly.layer(30, 25)).insert(pya.DText(name, pya.DTrans(p.x, p.y)))
assert [s for s in top.shapes(ly.layer(10, 0)).each() if s.dbbox().contains(pya.DPoint(54.95, 27.9))], 'VOKB'
top.shapes(ly.layer(10, 25)).insert(pya.DText('VOKB', pya.DTrans(54.95, 27.9)))
top.flatten(-1, True)
for c in [c for c in ly.each_cell() if c.cell_index() != top.cell_index()]:
    ly.delete_cell(c.cell_index())
ly.write(os.path.join(here, 'wd_por_flat.gds'))
