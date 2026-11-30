# klayout -zz -r flatten.py : aplana comp_sup.gds y comp_inf.gds (con el schmitt) para magic
import pya, os
here = os.path.dirname(os.path.abspath(__file__)) if '__file__' in dir() else os.getcwd()
for name in ('comp_sup', 'comp_inf'):
    ly = pya.Layout(); ly.read(os.path.join(here, f'../../../../design/blocks/comparator/layout/{name}.gds'))
    t = ly.cell(name); t.flatten(-1, True)
    for c in [c for c in ly.each_cell() if c.cell_index() != t.cell_index()]: ly.delete_cell(c.cell_index())
    ly.write(os.path.join(here, f'{name}_flat.gds'))
