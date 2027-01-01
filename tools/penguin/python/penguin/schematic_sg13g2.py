# SPDX-License-Identifier: GPL-3.0-or-later
# Port of KLayout Penguin to IHP SG13G2, part of the Watchdog-IHP-SG13G2 repository, 2026-12-29.
"""IHP SG13G2 devices: the Xschem symbols, the PCells of the PDK and where their terminals are.

Every device is the bare cell of the PDK, a PCell of SG13_dev or a standard cell. Wells ties, gate contacts
and wires are drawn by hand. Dimensions are in micrometres.
"""
from functools import lru_cache
import math
import os
from pathlib import Path
import re

from . import blocks_sg13g2 as finished, explain_sg13g2 as wording, rings_sg13g2 as rings
from .sg13g2 import FOLDER, MAX_L, SG13G2, V, active_roles
from .tech import pya

PORT_LAYER = "M1"
SUBSTRATE = "PTAP"
PAD_HALF_UM = .2
BLOCK_GAP_UM = 5
STAGE_GAP_UM = 5
TAPS = {}

_MOS_PINS, _RES_PINS = ("D", "G", "S", "B"), ("P", "M", "BN")
# Xschem kind, cell of the PDK, terminals in the order of the netlist, width and length ranges in µm.
_DEVICES = {
    "SG13_LV_NMOS": ("nmos", "nmos", _MOS_PINS, (V["Act_a"], 1000), (V["Gat_a1"], MAX_L)),
    "SG13_LV_PMOS": ("pmos", "pmos", _MOS_PINS, (V["Act_a"], 1000), (V["Gat_a2"], MAX_L)),
    "SG13_HV_NMOS": ("nmos", "nmosHV", _MOS_PINS, (.3, 1000), (V["Gat_a3"], MAX_L)),
    "SG13_HV_PMOS": ("pmos", "pmosHV", _MOS_PINS, (.3, 1000), (V["Gat_a4"], MAX_L)),
    "RSIL": ("res", "rsil", _RES_PINS, (V["Rsil_a"], 1000), (.5, 5000)),
    "RPPD": ("res", "rppd", _RES_PINS, (V["Rppd_a"], 1000), (.5, 5000)),
    "RHIGH": ("res", "rhigh", _RES_PINS, (V["Rhi_a"], 1000), (.96, 5000)),
    "CAP_CMIM": ("capacitor", "cmim", ("c0", "c1"), (V["Mim_a"], 1000), (V["Mim_a"], 1000)),
    "DANTENNA": ("diode", "dantenna", ("d0", "d1"), (.45, 1000), (.45, 1000)),
    "DPANTENNA": ("diode", "dpantenna", ("d0", "d1"), (.45, 1000), (.45, 1000)),
}
MOS = {"SG13_LV_NMOS", "SG13_LV_PMOS", "SG13_HV_NMOS", "SG13_HV_PMOS"}
_P = {"SG13_LV_PMOS", "SG13_HV_PMOS"}
RESISTORS = {"RSIL", "RPPD", "RHIGH"}
# These two terminals are the same to the official LVS, so a device may be wired either way round.
ALIKE = {**dict.fromkeys(MOS, ("S", "D")), **dict.fromkeys(RESISTORS, ("P", "M"))}
_TAP_SYMBOLS = {"PTAP1", "NTAP1"}  # Drawn by hand. The LVS of this project does not compare them.
_STDCELLS = "sg13g2_stdcell"


def _reference_file(kind):
    return Path(os.environ.get("PDK_ROOT", "/foss/pdks"), FOLDER, "libs.ref", _STDCELLS, kind, _STDCELLS + "." + kind)


def _standard_cells():
    """{model: (name, terminals)} from the netlists of the PDK."""
    try:
        text = _reference_file("cdl").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {}
    text = re.sub(r"\n\s*\+\s*", " ", text)
    return {name.upper(): (name, tuple(pins.split()))
            for name, pins in re.findall(r"(?im)^\.subckt\s+(\S+)\s+(.*)$", text)}


_STANDARD = _standard_cells()
CELLS = {**finished.CELLS, **_STANDARD}  # What is one device here and a subcircuit in the netlist.
MODELS = {name: (kind, cell, set(pins), w, l) for name, (kind, cell, pins, w, l) in _DEVICES.items()}
MODELS.update((model, ("stdcell", name, set(pins), (0, 0), (0, 0))) for model, (name, pins) in CELLS.items())
SPICE_TERMINALS = {**{name: spec[2] for name, spec in _DEVICES.items()}, **{model: pins for model, (_, pins) in CELLS.items()}}


