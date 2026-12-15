# wd_clkmon: layout (ruteado; falta verificación oficial)

Estado 03/12/2026: **ruteado completo en M1–M3** (por encima solo las pilas de vías a las placas de CA/CB). DRC `main`
0, comparación de netlists «coinciden» (§3.2). Falta DRC con antena y LVS oficiales en el contenedor, y PEX.
`verification/layout/wd_clkmon_place.py` →
`design/blocks/clkmon/layout/wd_clkmon.gds` · 37,44 × 30,50 µm (1142 µm²). Diseño eléctrico: rediseño del 03/12
(Documento único §10.1).

## 1. Floorplan

Arreglo propuesto por Diego y completado con anillos (la primera propuesta de filas apiladas ocupaba 1625 µm²).

| Zona | Contenido | Criterio |
|---|---|---|
| Abajo | CA \| CB (MIM 16×16, Metal5 a 0,66 µm) con RB (rhigh b = 47) rotada 180° debajo | RB no ocupa área; la placa M5 a VSS la blinda. Terminales de RB arriba: izquierdo = VSS (al anillo), derecho = G (bajo la lógica) |
| Arriba izq. | MP1[9:0] \| MP2[9:0] (0,15/10, paso 0,92 µm) en un NWell común con anillo ntap y pSD continuo | Columnas pegadas, mismo sentido. [0] abajo (salida A/B), [9] arriba (fuente = VDD): A y B salen juntas al centro, junto a los MIM |
| Arriba centro | xsb (rot 270) y MP0 debajo, con NWell y ntap propios | MP0 cerca de la lógica y de la salida G de RB |
| Arriba der. | xsa, xi2, xn, xi1 (rot 90), espalda con espalda con xsb (riel VDD compartido) | Fila estándar vertical: rieles con taps propios |
| Derecha | MN1 (abajo, junto a xsa y xi2) y MN2 (arriba, junto a xi1 y del lado de xsb) | ThickGateOx separado de los lv; conexiones cortas a A/CLKP y B/CLKN |
| Contorno | Anillo ptap (Activ/M1 0,30 µm) a 0,6 µm | Taps de sustrato de RB, MIM y MN1/MN2 |

Separaciones elegidas: anillo ntap a 0,40 µm del pSD; NWell del espejo a 1,0 µm de la lógica; NWell de MP0 a 0,62 µm
del de xsa (NW.b, misma red tras rutear); MIM–NWell 0,45 µm.

## 2. Verificación de la ubicación

`verification/layout/check_placement.py` (KLayout 0.30 en Python; la DRC oficial no corre con 0.28):
separaciones entre dispositivos 0, pSD.b 0, NW.b (0,62) 0, Activ fuera de pozo ≥ 0,31 µm, nBuLay generado sin NBL.a/b,
LU: todo MOS con su tap a ≤ 20 µm. **Antes de rutear quedan 3 NW.b1** (los tres NWell son redes distintas hasta unirlos
a VDD).

## 3. Propuesta de ruteo

Figura: `Claude outputs/clkmon_floorplan_03-12/wd_clkmon_ruteo.png`. Capas como en el oscilador: M1 horizontal, M2
vertical, M3 horizontal, TM1 vertical. Señales 0,20 µm; VDD/VSS 0,5 µm (µA: la electromigración no limita).

| Orden | Red | Recorrido |
|---|---|---|
| 1 | VSS | Anillo ptap (M1). Placas M5 de CA/CB: pilas M1→M5 en el margen de 0,6 µm de M5 alrededor del MIM, cortas al anillo. RB izquierdo → anillo (M1). Rieles VSS de las dos filas (x = 26,92 y 34,48) → anillo arriba. Fuentes de MN1/MN2 → anillo derecho |
| 1 | VDD | Anillo ntap del espejo; MPx[9].S (extremo interior, arriba) unidas en M1 y al anillo. Tap de MP0 → riel VDD de la lógica (x ≈ 30,7) en M1 por el canal inferior. Bus M3 arriba (y ≈ 29,4) del anillo ntap al riel VDD de la lógica y al pin |
| 2 | G | Una espina de poly por columna (sobre el campo, entre unidades, dentro del rango de poly) une las 10 compuertas; contacto arriba de cada columna → M2 → M3 por arriba (y ≈ 29,9) → M2 en x ≈ 26,0 (entre el espejo y xsb) baja a MP0 (compuerta y drenador) → M3 por el canal sobre los MIM (y ≈ 18,3) → terminal derecho de RB |
| 3 | A / B | MPx[0].D en el extremo interior de abajo → M2 corto → M3 paralelas (A y = 19,10; B y = 19,55) hacia la derecha. A: a xsa.IN y MN1.D. B: sube en M2 (x ≈ 26,45) a xsb.IN y sigue en M3 arriba a MN2.D. Placas superiores: pila M3→TM1 sobre el espejo y TM1 de 1,64 µm bajando sobre CA (x ≈ 11) y CB (x ≈ 20,4) |
| 4 | Reloj y salidas | CLK (pin) → xi1.A. CLKN = xi1.Y → MN2.G (M1) y xi2.A (M2 saltando xn). CLKP = xi2.Y → MN1.G (M2 por el borde derecho). SA = xsa.OUT → xn.A; SB = xsb.OUT → xn.B (M3 a través del riel compartido). xn.Y → CLK_LOST |
| 5 | Pines | Borde superior derecho: VDD, CLK, CLK_LOST, VSS. Revisar contra el floorplan del top |

