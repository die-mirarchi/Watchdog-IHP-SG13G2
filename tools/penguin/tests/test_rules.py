# SPDX-License-Identifier: GPL-3.0-or-later
# Part of the Watchdog-IHP-SG13G2 repository, 2026-12-29.
"""The live rules of SG13G2 against the official DRC. Batch, see correr.sh.

1. The closed blocks, which pass the official DRC, have no live violation either.
2. The seeded cases of verification/layout/test_drc_vivo.py, also two wide lines side by side, which the deck misses.
3. Copies of the blocks with one random change each (moved, larger, smaller, new shape): the live check marks the same
   copies as the official deck. -rd seed=, -rd count= and -rd blocks= choose others.
"""
import collections
import json
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import tempfile
import traceback

import pya
from penguin import editor, verify
from penguin.sg13g2 import SG13G2

ROOT = Path(__file__).resolve().parents[1]
BLOCKS = ROOT.parents[1] / "design/blocks"
CLOSED = {"schmitt": "schmitt", "bias": "bias", "one_bit": "counter_bit", "comp_inf": "comparator",
          "comp_sup": "comparator", "WDI_INPUT": "wd_input", "wd_reset_sync": "por", "counter17": "counter_bit",
          "wd_oscillater": "oscillator", "wd_clkmon": "clkmon"}
# What the live check leaves to the DRC button: latch-up, antenna, fill, slits, pins and the marker of high resistors.
LATER = re.compile(r"LU|Ant|.*Fil|AFil|GFil|Slt|Pin|Rhi|Rppd|Rsil")
DEFAULTS = Path(os.environ["PDKPATH"]) / "libs.tech/klayout/tech/drc/rule_decks/sg13g2_tech_default.json"
APART = 12000  # nm between two copies
DRAWN = {tuple(pair): layer for layer, pair in SG13G2.layers.items()}


def read(name):
    layout = pya.Layout()
    layout.read(str(BLOCKS / CLOSED[name] / "layout" / f"{name}.gds"))
    layout.technology_name = "sg13g2"
    return layout, layout.cell(name) or layout.top_cells()[0]


def live(top):
    return editor.snapshot(top, None).report(drc=True)


