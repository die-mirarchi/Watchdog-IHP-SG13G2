# wd_clkmon: esquemático vs PEX

## Resultado (04/12/2026, VACASK 0.3.4 + PSP 103 / r3_cmc del PDK 5e6d592): PASS en los 3 casos

| Caso | det0 sch → PEX (µs) | det1 sch → PEX (µs) | V(A)/V(B) máx con reloj sch → PEX (mV) | I_DD sch → PEX (nA) | Funcional PEX |
|---|---|---|---|---|---|
| lento (ss, wcs, −40 °C, 1,08 V) | 1945,4 → 1995,4 (+2,57 %) | 1945,5 → 1998,1 (+2,71 %) | 21,9 → 21,1 / 21,0 | 202,0 → 202,0 | PASS |
| típico (tt, 27 °C, 1,2 V) | 601,4 → 618,6 (+2,86 %) | 601,4 → 619,5 (+3,02 %) | 78,0 → 75,0 / 74,7 | 375,7 → 375,7 | PASS |
| rápido (ff, bcs, 85 °C, 1,32 V) | 216,0 → 223,2 (+3,35 %) | 216,0 → 223,6 (+3,52 %) | 235,7 → 226,5 / 225,7 | 728,8 → 721,1 (−1,06 %) | PASS |

- El esquemático reproduce los extremos del barrido PVT del 03/12 (216–1945 µs) y el consumo típico (376 nA).
- PEX: detección +2,6…+3,5 %, como predice la C parásita de A/B (≈ 10,7 fF sobre ≈ 0,39 pF). Ventana con PEX:
  223–1998 µs, dentro de 185–2500 µs (margen 38 µs abajo y 502 µs arriba). V(A)/V(B) con reloj bajan ≈ 4 % (más margen
  contra falsa detección). Liberación al reanudar < 0,06 µs. V(G) igual (< 0,1 mV). Ruido numérico < 0,001 %.
- Ramas A y B simétricas en el PEX (Δdet0 vs Δdet1 ≤ 0,17 puntos).
- `resultados/clkmon_pex_vs_sch_{metricas,resumen}.csv` y `.png`; copia del gráfico en `graphs/wd_clkmon/pex/`.
- Pendiente: repetir con ngspice en el contenedor (`run_clkmon_pex_vs_sch.py`); VACASK reprodujo ngspice exacto en v1.0
  de clkmon (34/34, 230–2023 µs, `Claude outputs/clkmon_resistor_02-12/LEEME.md`).

## Correr con VACASK (fuera del contenedor)

`pip install vacask`; convertir el PDK con `PDK_ROOT=<pdk> PDK=ihp-sg13g2 OPENVAF_DIR=<vacask>/bin python3 -m vacask.sg13g2tovc`
(si faltan .lib que el convertidor espera, crearlos vacíos); después
`PDK_ROOT=<pdk> python3 run_clkmon_pex_vs_sch_vacask.py --jobs 2` (≈ 15 s) y `python3 analyze_clkmon.py out resultados`.
Escribe `out/` con el mismo formato que el banco de ngspice.

## Correr con ngspice (en el contenedor)

1. Caso típico primero, para medir cuánto tarda:
   `PDK_ROOT=/foss/pdks python3 run_clkmon_pex_vs_sch.py --solo tt` → `out/` (sch, pex y control de ruido: 3 corridas).
2. Resto: `PDK_ROOT=/foss/pdks python3 run_clkmon_pex_vs_sch.py --jobs 4` (saltea lo ya simulado; 7 corridas en total).
   Si cambió el netlist PEX: `--rehacer pex`. Cada intento tiene un límite de 1200 s; los logs quedan en `out/`.
3. `python3 analyze_clkmon.py out resultados --graphs ../../../graphs/wd_clkmon/pex` →
   `resultados/clkmon_pex_vs_sch_{metricas,resumen}.csv` y `clkmon_pex_vs_sch.png`; imprime la tabla de Δ.

## Casos y estímulo

| Caso | MOS (lv y hv) | R | C | T | VDD |
|---|---|---|---|---|---|
| lento | mos_ss | res_wcs | cap_wcs | −40 °C | 1,08 V |
| típico | mos_tt | res_typ | cap_typ | 27 °C | 1,2 V |
| rápido | mos_ff | res_bcs | cap_bcs | 85 °C | 1,32 V |

