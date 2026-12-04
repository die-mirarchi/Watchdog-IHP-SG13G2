# Layout: flujo y lecciones

Guía para F1–F4, armada con lo aprendido en schmitt, bias, comp_sup, comp_inf y wd_oscillater (29–30/11/2026).
Prácticas de apareamiento, resistores, MIM y taps: [buenas_practicas_analogico.md](buenas_practicas_analogico.md).

## 1. Flujo por bloque

0. Kit de dispositivos, floorplan y ubicación con anillos (§9), propuesta de ruteo (§10).
1. Generador `verification/layout/<bloque>_build.py` → `design/blocks/<bloque>/layout/<bloque>.gds` (regla propia: L ≤ 10 µm).
2. **Extraer la conectividad y compararla con el `.sch` antes de confiar en el DRC**: el primer schmitt tenía N_MID en
   corto con VSS y pasaba DRC.
3. DRC y LVS de control (entorno de Claude: KLayout 0.28, deck adaptado sin `absolute`, extra rules ni
   `flag_missing_ports`), después los **oficiales** en el contenedor (KLayout 0.30.11). Solo los oficiales cierran un bloque.
4. PEX con magic y simulación esquemático vs PEX en las esquinas del bloque (`verification/pex/<bloque>/`).
5. Documentar en `docs/layout/<bloque>_layout.md` (tamaño, resultados, ruteo, desvíos del PEX) y actualizar TASKS.

## 2. Formato de celda estándar sg13g2 (medido sobre `sg13g2_stdcell.gds`)

| Elemento | Valor |
|---|---|
| Alto / sitio | 3,78 µm / 0,48 µm (ancho = n × 0,48 µm), origen en (0,0) |
| Rieles M1 | 0,44 µm centrados en y = 0 y y = 3,78 (±0,22), a todo el ancho |
| Taps | Activ de 0,30 µm a todo el ancho bajo cada riel; ptap con pSD (−0,07…W+0,07, ±0,18) |
| Contactos de tap | en la grilla de 0,48 µm (centros en x = 0,24 + 0,48·k), para coincidir con la fila volteada |
| NWell | (−0,24; 1,75)–(W+0,24; 4,17) |
| pSD de la fila P | (−0,07; 1,76)–(W+0,07; 3,60) |
| M1 interno de otras redes | ≥ 0,44 µm de los bordes (riel "ancho": aplica M1.e = 0,22 µm) |

- Probar con DRC tres contactos: misma fila, fila volteada propia y **fila volteada con celdas estándar** (la que
  detecta riel angosto y contactos fuera de grilla).
- En solo Metal1: ordenar transistores para que los enlaces crucen solo columnas de riel local; realimentaciones al
  riel opuesto por cuadrantes vacíos; compuertas por poly bajo el M1.
- Difusión compartida con PCells: corrimiento = ancho de Activ − 0,30 µm (0,51 µm con L = 0,13); solo entre W iguales.

## 3. Celdas propias como librería

- Un GDS no referencia otro archivo: una subcelda copiada queda congelada.
- `scripts/klayout/install_wd_libraries.py` registra cada `design/blocks/*/layout/*.gds` como librería `WD_<archivo>`;
  KLayout la actualiza al abrir (o Macros → «Watchdog: recargar librerías»).
- DRC/LVS por línea de comando leen la copia guardada: tras cambiar una celda, abrir y guardar el bloque (o correr su
  `*_build.py`) antes de verificar.

## 4. DRC

| Regla | Dónde apareció | Solución |
|---|---|---|
| NBL.b | NWell con muescas (PMOS + ntap) | Un NWell rectangular común |
| M1.d, M2.d–M4.d (área mínima) | Capas intermedias de pilas de vías; contactos de compuerta aislados | Pads de 0,4 × 0,4 µm en las pilas; M1 de 0,30 × 0,34 µm en los contactos |
| Sal.b, EXTB.b | Entre tramos de resistores | Rellenar los bloqueos entre tramos |
| Ant.b (TopMetal1/2) | Placas de CT (≈ 16 000 µm²) a compuertas de los comparadores (relación 267 > 200) | Diodo `sg13g2_antennanp` en la red (límite 20 000, Ant.e); agregarlo también al `.sch` |
| TM1.a | Tomas de TopMetal1 | Pad de 1,64 µm |

## 5. LVS (KLayout, deck IHP)

- Netlist del esquemático exportado en **modo LVS de xschem** (Simulation → «LVS netlist: Top level is a .subckt»);
  el de simulación da «Can't find a schematic counterpart».
- Opciones de `run_lvs.py`:

| Opción | Cuándo |
|---|---|
| `--disable_tap_extraction` | Siempre (taps no dibujados en el esquemático) |
| `--purge_devices` | Resistores dummy con todos los terminales a una red (en la GUI: `scripts/klayout/patch_lvs_gui_purge_devices.py`; «Purge» común no alcanza) |
| `--combine_devices` | Transistores partidos en dedos o PCells separadas |
| `--run_mode=deep` | Bloques con celdas estándar: en modo plano sus etiquetas internas dan «Port mismatch» |

- Resistores en serie con igual `w`, `ps`, `b` se suman en `l` (unidades rectas sin tocar el esquemático).
- **Resistores doblados (b > 0):** el deck extrae `l` = arista mínima + w y `ps` = 0,18 µm; el símbolo xschem no
  escribe `ps`. Solución: `lvs_format` de instancia con `l_lvs`/`ps_lvs` (RT: 106,875 µm / 0,18 µm); la simulación
  sigue con 104,70 µm. Alternativa: `scripts/lvs/lvs_netlist_fix.py`.

## 6. PEX (magic ≥ 8.3.573, tech `ihp-sg13g2`)

- **Aplanar el GDS antes** (KLayout `flatten`); si no, el tap de la subcelda queda sin NWell y el pozo flota. Al
  aplanar, borrar las etiquetas de las subceldas y agregar etiquetas de sondeo en el nivel superior.
- `ext2spice lvs`, `cthresh 0`, `extresist on` (solo vuelca las R sobre su umbral: en la práctica, alimentación y sustrato).
- **Tecnología sin C de cuerpo de los resistores de poly** (`verification/pex/oscillator/extract/make_tech_nores.sh`):
  el modelo r3_cmc ya la incluye; contada dos veces daba ≈ 1,3 pF en RT y +3 % de período falso.
- RT sale como tira recta o con `l` del deck: **reemplazar por la PCell con l = 104,70 µm** antes de simular (si no, +2 %).
- Las R de alimentación de `extresist` traban la convergencia (ff se detenía, ss abortaba en el diodo de antena): unir
  los nodos de VDD/VSS (efecto < 1 mV y 0,02 % en T); `--rails-rc` las conserva.
- En el contenedor, **no más de 4 ngspice en paralelo** (`--jobs 4`). Medir el ruido numérico (misma corrida con otro
  paso máximo) para saber qué Δ es real.

## 7. Qué esperar del PEX

| Bloque | Efecto |
|---|---|
| schmitt | ΔVT = 0; retardo +8–10 % (≈ 1,5 fF frente a 10 fF de carga) |
| bias | ΔVBN −0,2 mV; I_DD −0,28 % por la R de contactos de los 8 tramos de R1 (+0,3 %); C parásitas ≈ 1,5 % de los MIM |
| comp_sup / comp_inf | Retardo +7…+20 % (≈ 8–10 fF internos); umbral ≤ +0,55 mV |
| wd_oscillater | ΔT +0,73…+0,98 %; VC–VSS 111 fF (0,45 % de CT) |

Los umbrales DC no cambian; retardos y energía suben en proporción a la C parásita frente a la carga.

## 8. Bloques cerrados

| Bloque | Documento | PEX |
|---|---|---|
| schmitt | `design/blocks/schmitt/layout/schmitt.gds`, LVS con `schematic/schmitt_lvs.spice` (4,80 × 3,78 µm, solo M1) | `verification/pex/schmitt/` |
| bias | [bias_layout.md](bias_layout.md) | `verification/pex/bias/` |
| comp_sup / comp_inf | [comp_sup_layout.md](comp_sup_layout.md), [comp_inf_layout.md](comp_inf_layout.md) | `verification/pex/comparator/` |
| wd_oscillater | [wd_oscillater_layout.md](wd_oscillater_layout.md) | `verification/pex/oscillator/` |

## 9. Del esquemático a la ubicación (método usado en wd_clkmon, 03/12)

1. **Kit de dispositivos** (`verification/layout/<bloque>_devices.py`): todas las instancias del `.sch` como PCells de
   SG13_dev, celdas `sg13g2_stdcell` y librerías `WD_*`, sin ruteo, con el nombre del esquemático en la **propiedad 1**
   de cada instancia. Releerlo con las PCells cargadas y comparar W/L/b y, en resistores partidos, la suma de `l`.
2. **Estimar antes de dibujar**: área de cada grupo (MIM y resistores mandan), anillos (0,3 µm + 0,6 µm de separación
   por lado), canales y fila lógica. La primera estimación de wd_clkmon (720 µm²) contaba solo dispositivos; el bloque
   real con anillos y canales pedía 1100–1600 µm².
3. **Proponer el floorplan** con bloques a escala (PNG) y **ordenar a mano** en KLayout. El arreglo a mano de Diego le
   ganó un 30 % de área a la propuesta automática en filas: apilar lo que tiene el mismo ancho, usar el área bajo los MIM,
   filas lógicas verticales espalda con espalda y dispositivos chicos en los huecos.