def changed(region, rng):
    """One polygon of the layer moved, larger, smaller, with a step, or with a new neighbour."""
    polygons = list(region.each())
    one = rng.choice(polygons)
    rest = pya.Region([p for p in polygons if p != one])
    step, kind, box = rng.choice([1, 2, 4, 8, 16, 30, 60]) * 5, rng.choice("move grow shrink edge add".split()), one.bbox()
    if kind == "move":
        rest.insert(one.moved(*rng.choice([(step, 0), (-step, 0), (0, step), (0, -step)])))
    elif kind in ("grow", "shrink"):
        rest += pya.Region(one).sized(step if kind == "grow" else -min(step, 60), 0, 2)
    else:
        rest.insert(one)
        if kind == "edge":
            rest.insert(pya.Box(box.right, box.bottom, box.right + step, box.bottom + max(5, box.height() // 10 * 5)))
        else:
            size = rng.choice([100, 160, 200, 400]), rng.choice([100, 160, 200, 400])
            rest.insert(pya.Box(box.right + step, box.bottom, box.right + step + size[0], box.bottom + size[1]))
    return rest.merged(), f"{kind} {step / 1000:g} µm"


def mutants(count, blocks, rng):
    out = pya.Layout()
    out.technology_name = "sg13g2"
    top, tiles, x, y, row = out.create_cell("MUT"), [], 0, 0, 0
    sources = {name: read(name) for name in blocks}
    for _ in range(count):
        name = rng.choice(blocks)
        layout, cell = sources[name]
        regions = {}
        for index in layout.layer_indexes():
            info = layout.get_info(index)
            regions[info.layer, info.datatype] = pya.Region(cell.begin_shapes_rec(index)).merged()
        layer = rng.choice([k for k, r in regions.items() if k in DRAWN and not r.is_empty()])
        regions[layer], what = changed(regions[layer], rng)
        box = cell.bbox()
        if x and x + box.width() > 1200000:
            x, y, row = 0, y + row + APART, 0
        shift = pya.Vector((x - box.left) // 5 * 5, (y - box.bottom) // 5 * 5)
        for pair, region in regions.items():
            top.shapes(out.layer(*pair)).insert(region.moved(shift))
        tiles.append((box.moved(shift).enlarged(APART // 2), f"{name} · {DRAWN[layer]} {what}"))
        x, row = x + box.width() + APART, max(row, box.height())
    return out, top, tiles


def official(top, folder):
    gds, report = Path(folder) / "mutants.gds", Path(folder) / "drc.lyrdb"
    top.layout().write(str(gds))
    done = subprocess.run(["python3", str(ROOT / "decks.py"), "drc", f"input={gds}", f"top_cell={top.name}",
                           f"report={report}"], env=verify.verifier_env(), capture_output=True, text=True)
    if done.returncode:
        raise RuntimeError(done.stdout[-2000:] + done.stderr[-2000:])
    db = pya.ReportDatabase("")
    db.load(str(report))
    for item in db.each_item():
        for value in item.each_value():
            shape = next((getattr(value, k)() for k in ("box", "polygon", "edge", "edge_pair")
                          if getattr(value, "is_" + k)()), None)
            if shape is not None:
                box = shape if isinstance(shape, pya.DBox) else shape.bbox()
                yield db.category_by_id(item.category_id()).name(), box.to_itype(top.layout().dbu)


def compare(seed, count, blocks):
    out, top, tiles = mutants(count, blocks, random.Random(seed))
    with tempfile.TemporaryDirectory() as folder:
        marks = {"live": [(v.rule, v.box) for v in live(top)], "official": list(official(top, folder))}
    found = {side: collections.defaultdict(set) for side in marks}
    for side, items in marks.items():
        for rule, box in items:
            if side == "official" and LATER.match(rule):
                continue
            tile = next((i for i, (area, _) in enumerate(tiles) if area.contains(box.center())), None)
            found[side][tile].add(rule)
    missed, extra = (sorted(set(found[a]) - set(found[b])) for a, b in (("official", "live"), ("live", "official")))
    print(f"seed {seed}: {count} copies, {len(found['official'])} with an official violation, "
          f"{len(missed)} missed live, {len(extra)} only live")
    for side, places in (("official", missed), ("live", extra)):
        for tile in places:
            print("  only", side, tiles[tile][1] if tile is not None else "between the copies", sorted(found[side][tile]))
    return not missed and not extra


def seeded():
    """The seeded file has one case in each tile of 40 µm. The names and the expected rules come from its script."""
    script = ROOT.parents[1] / "verification/layout/test_drc_vivo.py"
    source = script.read_text(encoding="utf-8")
    space = {"R": json.loads(DEFAULTS.read_text(encoding="utf-8"))["drc_rules"]}
    space["R"] = {k: float(v) for k, v in space["R"].items() if str(v).replace(".", "", 1).isdigit()}
    exec(source[source.index("PASO, FILA"):source.index("\nok = True")], space)
    cases, step, row = list(space["casos"]()), space["PASO"], space["FILA"]
    layout = pya.Layout()
    layout.technology_name = "sg13g2"
    top = layout.create_cell("SEEDED")
    for i, (_, _, boxes) in enumerate(cases):
        for number, *box in boxes:
            top.shapes(layout.layer(number, 0)).insert(pya.Box(*box).moved(i % row * step, i // row * step))
    found = collections.defaultdict(set)
    for fault in live(top):
        at = fault.box.center()
        found[round((at.x - 5000) / step) + row * round((at.y - 5000) / step)].add(fault.rule)
    wrong = [(name, sorted(want), sorted(found[i])) for i, (name, want, _) in enumerate(cases)
             if not want <= found[i] or found[i] and not want]
    print(f"seeded: {len(cases) - len(wrong)} of {len(cases)} right", *wrong, sep="\n  ")
    return not wrong


def main():
    blocks = globals().get("blocks", "").split(",") if globals().get("blocks") else sorted(CLOSED)
    good = True
    if "seed" not in globals():
        for name in blocks:
            layout, top = read(name)
            rules = collections.Counter(v.rule for v in live(top))
            print(f"{name}: {dict(rules) or 'clean'}")
            good &= not rules
        return good & seeded()
    return compare(int(seed), int(globals().get("count", 30)), blocks)


code = 1
try:
    code = 0 if main() else 1
except Exception:
    traceback.print_exc(file=sys.stdout)
sys.stdout.flush()
os._exit(code)
