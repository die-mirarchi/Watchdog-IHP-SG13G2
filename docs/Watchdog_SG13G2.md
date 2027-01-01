# Watchdog para microcontrolador en IHP SG13G2

**Documento único del proyecto** · Tesis de Ingeniería Electrónica · Diego M. · Corte: 29/12/2026

Reúne diseño, verificación, layout, flujo de trabajo y pendientes. Se edita este `.md`; el PDF se genera con `docs/build_pdf.py`. Solo contiene información vigente: las versiones anteriores están en el historial de git.

**Convenciones**

| Término | Significado |
|---|---|
| T | Período del reloj interno; nominal 97,656 µs (1024·T = 100 ms). Los porcentajes de tiempo se refieren a este valor, salvo aviso |
| PVT | 5 esquinas MOS (tt, ss, ff, sf, fs) × −40/27/85 °C × 1,08/1,2/1,32 V, con R y C típicos |
| W/L | En µm |
| *(calc.)* | Cuenta con parámetros del PDK, sin simular |
| Simulador | ngspice + PSP103/r3_cmc por OSDI. wd_clkmon y wd_oscillater, además, con VACASK y los mismos modelos |

Ningún resultado incluye Monte Carlo.

# 1. Estado del proyecto

## 1.1 Resumen

| Tema | Estado |
|---|---|
| Esquemáticos | v1.0 cerrados y validados en simulación (16/11/2026); wd_clkmon rediseñado el 03/12 |
| Layout cerrado (DRC, LVS y PEX) | schmitt, bias, comp_sup, comp_inf, wd_oscillater, wd_clkmon, one_bit, counter17, WDI_INPUT, wd_reset_sync, wd_por |
| Reloj | 96,99–99,00 µs en 45/45 esquinas (−0,68…+1,37 %) con R y C típicos |
| Consumo | ≈ 9,2 µA (tt, 27 °C, 1,2 V); ≈ 6–15 µA en PVT. El oscilador es el 84 % |
| POR | Sube 0,49–1,02 V, baja 0,39–0,81 V |
| Pérdida de reloj | Detección 216–1945 µs en esquemático; 221–1984 µs con parásitos |

## 1.2 Matriz por bloque

| Bloque | Simulación de esquemático | Layout | DRC | LVS | PEX frente al esquemático |
|---|---|---|---|---|---|
| schmitt | 45 esquinas | 4,80 × 3,78 µm | ✔ | ✔ | ✔ ΔVT = 0; retardo +8–10 % |
| bias | 18/18 | 56,9 × 46,1 µm | ✔ | ✔ | ✔ ΔVBN −0,2 mV; ΔI_DD −0,28 % |
| comp_sup | 18/18 | 27,0 × 21,0 µm | ✔ | ✔ | ✔ retardo +13…+19 %; umbral ≤ +0,55 mV |
| comp_inf | 18/18 | 25,7 × 22,9 µm | ✔ | ✔ | ✔ retardo +7…+20 %; umbral ≤ +0,10 mV |
| wd_oscillater | 45/45 + 8 de R/C | 229,3 × 135,9 µm | ✔ con antena | ✔ | ✔ ΔT +0,73…+0,90 % |
| wd_clkmon | 94/94 | 37,44 × 30,50 µm | ✔ con antena, sin densidad | ✔ | ✔ 94/94; detección +1,8…+2,7 % |
| wd_por | DC 45, transitorio 26, ripple 40 | 67,9 × 65,4 µm | ✔ con antena, sin densidad | ✔ | ✔ umbrales ≤ 3,9 mV en 45/45; retardo +0,5…+1,7 % |
| wd_reset_sync | 18/18 + lógica | 37,92 × 18,90 µm | ✔ con antena, sin densidad | ✔ | ✔ 34 flancos en 27/27; caída +3…+4 % |
| WDI_INPUT | 18/18 + lógica | 42,24 × 3,78 µm | ✔ con antena, sin densidad | ✔ | ✔ retardos +11…+15 %; energía +24…+27 % |
| one_bit | 27/27 tt, ss y ff | 24,0 × 3,78 µm | ✔ con antena, sin densidad | ✔ | ✔ retardo +6…+22 %; energía +20…+21 % |
| counter17 | Icarus + ngspice 9/9 tt y ss | 48,00 × 34,02 µm | ✔ con antena, sin densidad | ✔ | ✔ acarreo +29…+32 % |
| wd_control | Icarus + ngspice 9/9 tt y ss | pendiente | — | — | — |
| wd_watchdog (top) | lógica 38/38; analógico 52/53 | pendiente | — | — | — |
| Pads y salida | solo cuentas y R_on | pendiente | — | — | — |

## 1.3 Pendientes, por prioridad

**Decisiones**

1. **Tolerancia de tiempos.** El repositorio usa −22/+26 % sin trim como criterio, pero todavía no está cerrado como especificación. Con parásitos el peor caso apilado llegaría a ≈ +26,6 % *(calc., §4.1)*. Opción A: trim de R_T o C_T (cuesta área, pines y lógica). Opción B: especificar mínimo y máximo con margen, por ejemplo −22/+28 %.
2. **Layout digital.** El plan original es una macro con LibreLane/OpenROAD; los bloques cerrados se hicieron a mano (27/12). Definir si wd_control sigue así o por la macro.

**Verificación**

3. **Densidad de metal** de los bloques cerrados desde el 27/12: se revisa en el top, con el relleno.
4. **Re-exportar netlists**: el 16/12 se redibujaron wd_por, wd_watchdog, wd_control, wd_oscillater y los comparadores. A simple vista la conectividad es la misma; falta exportar y confirmar que los netlists no cambian. Ya se confirmaron, sin cambios de conectividad, WDI_INPUT, wd_reset_sync y wd_clkmon (27/12), wd_oscillater con sus comparadores (29/12) y wd_por (01/01).
5. **PEX de los bloques del 29–30/11**: repetir `check_ext_caps.py` (§9.5) sobre su extracción; wd_oscillater ya se revisó (29/12). Sus netlists tienen capacidad a VSS en las señales, así que no muestran el error de magic, pero no se compararon red por red.
6. **Monte Carlo**: oscilador (σ_T ≈ 0,5 % esperado), comparadores con bias, schmitt, wd_por (σ ≈ 4 mV) y wd_clkmon (margen de 8 % sobre 200 µs).
7. Rampas lentas de VDD con la lógica a nivel transistor en esquinas extremas.

**Layout**

8. wd_control y wd_digital, floorplan del top (F2) e integración (F4) con DRC, LVS, PEX y verificación post-layout.
9. Anillo de pads (§8).

**Documentación**

10. Capítulos de la tesis y datasheet de Overleaf.

**Mejoras menores**: invertir C2 del bias (placa superior a VBP) pasa ≈ 7 fF de VBP de VSS a VDD; avisar a IHP de la convención de `l` del deck LVS en resistores doblados (§9.4).

# 2. Funcionamiento y especificación

El microcontrolador debe dar un flanco ascendente en `WDI_IN` antes de que venza el timeout. Si no lo hace, `RESET_OUT` = 1 durante 100 ms. El circuito tiene reloj, reset de encendido y detector de pérdida de reloj propios, así que no depende del microcontrolador.

![Modos y transiciones](figuras/modos.svg)

## 2.1 Secuencia

1. **Encendido.** Con VDD bajo el umbral del POR todo está en reset y RESET_OUT = 0. `POR_B` se libera 34 flancos de reloj después (≈ 3,3 ms). En ese tiempo se leen SET1 y SET0.
2. **Arranque.** Timeout de 10 s, para tolerar arranques lentos del microcontrolador.
3. **Normal.** El primer WDI pasa al timeout elegido por SET. Cada flanco reinicia la cuenta.
4. **Reset.** Al vencer, RESET_OUT = 1 durante 1025·T. WDI se ignora y la configuración se vuelve a leer. Después vuelve a arranque.
5. **Deshabilitado.** Solo con SET = 11 en los pines y en los latches: ni el firmware ni un error en un latch lo apagan.
6. **Pérdida de reloj.** El watchdog se reinicia a sí mismo sin activar RESET_OUT y arranca de nuevo cuando vuelve el reloj.

## 2.2 Especificación v1.0

| Parámetro | Valor | Observación |
|---|---|---|
| Alimentación | VDD 1,2 V ±10 % (1,08–1,32 V) | IOVDD de 3,3 V solo en los pads, pendientes |
| Temperatura | −40 a 85 °C | Rango de todas las simulaciones |
| Reloj interno | 10,24 kHz (T = 97,656 µs) | 96,99–99,00 µs en PVT con R/C típicos |
| Tolerancia de tiempos | −21,5…+25,6 % con R y C en esquina, apiladas | ≈ ±17 % en suma cuadrática *(calc.)*. No cumple el ±20 % original; ver §4.1 |
| Timeout normal | 0,1 / 1 / 10 s, o deshabilitado | 1025 / 10 241 / 102 401·T, exactos en ciclos |
| Timeout de arranque | 10 s | Tras encendido, cada pulso y cada pérdida de reloj, hasta el primer WDI |
| Pulso de reset | 100 ms (1025·T) | Sale directo de un flip-flop, sin glitches |
| WDI_IN | Alto y bajo ≥ 1 ms | Alcanza con ≥ T máx ≈ 0,123 ms; latencia 1–2·T |
| POR | Sube 0,49–1,02 V, baja 0,39–0,81 V | Histéresis 74–203 mV |
| Brown-out | El POR reinicia antes de que la lógica deje de funcionar | No se garantiza un reset por encima de ese punto: el umbral de bajada llega a 0,39 V en ff (§4.6) |
| Pérdida de reloj | 0,22–1,95 ms (0,22–2,00 ms con PEX) | No activa RESET_OUT |
| Consumo | ≈ 9,2 µA (tt); ≈ 6–15 µA en PVT | Suma por bloque |
| Dispositivos | CMOS lv, hv solo en wd_clkmon, rhigh, rppd, MIM | L ≤ 10 µm en todo MOS; sin HBT ni bandgap |

## 2.3 Pines del top y selección de timeout

| Pin | Dirección | Función |
|---|---|---|
| WDI_IN | entrada | Servicio: cada flanco ascendente reinicia la cuenta |
| SET1, SET0 | entrada | Selección de timeout |
| RESET_OUT | salida | Reset al microcontrolador, activo en alto, 100 ms, sin pad |
| VDD, VSS | alimentación | 1,2 V ±10 % |

| SET1 SET0 | Timeout normal | Toma del contador | Arranque | Pulso |
|---|---|---|---|---|
| 00 | 10 241·T = 1,000 s | Q13·Q11 | 102 401·T = 10,00 s | 1025·T = 100,1 ms |
| 01 | 1025·T = 100,1 ms | Q10 | igual | igual |
| 10 | 102 401·T = 10,00 s | Q16·Q15·Q12 | igual | igual |
| 11 | deshabilitado | — | — | — |

## 2.4 Del alcance original a la v1.0

| Tema | Propuesta (05/10/2026) | v1.0 |
|---|---|---|
| Habilitación | Pin EN | Eliminado: vigila desde el POR, con modo arranque |
| Timeout | 1 s fijo | 0,1 / 1 / 10 s o deshabilitado, por pines |
| Reset | 100 ms, activo bajo | 100 ms, activo en alto y sin pad; el drenador abierto activo bajo queda para el anillo de pads |
| Interfaces | 3,3 V | Pendientes, con los pads |
| Precisión | ±20 % en PVT | −0,7…+1,4 % con R/C típicos; −21,5…+25,6 % con esquinas de R y C |
| Agregados | — | POR propio, liberación síncrona, configuración autorreparable y detector de pérdida de reloj |

# 3. Arquitectura

## 3.1 Top wd_watchdog

![Top wd_watchdog](figuras/top.svg)

| Inst. | Celda | Entradas | Salidas → destino |
|---|---|---|---|
| x1 | wd_oscillater | VDD, VSS | CLK → x2, x4, x5, x6 |
| x3 | wd_por | VDD, VSS | POR_DET_N → x9 |
| x6 | wd_clkmon | CLK | CLK_LOST → x8 |
| x8, x9 | inv_1, and2_1 | POR_DET_N, CLK_LOST | POR_RAW_N = POR_DET_N · ¬CLK_LOST → x2 |
| x2 | wd_reset_sync | POR_RAW_N, CLK | POR_B → todos los flip-flops y latches |
| x4 | WDI_INPUT | WDI_IN, CLK, POR_B | WDI_EDGE → x5 |
| x5 | wd_digital | CLK, POR_B, WDI_EDGE, SET1, SET0 | RESET → RESET_OUT; BOOT y ACTIVE para observación |

- **El oscilador no tiene reset**: arranca solo con VDD, así que el sincronizador siempre tiene reloj.
- **Aserción asíncrona y liberación síncrona**: POR_B baja de inmediato y sube alineado con CLK.
- **La pérdida de reloj no resetea al microcontrolador**: una falla del reloj del watchdog no debe detener al sistema.
- **Un solo dominio de reloj**: WDI se sincroniza antes de usarse.

## 3.2 Por qué un oscilador RC de relajación

| Opción | Precisión sin trim | Consumo | Veredicto |
|---|---|---|---|
| Anillo con inversores limitados en corriente | ±50 % o peor | muy bajo | Descartada: depende de V_th, VDD y T |
| **Relajación RC ratiométrico** | ≈ ±17 % por proceso + ±1 % | ≈ 8 µA | **Elegida**: T depende solo de R·C y de cocientes de VDD |
| Relajación con bandgap y corrientes PTAT/CTAT | ±3–5 % con trim | 10–20 µA | Fuera de alcance para el primer tapeout |
| Cristal externo | < 0,01 % | — | Contradice un watchdog independiente |

## 3.3 Criterios de dimensionamiento

| Dispositivo | Parámetros del PDK | Uso |
|---|---|---|
| rhigh | 1360 Ω/□ (1160–1560); TC1 −2300 ppm/K; x_w −0,04 µm; r_z 80 Ω·µm; A_R 5 %·µm | Divisores y polarización: en un cociente se cancelan tolerancia y TC |
| rppd | 260 Ω/□ (234–286); TC1 +170 ppm/K; x_w +0,006 µm; r_z 35 Ω·µm; A_R 2 %·µm | R_T del oscilador: TC 13 veces menor |
| cap_cmim | 1,5 fF/µm² + 40 aF/µm; ±10 %; ≈ 3,6 ppm/K | C_T, C del POR, integradores y desacople |
| sg13_lv_nmos / pmos | A_VT 3,9 / 2,2 mV·µm | Pares y espejos |

```
R      = R□·Leff/(W + xw) + 2·rz/W        Leff = (b+1)·L + (2/1,85·W + ps)·b      ps = 0,18 µm por doblez
C      = 1,5 fF/µm² · W·L + 40 aF/µm · 2(W+L)
σ(ΔVth) = AVT/√(W·L)                       σ(ΔR)/R = AR/√(W·L)
```

- **≈ 1 µA por rama analógica**: con 10 kHz los comparadores tienen medio período (≈ 49 µs) para decidir.
- **Espejos 1:1 con el mismo W y el mismo L** que su referencia. Excepción justificada: wd_clkmon (§4.7).
- **L largo en analógico**: más r_o y menos mismatch. Regla propia: L ≤ 10 µm; las L mayores se arman con pilas en serie.
- **Lógica en tamaño _1**: el margen temporal es de ≈ 10⁵. Buffers mayores solo donde hay carga real (CLK, CLR).
- **Sin dispositivos ideales**: todo sale del PDK o de `sg13g2_stdcell`.
- En los resistores, `m` pone celdas en paralelo; la serie se arma con `b` o en cadena.

# 4. Bloques analógicos

## 4.1 wd_oscillater — reloj de 10,24 kHz

![Oscilador](figuras/oscilador.svg)

C_T se carga y descarga por R_T desde DRIVE, que vale VDD o 0. `comp_sup` detecta VC > VH (RST) y `comp_inf`, VC < VL (SET); un latch NOR recuerda el sentido. Con VC = 0 al encender, SET = 1 y arranca solo, cargando.

```
VL = VDD/3,  VH = 2·VDD/3   ⇒   T = 2·RT·CT·ln 2 ≈ 1,386·RT·CT      (no depende de VDD)
RT = 260·(100·104,70 + 99·(1,081·1,006 + 0,18))/1,006 + 70 Ω = 2,738 MΩ
CT = 4 · 6,154 pF = 24,62 pF     τ = 67,41 µs     T ideal = 93,45 µs     T simulado = 97,95 µs
```

La diferencia de +4,8 % es ≈ 1,4 % de retardo del lazo y sobrepaso más ≈ 3 % de capacidad parásita en VC. Es casi constante en PVT y se absorbió en la L de R_T.

| Inst. | Valor | Justificación |
|---|---|---|
| R4 (R_T) | rppd 1/104,70, b = 99 → 2,738 MΩ | rppd por su TC: deriva de ±1 % (rhigh daría +16/−13 %). W = 1 µm para que el error de ancho pese 3 % y no 6 %. Plegado para ir debajo de C_T |
| C4 (C_T) | cap_cmim 64×64, m = 4 → 24,62 pF | Reparto R–C cercano al área mínima; ahorra ≈ 11 000 µm² frente a 8 MIM |
| R1–R3 | rhigh 1/450 → 637,7 kΩ c/u | Divisor de resistores iguales; 0,63 µA; σ_T ≈ 0,21 % |
| C1, C3 | cap_cmim 20×20 → 0,60 pF | Filtran el kickback de los comparadores: τ = 0,26 µs ≪ T/2 |
| x1 / x2 / x3 | bias / comp_inf / comp_sup | §4.2 a §4.4 |
| x4, x5 | nor2_1 | Latch: CHG = NOR(RST, NCHG), NCHG = NOR(SET, CHG) |
| x6 / x7 | buf_1 (DRIVE) / buf_4 (CLK) | R_on de DRIVE ≈ 0,1 % de R_T; CLK maneja 120–200 fF |
| x8 | sg13g2_antennanp en VC | Diodo de antena agregado en layout; fuga fA–pA frente a ≈ 150 nA de carga *(calc.)* |
| C5 | cap_cmim 93,6×30,6 → 4,31 pF | Desacople VDD–VSS agregado en layout |

### Resultados

