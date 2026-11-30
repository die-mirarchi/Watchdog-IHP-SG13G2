# wd_oscillater: layout (30/11/2026) — CERRADO

GDS: `design/blocks/oscillator/layout/wd_oscillater.gds` · netlist LVS: xschem en modo LVS
(`design/blocks/oscillator/schematic/simulation/wd_oscillater.spice`, R4 con `lvs_format` propio) · generador:
`verification/layout/wd_oscillater_build.py` (desde la raíz del repo) · 229,3 × 135,9 µm (31 169 µm²).

## Resultado

| Paso | Resultado |
|---|---|
| DRC oficial (con antena) | 0 violaciones, tras las correcciones de abajo |
| LVS oficial | «Netlists match»: bias, comp_sup, comp_inf, schmitt, celdas lógicas, X8, R1–R3 (10 × 45 µm sumados a 450 µm; dummies eliminados), RT, C1, C3, C5, CT (4 MIM → m = 4) |
| PEX vs esquemático (ss/tt/ff) | 7/7 corridas; ΔT +0,78 / +0,73 / +0,98 %; resto sin cambio apreciable; ruido numérico 0,0045 % (`verification/pex/oscillator/`) |

```
run_lvs.py --layout=design/blocks/oscillator/layout/wd_oscillater.gds \
  --netlist=design/blocks/oscillator/schematic/simulation/wd_oscillater.spice --topcell=wd_oscillater \
  --run_mode=deep --combine_devices --purge_devices --disable_tap_extraction
```

## Jerarquía y floorplan

- `WD_bias`, `WD_comp_sup`, `WD_comp_inf` (con `WD_schmitt`): celdas de librería.
- nor2_1, buf_1, buf_4, fill_1, antennanp: `sg13g2_stdcell`. Fila lógica: nor2 · fill · nor2 · fill · buf_1 · buf_4 ·
  antennanp = 12,0 µm (un fill_1 tras cada nor2 libera la columna M2 de B).
- Divisor (rhigh), RT (rppd), CT, C1, C3, C5 (cmim): PCells de `SG13_dev`. CT = 4 × cmim 64×64 en 2×2 con **RT debajo**.

## Ruteo

Metal1 horizontal, Metal2 vertical, Metal3 horizontal, TopMetal1 vertical; Metal5 solo como placa inferior de los MIM.
Señales a 0,20 µm; alimentación a 1 µm con vías dobles. Nada pasa sobre el divisor ni sobre los comparadores.

| Red | Recorrido |
|---|---|
| R1–R3 | uniones en M3 dentro del anillo del divisor; extremos abajo: VDD (tramo 1), VL (2–3), VH (29–30), VSS (28) |
| VH / VL | M3 desde el divisor a VN de comp_sup / VP de comp_inf; M2 a C1 / C3 |
| VBN, VBP | M3 desde los pines del bias, troncos M2, M3 a los comparadores |
| VC | RT (terminal superior) y placas de CT (puentes TM1 + tomas) → tronco M2 del canal derecho → M3 a VP de comp_sup y VN de comp_inf; X8 por M2/M3 (y = 6,6 µm) |
| SET, RST, NCHG, CHG | troncos M2 del canal derecho y pistas M3 sobre la fila lógica |
| DRIVE | pista M3 desde buf_1 al terminal inferior de RT (bajo el Metal5 de CT) |
| CLK | M2 desde buf_4 al pin inferior |
| VDD | tronco M2 de 1 µm a la izquierda (≈ 4 Ω) y bus M3 inferior al tronco derecho; la lógica toma VDD por una rama propia junto al pin |
| VSS | banda M1 inferior de 1 µm; anillos del divisor y comparadores en M2; placas inferiores de los MIM por pilas M1→M5 dobles; pin junto a la lógica |

Pines VDD, VSS y CLK en el borde inferior.

## Correcciones de DRC y agregados al esquemático

- **Área mínima** (M1.d–M4.d): pads en las capas intermedias de las pilas y pads M1 de 0,30 × 0,34 µm en contactos de
  compuerta aislados de comp_sup y comp_inf (solo capa M1 cambia; LVS de cada uno sigue «match»).
- **Antena** (Ant.b_TopMetal1/2, relación 267 > 200 por las placas de CT sobre las compuertas de VC): diodo
  `sg13g2_antennanp` **X8** en VC (límite 20 000). En inverso con VC = 0,4–0,8 V: fuga de fA–pA frente a ≈ 150 nA y
  pocos fF frente a 24,6 pF (estimación). Agregado al `.sch` y al netlist LVS.
- **Desacople C5 = 4,31 pF** (cmim 93,6 × 30,6 µm sobre el divisor, < 5625 µm² de MIM.g): placa inferior a VSS, superior
  a VDD; no suma antena. Agregado al `.sch` entre VDD y VSS.

## RT en LVS y PEX

| Parámetro | Esquemático / PCell / modelo | Extraído por el deck |
|---|---|---|
| l | 104,70 µm (tramo recto) | 106,875 µm (arista mínima + w) |
| ps | no lo escribe el símbolo (0) | 0,18 µm |

El valor físico es el del esquemático (con el `l` extraído R subiría ≈ 2 %). R4 lleva en el `.sch`:

```
l_lvs=106.875e-6
ps_lvs=0.18e-6
lvs_format="R@name @pinlist @value \\$SUB=@body \\$[@model\\\\] w=@w l=@l_lvs ps=@ps_lvs b=@b m=@m"
```

Si cambia la geometría de RT, actualizar `l_lvs`. En PEX, volver RT a l = 104,70 µm antes de simular. Queda para
avisar a IHP la diferencia de convención del deck.
