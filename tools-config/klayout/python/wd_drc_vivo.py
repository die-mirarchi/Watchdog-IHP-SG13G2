"""DRC en vivo de metales y vías SG13G2 para KLayout >= 0.30, sin modificar KLayout ni el PDK.

Mientras se dibuja o se mueve una forma marca en rojo las violaciones de separación. En reposo revisa la zona visible
(ancho, separación, área, tamaño y encierro de vías). Los valores salen del JSON del deck oficial.
Es una ayuda de dibujo: no ve cortos, FEOL, antena ni densidad. El bloque lo cierra scripts/drc/verificar_bloque.sh.
Lo carga pymacros/wd_drc_vivo.lym. Prueba: verification/layout/test_drc_vivo.py.
"""
import json
import os
import time

import pya

LADO_MAX = 120.0          # µm: con una vista más grande no se revisa
MARGEN = 2.1              # µm: algo más que la mayor separación (TM2.b = 2,0)
MARCAS_MAX = 200
E, P = pya.Region.Euclidian, pya.Region.Projection
EXTREMO = pya.Region.RectFilter(int(pya.Region.OneSideAllowed) | int(pya.Region.TwoOppositeSidesAllowed))
# De abajo hacia arriba: metal en las posiciones impares, corte en las pares. (nombre, capa, prefijo en el JSON)
PILA = [('Cont', 6, 'Cnt'), ('M1', 8, 'M1'), ('V1', 19, 'V1'), ('M2', 10, 'Mn'), ('V2', 29, 'Vn'), ('M3', 30, 'Mn'),
        ('V3', 49, 'Vn'), ('M4', 50, 'Mn'), ('V4', 66, 'Vn'), ('M5', 67, 'Mn'), ('TV1', 125, 'TV1'),
        ('TM1', 126, 'TM1'), ('TV2', 133, 'TV2'), ('TM2', 134, 'TM2')]
POS = {capa: i for i, (_, capa, _) in enumerate(PILA)}
RELLENO, SELLO = 22, (39, 0)


def leer_reglas(base=None):
    """Valores en µm del JSON que usa la DRC oficial. base: carpeta tech de KLayout del PDK."""
    base = base or pya.Technology.technology_by_name('sg13g2').base_path()
    with open(os.path.join(base, 'drc', 'rule_decks', 'sg13g2_tech_default.json'), encoding='utf-8') as f:
        return json.load(f)['drc_rules']


def revisar(leer, ventana, dbu, R, solo_separacion=None):
    """Violaciones que tocan la ventana (Box): lista de (regla, polígono en DBU).

    leer(capa, datatype) da la Region con las formas que tocan la ventana agrandada en MARGEN.
    solo_separacion: posición en PILA del metal que se está dibujando; se revisa solo su separación.
    """
    def u(x):
        return round(x / dbu)

    hallados = {}                                        # clave = (regla, polígono): el mismo par se ve de los dos lados

    def anotar(regla, res):
        for v in res.each():
            pol = v.polygon(0) if isinstance(v, pya.EdgePair) else v
            if pol.area() == 0:                          # bordes al ras: un recuadro que se vea
                pol = pya.Polygon(v.bbox().enlarged(u(0.01), u(0.01)))
            if pol.bbox().touches(ventana):
                hallados[regla, str(pol)] = (regla, pol)

    capas = {}

    def capa(i):
        if i not in capas:
            capas[i] = leer(PILA[i][1], 0).merged()
        return capas[i]

    zona = ventana.enlarged(u(MARGEN), u(MARGEN))
    for i in range(1, len(PILA), 2):
        if solo_separacion not in (None, i) or capa(i).is_empty():
            continue
        n, gds, p = PILA[i]
        m = capa(i)
        anotar(n + '.b', (m + leer(gds, RELLENO)).space_check(u(R[p + '_b']), False, E))
        for r in 'ef':                                   # separación junto a metal ancho (M1–M5)
            if p + '_' + r in R:
                mitad = u(R[f'{p}_{r}_w'] / 2)
                ancho = m.sized(-mitad).sized(mitad)
                # sin apantallar (último False): el deck oficial apantalla y no ve dos pistas anchas enfrentadas
                anotar(f'{n}.{r}', m.separation_check(ancho, u(R[f'{p}_{r}']), False, E, None,
                                                      u(R[f'{p}_{r}_cr']) + 1, None, False))
        if solo_separacion is not None:
            continue
        anotar(n + '.a', m.width_check(u(R[p + '_a']), False, E))
        if p in ('M1', 'Mn'):                            # área; si la forma sale de la zona leída, no se juzga
            chicos = m.with_area(0, u(R[p + '_d'] / dbu), False)
            anotar(n + '.d', pya.Region([q for q in chicos.each() if q.bbox().inside(zona)]))
    if solo_separacion is not None:
        return list(hallados.values())

    sello = leer(*SELLO)
    for i in range(0, len(PILA), 2):
        n, _, p = PILA[i]
        v = capa(i) - sello
        if v.is_empty():
            continue
        abajo, arriba = capa(i - 1) if i else None, capa(i + 1)
        sup = PILA[i + 1][0]
        if i == 0:                                       # contacto: solo el extremo de Metal1
            anotar('M1.c1', v.rectangles().enclosed_check(arriba, u(R['M1_c1']), True, P, None, None, None, False,
                                                        pya.Region.NoOppositeFilter, EXTREMO))
            continue
        lado = u(R[p + '_a'])
        anotar(n + '.a', v.with_bbox_min(lado, lado + 1, True) + v.with_bbox_max(lado, lado + 1, True))
        anotar(n + '.b', v.space_check(u(R[p + '_b']), False, E))
        for regla, metal, clave in ((n + '.c', abajo, p + '_c'),
                                    (n + '.d', arriba, p + '_d') if p[0] == 'T' else (sup + '.c', arriba, 'Mn_c')):
            anotar(regla, v - metal)
            anotar(regla, v.enclosed_check(metal, u(R[clave]), False, E))
        if p[0] != 'T':                                  # Mn.c1 no está en el JSON: en el deck vale 0,05, como Vn.c1
            for regla, metal, clave in ((n + '.c1', abajo, p + '_c1'), (sup + '.c1', arriba, 'Vn_c1')):
                anotar(regla, v.rectangles().enclosed_check(metal, u(R[clave]), True, P, None, None, None, False,
                                                          pya.Region.NoOppositeFilter, EXTREMO))
    return list(hallados.values())