![Arranque y oscilación en tt, 27 °C, 1,2 V: T = 97,95 µs, duty 49,8 %](figuras/osc_ondas.svg)

![Error de T en 45 esquinas con R y C típicos](figuras/osc_error_T.svg)

- **PVT, 45/45**: T = 96,99–99,00 µs, duty 49,4–49,9 %. La temperatura domina (≈ +1,9 % de −40 a 85 °C); VDD pesa < 0,2 %.
- **I_DD**: 7,63 µA en tt; 5,24–10,44 µA en PVT.
- **Ruido numérico**: 6 de 45 corridas necesitaron otro paso máximo (0,07 µs). En ff/27 °C/1,08 V, un paso de 0,1 µs dio 12,96 µA con el latch a media tensión; con 0,05, 0,07 y 0,13 µs da 6,99 µA y el mismo T. Es un artefacto del simulador.

![Esquinas de proceso de R y C](figuras/osc_esquinas_RC.svg)

### Tolerancia de tiempos

Ninguna geometría entra en ±20 % con R y C en esquina a la vez: C sola varía ±10 % y R□ otro ±10 %.

| Caso extremo | Referido a 97,656 µs | Referido a 100 µs |
|---|---|---|
| Esquemático, R + C wcs (ss/85 °C/1,08 V): 122,64 µs | +25,6 % | +22,6 % |
| Esquemático, R + C bcs (ff/−40 °C/1,32 V): 76,69 µs | −21,5 % | −23,3 % |
| PEX, peor simulado (ss/−40 °C/1,08 V): 121,69 µs | +24,6 % | +21,7 % |
| PEX, mejor simulado (ff/85 °C/1,32 V): 78,81 µs | −19,3 % | −21,2 % |
| PEX estimado en ss/85 °C/1,08 V: ≈ 123,6 µs *(calc., +0,80 %)* | **≈ +26,6 %** | ≈ +23,6 % |

> **Atención.** El «−21,2/+21,7 %» de los documentos anteriores está referido a 100 µs, no al período nominal, y sale de condiciones de T distintas de los extremos de esquemático. Los timeouts se definen con 1024·T = 100 ms, así que la referencia correcta es 97,656 µs. Con ella, el criterio de +26 % queda justo o se excede en el peor caso apilado con parásitos.

Un watchdog se diseña contra el timeout **mínimo**, porque el firmware tiene que dar servicio antes. Con −22/+26 %: 0,1 s → 0,078–0,126 s; 1 s → 0,78–1,26 s; 10 s y arranque → 7,8–12,6 s; pulso → 78–126 ms. Si hiciera falta cerrar en ±20 %, la opción sin pines nuevos es un trim por metal de R_T, con tramos de ≈ 4 % puenteados en metal superior *(calc.)*.

### Sensibilidades

- TC de R entre 85 y −40 °C: rhigh −12,6/+16,4 %; rppd +1,1/−1,0 %.
- Esquina de R según W: 0,5 µm da +16,9/−15,1 %; 1 µm da +13,4/−12,6 %. W = 2 µm mejoraría 1,7 puntos con ≈ 42 000 µm² de resistor.
- ΔT/T ≈ 0,27 %/mV · Δ(VH − VL). Un corrimiento común de los dos umbrales no cambia T. Con σ_os ≈ 1 mV por comparador, σ_T ≈ 0,37 % *(calc.)*.

## 4.2 bias — polarización de los comparadores

![bias](figuras/bias.svg)

Referencia resistiva simple: R1 fija I_ref sobre el diodo M1 (VBN) y M3 la copia al diodo PMOS M2 (VBP). No tiene punto de operación degenerado ni necesita circuito de arranque. Su variación con PVT no afecta a T.

```
Iref = (VDD − VGS)/R1 ≈ (1,2 − 0,34)/701 kΩ ≈ 1,2 µA
```

| Inst. | W/L o valor | g_m/I_D | Justificación |
|---|---|---|---|
| R1 | rhigh 0,5/237 (701 kΩ) | — | I_ref ≈ 1,2 µA |
| M1, M3 (n) | 2/4 | ≈ 12 S/A | Inversión moderada; referencia de las copias N |
| M2 (p) | 4/4 | ≈ 9 S/A | W doble por la menor movilidad; referencia de las copias P |
| C1 (VBN–VSS), C2 (VDD–VBP) | MIM 26×26 ≈ 1 pF | — | C2 a VDD: el V_SG de las fuentes P no ve el ruido de VDD |

**Verificación**: arranque con rampa de 10 µs, 18/18 (tt, ss). VBN 0,302–0,382 V; I_DD 1,81–3,44 µA.

## 4.3 comp_sup — umbral superior

![comp_sup](figuras/comp_sup.svg)

Entrada NMOS porque VH = ⅔·VDD ≥ 0,72 V deja margen para el par y la cola. Con una sola etapa el offset sistemático dependía de VDD y T (−2 a −39 mV). Una segunda etapa con la misma densidad de corriente y el mismo L que la carga lo cancela:

```
(W/L)XM1/IXM1 = (4/4)/1 µA = (2/4)/0,5 µA = (W/L)XM3/IXM3   ⇒   Vos sistemático ≈ 0
σos = √[(5,5/√40)² + (3,1/√8 · 0,37)²] = 0,96 mV
```

| Inst. | W/L | I_D | Justificación |
|---|---|---|---|
| XM4, XM5 (par) | 20/2, ng = 4 | 0,5 µA | Inversión débil (≈ 25 S/A); 4 dedos para centroide común |
| XM2, XM3 (carga p) | 2/4 | 0,5 µA | Inversión fuerte: su mismatch pesa ×0,37 |
| XM6 (cola), XM7 (fuente) | 2/4 | 1 µA | Copias 1:1 de M1 del bias |
| XM1 (2.ª etapa p) | 4/4 | 1 µA | Doble W/L y doble corriente que la carga |
| x1 | schmitt | — | Flanco limpio hacia el latch |

**Verificación**: offset −2,5…−0,2 mV con el bias real, 18/18.

## 4.4 comp_inf — umbral inferior

![comp_inf](figuras/comp_inf.svg)

Versión complementaria, con entrada PMOS porque VL ≈ 0,36–0,44 V no deja margen a un par NMOS. Es el margen más justo del oscilador: a 1,08 V la cola tiene V_SD ≈ 0,17 V. Por eso el par usa L = 1 µm.

| Inst. | W/L | Justificación |
|---|---|---|
| XM7, XM8 (par p) | 20/1, ng = 4 | Inversión débil; σ = 0,70 mV |
| XM9, XM10 (carga n) | 1/8 | Inversión fuerte |
| XM1 (cola), XM2 (fuente) | 4/4 | Copias 1:1 de M2 del bias |
| XM3 (2.ª etapa n) | 2/8 | Doble W/L que la carga, mismo L |

**Verificación**: offset −0,10…−0,05 mV, 18/18.

## 4.5 schmitt — inversor Schmitt de 6 transistores

![schmitt](figuras/schmitt.svg)

La librería sg13g2 no tiene Schmitt. Hay **5 instancias**: comp_sup, comp_inf, wd_por y 2 en wd_clkmon. Con OUT = 1, XM9 eleva N_MID y sube VT+; con OUT = 0, XM8 baja P_MID y baja VT−.

| Inst. | W/L | Justificación |
|---|---|---|
| XM4, XM5 (p) | 1,04/0,13 | Pila p ≈ 1,37 × la n, para centrar la conmutación |
| XM6, XM7 (n) | 0,76/0,13 | Pila n de tamaño mínimo práctico |
| XM8 (p), XM9 (n) | 0,42/0,13 | Realimentación débil: ≈ 0,2·VDD de histéresis sin trabar la conmutación |

**Verificación** (45 esquinas): VT+ 0,637–0,836 V, VT− 0,400–0,581 V, histéresis 187–311 mV (208–310 mV en tt/ss).

**Por qué hace falta**: la segunda etapa mueve la entrada del latch a ≈ 8 mV/ns y cruza el umbral de una compuerta en 10–20 ns. Con 20 mV rms de ruido, un inversor da flancos múltiples y el Schmitt no.

![Ruido de 20 mV rms en ff, 27 °C, 1,08 V: arriba Schmitt, abajo inversor](figuras/schmitt_vs_inversor.webp)

## 4.6 wd_por — reset de encendido

![wd_por](figuras/por.svg)

- **Detector**: XR1–XR2 dan VD = k·VDD en la compuerta de XM1, y XR4 alimenta X. Cuando XM1 pide más corriente que la que entrega XR4, X cae. El TC negativo de rhigh compensa en parte la caída de V_th con la temperatura.
- **Retardo**: el RC se carga desde VOKB = buf(VOK), así que arranca recién cuando VDD está bien y además filtra pulsos.
- **Salida**: POR_RAW_N = VOK·DELAY, con aserción inmediata y liberación lenta. En el top se llama POR_DET_N. XM3 descarga DELAY cuando VDD cae.

```
VDD↑ ≈ VGS(XM1)/k     k = 385/(320+385) = 0,546     τ = 192 kΩ · 6,15 pF ≈ 1,2 µs
σ(VGS) = 3,9/√(0,3·9,9) = 2,3 mV   ⇒   σ(VDD↑) ≈ 4 mV
```

| Inst. | Valor | Justificación |
|---|---|---|
| XR1 / XR2 | rhigh 0,5/320 y 0,5/385 (0,95 / 1,14 MΩ) | k no depende de tolerancia ni TC. Umbral máximo 1,02 V < 1,08 V; con 360 µm llegaba a 1,10 V y no liberaba nunca |
| XR4 | rhigh 0,5/675 (2,0 MΩ) | Carga lineal de X |
| XM1 | lv_nmos 0,3/9,9 | V_GS ≈ V_th a la corriente de disparo: el umbral sigue al proceso |
| x1 / x3 | schmitt / buf_1 | El buffer separa el RC del Schmitt: conectado directo, el umbral de bajada caía de 0,61 a 0,40 V (tt) |
| XR3 / XC1 | rhigh 0,5/65 (192 kΩ) / MIM 64×64 | Retardo mínimo y filtro de pulsos |
| XM3 | lv_pmos 2/0,13, S = G = B = VDD | Vacía DELAY cuando VDD cae |
| x2 | and2_1 | Aserción en ≤ 0,12 µs aunque C siga cargado |

![Umbrales del POR y ventana de histéresis en 45 esquinas](figuras/por_umbrales.svg)

**Verificación**

| Ensayo | Resultado |
|---|---|
| DC, 45 esquinas (MOS × T × R) | Sube 0,490–1,016 V; baja 0,390–0,813 V; histéresis 74–203 mV; I_DD 0,78–1,67 µA a 1,2 V |
| Transitorio, 8 perfiles | 26/26: rampas de 1 µs a 10 ms, caída a 0,35 V, corte de 10 µs. Retardo 0,6–1,4 µs |
| Ripple de 25–40 mV, 10 kHz a 1 MHz | 40/40: una sola liberación y una sola aserción |

![Caídas de VDD de 100 µs a 0,75, 0,55 y 0,35 V con VDD = 1,08 V](figuras/por_caidas.webp)

### Brown-out: especificación, no circuito

¿Sigue funcionando la lógica en toda caída que el POR no detecta? Ensayo con un contador de 3 one_bit, dllrq_1 y dfrbp_2, VDD fija y CLK de 10 kHz:

| MOS | Lógica correcta a 0,30 V (−40/27/85 °C) | A 0,35 V | Umbral de bajada del POR | Margen mínimo |
|---|---|---|---|---|
| ff | sí / sí / sí | sí / sí / sí | 0,39–0,55 V | ≥ 90 mV |
| tt | sí / sí / sí | sí / sí / sí | 0,54–0,68 V | ≥ 240 mV |
| fs | sí / sí / sí | sí / sí / sí | 0,50–0,64 V | ≥ 200 mV |
| sf | sí / sí / sí | sí / sí / aborto numérico | 0,57–0,72 V | ≥ 270 mV |
| ss | **no** / sí / sí | sí / sí / sí | 0,67–0,81 V | ≥ 320 mV |

El umbral del POR sigue al V_th del NMOS, igual que la lógica: es más alto en ss, justo donde la lógica necesita más tensión. **Especificación aprobada (01/01/2027)**: «el POR reinicia antes de que la lógica deje de funcionar», sin POR con bandgap (12–28 µA, ×2–3 de consumo). La caída a 0,40 V que no reinicia en ff/85 °C/R wcs queda dentro de ella: ahí la lógica del ensayo sigue bien hasta 0,30 V. Falta repetirlo con la lógica completa extraída (F4). El brown-out del microcontrolador es responsabilidad de su BOR.

## 4.7 wd_clkmon — detector de pérdida de reloj

![wd_clkmon](figuras/clkmon.svg)

Con reloj, MN1 vacía A en cada semiciclo alto y MN2 vacía B en cada semiciclo bajo, así que los dos quedan cerca de 0 V (≤ 0,24 V). Si CLK se detiene en cualquier nivel, uno de los dos se carga hasta VT+ y la NAND pone CLK_LOST = 1. El primer flanco nuevo lo libera. Detecta un reloj detenido o trabado a media tensión, **no** uno lento o rápido.

```
tdet ≈ C·VT+/I(MP1)       I(MP1) = [0,15/(10·10)]/(3,0/2) · IREF = IREF/1000
tdet mín ≥ 3·(Tmáx/2) = 185 µs          tdet máx ≲ 2 ms ≪ 0,1 s
```

| Inst. | Valor | Justificación |
|---|---|---|
| RB | rhigh 0,5/14,5, b = 47 (≈ 2,15 MΩ) | Fija I_REF. Plegada debajo de CA/CB, no ocupa área propia. Su TC negativo compensa la fuga en caliente |
| MP0 | 3,0/2 | Diodo del espejo; más ancho entra en inversión débil y aumenta la dispersión |
| MP1, MP2 [9:0] | 10 × 0,15/10 en serie | Copia de ≈ 0,2–1 nA. Excepción a «misma L»: igualarla dio más dispersión (×7,9 contra ×6,1) |
| CA, CB | MIM 16×16 (0,39 pF) | Cerca del mínimo de área total |
| MN1, MN2 | sg13_hv_nmos 0,3/0,45 | Fuga ≈ 6 pA en ff/85 °C (lv: 491 pA); R_on ≤ 32 kΩ descarga en ≈ 13 ns |
| xi1, xi2 | inv_1 | Llevan CLKN y CLKP a los rieles aunque CLK quede a media tensión |
| xsa, xsb, xn | schmitt × 2, nand2_1 | CLK_LOST = ¬(SA·SB) |

### Resultados

![Detección en tt, 27 °C, 1,08 V: 640 µs con CLK detenido en 0 y en 1](figuras/clkmon_ondas.svg)

![Detección en 94 casos](figuras/clkmon_deteccion.svg)

- **94/94 PASS** en ngspice (27/12; 5 MOS × 3 T × 1,08/1,32 V × R typ/bcs/wcs + 4 esquinas de MIM): detección 216–1945 µs, V_A y V_B con reloj de 22–236 mV, 202–730 nA. VACASK había dado los mismos límites con 93/94: no convergía en sf/−40 °C/1,32 V/R típica, que en ngspice pasa. Con el extraído también pasan los 94 (§7.5).
- **Extremos**: el más rápido es ff/85 °C/1,32 V con R y MIM bcs; el más lento, ss/−40 °C/1,08 V con R y MIM wcs.
- **Simulador**: VACASK reprodujo exactamente la v1.0 de ngspice (34/34, 230–2023 µs) antes de usarlo. No converge a 27,00 °C exactos en esta celda; esos casos se corrieron a 27,01 °C.
- **En el top** (Icarus, T_DET = 0,216 / 0,60 / 1,945 ms): PASS. Casos: oscilador que no arranca, CLK detenido en 0 y en 1, reloj que vuelve 1 µs después y caída durante un pulso.

### Por qué se rediseñó (03/12)

Objetivo: menor área con detección ≥ 200 µs en el peor caso.

| | v1.0 (16/11) | Vigente (03/12) |
|---|---|---|
| Referencia | 30 × nmos 0,15/10 en serie | rhigh bajo los MIM |
| MIM | 2 × 28×28 = 1568 µm² | 2 × 16×16 = 512 µm² |
| Espejo | 0,5/2 y 4 × 0,15/10 (k ≈ 1/67) | 3,0/2 y 10 × 0,15/10 (k ≈ 1/1000) |
| Descarga | lv 0,5/0,13 | hv 0,3/0,45 |
| Detección | 230–2023 µs (34 casos, sin esquinas de R) | 216–1945 µs (94 casos, con esquinas de R) |
| tt, 1,08 V: −40/27/85 °C | 583 / 843 / 1235 µs | 713 / 640 / 567 µs |
| Copia/fuga en ff/85 °C | 2,4× | ≈ 150× |
| Consumo (tt) | 0,093 µA | 0,376 µA |
| Área dominante *(calc.)* | ≈ 1960 µm² | ≈ 720 µm² |

1. **rhigh en vez de la pila NMOS.** La R de la pila sube con T y baja I_REF justo donde la fuga es máxima: con MIM de 16×16, ff/85 °C/1,32 V no detectaba nunca. A cambio se suma la tolerancia de rhigh angosta (−21/+25 %).
2. **MIM más chicos, compensados con la copia.** Como R ∝ área del MIM, la relación del espejo debe caer con C². Ensanchar MP0 lo lleva a inversión débil; alargar la copia cuesta menos.
3. **Descarga de óxido grueso.** Con la copia en ≈ 0,2–1 nA, la fuga lv dejaba 1,7× de margen. Con una fuga 3 veces mayor la versión lv no detecta en ff ni fs a 85 °C, y la hv cambia menos de 1 %.
4. **Límite del área.** El total ≈ 2a² + c/a⁴ tiene su mínimo cerca de a ≈ 15 µm *(calc.)*. Con 12×12 se ahorran ≈ 100 µm² a cambio de +0,3 µA y más dispersión.

