# SPDX-License-Identifier: GPL-3.0-or-later
# Part of the Watchdog-IHP-SG13G2 repository, 2026-12-30.
"""Guard rings around the selection: a P+ ring on the substrate, or an N well with its N+ ring.

The ring is a PCell. Q changes its size, and one Undo takes it away.
"""
from .sg13g2 import SG13G2, V
from .tech import pya

LIBRARY, NAME = "wd_rings", "guard_ring"
SUBSTRATE, WELL = "P+ ring (substrate)", "N well with N+ ring"
WIDTH = .3  # µm of Activ and M1, as in the closed blocks.
GAP = .6  # µm from the selection to the ring
_CUT, _PITCH = V["Cnt_a"], .36  # Cont and its pitch. Cnt.b asks for 0.34.
_WELL = {False: .31, True: V["NW_e1"]}  # N well around the N+ ring, and the same next to 3.3 V devices
_IMPLANT = .1  # pSD around the P+ ring
_libraries = []


def _frame(inner, width):
    return pya.Region(inner.enlarged(width)) - pya.Region(inner)


def _row(low, high):
    """Centres of contacts from low to high, both included, at the pitch or a little more."""
    count = max(1, int((high - low) / _PITCH + 1e-6))
    return [low + (high - low) * i / count for i in range(count + 1)]


class _Ring(pya.PCellDeclaration):
    def get_parameters(self):
        kind = pya.PCellParameterDeclaration("kind", pya.PCellParameterDeclaration.TypeString, "Ring", SUBSTRATE)
        kind.choice_descriptions, kind.choice_values = [SUBSTRATE, WELL], [SUBSTRATE, WELL]
        number = lambda name, text, value: pya.PCellParameterDeclaration(name, pya.PCellParameterDeclaration.TypeDouble,
                                                                         text, value)
        result = [kind, number("w", "Inner width", 5.), number("h", "Inner height", 5.), number("t", "Ring width", WIDTH),
                  pya.PCellParameterDeclaration("hv", pya.PCellParameterDeclaration.TypeBoolean, "Around 3.3 V devices", False)]
        for p in result[1:4]:
            p.unit = "µm"
        return result

    def display_text(self, parameters):
        return f"{NAME} {parameters[1]:g} x {parameters[2]:g}"

    def coerce_parameters(self, layout, parameters):
        kind, w, h, t, hv = parameters
        grid = lambda um: round(round(um / .01) * .01, 6)  # Both halves stay on the grid of 0.005 µm.
        return [kind, max(.5, grid(w)), max(.5, grid(h)), max(WIDTH, grid(t)), hv]

    def produce(self, layout, layers, parameters, cell):
        kind, w, h, t, hv = parameters
        inner = pya.DBox(0, 0, w, h)
        put = lambda name, region: cell.shapes(layout.layer(*SG13G2.layers[name])).insert(region)
        box = inner.to_itype(layout.dbu)
        um = lambda value: round(value / layout.dbu)
        ring = _frame(box, um(t))
        put("Activ", ring)
        put("M1", ring)
        if kind == WELL:
            put("NWell", pya.Region(box.enlarged(um(t + _WELL[bool(hv)]))))
        else:
            put("pSD", pya.Region(box.enlarged(um(t + _IMPLANT))) - pya.Region(box.enlarged(-um(_IMPLANT))))
        cuts, half = cell.shapes(layout.layer(*SG13G2.layers["Cont"])), _CUT / 2
        near, step = t / 2, lambda value: round(value / .005) * .005

        def cut(x, y):
            x, y = step(x), step(y)
            cuts.insert(pya.DBox(x - half, y - half, x + half, y + half).to_itype(layout.dbu))

        for x in _row(-near, w + near):
            cut(x, -near)
            cut(x, h + near)
        for y in _row(-near, h + near)[1:-1]:
            cut(-near, y)
            cut(w + near, y)


def install():
    if _libraries:
        return
    library = pya.Library()
    library.description = "Guard rings of the project"
    library.technology = SG13G2.name
    library.layout().register_pcell(NAME, _Ring())
    library.register(LIBRARY)
    _libraries.append(library)


def _selected(view, top):
    """The box of what is selected, by its drawn layers, and whether 3.3 V devices are in it."""
    layout, box, high = top.layout(), pya.Box(), False
    drawn = {name: index for name, pair in SG13G2.layers.items() if (index := layout.find_layer(*pair)) is not None}
    for item in view.each_object_selected():
        if item.is_cell_inst():
            inst = item.inst()
            for t in inst.cell_inst.each_cplx_trans():
                for name, index in drawn.items():
                    part = inst.cell.bbox_per_layer(index).transformed(item.source_trans() * t)
                    box += part
                    high = high or name == "ThickGateOx" and not part.empty()
        elif item.layer in drawn.values():
            box += item.shape.bbox().transformed(item.source_trans())
    return box, high


def draw(panel, kind):
    ed = panel.require()
    view, top = ed.view, ed.top
    panel.cancel()
    box, high = _selected(view, top)
    if box.empty():
        raise ValueError("Select what the ring shall enclose, then press Ring")
    # The box includes the wells, so also the next well keeps its distance from the ring.
    gap = pya.InputDialog.ask_double_ex("Guard ring", "Distance from the selection to the ring (µm)", draw.gap, 0., 50., 3)
    if gap is None:
        return
    draw.gap = gap
    place(view, top, box, kind, gap, high)
    panel.say(f"{kind}: connect it to {'VDD' if kind == WELL else 'VSS'}. Q changes its size")


draw.gap = GAP


def place(view, top, box, kind, gap, high=False):
    layout, step = top.layout(), 10
    margin = round(gap / layout.dbu / step) * step
    left, bottom = (box.left - margin) // step * step, (box.bottom - margin) // step * step
    size = [-(-(high_side + margin - low) // step) * step * layout.dbu for high_side, low in
            ((box.right, left), (box.top, bottom))]
    library = pya.Library.library_by_name(LIBRARY, SG13G2.name) or pya.Library.library_by_name(LIBRARY)
    view.transaction("Create guard ring")
    try:
        cell = layout.add_pcell_variant(library, library.layout().pcell_id(NAME),
                                        {"kind": kind, "w": size[0], "h": size[1], "t": WIDTH, "hv": high})
        return top.insert(pya.CellInstArray(cell, pya.Trans(left, bottom)))
    finally:
        view.commit()


def menu(toolbar):
    """Items below the button Ring."""
    drop = toolbar._drop("penguin_ring", "Ring", "Guard ring around the selection")
    for name, kind, title in (("substrate", SUBSTRATE, "P+ ring to the substrate…"), ("well", WELL, "N well with N+ ring…")):
        toolbar._item(title, drop, name, title, lambda kind=kind: draw(toolbar.panel, kind))