Serpentinas (fuente de [9] en el extremo interior): uniones interiores [8]–[7], [6]–[5], [4]–[3], [2]–[1]; exteriores
[9]–[8], [7]–[6], [5]–[4], [3]–[2], [1]–[0]. Tramos de M1 vertical cortos (paso 0,92 µm).

## 3.1 Ruteado (03/12)

Figuras: `Claude outputs/clkmon_floorplan_03-12/wd_clkmon_ruteo_espejo.png` y `wd_clkmon_pines.png`.

| Red | Hecho |
|---|---|
| Serpentinas | M1 de 0,20 µm sobre las columnas de contactos: exteriores [0]-[1] … [8]-[9], interiores [1]-[2] … [7]-[8] |
| VDD del espejo | Fuentes de MP1[9] y MP2[9] (interiores) unidas en M1 + tronco de 0,64 µm al anillo ntap |
| G | Una espina de poly de 0,30 µm por columna, simétricas respecto del eje (x = 11,65 y 14,95), **contacto doble** sobre [9] (pad apoyado sobre su poly) y M3 de 0,30 µm (y = 28,62) hasta x = 26,0. Ancho suficiente: sin corriente DC, 213 Ω × 0,23 pF ≈ 25 ps frente a τ(G) ≈ 1 µs |
| A / B | Bajan en M1 desde [0] (interior), una vía a M2 y otra a M3; salen en M3 de 0,30 µm paralelas (A y = 19,00; B y = 19,53) hasta x = 26,0 |
| Bus VDD | M3 de 0,50 µm (y = 29,25–29,75): anillo ntap del espejo (2 vías) → riel VDD de la lógica (2 vías, riel extendido) |
| Contorno | `prBoundary` (189/4) sobre todo el bloque, incluido el pSD del anillo (−0,03 µm) |
| Pines | Borde superior, forma `.pin` + etiqueta `.text` (como schmitt): VDD (M2, x = 29,5, desde el bus M3 con una vía), CLK_LOST (M2 desde xn.Y, x = 31,6), CLK (M2 desde xi1.A, x = 32,8), VSS (M1 sobre el anillo ptap, x = 35,7) |

Verificación: DRC oficial (tabla `main`, KLayout 0.28 con el deck sin `absolute`) sin errores del ruteo; quedan
2 NW.b1 + 2 NBL.c + 3 NBL.d, todos del NWell de MP0, que todavía no está unido a VDD. Extracción con el deck LVS:
dos cadenas de 10 unidades en serie desde VDD, las 20 compuertas en una red, bulk a VDD, CLK a xi1 y CLK_LOST de xn.
Antena (a mano, el deck no corre en 0.28): G tiene 30 µm² de compuerta frente a ≈ 5 µm² de poly y ≈ 4 µm² de M3, y
A/B llegarán a drenadores: sin riesgo. Orientación: M2 y M3 sin tramos contra su dirección; en M1 solo los anillos y
las serpentinas de 1,18 µm (tramos locales entre unidades vecinas).

## 3.2 Ruteo del resto (03/12): solo M1–M3

Figuras: `Claude outputs/clkmon_floorplan_03-12/wd_clkmon_ruteado.png` y `wd_clkmon_ruteado_logica.png`.