| Descarga (fuga a VDD/2, ff/85 °C/1,08 V) | Fuga | Copia/fuga | R_on máx |
|---|---|---|---|
| lv 0,5/0,13 | 491 pA | 1,7× | ≈ 2 kΩ |
| lv 0,15/0,13 · 0,15/0,25 · 0,15/0,4 | 352 · 1911 · 3791 pA | 2,3 · 0,4 · 0,2× | — |
| 2 · 3 · 4 × lv 0,15/0,13 en serie | 139 · 88 · 64 pA | 5,7 · 9,1 · 12× | 9 · 14 · ≈ 18 kΩ |
| **hv 0,3/0,45** | 5,6 pA | ≈ 150× | 32 kΩ |

| Variante evaluada | MIM | Cambio | Detección (casos) | Resultado |
|---|---|---|---|---|
| V2 | 28×28 | rhigh 6,5 MΩ, MP0 0,92/2 | 301–2404 µs (94) | sin ahorro de MIM |
| V2b | 28×28 | rhigh 6,5 MΩ, MP0 0,74/2 | 264–1911 µs (94) | sin ahorro de MIM |
| V3 | 28×28 | rppd 1,14 MΩ, MP0 6,3/2 | 265–1958 µs (94) | +0,5 µA |
| D1 | 28×28 | rhigh, MP0 0,53/2, copia de 4 | 217–1331 µs (8) | sin ahorro de MIM |
| D4 | 28×28 | MP0 = 4 × 14/10 (L igualada) | 205–1622 µs (8) | más dispersión |
| E24 | 24×24 | MP0 0,98/2, copia de 4 | 185–1390 µs (8) | no cumple 200 µs |
| F20 / F16 | 20×20 / 16×16 | MP0 2,75/2 y 7,8/2, copia de 4 | 189–1848 / 176–2101 µs (8) | no cumplen 200 µs |
| G20 / G16 / G12 | 20 / 16 / 12 | copia de 8 / 10 / 16 | 240–1843 / 225–1948 / 172–1397 µs (8) | G12 no cumple |
| N16 | 16×16 | pila NMOS, copia de 12 | no detecta en ff/85 °C | falla por fuga |
| H16 | 16×16 | MP0 2,8/2, copia de 10, descarga lv | 215–1815 µs (94) | margen de fuga 1,7× |
| **H16 + hv** | 16×16 | MP0 3,0/2, descarga hv | 216–1945 µs (94) | **elegido** |
| K12 + hv | 12×12 | copia de 16, MP0 5,9/2 | 197–1842 µs (10) | −100 µm², +0,3 µA |

# 5. Bloques digitales

## 5.1 wd_reset_sync — liberación síncrona del reset

![wd_reset_sync](figuras/reset_sync.svg)

POR_RAW_N = 0 borra todos los flip-flops de forma asíncrona. Cuando sube, x1 y x2 sincronizan (SYNC); con EN = SYNC·DONE_N el contador de 5 bits cuenta 32 ciclos y su acarreo C4 pone POR_B en 1, retenido por la OR x9. En total, 34 flancos ≈ 3,3 ms (35 si la liberación cae sobre un flanco).

| Inst. | Celda | Función |
|---|---|---|
| x1, x2 | dfrbp_1 | Sincronizador; solo x1 puede quedar metaestable y tiene 97 µs para resolver |
| x3 | and2_1 | EN = SYNC·DONE_N |
| x4–x8 | one_bit × 5 | Contador; CLR = LO (x11, tielo) |
| x9 / x10 | or2_1 / dfrbp_1 | DN = C4 + POR_B; salidas POR_B y DONE_N |

**Verificación**: 18/18 a nivel transistor junto con wd_por (CLK ideal de 20 MHz). Una caída con POR_B = 1 lo baja y una caída durante la cuenta reinicia el retardo. Cubre rampas de VDD de hasta ≈ 3 ms. 31 celdas, ≈ 408 MOS.

![Sincronizador y POR a nivel transistor (tt, 27 °C, 1,08 V)](figuras/reset_sync_transistor.webp)

## 5.2 WDI_INPUT — sincronizador y detector de flanco

![WDI_INPUT](figuras/wdi_input.svg)

x1 y x2 (dfrbpq_1) sincronizan WDI_IN; x3 (dfrbp_1) guarda el valor anterior; `WDI_EDGE = SYNC·¬HIST` (x4, and2_1) dura un ciclo exacto.

- **Ancho mínimo**: alto y bajo ≥ T máx ≈ 0,123 ms. Con el criterio conservador de 2·T máx, el margen contra 1 ms es ×4.
- **Metaestabilidad**: t_r/τ_m ≈ 10⁶, MTBF astronómico aun con un solo flip-flop; el segundo se mantiene por práctica estándar.
- **Verificación**: 18/18 (tt, ss), con pulsos a mitad de ciclo y a ±5 ns de un flanco. En el top, 300 pulsos de fase aleatoria por ancho: ≥ 1·T se detecta siempre.

![Probabilidad de detección según el ancho del pulso y latencia](figuras/wdi_ancho.webp)

## 5.3 wd_digital

![wd_digital](figuras/digital.svg)

`wd_digital` = `wd_control` (x1) + `counter17` (x2) + `sg13g2_tiehi` (x3). Cuenta ciclos desde el último WDI; si llega al tiempo elegido, genera un pulso de 1025·T y vuelve a empezar.

| Celda | Instancias | Celdas | MOS |
|---|---|---|---|
| counter17 | 17 one_bit (17 dfrbp_1, 34 and2_1, 17 xor2_1, 17 inv_1), and2_1, and3_2 | 87 | 1000 |
| wd_control | 2 dllrq_1, dfrbp_1, dfrbp_2, mux4_1, mux2_1, mux2_2, buf_2, 2 a21o_1, and4_1, and3_2, 2 and2_1, nor2_2, or3_1, inv_1 | 17 | 222 |
| tiehi | Ninguna compuerta va directo a VDD o VSS | 1 | 4 |
| **Total** | 19 flip-flops + 2 latches | **105** | **1226** |

## 5.4 counter17 y one_bit

![counter17](figuras/counter17.svg)

![one_bit](figuras/one_bit.svg)

```
one_bit:   INC = Q ⊕ CI     D = INC·¬CLR     CO = CI·Q         reset asíncrono por POR_B
tomas:     T01 = Q10 (1024)     T00 = Q13·Q11 (10 240)     T10 = Q16·Q15·Q12 (102 400)     Q10_N
```

17 `one_bit` con acarreo en cadena (CI del bit 0 = HI) y un solo reloj. Cada número es el menor que tiene esos bits en 1, así que la toma nunca dispara antes de tiempo, y una cuenta corrupta termina en un timeout: no hay estados bloqueantes.

**Verificación**: Icarus recorre las 131 077 cuentas contra una referencia; ngspice, 51 ciclos a 50 MHz, 9/9 en tt y en ss, con t_CQ 0,22–0,40 ns y POR_B → Q 0,21–0,37 ns.

## 5.5 wd_control — configuración que se repara sola

![wd_control](figuras/wd_control.svg)

```
GN     = and2(POR_B, RS_N)                                  x18
CFGi   = dllrq_1(D = SETi, GATE_N = GN, RESET_B = HI)       x1, x2
DIS    = and4(CFG0, SET0, SET1, CFG1)                       x4
ACTIVE = nor2(DIS, RESET)                                   x14
TON    = mux4(T00, T01, T10, T10; S0 = CFG0, S1 = CFG1)     x10
TO     = mux2(A0 = T10, A1 = TON, S = NB)                   arranque → 10 s
HIT    = and3(ACTIVE, TO, ¬WDI_EDGE)
RESET⁺ = a21o(RESET, Q10_N, HIT)                            x16 dfrbp_2 → RESET_OUT
NB⁺    = and2(a21o(WDI_EDGE, ACTIVE, NB), RS_N)             BOOT = ¬NB
CLR    = buf_2(mux2(A0 = or3(DIS, WDI_EDGE, HIT), A1 = T01, S = RESET))
```

- **Relectura en cada pulso**: los latches son transparentes en el POR y durante cada RESET. Un error se corrige en el próximo pulso, y cambiar los puentes tiene efecto en el próximo reset.
- **DIS exige 11 en los latches y en los pines**: un error en CFG no deshabilita el watchdog.
- **CFG = 11 con pines ≠ 11**: el mux elige T10, el timeout más largo, hasta el próximo reset.
- **Prioridad de WDI**: si WDI y el final de la cuenta coinciden, gana WDI.

| Error forzado en CFG (`upset_tb.v`) | Sin autorreparación | v1.0 |
|---|---|---|
| A. SET = 00; CFG pasa a 11 y el firmware se cuelga | 0 resets en 30 s: FAIL | Reset a 25,56 s; CFG vuelve a 00: PASS |
| B. SET = 10, firmware sano; CFG pasa a 01 | 20 resets en 100 s: FAIL | 1 reset; CFG vuelve a 10: PASS |

**Verificación**: Icarus con las constantes reales, 36/36; ngspice con contador escalado de 6 bits, 9/9 en tt y en ss. CLR con buf_2 en lugar de buf_16 baja la fuga en ff/85 °C/1,32 V de 86,6 a 11 nA.

## 5.6 Funcionamiento por modo de SET

Simulación lógica del top (Icarus, T = 97,656 µs): arranque sin WDI → pulso; WDI al 80 % del timeout sin reset; sin WDI vence; un WDI durante el pulso se ignora.

![SET = 00 (1 s)](figuras/set00.webp)

![SET = 01 (0,1 s)](figuras/set01.webp)

![SET = 10 (10 s)](figuras/set10.webp)

![SET = 11: 0 flancos de RESET_OUT en 30 s](figuras/set11.webp)

# 6. Verificación del top

Simular todo el chip a nivel transistor en tiempo real no es viable (≈ 22 h para el timeout más corto) ni confiable: con el oscilador libre, el latch conmuta en un solo paso de integración y los flip-flops pueden capturar mal. Por eso se verifica por niveles.

| Nivel | Qué se simula | Resultado |
|---|---|---|
| Lógica (Icarus) | Netlist de xschem → Verilog con modelos de IHP; oscilador, POR y clkmon conductuales | 38/38 chequeos y 5 654 058 ciclos sin diferencias contra el modelo. El netlist con errores y 3/3 mutantes dan FAIL |
| Analógico en PVT (ngspice) | Oscilador + POR a nivel transistor con CLK de 120 fF: 45 esquinas + 8 de R/C | 52/53. La caída a 0,40 V en ff/85 °C/R wcs no reinicia (umbral de bajada 0,389 V): aceptada por la especificación de brown-out (§4.6) |
| Transistor, tt | (a) oscilador + POR en tiempo real; (b) toda la lógica + POR con CLK de 50 MHz | (a) T = 97,79 µs, POR a 0,75 V; (b) 2488 ciclos, 0 diferencias |
| Pérdida de reloj y configuración | `wd_watchdog_clkmon_tb.v` (5 casos), `upset_tb.v` (A, B) | PASS |

| Chequeo dirigido | Esperado | Medido |
|---|---|---|
| POR_B tras liberar POR_RAW_N | 34.º flanco | 3,24 ms |
| Arranque sin WDI | 102 401·T | 10,0001 s |
| Pulso de RESET_OUT | 1025·T | 100,10 ms |
| Timeout SET = 00 / 01 / 10 | N·T + 2–3·T | 1,0004 / 0,1003 / 10,0003 s |
| WDI cada 0,9 del timeout; trabado en 1; pulso de 2·T | sin reset; vence; reconocido | PASS |
| WDI durante el pulso; SET = 11; POR durante el pulso | ignorado; deshabilitado; baja asíncrono | PASS (< 2 ns) |

![Lógica y POR a nivel transistor (tt, 25 °C, 1,2 V)](figuras/top_transistor.webp)

![Encendido a nivel transistor con rampa de 100 µs](figuras/top_encendido.webp)

Las dos figuras son anteriores a la v1.0 (sincronizador de 2 flancos y R_T 1/338 con 8 MIM, mismo τ); el resto de la lógica no cambió.

## 6.1 Consumo y área por bloque

![Consumo por bloque en tt, 27 °C, 1,2 V](figuras/consumo.svg)

| Bloque | I(VDD) en tt (PVT) | Área MIM | Layout |
|---|---|---|---|
| wd_oscillater | 7,6–7,7 µA (5,2–10,5) | ≈ 18 500 µm² + 2864 de C5 | 31 169 µm² |
| — divisor | ≈ 0,63 µA | 800 µm² | |
| — bias | ≈ 2,6 µA | 1352 µm² | 2621 µm² |
| — comp_sup + comp_inf | ≈ 4,2 µA | — | 569 + 589 µm² |
| — R_T·C_T | ≈ 0,2 µA | 16 384 µm² | |
| wd_por | 1,1 µA (0,7–1,85) | 4096 µm² | 4437 µm² |
| wd_clkmon | 0,38 µA (0,20–0,73) | 512 µm² | 1142 µm² |
| Lógica | ≈ 20 nA; hasta ≈ 1,2 µA en ff/85 °C/1,32 V | — | pendiente |
| **Total** | **≈ 9,2 µA (≈ 6–15)** | **≈ 26 000 µm²** | |

El diseño original consumía 31,8 µA y usaba ≈ 84 000 µm² de MIM.

## 6.2 Cómo correr los bancos

Desde `design/top/schematic/simulation/`, dentro del contenedor. Antes, exportar `wd_watchdog.spice` desde xschem.

| Banco | Comando | Tiempo |
|---|---|---|
| Lógica completa | `sh run_logic.sh` | ≈ 40 s |
| Formas de onda por modo | `sh run_logic.sh wd_watchdog.spice wd_watchdog_plotset_tb.v +SET=0` (0 a 3) | — |
| Ancho de WDI | `sh run_logic.sh wd_watchdog.spice wd_watchdog_wdi_tb.v` | — |
| Pérdida de reloj | `sh run_logic.sh wd_watchdog.spice wd_watchdog_clkmon_tb.v` | — |
| Error en CFG | `sh run_logic.sh wd_watchdog.spice upset_tb.v` (`+B` para el caso B) | — |
| Analógico en PVT, 53 casos | `NPROC=2 python3 wd_watchdog_pvt.py` | ≈ 1 min/caso |
| Umbrales del POR | `python3 wd_watchdog_por_umbral.py` | ≈ 2 min |
| POR + sincronizador, 18 esquinas | `NPROC=2 python3 wd_reset_sync_pvt.py` | ≈ 6 min c/u |
| wd_clkmon, 94 casos | `python3 wd_clkmon_pvt.py` | — |
| Top a nivel transistor | `python3 wd_watchdog_tr.py` | ≈ 1 h |

- Cada script termina con un `VEREDICTO`. Si el netlist no expande las celdas estándar: `WD_STDCELL=/ruta/sg13g2_stdcell.spice`.
- Celdas digitales sueltas: `scripts/digital/run_logic.sh counter17` o `wd_control`, con `PDK_ROOT` definido.
- Resultados numéricos: `wd_watchdog_resultados.txt` y los `*_resultados.txt` de cada bloque.
- `schmitt_report.txt` corresponde a la esquina **ff**.
- Datos crudos de los barridos finales en `verification/pvt_final/`: oscilador, POR y schmitt (ngspice, 29/11) y wd_clkmon (VACASK, 03/12; ngspice, esquemático y extraído, 27/12). Los scripts tienen rutas del entorno donde se corrieron: ajustar `MOD`, `STD` y `PDK`.

## 6.3 Gráficos por celda

**Formato único** (27/12) para todo gráfico nuevo: el de la sección Results de la presentación, en `scripts/plot/wd_style.py`. Times, marco completo, marcas hacia adentro, sin grilla ni título, textos en inglés; esquemático en rojo con rombos y PEX en azul rayado con cuadrados huecos; salida PDF vectorial. Los anteriores al 27/12 conservan su formato.

`graphs/<celda>/<tt|ss>/` superpone 9 condiciones (T × VDD, R y C típicos). Color = temperatura: azul −40, verde 27, naranja 85 °C. Trazo = VDD: rayado 1,08, continuo 1,2, punteado 1,32 V.

| Celda | Gráficos | Resultado (tt y ss, 18/18) |
|---|---|---|
| bias | arranque, corrientes de arranque, corriente frente a VDD y T | Se establece en < 1 µs ante un escalón de 100 ns. Fuente referida a resistencia: ≈ 120 %/V y ≈ 2300 ppm/°C |
| schmitt | histéresis, transitorio y corriente, conmutación, corriente DC | Histéresis 208–310 mV, salida de riel a riel |
| comp_sup, comp_inf | umbral, respuesta temporal (±20 mV), corrientes | Offset −2,5…−0,2 mV y −0,10…−0,05 mV |
| WDI_INPUT | detección, consumo y flancos | 3 EDGE de 1·T para 3 pulsos; latencia 1,00–2,00·T |

Se regeneran con `verification/testbenches/pvt_tt_ss/` (ajustar `PDK`, `REPO` y `VAL` en `common.py`; correr primero `c_analog.py` y `c_inputs.py`, después `funcionamiento/n_bias.py`, `n_schmitt.py`, `n_comp.py` y `n_dig.py WDI_INPUT`). Los de oscilador y POR (`c_osc.py`, `c_por.py`, `n_osc.py`, `n_por.py`) siguen disponibles; sus gráficos del 06/11 se quitaron porque eran de circuitos reemplazados. En las celdas digitales, una fuente auxiliar `VBK` con puntos cada 25 ps alrededor de los flancos evita que los flip-flops capturen en el flanco de bajada. Los flancos de CLK del oscilador se miden en un banco aparte: el paso de 0,1 µs no los resuelve.

# 7. Layout

| Fase | Contenido | Estado |
|---|---|---|
| F0 | Resistores plegables sin cambiar R | Hecho, confirmado en DRC y LVS |
| F1 | Celdas fundamentales: schmitt, bias, comparadores | Hecho |
| F2 | Floorplan del top: áreas, pines según los pads, alimentación, separación analógico/digital | Pendiente |
| F3 | Bloques con DRC, LVS y PEX | Analógicos cerrados; en digital faltan wd_control y wd_digital |
| F4 | Integración del top y verificación post-layout | Pendiente |

## 7.1 schmitt — cerrado (29/11)

![schmitt.gds](figuras/layout_schmitt.svg)

| Característica | Valor |
|---|---|
| Contorno | 4,80 × 3,78 µm (10 pistas × 0,48 µm), formato de celda estándar |
| Metales | Solo Metal1, cables de 0,16 µm |
| Rieles | VDD y VSS de 0,44 µm |
| Archivos | `schmitt.gds`, `schematic/schmitt_lvs.spice`, `verification/pex/schmitt/` |