# Reading Xschem

def library_model(symbol):
    """The model of a standard cell or of a finished block, by the path of its symbol. Other sheets are read as blocks."""
    path = Path(symbol)
    model = path.stem.upper()
    return model if model in _STANDARD and f"/{_STDCELLS}/" in path.as_posix() else finished.model_of(path)


def canonical(text):
    """The LVS netlist with one form for all rows: name, terminals, model, parameters.

    Xschem writes a resistor as "R1 a b 701k $SUB=VSS $[rhigh] w=...". The deck reads both forms.
    Standard cells and finished blocks are single devices here, so their contents are left out. The first circuit is
    the sheet itself.
    """
    rows, skipping, first, single = [], False, True, _STANDARD.keys() | finished.within(text)
    for row in re.sub(r"\n\s*\+\s*", " ", text).splitlines():
        words = row.split()
        head = words[0].lower() if words else ""
        if head == ".subckt":
            skipping, first = not first and words[1].upper() in single, False
        if skipping:
            skipping = head != ".ends"
            continue
        if head[:1] == "r":
            row = _resistor(row, words)
        if row is not None:
            rows.append(row)
    return "\n".join(rows) + "\n"


def _resistor(row, words):
    models = [i for i, w in enumerate(words) if re.fullmatch(r"\$?\[?\w+\]?", w) and w.strip("$[]").upper() in
              RESISTORS | _TAP_SYMBOLS]
    if not models:
        return row
    model = words[models[0]].strip("$[]")
    if model.upper() in _TAP_SYMBOLS:
        return None
    body = [w.split("=", 1)[1] for w in words if re.match(r"\$?sub=", w, re.I)]
    if not body and models[0] == 4:
        return row
    if len(body) != 1:
        raise ValueError(f"{words[0]}: the resistor needs a body net")
    values = [w for w in words[models[0] + 1:] if "=" in w and not re.match(r"\$?sub=", w, re.I)]
    return " ".join([*words[:3], body[0], model, *values])


def complete(records, reference, split, number):
    """Add what only the netlist tells: supplies without a pin on the symbol, bodies, and the form of a resistor."""
    rows = {}
    for row in reference.rows:
        fields, values = split(row)
        rows[fields[0].casefold()] = fields, values
    for item in records:
        if "pins" not in item:
            continue
        model = item.get("model", "")
        prefix = "x" if item["kind"] in ("subcircuit", "stdcell") else {"nmos": "m", "pmos": "m", "res": "r",
                                                                      "capacitor": "c", "diode": "d"}[item["kind"]]
        name = item["name"].casefold()
        found = rows.get(prefix + name) or rows.get(name)
        if found is None:
            raise ValueError(f"{item['name']}: missing from the netlist of Xschem")
        fields, values = found
        formals = SPICE_TERMINALS[model] if model else reference.defs[fields[-1]][0]
        if len(formals) != len(fields) - 2:
            raise ValueError(f"{item['name']}: {len(fields) - 2} nets for {len(formals)} terminals")
        for formal, net in zip(formals, fields[1:-1]):
            item["pins"].setdefault(formal, net)
        if "pieces" in item and model not in RESISTORS:
            raise ValueError(f"{item['name']}: only a resistor can have tramos")
        if model in RESISTORS:
            bends = number(values.get("b", "0"), reference.params)
            if bends < 0 or bends != int(bends):
                raise ValueError(f"{item['name']}: invalid number of bends")
            if bends:
                item["b"] = int(bends)
                if "ps" in values:
                    item["ps"] = SG13G2.device_dimension(number(values["ps"], reference.params) * 1e6)
    records = _in_pieces(records, reference, split)
    own = {r["net"] for r in records if "net" in r}
    return [*records, *({"name": "supply_" + net, "kind": "iopin", "net": net} for net in reference.ports if net not in own)]


