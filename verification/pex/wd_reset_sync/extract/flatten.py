# klayout -b -r flatten.py : aplana wd_reset_sync.gds para magic. Deja un pin por puerto (VDD y VSS están dos veces) y
# agrega como puertos SYNC, EN, C4 y las salidas D0..D4 del contador, para medirlas. Las etiquetas de las celdas se
# borran: magic uniría redes por nombre. El GDS del bloque no se toca.
import os
import pya

here = os.path.dirname(os.path.abspath(__file__))
ly = pya.Layout()
ly.read(os.path.join(here, '../../../../design/blocks/por/layout/wd_reset_sync.gds'))
top = ly.cell('wd_reset_sync')
for cell in ly.each_cell():
    if cell.cell_index() != top.cell_index():
        for li in ly.layer_indexes():
            for s in [s for s in cell.shapes(li).each() if s.is_text()]:
                cell.shapes(li).erase(s)
        cell.shapes(ly.layer(8, 2)).clear()


def pin(metal, name, box):
    top.shapes(ly.layer(metal, 2)).insert(box)
    top.shapes(ly.layer(metal, 25)).insert(pya.Text(name, pya.Trans(box.center().x, box.center().y)))


seen = set()
for x, y, name in sorted((s.text.x, s.text.y, s.text_string) for s in top.shapes(ly.layer(10, 25)).each()):
    if name in seen:
        for li in (ly.layer(10, 25), ly.layer(10, 2)):
            for q in [q for q in top.shapes(li).each() if q.bbox().contains(pya.Point(x, y))]:
                top.shapes(li).erase(q)
    seen.add(name)
pin(30, 'SYNC', pya.Box(12500, 6640, 12700, 6800))
pin(10, 'EN', pya.Box(14740, 5000, 14900, 5200))
pin(30, 'C4', pya.Box(13100, 15880, 13300, 16040))
for i in top.each_inst():
    if i.cell.name == 'one_bit':
        pin(8, f'D{int(i.property(1)[1:]) - 4}', i.trans * pya.Box(13260, 2300, 13450, 2950))
top.flatten(-1, True)
for c in [c for c in ly.each_cell() if c.cell_index() != top.cell_index()]:
    ly.delete_cell(c.cell_index())
ly.write(os.path.join(here, 'wd_reset_sync_flat.gds'))
