# Layout: flujo y lecciones del piloto (schmitt, 29/11/2026)

Lo que salió del primer bloque dibujado (`design/blocks/schmitt/layout/schmitt_m1.gds`), para repetirlo en el resto
de F1–F3 sin volver a tropezar. Resultado del piloto: DRC limpio, LVS «Netlists match», PEX con ΔVT = 0 y retardo
+8–10 % (`verification/pex/schmitt/`).

## 1. Formato de celda estándar sg13g2 (medido sobre `sg13g2_stdcell.gds`)

| Elemento | Valor |
|---|---|
| Alto / sitio | 3,78 µm / 0,48 µm (ancho = n × 0,48 µm), origen en (0,0) |
| Rieles M1 | 0,44 µm centrados en y = 0 y y = 3,78 (±0,22), a todo el ancho |
| Taps | Activ de 0,30 µm a todo el ancho bajo cada riel; ptap con pSD (−0,07…W+0,07, ±0,18) |
| Contactos de tap | en la grilla de 0,48 µm (centros en x = 0,24 + 0,48·k): así coinciden con los de la fila volteada |
| NWell | (−0,24; 1,75)–(W+0,24; 4,17) |
| pSD de la fila P | (−0,07; 1,76)–(W+0,07; 3,60) |
| M1 interno de otras redes | ≥ 0,44 µm de los bordes: el riel de 0,44 µm es "ancho" (> 0,3 µm) y con tramo paralelo > 1 µm aplica M1.e = 0,22 µm |

- Probar siempre tres casos de contacto con DRC: misma fila (con inv/buf y espejado), fila volteada propia y fila
  volteada con celdas estándar. Los dos primeros pasan con casi cualquier cosa; el tercero es el que detecta riel
  angosto y contactos fuera de grilla.
- Si el riel es más angosto que 0,44 µm, la celda vecina igual mete su riel de 0,44 µm dentro de la nuestra.

## 2. Diseño en solo Metal1 con 3,78 µm de alto

- Ordenar los transistores por **cruces**: cada nodo que conecta tres terminales (N_MID, P_MID) necesita un enlace en M1
  que cruce otra columna. Hacer que cruce solo columnas de **riel local** (VSS de la fila N, VDD de la fila P), que no
  entran en el canal central.
- Los terminales de realimentación conectados al riel opuesto (VDD de M9, VSS de M8) suben/bajan por **cuadrantes
  vacíos**: corriendo las filas N y P en x, la fila contraria no tiene difusión arriba/abajo de ese terminal.
- Señales de compuerta por poly (barra de IN en el canal): cruza por debajo de los M1 sin conflicto. Pocos cuadrados
  de poly siliciurada, despreciable en retardo.
- Difusión compartida con PCells: superponer dos instancias con corrimiento = ancho de Activ − 0,30 µm
  (0,51 µm con L = 0,13; 4,38 µm con L = 4). Los contactos compartidos coinciden exactamente. Solo entre W iguales.
- Ancho libre, alto fijo: el schmitt quedó en 10 sitios (4,80 µm).

## 3. Verificación: qué hacer siempre

1. **Extraer la conectividad antes de confiar en "pasa DRC".** El layout original tenía N_MID en corto con VSS
   (el tramo de VSS caía en el S/D equivocado) y pasaba DRC. Un netlist extraído y comparado con el `.sch` lo detecta.
2. **LVS (KLayout, deck IHP):** el netlist del esquemático tiene que exportarse en **modo LVS de xschem**
   (Simulation → «LVS netlist: Top level is a .subckt»). El de simulación tiene `**.subckt` comentado y MOS con
   prefijo X → «Can't find a schematic counterpart» o «Netlists don't match». Usar `--disable_tap_extraction`
   (taps bajo los rieles). Netlist del schmitt: `design/blocks/schmitt/schematic/schmitt_lvs.spice`.
   Con dummies (resistores con todos los terminales a una red) hace falta `--purge_devices`; en la interfaz de KLayout
   no existe esa casilla («Purge» no alcanza): usar `scripts/klayout/patch_lvs_gui_purge_devices.py` o la línea de comandos.
3. **PEX con magic** (≥ 8.3.573, tech `ihp-sg13g2`): **aplanar el GDS antes** (KLayout `flatten`); si no, magic
   clasifica el Activ del tap dentro de la subcelda sin ver el NWell y deja el pozo flotante. `ext2spice lvs`,
   `cthresh 0`, `extresist on`. `extresist` solo vuelca las R que superan su umbral (en el schmitt, solo el bulk de VSS).
   Las áreas de difusión compartida salen bien en el netlist aplanado. Scripts: `verification/pex/schmitt/extract/`.
4. **Simulación esquemático vs PEX:** mismos estímulos que `pvt_tt_ss`. En el contenedor, **no más de 4 ngspice en
   paralelo** (`--jobs 4`): con 16 se pisan y algún transitorio se cuelga. Paso de 1 ps alcanza para flancos de 50 ps.
   El script reusa los DC ya simulados.

## 4. Qué esperar del PEX en celdas chicas

- Umbrales DC idénticos (la capacidad no actúa en estático; R parásitas de decenas de Ω con µA).
- Retardo y energía suben en proporción a la C parásita frente a la carga (schmitt: ≈ 1,5 fF en OUT contra 10 fF →
  +8–10 %).
- El criterio de 200 ps de `pvt_tt_ss` es una referencia interna, no una especificación (t_pLH en ss 1,08 V: 207–213 ps).

## 5. DRC

- Deck oficial con KLayout 0.30.5 (versión fijada por el PDK). En el entorno de Claude se usa 0.28 con el deck
  adaptado (sin `absolute`, sin extra rules, sin `flag_missing_ports` en LVS): sirve de control, no como resultado oficial.
- **NBL.b** (nBuLay generado): el deck genera nBuLay a partir de los NWell grandes; dos NWell que se tocan con una
  muesca (p. ej. PMOS + ntap) dan NBL.b. Solución: un NWell rectangular común (visto en el floorplan del bias).
- Antes de dibujar: regla propia L ≤ 10 µm en todo MOS.

## 6. Archivos del piloto

| Qué | Dónde |
|---|---|
| Layout | `design/blocks/schmitt/layout/schmitt_m1.gds` |
| Netlist LVS | `design/blocks/schmitt/schematic/schmitt_lvs.spice` |
| Extracción y comparación | `verification/pex/schmitt/` (README, scripts, `resultados/` en CSV) |
| Gráfico | `graphs/schmitt/pex/schmitt_pex_vs_sch.png` |


## Celdas como librería (29/11)

- Un GDS no puede referenciar otro archivo: una subcelda copiada (copy_tree, «Import») queda congelada.
- Solución: librerías de KLayout. `scripts/klayout/install_wd_libraries.py` instala una macro de autorun que registra cada
  `design/blocks/*/layout/*.gds` como librería `WD_<archivo>`. Los generadores colocan el schmitt como `WD_schmitt`;
  el GDS guarda una copia más la referencia, y KLayout la actualiza al abrir (o con Macros → «Watchdog: recargar librerías»).
- DRC/LVS por línea de comando (`klayout -b`) leen la copia guardada: después de cambiar el schmitt, abrir y guardar el
  bloque en KLayout (o volver a correr su `*_build.py`) antes de verificar.