def _in_pieces(records, reference, split):
    """A resistor with the property tramos=10 as ten in series, R1[1] to R1[10], in the layout and in its netlist.

    The simulation does not read this property. The LVS adds up resistors in series, so both forms are the same to it.
    """
    result, nets = [], {n for row in reference.rows for n in split(row)[0][1:-1]}
    for item in records:
        if (count := item.pop("pieces", "1")) == "1":
            result.append(item)
            continue
        name = item["name"]
        if not count.isdigit() or not 1 < int(count) <= 500:
            raise ValueError(f"{name}: tramos = {count!r} is not a number of pieces")
        count = int(count)
        length = round(item["l"] / count, 6)
        if item.get("b") or item["m"] != 1:
            raise ValueError(f"{name}: tramos needs b = 0 and m = 1")
        if abs(length / .005 - round(length / .005)) > 1e-6:
            raise ValueError(f"{name}: {item['l']:g} µm in {count} pieces is off the grid of 0.005 µm")
        at = next(i for i, row in enumerate(reference.rows) if split(row)[0][0].casefold() in (name.casefold(), "r" + name.casefold()))
        fields, values = split(reference.rows[at])
        chain = [item["pins"]["P"], *(f"{name}_{i}" for i in range(1, count)), item["pins"]["M"]]
        if clash := nets.intersection(chain[1:-1]):
            raise ValueError(f"{name}: the net {min(clash)} has the name of a joint between its pieces")
        rows = []
        for i in range(count):
            result.append({**item, "name": f"{name}[{i + 1}]", "array": name, "l": length,
                           "pins": {**item["pins"], "P": chain[i], "M": chain[i + 1]}})
            rows.append(" ".join([f"{fields[0]}[{i + 1}]", chain[i], chain[i + 1], *fields[3:],
                                  *(f"{k}={v}" for k, v in {**values, "l": f"{length:.6g}e-6"}.items())]))
        reference.rows[at:at + 1] = rows
    return result


def is_tap_symbol(model):
    return model.upper() in _TAP_SYMBOLS


def library(text, records):
    """(netlist of the finished blocks in this sheet, their sheets). It belongs to the project, so a change is noticed."""
    return finished.netlist(text, {r["model"] for r in records if r.get("model") in finished.CELLS}, _resistor, _STANDARD)


def library_netlist(project):
    """The .subckt of every standard cell and finished block in this design, for the official LVS."""
    used, blocks, pending = set(), {}, [project]
    while pending:
        spec = pending.pop()
        used.update(d["model"] for d in spec["devices"] if d["model"] in _STANDARD)
        for name, rows in finished.circuits(spec.get("library", "")).items():
            if blocks.setdefault(name, rows) != rows:
                raise ValueError(f"{name}: this block has two different netlists. Press Update")
            used.update(m for row in rows if (m := row.split()[-1].upper()) in _STANDARD)
        pending.extend(b["project"] for b in spec.get("blocks", ()))
    own = "".join("\n" + "\n".join(rows) + "\n" for _, rows in sorted(blocks.items()))
    if not used:
        return own
    text = _reference_file("cdl").read_text(encoding="utf-8", errors="replace")
    found = {m[1].upper(): m[0] for m in re.finditer(r"(?ims)^\.subckt\s+(\S+).*?^\.ends.*?$", text)}
    return own + "\n" + "\n".join(found[model] for model in sorted(used)) + "\n"


# Devices

def reversed_static_order(device):
    raise ValueError("Unsupported reversed static terminal assignment")


def validate_device(item):
    name, pins, model = item["name"], item.get("pins"), item.get("model")
    if not isinstance(model, str) or model not in MODELS:
        raise ValueError(f"{name}: unsupported device model")
    if model in finished.CELLS:
        finished.load(model)  # Before anyone holds a cell of the layout: a new master replaces those of its library.
    kind, _, terminals, width, length = MODELS[model]
    if (item.get("kind") != kind or not isinstance(pins, dict) or set(pins) != terminals
            or not all(isinstance(n, str) and n for n in pins.values())):
        raise ValueError(f"{name}: invalid model or pin map")
    if type(item.get("m")) is not int or item["m"] < 1:
        raise ValueError(f"{name}: invalid multiplicity")
    nf = item.get("nf", 1)
    if type(nf) is not int or nf < 1 or (nf != 1 and model not in MOS):
        raise ValueError(f"{name}: invalid number of fingers")
    bends, space = item.get("b", 0), item.get("ps", .18)
    if type(bends) is not int or bends < 0 or ((bends or "ps" in item) and model not in RESISTORS):
        raise ValueError(f"{name}: invalid number of bends")
    if type(space) not in (int, float) or not .18 <= space <= 100:
        raise ValueError(f"{name}: invalid space between the bends")
    if bends and model == "RSIL":
        raise ValueError(f"{name}: the PCell rsil has no bends")
    for dim, (lo, hi) in (("w", width), ("l", length)):
        value = item.get(dim)
        if type(value) not in (int, float) or not math.isfinite(value) or round(value, 3) != value:
            raise ValueError(f"{name}: invalid {dim}")
        if dim == "w" and nf > 1:
            if abs(value / nf / .01 - round(value / nf / .01)) > 1e-6:
                raise ValueError(f"{name}: w/ng = {value / nf:g} µm is off the 0.01 µm grid of the PCell")
            value = round(value / nf, 3)
        if not lo <= value <= hi:
            raise ValueError(f"{name}: invalid {dim} = {value:g} µm, the range is {lo:g} – {hi:g} µm")


