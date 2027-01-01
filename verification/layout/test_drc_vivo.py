"""Compara el DRC en vivo (tools-config/klayout/python/wd_drc_vivo.py) con la DRC oficial. En el contenedor:

    klayout -b -r verification/layout/test_drc_vivo.py                                (bloques cerrados y celda sembrada)
    klayout -b -r verification/layout/test_drc_vivo.py -rd oficial=<carpeta run_drc>  (además compara con sus .lyrdb)

Escribe build/drc_vivo/siembra.gds: un caso por baldosa de 40 µm, cada uno con una violación conocida o en el límite legal.
"""
import glob
import os
import sys
import xml.etree.ElementTree as ET

import pya

REPO = os.environ.get('WD_REPO', '/workspace')
sys.path.insert(0, REPO + '/tools-config/klayout/python')
import wd_drc_vivo as w  # noqa: E402

R = w.leer_reglas(os.environ['PDKPATH'] + '/libs.tech/klayout/tech')
PASO, FILA = 40000, 12
METALES = [('M1', 8, 'M1'), ('M2', 10, 'Mn'), ('M3', 30, 'Mn'), ('M4', 50, 'Mn'), ('M5', 67, 'Mn'),
           ('TM1', 126, 'TM1'), ('TM2', 134, 'TM2')]
VIAS = [('V1', 19, 'V1', 0), ('V2', 29, 'Vn', 1), ('V3', 49, 'Vn', 2), ('V4', 66, 'Vn', 3),
        ('TV1', 125, 'TV1', 4), ('TV2', 133, 'TV2', 5)]


def casos():
    """(nombre, reglas que deben saltar, [(capa, x0, y0, x1, y1) en nm])"""
    def nm(clave):
        return round(R[clave] * 1000)
    for n, g, p in METALES:
        a, b = nm(p + '_a'), nm(p + '_b')
        yield n + ' legal', set(), [(g, 0, 0, a, 9000), (g, a + b, 0, 2 * a + b, 9000)]
        yield n + '.a', {n + '.a'}, [(g, 0, 0, a - 10, 9000)]
        yield n + '.b', {n + '.b'}, [(g, 0, 0, a, 9000), (g, a + b - 10, 0, 2 * a + b - 10, 9000)]
        if p in ('M1', 'Mn'):
            e = nm(p + '_e')
            yield n + '.d', {n + '.d'}, [(g, 0, 0, 250, 350)]
            yield n + '.e', {n + '.e'}, [(g, 0, 0, 600, 5000), (g, 590 + e, 0, 790 + e, 5000)]
            yield n + '.e dos anchas', {n + '.e'}, [(g, 0, 0, 600, 5000), (g, 590 + e, 0, 1190 + e, 5000)]
            yield n + '.e corto', set(), [(g, 0, 0, 600, 5000), (g, 600 + e - 10, 4200, 1000 + e, 9000)]
            yield n + '.f', {n + '.f'}, [(g, 0, 0, 12000, 12000), (g, 12590, 0, 13200, 12000)]
            yield n + '.f dos anchas', {n + '.f'}, [(g, 0, 0, 12000, 12000), (g, 12590, 0, 24600, 12000)]
    for n, g, p, k in VIAS:
        a, b = nm(p + '_a'), nm(p + '_b')
        inf, sup = METALES[k][1], METALES[k + 1][1]
        ancho = 3000 if p[0] == 'T' else 1000
        placas = [(inf, 0, 0, 4 * ancho, 4 * ancho), (sup, 0, 0, 4 * ancho, 4 * ancho)]
        yield n + ' legal', set(), placas + [(g, ancho, ancho, ancho + a, ancho + a)]
        yield n + '.a', {n + '.a'}, placas + [(g, ancho, ancho, ancho + a, ancho + a + 10)]
        yield n + '.b', {n + '.b'}, placas + [(g, ancho, ancho, ancho + a, ancho + a),
                                              (g, ancho + a + b - 10, ancho, ancho + 2 * a + b - 10, ancho + a)]
        ci = n + '.c'
        cs = n + '.d' if p[0] == 'T' else METALES[k + 1][0] + '.c'
        yield ci, {ci}, [placas[1], (inf, ancho, 0, 4 * ancho, 4 * ancho), (g, ancho, ancho, ancho + a, ancho + a)]
        yield cs, {cs}, [placas[0], (sup, ancho, 0, 4 * ancho, 4 * ancho), (g, ancho, ancho, ancho + a, ancho + a)]
        if p[0] != 'T':                                  # esquina: 10 nm a dos lados contiguos
            cs1 = METALES[k + 1][0] + '.c1'
            yield n + '.c1', {n + '.c1'}, [placas[1], (inf, 990, 990, 4000, 4000), (g, 1000, 1000, 1000 + a, 1000 + a)]
            yield cs1, {cs1}, [placas[0], (sup, 990, 990, 4000, 4000), (g, 1000, 1000, 1000 + a, 1000 + a)]


