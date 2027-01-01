# SPDX-License-Identifier: GPL-3.0-or-later
# Part of the Watchdog-IHP-SG13G2 repository, 2026-12-30.
"""Finished blocks of this project as single cells.

A block with a layout in design/blocks/<group>/layout/<block>.gds is placed in the sheet above it like a standard cell,
instead of drawing its transistors again. WD_PENGUIN_BLOQUES=0 turns this off.
"""
import os
from pathlib import Path
import re

from . import schematic_spice as spice
from .sg13g2 import SG13G2
from .tech import pya

LIBRARY = "wd_blocks"
ROOT = Path(os.environ.get("WD_PENGUIN_BLOQUES") or Path(__file__).resolve().parents[4] / "design/blocks")
_CONTINUED = re.compile(r"\n\s*\+\s*")


def _terminals(symbol):
    """The pins of a symbol in the order of its netlist: @pinlist, and then the supplies that have no pin."""
    text = symbol.read_text(encoding="utf-8")
    pins = re.findall(r"(?m)^B 5 [^{]*\{[^}]*?\bname=(\S+?)[\s}]", text)
    extra = re.search(r'\bextra="([^"]*)"', text)
    return (*pins, *(extra[1].split() if extra else ()))


def _find():
    """{model: (name, terminals)} and {model: (symbol, layout)}"""
    cells, files = {}, {}
    for layout in sorted(ROOT.glob("*/layout/*.gds")) if ROOT.is_dir() else ():
        symbol = layout.parents[1] / "schematic" / f"{layout.stem}.sym"
        try:
            cells[layout.stem.upper()] = layout.stem, _terminals(symbol)
        except OSError:
            continue
        files[layout.stem.upper()] = symbol.resolve(), layout
    return cells, files


CELLS, FILES = _find()
_library = None
_loaded = {}  # {model: stamp of the file whose cell is in the library, or None if that is no finished block}


def _stamp(path):
    info = path.stat()
    return info.st_size, info.st_mtime_ns


def load(model):
    """Read the layout again if the file is new. Every open layout then shows the new cell."""
    global _library
    name, terminals = CELLS[model]
    path = FILES[model][1]
    try:
        stamp = _stamp(path)
    except OSError:
        return False
    if model in _loaded and _loaded[model][0] == stamp:
        return _loaded[model][1]
    source = pya.Layout()
    source.read(str(path))
    cell = source.cell(name)
    # Without the labels of all pins nothing tells where to connect it: a kit of devices, or a block just begun.
    ready = cell is not None and abs(source.dbu - .001) < 1e-9 and set(terminals) <= pins(cell).keys()
    _loaded[model] = stamp, ready
    if not ready:
        return False
    # Its PCells become plain shapes. The library shall not compute them again at each start.
    for index in [c.cell_index() for c in source.each_cell() if c.is_proxy()]:
        plain, title = source.convert_cell_to_static(index), source.cell(index).basic_name()
        for parent in source.each_cell():
            for inst in list(parent.each_inst()):
                if inst.cell_index == index:
                    inst.cell_index = plain
        source.rename_cell(plain, source.unique_cell_name(title))
    if _library is None:
        _library = pya.Library()
        _library.description = "Finished blocks of the project"
        _library.technology = SG13G2.name
        _library.layout().dbu = .001
        _library.register(LIBRARY)
    into = _library.layout()
    old = into.cell(name)
    if old is None:
        old = into.create_cell(name)
    else:
        old.prune_subcells()
        old.clear()
    old.copy_tree(source.cell(name))
    _library.refresh()
    return True


def pins(cell):
    """{label: (layer, point)} of the labels in the block itself. Those of the cells inside name other nets."""
    found = {}
    for layer, pair in SG13G2.labels.items():
        index = cell.layout().find_layer(*pair)
        if index is not None:
            for shape in cell.shapes(index).each(pya.Shapes.STexts):
                found.setdefault(shape.text_string, (layer, shape.text.trans.disp.to_p()))
    return found


def model_of(symbol):
    """The model of a finished block, by the path of its symbol."""
    model = Path(symbol).stem.upper()
    if model in CELLS and Path(symbol).resolve() == FILES[model][0] and load(model):
        return model
    return None


def _sheets(text):
    """{circuit: its sheet} of a netlist."""
    return {Path(f).stem: f for f in re.findall(r"(?m)^\*\* sch_path: (.+)$", text)}


def within(text):
    """The models of the finished blocks in the netlist of a sheet."""
    return {model for path in _sheets(text).values() if (model := model_of(Path(path).with_suffix(".sym")))}


def master(model):
    if not load(model):
        raise ValueError(f"{FILES[model][1]}: this layout does not label all pins of {CELLS[model][0]}")
    return _library.layout().cell(CELLS[model][0]), _library


def version(model):
    return _loaded.get(model)


def circuits(text):
    """{name: rows from .subckt to .ends} of a netlist."""
    found, rows = {}, None
    for row in _CONTINUED.sub(" ", text).splitlines():
        words = row.split()
        head = words[0].lower() if words else ""
        if head == ".subckt":
            rows = found.setdefault(words[1], [])
        if rows is not None and head and not head.startswith("*"):
            rows.append(" ".join(words))
        if head == ".ends":
            rows = None
    return found


def netlist(text, models, resistor, given_by_pdk):
    """(circuits of these blocks and of the blocks inside of them, their sheets), from what Xschem wrote for the sheet above."""
    if not models:
        return "", ()
    sheets = _sheets(text)
    known, wanted, result, files = circuits(text), [CELLS[m][0] for m in sorted(models)], {}, []
    for model in models:
        name, terminals = CELLS[model]
        ports = tuple(known[name][0].split()[2:]) if name in known else ()
        if ports != terminals:
            raise ValueError(f"{name}: the pins of the symbol {terminals} are not those of its netlist {ports}")
    while wanted:
        name = wanted.pop()
        if name in result or name.upper() in given_by_pdk:
            continue
        params, rows = {}, []
        for row in known[name][1:-1]:
            row = resistor(row, row.split()) if row[0] in "rR" else row
            if row is None:
                continue
            place, given = spice.split(row)
            if place[0].lower() == ".param":
                params.update(given)
                continue
            if place[-1] in known:
                wanted.append(place[-1])
                given = {}
            rows.append(" ".join([*place, *(f"{k}={spice.number(v, params):.14g}" for k, v in given.items())]))
        result[name] = [known[name][0], *rows, ".ends"]
        files.append(sheets[name])
    return "\n".join(row for name in sorted(result) for row in result[name]), files
