#  SPDX-License-Identifier: GPL-3.0-or-later AND Apache-2.0
#  Port of KLayout Penguin to IHP SG13G2, part of the Watchdog-IHP-SG13G2 repository, 2026-12-29.
#
#  The rule names, the layer numbers and the conditions follow the KLayout DRC decks of the
#  IHP Open PDK (libs.tech/klayout/tech/drc, Copyright 2024-2026 IHP PDK Authors, Apache-2.0).
#  The deck is not included. The values are read from its sg13g2_tech_default.json when this
#  module loads, so the checks while drawing and the official DRC always use the same numbers.
"""IHP SG13G2: layers, connectivity and the rules that are judged while drawing.

The official deck stays the reference, see verify.py. Each check here calls the same KLayout operation as the
deck. Lengths are in micrometres. Only the official DRC judges these, which need the finished block or belong
to layers that nobody draws by hand: antenna (Ant), latch-up (LU), density, fill (Fil), slits (Slt), pins (Pin),
the markers of the resistors (Rsil, Rppd, Rhi, apart from Rsil.b), NBuLay, bipolar transistors, pads and seal ring.
"""
from functools import cached_property
import hashlib
import json
import os
from pathlib import Path

from .tech import (Cover, ProcessRules, Reads, Technology, Violation, detached, eroded, in_place_order, pya,
                   same_polygons)

FOLDER = "ihp-sg13g2"  # Of the PDK below PDK_ROOT, and the value of the variable PDK.
KLAYOUT = "libs.tech/klayout/tech"


def _values():
    path = Path(os.environ.get("PDK_ROOT", "/foss/pdks"), FOLDER, KLAYOUT, "drc/rule_decks/sg13g2_tech_default.json")
    return {name: float(value) for name, value in json.loads(path.read_text(encoding="utf-8"))["drc_rules"].items()
            if isinstance(value, (int, float, str)) and str(value).replace(".", "", 1).isdigit()}


V = _values()
LAYERS = {"Activ": (1, 0), "GatPoly": (5, 0), "Cont": (6, 0), "nSD": (7, 0), "pSD": (14, 0), "NWell": (31, 0),
          "ThickGateOx": (44, 0), "SalBlock": (28, 0), "EXTBlock": (111, 0), "PolyRes": (128, 0), "RES": (24, 0),
          "M1": (8, 0), "V1": (19, 0), "M2": (10, 0), "V2": (29, 0), "M3": (30, 0), "V3": (49, 0), "M4": (50, 0),
          "V4": (66, 0), "M5": (67, 0), "TV1": (125, 0), "TM1": (126, 0), "TV2": (133, 0), "TM2": (134, 0),
          "MIM": (36, 0), "Vmim": (129, 0)}
# Texts of the pins, on the purpose "text" of each metal. The LVS deck reads them there.
LABELS = {k: (LAYERS[k][0], 25) for k in ("M1", "M2", "M3", "M4", "M5", "TM1", "TM2")}
METALS = tuple(LABELS)
THIN = METALS[:5]
VIAS = {"V1": ("M1", "M2"), "V2": ("M2", "M3"), "V3": ("M3", "M4"), "V4": ("M4", "M5"),
        "TV1": ("M5", "TM1"), "TV2": ("TM1", "TM2")}


def _metal(layer, letter, default=None):
    """The value of a rule of a thin metal. M2 to M5 share the ones of Mn."""
    return V.get(f"{layer}_{letter}", V.get(f"Mn_{letter}", default) if layer != "M1" else default)


def _cut(layer, letter):
    return V.get(f"{layer}_{letter}", V.get(f"Vn_{letter}"))


# How far each metal reaches past a cut: on all sides, and at the ends of a line.
ENCLOSURES = {("Cont", "M1"): (V["M1_c"], V["M1_c1"], "M1.c", "M1.c1"),
              ("V1", "M1"): (V["V1_c"], V["V1_c1"], "V1.c", "V1.c1"),
              ("V1", "M2"): (_metal("M2", "c"), .05, "M2.c", "M2.c1"),
              ("V2", "M2"): (_cut("V2", "c"), _cut("V2", "c1"), "V2.c", "V2.c1"),
              ("V2", "M3"): (_metal("M3", "c"), .05, "M3.c", "M3.c1"),
              ("V3", "M3"): (_cut("V3", "c"), _cut("V3", "c1"), "V3.c", "V3.c1"),
              ("V3", "M4"): (_metal("M4", "c"), .05, "M4.c", "M4.c1"),
              ("V4", "M4"): (_cut("V4", "c"), _cut("V4", "c1"), "V4.c", "V4.c1"),
              ("V4", "M5"): (_metal("M5", "c"), .05, "M5.c", "M5.c1"),
              ("TV1", "M5"): (V["TV1_c"], None, "TV1.c", ""), ("TV1", "TM1"): (V["TV1_d"], None, "TV1.d", ""),
              ("TV2", "TM1"): (V["TV2_c"], None, "TV2.c", ""), ("TV2", "TM2"): (V["TV2_d"], None, "TV2.d", "")}

WIDTHS = {**{k: (_metal(k, "a"), _metal(k, "b")) for k in THIN},
          "TM1": (V["TM1_a"], V["TM1_b"]), "TM2": (V["TM2_a"], V["TM2_b"]),
          **{k: (_cut(k, "a"), _cut(k, "b")) for k in ("V1", "V2", "V3", "V4")},
          "TV1": (V["TV1_a"], V["TV1_b"]), "TV2": (V["TV2_a"], V["TV2_b"]),
          "Cont": (V["Cnt_a"], V["Cnt_b"]), "GatPoly": (V["Gat_a"], V["Gat_b"])}
# (code, width, code, space) of the layers that only devices use.
DEVICE_SIZES = {"Activ": ("Act.a", V["Act_a"], "Act.b", V["Act_b"]), "NWell": ("NW.a", V["NW_a"], "NW.b", V["NW_b"]),
                "pSD": ("pSD.a", V["pSD_a"], "pSD.b", V["pSD_b"]),
                "ThickGateOx": ("TGO.f", V["TGO_f"], "TGO.e", V["TGO_e"]),
                "SalBlock": ("Sal.a", V["Sal_a"], "Sal.b", V["Sal_b"]),
                "EXTBlock": ("EXTB.a", V["EXTB_a"], "EXTB.b", V["EXTB_b"]),
                "MIM": ("MIM.a", V["Mim_a"], "MIM.b", V["Mim_b"])}