Abajo, M9 y la pila M7–M6 con difusión N_MID compartida; arriba, la pila M5–M4 con P_MID compartida y M8. IN entra por el contacto a poly común.

| 18 condiciones (tt, ss) | Esquemático | PEX | Diferencia |
|---|---|---|---|
| VT+ / VT− | 0,660–0,824 / 0,414–0,557 V | igual | 0 |
| t_pHL (10 fF) | 76,3–138,5 ps | 82,4–151,1 ps | +8,0…+9,2 % |
| t_pLH (10 fF) | 103,7–194,4 ps | 112,9–213,4 ps | +8,9…+9,8 % |
| t_f / t_r | 77,3–153,4 / 131,2–251,5 ps | 85,2–169,1 / 144,3–276,8 ps | ≈ +10 % |
| Energía por ciclo | 23,1–36,5 fJ | 25,2–39,7 fJ | ≈ +9 % |

La capacidad parásita total es de 3,09 fF (OUT 1,51 fF frente a 10 fF de carga). No interviene en DC, por eso los umbrales no cambian.

![schmitt: esquemático frente a PEX](../graphs/schmitt/pex/schmitt_pex_vs_sch.png)

## 7.2 bias — cerrado (29/11)

![bias.gds](figuras/layout_bias.png)

56,9 × 46,1 µm (2621 µm²). R1 en 8 tramos de 29,625 µm más 2 dummies; M2 en su NWell con anillo ntap; M1/M3 con fuente común y dummies de poly; todo dentro de un anillo ptap. Pines VDD, VBP y VBN en M2 a la derecha; VSS en el anillo.

| Red | Ruteo |
|---|---|
| VSS | Anillo ptap en M1; fuentes, dummies y placa inferior de C1 con tramos cortos |
| VDD | Anillo ntap en M1; fuente de M2 y extremo de R1; placa superior de C2 por pila |
| VBN | Barra de poly entre M1 y M3 con contacto centrado; M2 hasta C1 por el canal de 3,2 µm |
| VBP | Tronco M2 dentro del anillo ntap, fuera del canal de M2, hasta la placa inferior de C2 |
| R1 | Serpentina en M1 con enlaces de 1,2 µm |

Criterios: M1 y M2 de ancho mínimo (0,20 µm), nada sobre los canales ni sobre R1, y VBN y VBP nunca en paralelo.

| 9 condiciones (tt) | Esquemático | PEX | Diferencia |
|---|---|---|---|
| VBN | 301,7–345,1 mV | 301,5–345,0 mV | −0,27…−0,16 mV |
| VDD − VBP | 495,9–531,0 mV | 495,6–530,7 mV | −0,33…−0,21 mV |
| I_DD | 1,929–3,438 µA | 1,924–3,428 µA | −0,29…−0,27 % |
| Establecimiento (1 %) | 9,60–9,80 µs | 9,60–9,80 µs | ≤ +0,05 µs |

I_DD baja 0,28 % porque los contactos de los 8 tramos suben R1 ≈ 0,3 %, como estaba previsto. Parásitos: VBN 16,2 fF, VBP 15,5 fF (≈ 1,5 % de los MIM); acople VBN–VBP 0,41 fF.

![bias: esquemático frente a PEX](../graphs/bias/pex/bias_pex_vs_sch.png)

## 7.3 comp_sup y comp_inf — cerrados (30/11)

![comp_sup.gds](figuras/layout_comp_sup.png)

![comp_inf.gds](figuras/layout_comp_inf.png)

| Criterio | comp_sup (27,0 × 21,0 µm, 569 µm²) | comp_inf (25,7 × 22,9 µm, 589 µm²) |
|---|---|---|
| Par de entrada | NMOS 20/2: 8 dedos en una difusión, A A B B B B A A, dummies L = 2 µm | PMOS 20/1: igual, dummies L = 1 µm a VDD |
| Carga y 2.ª etapa | pmos 2/4: `XM1a XM2 │ XM3 XM1b` | nmos 1/8: `XM9 │ XM10` y `XM3a │ XM3b` |
| Copias del bias | XM6/XM7 2/4 sin partir, con dummies | XM1/XM2 4/4 sin partir |
| Pozo y guardas | NWell rectangular con anillo ntap, Activ a ≥ 2 µm del borde; anillo ptap general | igual |
| Pines | VP, VN, VBN a la izquierda; OUT y VDD a la derecha (M2) | VBP, VDD, VP, VN a la izquierda; OUT a la derecha (M2) |

**Ruteo** (solo M1 y M2, 0,20 µm)

| Red | comp_sup | comp_inf |
|---|---|---|
| VP / VN | Barras de poly: VP abajo en los dedos 0-1 y 6-7, VN arriba en 2-5 | igual |
| Fuente común | Bus M1 bajo el par, al drenador de XM6 | Bus M1 bajo el par, al drenador de XM1 |
| Drenadores del par | Suben en M2 cruzando el anillo ntap y se unen en M1 | Suben en M2 y llegan en M1 a XM9 / XM10 |
| Compuertas de carga | Barra XM2+XM3 con contacto en el eje; XM1a y XM1b por M2 | Barra sobre XM9/XM10; barra bajo XM3a/XM3b |
| Entrada del schmitt | M2 por la derecha | Tronco M2 entre el NWell y el schmitt |
| VBN / VBP | Barra de poly, contacto centrado, M2 al pin | igual |

**PEX** en tres casos: peor (ss, R wcs, −40 °C, 1,08 V), típico y mejor (ff, R bcs, 85 °C, 1,32 V).

| Métrica | comp_sup: esq. → PEX | Diferencia | comp_inf: esq. → PEX | Diferencia |
|---|---|---|---|---|
| Umbral DC | −0,23…−0,08 → 0,02…0,32 mV | +0,10…+0,55 mV | −0,07…−0,03 → −0,03…0,02 mV | 0…+0,10 mV |
| Error de subida (5,5 mV/µs) | 0,54…2,21 → 1,31…2,59 mV | +0,38…+0,77 mV | 2,14…2,81 → 2,34…3,26 mV | +0,20…+0,45 mV |
| Error de bajada | −2,29…−1,48 → −2,43…−1,09 mV | −0,14…+0,39 mV | −5,71…−3,62 → −5,88…−3,79 mV | ≈ −0,17 mV |
| t_pLH (±20 mV, 10 fF) | 59…117 → 71…135 ns | +15,8…+19,2 % | 93…118 → 104…141 ns | +11,9…+19,7 % |
| t_pHL | 84…142 → 95…169 ns | +12,9…+19,0 % | 161…306 → 174…326 ns | +6,6…+8,5 % |
| Consumo sin bias | 1,61…4,78 µA | < 0,06 % | 0,76…2,44 µA | < 0,03 % |

El retardo sube por los ≈ 8–10 fF de los nodos internos. El corrimiento de umbral de comp_sup no viene de capacidades; la hipótesis, sin verificar, es que XM1 partido en 2 × 2/4 cambia V_T por canal angosto. Su efecto en el período es ≈ 0,14 %.

![Comparadores: esquemático frente a PEX](../graphs/comparator/pex/comp_pex_vs_sch.png)

## 7.4 wd_oscillater — cerrado (30/11; revisado el 29/12)

![wd_oscillater.gds](figuras/layout_oscilador.webp)

229,3 × 135,9 µm (31 169 µm²); el tamaño lo fija C_T. Columna 1: C5, divisor y bias. Columna 2: C1, C3, comparadores y fila lógica. Columna 3: C_T con R_T debajo. Bias, comparadores y schmitt entran como librerías `WD_*`.

| Elemento | Cómo quedó |
|---|---|
| Divisor | 32 tiras rhigh 1 × 45 µm a paso 1,82 µm: `D (A B C C B A)×5 D`, dummies a VSS, enlaces en M3 dentro del anillo |
| C_T y R_T | 4 cmim 64×64 en 2 × 2; puentes y tomas en TM1; placa inferior a VSS. R_T girado debajo, con los terminales a la izquierda |
| Fila lógica | nor2 · fill_1 · nor2 · fill_1 · buf_1 · buf_4 · antennanp (12,0 µm). Cada fill_1 libera la columna M2 de B |
| Canales | Izquierdo: VDD, VH, VL, VBN, VBP, VC. Derecho: SET, RST, VDD, VC |
| Alimentación | VDD en estrella desde el pin, con rama propia para la lógica; banda VSS de 1 µm; troncos ≈ 4 Ω |

| Red | Recorrido |
|---|---|
| R1–R3 | Uniones en M3 dentro del anillo; extremos abajo: VDD (tramo 1), VL (2–3), VH (29–30), VSS (28) |
| VH / VL | M3 a VN de comp_sup y VP de comp_inf; M2 a C1 y C3 |
| VBN, VBP | M3 desde el bias, troncos M2 y M3 a los comparadores |
| VC | R_T y placas de C_T → tronco M2 derecho → M3 a los comparadores; X8 por M2/M3 |
| DRIVE | M3 desde buf_1 al terminal inferior de R_T, bajo el Metal5 de C_T |
| VSS | Banda M1 inferior; placas de los MIM por pilas M1→M5 dobles; pin junto a la lógica |
| CLK | M2 desde buf_4 al pin inferior. VDD, VSS y CLK en el borde inferior |

| Métrica (esq. → PEX) | Peor (ss) | Típico (tt) | Mejor (ff) | Criterio |
|---|---|---|---|---|
| Período, una corrida | 120,72 → 121,69 µs (+0,80 %) | 97,89 → 98,66 µs (+0,78 %) | 78,03 → 78,81 µs (+1,01 %) | — |
| **ΔT, promedio** | **+0,73 ± 0,02 %** | **+0,75 ± 0,02 %** | **+0,90 ± 0,04 %** | ≤ 1 % |
| ΔT, VACASK | +0,71 % | +0,75 % | +0,84 % | ≤ 1 % |
| Duty | 49,94 → 49,88 % | 49,77 → 49,80 % | 49,71 → 49,81 % | 45–55 % |
| Arranque | 98,7 → 99,5 µs | 80,7 → 81,1 µs | 65,5 → 65,8 µs | ≤ 150 µs |
| Sobrepaso sobre VH / bajo VL | 2,1/−2,4 → 2,5/−3,1 mV | 1,4/−3,0 → 2,1/−3,4 mV | 1,0/−2,8 → 2,2/−3,3 mV | ≤ 20 mV |
| I_DD | 4,302 → 4,296 µA | 7,619 → 7,607 µA | 12,82 → 12,77 µA | ≤ 2 % |
| Pulsos SET / RST (PEX) | 466 / 583 ns | 394 / 343 ns | 366 / 247 ns | ≥ 20 ns |

VH y VL cambian < 0,02 mV. Una corrida repite T con un desvío de ≈ 0,05 µs, así que el criterio se evalúa con el promedio de `dispersion_T.py` (3 a 8 corridas válidas por caso). Cerca de la mitad de ΔT sale de los 111 fF agregados a VC (0,45 % de C_T); el resto, del mayor retardo de los comparadores.

**Metal5 de los MIM (M5.f).** Las placas de C1/C3 y de C5 quedaban a 0,32 µm con 21,2 µm enfrentados, y la regla pide 0,60 µm. La DRC oficial no lo ve (§9.8). Las dos son VSS y están unidas con Metal5 en (65,62; 103,00)–(86,82; 103,90) µm. El período no cambia: con el layout anterior ΔT da +0,74 % en tt y +0,90 % en ff.

**Rebotes de CLK en simulación.** Con el `chgtol` de fábrica (1e-14 C) ngspice puede invertir el latch solo: CLK cambia sin SET ni RST y aparecen flancos falsos, también en el esquemático. No es del circuito: con paso de 15 ns la corrida PEX de ss da los flancos exactos. El banco usa `chgtol` 1e-16 a 1e-15 y descarta esas corridas (§9.5).

**Control con VACASK (29/12).** Mismos netlists, casos y mediciones; los modelos coinciden con los de ngspice (14 dispositivos en DC y a 1 kHz, tres esquinas, diferencia ≤ 0,012 %). De 72 corridas terminan 60, todas con los flancos exactos y T repetible dentro de 0,004 µs. Confirma dos cosas:

- Los rebotes son de ngspice. Ahí CHG conmuta antes que SET o RST en 179 de 229 flancos; en VACASK, en ninguno de 345.
- Por ese adelanto, ngspice da T entre 0,15 y 0,22 % corto en esquemático y extraído. Período en VACASK: 120,89 → 121,74 µs (ss), 98,04 → 98,78 µs (tt) y 78,24 → 78,90 µs (ff). ΔT no cambia. El peor caso apilado de §4.1 pasa de ≈ +26,6 a ≈ +26,8 % *(calc.)*.

![Oscilador: esquemático frente a PEX](../graphs/wd_oscillater/pex/osc_pex_vs_sch.png)

## 7.5 wd_clkmon — cerrado (27/12)

![wd_clkmon.gds ruteado](figuras/layout_clkmon.png)

37,44 × 30,50 µm (1142 µm²), generado por `verification/layout/wd_clkmon_place.py`. El arreglo manual de Diego bajó el área un 30 % frente a la propuesta automática en filas (1625 µm²).

| Zona | Contenido | Criterio |
|---|---|---|
| Abajo | CA y CB con RB debajo, rotada 180° | La placa M5 a VSS blinda RB |
| Arriba izquierda | MP1[9:0] y MP2[9:0] a paso 0,92 µm, NWell común, anillo ntap y pSD continuo | [0] abajo (salida), [9] arriba (VDD): A y B salen juntas al centro |
| Arriba centro | xsb (rot. 270) y MP0 con su NWell | MP0 cerca de la lógica y de RB |
| Arriba derecha | xsa, xi2, xn, xi1 (rot. 90), espalda con espalda con xsb | Riel VDD compartido |
| Derecha | MN1 abajo, MN2 arriba | ThickGateOx separado de los lv |
| Contorno | Anillo ptap a 0,6 µm y prBoundary | Taps de sustrato |

**Ruteo** (solo M1–M3; por encima, las pilas a las placas de los MIM)

| Red | Recorrido |
|---|---|
| Serpentinas | M1 de 0,20 µm. Exteriores: [0]-[1] … [8]-[9]; interiores: [1]-[2] … [7]-[8] |
| G | Espina de poly de 0,30 µm por columna, contacto doble sobre [9]; M3 y = 28,62; M2 x = 26,0 a MP0; M3 y = 18,3 y M2 al terminal derecho de RB |
| A | M3 y = 19,00 hasta MN1; pila M3→TM1 en x = 12,0 a CA; M2 x = 33,47 a xsa.IN |
| B | M3 y = 19,53; pila en x = 20,7 a CB; M2 x = 27,93 a xsb.IN; M3 y = 28,055 a MN2.D |
| SA / SB | M3 → M2 (x = 32,20 / 30,45) → M3 → xn.A / xn.B |
| CLKN / CLKP | CLKN: M2 x = 33,55, M3 a xi2.A y a MN2. CLKP: M3 y = 25,045, M2 x = 35,37 a MN1 |
| Placas inferiores | Pilas M1→M5 dobles en x = 1,2 y 35,66 (y = 3, 9, 15) al anillo ptap |
| VDD | Bus M3 de 0,50 µm (y = 29,25–29,75) del anillo ntap al riel de la lógica; MP0 con dos tiras M1 |
| VSS | Rieles de las dos filas y fuentes de MN1/MN2 al anillo |
| Pines | Borde superior: VDD (x = 29,5), CLK_LOST (31,6) y CLK (32,8) en M2; VSS (35,7) en M1 |

**Problemas y soluciones** (la primera DRC oficial sobre el GDS final, el 27/12, dio 9 errores)

| Problema | Cómo se detectó | Solución |
|---|---|---|
| 8 pads de M2 con menos del área mínima, en los pasos M1–M3 (SA, SB, A, B, G, CLKP) | DRC oficial: M2.d | Pads de 0,30 × 0,50 µm |
| Muesca entre los NWell de MP0, xsb y xsa | DRC oficial: NW.d | Unirlos en un solo pozo, todos a VDD |
| El script no reproducía el GDS: tres retoques a mano sin pasar | XOR entre la salida del script y el GDS | Pasar los retoques a `wd_clkmon_place.py` (XOR 0) antes de corregir |
| El PEX dejaba A y B sin capacidad a VSS | Comparación red por red con el `.ext` de magic | Cambio en la extracción (§9.5) |

| Verificación (27/12) | Resultado |
|---|---|
| DRC oficial con antena, GDS final | 0 errores (densidad sin revisar) |
| LVS oficial, puertos estrictos | En match, contra el netlist re-exportado del `.sch` |
| `check_placement.py` | TOTAL 0 |
| PVT del extraído, 94 casos (ngspice) | 94/94: detección 221–1984 µs, V_A y V_B con reloj de 21–229 mV, 202–725 nA |

| PEX (ngspice, 27/12) | Lento (ss, wcs, −40 °C, 1,08 V) | Típico | Rápido (ff, bcs, 85 °C, 1,32 V) |
|---|---|---|---|
| Detección, CLK en 0 | 1945,0 → 1981,7 µs (+1,9 %) | 601,4 → 614,0 µs (+2,1 %) | 215,9 → 221,2 µs (+2,4 %) |
| Detección, CLK en 1 | 1945,4 → 1984,2 µs (+2,0 %) | 601,3 → 614,7 µs (+2,2 %) | 216,0 → 221,4 µs (+2,5 %) |
| Máximo de V_A / V_B con reloj | 21,8 / 21,9 → 21,2 / 21,0 mV | 78,0 / 78,1 → 76,1 / 75,6 mV | 235,7 / 235,7 → 229,4 / 228,6 mV |
| I_DD | 202,0 nA, igual | 376,0 nA, igual | 730,0 → 724,8 nA |

La detección sube por la C parásita de A y B y queda dentro de 185–2500 µs. El PEX anterior (VACASK, 04/12) daba +2,6…+3,5 % con el doble de acople entre A y B (3,9 fF en lugar de 2,0): la diferencia viene de la extracción y los dos cumplen.

![wd_clkmon: tiempo de detección por esquina](../graphs/wd_clkmon/pex/clkmon_det.png)

