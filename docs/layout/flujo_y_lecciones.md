# Layout: flujo y lecciones

Guía para F1–F4, armada con lo aprendido en schmitt, bias, comp_sup, comp_inf y wd_oscillater (29–30/11/2026).
Prácticas de apareamiento, resistores, MIM y taps: [buenas_practicas_analogico.md](buenas_practicas_analogico.md).

## 1. Flujo por bloque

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
