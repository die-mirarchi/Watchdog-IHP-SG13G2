# comp_sup: layout ruteado (29/11/2026) — CERRADO

GDS: `design/blocks/comparator/layout/comp_sup.gds` · netlist LVS: `design/blocks/comparator/schematic/comp_sup_lvs.spice` ·
generador: `verification/layout/comp_sup_build.py` (schmitt como celda de librería `WD_schmitt`) · bloque 27,0 × 21,0 µm (569 µm²).

## Resultado

**DRC y LVS oficiales OK (29/11).** Control previo en el contenedor (KLayout 0.28):

| Paso | Resultado |
|---|---|
| DRC (deck IHP, tabla main) | 0 violaciones |
| LVS (`--combine_devices --disable_tap_extraction`) | «Netlists match»: M4/M5 20/2 (dedos sumados), M1 4/4 (2 × 2/4 sumados), M2, M3, M6, M7 y el schmitt |

`--combine_devices` es obligatorio: XM4 está en dos PCells (dedos de las puntas) y XM1 en dos dedos. No hace falta
`--purge_devices` (no hay resistores dummy).

## Floorplan

- Par XM4 (VP) / XM5 (VN): una difusión, centroide común A A B B B B A A, fuente común net2, dummies de poly L = 2 µm.
- Fila pmos simétrica: `XM1a XM2 │ XM3 XM1b`, todos 2/4 (XM1 = 2 dedos: relación 2:1 por unidades; sus dedos hacen de
  vecinos de la carga). Activ a ≥ 2,0 µm del borde del NWell.
- XM6 (cola) / XM7: 2/4 sin partir (unidad de M1 del bias), fuente VSS compartida, dummies de poly L = 4 µm.
- schmitt (subcelda) abajo a la derecha, IN junto a net4.

## Ruteo (solo Metal1 y Metal2, 0,20 µm)

| Red | Recorrido |
|---|---|
| VP | barras de poly abajo en los dedos 0-1 y 6-7, contactos en k = 1 y 7; M2 bajo el par al pin izquierdo |
| VN | barra de poly arriba en los dedos 2-5, contacto centrado; M1 entre el par y el NWell, M2 al pin izquierdo |
| net2 | fuentes del par a un bus M1 bajo el par; M1 al drenador de XM6 |
| net1 / net3 | drenadores del par suben en M2 (vía dentro de la tira) y cruzan el anillo ntap; se unen en M1 dentro del anillo (net1 abajo, net3 arriba); XM3 en M1, XM2 en M2 |
| compuertas pmos | net1: barra centrada XM2+XM3 con contacto en el eje y diodo a XM2; net3: XM1a y XM1b por M2 sobre la fila |
| net4 | drenadores de XM1 en M1 sobre la fila; baja en M2 por la derecha al IN del schmitt y a XM7 |
| VBN | barra de poly sobre XM6/XM7, contacto centrado, M2 al pin izquierdo |
| VDD | fuentes pmos en M2 al anillo ntap; schmitt y pin por M2 en el lado derecho del anillo |
| VSS | anillo ptap (fuente de XM6/XM7, dummies de poly, riel del schmitt) |

Pines: VP, VN, VBN en M2 a la izquierda; OUT y VDD en M2 a la derecha; VSS en el anillo (M1).
Sobre el par solo pasan sus propias conexiones; los cruces son M2 sobre M1.

## schmitt como librería (29/11)

Regenerado con el schmitt como referencia a la librería `WD_schmitt` y sin textos explicativos; geometría idéntica a la
versión verificada (XOR = 0 en todas las capas). Ver `docs/layout/flujo_y_lecciones.md` → «Celdas como librería».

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