AREAS = {**{k: (k + ".d", _metal(k, "d")) for k in THIN}, "Activ": ("Act.d", V["Act_d"]),
         "GatPoly": ("Gat.e", V["Gat_e"]), "pSD": ("pSD.k", V["pSD_k"]), "MIM": ("MIM.f", V["Mim_f"])}
HOLES = {"Activ": ("Act.e", V["Act_e"]), "pSD": ("pSD.l", V["pSD_l"])}
_GRID_UM = .005
MAX_L = 10  # µm. Rule of this project for every MOS, also the limit of the models. No official rule checks it.

# What a layer can line up with or stop at: (rule, relation, distance, mask), see ProcessRules.snap_limits().
_SNAP = {
    "GatPoly": (("Gat.b", "space", V["Gat_b"], "GatPoly"), ("Gat.d", "space", V["Gat_d"], "Activ"),
                ("Cnt.d", "cover", V["Cnt_d"], "PolyCont")),
    "Activ": (("Act.b", "space", V["Act_b"], "Activ"), ("Gat.d", "space", V["Gat_d"], "GatPoly"),
              ("Cnt.c", "cover", V["Cnt_c"], "Cont"), ("NW.f", "space", V["NW_f"], "NWell")),
    "Cont": (("Cnt.b", "space", V["Cnt_b"], "Cont"), ("M1.c1", "inside", V["M1_c1"], "M1"),
             ("Cnt.d", "inside", V["Cnt_d"], "GatPoly"), ("Cnt.c", "inside", V["Cnt_c"], "Activ"),
             ("Cnt.f", "space", V["Cnt_f"], "GatPoly")),
    "NWell": (("NW.b", "space", V["NW_b"], "NWell"), ("NW.c", "cover", V["NW_c"], "PActiv"),
              ("NW.e", "cover", V["NW_e"], "NActiv"), ("NW.d", "space", V["NW_d"], "NActiv"),
              ("NW.f", "space", V["NW_f"], "PActiv")),
    "pSD": (("pSD.b", "space", V["pSD_b"], "pSD"), ("pSD.d", "space", V["pSD_d"], "NActiv"),
            ("pSD.c", "cover", V["pSD_c"], "Activ"), ("pSD.i", "cover", V["pSD_i"], "PGate"),
            ("pSD.j", "space", V["pSD_j"], "NGate")),
    "ThickGateOx": (("TGO.e", "space", V["TGO_e"], "ThickGateOx"), ("TGO.a", "cover", V["TGO_a"], "Activ"),
                    ("TGO.b", "space", V["TGO_b"], "ActivLV")),
    "MIM": (("MIM.b", "space", V["Mim_b"], "MIM"), ("MIM.c", "inside", V["Mim_c"], "M5")),
}
for _cut_layer, (_low, _high) in VIAS.items():
    _SNAP[_cut_layer] = ((_cut_layer + ".b", "space", WIDTHS[_cut_layer][1], _cut_layer),)
for _key, (_all, _end, _code, _cap) in ENCLOSURES.items():
    _reach = (_cap, "cover", _end, _key[0]) if _end else (_code, "cover", _all, _key[0])
    _SNAP[_key[1]] = _SNAP.get(_key[1], ((_key[1] + ".b", "space", WIDTHS[_key[1]][1], _key[1]),)) + (_reach,)
    if _key[0] != "Cont":
        _SNAP[_key[0]] += ((_reach[0], "inside", _reach[2], _key[1]),)

# Masks that are a part of a drawn layer. The names appear in _SNAP and move_spacings().
_PARTS_OF = {"NActiv": "Activ", "PActiv": "Activ", "ActivLV": "Activ", "NTran": "Activ", "PTie": "Activ",
             "NTranHV": "Activ", "NGate": "GatPoly", "PGate": "GatPoly", "PolyCont": "Cont"}


def _reads(layers):
    """A deck passes masks by name. A dictionary does so too, but this also finds a layer that is not drawn."""
    return layers.__getitem__


def _gated(active, gate):
    return active.overlapping(gate)


def _waiting(layer):
    """A PMOS drawn by hand waits for its N well. Its source and drain are no ties to the substrate."""
    active = layer("Activ") & layer("pSD")
    return _gated(active, layer("GatPoly")).not_overlapping(layer("NWell"))


def active_roles(layer):
    """Split diffusion at the gates, and tell sources and drains from the ties of the wells."""
    active, poly, implant, well = (layer(k) for k in ("Activ", "GatPoly", "pSD", "NWell"))
    waiting = _waiting(layer)
    p, n = active & implant, active - implant
    return {"NSD": (n - well) - poly, "PSD": ((p & well) + waiting) - poly,
            "NTAP": (n & well) - poly, "PTAP": ((p - well) - waiting) - poly}