def lector(celda, ventana, quitar=(), agregar=None):
    """Función leer() sobre la celda aplanada. quitar: formas propias que se están moviendo; agregar: {capa: Region}."""
    ly = celda.layout()
    m = round(MARGEN / ly.dbu)
    zona = ventana.enlarged(m, m)

    def leer(capa, dt):
        i = ly.find_layer(capa, dt)
        if i is None:
            r = pya.Region()
        elif dt == 0 and quitar:
            r = pya.Region()
            it = celda.begin_shapes_rec_overlapping(i, zona)
            while not it.at_end():
                s = it.shape()
                if (s.is_box() or s.is_path() or s.is_polygon()) and not (it.path() == [] and s in quitar):
                    r.insert(s.polygon.transformed(it.trans()))
                it.next()
        else:
            r = pya.Region(celda.begin_shapes_rec_overlapping(i, zona))
        if dt == 0 and agregar and capa in agregar:
            r = r + agregar[capa]
        return r
    return leer


class Marcas:
    def __init__(self):
        self.lista, self.previo = [], None

    def mostrar(self, vista, hallados, trans):
        clave = (id(vista), [(r, str(q)) for r, q in hallados[:MARCAS_MAX]], str(trans))
        if clave == self.previo:
            return
        self.borrar()
        self.previo = clave
        for _, q in hallados[:MARCAS_MAX]:
            k = pya.Marker(vista)
            k.set(trans * q)
            k.color, k.line_width, k.halo, k.dither_pattern = 0xff2020, 2, 1, 5
            self.lista.append(k)

    def borrar(self):
        for k in self.lista:
            k._destroy()
        self.lista, self.previo = [], None


def resumen(hallados):
    n = {}
    for r, _ in hallados:
        n[r] = n.get(r, 0) + 1
    return ', '.join(f'{r}×{c}' if c > 1 else r for r, c in sorted(n.items()))


def es_sg13g2(ly):
    return ly.technology_name in ('', 'sg13g2')


