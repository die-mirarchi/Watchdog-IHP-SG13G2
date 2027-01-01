# SPDX-License-Identifier: GPL-3.0-or-later
# Part of the Watchdog-IHP-SG13G2 repository, 2026-12-31.
"""Bind the devices of an existing layout to a schematic, by the instance names that the scripts of the project write.

These scripts keep the name of the schematic in property 1. The pieces of a resistor are R1.1, R1.2, ... there and
R1[1], R1[2], ... here. Dummies have other names, such as R1.D, and stay as they are.
"""
from collections import Counter
from pathlib import Path
import re

from . import editor, schematic, staging
from .tech import pya

NAME = 1  # GDS property


def _named(top, units):
    """({uid: instance}, {device: pieces that the schematic does not have})"""
    found, pieces = {}, Counter()
    whole = {d["name"] for _, d, _ in units.values()}
    for inst in top.each_inst():
        name = str(inst.property(NAME) or "")
        piece = re.fullmatch(r"(.+)\.(\d+)", name)
        label = name if name in units else f"{piece[1]}[{piece[2]}]" if piece else ""
        if label not in units:
            if piece and piece[1] in whole:
                pieces[piece[1]] += 1
            continue
        uid = units[label][0]
        if uid in found:
            raise ValueError(f"{name}: two instances have this name")
        found[uid] = inst
    return found, pieces


def _ports(top, project):
    """Put a port on the label of its net, if the layout already has one on the layer of the ports."""
    index = top.layout().find_layer(*schematic._PIN)
    if index is None:
        return
    ids = {schematic._uid(p["name"], "port"): p["net"] for p in project["ports"]}
    places = {s.text_string: s.text.trans.disp for s in top.shapes(index).each(pya.Shapes.STexts)
              if s.property(schematic._ID) not in ids}
    for layer in top.layout().layer_indexes():
        for shape in list(top.shapes(layer).each()):
            net = ids.get(shape.property(schematic._ID))
            if net in places:
                if shape.is_text():
                    shape.text = pya.Text(net, pya.Trans(places[net]))
                else:
                    shape.box = shape.bbox().moved(places[net] - (shape.bbox().center() - pya.Point()))


def bind(top, project):
    """The number of devices found in the layout, and the names of those that were added."""
    if top.name != project["cell"]:
        raise ValueError(f"The layout is {top.name} and the schematic is {project['cell']}")
    if schematic._instances(top, {**project, "devices": [], "blocks": []}, unbound=[]):
        raise ValueError("This layout is already linked. Use Update")
    units = {label: (uid, d, label) for uid, d, label in schematic._devices(project)}
    found, pieces = _named(top, units)
    if pieces:
        raise ValueError("The layout has these resistors in pieces. In Xschem add "
                         + ", ".join(f"tramos={n} to {name}" for name, n in sorted(pieces.items())))
    if not found:
        raise ValueError("No instance of this layout has the name of a device in property 1")
    wrong = [label for uid, d, label in units.values() if uid in found
             and not (schematic.is_plain(found[uid], d) and schematic.matches_plain(found[uid].cell, d))]
    if wrong:
        raise ValueError("Not the device of the schematic: " + ", ".join(sorted(wrong)))
    for uid, inst in found.items():
        inst.set_property(schematic._ID, uid)
    schematic.apply(top, project)
    added = [uid for uid, _, _ in units.values() if uid not in found]
    staging.stage(top, project, [*added, *(schematic._uid(b["name"], "block") for b in project.get("blocks", ()))])
    _ports(top, project)
    return len(found), sorted(label for uid, _, label in units.values() if uid not in found)


def link(panel, path=None):
    view = panel.window.current_view()
    if view is None or not view.active_cellview().is_valid():
        raise ValueError("Open the layout with File > Open first")
    if any(ed.view == view and ed.project for ed in panel.editors):
        raise ValueError("This layout is already linked. Use Update")
    panel.cancel()
    cv = view.active_cellview()
    if path is None:
        layout = Path(cv.filename() or ".")
        beside = layout.parents[1] / "schematic" / f"{cv.cell.name}.sch" if layout.parent.name == "layout" else layout.parent
        path = str(pya.FileDialog.get_open_file_name("Schematic of this layout", str(beside), "Xschem (*.sch)"))
        if not path:
            return
    project = schematic.read(path)
    panel.adopt_technology(view, cv)
    view.transaction("Link to schematic")
    try:
        found, added = bind(cv.cell, project)
    except BaseException:
        view.commit()
        panel.window.menu().action("edit_menu.undo").trigger()
        raise
    view.commit()
    view.clear_transactions()  # Undo would take the names away, but not the schematic.
    panel.add_editor(view, cv.cell, project, fit=False)
    panel.say(f"{found} devices linked" + (f" · to be placed: {', '.join(added)}" if added else "") + ". File > Save keeps the link")