ok = True
for f in sorted(glob.glob(REPO + '/design/blocks/*/layout/*.gds')):
    ly = pya.Layout()
    ly.read(f)
    top = ly.top_cell()
    r = w.resumen(w.revisar(w.lector(top, top.bbox()), top.bbox(), ly.dbu, R))
    if os.path.basename(f) == 'wd_por.gds':              # todavía es un kit de dispositivos sin rutear
        print(f'{top.name:15s} {r or "sin errores"} (kit sin rutear, no cuenta)')
        continue
    ok &= not r
    print(f'{top.name:15s} {r or "sin errores"}')

ly = pya.Layout()
top = ly.create_cell('siembra')
lista = list(casos())
for i, (_, _, cajas) in enumerate(lista):
    for g, *c in cajas:
        top.shapes(ly.layer(g, 0)).insert(pya.Box(*c).moved(i % FILA * PASO, i // FILA * PASO))
os.makedirs(REPO + '/build/drc_vivo', exist_ok=True)
ly.write(REPO + '/build/drc_vivo/siembra.gds')

nuestras = {n + '.' + s for n, _, _ in METALES for s in ('a', 'b', 'c', 'c1', 'd', 'e', 'f')} | \
           {n + '.' + s for n, _, _, _ in VIAS for s in ('a', 'b', 'c', 'c1', 'd')}
deck = None
if 'oficial' in globals():
    deck = [set() for _ in lista]
    archivos = glob.glob(oficial + '/*.lyrdb')           # noqa: F821  (variable de -rd)
    assert archivos, 'no hay .lyrdb en ' + oficial       # noqa: F821
    for f in archivos:
        db = pya.ReportDatabase('')
        db.load(f)
        for it in db.each_item():
            regla = db.category_by_id(it.category_id()).name()
            for v in it.each_value():
                q = v.edge_pair() if v.is_edge_pair() else v.polygon() if v.is_polygon() else v.box() if v.is_box() else None
                if q and regla in nuestras:
                    c = (q if isinstance(q, pya.DBox) else q.bbox()).center()
                    i = round((c.x - 5) * 1000 / PASO) + FILA * round((c.y - 5) * 1000 / PASO)
                    deck[i].add(regla)


def comparable(reglas):
    """En el deck, Vn.c1 incluye a Vn.c: con las dos presentes cuenta solo la primera."""
    return {r for r in reglas if not (r.endswith('.c1') and r[:-1] in reglas)}


mal, ciegos = 0, []
for i, (nombre, espera, _) in enumerate(lista):
    x, y = i % FILA * PASO, i // FILA * PASO
    b = pya.Box(x - 5000, y - 5000, x + 25000, y + 25000)
    vivo = {r for r, _ in w.revisar(w.lector(top, b), b, ly.dbu, R)}
    if deck and nombre.endswith('dos anchas') and not deck[i]:
        ciegos.append(nombre)                            # el deck apantalla .e y .f y no ve este caso
        deck[i] = vivo
    if not espera <= vivo or (not espera and vivo) or (deck and comparable(deck[i]) != comparable(vivo)):
        mal += 1
        print(f'  {nombre}: esperado {sorted(espera)}, en vivo {sorted(vivo)}, oficial {sorted(deck[i]) if deck else "-"}')
print(f'siembra: {len(lista) - mal}/{len(lista)} casos bien' + (' (iguales a la DRC oficial)' if deck else ''))
if ciegos:
    print('la DRC oficial no detecta:', ', '.join(ciegos))
ok &= not mal
# en vuelo: una forma que todavía no está en la celda, y una que se mueve (se ignora su posición original)
ly = pya.Layout()
top = ly.create_cell('vuelo')
m2 = ly.layer(10, 0)
top.shapes(m2).insert(pya.Box(0, 0, 5000, 200))
s = top.shapes(m2).insert(pya.Box(300, 1000, 5000, 1200))
for y, quitar, espera in ((410, [], ''), (400, [], 'M2.b'), (900, [s], ''), (400, [s], 'M2.b')):
    r = pya.Region(pya.Box(400, y, 1400, y + 200))
    v = w.resumen(w.revisar(w.lector(top, r.bbox(), quitar, {10: r}), r.bbox(), ly.dbu, R, w.POS[10]))
    ok &= v == espera
    print(f'en vuelo, y = {y}: {v or "sin errores"}' + ('' if v == espera else f'  <- esperado {espera or "nada"}'))
print('OK' if ok else 'FALLA')
pya.Application.instance().exit(0 if ok else 1)