4. **Pasar el arreglo a un script** (`<bloque>_place.py`) que agregue lo que falta: NWell común y anillo ntap por grupo
   de PMOS, pSD continuo en dispositivos a paso corto, taps de pozos sueltos, anillo ptap exterior. Correr
   `verification/layout/check_placement.py` hasta TOTAL 0 (NW.b1 entre pozos de VDD sin rutear es informativo).
5. **Proponer el ruteo** sobre la ubicación (figura + tabla red por red, §10) y recién ahí rutear.

Lecciones concretas:

| Situación | Qué pasó | Regla |
|---|---|---|
| Unidades PMOS 0,15/10 a paso 0,92 µm | pSD de unidades vecinas a 0,17 µm (pSD.b 0,31) | Un pSD continuo sobre la columna |
| Pilas en serie de unidades iguales con compuerta común | El orden en la cadena es libre (LVS: nodos internos sin nombre) | Elegir qué unidad va a VDD y cuál a la salida según dónde conviene que salga la señal |
| Resistor plegado bajo los MIM | Los terminales quedan en dos esquinas | Rotarlo para que los terminales miren hacia donde se usan; asignar cuál es cada red por cercanía |
| PMOS chico fuera del NWell común | Su pozo queda sin tap (LU) | NWell propio con barra ntap, a ≥ 0,62 µm de otros pozos de VDD |
| Placas superiores de MIM | La pila hacia TM1 no entra junto al MIM (M5 ancho: Mn.f 0,6 µm) | Pila sobre otro grupo (lejos del M5) y TM1 de 1,64 µm bajando sobre la placa |
| Pozos de VDD separados antes de rutear | La DRC los ve como redes distintas (NW.b1 1,8 µm) | Diseñar para NW.b 0,62 µm y unirlos a VDD temprano en el ruteo |
| Fila lógica junto a un grupo analógico | Rieles de las celdas traen sus taps | No hace falta anillo propio; separar el NWell analógico ≥ 0,62 µm (mismo VDD) |

## 10. Propuesta de ruteo: método

1. **Orden**: alimentación primero (anillos, rieles, placas M5, taps, uniones de pozos), después redes de polarización
   (G), después las señales sensibles (nodos de alta impedancia, A/B) y al final la lógica y los pines.
2. **Metales ortogonales**: cada capa tiene una dirección y las capas vecinas alternan (M1 H, M2 V, M3 H, M4 V,
   M5 H, TM1 V, TM2 H). Para doblar, se cambia de capa con una vía; no se dobla dentro de la misma capa. Así cada
   capa deja libres sus pistas para las demás, los cruces son siempre perpendiculares (menos acople que dos líneas
   paralelas superpuestas) y el ruteo se puede seguir y revisar. Excepciones: anillos, rieles de celdas y tramos
   locales cortos (≲ 1–2 µm, entre dispositivos vecinos). Señales 0,20 µm, alimentación 0,5–1 µm. En wd_clkmon el
   primer pin VDD subía en M3 vertical: se pasó a M2.
3. **Ramas simétricas con el mismo largo, capa y cantidad de vías** (A y B en paralelo en M3).
4. **Compuertas de pilas largas**: espina de poly sobre el campo uniendo las compuertas (todas a la misma red) y un
   solo contacto, en vez de un contacto por unidad.
5. **Revisar antena antes de rutear**: si una placa grande (TM1/M5) llega a una compuerta sin difusión conectada por
   capas inferiores, hace falta diodo (`sg13g2_antennanp`), como en VC del oscilador.
6. Documentar la propuesta en `docs/layout/<bloque>_layout.md` con la figura y la tabla de redes.

## 11. Entorno de Claude (03/12)

- La DRC oficial pide KLayout ≥ 0.30.5, pero en el contenedor de Claude (0.28) corre la tabla `main` con dos
  parches en una copia del deck: saltear `check_klayout_version` en `run_drc.py` y quitar `, absolute` de los
  `with_angle` (solo afecta chequeos de ángulos de 45°). Correr `ihp-sg13g2.drc` directo con `klayout -b -r … -rd
  tables=main -rd run_mode=flat`. El deck de antena no corre en 0.28 (estimar a mano); el LVS corre con el mismo
  parche y sirve para extraer la conectividad, pero **no lee el netlist del esquemático** (la referencia queda vacía
  aun con schmitt): comparar el `*_extracted.cir` con `verification/layout/lvs_compare.py` (klayout 0.30 de pip, con
  tolerancias en W/L y área de MIM). La DRC y el LVS finales se repiten en el contenedor IIC-OSIC.
- PCells: `klayout -b -r` con el PDK en el commit del `toolchain.lock` (5e6d592) y sus submódulos
  `pycell4klayout-api` y `pypreprocessor`; necesita `python3-tk` y `LANG=C.UTF-8`.
