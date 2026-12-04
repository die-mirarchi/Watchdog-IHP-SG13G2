# Buenas prácticas de layout analógico (aplicadas al proyecto)

Resumen de la investigación del 29/11/2026 (ampliada el 03/12 con floorplanning, ruteo y nodos sensibles) y cómo se traduce a SG13G2. Fuentes al final.

## 1. Apareamiento de transistores

| Práctica | Por qué | Cómo aplicarla acá |
|---|---|---|
| Dispositivos unitarios iguales (dedos del mismo W/L) | Las relaciones se aparean bien; los absolutos, no | Partir cada transistor apareado en dedos iguales; no aparear un W = 4 µm con 2 × 2 µm |
| Cercanía y misma orientación | El silicio y los implantes no son isótropos | Todos los dedos de un grupo con el mismo sentido de compuerta |
| Centroide común (1D: ABBA; 2D: AB/BA) | Cancela gradientes lineales de proceso y temperatura | Espejos y pares: AB/BA (cross-quad) cuando hay 2 + 2 dedos |
| Dummies en los extremos | Iguala el entorno de litografía y grabado de los dedos de borde | Dummies de poly del mismo L, o transistores dummy con todos los terminales a la misma red |
| Entorno idéntico alrededor de cada dedo | Los efectos dependen de lo que hay cerca (pozos, anillos, otras difusiones) | Misma distancia al anillo de guarda y al borde de pozo en los dedos apareados |
| Nada ajeno pasando por encima | Acople y tensión mecánica | Sobre espejos y pares solo sus propias conexiones, simétricas |
| Lejos de fuentes de calor | ≈ −2 mV/K en V_T | Separar de salidas y drivers |

## 2. Efectos dependientes del layout (LDE)

- **Proximidad de pozo (WPE):** los iones del implante del NWell rebotan en el borde de la resina y suben V_T cerca del
  borde. Dejar distancia canal–borde de NWell (≈ 2 µm es una regla práctica; IHP no publica el dato) y que sea igual
  para dispositivos apareados.
- **Longitud de difusión (LOD/STI):** la tensión del óxido de aislación cambia la movilidad según la distancia de la
  compuerta al borde del Activ. Compartir difusión y mantener la misma distancia en dedos apareados (el centroide común
  con dedos de borde de ambos dispositivos lo compensa).
- Con L = 2–4 µm (comparadores y bias) estos efectos pesan menos que con L mínimo, pero el costo de respetarlos es bajo.

## 3. Resistores

- Unidades iguales, mismo sentido, paso uniforme y dummies en los extremos del arreglo.
- Más anchos y largos son más precisos que angostos y cortos.
- **No pasar metal ni poner dispositivos encima o debajo de resistores de precisión** (guías de GF180 y SkyWater):
  el acople y la tensión mecánica mueven el valor. Por eso los MIM del bias no van sobre R1.
- En SG13G2: dummies con los dos terminales a una misma red → LVS con `--purge_devices`.

## 4. Capacitores MIM

- SG13G2 no prohíbe dispositivos debajo del MIM (MIM.a–h solo fijan tamaños y separaciones), pero por las guías
  anteriores conviene no ponerlos sobre zonas de precisión.
- La placa inferior (Metal5) tiene más capacidad parásita hacia el sustrato: conectarla al nodo de baja impedancia
  (VSS o VDD).
- Área máxima por MIM: 5625 µm² (MIM.g); recomendada por chip: 174 800 µm² (MIM.gR).

## 5. Sustrato, pozos y latch-up

- Anillo de taps alrededor de cada grupo (ptap a VSS; ntap a VDD dentro del NWell): fija el potencial, reduce acople
  por sustrato y previene latch-up.
- Reglas IHP: LU.a / LU.b, distancia máxima de 20 µm de cualquier Activ a su tap de pozo/sustrato; recomendación de
  1 contacto de PWell cada 50 µm².
- Anillos dobles (N y P) solo entre etapas de salida y el resto (no hace falta en bloques de µA).
- NWell rectangulares: un NWell con muescas genera un nBuLay con muescas (NBL.b).

## 6. Distribución de polarización

- Para distancias largas, conviene distribuir **corriente** y copiarla localmente con un espejo junto a cada bloque,
  no una tensión de compuerta: la diferencia de V_T entre puntos lejanos del chip se convierte en error de corriente.
  A tener en cuenta en el floorplan (F2) para VBN/VBP hacia comp_sup y comp_inf.

## 7. Partir transistores: cuándo sí y cuándo no

- **La unidad tiene que ser la misma en todo el espejo, incluso entre bloques.** Si el diodo de referencia se parte
  en 2 × 1 µm y los transistores que lo copian (en otro bloque) son de 1 × 2 µm, los efectos de ancho angosto y de
  borde de difusión no se cancelan y aparece un error sistemático de corriente. En el bias, M1 (diodo de VBN) y M2
  (diodo de VBP) se copian en comp_sup y comp_inf con dispositivos de 2/4 y 4/4 µm sin partir: por eso M1/M3 quedan
  en un dedo de 2/4 µm.
- Con solo dos dispositivos de L = 4 µm y fuente compartida, el centroide común aporta poco frente a ese riesgo.
- Si se parten (p. ej. pares diferenciales con ng = 4 en los comparadores), los dedos de distintos transistores
  intercalados se extraen como dispositivos separados: con el deck de IHP hay que pasar `--combine_devices` para que
  sume los dedos en paralelo y compare con el W del esquemático (por defecto está desactivado).
- Resistores en serie con igual `w`, `ps`, `b` se suman en `l` por defecto (decisión 0001).

## 8. Taps: PCell o dibujados

