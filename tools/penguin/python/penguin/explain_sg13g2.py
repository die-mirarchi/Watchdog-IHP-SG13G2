# SPDX-License-Identifier: GPL-3.0-or-later
# Port of KLayout Penguin to IHP SG13G2, part of the Watchdog-IHP-SG13G2 repository, 2026-12-29.
"""Plain names for the layers, terminals and official DRC rules of IHP SG13G2."""
import re

from .tech import pya

_LAYERS = {
    "M1": "Metal1", "M2": "Metal2", "M3": "Metal3", "M4": "Metal4", "M5": "Metal5", "TM1": "TopMetal1", "TM2": "TopMetal2",
    "V1": "Via1", "V2": "Via2", "V3": "Via3", "V4": "Via4", "TV1": "TopVia1", "TV2": "TopVia2",
    "Cont": "contact (Cont)", "GatPoly": "polysilicon (GatPoly)", "Activ": "active area (Activ)", "NWell": "N well (NWell)",
    "pSD": "P+ implant (pSD)", "nSD": "nSD", "ThickGateOx": "3.3 V oxide (ThickGateOx)", "SalBlock": "SalBlock",
    "EXTBlock": "EXTBlock", "PolyRes": "resistor body (PolyRes)", "MIM": "capacitor plate (MIM)", "Vmim": "Vmim",
    "NSD": "N+ diffusion (Activ)", "PSD": "P+ diffusion (Activ, pSD)",
    "NTAP": "N well tap (Activ)", "PTAP": "substrate tap (Activ, pSD)",
}
_PINS = {"D": "drain", "S": "source", "G": "gate", "B": "body", "BN": "body", "P": "plus", "M": "minus",
         "c0": "top plate", "c1": "bottom plate"}
_MODELS = {"SG13_LV_NMOS": "1.2 V NMOS", "SG13_LV_PMOS": "1.2 V PMOS", "SG13_HV_NMOS": "3.3 V NMOS",
           "SG13_HV_PMOS": "3.3 V PMOS", "RSIL": "rsil resistor", "RPPD": "rppd resistor", "RHIGH": "rhigh resistor",
           "CAP_CMIM": "MIM capacitor", "DANTENNA": "antenna diode dantenna", "DPANTENNA": "antenna diode dpantenna"}
_MOS = ("SG13_LV_NMOS", "SG13_LV_PMOS", "SG13_HV_NMOS", "SG13_HV_PMOS")


_DECK = {"Metal": "M", "TopMetal": "TM", "Via": "V", "TopVia": "TV", "TopMetal1": "TM1", "Contact": "Cont"}


def rule_layers(text):
    """The drawn layers that the text of an official rule names, with the names of the PDK."""
    from .sg13g2 import SG13G2
    found = []
    for word, number in re.findall(r"\b([A-Za-z]+)(\d?)\b", text):
        name = _DECK.get(word, word) + number
        if name in SG13G2.layers and name not in found:
            found.append(name)
    return found


def layer(name):
    return _LAYERS.get(name, name)


def pin(name):
    base = name.partition("[")[0]
    return f"{_PINS[base]} ({name})" if base in _PINS else name


def model(name):
    return _MODELS.get(name.upper(), name.lower())


def sites(device):
    """Where this device is in its cell: the channels, or the body. Boxes in µm."""
    from . import schematic_sg13g2 as devices
    masks, _ = devices._drawn(devices._size(device))
    if device["model"] in _MOS:
        region = masks["Activ"] & masks["GatPoly"]
    else:
        region = masks.get({"CAP_CMIM": "MIM"}.get(device["model"], "PolyRes"))
    if region is None:
        region = pya.Region(devices.cell_box(device))
    boxes = [p.bbox() for p in region.each_merged()] if device["model"] in _MOS else [region.bbox()]
    return [(b.left * .001, b.bottom * .001, b.right * .001, b.top * .001) for b in boxes]


