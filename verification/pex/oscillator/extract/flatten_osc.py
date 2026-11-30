#!/usr/bin/env python3
"""Prepara el GDS del oscilador para PEX con magic: borra las etiquetas de las subceldas (bias, comparadores, schmitt,
celdas estándar: al aplanar se mezclan VP/VN/OUT/A/B/Y de celdas distintas), aplana y agrega etiquetas de sondeo en las
redes internas del nivel superior. Solo afecta el GDS temporal de extracción (wd_oscillater_flat.gds), no el del repo.
Uso: python3 flatten_osc.py <wd_oscillater.gds> <salida_flat.gds>
  o   klayout -zz -r flatten_osc.py -rd src=<wd_oscillater.gds> -rd dst=<salida_flat.gds>"""
import sys, pya
try: SRC, DST = src, dst                                  # klayout -zz -r ... -rd src=... -rd dst=...
except NameError: SRC, DST = sys.argv[1], sys.argv[2]
# (nombre, capa de metal, capa de texto, x, y) en µm: sobre pistas del nivel superior (ver verification/layout/wd_oscillater_build.py)
PROBES = [('VC', (30, 0), (30, 25), 80.00, 33.38),      # pista M3 de VC entre comparadores
          ('VH', (10, 0), (10, 25), 62.12, 60.00),      # tronco M2 t1
          ('VL', (10, 0), (10, 25), 62.82, 52.00),      # tronco M2 t2
          ('SET', (10, 0), (10, 25), 93.26, 12.00),     # tronco M2 r0
          ('RST', (10, 0), (10, 25), 93.96, 20.00),     # tronco M2 r1
          ('CHG', (30, 0), (30, 25), 75.00, 5.90),      # pista M3 yCHG
          ('NCHG', (30, 0), (30, 25), 70.50, 6.60),     # pista M3 yNCHG
          ('DRIVE', (30, 0), (30, 25), 85.00, 8.70)]    # pista M3 yDRV
ly = pya.Layout(); ly.read(SRC); top = ly.cell('wd_oscillater')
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
