# bias: layout ruteado (29/11/2026) — CERRADO

GDS: `design/blocks/bias/layout/bias.gds` · netlist LVS: `design/blocks/bias/schematic/bias_lvs.spice` ·
generador: `verification/layout/bias_build.py` · bloque 56,9 × 46,1 µm (2621 µm²).

## Resultado

| Paso | Resultado |
|---|---|
| DRC (deck IHP, control en KLayout 0.28 sin extra rules) | 0 violaciones |
| LVS (`--purge_devices --disable_tap_extraction`) | «Netlists match»: M1, M2, M3, R1 (8 × 29,625 µm sumados en serie a `l` = 237 µm), C1, C2; dummies de R1 eliminados |
| Prueba de F0 (suma en serie de resistores) | Confirmada en el control: 8 tramos rectos `b = 0` → 1 resistor de 237 µm |

**LVS oficial (KLayout 0.30.11, 29/11): «Netlists match»** con `--purge_devices --disable_tap_extraction`.
DRC oficial (KLayout 0.30.11): **0 violaciones**, tras corregir Sal.b, EXTB.b (relleno de bloqueos entre tramos de R1) y
M3.d/M4.d (pads de 0,4 × 0,4 µm en las pilas).

La interfaz de LVS de IHP no trae «Purge Devices»: `scripts/klayout/patch_lvs_gui_purge_devices.py` genera copias de las
macros en `~/.klayout/macros` con esa casilla (menú SG13G2 PDK → «… (+ Purge Devices)»). «Purge» común no elimina dummies.

## Ruteo

Solo **Metal1 y Metal2** para cablear. Las placas de los MIM (Metal5 abajo, TopMetal1 arriba) se alcanzan con pilas
verticales de vías (`via_stack` Metal2→Metal5 y Metal2→TopMetal1) en un canal de 3,2 µm bajo los capacitores; los
únicos tramos fuera de M1/M2 son el pad de 1,64 µm de TopMetal1 (ancho mínimo TM1.a) y una extensión de Metal5 de
0,6 µm que sale de cada placa hasta su pila.

| Red | Recorrido |
|---|---|
| VSS | anillo ptap (M1); fuente común de M1/M3, dummies de poly y dummies de R1 a tramos cortos de M1; C1 (placa inferior) por pila a M2 y vía al anillo |
| VDD | anillo ntap (M1); fuente de M2 y extremo de R1.8 en M1 al anillo; C2 (placa superior, TopMetal1) por pila a M2; salida en M2 por la derecha |
| VBN | barra de poly que une las compuertas de M1 y M3 con un contacto centrado (simétrico) y M1 al drenador de M1 (diodo); R1.1 en M1 al drenador; sube en M2 por el hueco de 2 µm entre R1 y el dummy de poly y va por el canal hasta C1 (placa superior); salida en M2 por debajo de los MOS hacia la derecha |
| VBP | drenador de M3 en M2, tronco en M2 dentro del anillo ntap (fuera del canal de M2) hasta la placa inferior de C2; rama al drenador de M2 y contacto a poly del diodo; salida en M2 por la derecha |
| R1 | serpentina en M1 con enlaces de 1,2 µm en los extremos alternados |

Criterios aplicados para reducir parásitos y respetar el apareamiento:

- Ancho mínimo (M1 y M2 de 0,20 µm): con corrientes de µA no hace falta más, y cada µm² de metal suma capacidad.
- Nada pasa sobre los canales de M1/M3 ni sobre el cuerpo de R1; los cruces de redes distintas son solo M2 sobre M1,
  perpendiculares y cortos.
- VBN y VBP no corren en paralelo entre sí (acople extraído 0,41 fF).
- Las salidas a la derecha no se cruzan entre sí (VBN abajo, VBP al medio, VDD arriba).

## Parásitos (magic, extracción C con `cthresh 0`)

| Red | C parásita total | Principal | Frente a su capacitor |
|---|---|---|---|
| VBN | 16,2 fF | 13,9 fF a VSS | 1,6 % de C1 (≈ 1 pF) |
| VBP | 15,5 fF | 10,1 fF a VSS, 5,0 fF a VDD | 1,5 % de C2 |
| VBN–VBP | 0,41 fF | — | despreciable |

La mayor parte de la capacidad de VBP a VSS es la placa inferior de C2 (Metal5) frente al sustrato: el esquemático
conecta C2 con el pin superior (placa TopMetal1) a VDD y el inferior a VBP, y el LVS de IHP distingue placas. Si se
invierte C2 en el esquemático (placa superior a VBP, inferior a VDD), esos ≈ 7 fF pasan a VDD, que es un nodo de baja
impedancia. Mejora menor; queda como opción.

## PEX frente al esquemático (mos_tt, 29/11)

`verification/pex/bias/`: `run_pex_vs_sch.py` (tt × −40/27/85 °C × 1,08/1,2/1,32 V; arranque con rampa de VDD de 10 µs y DC de VDD),
`analyze_bias.py` → `resultados/*.csv` y `graphs/bias/pex/bias_pex_vs_sch.png`. 18/18 corridas, 9/9 condiciones dentro de criterio en ambos.

| Métrica (9 condiciones) | Esquemático | PEX | PEX − esq. |
|---|---|---|---|
| VBN final | 301,7–345,1 mV | 301,5–345,0 mV | −0,27…−0,16 mV |
| VDD − VBP | 495,9–531,0 mV | 495,6–530,7 mV | −0,33…−0,21 mV |
| I_DD | 1,929–3,438 µA | 1,924–3,428 µA | −0,29…−0,27 % |
| Establecimiento VBN (1 %) | 9,60–9,80 µs | 9,60–9,80 µs | 0…+0,05 µs (paso 50 ns) |

Lectura: el único efecto sistemático es I_DD −0,28 %, por R1 ≈ +0,3 % (resistencia de contactos de los 8 tramos; la
decisión 0001 preveía +0,32 %). Las C parásitas (≈ 16 fF por nodo) son ≈ 1,5 % de los MIM y no cambian el arranque.

## LVS

```bash
python3 $PDK_ROOT/ihp-sg13g2/libs.tech/klayout/tech/lvs/run_lvs.py \
  --layout=design/blocks/bias/layout/bias.gds --netlist=design/blocks/bias/schematic/bias_lvs.spice \
  --topcell=bias --purge_devices --disable_tap_extraction
```

`bias_lvs.spice` está escrito con el `lvs_format` de los símbolos de IHP (equivale a exportar en modo LVS desde xschem).

## Limpieza (30/11)

Se quitaron los 22 textos explicativos (TEXT.drawing 63/0) de la celda `bias`; quedan solo las etiquetas de pin (VBN, VBP, VDD, VSS) y los textos propios de las PCells del PDK. La geometría no cambia (XOR vacío). En `bias_build.py`, `txt()` ya no escribe en el GDS.