- Lento = menor corriente de carga (detección más larga); rápido = mayor corriente (detección más corta y V(A)/V(B)
  más altas con reloj, el margen contra falsa detección). Son los extremos con MIM en esquina de `wd_clkmon_pvt.py`.
- Estímulo de `wd_clkmon_pvt.py`: rampa de VDD de 10 µs; CLK de T = 123 µs: corre 0–1,5 ms, detenido en 0 hasta 6 ms,
  corre 6–7,5 ms, detenido en 1 hasta 12 ms, corre hasta 13 ms.
- Paso máximo 0,5 µs, gear, reltol 1e-3; si aborta: 0,3 µs, 0,7 µs y reltol 1e-4. Control de ruido numérico:
  esquemático típico con 0,3 µs.

## Criterios (resumen.csv)

PEX − esquemático: |Δdet0|, |Δdet1| ≤ 5 %; |Δliberación| ≤ 1 µs; ΔV(A)máx, ΔV(B)máx con reloj ≤ +5 % (unilateral:
bajar da margen); |ΔV(G)| ≤ 2 mV; |ΔI_DD| ≤ 2 %. Funcional (PEX, como `wd_clkmon_pvt.py`): detección 185–2500 µs en
las dos detenciones, sin falsa detección con reloj, CLK_LOST alto al detener y liberado al reanudar.

Esperado: C parásita de A y B ≈ 10,7 fF cada una (simétricas) sobre ≈ 0,39 pF de MIM (estimación con 1,5 fF/µm²) →
detección ≈ +2,7 %. V(G) tiene 29 fF extra (sin efecto en DC).

## Netlists

- `wd_clkmon_sch.spice`: `make_sch_clkmon.py` sobre `design/blocks/clkmon/schematic/simulation/wd_clkmon.spice`
  (export de xschem en formato LVS): MOS y MIM con prefijo X; RB como rhigh de 3 terminales con l = 14,5 µm por tramo,
  b = 47 (el valor físico de la PCell; el netlist LVS trae l_lvs = 15,67 µm).
- `wd_clkmon_pex.spice`: magic (R+C, `extresist`) del GDS del repo, post-procesado por `prep_pex_clkmon.py`
  (adaptado de `oscillator/prep_pex.py`):
  - RB: magic lo extrae como tira recta (l = 751,46 µm = 48 × 14,5 µm + 47 codos de 1,18 µm, sin b); se reemplaza por
    la PCell (l = 14,5 µm, b = 47, ps = 0,18 µm).
  - VDD/VSS ideales (las 30 R de `extresist` son de la red de alimentación y sustrato), sin C nulas.
  - Verifica que los dispositivos coincidan con el esquemático (W por modelo y L, largo de rhigh, MIM). Corrección
    respecto del script del oscilador: el `l` de magic va en una línea de comentario aparte; en la misma línea lo leía
    el inventario y pisaba el `l` de la PCell (en el oscilador no se notaba porque RT es rppd y no entra en el inventario).
- Extracción (`extract/`):
  1. `bash make_tech_nores.sh` (igual al del oscilador): tecnología magic sin la C de cuerpo de los resistores de poly,
     que ya está en el modelo r3_cmc.
  2. `python3 flatten_clkmon.py <wd_clkmon.gds> wd_clkmon_flat.gds`: borra etiquetas de subceldas, aplana y agrega
     sondas A, B, G (M3), SA, CLKN, CLKP (M2) según `docs/layout/wd_clkmon_layout.md` §3.2.
  3. `magic -dnull -noconsole -rcfile tech_nores/ihp-sg13g2.magicrc pex_wd_clkmon.tcl`.
  4. `python3 ../prep_pex_clkmon.py wd_clkmon_pex_magic.spice ../wd_clkmon_sch.spice ../wd_clkmon_pex.spice`.
- Extraído el 04/12/2026 con magic 8.3.710 y el PDK en 5e6d592 (el del `toolchain.lock`), fuera del contenedor.
  Para repetirlo en el contenedor, correr los pasos 1–4 desde `extract/`.
- La advertencia de magic «Missing terminal connection of device at (440 220) on net VSS» (dos veces) aparece en la
  extracción; el inventario de dispositivos coincide con el esquemático.
- Validación del flujo (no del circuito): con modelos sustitutos (MOS nivel 1, R y C ideales) las 3 corridas típicas
  completan y el análisis da Δdet ≈ +2,9/+3,0 %, consistente con la C parásita de A/B. Los números de la tesis salen
  de la corrida con los modelos del PDK.