def wrapper_name(d):
    return "penguin_wrapper"  # No cell has this name. Devices are always the cells of the PDK.


def _parameters(d):
    """The parameters of the PCell, which reads numbers with a unit."""
    model = d["model"]
    given = {"w": f"{d['w']:.6g}u", "l": f"{d['l']:.6g}u"}
    if model in MOS:
        given["ng"] = str(d.get("nf", 1))
    elif model in RESISTORS:
        # The PCell derives one of R, w and l from the two others.
        given["Calculate"] = "R"
        if model != "RSIL":
            given.update(b=str(d.get("b", 0)), ps=f"{d.get('ps', .18):.6g}u")
    elif model == "CAP_CMIM":
        given["Calculate"] = "C"
    return given


def _microns(text):
    match = re.fullmatch(r"\s*([\d.]+(?:e[+-]?\d+)?)\s*([munp]?)\s*", str(text), re.I)
    return float(match[1]) * {"": 1e6, "m": 1e3, "u": 1, "n": 1e-3, "p": 1e-6}[match[2].lower()] if match else None


def _library(name):
    lib = pya.Library.library_by_name(name, SG13G2.name) or pya.Library.library_by_name(name)
    if lib is None:
        raise ValueError(f"The library {name} of the PDK is not loaded")
    return lib


def plain_cell(ly, lib, d):
    """The cell of the PDK for this device."""
    name = MODELS[d["model"]][1]
    if d["model"] in finished.CELLS:
        master, lib = finished.master(d["model"])
        return ly.cell(ly.add_lib_cell(lib, master.cell_index()))
    if d["model"] in CELLS:
        lib = _library(_STDCELLS)
        master = lib.layout().cell(name)
        if master is None:
            raise ValueError(f"{name}: missing from the library {_STDCELLS}")
        return ly.cell(ly.add_lib_cell(lib, master.cell_index()))
    index = lib.layout().pcell_id(name)
    decl = lib.layout().pcell_declaration(index)
    given = _parameters(d)
    known = {p.name for p in decl.get_parameters()}
    if missing := given.keys() - known:
        raise ValueError(f"{name}: the PCell has no parameter {', '.join(sorted(missing))}")
    cell = ly.cell(ly.add_pcell_variant(lib, index, given))
    if cell.bbox().empty():
        raise ValueError(f"Empty PCell {name}")
    found = cell.pcell_parameters_by_name()
    for key in ("w", "l"):
        if abs((_microns(found.get(key)) or 0) - d[key]) > 1e-6:
            raise ValueError(f"{name}: {key} = {d[key]:g} µm is not possible, the PCell would draw {found.get(key)}")
    return cell


def wrapper(ly, lib, d):
    return plain_cell(ly, lib, d)


def may_be_plain(cell, d):
    """By name only. A GDS file read without the library keeps no parameters."""
    return re.fullmatch(re.escape(MODELS[d["model"]][1]) + r"(\$\d+)?", cell.name) is not None


def version(d):
    """Tells the layouts of a finished block apart, which can be saved again while this one is open."""
    return finished.version(d["model"])


def _size(d):
    return (*((k, d[k]) for k in ("model", "w", "l", "nf", "b", "ps") if k in d), ("version", version(d)))


_DBU = .001


@lru_cache(maxsize=512)
def _drawn(size):
    """({layer: region}, {pin: (layer, point)}) of the cell of a device, apart from any open layout."""
    layout = pya.Layout()
    layout.dbu = _DBU
    layout.technology_name = SG13G2.name
    d = dict(size)
    cell = plain_cell(layout, None if d["model"] in CELLS else _library(SG13G2.library), d)
    masks = {}
    for name, pair in SG13G2.layers.items():
        index = layout.find_layer(*pair)
        if index is not None and not (region := pya.Region(cell.begin_shapes_rec(index)).merged()).is_empty():
            masks[name] = region
    if d["model"] in finished.CELLS:
        return masks, finished.pins(cell)
    pins, index = {}, layout.find_layer(*SG13G2.labels["M1"])
    if d["model"] in CELLS and index is not None:
        walk = cell.begin_shapes_rec(index)
        while not walk.at_end():
            if walk.shape().is_text():
                pins.setdefault(walk.shape().text_string, ("M1", (walk.trans() * walk.shape().text).trans.disp.to_p()))
            walk.next()
    return masks, pins