![wd_clkmon: detección con CLK detenido en 0](../graphs/wd_clkmon/pex/clkmon_wave.png)

## 7.6 one_bit — cerrado (27/12)

`design/blocks/counter_bit/layout/one_bit.gds`: 5 celdas `sg13g2_stdcell` en una fila de 24,0 × 3,78 µm, en el orden `x5 (espejada) · x3 · x4 · x2 · x1`. Solo quedan etiquetas en los puertos (M1, 8/25 con pin 8/2).

| Inst. | Celda | Conexiones |
|---|---|---|
| x1 | dfrbp_1 | D = D, CLK, RESET_B = POR_B, Q, Q_N |
| x2 | and2_1 | X = D, A = INC, B = NCLR |
| x3 | xor2_1 | X = INC, A = Q, B = CI |
| x4 | inv_1 | Y = NCLR, A = CLR |
| x5 | and2_1 | X = CO, A = CI, B = Q |

**Ruteo** (`verification/layout/one_bit_build.py`): M2 vertical desde los pines y M3 horizontal; D es un puente de M1 y NCLR un tramo corto de M2.

| Pista M3 (y, µm) | 0,42 | 0,84 | 1,26 | 1,68 | 2,10 | 3,36 |
|---|---|---|---|---|---|---|
| Red | INC | CI y CO | CLR | Q | POR_B | CLK |

**Decisiones de floorplan y ruteo**

| Decisión | Motivo |
|---|---|
| Una fila de celdas pegadas, sin celdas de tap | Los rieles VDD y VSS se unen solos y los taps ya vienen bajo los rieles (medido en el GDS) |
| Orden `x5 · x3 · x4 · x2 · x1` en lugar del primer floorplan `x3 · x2 · x4 · x5 · x1` | Distancia horizontal de las redes internas de 36,6 a 29,1 µm (D 4,6 → 0,7; CI 5,9 → 2,7) y CO sobre el borde. Con CLK de ≈ 100 µs no cambia nada eléctrico |
| M2 vertical y M3 horizontal; M1 queda para las celdas | Capas ortogonales (§9.6). Excepciones: puente de M1 en D (celdas contiguas) y tramo de M2 en NCLR |
| Pistas M3 cada 0,42 µm, entre y = 0,42 y 3,36 | 0,20 µm de pista y 0,22 µm de separación, dentro de la fila: se pueden apilar filas volteadas. Quedan dos libres (2,52 y 2,94) para que CLK no tenga vecinas |
| Baldosa apilable: CLK, POR_B y CLR de borde a borde; CO a la altura de CI | counter17 repite el bit 17 veces y se conecta al pegar los bloques |
| Etiquetas solo en los puertos | Las guías en 63/0 del floorplan se borraron al rutear; una red interna etiquetada en M1 la toma el LVS como puerto |
| Sin DigiBnd (16/0) | El DRC da limpio sin ella. El manual de IHP la pide sobre la lógica de su librería: se puede agregar como un solo rectángulo sobre la macro digital terminada |

**Problemas y soluciones**

| Problema | Cómo se detectó | Solución |
|---|---|---|
| x2 fuera de la grilla de 5 nm (x = −6,241; y = 0,002) | `check_placement.py`: 5 errores | x2 en (−6,24; 0): TOTAL 0 |
| Tramo de CO al borde con menos del área mínima de M3 | DRC oficial: M3.d | Alargarlo a 0,72 µm |
| LVS en mismatch con la conectividad correcta | El netlist extraído coincidía red por red | Usar el netlist exportado en modo LVS (`one_bit_lvs.spice`): el de simulación escribe los MOS como `XM` |
| CLK acoplaba 2,4 fF a Q (rebote de ≈ 50 mV) | Formas de onda del PEX; DRC y LVS no lo ven | CLK en una pista sin vecinas. La primera solución, poner POR_B entre Q y CLK, trasladaba el problema a POR_B (§7.9) |
| Q cruza casi todo el bloque (≈ 22 µm) | Floorplan | Se acepta: el flip-flop queda en un extremo; va entera por M3 |

**Verificación:** DRC oficial con antena 0 errores (densidad sin revisar), también armada en counter17; LVS oficial en match contra `one_bit_lvs.spice`; `check_placement.py` TOTAL 0.

**Esquemático frente a PEX** (magic, R y C). Secuencia de 102 ns con cuenta, retención, borrado síncrono y reset asíncrono; 10 fF en Q, Q_N y CO; mos tt, ss y ff × −40, 27 y 85 °C × 1,08, 1,2 y 1,32 V. Función correcta en las 54 corridas.

| Métrica (tt, 27 °C, 1,2 V) | Esquemático | PEX | Δ en las 27 condiciones |
|---|---|---|---|
| CLK→Q, subida | 226 ps | 264 ps | +16…+18 % |
| CLK→Q, bajada | 201 ps | 242 ps | +19…+22 % |
| CI→CO, subida | 98 ps | 105 ps | +7 % |
| CI→CO, bajada | 84 ps | 89 ps | +6…+7 % |
| POR_B→Q | 277 ps | 317 ps | +14…+15 % |
| Energía por ciclo | 97 fJ | 117 fJ | +20…+21 % |

El peor CLK→Q es 418 ps y el peor CI→CO 162 ps (ss, 1,08 V): el acarreo de 17 bits suma pocos ns frente a un reloj de 97,656 µs *(calc.)*.

![one_bit: esquemático frente a PEX](../graphs/one_bit/pex/one_bit_func.png)

![one_bit: retardo CLK→Q por esquina](../graphs/one_bit/pex/one_bit_tclkq.png)

El resto (CLK→Q y CI→CO en el tiempo, retardo CI→CO y energía por esquina) está en `graphs/one_bit/pex/`.

**Para volver a rutear:** borrar las formas del top en 8/0, 19/0, 10/0, 29/0 y 30/0 (quedan la ubicación y las etiquetas) y correr `one_bit_build.py`, que no hace nada si hay algo en esas capas. Después hay que rehacer counter17 (§7.9), que contiene una copia. `one_bit_devices.py` pisa la ubicación: no volver a correrlo.

## 7.7 wd_por — cerrado y validado (01/01)

`design/blocks/por/layout/wd_por.gds`, generado entero por `verification/layout/wd_por_build.py` (pisa el GDS: no volver a correrlo después de editarlo a mano). Mide 67,9 × 65,4 µm (4437 µm²) y lo fija C1: **todo va debajo de su placa inferior** (Metal5 a VSS, que blinda), salvo la bajada de DELAY.

![wd_por: ubicación y ruteo; a la derecha, el detalle de la lógica](figuras/layout_wd_por.png)

**Cambios frente al floorplan del 31/12**

| Cambio | Motivo |
|---|---|
| R4 de 27 × 25 a 30 × 22,5 µm (mismo largo total) | Libera alto: el canal entre las dos filas pasa de 0,96 a 3,5 µm. Con cantidad par, R4 empieza y termina arriba, en el canal |
| R1 y R2 en dos grupos contiguos, sin intercalar | Intercaladas, los puentes de R1 cruzaban en M1 sobre el cuerpo de R2. A cambio se pierde la compensación de gradientes: 0,1 % entre grupos mueve el umbral ≈ 0,3 mV *(calc.)* |
| x1 espejado y con IN a la altura del extremo de R4 | X es una recta de 7,5 µm con una sola bajada a M1 |
| R3 encima de la lógica, con R3.2 alineado con la entrada de x2 | DELAY y VOKB son rectas de M2 |
| Una barra ptap a la derecha de cada fila, espejo del anillo de la izquierda | Todos los dummies quedan a VSS por los dos extremos, en M1 horizontal y sin metal encima, y las dos puntas de cada fila ven lo mismo |

**Ruteo** (M1 horizontal, M2 vertical, M3 horizontal)

| Red | Recorrido |
|---|---|
| VDD | Una recta de M3 de 0,50 µm del pin a la izquierda, sobre el riel de la lógica; baja a R1.1 y R4.1 por una columna de M2 |
| VSS | Anillo y barras ptap en M1; 12 pilas M1→M5 de 4 vías a la placa de C1; el riel de la lógica y la fuente de M1 llegan rectos al anillo y el pin sale al lado |
| VD | Unión R1.10–R2.1 → M3 por el canal → compuerta de M1, con contactos y vías dobles |
| X | R4.30 → M3 → IN de x1; una columna de M2 a M1 |
| VOK / VOKB | M3 entre x1, x3 y x2 / columna de M2 a R3.1 |
| DELAY | R3.2 → M2 → x2 y M3; M3 hasta fuera de la placa, pila a TM1 y puente de TM2, con dos TopVia2 por lado, a la placa superior de C1 |
| Pines | VDD, POR_RAW_N y VSS en M3, borde derecho |

- **Antena en C1**: unida en TopMetal1, la placa superior (3969 µm²) daba 20 684 veces el área de compuerta de x2, contra un máximo de 20 000 aun con difusión conectada (Ant.e). Se une recién en TopMetal2: mientras se graba la placa, la compuerta no está conectada. No cambia el esquemático y agrega ≈ 0,85 µm de ancho.
- **Ortogonalidad**: todos los tramos respetan la dirección de su capa; las únicas excepciones son el anillo, las barras ptap y los pads de vías. Ningún metal del ruteo (M1–M4) pasa sobre el cuerpo de un resistor activo, y M1 y M2 no tocan compuertas activas.
- **Vías**: de a pares en todas las redes, con el mismo encierro (0,055 µm) en todas las capas. Las pistas de señal miden 0,30 µm, igual que el pad, así que no quedan escalones; sobre los cabezales de resistor el Metal1 es de 0,26 µm, como el del PCell.
- **R3 no lleva dummies**: fija solo el retardo, que no es crítico.

**Ancho de pistas** (límites y resistencias del LEF del PDK: M1 1 mA/µm, M2–M5 2 mA/µm, 0,4 mA por vía; corriente pico en ff con rampas de 1 µs)

| Red | Ancho | Largo en M3 | R de pista | Corriente pico | Límite de la pista |
|---|---|---|---|---|---|
| VDD | M3 0,50, M2 0,71 µm | 65,4 µm | 14 Ω | 84 µA (caída 1,2 mV) | 1 mA |
| VSS | M3 1,0 µm, anillo M1 0,30, riel 0,44 µm | 2,9 µm | < 1 Ω en el pin | 84 µA | 300 µA por lado del anillo |
| DELAY | 0,30 µm | 11,2 µm | 6 Ω | 8 µA | 600 µA |
| POR_RAW_N | 0,30 µm | 10,5 µm | 4 Ω | según la carga del top | 600 µA |
| VD, X, VOK, VOKB | 0,30 µm | 32, 7,5, 5,5 y 0 µm | ≤ 15 Ω | VD y X < 2 µA, VOKB ≤ 8 µA; VOK, menos que el pico total de VDD | 600 µA |

Subir las señales de 0,20 a 0,30 µm agregó 0,1–0,6 fF por red. No conviene ensancharlas más: la corriente no lo pide y solo sumaría capacidad.
- **En el top**: TM1 y TM2 asoman por la derecha entre y = 26,8 y 32,7 µm. Dejar 1,64 µm a otro TM1 y 2,0 µm a otro TM2.

**Verificación** (herramientas oficiales, 01/01): DRC 0 errores con antena y sin densidad; LVS match contra `wd_por_lvs.spice`, recién exportado del `.sch`.

**PEX frente a esquemático** (magic + VACASK, `verification/pex/wd_por`). Lento: ss, −40 °C, 1,08 V, R y C wcs. Típico: tt, 27 °C, 1,2 V. Rápido: ff, 85 °C, 1,32 V, R y C bcs.

| Métrica | Lento, sch → PEX | Típico, sch → PEX | Rápido, sch → PEX |
|---|---|---|---|
| Umbral de subida (V) | 0,822 → 0,822 | 0,732 → 0,731 | 0,676 → 0,673 |
| Umbral de bajada (V) | 0,703 → 0,699 | 0,610 → 0,609 | 0,518 → 0,516 |
| Retardo de liberación (µs) | 1,344 → 1,351 | 0,886 → 0,894 | 0,628 → 0,638 |
| Retardo tras un corte de 10 µs (µs) | 0,748 → 0,708 | 0,738 → 0,742 | 0,607 → 0,617 |
| Aserción, 80 mV bajo el umbral (µs) | 0,617 → 0,710 | 0,280 → 0,310 | 0,116 → 0,102 |
| I_DD (µA) | 0,696 → 0,694 | 1,118 → 1,114 | 1,849 → 1,839 |

![Umbrales en las 45 esquinas](../graphs/wd_por/pex/por_vth_45.png)

![Rampa de 1 µs, corte de 10 µs y caída por debajo del umbral](../graphs/wd_por/pex/por_transient.png)

- **45 esquinas** (MOS × T × R): sube 0,490–1,014 V, baja 0,388–0,811 V, histéresis 82–203 mV; el PEX se aparta −3,9…+0,6 mV. El peor umbral de subida queda 66 mV por debajo de VDD mínima. El esquemático en VACASK repite los límites de umbral de ngspice (§4.6) dentro de 1 mV.
- **Origen**: con el extraído sin capacidades, casi toda la diferencia de umbrales, retardo e I_DD en típico y rápido sigue estando: viene de partir los resistores. Los parásitos pesan en el caso lento (histéresis +4,3 mV, aserción +94 ns).
- **Parásitos**: VD 6,3 fF, X 2,4 fF, DELAY 17 fF (0,3 % de C1). La placa agrega 8 fF repartidos entre todos los tramos. magic no extrajo R en las señales, y VDD y VSS se unieron como en los demás bloques (§9.5).
- **Una caída a 0,35 V en ss/−40 °C** puede no bajar POR_RAW_N mientras dura, en los dos netlists; el pulso sale al volver VDD.

El resto de los gráficos (histéresis, liberación, umbrales, retardo e I_DD por esquina) está en `graphs/wd_por/pex/`. El `.sch` tiene `tramos=10`, `11`, `2` y `30` en R1, R2, R3 y R4 para vincularlo en Penguin (§9.8). Para ver lo de abajo, ocultar Metal5, MIM, Vmim y TopMetal1.

## 7.8 Resistores para layout (decisión 0001)

Los resistores de la v1.0 eran barras de hasta 675 µm. Plegarlos cambia los parámetros que compara el LVS y, sin cuidado, cambia R.

| Resistor | Esquemático | Layout | ¿Cambia el .sch? |
|---|---|---|---|
| R_T (rppd, oscilador) | 1/104,70, b = 99 (antes 1/661, b = 15) | PCell ≈ 118 × 105 µm debajo de C_T | Sí: `l`, `b`; `l_lvs` y `ps_lvs` solo para LVS |
| R1–R3 (rhigh, divisor) | 1/450 | 3 × 10 unidades de 45 µm intercaladas, con dummies | No |
| R1 / R2 / R4 del POR | 0,5/320, /385, /675 | 10 × 32 / 11 × 35 / 30 × 22,5 µm con dummies | No |
| R3 del POR | 0,5/65 | 2 × 32,5 µm, para entrar debajo de C1 | No |
| R1 del bias | 0,5/237 | 8 × 29,625 µm | No |
| RB de wd_clkmon | 0,5/14,5, b = 47 | PCell bajo los MIM | Sí: `l_lvs` = 15,67 µm, `ps_lvs` = 0,18 µm |

`l` de R_T = (l_eff − 99·(2/1,85 + 0,18))/100 con l_eff = 16·661 + 15·1,2611 = 10 594,92 µm → 104,70 µm.

| Efecto | Resultado |
|---|---|
| R_T | 2738,32 → 2738,30 kΩ. Sin corregir `l`: +1,0 % |
| R partidos en unidades | +0,23 % divisor, +0,30 % R1/R2 POR (k −0,01 %), +0,33 % R4, +0,32 % bias |
| T en 45 esquinas | −0,20…+0,33 %, dentro del ruido numérico (±0,2–0,35 %) |
| Umbrales del POR | −2,9…0 mV |

Se reproduce con `verification/layout_prep/f0_resistores.py`, desde `design/top/schematic/simulation/`.

## 7.9 counter17 — cerrado (27/12)

`design/blocks/counter_bit/layout/counter17.gds`: 17 `one_bit` (x1–x17), la compuerta de T00 (x18, and2_1), la de T10 (x19, and3_2) y 7 celdas de relleno. Mide 48,00 × 34,02 µm (1633 µm², 96 % ocupado). Lo genera entero `verification/layout/counter17_build.py`.

![counter17: ubicación y ruteo del top (M2 rojo, M3 verde)](figuras/layout_counter17.png)

**Floorplan.** Con la misma área, lo que cambia es la forma y el cable que se agrega entre baldosas *(calc.)*:

| Columnas × filas | Tamaño (µm) | Relación | Cable agregado |
|---|---|---|---|
| 1 × 18 | 24 × 68 | 2,8 | 378 µm |
| **2 × 9 (elegido)** | **48 × 34** | **1,4** | **190 µm** |
| 3 × 6 | 72 × 23 | 3,2 | 145 µm |
| 6 × 3 | 144 × 11 | 12,7 | 348 µm |

**Pines** (M2, texto 10/25 y pin 10/2): abajo VDD y VSS (dos de cada uno), CLK, CLR, POR_B y HI; arriba Q10_N, T00, T01 y T10, hacia donde iría wd_control.

**Decisiones de floorplan y ruteo**

| Decisión | Motivo |
|---|---|
| 2 columnas × 9 filas | Casi cuadrado, fácil de ubicar en el top. 3 × 6 ahorra 45 µm de cable pero queda alargado |
| Serpentina: filas pares normales, impares giradas 180° | El acarreo sigue siempre al vecino y cambia de fila con un tramo de M2 de 1,7 o 5,9 µm. Las filas comparten los rieles VDD y VSS |
| Compuertas de T00 y T10 en el hueco de la fila 8 | Quedan junto a los bits 11 a 16 que usan; el resto se completa con relleno para dar continuidad a pozos y rieles |
| CLK, CLR y POR_B: una columna de M2 cada una | Una vía por fila hacia las pistas pasantes de `one_bit`: cada pista alimenta los dos bits de la fila |
| CLK a 16 µm de CLR y POR_B, y en una pista M3 sin vecinas | POR_B es un reset asíncrono: el ruido de CLK sobre esa red puede borrar la cuenta |
| Alimentación: 2 columnas de M2 de 1 µm por red, con 2 vías por riel | Rieles unidos cada 24 µm. Sobra para el consumo, y da redundancia si falla una vía |
| Tomas por las pistas M3 libres de `one_bit` | No hace falta subir a M4, que queda libre para el top |
| Pines en M2, no en M1 | Es la capa que llega a los bordes y la que usan los demás bloques cerrados |
| Sin DigiBnd (16/0) | Igual que en `one_bit` (§7.6): se agrega sobre la macro terminada |