class Ganchos(pya.EditorHooks):
    """Separación de la forma que se dibuja, se mueve o se estira. Las instancias se revisan al soltarlas."""
    def __init__(self, reglas):
        super().__init__()
        self.R, self.activo, self.marcas = reglas, True, Marcas()
        self.ly, self.nuevas, self.quitar, self.trans = None, [], [], None

    def _empezar(self, cv):
        # KLayout destruye cv al volver de esta llamada: se guardan la vista, el layout y la celda
        self.vista, self.ly, self.celda = cv.view(), cv.layout(), cv.cell
        if not self.activo or not es_sg13g2(self.ly):
            self.ly = None
        self.nuevas, self.quitar = [], []

    def _terminar(self):
        self.marcas.borrar()
        self.ly, self.nuevas, self.quitar = None, [], []

    def _mirar(self):
        if self.ly is None:
            return
        por_capa = {}
        for capa, q in self.nuevas:
            por_capa.setdefault(capa, pya.Region()).insert(q)
        hallados = []
        for capa, r in por_capa.items():
            leer = lector(self.celda, r.bbox(), self.quitar, {capa: r})
            hallados += revisar(leer, r.bbox(), self.ly.dbu, self.R, POS[capa])
        if self.trans is not None:
            self.marcas.mostrar(self.vista, hallados, self.trans)

    def _agregar(self, capa, datatype, forma, trans, aplicada=None):
        if datatype == 0 and POS.get(capa, 0) % 2 and (forma.is_box() or forma.is_path() or forma.is_polygon()):
            q = forma.polygon
            self.nuevas.append((capa, q.transformed(aplicada) if aplicada is not None else q))
        self.trans = trans

    # dibujar
    def begin_create_shapes(self, cv, capa):
        self._empezar(cv)

    def begin_new_shapes(self):
        self.nuevas = []

    def create_shape(self, forma, trans):
        if self.ly is not None:
            c = self.vista.current_layer.current()       # la activa: tras una vía, la capa que pasa KLayout no es válida
            self._agregar(c.source_layer, c.source_datatype, forma, trans)

    def end_new_shapes(self):
        self._mirar()

    def end_create_shapes(self):
        self._terminar()

    # mover y estirar
    def begin_edit(self, cv):
        self._empezar(cv)

    def begin_edits(self):
        self.nuevas, self.quitar = [], []

    def _editar(self, obj, forma, trans, aplicada=None):
        if self.ly is not None and obj.shape is not None and not obj.path:
            self.quitar.append(obj.shape)
            info = self.ly.get_info(obj.layer)
            self._agregar(info.layer, info.datatype, forma, trans, aplicada)

    def transformed(self, obj, aplicada, trans):
        self._editar(obj, obj.shape, trans, aplicada)

    def modified(self, obj, forma, trans):
        self._editar(obj, forma, trans)

    def end_edits(self):
        self._mirar()

    def end_edit(self):
        self._terminar()


class Vivo:
    """Interruptor del menú y revisión en reposo de la zona visible."""
    def __init__(self):
        self.R = leer_reglas()
        self.ganchos = Ganchos(self.R)
        self.ganchos.register('wd_drc_vivo')
        self.marcas, self.texto = Marcas(), None
        self.mw = pya.Application.instance().main_window()
        self.accion = pya.Action()
        self.accion.title = 'DRC en vivo (metales y vías)'
        self.accion.checkable = self.accion.checked = True
        self.accion.on_triggered = self.cambiar
        self.mw.menu().insert_item('tools_menu.end', 'wd_drc_vivo', self.accion)
        self.reloj = pya.QTimer(self.mw)
        self.reloj.singleShot = True
        self.reloj.timeout = self.paso
        self.reloj.start(1000)

    def cambiar(self):
        self.ganchos.activo = self.accion.checked
        if not self.accion.checked:
            self.marcas.borrar()
            self.decir('DRC en vivo: apagado')

    def decir(self, texto):
        if texto != self.texto:
            self.texto = texto
            self.mw.message(texto, 8000)

    def paso(self):
        t = time.perf_counter()
        try:
            if self.accion.checked:
                self.mirar_vista()
        except Exception as e:                           # nunca molestar al editor: se informa y se sigue
            self.marcas.borrar()
            self.decir(f'DRC en vivo: {e}')
        # Revisar por tiempo cubre también deshacer, borrar y scripts; la pausa limita el gasto a ≈ 5 % de un núcleo.
        self.reloj.start(int(max(500, 20000 * (time.perf_counter() - t))))

    def mirar_vista(self):
        vista = self.mw.current_view()
        cv = vista.active_cellview() if vista is not None else None
        if cv is None or not cv.is_valid() or cv.cell is None or not es_sg13g2(cv.layout()):
            return self.marcas.borrar()
        caja = vista.box()
        if max(caja.width(), caja.height()) > LADO_MAX:
            self.marcas.borrar()
            return self.decir(f'DRC en vivo: acercar la vista a menos de {LADO_MAX:.0f} µm')
        dbu = cv.layout().dbu
        trans = pya.CplxTrans(dbu) * cv.context_trans()
        ventana = trans.inverted() * caja
        hallados = revisar(lector(cv.cell, ventana), ventana, dbu, self.R)
        self.marcas.mostrar(vista, hallados, trans)
        self.decir(f'DRC en vivo: {resumen(hallados) or "sin errores"} (zona visible)')


def iniciar():
    global vivo                                          # la referencia mantiene vivos el reloj y los ganchos
    vivo = Vivo()