def cell_box(d):
    box = pya.Box()
    for region in _drawn(_size(d))[0].values():
        box += region.bbox()
    return box


def _finger_names(count):
    return ["SD"[i % 2] + (f"[{i // 2}]" if i > 1 else "") for i in range(count + 1)]


def _by_place(region):
    return sorted((p.bbox() for p in region.each_merged()), key=lambda b: (b.left, b.bottom))


def _on_grid(x, y):
    step = SG13G2.grid(_DBU)
    return pya.Point(round(x / step) * step, round(y / step) * step)


def _locate(model, masks):
    """{terminal: (layer, point)} of a cell of the PDK, from its shapes in nm."""
    center = lambda box: _on_grid(box.center().x, box.center().y)
    nothing = pya.Region()
    if model in MOS:
        active, metal = masks.get("Activ", nothing), _by_place(masks.get("M1", nothing))
        gates = _by_place(masks.get("GatPoly", nothing))
        if len(metal) != len(gates) + 1 or active.is_empty():
            return {}
        result = {name: ("M1", center(box)) for name, box in zip(_finger_names(len(gates)), metal)}
        span = active.bbox()
        for i, box in enumerate(gates):
            # At the end of the gate, on the side where the other transistor of a gate usually is.
            y = (span.bottom + box.bottom) / 2 if model in _P else (span.top + box.top) / 2
            result["G" + (f"[{i}]" if i else "")] = "GatPoly", _on_grid(box.center().x, y)
        # The body is the well around the channel, or the substrate that every P+ tap reaches.
        result["B"] = ("NWell", center(gates[0])) if model in _P else (SUBSTRATE, pya.Point())
        return result
    if model in RESISTORS:
        metal = _by_place(masks.get("M1", nothing))
        if len(metal) != 2:
            return {}
        return {"P": ("M1", center(metal[0])), "M": ("M1", center(metal[1])), "BN": (SUBSTRATE, pya.Point())}
    if model == "CAP_CMIM":
        top, bottom = masks.get("TM1", nothing), masks.get("M5", nothing)
        if top.is_empty() or bottom.is_empty():
            return {}
        box = bottom.bbox()
        return {"c0": ("TM1", center(top.bbox())), "c1": ("M5", _on_grid(box.center().x, box.bottom + 300))}
    metal = masks.get("M1", nothing)
    if metal.is_empty():
        return {}
    pin = "M1", center(metal.bbox())
    return ({"d0": (SUBSTRATE, pya.Point()), "d1": pin} if model == "DANTENNA" else
            {"d0": pin, "d1": ("NWell", center(metal.bbox()))})


def points(device, dbu):
    """The names of all terminals. Without the libraries nothing is known of their places."""
    return dict.fromkeys(plain_names(device), pya.Point())


def plain_names(device):
    model = device["model"]
    if model not in MOS:
        return SPICE_TERMINALS[model]
    nf = device.get("nf", 1)
    return (*_finger_names(nf), *("G" + (f"[{i}]" if i else "") for i in range(nf)), "B")


def plain_points(d, dbu):
    """Terminals of the cell as {name: (layer, point)}. Each finger has its own gate."""
    masks, pins = _drawn(_size(d))
    if d["model"] in CELLS:
        found = {name: pins[name] for name in SPICE_TERMINALS[d["model"]] if name in pins}
    else:
        found = _locate(d["model"], masks)
    if missing := set(plain_names(d)) - found.keys():
        raise ValueError(f"{MODELS[d['model']][1]}: no terminal {', '.join(sorted(missing))} in the cell of the PDK")
    return {name: (layer, point.to_dtype(_DBU).to_itype(dbu)) for name, (layer, point) in found.items()}


def terminal_region_count(device, points):
    return len(points)


