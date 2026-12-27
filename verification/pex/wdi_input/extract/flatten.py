# klayout -b -r flatten.py : aplana WDI_INPUT.gds para magic. Deja las etiquetas del top (los puertos) y agrega en M3
# las redes internas META y SYNC, y en M1 HIST y HIST_N, para medirlas. Las etiquetas de las celdas estándar se borran:
# magic uniría redes por nombre.
import os
import pya

here = os.path.dirname(os.path.abspath(__file__))
ly = pya.Layout()
ly.read(os.path.join(here, '../../../../design/blocks/wd_input/layout/WDI_INPUT.gds'))
top = ly.cell('WDI_INPUT')
for cell in ly.each_cell():
    if cell.cell_index() != top.cell_index():
        for li in ly.layer_indexes():
            for s in [s for s in cell.shapes(li).each() if s.is_text()]:
                cell.shapes(li).erase(s)
for metal, name, x, y in ((30, 'META', 12900, 1680), (30, 'SYNC', 26000, 1680), (30, 'HIST_N', 34000, 840),
                          (8, 'HIST', 41680, 2600)):
    top.shapes(ly.layer(metal, 2)).insert(pya.Box(x - 80, y - 80, x + 80, y + 80))
    top.shapes(ly.layer(metal, 25)).insert(pya.Text(name, pya.Trans(x, y)))
top.flatten(-1, True)
for c in [c for c in ly.each_cell() if c.cell_index() != top.cell_index()]:
    ly.delete_cell(c.cell_index())
ly.write(os.path.join(here, 'WDI_INPUT_flat.gds'))
