# klayout -zz -r flatten.py : aplana schmitt.gds (magic necesita ver NWell/pSD y taps en la misma celda)
import pya, os
here = os.path.dirname(os.path.abspath(__file__)) if '__file__' in dir() else os.getcwd()
src = os.path.join(here, '../../../../design/blocks/schmitt/layout/schmitt.gds')
ly = pya.Layout(); ly.read(src); t = ly.cell('schmitt'); t.flatten(-1, True)
for c in [c for c in ly.each_cell() if c.cell_index() != t.cell_index()]: ly.delete_cell(c.cell_index())
ly.write(os.path.join(here, 'schmitt_flat.gds'))
