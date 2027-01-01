# SPDX-License-Identifier: GPL-3.0-or-later
"""klayout -b -r same_cells.py -rd input=<gds> -rd output=<gds>

Make cells with the same contents one cell, for the LVS. A standard cell that is used both in the sheet and inside of a
finished block comes as sg13g2_inv_1 and sg13g2_inv_1$1. The deck takes these for two circuits, the netlist has one.
"""
import hashlib

import pya

layout = pya.Layout()
layout.read(input)
layers = sorted((info.layer, info.datatype, layout.layer(info)) for info in layout.layer_infos())
known, merged = {}, {}  # {(name, contents): cell}, {cell: the one to use}
for index in list(layout.each_cell_bottom_up()):
    cell = layout.cell(index)
    for inst in list(cell.each_inst()):
        if inst.cell_index in merged:
            inst.cell_index = merged[inst.cell_index]
    rows = [f"{layer}/{datatype} {s.text if s.is_text() else s.polygon}" for layer, datatype, number in layers
            for s in cell.shapes(number).each() if s.is_text() or s.polygon]
    rows += [str(inst.cell_inst) + f" {inst.cell_index}" for inst in cell.each_inst()]
    key = cell.name.partition("$")[0], hashlib.sha256("\n".join(sorted(rows)).encode()).digest()
    if known.setdefault(key, index) != index:
        merged[index] = known[key]
for index in merged:
    layout.delete_cell(index)
taken = {cell.name for cell in layout.each_cell()}
for cell in layout.each_cell():
    plain = cell.name.partition("$")[0]
    if plain not in taken:  # The name of the circuit is the one without a number.
        cell.name = plain
        taken.add(plain)
layout.write(output)