def channels(layers):
    """Every place that extracts as a transistor."""
    gate = (layers["GatPoly"] & layers["Activ"]) - layers["PolyRes"] - layers["RES"]
    p, thick = gate & layers["pSD"], layers["ThickGateOx"]
    n = (gate - layers["pSD"]) - layers["NWell"]
    p = p & layers["NWell"]
    return {"SG13_LV_NMOS": n - thick, "SG13_HV_NMOS": n & thick, "SG13_LV_PMOS": p - thick, "SG13_HV_PMOS": p & thick}


def unrecognized(kind, box, layers):
    """(reason, repair or "") when nothing in this box extracts as the transistor."""
    place = pya.Region(box)
    for name in ("GatPoly", "Activ"):
        if (place & layers[name]).is_empty():
            return f"There is no {layer(name)} here.", ""
    return misplaced(kind, box, layers) or ("The layers that form the device are damaged.", "")


def misplaced(kind, box, layers):
    """(reason, repair) when another layer changes a transistor, or only a part of it."""
    place, p = pya.Region(box), kind.endswith("PMOS")
    implant, well, thick = layers["pSD"], layers["NWell"], layers["ThickGateOx"]
    if not p and not (place & well).is_empty():
        return "An N well covers it. NMOS transistors belong outside of N wells.", "Move the N well or the device away from the other."
    if p and not (place - well).is_empty():
        return "The N well does not enclose it. PMOS transistors belong inside one.", "Enclose the whole device in an N well."
    if not p and not (place & implant).is_empty():
        return "pSD covers it, which makes it a P+ device.", "Move pSD away from this device."
    if p and not (place - implant).is_empty():
        return "pSD does not cover the whole gate.", "Cover the whole device with pSD."
    if "HV" in kind and not (place - thick).is_empty():
        return "ThickGateOx does not cover the whole gate.", "Cover the whole device with ThickGateOx."
    if "LV" in kind and not (place & thick).is_empty():
        return "ThickGateOx covers it, which makes it a 3.3 V device.", "Move ThickGateOx away from this device."
    return None


def tolerance(kind, name):
    """Relative deviation of a size that is still the same device."""
    return 0 if kind in _MOS else .01


_DRAWN = {**dict.fromkeys(_MOS, ("Activ", "GatPoly")), **dict.fromkeys(("RSIL", "RPPD", "RHIGH"), ("PolyRes",)),
          "CAP_CMIM": ("MIM",), "DANTENNA": ("Activ",), "DPANTENNA": ("Activ",)}
_FORMS = {**dict.fromkeys(_MOS, "GatPoly crosses Activ"), "RSIL": "GatPoly or PolyRes has the marks RES and EXTBlock",
          "RPPD": "poly has pSD and SalBlock", "RHIGH": "poly has pSD, nSD and SalBlock", "CAP_CMIM": "MIM lies on Metal5",
          "DANTENNA": "a diode mark covers N+ Activ outside of an N well", "DPANTENNA": "a diode mark covers P+ Activ in an N well"}


def device_advice(kind):
    """How to get rid of a device that nobody wanted."""
    kind = kind.upper()
    if kind not in _FORMS:
        return "Delete the shapes that form this device."
    return f"A device of type {model(kind)} appears where {_FORMS[kind]}. Move or delete the shapes here."


def drawn(kind):
    """The layers whose shapes form this device, the one with its size first."""
    return _DRAWN.get(kind.upper(), ())


def size_advice(kind):
    return "Check for " + (" or ".join(layer(name) for name in drawn(kind)) or kind) + " drawn over the device."


def substrate(devices):
    """(explanation, repair) when two nets meet in the P substrate."""
    text = "They meet through the P substrate. All P+ substrate taps form a single net."
    if devices:
        return text, f"Take the wire off the body terminal of {devices}, or connect it to the substrate net."
    return text, "Delete the P+ tap marked in red, or connect it to the substrate net, usually VSS."


# These report whole shapes or shared edges. The marked distance is not the length in question.
PROJECTED = frozenset(("Act.d", "Act.e", "Gat.e", "pSD.g", "pSD.k", "pSD.l", "MIM.f", "MIM.g", "LU.a", "LU.b", "LU.c", "LU.d",
                       "Offgrid"))