- `ptap1`/`ntap1` (PCell) y un tap dibujado (Activ + pSD para ptap + Metal1 + `via_stack` Activ→Metal1) son
  eléctricamente iguales y el LVS los trata igual (los extrae como ptap1/ntap1 por geometría; se ignoran con
  `--disable_tap_extraction`).
- Dibujado con `via_stack` (como los rieles del schmitt): anillo continuo de Activ/Metal1 sin muescas en las
  esquinas, ancho elegido (0,30 µm alcanza para bloques de µA) y el mismo estilo en todo el proyecto.

## 9. Floorplanning

| Práctica | Por qué | En el proyecto |
|---|---|---|
| Planear pines, alimentación, áreas y canales antes de ubicar celdas | Ubicar celdas sin plan de conexión termina en ruteo imposible o área perdida | Estimar con anillos y canales (flujo §9) y proponer un PNG a escala |
| Agrupar por función y por pozo | Cada grupo comparte NWell, anillo y entorno | Espejo en un NWell común; lógica en fila estándar; MIM juntos |
| Simetría alrededor de un eje para ramas apareadas | Iguala parásitos y gradientes | Ramas A/B de wd_clkmon: columnas pegadas, salidas juntas al centro |
| Compacto y casi cuadrado | Menos gradiente entre dispositivos apareados; mejor encaje en el top | wd_clkmon 37,4 × 30,5 µm |
| Lo sensible lejos de lo ruidoso (reloj, drivers, salidas) | Acople capacitivo y por sustrato | Nodos de alta impedancia junto a su carga, lejos de buffers grandes |
| Aprovechar el área bajo los MIM | En SG13G2 el MIM está entre M5 y TM1: debajo hay espacio | Resistores no críticos (RT, RB) bajo los MIM, con la placa M5 a VSS de blindaje |

## 10. Ruteo

| Práctica | Por qué | En el proyecto |
|---|---|---|
| Alimentación primero, ancha y con vías múltiples | La caída IR desvía polarizaciones y apareamiento | VDD/VSS 0,5–1 µm con vías dobles; troncos cortos al anillo |
| Electromigración ≈ 1 mA/µm de ancho de metal | Límite de confiabilidad | Bloques de µA: no limita; sí en drivers de salida |
| Ramas apareadas con el mismo largo, capa y cantidad de vías | La resistencia y la C de interconexión también se aparean | A y B en M3 paralelas |
| No pasar M1 sobre el área activa de dispositivos apareados | Tensión mecánica y acople | Sobre espejos, solo sus conexiones; las señales ajenas en M3 o más arriba |
| Respetar la relación de antena | Carga en la compuerta durante el grabado | Diodo si una placa o tramo grande llega a una compuerta sin difusión |
| Evitar relleno (fill) de metal sobre zonas apareadas | El fill cambia el espesor local y el apareamiento | Bloquear el fill sobre espejos y pares si la herramienta lo permite |

## 11. Nodos de alta impedancia y acople

- Un nodo de alta impedancia integra cualquier corriente acoplada: mantenerlo corto, lejos de relojes y, si hace
  falta, **blindarlo con líneas a potencial fijo** (VSS/VDD) a los lados o en la capa de encima.
- El blindaje no reemplaza a la buena ubicación: primero distancia y orden, después escudos.
- En wd_clkmon, A y B solo importan con el reloj detenido (sin flancos), y cada semiciclo las descarga: no hace falta
  blindaje. En un comparador o un bandgap sí.
- Anillos de guarda: dar a cada anillo su propio contacto a la alimentación (compartir el contacto con circuitos
  ruidosos inyecta ruido: «telephone effect»); en sustratos poco dopados reducen el acople, pero no lo eliminan.

## Fuentes

- [Analog Layout Guide (TVIP, Northeastern/UC Berkeley)](https://neu-ucb-tvip.github.io/tvip-analog-workspace/Analog_Layout_Guide)
- [D. Graham, Analog layout (WVU EE551)](https://community.wvu.edu/~dwgraham/classes/ee551/slides/analog_layout.pdf)
- [B. Boser, EE240B Layout (UC Berkeley)](https://www2-bsac.eecs.berkeley.edu/~boser/courses/240B/lectures/M14%20Layout.pdf)
- [Cadence: Current Mirrors in Analog Layout](https://community.cadence.com/cadence_blogs_8/b/cic/posts/current-mirrors-in-analog-layout) y [More Current Mirrors](https://community.cadence.com/cadence_blogs_8/b/cic/posts/more-current-mirrors-in-analog-layout)
- [Cadence: Analog Layout, Not Just Transistors](https://community.cadence.com/cadence_blogs_8/b/cic/posts/analog-layout-not-just-transistors)
- [eeNews Europe: Layout-dependent effects in analog design](https://www.eenewseurope.com/en/layout-dependent-effects-in-analog-design)
- [GF180MCU: Essential Guidelines for Analog Design](https://gf180mcu-pdk.readthedocs.io/en/latest/physical_verification/design_manual/drm_05_4.html)
- [SkyWater PDK: parasitic extraction notes (resistores de precisión)](https://skywater-pdk.readthedocs.io/en/main/_sources/rules/rcx.rst.txt)
- IHP SG13G2 Open Source Layout Rules (en el PDK: `libs.doc/doc/SG13G2_os_layout_rules.pdf`): MIM.a–h, Rhi.a–f, LU.a–d1.
- [Siemens: net shielding de nodos sensibles (Calibre PERC)](https://blogs.sw.siemens.com/calibre/2025/05/20/overcoming-noise-challenges-in-analog-and-rf-circuit-design-with-calibre-perc-net-shielding/)
- [A. Niknejad y B. Boser, EECS 240 Device Matching (UC Berkeley), basado en A. Hastings, *The Art of Analog Layout*](https://rfic.eecs.berkeley.edu/ee240sp06/pdf/topic17.pdf)
