#!/usr/bin/env python3
"""Prepara el GDS de wd_clkmon (adaptado de flatten_osc.py) para PEX con magic: borra las etiquetas de las subceldas (bias, comparadores, schmitt,
celdas estándar: al aplanar se mezclan VP/VN/OUT/A/B/Y de celdas distintas), aplana y agrega etiquetas de sondeo en las
redes internas del nivel superior. Solo afecta el GDS temporal de extracción (wd_clkmon_flat.gds), no el del repo.
Uso: python3 flatten_clkmon.py <wd_clkmon.gds> <salida_flat.gds>
  o   klayout -zz -r flatten_osc.py -rd src=<wd_clkmon.gds> -rd dst=<salida_flat.gds>"""
import sys
try:
    import pya
except ImportError:
    import klayout.db as pya
try: SRC, DST = src, dst                                  # klayout -zz -r ... -rd src=... -rd dst=...
except NameError: SRC, DST = sys.argv[1], sys.argv[2]
# (nombre, capa de metal, capa de texto, x, y) en µm: sobre pistas del nivel superior (ver docs/layout/wd_clkmon_layout.md §3.2)
PROBES = [('A', (30, 0), (30, 25), 24.00, 19.00),       # M3 de A (y = 19,00) hacia MN1/xsa
          ('B', (30, 0), (30, 25), 24.00, 19.53),       # M3 de B (y = 19,53) hacia xsb/MN2
          ('G', (30, 0), (30, 25), 20.00, 28.62),       # M3 de las compuertas del espejo
          ('SA', (10, 0), (10, 25), 32.20, 24.00),      # M2 xsa.OUT -> xn.A
          ('CLKN', (10, 0), (10, 25), 33.55, 26.00),    # M2 xi1.Y
          ('CLKP', (10, 0), (10, 25), 35.37, 22.00)]    # M2 xi2.Y -> MN1.G
ly = pya.Layout(); ly.read(SRC); top = ly.cell('wd_clkmon')
for c in ly.each_cell():
    if c.cell_index() == top.cell_index(): continue
    for li in ly.layer_indexes():
        sh = c.shapes(li); txt = [s for s in sh.each() if s.is_text()]
        for s in txt: sh.erase(s)
top.flatten(-1, True)
for c in [c for c in ly.each_cell() if c.cell_index() != top.cell_index()]: ly.delete_cell(c.cell_index())
for name, ml, tl, x, y in PROBES:
    lm = ly.find_layer(*ml)
    p = pya.DPoint(x, y).to_itype(ly.dbu); hit = pya.Region(top.shapes(lm)).interacting(pya.Region(pya.Box(p, p).enlarged(1)))
    if hit.is_empty(): sys.exit(f'sondeo {name}: no hay metal {ml} en ({x}, {y})')
    top.shapes(ly.layer(*tl)).insert(pya.DText(name, pya.DTrans(pya.DVector(x, y))))
texts = sorted({s.text_string for li in ly.layer_indexes() for s in top.shapes(li).each() if s.is_text()})
print('etiquetas:', texts)
ly.write(DST)