**Problemas y soluciones**

| Problema | Cómo se detectó | Solución |
|---|---|---|
| CLK bajaba POR_B unos 190 mV en cada flanco (47 fF entre las dos) | Suma de acoples del PEX y simulación con los drivers reales. Con fuentes ideales no se ve; DRC y LVS tampoco | Mover la pista M3 de CLK en `one_bit` (y = 2,52 → 3,36) y separar las columnas de M2: 9 fF y ≈ 60 mV |
| El PEX no convergía («singular matrix») | ngspice; el nodo era el poly de una celda de relleno | 7 nodos sin camino de continua, uno por relleno: 1 GΩ a VSS solo en la copia que se simula |
| Cada corrida del PEX tardaba más de 100 s | Tiempo por corrida | Quitar los ≈ 2800 capacitores de valor 0 que escribe magic y usar el solver KLU: ≈ 45 s |
| Llegar a T00 o T10 contando son 10 240 o 102 400 ciclos | Estimación del tiempo de simulación | Precargar la cuenta con `.ic` en el latch esclavo de cada flip-flop y simular los 3 ciclos de interés |
| Muesca de M2 entre el acarreo y la salida CO vecina | Chequeo de separación previo a la DRC | Unir las dos formas, que son la misma red |

**Verificación:** DRC oficial con antena 0 errores (densidad sin revisar); LVS oficial en match contra `counter17_lvs.spice`; conectividad: 164 terminales y 59 redes sin diferencias; `check_placement.py` TOTAL 0.

**Esquemático frente a PEX** (magic). 78 corridas, todas con la función correcta: reset, 18 cuentas, borrado síncrono y reset asíncrono; disparo de T01, T00 y T10 en 1024, 10 240 y 102 400; y el acarreo más largo (65 534 → 65 535), en las 27 combinaciones de tt, ss y ff × −40, 27 y 85 °C × 1,08, 1,2 y 1,32 V. Las demás pruebas van en 3 esquinas: ss/−40 °C/1,08 V, tt/27 °C/1,2 V y ff/85 °C/1,32 V.

| Métrica | Esquemático (tt) | PEX (tt) | Δ entre condiciones | Peor caso PEX |
|---|---|---|---|---|
| CLK→Q0, subida | 206 ps | 245 ps | +18…+20 % | 388 ps |
| CLK→CI del bit 16 (acarreo completo) | 1,80 ns | 2,35 ns | +29…+32 % | 3,79 ns |
| CLK→Q16, subida | 213 ps | 256 ps | +19…+21 % | 406 ps |
| CLK→T01 | 227 ps | 272 ps | +20 % | 428 ps |
| CLK→T00 | 329 ps | 400 ps | +21…+23 % | 642 ps |
| CLK→T10 | 361 ps | 442 ps | +22…+23 % | 716 ps |
| POR_B→Q1 | 265 ps | 309 ps | +16…+17 % | 496 ps |
| Energía por ciclo de CLK | 0,45 pJ | 0,59 pJ | +26…+30 % | 0,75 pJ |

- **Margen de tiempo:** el acarreo completo tarda 3,8 ns en el peor caso, frente a un período de 97 656 ns.
- **Consumo dinámico** a 10,24 kHz: ≈ 6,0 nW *(calc.)*, despreciable. No incluye la fuga.
- **Ruido de CLK en POR_B con los drivers del top** (`ruido_clk_por.py`): 60 mV en tt/27 °C/1,2 V y 63 mV en ff/−40 °C/1,32 V.
- **Límite del extraído:** magic solo entregó resistencias en la red VSS, no en las señales. Con las del LEF (0,103 Ω/□ en M2 y M3, 20 Ω por vía) el camino más largo de CLK suma ≈ 90 Ω, unos 10 ps *(calc.)*.

![counter17: cuenta, borrado y reset](../graphs/counter17/pex/counter17_func.png)

![counter17: tomas T01, T00 y T10](../graphs/counter17/pex/counter17_taps.png)

![counter17: acarreo completo por esquina](../graphs/counter17/pex/counter17_tcarry.png)

El resto está en `graphs/counter17/pex/`.

**Para cambiarlo:** editar `counter17_build.py` y correrlo; si el GDS se editó a mano, se detiene en vez de pisarlo. Contiene una copia de `one_bit`: si cambia la baldosa, hay que rehacerlo.

## 7.10 WDI_INPUT — cerrado (27/12)

`design/blocks/wd_input/layout/WDI_INPUT.gds`: 4 celdas `sg13g2_stdcell` en una fila de 42,24 × 3,78 µm (160 µm²), en el orden `x1 · x2 · x4 (espejada) · x3`. Lo genera entero `verification/layout/wdi_input_build.py`.

![WDI_INPUT: ubicación y ruteo (M1 celeste, M2 rojo, M3 verde)](figuras/layout_wdi_input.png)

**Ruteo:** M2 vertical y M3 horizontal, con las pistas en las alturas de `one_bit`.

| Pista M3 (y, µm) | 0,84 | 1,68 | 2,10 | 3,36 |
|---|---|---|---|---|
| Red | HIST_N | META y SYNC (tramos separados) | POR_B | CLK |

**Pines:** VDD y VSS en los rieles de M1; CLK y POR_B en M3, de borde a borde; WDI_IN en M2 por arriba y WDI_EDGE en M2 por abajo.

**Decisiones de floorplan y ruteo**

| Decisión | Motivo |
|---|---|
| Orden `x1 · x2 · x4 · x3`, con x4 espejada | El de menor cableado de señal entre las 384 combinaciones de orden y espejado: 18,8 µm *(calc.)*. META queda en 0,9 µm y SYNC en 3,3 µm de separación horizontal |
| Una fila en vez de dos | 160 frente a 196 µm² y menos cable de señal; la de dos filas ahorra 16 µm entre CLK y POR_B, que no limitan nada |
| CLK sola arriba, a 1,26 µm de POR_B | POR_B es un reset asíncrono (§7.9). Quedan 1,0 fF entre las dos |
| Pistas de CLK y POR_B a la altura de las de `one_bit` | Se conectan directo si el bloque se pone al lado de wd_reset_sync o de counter17 |
| Sin DigiBnd (16/0) | Igual que en `one_bit` (§7.6): se agrega sobre la macro terminada |

**Problemas y soluciones**

| Problema | Cómo se detectó | Solución |
|---|---|---|
| Vía del pin D a ras del borde del metal en los tres flip-flops | DRC oficial: V1.c1 ×3 | Correrla 0,10 µm hacia el centro del pin |
| Con paso de simulación de 50 ps, los retardos daban hasta 3 % de más | Misma corrida con 10, 20 y 50 ps | Paso de 10 ps y solver KLU (mismo resultado, corrida más corta) |

**Verificación:** DRC oficial con antena 0 errores (densidad sin revisar); LVS oficial en match contra `WDI_INPUT_lvs.spice`; `check_placement.py` TOTAL 0; netlist re-exportado del `.sch` sin cambios.

**Esquemático frente a PEX** (magic). 108 corridas, todas correctas, con CLK de 10 ns y 10 fF en WDI_EDGE:

- **Función** (27 condiciones: tt, ss y ff × −40, 27 y 85 °C × 1,08, 1,2 y 1,32 V): pulso largo, pulso de un período, reset asíncrono con WDI_EDGE en alto y WDI en alto al salir del reset. META, SYNC, HIST y WDI_EDGE se comparan ciclo a ciclo contra un modelo de tres registros.
- **Fase** (3 esquinas × 9 posiciones): WDI_IN sube entre 200 ps antes y 100 ps después del flanco de CLK. Lo toma ese flanco o el siguiente, y siempre sale un solo pulso de un período.

| Métrica (tt, 27 °C, 1,2 V) | Esquemático | PEX | Δ en las 27 condiciones | Peor caso PEX |
|---|---|---|---|---|
| CLK→META, subida | 152 ps | 171 ps | +12…+13 % | 274 ps |
| CLK→WDI_EDGE, subida | 271 ps | 303 ps | +11…+13 % | 482 ps |
| CLK→WDI_EDGE, bajada | 240 ps | 274 ps | +13…+14 % | 440 ps |
| POR_B→WDI_EDGE, bajada | 310 ps | 355 ps | +14…+15 % | 562 ps |
| Energía por ciclo, WDI quieto | 86 fJ | 109 fJ | +24…+27 % | 137 fJ |

Con el flanco de WDI_IN justo en el límite (ss, 200 ps antes de CLK), META tarda 0,92 ns en resolverse. El segundo flip-flop la toma un período después, 97 656 ns en el chip.

![WDI_INPUT: secuencia de prueba](../graphs/WDI_INPUT/pex/wdi_input_func.png)

![WDI_INPUT: retardo CLK→WDI_EDGE por esquina](../graphs/WDI_INPUT/pex/wdi_input_tedge.png)

El resto está en `graphs/WDI_INPUT/pex/`. **Para cambiarlo:** editar `wdi_input_build.py` y correrlo; si el GDS se editó a mano, se detiene en vez de pisarlo.

## 7.11 wd_reset_sync — cerrado (27/12)

`design/blocks/por/layout/wd_reset_sync.gds`: 5 `one_bit` (x4–x8), 3 `dfrbp_1` (x1, x2, x10), and2_1, or2_1, tielo y 11 celdas de relleno. Mide 37,92 × 18,90 µm (717 µm², 89 % ocupado). Lo genera entero `verification/layout/wd_reset_sync_build.py`.

![wd_reset_sync: ubicación y ruteo (M2 rojo, M3 verde; en claro, el metal interno de one_bit)](figuras/layout_wd_reset_sync.png)

**Floorplan.** Las celdas suman 168,5 µm de fila:

| Filas × ancho | Área | Comentario |
|---|---|---|
| **5 × 37,92 µm (elegido)** | **717 µm²** | Una fila por bit, con un flip-flop o las compuertas al lado |
| 4 × 48 µm | 726 µm² | Mismo ancho que counter17, pero el acarreo va en serpentina |
| 8 × 24 µm | 726 µm² | Tres filas quedan casi vacías |
| 7 × 27,84 µm | 737 µm² | — |

**Pines** (M2, texto 10/25 y pin 10/2): abajo VDD y VSS (dos de cada uno), POR_RAW_N y CLK; arriba POR_B, hacia los bloques que resetea.

**Decisiones de floorplan y ruteo**

| Decisión | Motivo |
|---|---|
| Los 5 bits en una columna, filas impares volteadas en y | CO y CI de bits vecinos quedan del mismo lado: el acarreo salta 1,6 µm en M3 |
| Orden de la columna izquierda, de abajo hacia arriba: x1, x2, x3 con x11, x10, x9 | El de menor cableado entre las combinaciones de filas y espejados: 49 µm *(calc.)*. net1 es un solo tramo recto de M2 |
| CLK y POR_RAW_N siguen por las pistas M3 de `one_bit` | Una vía por fila alimenta el bit y el flip-flop |
| Troncos de CLK y POR_RAW_N a 33 µm | POR_RAW_N es el reset asíncrono de todo el bloque (§7.9). Quedan 3,2 fF entre las dos |
| D de x1 a VDD con M2 sobre el riel | Evita una celda tiehi; es lo que indica el esquemático |
| Dos pares de columnas de alimentación de 1 µm, con 2 vías por riel | Uno por columna de celdas; da redundancia |
| Sin DigiBnd (16/0) | Se agrega sobre la macro terminada (§7.6) |

**Problemas y soluciones**

| Problema | Cómo se detectó | Solución |
|---|---|---|
| El acarreo que llega a cada fila chocaba con el CO propio, en la misma columna de M2 | Al planear las pistas | Llegar por una pista M3 libre (y = 2,94 o 0,30, según el riel compartido) y bajar sobre la entrada de x5 |
| Pines A y B de or2_1 en la misma columna | Medición de los pines | C4 entra por abajo y POR_B sale por arriba, en dos tramos de M2 |
| El PEX no convergía («timestep too small») | ngspice | 11 nodos de poly de los rellenos sin camino de continua: 1 GΩ a VSS solo en la copia que se simula |
| La prueba de reinicio daba «mal» en ss/−40 °C | Comparación con el modelo | Error del banco: miraba 0,5 ns después de la caída y el borrado tarda hasta 0,6 ns. Ahora mira a 1,5 ns, todavía con el reset activo |

**Verificación:** DRC oficial con antena 0 errores (densidad sin revisar); LVS oficial en match contra `wd_reset_sync_lvs.spice`; `check_placement.py` TOTAL 0; netlist re-exportado del `.sch` sin cambios.

**Qué se simuló y por qué.** La función es liberar POR_B recién con el reloj andando y bajarlo enseguida si cae la alimentación. CLK de 5 ns, porque el retardo se mide en flancos; POR_B con 300 fF, la carga estimada en el top (counter17, WDI_INPUT y wd_control). SYNC, EN, C4 y la cuenta se comparan ciclo a ciclo con un modelo. 116 corridas, todas correctas, en esquemático y PEX:

| Prueba | Condiciones | Resultado |
|---|---|---|
| Liberación: flancos hasta POR_B = 1 | 27 (tt, ss y ff × −40, 27 y 85 °C × 1,08, 1,2 y 1,32 V) | **34 en todas**: 3,22–3,32 ms con el reloj nominal *(calc.)* |
| Caída de POR_RAW_N con CLK detenido | Las mismas 27 | POR_B baja sin reloj |
| Caída de 2 ns en medio de la cuenta | 3 esquinas | La cuenta vuelve a 0 y tarda otros 34 flancos |
| Liberación entre −100 y +100 ps del flanco de CLK | 3 esquinas × 9 | 34 flancos, o 35 si sube justo antes de un flanco y ese no alcanza a tomarla; una sola subida, sin pulsos falsos |
| Ruido de CLK en POR_RAW_N, con los drivers del top | tt y ff/−40 °C/1,32 V (PEX) | Baja 48 y 52 mV: no llega a resetear |

| Métrica | Esquemático (tt) | PEX (tt) | Δ en las 27 condiciones | Peor caso PEX |
|---|---|---|---|---|
| POR_RAW_N→POR_B, bajada | 0,91 ns | 0,94 ns | +3…+4 % | 1,52 ns |
| CLK→POR_B, subida | 1,01 ns | 1,04 ns | +3 % | 1,63 ns |
| CLK→C4 (acarreo de 5 bits) | 0,71 ns | 0,90 ns | +26…+29 % | 1,44 ns |
| Energía por ciclo, contando | 291 fJ | 379 fJ | +29…+31 % | 490 fJ |
| Energía por ciclo, ya liberado | 155 fJ | 198 fJ | +27…+29 % | 247 fJ |

El peor acarreo es despreciable frente a los 97 656 ns del período. POR_B sale de un solo `dfrbp_1`: con 300 fF baja del 90 al 10 % en 1,3 ns (tt) y 2,1 ns en el peor caso, sin consecuencias a esta frecuencia.

![wd_reset_sync: liberación en 34 flancos y caída con el reloj detenido](../graphs/wd_reset_sync/pex/reset_sync_release.png)

![wd_reset_sync: una caída durante la cuenta la reinicia](../graphs/wd_reset_sync/pex/reset_sync_restart.png)

![wd_reset_sync: caída asíncrona de POR_B](../graphs/wd_reset_sync/pex/reset_sync_assert.png)

El resto (flancos según la fase, retardo y energía por esquina) está en `graphs/wd_reset_sync/pex/`. **Para cambiarlo:** editar `wd_reset_sync_build.py` y correrlo; si el GDS se editó a mano, se detiene en vez de pisarlo. Contiene una copia de `one_bit`: si cambia la baldosa, hay que rehacerlo.

# 8. Pads y salida (pendiente)

El top es el núcleo de 1,2 V sin anillo de E/S. Previsto para el chip:

| Pin | Pad | Detalle |
|---|---|---|
| SET1, SET0 | `sg13g2_IOPadIn` + pull-down | El pad no tiene pull interno. rhigh 0,5/338 ≈ 1 MΩ a IOVSS: un pin abierto vale 0 (1 s) y uno a IOVDD consume 3,3 µA. Es imprescindible: con pines flotantes, latch y pines podrían quedar los dos en 11 |
| WDI | `sg13g2_IOPadIn` + pull-down | Mismo resistor, o 0,5/1100 ≈ 3,3 MΩ. Un GPIO en alta impedancia equivale a «sin WDI» |
| RESET_N | `sg13g2_IOPadTriOut4mA` | Drenador abierto activo bajo: c2p = LO, c2p_en = RESET_OUT con un buf_2. R_on = 217 Ω medido; V_OL ≤ 0,4 V con pull-up ≥ 1,6 kΩ |

Verificar con `sg13g2_io.spice` que con IOVDD presente y VDD = 0 RESET_N queda en alta impedancia, y revisar las reglas ESD del resistor al nodo del pad.

# 9. Flujo de layout

## 9.1 Pasos por bloque

1. **Netlist e inventario**: exportar el `.sch` en modo LVS y listar todos los dispositivos.
2. **Kit** (`<bloque>_devices.py`): instancias como PCells de SG13_dev, celdas `sg13g2_stdcell` y librerías `WD_*`, con el nombre del esquemático en la **propiedad 1**. Releerlo y comparar W, L y b.
3. **Estimar el área real**: dispositivos + anillos (0,3 µm + 0,6 µm por lado) + canales + fila lógica. Contar solo dispositivos subestima ×1,5–2.
4. **Floorplan**: propuesta a escala y orden a mano en KLayout.
5. **Ubicación con anillos** (`<bloque>_place.py`) y `check_placement.py` hasta TOTAL 0.
6. **Propuesta de ruteo** red por red y ruteo.
7. **Extraer la conectividad y compararla con el `.sch` antes de confiar en el DRC**: el primer schmitt tenía N_MID en corto con VSS y pasaba DRC.
8. **DRC y LVS oficiales** en el contenedor (KLayout 0.30.11). Solo estos cierran un bloque.
9. **PEX** con magic y simulación esquemático frente a PEX en las esquinas del bloque.
10. **Documentar** en este archivo.

