# klayout -b -r flatten.py : aplana counter17.gds para magic, con las etiquetas del top más Q<k>, QN<k> y C16 (CI del bit 16) en M1.
# Las etiquetas internas de las celdas se borran (magic uniría redes por nombre). Q<k>/QN<k> quedan como puertos del
# extraído: sirven para medir y para precargar la cuenta. El GDS del bloque no se toca.
import os
import pya

here = os.path.dirname(os.path.abspath(__file__))
ly = pya.Layout()
ly.read(os.path.join(here, '../../../../design/blocks/counter_bit/layout/counter17.gds'))
top = ly.cell('counter17')
txt, pin = ly.layer(8, 25), ly.layer(8, 2)
for cell in ly.each_cell():
    if cell.cell_index() != top.cell_index():
        for li in ly.layer_indexes():
            for s in [s for s in cell.shapes(li).each() if s.is_text()]:
                cell.shapes(li).erase(s)
        cell.shapes(pin).clear()
seen = set()                                       # un solo pin por nombre (VDD y VSS están dos veces)
for x, y, name in sorted((s.text.x, s.text.y, s.text_string) for s in top.shapes(ly.layer(10, 25)).each()):
    if name in seen:
        for li in (ly.layer(10, 25), ly.layer(10, 2)):
            for q in [q for q in top.shapes(li).each() if q.bbox().contains(pya.Point(x, y))]:
                top.shapes(li).erase(q)
    seen.add(name)
for i in top.each_inst():
    if i.cell.name == 'one_bit':
        b = int(i.property(1)[1:]) - 1
        if b == 16:                                # llegada del acarreo al último bit
            r = i.trans * pya.Box(-6000, 1600, -5700, 1780)
            top.shapes(pin).insert(r)
            top.shapes(txt).insert(pya.Text('C16', pya.Trans(r.center().x, r.center().y)))
        if b == 10:
            continue                               # T01 y Q10_N ya tienen pin
        for name, r in ((f'Q{b}', pya.Box(13260, 2300, 13450, 2950)), (f'QN{b}', pya.Box(11440, 1100, 11630, 1420))):
            r = i.trans * r
            top.shapes(pin).insert(r)
            top.shapes(txt).insert(pya.Text(name, pya.Trans(r.center().x, r.center().y)))
top.flatten(-1, True)
for c in [c for c in ly.each_cell() if c.cell_index() != top.cell_index()]:
    ly.delete_cell(c.cell_index())
ly.write(os.path.join(here, 'counter17_flat.gds'))