| Red | Recorrido |
|---|---|
| G | M2 x = 26,0 (canal espejo–MP0) desde el M3 de las compuertas; MP0: drenador por M1 (y = 21,3) y compuerta con contacto doble sobre el Activ, unida al drenador; M3 y = 18,3 sobre el borde de los MIM hasta x = 34,41 y M2 bajo el Metal5 de CB al terminal derecho de RB. Vías dobles en todo el camino |
| A | M3 y = 19,00 hasta MN1: pila M3→TM1 en x = 12,0 a CA, M2 x = 33,47 a xsa.IN, M2 a MN1.D (terminal de abajo) |
| B | M3 y = 19,53: pila M3→TM1 en x = 20,7 a CB; M2 x = 27,93 (sobre MP0) a xsb.IN; M3 y = 28,055 a MN2.D (terminal de arriba) |
| Placas superiores | Pila M3→TopMetal1 a ≥ 0,6 µm del Metal5 y toma TM1 vertical de 1,64 µm hasta la placa (TM1 es vertical) |
| Placas inferiores y RB | Pilas M1→M5 dobles en el margen libre de M5 (x = 1,2 y 35,66; y = 3, 9, 15) con tiras M1 al anillo ptap; RB izquierdo comparte la de y = 17,09 |
| SA | xsa.OUT (pad M1 de 0,30 µm sobre el OUT de 0,16 µm) → M3 → M2 x = 32,20 → M3 → xn.A |
| SB | xsb.OUT → M3 → M2 x = 30,45 → M3 y = 25,99 → xn.B |
| CLKN | xi1.Y → M2 x = 33,55 → M3 a xi2.A y M3 y = 27,64 a la compuerta de MN2 |
| CLKP | xi2.Y → M3 y = 25,045 → M2 x = 35,37 → compuerta de MN1 |
| Compuertas hv | Contacto sobre el poly a la izquierda, dentro del ThickGateOx (0,27 µm del Activ) |
| VSS | Fuentes de MN1 (arriba) y MN2 (abajo) en M1 al anillo derecho; rieles VSS de las dos filas extendidos al anillo superior (pin VSS junto a la lógica) |
| VDD | Fuente y barra ntap de MP0 al riel VDD de la lógica (dos tiras M1): une el último NWell |

Verificación (entorno de Claude, KLayout 0.28):

| Paso | Resultado |
|---|---|
| DRC oficial, tabla `main` | **0** (sin los NW.b1/NBL del pozo de MP0: ya está a VDD) |
| Extracción (deck LVS de IHP) | 26 dispositivos, 5 subcircuitos, 29 redes, igual que el esquemático |
| Comparación de netlists (`verification/layout/lvs_compare.py`) | **Coinciden** con RB en `l_lvs` = 15,67 µm, `ps_lvs` = 0,18 µm. Pruebas negativas: una compuerta cambiada, un L distinto o RB con l = 14,5 µm dan «no coinciden» |
| Orientación | M2, M3, M4, TM1 sin tramos contra su dirección; en M1 solo anillos, rieles extendidos y serpentinas |
| Antena (a mano) | Placas TM1 de A/B: los drenadores ya están unidos por M1–M3 al grabar TM1. G: 36 µm² de compuerta frente a ≈ 7 µm² de metal. CLKP/CLKN: ≈ 1,4 µm² de M2/M3 sobre 0,135 µm² de compuerta hv (relación ≈ 10) y unidos a drenadores |

El LVS oficial no lee el netlist del esquemático en KLayout 0.28 (la referencia queda vacía, también con schmitt):
la comparación se hizo con `lvs_compare.py` (klayout 0.30 de pip) sobre el netlist extraído por el deck oficial.
`.sch`: RB lleva `l_lvs`/`ps_lvs`/`lvs_format` como R4 del oscilador (la simulación sigue con l = 14,5 µm).

## 4. Pendiente

1. Re-exportar el netlist LVS desde xschem (RB con `l_lvs`) y correr en el contenedor la DRC oficial **con antena** y
   el LVS oficial: `--run_mode=deep --disable_tap_extraction --combine_devices`.
2. ~~PEX y simulación de la detección con parásitos~~ **Hecho 04/12** (`verification/pex/clkmon/`, VACASK): PASS en
   ss/tt/ff. C parásita de A/B ≈ 10,7 fF cada una (simétricas); detección +2,6…+3,5 % (sch 216–1945 µs → PEX
   223–1998 µs, dentro de 185–2500 µs); V(A)/V(B) con reloj −4 %; I_DD y V(G) sin cambio. Falta repetirlo en ngspice.