## 9.2 Formato de celda estándar sg13g2

| Elemento | Valor |
|---|---|
| Alto / sitio | 3,78 µm / 0,48 µm; origen en (0,0) |
| Rieles M1 | 0,44 µm centrados en y = 0 y 3,78 |
| Taps | Activ de 0,30 µm bajo cada riel; ptap con pSD (−0,07…W+0,07, ±0,18) |
| Contactos de tap | Centros en x = 0,24 + 0,48·k, para coincidir con la fila volteada |
| NWell | (−0,24; 1,75)–(W+0,24; 4,17) |
| pSD de la fila P | (−0,07; 1,76)–(W+0,07; 3,60) |
| M1 interno de otras redes | ≥ 0,44 µm de los bordes (M1.e = 0,22 µm junto a riel ancho) |

- Probar el DRC en tres contactos: misma fila, fila volteada propia y **fila volteada con celdas estándar**.
- En solo M1: ordenar los transistores para que los enlaces crucen solo columnas de riel local.
- Difusión compartida con PCells: corrimiento = ancho de Activ − 0,30 µm (0,51 µm con L = 0,13), solo entre W iguales.

## 9.3 Librerías propias y DRC

Un GDS no referencia a otro archivo. `scripts/klayout/install_wd_libraries.py` registra cada `design/blocks/*/layout/*.gds` como `WD_<celda>` y KLayout la actualiza al abrir (Macros → «Watchdog: recargar librerías»). **DRC y LVS por línea de comando leen la copia guardada**: regenerar o guardar el bloque antes de verificar.

**No dar por buena una DRC solo por el código de salida.** Con varios hilos en modo deep, la tabla `sg13g2_maximal` a veces se cae o se cuelga, y `run_drc.py` puede terminar igual con código 0. `scripts/drc/verificar_bloque.sh` corre la DRC con un hilo por tabla y la LVS, comprueba que hayan terminado y sale con 0 solo si las dos dan bien (≈ 1 min):

```bash
bash scripts/drc/verificar_bloque.sh design/blocks/clkmon/layout/wd_clkmon.gds wd_clkmon \
  design/blocks/clkmon/schematic/simulation/wd_clkmon.spice --combine_devices
```

| Regla | Dónde aparece | Solución |
|---|---|---|
| NBL.b | NWell con muescas | Un NWell rectangular común |
| M1.d–M4.d (área mínima, 0,144 µm²) | Capas intermedias de pilas; contactos de compuerta aislados; tramos cortos de pista | Pads de 0,4 × 0,4 o 0,30 × 0,50 µm; pista de 0,20 µm con ≥ 0,74 µm de largo; M1 de 0,30 × 0,34 µm en contactos |
| NW.d | Muesca entre pozos vecinos de la misma red | Unirlos en un pozo |
| V1.c1 | Vía a ras del borde del pin de una celda estándar | Centrarla en la zona ancha del pin |
| Sal.b, EXTB.b | Entre tramos de resistores | Rellenar los bloqueos |
| Ant.b (TM1/TM2) | Placas de C_T a compuertas (267 > 200) | Diodo `sg13g2_antennanp` en la red y en el `.sch`; límite 20 000 (Ant.e) |
| TM1.a | Tomas de TopMetal1 | Pad de 1,64 µm |
| pSD.b (0,31 µm) | PMOS a paso corto | pSD continuo sobre la columna |
| LU.a / LU.b | PMOS suelto o Activ a > 20 µm de su tap | NWell propio con barra ntap |
| NW.b / NW.b1 | Pozos de VDD: 0,62 µm misma red, 1,8 µm sin unir | Diseñar para 0,62 µm y unirlos temprano |
| Mn.f (0,6 µm) | Pila junto a Metal5 ancho | Pila lejos del MIM y TM1 bajando sobre la placa |
| MIM.g | > 5625 µm² por MIM | Partir en unidades; total recomendado por chip: 174 800 µm² |
| ThickGateOx | Junto a dispositivos lv | ≥ 0,27 µm de Activ y ≥ 0,34 µm de GatPoly; ancho ≥ 0,86 µm |

## 9.4 LVS

Netlist en **modo LVS de xschem** (Simulation → «LVS netlist: Top level is a .subckt»). El de simulación da «Can't find a schematic counterpart». Guardarlo como `schematic/<celda>_lvs.spice`: el de `schematic/simulation/` se pisa cada vez que se simula.

| Opción de `run_lvs.py` | Cuándo |
|---|---|
| `--disable_tap_extraction` | Siempre |
| `--purge_devices` | Resistores dummy con sus terminales a una red (en la GUI: `patch_lvs_gui_purge_devices.py`) |
| `--combine_devices` | Transistores partidos en dedos o PCells |
| `--run_mode=deep` | Bloques con celdas estándar |

| Bloque | Netlist | Opciones, además de `--disable_tap_extraction` |
|---|---|---|
| schmitt | `schmitt/schematic/schmitt_lvs.spice` | — |
| bias | `bias/schematic/bias_lvs.spice` | `--purge_devices` |
| comp_sup, comp_inf | `comparator/schematic/comp_*_lvs.spice` | `--combine_devices` |
| wd_oscillater | `oscillator/schematic/wd_oscillater_lvs.spice` | `--run_mode=deep --combine_devices --purge_devices` |
| wd_clkmon | `clkmon/schematic/simulation/wd_clkmon.spice` | `--run_mode=deep --combine_devices` |
| wd_por | `por/schematic/wd_por_lvs.spice` | `--run_mode=deep --combine_devices --purge_devices` |
| WDI_INPUT, wd_reset_sync | `wd_input/schematic/WDI_INPUT_lvs.spice`, `por/schematic/wd_reset_sync_lvs.spice` | `--run_mode=deep` |

```bash
python3 $PDK_ROOT/ihp-sg13g2/libs.tech/klayout/tech/lvs/run_lvs.py \
  --layout=design/blocks/oscillator/layout/wd_oscillater.gds \
  --netlist=design/blocks/oscillator/schematic/wd_oscillater_lvs.spice --topcell=wd_oscillater \
  --run_mode=deep --combine_devices --purge_devices --disable_tap_extraction
```

- Resistores en serie con igual `w`, `ps`, `b` y `m` se suman en `l`: las unidades rectas no obligan a tocar el esquemático.
- **Resistores doblados**: el deck extrae `l` = arista mínima + w y `ps` = 0,18 µm, y el símbolo no escribe `ps`. Se resuelve con un `lvs_format` de instancia. Para R_T, `l_lvs` = 107,175 µm; la simulación sigue con 104,70 µm. Si cambia la geometría, actualizar `l_lvs`. Alternativa: `scripts/lvs/lvs_netlist_fix.py`.

```
l_lvs=107.175e-6
ps_lvs=0.18e-6
lvs_format="R@name @pinlist @value \\$SUB=@body \\$[@model\\\\] w=@w l=@l_lvs ps=@ps_lvs b=@b m=@m"
```

## 9.5 PEX

1. **Aplanar el GDS** y borrar las etiquetas de subceldas (`extract/flatten*.py`); si no, el NWell de la subcelda flota.
2. **Tecnología sin C de cuerpo de los resistores** (`make_tech_nores.sh`): r3_cmc ya la incluye. Contada dos veces daba ≈ 1,3 pF en R_T y +3 % de período falso.
3. **Extraer** con magic ≥ 8.3.573: `ext2spice lvs`, `hierarchy off`, `subcircuit top on`, `cthresh 0`, `extresist on`. Sin `hierarchy off`, la 8.3.681 asigna la capacidad a sustrato a nodos equivocados: el total cierra pero las redes de señal quedan en 0. Comprobar siempre con `verification/pex/check_ext_caps.py <celda.ext> <netlist>`.
4. **Reemplazar los resistores plegados** por la PCell (`prep_pex*.py`): magic los extrae como tira recta.
5. **Unir VDD y VSS**: las R de alimentación traban la convergencia y su efecto es < 1 mV. `--rails-rc` las conserva.
6. **Simular y analizar**, con no más de 4 ngspice en paralelo, o uno por núcleo si el banco fija `set num_threads=1` (sin eso los hilos compiten y las corridas se traban). Medir el ruido numérico con otro paso máximo. Con nodos de pocos fF, bajar `chgtol` a ≈ 1e-16: el valor de fábrica (1e-14 C) no controla su error.

```bash
cd verification/pex/<bloque>/extract
bash make_tech_nores.sh                      # oscilador y clkmon
klayout -zz -r flatten.py                    # u: python3 flatten_osc.py <gds> <salida>
magic -dnull -noconsole -rcfile tech_nores/ihp-sg13g2.magicrc pex_<bloque>.tcl
```

| Bloque | Simular | Analizar |
|---|---|---|
| schmitt | `python3 run_pex_vs_sch.py` (36 corridas, 1–2 min) | `python3 analyze.py out resultados` |
| one_bit | en `extract/`: `klayout -b -r flatten.py`, magic con `pex.tcl`, copiar `one_bit_pex.spice` un nivel arriba; después `python3 run_one_bit_pex_vs_sch.py --jobs 14` (54, ≈ 1,5 min) | en Windows: `tools\app\.venv\Scripts\python.exe verification\pex\one_bit\plot_one_bit.py` |
| counter17 | igual que one_bit, con `extract/` de counter17; `python3 run_counter17_pex_vs_sch.py --jobs 14` (78, ≈ 15 min; se retoma si se corta) y `python3 ruido_clk_por.py` | en Windows: `tools\app\.venv\Scripts\python.exe verification\pex\counter17\plot_counter17.py` |
| wd_reset_sync | igual que one_bit, con `wd_reset_sync/extract/`; `python3 run_reset_sync_pex_vs_sch.py --jobs 14` (116, ≈ 15 min; se retoma si se corta) | en Windows: `tools\app\.venv\Scripts\python.exe verification\pex\wd_reset_sync\plot_reset_sync.py` |
| wd_por (VACASK) | en `wd_por/extract/`: `make_tech_nores.sh`, `klayout -b -r flatten.py`, magic con `pex.tcl`; un nivel arriba `python3 prep_pex.py` y `python3 run_por_vacask.py` (132, ≈ 25 s) | en Windows: `tools\app\.venv\Scripts\python.exe verification\pex\wd_por\plot_por.py` |
| bias | `python3 run_pex_vs_sch.py --jobs 4` (18) | `python3 analyze_bias.py out resultados` |
| comparator | `python3 run_pex_vs_sch.py --jobs 4 --tres` (12) | `python3 analyze_comp.py out resultados --tres` |
| oscillator | `python3 run_osc_pex_vs_sch.py` (7, ≈ 3 min) y `python3 dispersion_T.py` (48, ≈ 1 min) | `python3 analyze_osc.py out resultados --graphs ../../../graphs/wd_oscillater/pex` |
| clkmon | `python3 run_clkmon_pex_vs_sch.py --solo tt`, después `--jobs 4` (7) | en Windows: `tools\app\.venv\Scripts\python.exe verification\pex\clkmon\analyze_clkmon.py` |
| clkmon, PVT del extraído | en `design/top/schematic/simulation/`: `NPROC=12 python3 wd_clkmon_pvt.py <repo>/verification/pex/clkmon/wd_clkmon_pex.spice` (94, ≈ 4 min) | imprime el veredicto |
| WDI_INPUT | igual que one_bit, con `wdi_input/extract/`; `python3 run_wdi_input_pex_vs_sch.py --jobs 12` (108; se retoma si se corta) | en Windows: `tools\app\.venv\Scripts\python.exe verification\pex\wdi_input\plot_wdi_input.py` |

- Definir `PDK_ROOT=/foss/pdks`. Las corridas interrumpidas se retoman; si cambió el netlist, `--rehacer pex`.
- Comparadores: si aborta con «Timestep too small», `--escalon10 <celda>_<mos>_<T>_<VDD>` repite con flancos de 10 ns.
- Oscilador: rampa de VDD de 10 µs, CLK con 200 fF, paso de 0,1 µs (reintentos con 0,07 y 0,13), duración 10 µs + 3,3·T.
- Criterios del oscilador: |ΔT| ≤ 1 %, |Δduty| ≤ 1 punto, |ΔI_DD| ≤ 2 %, |ΔVH|, |ΔVL| ≤ 1 mV.
- Criterios de wd_clkmon: Δdetección ≤ 5 %, ΔV_A y ΔV_B ≤ +5 %, ΔV(G) ≤ 2 mV, ΔI_DD ≤ 2 %, detección 185–2500 µs. CLK de 123 µs detenido en 0 (1,5–6 ms) y en 1 (7,5–12 ms).
- **VACASK, en el contenedor**: `python3 run_osc_vacask.py` en `verification/pex/oscillator` (72, ≈ 0,5 min) y `python3 run_por_vacask.py` en `verification/pex/wd_por`. Usan el PDK de la imagen; con `scripts/eda.sh` no funciona, porque monta el PDK del repo, que no trae los modelos de VACASK.
- **VACASK, fuera del contenedor**: `pip install vacask`; convertir el PDK con `python3 -m vacask.sg13g2tovc` y correr `run_clkmon_pex_vs_sch_vacask.py --jobs 2` (≈ 15 s).
- Advertencias esperables de magic: «device missing 1 terminal» en los dummies con los dos extremos a VSS.

## 9.6 Ruteo

| M1 | M2 | M3 | M4 | M5 | TM1 | TM2 |
|---|---|---|---|---|---|---|
| H | V | H | V | H | V | H |

1. **Orden**: alimentación → polarización → señales sensibles → lógica → pines.
2. **Capas ortogonales**: para doblar se cambia de capa. Excepciones: anillos, rieles y tramos locales de ≲ 1–2 µm.
3. **Anchos**: señales 0,20 µm; alimentación 0,5–1 µm con vías dobles. Canal = pistas × 0,70 µm + 1 µm por tronco.
4. **Ramas apareadas** con el mismo largo, capa y cantidad de vías.
5. **Compuertas de pilas largas**: espina de poly y contacto doble. En una pila de unidades iguales el orden es libre: elegir cuál sale según convenga.
6. **Antena**: revisar antes de rutear toda placa grande que llegue a una compuerta sin difusión.
7. **Alimentación en estrella**: la lógica y la parte analógica se unen recién en el pin; VSS junto a la lógica.
8. **Pines**: forma `.pin` (datatype 2) + etiqueta `.text` (25) en el borde, y `prBoundary` (189/4) envolviendo todo.
9. **Bloques cerrados como cajas negras**: no rutear por encima.

## 9.7 Buenas prácticas analógicas

| Tema | Práctica | Por qué |
|---|---|---|
| Apareamiento | Unidades iguales, misma orientación, centroide común (ABBA), dummies en los extremos | Cancela gradientes e iguala el entorno de litografía |
| Entorno | Misma distancia a pozo y anillo; nada ajeno por encima; lejos de fuentes de calor | WPE, LOD, tensión mecánica; ≈ −2 mV/K en V_T |
| WPE y LOD | Canal a ≥ 2 µm del borde de NWell; difusión compartida | La implantación del pozo y el STI corren V_T y movilidad |
| Unidad única entre bloques | No partir un diodo de referencia si sus copias no se parten | Canal angosto y bordes no se cancelan. Por eso M1/M3 del bias quedan en un dedo |
| Resistores | Paso uniforme, dummies, sin metal ni dispositivos encima o debajo si son de precisión | El acople y la tensión mecánica mueven el valor |
| MIM | Placa inferior (M5) al nodo de baja impedancia | Tiene más capacidad al sustrato |
| Guardas | Anillo ptap a VSS y ntap a VDD por grupo, con contacto propio; ≈ 1 contacto cada 50 µm² | Latch-up y ruido de sustrato |
| Polarización lejana | Distribuir corriente y copiar localmente, no una tensión de compuerta | La diferencia de V_T entre puntos lejanos es error de corriente |
| Floorplan | Planear pines, alimentación y canales antes de ubicar; agrupar por función y pozo; casi cuadrado | Evita ruteo imposible y área perdida |
| Bajo los MIM | Resistores no críticos con la placa M5 a VSS | El MIM está entre M5 y TM1: debajo hay lugar |
| Alta impedancia | Corto y lejos de relojes; blindaje a potencial fijo si hace falta | Integra cualquier corriente acoplada |
| Electromigración | ≈ 1 mA/µm | Solo importa en drivers de salida |
| Relleno de metal | Bloquearlo sobre pares y espejos | Cambia el espesor local |
| Taps | Dibujados con `via_stack`, anillo continuo de 0,30 µm | Equivalen a las PCells ptap1/ntap1 y no dejan muescas |

## 9.8 Layout a mano con Penguin