def measured(masks, d, dbu):
    """This device with the size that its cell really has, or None if that is not clear."""
    def one(region):
        boxes = {(p.bbox().width(), p.bbox().height()) for p in region.each_merged()}
        return next(iter(boxes)) if len(boxes) == 1 and region.non_rectangles().is_empty() else None

    model, um = d["model"], lambda n: round(n * dbu, 6)
    if model in MOS and {"GatPoly", "Activ"} <= masks.keys():
        gates = masks["GatPoly"] & masks["Activ"]
        if size := one(gates):
            count = gates.count()
            result = dict(d, w=um(size[1] * count), l=um(size[0]))
            result.pop("nf", None)
            return dict(result, nf=count) if count > 1 or "nf" in d else result
    if model in RESISTORS and "b" not in d and "PolyRes" in masks and (size := one(masks["PolyRes"])):
        return dict(d, w=um(size[0]), l=um(size[1]))
    if model == "CAP_CMIM" and "MIM" in masks and (size := one(masks["MIM"])):
        return dict(d, w=um(size[0]), l=um(size[1]))
    return None


def body_tie(region):
    """A point on a substrate tap, given the drawn masks. All of them share one substrate."""
    return min((p.point_hull(0) for p in active_roles(region)["PTAP"].each_merged()), default=None)


def pcell_landings(cell):
    """Terminals of a PCell that belongs to no schematic."""
    lib = cell.library()
    if lib is None or lib.name() != SG13G2.library:
        return {}
    model = next((m for m, spec in _DEVICES.items() if spec[1] == cell.pcell_name()), None)
    layout = cell.layout()
    if model is None or abs(layout.dbu - _DBU) > 1e-9:
        return {}
    masks = {}
    for name in ("Activ", "GatPoly", "M1"):
        index = layout.find_layer(*SG13G2.layers[name])
        if index is not None:
            masks[name] = pya.Region(cell.begin_shapes_rec(index)).merged()
    return {name: point for name, (layer, point) in _locate(model, masks).items() if layer == PORT_LAYER}


def role_guidance(role):
    return {"PTAP": "Keep the whole substrate tap (Activ with pSD) outside NWell",
            "NTAP": "Keep the whole well tap (Activ without pSD) inside NWell",
            "PSD": "Keep the whole P+ diffusion inside NWell and clear of other gates",
            }.get(role, "Keep the whole N+ diffusion outside NWell and clear of other gates")


def device_roles(layer):
    return active_roles(layer)


def check_device_contacts(device, geometry):
    """What each cell of the PDK has to keep: its contacts, and an area that no other device uses."""
    model = device["model"]
    if model in CELLS:
        return
    if model in MOS:
        for name, (layer, point) in plain_points(device, geometry.dbu).items():
            if layer == "M1":
                geometry.require(name, point, "M1", "Cont", "Activ", subtract="GatPoly")
        geometry.exclusive("G", "GatPoly", geometry.layer("GatPoly") & geometry.layer("Activ"))
    elif model in RESISTORS:
        geometry.exclusive("P", "PolyRes", geometry.layer("PolyRes"))
    elif model == "CAP_CMIM":
        geometry.exclusive("c1", "MIM", geometry.layer("MIM"))


def extract_static(device, geometry, reverse=False):
    geometry.fail("G", "a drawn device cannot be taken for one of the schematic. Place the PCell")


def static_pin_names(device, reverse):
    return plain_names(device)


toolbar = rings.menu


# First placement

def _turned(item):
    mirror = item.get("mirror", False)
    return pya.Trans((2 * mirror - item.get("rotation", 0)) % 4, mirror, 0, 0)


def plan(project, units, ports):
    """NMOS in a row, PMOS above and the rest below. The user moves them from there."""
    gap, rows = 2., {"n": [], "p": [], "other": []}
    for uid, device, _ in units:
        model = device["model"]
        box = (_turned(device) * cell_box(device)).to_dtype(_DBU)
        rows["other" if model not in MOS else "p" if model in _P else "n"].append((uid, box))
    height = max((box.height() for _, box in rows["n"]), default=0)
    place = lambda um: round(round(um / .005) * .005, 6)
    right = 0
    for kind, y in (("n", 0), ("p", height + 2 * gap), ("other", -2 * gap)):
        x = 0
        for uid, box in rows[kind]:
            bottom = y - box.top if kind == "other" else y - box.bottom
            yield uid, place(x - box.left), place(bottom)
            x += box.width() + gap
        right = max(right, x)
    left = {"ipin": -2 * gap, "iopin": -2 * gap, "opin": right + gap}
    count = dict.fromkeys(left, 0)
    for uid, port in ports:
        kind = port["kind"]
        side = "opin" if kind == "opin" else "ipin"
        yield uid, place(left[kind]), place(count[side])
        count[side] += 1
