# comp_inf: layout ruteado (29/11/2026) — CERRADO

GDS: `design/blocks/comparator/layout/comp_inf.gds` · netlist LVS: `design/blocks/comparator/schematic/comp_inf_lvs.spice` ·
generador: `verification/layout/comp_inf_build.py` · bloque 25,7 × 22,9 µm (589 µm²). schmitt como celda de librería `WD_schmitt`.

## Resultado

**DRC y LVS oficiales OK (29/11).** Control previo en el contenedor (KLayout 0.28):

| Paso | Resultado |
|---|---|
| DRC (deck IHP, tabla main) | 0 violaciones |
| LVS (`--combine_devices --disable_tap_extraction`) | «Netlists match»: M7/M8 20/1 (dedos sumados), M3 2/8 (2 × 1/8), M1, M2, M9, M10 y el schmitt |

## Floorplan (espejo de comp_sup)

- NWell único (anillo ntap) con el par PMOS XM7 (VP) / XM8 (VN), 20/1 ng = 4, en centroide común A A B B B B A A
  (fuente común net3, dummies de poly L = 1 µm a VDD), y debajo XM1 (cola) / XM2, pmos 4/4 con fuente VDD compartida
  (unidad de M2 del bias, sin dummies como en el bias). Activ a ≥ 2 µm del borde del NWell.
- Carga NMOS con la unidad 1/8 en dos filas sobre el NWell: `XM9 (diodo) | VSS | XM10` y `XM3a | VSS | XM3b`
  (XM3 2/8 = 2 dedos). Ejes de simetría de par, carga y XM1/XM2 alineados.
- schmitt a la derecha del NWell, entre net2 de XM2 (abajo) y de XM3 (arriba).

## Ruteo (solo Metal1 y Metal2, 0,20 µm)

| Red | Recorrido |
|---|---|
| VP / VN | igual que comp_sup: VP abajo (dedos 0-1 y 6-7, contactos en k = 1 y 7), VN arriba (dedos 2-5, contacto centrado); pines M2 a la izquierda |
| net3 | fuentes del par a un bus M1 bajo el par; bajada al drenador de XM1 |
| net4 / net1 | drenadores del par suben en M2 cruzando el anillo ntap; se unen en M1 sobre el NWell (net4 abajo, net1 arriba) y llegan a XM9 / XM10 |
| compuertas de carga | net4: barra sobre XM9/XM10, diodo a XM9; net1: barra bajo XM3a/XM3b, contacto unido al drenador de XM10 |
| net2 | drenadores de XM3a/XM3b por M2 sobre la fila; tronco M2 entre el NWell y el schmitt hasta el IN y el drenador de XM2 |
| VBP | barra bajo XM1/XM2, M2 al pin izquierdo |
| VDD / VSS | anillo ntap (fuente de XM1/XM2, dummies del par, riel del schmitt por M1); pin VDD en M2 a la izquierda; VSS por el anillo ptap (fuentes centrales de la carga, riel del schmitt) |

Pines: VBP, VDD, VP, VN en M2 a la izquierda; OUT en M2 a la derecha; VSS en el anillo (M1).

## PEX frente al esquemático (30/11)

`verification/pex/comparator/` (`--tres`): peor (mos_ss, res_wcs, −40 °C, 1,08 V), típico (tt, 27 °C, 1,2 V), mejor
(mos_ff, res_bcs, 85 °C, 1,32 V); bias de esquemático, 10 fF en OUT. 12/12, funciona en los 3 casos.

| PEX − esquemático | comp_sup | comp_inf |
|---|---|---|
| Umbral DC | +0,10 / +0,25 / +0,55 mV | 0…+0,10 mV |
| Error de subida (rampa 5,5 mV/µs) | +0,38…+0,77 mV | +0,20…+0,45 mV |
| t_pLH / t_pHL | +15,8…+19,2 % / +12,9…+19,0 % | +11,9…+19,7 % / +6,6…+8,5 % |
| Consumo | < 0,06 % | < 0,03 % |

Retardo por los ≈ 8–10 fF parásitos de los nodos internos. El corrimiento de umbral de comp_sup no viene de capacidades;
hipótesis: XM1 partido en 2 × 2/4 (V_T de canal angosto). Efecto en el período ≈ 0,1–0,15 %. **Cerrado.**