STRADDLE = frozenset()
WHOLE_NET = frozenset(code for code in ("Ant.a", "Ant.b", "Ant.c", "Ant.d", "Ant.e", "Ant.f"))
_HEAD = re.compile(r"^\s*(?:\d+(?:\.\d+)*\.?\s+)?(?:[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)?\s*:?\s+)?(?=M(?:in|ax)\b)")
_VALUE = re.compile(r"\s*(?:=|:|\bis\b)\s*([\d.]+)\s*(?:[uµμ]m)?[²2]?\s*$")
_KINDS = (("area", "area"), ("enclosure", "enclosure"), ("extension", "enclosure"), ("overlap", "enclosure"),
          ("space", "space"), ("separation", "space"), ("notch", "space"), ("width", "width"), ("size", "width"))
_REPAIRS = {
    ("space", "≥"): "Move one of them until they are {} apart, or join them if they are the same net.",
    ("width", "≥"): "Widen it to at least {}.", ("width", "≤"): "Make it at most {} wide.",
    ("width", "="): "Use exactly {}.",
    ("enclosure", "≥"): "Extend the outer layer to at least {} around the inner one, or move the inner one inward.",
    ("area", "≥"): "Enlarge the shape to at least {}."}
_FIXED = {
    "Offgrid": ("Off the 0.005 µm grid", "Snap the corners to the grid of 0.005 µm."),
    "LU": ("Too far from a well or substrate tap (latch-up)", "Add a tap closer to the marked diffusion."),
    "Ant": ("Antenna ratio too large for this gate", "Go up to a higher metal close to the gate, or add an antenna diode."),
    "Pin": ("A pin shape is not inside its metal", "Draw the pin inside the metal of the same layer."),
}


def _statement(code, text):
    """(statement without code and value, sign, value or None, kind)."""
    plain = _HEAD.sub("", " ".join(text.split()))
    match = _VALUE.search(plain)
    value = float(match[1]) if match else None
    plain = (plain[:match.start()] if match else plain).rstrip(" :=")
    lower = plain.casefold()
    first = min(((lower.find(word), kind) for word, kind in _KINDS if word in lower), default=(0, ""))[1]
    sign = "=" if "min. and max" in lower else "≤" if lower.startswith("max") else "≥"
    return plain, sign, value, first


def drc(code, text):
    """(title, explanation, repair, minimum in µm to compare with the marked distance or None)."""
    fixed = _FIXED.get(code) or _FIXED.get(code.split(".")[0])
    plain, sign, value, kind = _statement(code, text)
    if fixed:
        return f"{code} · {fixed[0]}", " ".join(text.split()), fixed[1], None
    if value is None or not kind:
        return f"{code} · {plain or code}", "This violates an official DRC rule.", "Check the place marked in red.", None
    unit = f"{value:g} µm" + ("²" if kind == "area" else "")
    repair = _REPAIRS.get((kind, sign), "Correct it to {}.").format(unit)
    measured = value if sign == "≥" and kind != "area" and code not in PROJECTED else None
    return f"{code} · {plain}", f"The official rule {code} asks for {sign} {unit}.", repair, measured


def brief(code, text):
    """(name, limit) of a rule. The name never holds a value."""
    fixed = _FIXED.get(code) or _FIXED.get(code.split(".")[0])
    if fixed:
        return f"{fixed[0]} [{code}]", ()
    plain, sign, value, kind = _statement(code, text)
    name = re.sub(r"(?i)^min\. and max\.\s*|^(?:min|max)\.?\s*", "", plain) or code
    # Text behind " (" would fold several rules into one group of the list.
    name = f"{name.replace(' (', ', ').replace(')', '')} [{code}]"
    if value is None or not kind:
        return name, ()
    return name, (sign, value, kind, "" if kind == "area" or code in PROJECTED else {"≥": "<", "≤": ">", "=": "!="}[sign])