class Rules(ProcessRules):
    """The checks while drawing. Each part reads its layers from r, so that an unchanged part is not run again."""
    well = "NWell"
    diffusions = ("Activ",)
    contact = "Cont"
    metals = METALS
    grid_rule = "Offgrid"
    body_layers = {"PTAP": "P+ tap", "NWell": "N well"}
    code_layers = {"Cnt": ("Cont",), "Gat": ("GatPoly",), "Act": ("Activ",), "NW": ("NWell",), "TGO": ("ThickGateOx",),
                   "Sal": ("SalBlock",), "EXTB": ("EXTBlock",), "Rppd": ("GatPoly",), "Rhi": ("GatPoly",),
                   "Rsil": ("GatPoly",)}
    device_masks = ("Activ", "GatPoly", "pSD", "nSD", "NWell", "ThickGateOx", "SalBlock", "EXTBlock", "PolyRes", "RES",
                    "MIM")
    device_layers = device_masks + ("Cont", "Vmim")
    shared_layers = ("Activ",)
    move_masks = _PARTS_OF
    terminal_masks = {**dict.fromkeys(("M1", "M2", "M3", "M4", "V1", "V2", "V3", "V4", "TV2", "TM2"), ()),
                      **dict.fromkeys(("Cont", "GatPoly"), ("Activ", "PolyRes")),
                      **dict.fromkeys(("M5", "TV1", "TM1"), ("MIM",))}
    local_layers = frozenset(("M1", "V1", "M2", "V2", "M3", "V3", "M4", "V4", "TV2", "TM2"))
    role_masks = dict.fromkeys(("NSD", "PSD", "NTAP", "PTAP"), "Activ")
    split_masks = {"Activ": ("GatPoly", "NWell", "pSD"), "GatPoly": ("PolyRes", "RES"), "TV1": ("MIM",)}
    whole_masks = (*VIAS, "Cont", "MIM")
    # A resistor or a capacitor lines up with its metal, a MOS with its gate and active area as well.
    instance_layers = ("M1", "M2", "GatPoly", "NWell", "Activ")
    contact_masks = ("NWell", "Activ", "GatPoly", "PolyRes", "MIM")
    lvs_boundaries = None

    def __init__(self, physical):
        super().__init__(physical)
        self._cluster = getattr(physical, "_cluster", None)

    # Connectivity

    def conductors(self):
        r = self.layers
        found = {k: r[k] for k in (*METALS, *VIAS, "Cont", "NWell") if k != "TV1"}
        found["TV1"] = r["TV1"] if r["MIM"].is_empty() else r["TV1"] - r["MIM"]  # On a MIM it ends on the top plate.
        body = r["PolyRes"] + r["RES"]
        found["GatPoly"] = r["GatPoly"] if body.is_empty() else r["GatPoly"] - body
        return {**found, **self._roles}

    @cached_property
    def _roles(self):
        return active_roles(_reads(self.layers))

    def roles(self, r):
        return {**active_roles(_reads(r)), "NWell": r["NWell"]}

    def isolated_metal(self, layer, window, index):
        if layer not in THIN[:4]:
            return False
        near = [cut for cut, pair in VIAS.items() if layer in pair] + (["Cont"] if layer == "M1" else [])
        return all(next(index[name].each_touching(window), None) is None for name in near)

    def snap_mask(self, name):
        if name in _PARTS_OF:
            if name not in self._parts_of:
                self._parts_of[name] = self.move_mask(name, self.layers[_PARTS_OF[name]], _reads(self.layers), True)
            return self._parts_of[name]
        return super().snap_mask(name)

    @cached_property
    def _parts_of(self):
        return {}

    def move_mask(self, name, region, find, still=False):
        if name == "PolyCont":
            return region & find("GatPoly")
        if name in ("NGate", "PGate"):
            gate = region & find("Activ")
            return gate - find("pSD") if name == "NGate" else gate & find("pSD")
        if name == "ActivLV":
            return region.not_interacting(find("ThickGateOx"))
        implant, well = find("pSD"), find("NWell")
        if name == "PActiv":
            return region & implant
        if name == "PTie":
            return (region & implant) - well - _waiting(find)
        n = region - implant
        if name == "NActiv":
            return n
        n = n - well
        thick = find("ThickGateOx")
        return n & thick if name == "NTranHV" else n - thick

    # Drawing

    def width_code(self, layer):
        return {"Cont": "Cnt.a", "GatPoly": "Gat.a"}.get(layer, layer + ".a")

    def space_code(self, layer):
        return {"Cont": "Cnt.b", "GatPoly": "Gat.b"}.get(layer, layer + ".b")

    def partial_spacing(self, layer):
        if layer in self.tech.routing:
            return self.space_code(layer), self.rules[layer].space
        if layer in DEVICE_SIZES:
            _, _, code, space = DEVICE_SIZES[layer]
            return code, self._u(space)

    def partial_limits(self, layer, source, faults=()):
        yield from super().partial_limits(layer, source)
        hit = {f.rule for f in faults}
        for rule, relation, um, other in _SNAP.get(layer, ()):
            if relation == "cover" and rule in hit:
                yield rule, -self._u(um), self.snap_mask(other).inside(pya.Region(source))

    def snap_layers(self, layer):
        return super().snap_layers(layer) | {
            _PARTS_OF.get(other, other) for _, _, _, other in _SNAP.get(layer, ())} | {layer}

    def snap_limits(self, layer, bounds):
        for rule, relation, um, other in _SNAP.get(layer, ()):
            if layer == "NWell" and other in ("PActiv", "NActiv"):
                # Diffusion inside of the new well has to be enclosed. The rest keeps its distance.
                inside = any(p.bbox().inside(bounds) for p in self.snap_mask(other).each())
                if (relation == "cover") != inside:
                    continue
            yield rule, relation, self._u(um), other

    def snap_width(self, layer, bounds):
        if layer in DEVICE_SIZES:
            return self._u(DEVICE_SIZES[layer][1])
        return super().snap_width(layer, bounds)

    def spacings(self, layer):
        return *super().spacings(layer), *self.keepouts(layer), *self.crossings(layer)

    def crossings(self, layer):
        return [("Activ", self._u(V["Gat_d"]))] if layer == "GatPoly" else ()

    def covers(self, layer):
        return [Cover(cut, 0, self._u(least), False, (layer,))
                for (cut, metal), (least, *_) in ENCLOSURES.items() if metal == layer] + (
            [Cover("PolyCont", 0, self._u(V["Cnt_d"]), False, ("GatPoly",))] if layer == "GatPoly" else [])

    def forbidden(self, layer):
        return self.layers["Activ"] - self.layers["GatPoly"] if layer == "GatPoly" else pya.Region()

    def routing_errors(self, layer, added, original):
        if layer == "GatPoly" and not ((added - original) & self.layers["Activ"]).is_empty():
            yield Violation("UNSUPPORTED", "Gate would change active geometry", layer, added.bbox())

    def extra_obstacles(self, layer, window, half):
        if layer != "GatPoly":
            return pya.Region()
        active = self.layers["Activ"] & pya.Region(window)
        return (active.sized(self._u(V["Gat_d"])) - self.layers["GatPoly"]).sized(half)

    def wire_exclusions(self):
        return {"GatPoly": self.layers["Activ"], "Cont": self.layers["Activ"]}

    # Moving devices

    def move_spacings(self):
        for layer in METALS:
            yield self.space_code(layer), layer, layer, self.rules[layer].space
        yield "Gat.b", "GatPoly", "GatPoly", self.rules["GatPoly"].space
        for layer, (_, _, code, space) in DEVICE_SIZES.items():
            yield code, layer, layer, self._u(space)
        for rule, a, b, um in (("Gat.d", "GatPoly", "Activ", V["Gat_d"]), ("pSD.d", "pSD", "NTran", V["pSD_d"]),
                               ("pSD.j", "pSD", "NGate", V["pSD_j"]), ("NW.d", "NWell", "NTran", V["NW_d"]),
                               ("NW.d1", "NWell", "NTranHV", V["NW_d1"]), ("NW.f", "NWell", "PTie", V["NW_f"]),
                               ("TGO.b", "ThickGateOx", "ActivLV", V["TGO_b"]), ("Sal.d", "SalBlock", "GatPoly", V["Sal_d"]),
                               ("Sal.d", "SalBlock", "Activ", V["Sal_d"]), ("EXTB.c", "EXTBlock", "pSD", V["EXTB_c"]),
                               ("MIM.e", "TM1", "MIM", V["Mim_e"])):
            yield rule, a, b, self._u(um)
            yield rule, b, a, self._u(um)

    # Devices

    def mask_change(self, layer, previous, delta):
        return None  # Device layers follow the rules below, and device_edit protects the devices of the schematic.

    def changes_device(self, layer, delta, body):
        def meets(region, *, touching=False):
            return not (delta.interacting(region) if touching else delta.overlapping(region)).is_empty()

        nothing = pya.Region()
        active, poly = body.get("Activ", nothing), body.get("GatPoly", nothing)
        channel = active & poly
        if layer == "Activ":
            # Diffusion may grow away from the gate, e.g. to reach a tie. Its width at the gate may not change.
            return meets(channel if not channel.is_empty() else active, touching=True)
        if layer == "GatPoly":
            return meets(active) or meets(body.get("PolyRes", nothing), touching=True)
        if layer in ("pSD", "nSD", "ThickGateOx", "SalBlock", "EXTBlock"):
            return meets(active) or meets(body.get("PolyRes", nothing))
        if layer in ("PolyRes", "RES"):
            return meets(poly)
        if layer == "NWell":
            return meets(active)
        return layer in ("MIM", "Vmim") and meets(body.get("MIM", nothing), touching=True)

    def drawn_devices(self, r):
        gate, well, implant = r["Activ"] & r["GatPoly"], r["NWell"], r["pSD"]
        yield "NMOS", "Activ", (gate - implant) - well
        yield "PMOS", "Activ", (gate & implant) & well
        yield "Poly resistor", "PolyRes", r["PolyRes"] & r["GatPoly"]
        yield "Capacitor", "MIM", r["MIM"]

    def device_context(self, find, additions):
        """Whole devices around a drawing on a device layer. Wells and implants decide what everything in them is."""
        found = {}

        def collect(boxes, layers):
            for k in layers if boxes else ():
                region = find(k, boxes)
                found[k] = (found[k] + region).merged() if k in found else region

        halo = self._u(self.tech.halo_um)
        collect([p.bbox().enlarged(halo) for region in additions.values() for p in region.each_merged()], self.layers)
        # Then every mask on the same devices, up to the wells around them.
        for owners in (("Activ", "PolyRes", "MIM"), ("NWell", "pSD", "ThickGateOx")):
            collect([p.bbox().enlarged(halo) for k in owners for p in found[k].each()],
                    ("Activ", "GatPoly", "Cont", "NWell", "pSD", "nSD", "ThickGateOx", "SalBlock", "EXTBlock", "PolyRes", "RES"))
        return found

    def extra_drc_windows(self, local, additions, index):
        if "GatPoly" in additions or "Cont" in additions:
            halo = self._u(self.tech.halo_um)
            for layer in ("Activ", "PolyRes"):
                for poly in local[layer].each_merged():
                    yield poly.bbox().enlarged(halo)
        if additions.keys() & {"M5", "TV1", "TM1"}:
            for poly in local["MIM"].each_merged():
                yield poly.bbox().enlarged(self._u(V["Mim_c"]))

    def classification_windows(self, local, additions):
        if "GatPoly" not in additions and "Cont" not in additions:
            return {}
        boxes = [p.bbox() for p in local["Activ"].each_merged()]
        return dict.fromkeys(("NWell", "pSD", "ThickGateOx"), boxes) if boxes else {}

    # What another shape can still complete

    _LATER = {"Cnt.h": "M1", "V1.c1": "M1", "M2.c1": "M2", "V2.c1": "M2", "M3.c1": "M3", "V3.c1": "M3", "M4.c1": "M4",
              "V4.c1": "M4", "M5.c1": "M5", "TV1.c": "M5", "TV1.d": "TM1", "TV2.c": "TM1", "TV2.d": "TM2",
              "Cnt.g": "Activ GatPoly", "MIM.c": "M5", "MIM.h": "TV1 Vmim"}

    def awaits(self, fault, added, removed):
        if fault.kind == "area":  # A shape is large enough only with its last part.
            return not removed
        if fault.kind == "outside":
            return self._LATER.get(fault.rule, "").split() and not (added | removed).intersection(
                self._LATER[fault.rule].split())
        return False

    _APART = frozenset("Gat.d Cnt.e Cnt.f Cnt.j pSD.d pSD.d1 pSD.j pSD.j1 NW.d NW.d1 NW.f NW.f1 TGO.b TGO.d Sal.d Sal.e "
                       "EXTB.c MIM.e Rsil.d Cnt.g1".split())

    def stays_apart(self, fault, layer):
        return fault.rule in self._APART and layer != "NWell"

    # The checks

    def _fault(self, code, message, layer, poly, kind=""):
        """A finding about a whole polygon. Its edges tell it from another one in the same box."""
        edges = tuple(sorted((e.x1, e.y1, e.x2, e.y2) for e in poly.each_edge()))
        box = poly.bbox()
        if not poly.is_box():
            parts = pya.Region(poly).decompose_trapezoids_to_region()
            box = max(parts.each(), key=lambda p: p.area(), default=poly).bbox()
        return Violation(code, f"{code} {message}", layer, box, residual=edges, kind=kind)

    def _pairs(self, code, layer, kind, pairs, um, **options):
        for pair in pairs.each():
            yield self._gauge(code, layer, kind, pair, um, **options)

    def _apart(self, code, layer, first, second, um, action=None):
        """The deck's sep(). Masks that overlap are its business only where a rule says so."""
        yield from self._pairs(code, layer, "space", first.separation_check(second, self._u(um)), um)
        if action:
            for poly in (first & second).each():
                yield self._fault(code, action, layer, poly)

    def _around(self, code, layer, inner, outer, um, projection=False, crossing=""):
        """The deck's enclosed(). With ``crossing``, an inner mask that crosses the outer one is a fault as well."""
        metrics = pya.Region.Projection if projection else pya.Region.Euclidian
        yield from self._pairs(code, layer, "enclosure", inner.enclosed_check(outer, self._u(um), False, metrics), um)
        if crossing:
            for poly in inner.interacting(outer).not_inside(outer).each():
                yield self._fault(code, crossing, layer, poly)

    def _edges(self, layer, region):
        for item in region.grid_check(self.grid, self.grid).each():
            at = item.bbox().center()
            x, y = (round(n / self.grid) * self.grid * self.dbu for n in (at.x, at.y))
            yield Violation("Offgrid", f"{layer} ({at.x * self.dbu:.12g}, {at.y * self.dbu:.12g}) off "
                            f"{self.tech.grid_um:g} µm grid. Snap to ({x:.12g}, {y:.12g}) µm", layer, item.bbox())
        orthogonal = layer in VIAS or layer in ("Cont", "Vmim")
        if region.non_rectilinear().is_empty():
            return
        for poly in region.non_rectilinear().each():
            for edge in poly.each_edge():
                slanted = edge.dx() and edge.dy()
                if slanted and (orthogonal or abs(edge.dx()) != abs(edge.dy())):
                    yield Violation("Angle", f"{layer} edge is not at " + ("0° or 90°" if orthogonal else "0°, 45° or 90°"),
                                    layer, edge.bbox(), edges=(edge.dup(),))

    def _line(self, r, layer):
        """Width, space and grid of a metal or of the gate poly."""
        region, rule = r[layer], self.rules[layer]
        if region.is_empty():
            return
        yield from self._edges(layer, region)
        yield from self._pairs(self.width_code(layer), layer, "width", region.width_check(rule.width), rule.width * self.dbu)
        code, um = self.space_code(layer), rule.space * self.dbu
        yield from self._pairs(code, layer, "space", region.isolated_check(rule.space), um, spacing=True)
        yield from self._pairs(code, layer, "notch", region.notch_check(rule.space), um)
        if layer in THIN:
            yield from self._thin(layer, region)
        elif layer == "GatPoly":
            long = region.edges().with_angle(pya.Edges.DiagonalEdges, False).with_length(self._u(V["Gat_g_min"]), None, False)
            yield from self._pairs("Gat.g", layer, "width", long.width_check(self._u(V["Gat_g"])), V["Gat_g"])

    def _thin(self, layer, region):
        """The rules of M1 to M5 for wide lines and for bends."""
        for letter in "ef":
            width, run, space = (self._u(_metal(layer, letter + s)) for s in ("_w", "_cr", ""))
            wide = eroded(region, width // 2).sized(width // 2)
            if not wide.is_empty():
                # Not shielded, unlike the deck, which so misses the space between two wide lines.
                pairs = region.separation_check(wide, space, False, pya.Region.Euclidian, None, run + 1, None, False)
                yield from self._pairs(f"{layer}.{letter}", layer, "space", pairs, space * self.dbu, spacing=True)
        bends = region.edges().with_angle(pya.Edges.DiagonalEdges, False)
        if bends.is_empty():
            return
        long = bends.with_length(self._u(_metal(layer, "g_min", .5)) + 1, None, False)
        yield from self._pairs(layer + ".g", layer, "width", long.width_check(self._u(_metal(layer, "g"))), _metal(layer, "g"))
        # M1.i and Mn.i compare edges. Two edges of one corner have no distance.
        pairs = region.edges().separation_check(bends, self._u(_metal(layer, "i")))
        yield from self._pairs(layer + ".i", layer, "space", pairs, _metal(layer, "i"))

    def _area(self, r, layer):
        region = r[layer]
        code, least = AREAS[layer]
        for poly in region.with_area(0, round(least / self.dbu ** 2), False).each():
            yield self._fault(code, f"area {poly.area() * self.dbu ** 2:.4g} < {least:g} µm². Enlarge the shape", layer, poly,
                              "area")._replace(limit=("≥", least, None))
        if layer in HOLES:
            code, least = HOLES[layer]
            for poly in region.holes().with_area(0, round(least / self.dbu ** 2), False).each():
                yield self._fault(code, f"enclosed area {poly.area() * self.dbu ** 2:.4g} < {least:g} µm². Fill or enlarge it",
                                  layer, poly, "area")

    def _cuts(self, r, layer):
        """Size and space of a contact or a via."""
        region = r[layer]
        if region.is_empty():
            return
        yield from self._edges(layer, region)
        size, space = self.rules[layer]
        um = size * self.dbu
        code = self.width_code(layer)
        wrong = region - region.rectangles().with_bbox_width(size, False).with_bbox_height(size, False)
        bars = pya.Region()
        for poly in wrong.each_merged():
            box = poly.bbox()
            if layer == "Cont" and poly.is_box() and min(box.width(), box.height()) == size \
                    and max(box.width(), box.height()) >= self._u(V["CntB_a1"]):
                bars.insert(poly)  # A contact bar, for example of a guard ring.
                continue
            yield self._fault(code, f"cut {box.width() * self.dbu:g} × {box.height() * self.dbu:g} µm. "
                              f"Use a {um:g} × {um:g} µm square", layer, poly)._replace(limit=("=", um, None))
        squares = region - wrong
        yield from self._pairs(self.space_code(layer), layer, "space", squares.space_check(space), space * self.dbu, spacing=True)
        if not bars.is_empty():
            yield from self._pairs("CntB.b", layer, "space", bars.space_check(self._u(V["CntB_b"])), V["CntB_b"], spacing=True)
            yield from self._apart("CntB.b2", layer, bars, squares, V["CntB_b2"])
        yield from self._array(layer, squares, um)

    def _array(self, layer, cuts, um):
        """Large arrays need a wider space in one direction, with the expressions of the deck."""
        if layer.startswith("TV") or cuts.count() < 16:
            return
        contact = layer == "Cont"
        space = V["Cnt_b1"] if contact else _cut(layer, "b1")
        count = 5 if contact else 4
        base = self.rules[layer].space * self.dbu
        core = (count * um + (count - 1) * base) / 2 - (.005 if contact else .025)
        half, core = self._u(space / 2), self._u(core)
        inside = cuts.inside(cuts.sized(half).sized(-half).sized(-core).sized(core))
        if inside.is_empty():
            return
        half -= self._u(.005) if contact else self._u(.002)
        gaps = inside.sized(half).sized(-half) - inside
        code = "Cnt.b1" if contact else layer + ".b1"
        for poly in gaps.non_rectangles().each_merged():
            yield self._fault(code, f"cuts of a large array are too close. Keep {space:g} µm along one direction", layer, poly)

    def _enclosure(self, r, cut, metal):
        """The enclosure of a cut by its metal, on all sides and at the ends."""
        cuts, region = r[cut], r[metal]
        least, ends, code, cap = ENCLOSURES[cut, metal]
        if cuts.is_empty():
            return
        if cut == "TV1" and metal == "M5" and not r["MIM"].is_empty():
            cuts = cuts.not_interacting(r["MIM"])
        bare = "Cnt.h" if cut == "Cont" else cap or code
        lost = (cuts - region).merged()
        for poly in lost.each():
            # Without any metal, it can still be drawn. A cut that sticks out is a mistake.
            kind = "outside" if region.interacting(pya.Region(poly)).is_empty() else ""
            yield self._fault(bare, f"{cut} outside {metal}. Extend {metal} around the cut", cut, poly, kind)
        if least:
            yield from self._around(code, cut, cuts, region, least)
        if ends:
            check = cuts.inside(region).rectangles().enclosed_check(
                region, self._u(ends), True, pya.Region.Projection, None, None, None, True, pya.Region.NoOppositeFilter, _SIDES)
            yield from self._pairs(cap, cut, "enclosure", check, ends)

    def _contacts(self, r):
        """What a contact lands on."""
        cuts = r["Cont"]
        if cuts.is_empty():
            return
        active, poly = r["Activ"], r["GatPoly"]
        on_poly, on_active = cuts & poly, cuts & active
        for part in (cuts - (active + poly)).each_merged():
            kind = "outside" if (active + poly).interacting(pya.Region(part)).is_empty() else ""
            yield self._fault("Cnt.g", "contact outside Activ and GatPoly. Extend the layer below it", "Cont", part, kind)
        for part in (on_poly & active).each_merged():
            yield self._fault("Cnt.j", "contact on a gate over Activ. Move it to the poly outside", "Cont", part)
        yield from self._around("Cnt.c", "Cont", cuts, active, V["Cnt_c"])
        yield from self._around("Cnt.d", "Cont", cuts, poly, V["Cnt_d"])
        yield from self._apart("Cnt.e", "Cont", on_poly, active, V["Cnt_e"])
        yield from self._apart("Cnt.f", "Cont", on_active, poly, V["Cnt_f"])
        if on_active.is_empty():
            return
        implant = r["pSD"]
        yield from self._apart("Cnt.g1", "Cont", on_active - implant, implant, V["Cnt_g1"])
        yield from self._around("Cnt.g2", "Cont", on_active & implant, implant, V["Cnt_g2"])

    def _gates(self, r):
        """Poly beside and across the active area."""
        active, poly = r["Activ"], r["GatPoly"]
        if active.is_empty() or poly.is_empty():
            return
        yield from self._apart("Gat.d", "GatPoly", poly, active, V["Gat_d"])
        gate = active & poly
        if gate.is_empty():
            return
        yield from self._around("Gat.c", "GatPoly", active, poly, V["Gat_c"], projection=True)
        for part in poly.inside(active).each():
            yield self._fault("Gat.c", "gate ends inside Activ. Extend it past the diffusion", "GatPoly", part)
        yield from self._around("Act.c", "Activ", poly, active, V["Act_c"], projection=True)
        for part in gate.non_rectangles().each():
            yield self._fault("Gat.f", "the gate bends over Activ. Keep it straight there", "GatPoly", part)
        for part in gate.with_bbox_max(self._u(MAX_L) + 1, None, False).each():
            sides = pya.Region(part).edges().inside_part(active)
            across = {(e.dx() == 0, e.dy() == 0) for e in sides.each()}
            box = part.bbox()
            if across in ({(True, False)}, {(False, True)}):
                length = (box.width() if across == {(True, False)} else box.height()) * self.dbu
                if length > MAX_L:
                    yield self._fault("L.max", f"gate length {length:g} > {MAX_L} µm. Split it into transistors in series",
                                      "GatPoly", part)._replace(limit=("≤", MAX_L, None))
        thick, implant = r["ThickGateOx"], r["pSD"]
        n, p = gate - implant, gate & implant
        for code, gates, um in (("Gat.a1", n - thick, V["Gat_a1"]), ("Gat.a2", p - thick, V["Gat_a2"]),
                                ("Gat.a3", n & thick, V["Gat_a3"]), ("Gat.a4", p & thick, V["Gat_a4"])):
            if not gates.is_empty():
                sides = gates.edges().inside_part(active)
                yield from self._pairs(code, "GatPoly", "width", sides.width_check(self._u(um)), um)
        if not thick.is_empty():
            high = gate.interacting(thick)
            yield from self._pairs("Gat.b1", "GatPoly", "space", high.space_check(self._u(V["Gat_b1"])), V["Gat_b1"])
            yield from self._around("TGO.c", "ThickGateOx", gate, thick, V["TGO_c"], projection=True)
            yield from self._apart("TGO.d", "ThickGateOx", thick, gate.outside(thick), V["TGO_d"])
        high = implant & thick
        yield from self._around("pSD.i", "pSD", p, implant, V["pSD_i"], projection=True)
        yield from self._apart("pSD.j", "pSD", implant, n, V["pSD_j"])
        if not high.is_empty():
            yield from self._around("pSD.i1", "pSD", p & thick, implant, V["pSD_i1"], projection=True)
            yield from self._apart("pSD.j1", "pSD", implant, n & thick, V["pSD_j1"])

    def _resistors(self, r):
        """Resistors are recognized from their markers. Only what a move or a wire can break is judged here."""
        block = r["SalBlock"]
        if not block.is_empty():
            poly, active = r["GatPoly"] + r["PolyRes"], r["Activ"]
            for mask in (poly.merged(), active):
                yield from self._around("Sal.c", "SalBlock", mask, block, V["Sal_c"], projection=True)
                yield from self._apart("Sal.d", "SalBlock", block, mask.outside(block), V["Sal_d"])
            yield from self._apart("Sal.e", "SalBlock", block, r["Cont"], V["Sal_e"],
                                   "contact inside SalBlock. Move it to the end of the resistor")
        if not r["RES"].is_empty():
            yield from self._apart("Rsil.b", "Cont", r["RES"], r["Cont"], V["Rsil_b"])

    def _capacitors(self, r):
        plate = r["MIM"]
        if plate.is_empty():
            return
        for part in (plate - r["M5"]).each_merged():
            kind = "outside" if r["M5"].interacting(pya.Region(part)).is_empty() else ""
            yield self._fault("MIM.c", "MIM outside M5. Extend M5 around the capacitor", "MIM", part, kind)
        yield from self._around("MIM.c", "MIM", plate, r["M5"], V["Mim_c"])
        yield from self._around("MIM.d", "MIM", r["TV1"], plate, V["Mim_d"])
        yield from self._apart("MIM.e", "TM1", r["TM1"], plate, V["Mim_e"])
        for part in plate.not_covering(r["TV1"] + r["Vmim"]).each():
            yield self._fault("MIM.h", "MIM without Vmim or TV1 on it", "MIM", part, "outside")

    # Rules of the device layers alone

    def _device_line(self, r, layer):
        region = r[layer]
        if region.is_empty():
            return
        code, width, gap, space = DEVICE_SIZES[layer]
        yield from self._edges(layer, region)
        yield from self._pairs(code, layer, "width", region.width_check(self._u(width)), width)
        yield from self._pairs(gap, layer, "space", region.space_check(self._u(space)), space, spacing=True)

    def _wells(self, r):
        well, active = r["NWell"], r["Activ"]
        if active.is_empty() or well.is_empty():
            return
        implant, thick = r["pSD"], r["ThickGateOx"]
        p, n = active & implant, active - implant
        if thick.is_empty():
            kinds = ((p, n, ""),)
        else:
            kinds = (p - thick, n - thick, ""), (p & thick, n & thick, "1")
        for p, n, high in kinds:
            crossing = "the N well cuts this diffusion. Keep it wholly inside or outside"
            inside = p.interacting(well)
            yield from self._around("NW.c" + high, "NWell", inside, well, V["NW_c" + high], True, crossing)
            tie = n.inside(well)
            yield from self._around("NW.e" + high, "NWell", tie, well, V["NW_e" + high], True)
            yield from self._apart("NW.d" + high, "NWell", well, n.not_inside(well), V["NW_d" + high], crossing)
            yield from self._apart("NW.f" + high, "NWell", well, p.outside(well), V["NW_f" + high])

    def _implants(self, r):
        implant, active = r["pSD"], r["Activ"]
        if implant.is_empty() or active.is_empty():
            return
        well = r["NWell"]
        yield from self._around("pSD.c", "pSD", active & well, implant, V["pSD_c"], projection=True)
        yield from self._around("pSD.c1", "pSD", active.interacting(implant) - well, implant, V["pSD_c1"])
        n = active - implant
        # Abutted ties touch the implant. Only the space to other diffusion counts.
        apart = n.not_interacting(implant)
        yield from self._apart("pSD.d", "pSD", implant, apart - well, V["pSD_d"])
        yield from self._apart("pSD.d1", "pSD", implant, apart & well, V["pSD_d1"])

    def _thick_oxide(self, r):
        thick, active = r["ThickGateOx"], r["Activ"]
        if thick.is_empty() or active.is_empty():
            return
        yield from self._around("TGO.a", "ThickGateOx", active, thick, V["TGO_a"], True,
                                "ThickGateOx cuts this diffusion. Keep it wholly inside or outside")
        yield from self._apart("TGO.b", "ThickGateOx", thick, active.outside(thick), V["TGO_b"])

    def _blocks(self, r):
        yield from self._apart("EXTB.c", "EXTBlock", r["EXTBlock"], r["pSD"], V["EXTB_c"])

    def _well_nets(self):
        """NW.b1. The deck asks for more space between wells on different nets, which only the extraction knows."""
        well = self.layers["NWell"]
        if self._cluster is None or well.count() < 2:
            return
        for pair in well.isolated_check(self._u(V["NW_b1"])).each():
            both = [next((p for p in well.each() if any(e.contains(edge.p1) and e.contains(edge.p2) for e in p.each_edge())), None)
                    for edge in (pair.first, pair.second)]
            if any(p is None for p in both):
                continue
            nets = [self._cluster("NWell", p.point_hull(0)) for p in both]
            if nets[0] == nets[1]:
                continue
            yield self._gauge("NW.b1", "NWell", "space", pair, V["NW_b1"], spacing=True)

    # (name, layers that decide whether to run it, check). The first list has every part that a routing layer takes part in.
    @cached_property
    def _deck(self):
        parts = [(f"line {k}", (k,), lambda r, k=k: self._line(r, k)) for k in (*METALS, "GatPoly")]
        parts += [(f"cuts {k}", (k,), lambda r, k=k: self._cuts(r, k)) for k in ("Cont", *VIAS)]
        parts += [(f"{a} in {b}", (a, b), lambda r, a=a, b=b: self._enclosure(r, a, b)) for a, b in ENCLOSURES]
        return (*parts, ("contacts", ("Cont", "GatPoly"), self._contacts), ("gates", ("GatPoly",), self._gates),
                ("resistors", ("GatPoly", "Cont"), self._resistors), ("capacitors", ("M5", "TV1", "TM1"), self._capacitors))

    @cached_property
    def _device_deck(self):
        return (*((f"line {k}", lambda r, k=k: self._device_line(r, k)) for k in DEVICE_SIZES),
                ("wells", self._wells), ("implants", self._implants), ("thick oxide", self._thick_oxide),
                ("blocks", self._blocks))

    def _run(self, name, r, check):
        if r is self.layers:
            return self._part(name, check)
        return r.part(name, check) if isinstance(r, Reads) else check(r)

    @in_place_order
    def drc(self, r, changed):
        # A device mask can change what a contact or a gate is. Then all parts count.
        every = any(layer not in self.rules for layer in changed)
        for name, layers, check in self._deck:
            if every or any(k in changed for k in layers):
                yield from self._run(name, r, check)
        if r is self.layers:
            for layer in AREAS:
                yield from self._run("area " + layer, r, lambda r, layer=layer: self._area(r, layer))

    @in_place_order
    def device_drc(self, r=None):
        whole = r is None
        for name, check in self._device_deck:
            yield from self._run(name, self.layers if whole else r, check)
        if whole:
            yield from self._well_nets()

    # Findings of an unchanged part are taken over from the extraction before

    @cached_property
    def _parts(self):
        return {}

    def _part(self, name, check):
        if name not in self._parts:
            reads = _Noted(self.layers)
            found = detached(check(reads))
            self._parts[name] = frozenset(reads.used), found
        return detached(self._parts[name][1])

    def reuse_checks(self, previous):
        if previous is self or self.dbu != previous.dbu or self.tech is not previous.tech:
            return
        same = {k for k, region in self.layers.items() if same_polygons(region, previous.layers[k])}
        for name, (used, issues) in previous._parts.items():
            if used <= same:
                self._parts.setdefault(name, (used, issues))


class _Noted:
    """The layers of a layout, noting which of them a check has looked at."""

    def __init__(self, layers):
        self.layers, self.used = layers, set()

    def __getitem__(self, layer):
        self.used.add(layer)
        return self.layers[layer]


# one_side_allowed, two_opposite_sides_allowed of the deck
_SIDES = pya.Region.RectFilter(pya.Region.OneSideAllowed.to_i() | pya.Region.TwoOppositeSidesAllowed.to_i())


def _landing(name):
    low, high = VIAS[name]
    size = WIDTHS[name][0]

    def half(metal):
        least, ends, *_ = ENCLOSURES[name, metal]
        return max(size / 2 + (ends or least), WIDTHS[metal][0] / 2)
    # On the grid of 5 nm for every center on it.
    return tuple((layer, round(-(-um // _GRID_UM) * _GRID_UM if abs(um / _GRID_UM - round(um / _GRID_UM)) > 1e-6 else um, 6))
                 for layer, um in ((low, half(low)), (name, size / 2), (high, half(high))))


def _take_vias(tech):
    """IHP offers the same vias for Path. With two choices, KLayout would open a menu at every V. The contacts stay."""
    try:
        from sg13g2_pycell_lib.native_pcells.sg13_klayout_tech_info import KTechInfoFactory
    except ImportError as exc:
        pya.Logger.warn(f"The via library of the PDK is not available · {exc}")
        return
    own = {(tech.layers[lower], tech.layers[upper]) for lower, _, upper in tech.transitions.values()}
    types = KTechInfoFactory.instance().klayout_via_types
    types[:] = [v for v in types if tuple((k.layer, k.datatype) for k in (v.bottom, v.top)) not in own]


class _Answers:
    """The Tcl interpreter of the PCells, with a memory.

    KLayout asks for the parameters of every resistor and capacitor again at each start, placement and edit. The PDK
    then sets the parameters, runs its callbacks and reads the result, for 0.1 to 0.3 s. That result depends on these
    commands alone, so equal ones get the answer from before. The file keeps the answers of earlier sessions.
    """
    def __init__(self, tcl, path):
        self.tcl, self.path, self.commands, self.known = tcl, path, None, {}
        try:
            for line in path.read_text(encoding="utf-8").splitlines():
                key, answer = json.loads(line)
                self.known[key] = answer
        except (OSError, ValueError):
            pass  # The first start, or a line cut short. What is missing gets computed again.

    def eval(self, command):
        if command.startswith("setCurrentInstancedName "):
            self.commands = [command]
        elif self.commands is None:
            return self.tcl.eval(command)
        elif command != "getCurrentCellParameters":
            self.commands.append(command)
        else:
            commands, self.commands = self.commands, None
            key = "\n".join(commands)
            if key not in self.known:
                for each in commands:
                    self.tcl.eval(each)
                self.known[key] = self.tcl.eval(command)
                try:
                    with self.path.open("a", encoding="utf-8") as out:
                        out.write(json.dumps([key, self.known[key]]) + "\n")
                except OSError:
                    pass
            return self.known[key]
        return ""


def _remember_callbacks():
    try:
        import tkinter
        from types import SimpleNamespace
        from cni import dlo
    except ImportError:
        return  # Without the PCells of the PDK there is nothing to speed up.
    # Another version of the PDK gets another file.
    python = Path(os.environ.get("PDK_ROOT", "/foss/pdks"), FOLDER, "libs.tech/klayout/python")
    digest = hashlib.sha256()
    for path in sorted(p for p in python.rglob("*") if p.suffix in (".tcl", ".json", ".py")):
        info = path.stat()
        digest.update(f"{path} {info.st_size} {info.st_mtime_ns}\n".encode())
    folder = Path(os.environ.get("KLAYOUT_HOME") or Path.home() / ".klayout-penguin")
    file = folder / f"pcell-callbacks-{digest.hexdigest()[:12]}.jsonl"
    if dlo.PCellWrapper._tcl is not None:
        dlo.PCellWrapper._tcl = _Answers(dlo.PCellWrapper._tcl, file)
    else:
        dlo.tkinter = SimpleNamespace(Tcl=lambda: _Answers(tkinter.Tcl(), file))


def _prepare(tech):
    from . import rings_sg13g2
    _take_vias(tech)
    rings_sg13g2.install()
    _remember_callbacks()


SG13G2 = Technology(
    name="sg13g2", folder=FOLDER, library="SG13_dev", grid_um=_GRID_UM, layers=LAYERS, widths_spaces=WIDTHS,
    routing=(*METALS, "GatPoly"), labels=LABELS,
    connections=(*((metal, cut) for cut, pair in VIAS.items() for metal in pair), ("M1", "Cont"), ("GatPoly", "Cont"),
                 *((role, "Cont") for role in ("NSD", "PSD", "NTAP", "PTAP")), ("NWell", "NTAP"),
                 # Silicide joins a source and the tie that it touches.
                 ("NSD", "PTAP"), ("PSD", "NTAP")),
    globals={"PTAP": "SUB"}, rules_type=Rules,
    landings={**{f"Via{i}" if i < 5 else f"TopVia{i - 4}": _landing(cut) for i, cut in enumerate(VIAS, 1)},
              "Contact": (("M1", round(V["Cnt_a"] / 2 + V["M1_c1"], 6)), ("Cont", V["Cnt_a"] / 2),
                          ("GatPoly", round(V["Cnt_a"] / 2 + V["Cnt_d"], 6)))},
    via_names=("Via1", "Via2", "Via3", "Via4", "TopVia1", "TopVia2"),
    wide={k: (_metal(k, "e_w"), _metal(k, "e")) for k in THIN},
    halo_um=1.0, channel_gap_um=2.0,
    movable=frozenset(LAYERS) - set(WIDTHS), internal=frozenset(("Cont", "GatPoly")),
    devices_module=".schematic_sg13g2",
    drc_deck=KLAYOUT + "/drc/run_drc.py", lvs_deck=KLAYOUT + "/lvs/run_lvs.py",
    compare_lvs=lambda log: any("Comparison mode: PASS" in line for line in log), runner="decks.py", runner_parts=("same_cells.py",),
    deck_files=(KLAYOUT + "/drc/ihp-sg13g2.drc", KLAYOUT + "/drc/rule_decks", KLAYOUT + "/lvs/sg13g2.lvs",
                KLAYOUT + "/lvs/rule_decks"),
    deck_seconds=1800, save_seconds=60, prepare=_prepare,
    via_keys=(("@secrets.via_up", "V"), ("@secrets.via_down", "Shift+V")), free_devices=True, attach_files=True,
    device_step_um=.005, bare_dimension_um=1e6)
