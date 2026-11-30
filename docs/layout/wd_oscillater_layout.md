# wd_oscillater: layout ruteado (30/11/2026)

GDS: `design/blocks/oscillator/layout/wd_oscillater.gds` · netlist LVS: xschem en modo LVS (`design/blocks/oscillator/schematic/simulation/wd_oscillater.spice`; R4 con `lvs_format` propio) ·
generador: `verification/layout/wd_oscillater_build.py` (desde la raíz del repo) · 229,3 × 135,9 µm (31 169 µm²).

## Resultado (control en el contenedor, KLayout 0.28)

| Paso | Resultado |
|---|---|
| DRC oficial (30/11, primera corrida) | M1.d–M4.d (área mínima de pads de pilas y de contactos de compuerta en comp_sup/comp_inf) y Ant.b_TopMetal1/2 en VC; corregidos (abajo) |
| DRC (control, tabla main) y área mínima M1–M5 | 0 violaciones tras las correcciones; falta repetir el oficial con antena |
| LVS (`--combine_devices --purge_devices --disable_tap_extraction`) | «Netlists match»: bias, comp_sup, comp_inf, schmitt, 4 celdas lógicas, diodo de antena D1, R1–R3 (10 tramos de 45 µm sumados a 450 µm c/u; dummies eliminados), RT, C1, C3, CT (4 MIM → m = 4) |

## Jerarquía

- `WD_bias`, `WD_comp_sup`, `WD_comp_inf` (y `WD_schmitt` dentro de los comparadores): celdas de librería; se actualizan
  al abrir el bloque si cambia su GDS (`scripts/klayout/install_wd_libraries.py`).
- nor2_1, buf_1, buf_4, fill_1: celdas de la librería `sg13g2_stdcell`.
- Divisor (rhigh), RT (rppd), CT, C1, C3 (cmim): PCells de `SG13_dev` (parámetros editables).

## Ruteo

Dirección preferida por capa: **Metal1 horizontal, Metal2 vertical, Metal3 horizontal, TopMetal1 vertical**; Metal5
solo como placa inferior de los MIM. Señales a 0,20 µm; alimentación (troncos y bandas VDD/VSS) a 1 µm con vías dobles. Capas usadas: M1–M3 para señales; M5/TopMetal1 solo en las tomas de
los MIM (pilas de vías fuera del Metal5).

| Red | Recorrido |
|---|---|
| R1–R3 | uniones en M3 dentro del anillo del divisor (3 pistas arriba, 3 abajo, bajadas en M2); extremos abajo: VDD (tramo 1), VL (2–3), VH (29–30), VSS (28) |
| VH | M3 recto desde el divisor hasta VN de comp_sup (misma altura); M2 a C1 |
| VL | M3 por el canal bias–divisor, tronco M2, M3 a VP de comp_inf; M2 a C3 |
| VBN, VBP | M3 desde los pines del bias, troncos M2, M3 a los comparadores |
| VC | RT (terminal superior) y placas de CT (puentes TM1 verticales + tomas arriba) → tronco M2 del canal derecho → M3 por el canal entre comparadores → VP de comp_sup y VN de comp_inf |
| SET, RST | M3 desde OUT, troncos M2 del canal derecho, pistas M3 sobre la fila lógica |
| NCHG, CHG | pistas M3 sobre la fila; B de cada nor2 sale en M3 a una columna libre (comparte columna con Y) |
| DRIVE | pista M3 desde buf_1 hasta el terminal inferior de RT (por debajo del Metal5 de CT) |
| CLK | M2 desde buf_4 al pin inferior |
| VDD | tronco M2 de 1 µm a la izquierda (pin, bias, comp_inf, divisor) y bus M3 inferior al tronco derecho de 1 µm (comp_sup); la lógica toma VDD por una rama propia junto al pin (tramo compartido ≈ 5 µm, ≈ 0,4 Ω) |
| VSS | banda M1 inferior de 1 µm (anillos de bias y CT; bajo la fila lógica la continúa su riel); anillos del divisor y de los comparadores bajan en M2 de 0,4–0,6 µm; placas inferiores de CT, C1, C3 por pilas M1→M5 dobles; pin VSS junto a la lógica, así su retorno no recorre el anillo del bias |

Pines VDD, VSS y CLK en el borde inferior. Resistencia estimada del tronco VDD izquierdo: ≈ 4 Ω (antes ≈ 22 Ω con 0,20 µm). Nada pasa sobre el divisor; sobre los comparadores no pasa ruteo superior.

## Hallazgo: longitud de RT en LVS (F0)

El deck de LVS de KLayout mide en resistores con codos `l = arista mínima + w`: para la PCell rppd con `l = 104,70 µm`,
`b = 99` extrae `l = 106,875 µm` (en una prueba con `b = 1`, `l = 10` extrae 11). La PCell y el modelo usan la
longitud del tramo recto (en `b = 1` la muesca mide exactamente `l`), así que el dibujo y la simulación son coherentes;
para pasar LVS el netlist LVS lleva `l = 106.875u` para R4 (con comentario) y el esquemático queda en 104,70 µm.
Conviene confirmarlo en la PEX de RT y avisar a IHP si se confirma la diferencia de convención.

## Correcciones de DRC (30/11)

- **Área mínima (M1.d 0,09 µm², M2.d–M4.d 0,144 µm²):** pads en las capas intermedias de las pilas (M1→M5 de las placas
  inferiores, M3→TopMetal1 de las tomas, M1→M3 de RT y de las entradas B de los nor2) y pads M1 de
  0,30 × 0,34 µm en los contactos de compuerta aislados de comp_sup (VP, VBN, compuertas de XM1) y comp_inf (VP, VBP).
  Los comparadores cambian solo en esos pads de M1 (XOR: solo capa 8/0); LVS de cada uno sigue «match».