`klayout -e &` abre el KLayout del contenedor con **Penguin para SG13G2** (`tools/penguin`), adaptación propia de [klayout-penguin](https://github.com/PenguinEino/klayout-penguin) (GPL-3.0). `WD_PENGUIN=0 klayout -e &` abre el original; `klayout <gds>` sin `-e` también, en solo lectura. La interfaz está en inglés.

**Flujo**

1. **Schematic → Open .sch…**: trae los MOS, resistores, MIM y celdas estándar del esquemático como celdas del PDK, y los **bloques ya cerrados** como una sola celda, con líneas guía hacia lo que falta conectar. Un GDS existente se abre con File → Open; las ayudas arrancan solas (con más de 20 MB, Schematic → Attach).
2. **Place**: elegir dispositivos y **Pick up**; quedan en el cursor. Dos MOS con la misma red se pegan compartiendo difusión.
3. **Path, Box, Polygon**: el trazo se detiene en la separación mínima y se pega a ella. Un clic que viola una regla se rechaza y la barra inferior dice cuál. Mover o borrar nunca se bloquea: lo que viola queda en rojo.
4. **Ring**: rodea lo seleccionado con un anillo P+ de sustrato, o con un pozo N y su anillo N+; pregunta la distancia (0,6 µm). Es una PCell: con `Q` se cambia el tamaño. Falta conectarlo a VSS o VDD.
5. **Schematic → Export…** la primera vez y después File → Save. Junto al GDS queda `<bloque>.gds.penguin.json`, que guarda el enlace con el esquemático: va a git con el GDS.
6. **DRC** y **LVS**: decks oficiales con las opciones de `verificar_bloque.sh`, más `--combine_devices --purge_devices` (dedos y dummies); el resultado abajo a la derecha y, al hacer clic, la lista de errores. Al guardar corren solos en segundo plano (se apaga en Tools → Penguin → Verify after saving). Informes en `.local/penguin/reports`.
7. Si cambia el `.sch`: **Schematic → Update** muestra las diferencias y aplica las elegidas sin mover el resto. **Open in Xschem** enlaza las dos ventanas: elegir una red en una la resalta en la otra.

| Dónde | Tecla | Acción |
|---|---|---|
| Path | `V` / `Shift+V` | Vía y cambio al metal de arriba / abajo |
| Path, Box, Polygon | `Ctrl` apretado | Sin ajuste automático |
| Path, Box, Polygon | `N` / `T` / `A` | Otra posición de ajuste / fijar referencia / ver zona prohibida |
| Pick up | `R` / `F` / `Tab` | Rotar / espejar / otro dispositivo |
| Select | `W` / `U` / `Shift+Del` | Elegir entre formas superpuestas / extender a la red / borrar el tramo entre terminales |

- **Reglas en vivo**: metales, vías, contactos, GatPoly, Activ, NWell, pSD, óxido grueso y MIM, con los valores del JSON del deck oficial; también cortos y redes abiertas. L > 10 µm se rechaza al abrir el esquemático y se marca en todo MOS dibujado (L.max). **No ve** antena, latch-up, densidad, relleno, pines ni marcadores de resistores (Rhi, Rppd): el bloque lo sigue cerrando `verificar_bloque.sh`.
- **Path a 45° en Metal1**: usar 0,21 µm de ancho; con 0,16 µm no cumple M1.g (≥ 0,20 µm).
- **Bloques cerrados**: el GDS de `design/blocks/*/layout/<bloque>.gds` se usa si tiene etiquetas en todos sus pines y el `.sym` en `schematic/`. Si el GDS se vuelve a guardar, **Update** trae el nuevo; un bloque cerrado por primera vez aparece al reabrir KLayout. `WD_PENGUIN_BLOQUES=0` lo apaga y trae los transistores.
- **Resistores en tramos**: con la propiedad `tramos=10` en el resistor del `.sch` entran 10 unidades rectas en serie (R1[1]…R1[10]) en vez de una barra. No cambia el netlist de simulación y el LVS suma los tramos. Pide b = 0, m = 1 y que `l`/tramos caiga en la grilla de 0,005 µm. Los dummies se agregan a mano. Los extremos no tienen polaridad: la guía une los más cercanos (en fila sale la serpentina) y se puede cablear cualquiera de los dos. El orden de los tramos sí cuenta: R1[1] va a la red del pin P y el último a la de M.
- **Vincular un GDS que ya existe**: File → Open y **Schematic → Link layout to .sch…**. Reconoce cada instancia por el nombre de su propiedad 1 (lo escriben los `*_devices.py` y `wd_por_build.py`; `R1.3` es el tramo 3 de R1), la deja en su lugar y conserva los dummies. Los pines quedan a un costado, para ubicarlos. Sirve para kits como `wd_por`; `bias`, los comparadores, `schmitt` y el oscilador no guardan esos nombres.
- **Se dibujan a mano**: taps sueltos y contactos de compuerta.
- **Punto ciego del deck oficial**: M*n*.e y M*n*.f no saltan si *las dos* pistas son anchas, porque el chequeo apantalla los bordes. Penguin sí las marca.
- **Preferencias propias** en `.local/home/.klayout-penguin`, copiadas de las del original la primera vez, con las formas nuevas en modo «Add» («Merge» impide poner vías). La rueda hace zoom y el botón derecho o central desplaza.
- **Bibliotecas nativas**: cinco `.so` de KLayout 0.30.11 en `.local/penguin/lib` (fuera de git). En otra PC, o si cambia la imagen, compilarlas desde Ubuntu con `bash tools/penguin/native/compilar.sh`. Si faltan o no coinciden, se abre el original con un aviso.
- **Con el KLayout original** sigue activo el DRC en vivo de `tools-config/klayout` (metales y vías; Tools → «DRC en vivo») y la vía con `V`.
- **Validación** (30/12): ninguna marca falsa en los 10 bloques cerrados, leídos con sus etiquetas; 89/89 casos sembrados; 56 copias de bloques con un cambio al azar, 38 con error oficial, las 38 vistas en vivo y ninguna de más; `schmitt`, `one_bit` y `counter17` (con sus 17 `one_bit` como bloques cerrados) rearmados desde el esquemático dan DRC 0 y LVS match desde los botones; anillos de 1,2 y 3,3 V con DRC oficial 0. Todo con ratón y teclado simulados. Repetir con `bash tools/penguin/tests/correr.sh` (dentro del contenedor, ≈ 5 min) si cambia el PDK o KLayout.

# 10. Entorno y herramientas

## 10.1 Contenedor de diseño

| Elemento | Valor |
|---|---|
| Imagen | IIC-OSIC-TOOLS, fijada por digest en `tools-config/toolchain.lock` |
| PDK | IHP-Open-PDK, commit `5e6d592e4002946a4616f798c357f0f3c06cf3b6` |
| Versiones | xschem 3.4.8RC, ngspice 47, KLayout 0.30.11, magic, Icarus |
| Sistema | Podman en WSL2 Ubuntu 24.04, usuario `eamtastudent` |

- **Abrir en Windows**: `scripts/windows/Iniciar-Watchdog.bat` (`--check` solo prueba). Dentro del contenedor: `xschem &` y `klayout -e &` (con Penguin, §9.8). El proyecto queda en `/workspace`.
- **Abrir en Linux**: `bash scripts/eda.sh xschem | klayout | shell | check`.
- **Instalar** (≥ 30 GB libres): clonar y correr `bash setup.sh`. Baja la imagen y el PDK, compila los seis modelos OSDI y corre el diagnóstico (`build/environment-check/report.json`).
- **Actualizar el PDK**: cambiar `IHP_PDK_COMMIT` en el lock y repetir `bash setup.sh`. No usar `latest`.

| Problema | Solución |
|---|---|
| Se abre dentro de Distrobox | Abrir Ubuntu con `bash --noprofile --norc`; el lanzador necesita el Podman del anfitrión |
| No aparece la ventana | Revisar `$DISPLAY` y `/tmp/.X11-unix`; en Windows, `wsl --update` |
| Permisos de Podman | Usuario normal; revisar `/etc/subuid`, `/etc/subgid` y `podman info` |
| Falla el diagnóstico | Leer `report.json`; no mezclar versiones para tapar un error |
| Preferencias viejas | Están en `.local/`; respaldarla antes de restablecer |

## 10.2 Python, LaTeX y git

- **Python**: `D:\Watchdog-IHP_Tesis\py.cmd script.py`. Con numpy, matplotlib y klayout: `tools/app/.venv`. No usar `python` a secas en Git Bash.
- **LaTeX**: MiKTeX en `D:\MiKTeX\texmf\miktex\bin\x64`; compilar dos veces con `xelatex`.
- **Git**: única copia de trabajo en `D:\Watchdog-IHP_Tesis\Watchdog-IHP-SG13G2`. Commits y push con GitHub Desktop. `~/tesis/` en WSL solo aloja el PDK.
- **KLayout 0.28**: en una copia del deck, saltear `check_klayout_version` y quitar `, absolute` de los `with_angle`. La antena no corre y el LVS no lee el netlist: comparar con `verification/layout/lvs_compare.py`.

## 10.3 wd_sim — simulador esquemático / PEX en Windows

`tools/app` simula una celda en la misma condición con su esquemático, su PEX (kpex 2.5D) y, opcionalmente, el netlist del LVS. Estado: entorno y extracción del oscilador verificados en la PC; **falta probar la app completa** con oscilador y schmitt, y la conversión del netlist del LVS con uno real.

**Instalar y abrir**

```powershell
powershell -ExecutionPolicy Bypass -File .\setup_entorno.ps1
```

Se corre desde `tools\app`; después, doble clic en `abrir_wd_sim.bat`. Opciones: `-SinKLayout`, `-KLayoutUrl <url>`, `-Forzar`.

| Requisito | Detalle |
|---|---|
| Python | ≥ 3.10 |
| ngspice 47 | `ngspice_y_openvaf/Spice64/` (de `ngspice-47_64.7z`) y `ngspice-47_dll_64/`, desde [SourceForge](https://sourceforge.net/projects/ngspice/files/ng-spice-rework/47/) |
| OpenVAF-Reloaded 20260616-3 | `ngspice_y_openvaf/openvaf-r.exe` + Build Tools C++, para compilar los OSDI |
| PDK | `pdk/ihp-sg13g2` |
| KLayout con Ruby ≥ 0.30.3 | Solo para el PEX; portable en `klayout/`. Si falta, el instalador lo baja de klayout.org |

**Uso**

1. Elegir el `.spice` exportado de xschem; la app busca sola el GDS y el netlist del LVS.
2. Elegir condición (Peor / Típico / Mejor o a mano) y estímulos por puerto: DC, PULSE, SIN, PWL, carga C o R, abierto. Se puede usar `{vdd}`.
3. Definir el análisis (transitorio o barrido DC) y simular. El PEX se extrae solo si falta o cambió el GDS.
4. Medir con dos cursores (teclas `1` y `2`), selector de señales y mediciones del tramo visible. «Zoom de flanco» vuelve a simular fino entre los cursores.
5. «Lógica interactiva»: cada clic en una entrada agrega un paso y se ven las salidas y el cronograma.

La configuración se guarda en `celdas/<celda>.json`. Para ver redes internas en el PEX: `"sondeos": [["VC", [30, 0], [30, 25], 80.0, 33.38]]` (nombre, capa de metal, capa de texto, x, y). Los MIM quedan como `cap_cmim` y responden a las esquinas. Pruebas: `python -m pytest -q tests` y `python tests\prueba_ngspice.py`.

# 11. Organización del repositorio

| Carpeta | Contenido |
|---|---|
| `design/blocks/<bloque>/` | `schematic/` (xschem), `schematic/simulation/` (netlists y bancos), `layout/` (GDS) |
| `design/top/schematic/` | Top `wd_watchdog` y sus bancos |
| `docs/` | Este documento (`.md` y PDF), `figuras/` y `build_pdf.py` |
| `graphs/<celda>/<tt, ss o pex>/` | Gráficos de validación (§6.3) |
| `verification/layout/` | Generadores y verificadores de layout |
| `verification/pex/<bloque>/` | Extracción y comparación con el esquemático |
| `verification/testbenches/pvt_tt_ss/` | Barrido tt/ss que genera `graphs/` |
| `verification/pvt_final/` | Datos crudos de los barridos finales |
| `scripts/`, `tools-config/` | Lanzadores, librerías de KLayout, LVS, lógica; imagen y PDK fijados |
| `tools/app/` | Simulador wd_sim |
| `tools/penguin/` | Penguin para SG13G2: layout a mano (§9.8) |

| Bloque | Carpeta |
|---|---|
| wd_oscillater / bias / comp_sup, comp_inf / schmitt | `oscillator` / `bias` / `comparator` / `schmitt` |
| wd_por, wd_reset_sync / wd_clkmon | `por` / `clkmon` |
| WDI_INPUT / counter17, one_bit / wd_control, wd_digital | `wd_input` / `counter_bit` / `digital` |

**Procedencia.** Derivado de [EAMTA2026-VLSI](https://github.com/Fundacion-Fulgor/EAMTA2026-VLSI) (commit `3d20771853ef9864352e6ba6aa8a691b461cf341`), con su historial y licencia MIT. Herramientas: [IIC-OSIC-TOOLS](https://github.com/iic-jku/IIC-OSIC-TOOLS). PDK: [IHP-Open-PDK](https://github.com/IHP-GmbH/IHP-Open-PDK).

# 12. Decisiones e historia

| Decisión | Motivo |
|---|---|
| Sin pin EN; modo arranque de 10 s | Vigila siempre y tolera arranques lentos |
| CLK_LOST no activa RESET_OUT | Una falla del watchdog no debe detener al sistema |
| Configuración autorreparable | Un error en un latch no puede apagar ni acelerar el watchdog |
| Liberación en el flanco 34 | La lógica no arranca con VDD todavía en rampa |
| R_T ×2 y C_T ÷2 | ≈ 11 000 µm² menos, con el mismo T |
| Divisor 1/450 en vez de 1/150 | −1,26 µA |
| No se agregan: bias a la mitad, filtro en WDI, TMR, doble oscilador, doble POR ni POR con bandgap | Más modos de falla o más consumo sin mejorar la robustez |
| Brown-out por especificación, sin cambiar wd_por (01/01/2027) | El POR reinicia ≥ 90 mV antes de que falle la lógica; un umbral fijo pediría bandgap |

| Fecha | Hito |
|---|---|
| 05/10/2026 | Propuesta inicial |
| 06/11 | wd_por v2, wd_reset_sync, WDI_INPUT; barrido tt/ss |
| 09/11 | Se elimina EN; timeout por SET y modo arranque |
| 10–12/11 | wd_por v3; núcleo digital; verificación del top (5 errores de conexión y especificación corregidos) |
| 13–16/11 | **v1.0**: divisor 1/450, configuración autorreparable, sincronizador de 34 flancos, wd_clkmon |
| 25/11 | Resistores para layout (decisión 0001) |
| 29–30/11 | schmitt, bias, comparadores y oscilador cerrados con DRC, LVS y PEX |
| 03–04/12 | wd_clkmon rediseñado y ruteado; LVS oficial y PEX |
| 15–16/12 | Netlists de clkmon; esquemáticos redibujados; presentaciones |
| 27/12 | one_bit, counter17, WDI_INPUT y wd_reset_sync ruteados y verificados; wd_clkmon cerrado con DRC oficial, PVT en ngspice y PEX. Formato único de gráficos. Documentación unificada |
| 01/01 | wd_por cerrado y validado: ruteo, DRC con antena, LVS y PEX en VACASK (45 esquinas) |

# 13. Glosario

| Término | Significado |
|---|---|
| WDI / WDI_IN | Entrada de servicio: flanco ascendente antes del timeout |
| POR_DET_N | Salida de wd_por en el top |
| POR_RAW_N | POR_DET_N · ¬CLK_LOST |
| POR_B | Reset interno sincronizado, activo bajo |
| CLK_LOST | Salida de wd_clkmon: reloj detenido |
| Modo arranque | Timeout de 10 s hasta el primer WDI (NB = 0) |
| R wcs / bcs | Esquina de resistencia alta / baja |
| rppd, rhigh | Resistores de polisilicio del PDK |
| MIM / cap_cmim | Capacitor metal-aislante-metal |
| lv / hv | MOS de óxido fino / grueso |
| DRC / LVS / PEX | Reglas de diseño / layout frente a esquemático / extracción de parásitos |
| WPE / LOD | Efecto de proximidad de pozo / de longitud de difusión |
| l_lvs, ps_lvs | Parámetros solo para el netlist LVS de resistores plegados |
| WD_\<celda\> | Librería de KLayout con un bloque propio |

# 14. Referencias

- IHP SG13G2 Open Source Layout Rules (`libs.doc/doc/SG13G2_os_layout_rules.pdf` del PDK) e [instalación del PDK](https://ihp-open-pdk-docs.readthedocs.io/en/latest/install/installation.html).
- [Analog Layout Guide (TVIP, Northeastern / UC Berkeley)](https://neu-ucb-tvip.github.io/tvip-analog-workspace/Analog_Layout_Guide)
- [D. Graham, Analog layout (WVU EE551)](https://community.wvu.edu/~dwgraham/classes/ee551/slides/analog_layout.pdf)
- [B. Boser, EE240B Layout (UC Berkeley)](https://www2-bsac.eecs.berkeley.edu/~boser/courses/240B/lectures/M14%20Layout.pdf)
- [A. Niknejad y B. Boser, EECS 240 Lecture 2: CMOS, passive devices](https://rfic.eecs.berkeley.edu/courses/ee240sp06/pdf/lect2.pdf); cita a A. Hastings, *The Art of Analog Layout*
- Cadence: [Current Mirrors in Analog Layout](https://community.cadence.com/cadence_blogs_8/b/cic/posts/current-mirrors-in-analog-layout), [More Current Mirrors](https://community.cadence.com/cadence_blogs_8/b/cic/posts/more-current-mirrors-in-analog-layout), [Not Just Transistors](https://community.cadence.com/cadence_blogs_8/b/cic/posts/analog-layout-not-just-transistors)
- [Layout-dependent effects in analog design (eeNews Europe)](https://www.eenewseurope.com/en/layout-dependent-effects-in-analog-design)
- [GF180MCU: guías de diseño analógico](https://gf180mcu-pdk.readthedocs.io/en/latest/physical_verification/design_manual/drm_05_4.html) y [SkyWater: extracción de parásitos](https://skywater-pdk.readthedocs.io/en/main/_sources/rules/rcx.rst.txt)
- [Siemens: blindaje de nodos sensibles](https://blogs.sw.siemens.com/calibre/2025/05/20/overcoming-noise-challenges-in-analog-and-rf-circuit-design-with-calibre-perc-net-shielding/)

# Apéndice. Esquemáticos de xschem (16/12/2026)

![wd_watchdog.sch](figuras/sch_wd_watchdog.png)

![wd_oscillater.sch](figuras/sch_wd_oscillater.png)

![bias.sch](figuras/sch_bias.png)

![comp_sup.sch](figuras/sch_comp_sup.png)

![comp_inf.sch](figuras/sch_comp_inf.png)

![schmitt.sch](figuras/sch_schmitt.png)

![wd_por.sch](figuras/sch_wd_por.png)

![wd_reset_sync.sch](figuras/sch_wd_reset_sync.png)

![WDI_INPUT.sch](figuras/sch_WDI_INPUT.png)

![wd_digital.sch](figuras/sch_wd_digital.png)

![wd_control.sch](figuras/sch_wd_control.png)

![counter17.sch](figuras/sch_counter17.png)

![one_bit.sch](figuras/sch_one_bit.png)

![wd_clkmon.sch](figuras/sch_wd_clkmon.png)
