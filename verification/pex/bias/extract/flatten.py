# klayout -zz -r flatten.py : aplana bias.gds para magic
import pya, os
here = os.path.dirname(os.path.abspath(__file__)) if '__file__' in dir() else os.getcwd()
ly = pya.Layout(); ly.read(os.path.join(here, '../../../../design/blocks/bias/layout/bias.gds'))
t = ly.cell('bias'); t.flatten(-1, True)
for c in [c for c in ly.each_cell() if c.cell_index() != t.cell_index()]: ly.delete_cell(c.cell_index())
ly.write(os.path.join(here, 'bias_flat.gds'))