- **Antena (Ant.b_TopMetal1/2, relación 267 > 200):** las placas superiores de CT (TopMetal1, ≈ 16 000 µm²) quedan
  conectadas a las compuertas de VP de comp_sup y VN de comp_inf (≈ 60 µm²). No se puede achicar sin cambiar CT, y un
  puente en TopMetal2 no sirve porque la regla es acumulativa y además ocuparía la capa de la grilla de alimentación del
  chip. Solución: **celda de diodo de antena `sg13g2_antennanp` (X8)** al final de la fila lógica (1,44 µm, comparte
  rieles y NWell con buf_4). A sube en M2, va por una pista M3 (y = 6,6 µm) hasta el tronco VC del canal derecho (r3),
  que se prolonga hacia abajo. Con diodo el límite pasa a 20 000 (Ant.e). La celda tiene n+/psub a VSS y p+/NWell a
  VDD; con VC entre 0,4 y 0,8 V los dos quedan en inverso: fuga del orden de fA–pA frente a ≈ 150 nA de carga de CT, y
  unos pocos fF frente a 24,6 pF (estimación; despreciables).
  El esquemático lleva X8 (`sg13g2_antennanp.sym`, A = VC) agregado al final, sin tocar el resto; el netlist LVS
  también (con el subcircuito de la CDL de IHP).
- **Fila lógica compactada:** un solo `sg13g2_fill_1` (0,48 µm) después de cada nor2 alcanza para liberar la columna
  M2 por donde sale B (en nor2_1, B e Y comparten columna); se quitó el hueco entre buf_1 y buf_4. Fila:
  nor2 · fill · nor2 · fill · buf_1 · buf_4 · antennanp = 12,0 µm (antes 12,48 µm sin el diodo).

## Desacople VDD–VSS (C5)

- `cmim` de 93,6 × 30,6 µm (MIM) en la zona libre sobre el divisor: **C5 = 4,31 pF** (fórmula de la PCell; área
  2864 µm² < 5625 µm² de MIM.g). No cambia el área total (229,3 × 135,9 µm).
- Placa inferior (Metal5) a **VSS**: franja M5 hasta el lado superior del anillo ptap del divisor, con 6 pilas M1→M5.
  Placa superior (TopMetal1) a **VDD**: el tronco VDD (t0, M2 de 1 µm) sube hasta una toma M3→TopMetal1 bajo la esquina
  inferior derecha.
- Antena: VDD y VSS tienen difusión conectada (cuenta como diodo) y ninguna compuerta conectada, así que C5 no suma
  relación de antena.
- En el esquemático, C5 (`sg13g2_pr/cap_cmim`, w = 93,6 µm, l = 30,6 µm) está agregado entre VDD y VSS sin tocar el
  resto. En simulación con fuente ideal no cambia nada; sirve con la impedancia real de la red de alimentación.

## LVS contra el netlist de xschem (30/11)

El LVS oficial contra `simulation/wd_oscillater.spice` (xschem) da un solo desacuerdo: **RR4 (RT, rppd con b = 99)**;
el resto de los dispositivos, redes y puertos coincide (incluidos X8 y C5). Son dos inconsistencias del PDK con
resistores doblados, no errores del layout:

| Parámetro | Esquemático / PCell / modelo | Extraído por el deck | Causa |
|---|---|---|---|
| l | 104,70 µm (largo por tira; modelo: leff = (b+1)·l + (2/κ·weff + ps)·b) | 106,875 µm | el deck usa l = arista mínima del cuerpo + w |
| ps | no lo escribe el `lvs_format` del símbolo (queda 0) | 0,18 µm | el deck mide la separación entre tiras |

El valor físico es el del esquemático: si se simulara con el l extraído, R subiría ≈ 2 % (≈ 100 × 2,175 µm sobre
≈ 10,6 mm de leff). Solución en el esquemático, sin tocar la simulación: la instancia R4 lleva un `lvs_format` propio
(xschem permite sobrescribir el formato del símbolo en la instancia) con dos propiedades solo para LVS:

```
l_lvs=106.875e-6
ps_lvs=0.18e-6
lvs_format="R@name @pinlist @value \\$SUB=@body \\$[@model\\\\] w=@w l=@l_lvs ps=@ps_lvs b=@b m=@m"
```

El netlist de simulación sigue con l = 104,70 µm; el netlist en modo LVS sale con l = 106,875 µm y ps = 0,18 µm, y el
LVS se corre directamente contra él. Si cambia la geometría de RT, `l_lvs` se actualiza con el valor que extrae el deck.
(`scripts/lvs/lvs_netlist_fix.py` queda como alternativa para corregir un netlist sin tocar el esquemático.)

Para PEX: el netlist extraído también trae l = 106,875 µm; hay que volver a 104,70 µm antes de
simular; si no, el período sale ≈ 2 % más largo por un artefacto del deck. ps = 0,18 µm sí es correcto: es el
valor por defecto del modelo rppd.

**Modo de LVS:** en modo plano (por defecto) las etiquetas internas de las celdas estándar se aplanan y la red de
salida queda con dos nombres (`CLK` del pin y `X` de buf_4); el chequeo estricto de puertos lo marca como
«Port mismatch 'CLK,X' vs. 'CLK'» aunque dispositivos y redes coincidan. Se corre en modo jerárquico, donde cada
etiqueta queda dentro de su celda:

```
run_lvs.py --layout=design/blocks/oscillator/layout/wd_oscillater.gds \
  --netlist=design/blocks/oscillator/schematic/simulation/wd_oscillater.spice --topcell=wd_oscillater \
  --run_mode=deep --combine_devices --purge_devices --disable_tap_extraction
```

