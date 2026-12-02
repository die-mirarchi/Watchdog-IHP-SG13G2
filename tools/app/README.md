# tools/app: wd_sim, simulador esquemático / PEX

Una ventana para simular una celda del chip (IHP SG13G2) en la **misma condición** con su esquemático, su PEX (kpex 2.5D) y, si querés, el netlist del LVS de KLayout, y ver las formas de onda al estilo de LTspice. La comparación la hacés vos sobre el gráfico.

## Flujo

1. **Celda.** Elegí el netlist de simulación exportado de xschem (`.spice`); es lo único obligatorio. El subcircuito y sus puertos salen de ahí, y la app busca sola en el repo el `.gds` (solo para el PEX) y el netlist del LVS de KLayout (opcional, para simular el LVS sin parásitos).
2. **Condición.** Esquinas (transistores, resistencias, capacitores, diodos), temperatura y VDD; botones Peor / Típico / Mejor.
3. **Estímulos.** Una fila por puerto: VDD y VSS se completan solos; las entradas van a DC y las salidas quedan abiertas (según `*.PININFO` de xschem). Tipos como en LTspice: DC, PULSE, SIN, PWL, carga C o R, abierto. Se puede usar `{vdd}`.
4. **Análisis.** «Editar análisis…» abre el equivalente a «Edit Simulation Command» de LTspice: Transient (stop time, start saving, max timestep, arranque en 0 V, uic) o DC sweep (fuente, inicio, fin, paso). Se ve la directiva SPICE.
5. **Simular.** Tildá Esquemático, PEX y/o LVS. El PEX se extrae con kpex solo si falta o si cambió el GDS; las corridas van en paralelo y se guardan en caché.
6. **Gráfico.** Tensiones a la izquierda, corrientes a la derecha, nombres de traza arriba en su color, fondo negro (opcional blanco). Misma señal, mismo color: esquemático en línea llena, PEX en guiones, LVS en puntos. Selector de señales con filtro (incluye las redes internas, p. ej. `V(x1.mid)`), dos cursores arrastrables con lectura de x, y, Δx, Δy, 1/Δx y Δy/Δx, zoom y guardado de imagen.

7. **Mediciones.** Para la traza de los cursores y el tramo visible (hacé zoom para acotar): período, frecuencia, ciclo de trabajo, subida y bajada 10–90 %, máximo, mínimo, pico a pico, promedio y RMS. Teclas sobre el gráfico: `1` y `2` llevan cada cursor al mouse.
8. **Zoom de flanco.** Con los cursores 1 y 2 alrededor de un flanco, el botón «Zoom de flanco» hace una corrida gruesa hasta el cursor 1 guardando todos los nodos, toma sus tensiones como condiciones iniciales (`.ic`, que en CMOS definen el estado) y simula fino solo hasta el cursor 2 (2000 pasos), con las fuentes corridas en el tiempo. La traza fina aparece gruesa encima de la original y las mediciones pasan a ella. Las mediciones marcan en naranja «(paso)» un flanco que quedó entre menos de 3 puntos: ahí el valor es el paso de ngspice, no el flanco.
9. **Lógica interactiva** (pestaña aparte, estilo Logisim). Las entradas son los puertos con fuente en la tabla de estímulos (DC, PULSE…) y las salidas, los abiertos o con carga. Cada clic en una entrada agrega un paso y se vuelve a simular todo el historial con ngspice, así los latches y flip-flops guardan su estado; las salidas se muestran como LEDs (nivel > VDD/2) y abajo queda el cronograma. Sirve con el esquemático o el PEX.

La configuración de cada celda (rutas, condición, estímulos, análisis) se guarda en `celdas/<celda>.json` con rutas relativas, y se vuelve a cargar desde «Guardadas».

## Instalación

Desde PowerShell, en `tools\app`:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup_entorno.ps1
```

Verifica Python, Build Tools C++ (para compilar los OSDI con OpenVAF), ngspice 47 y OpenVAF; crea `.venv`; compila los OSDI, prueba ngspice con un NMOS del PDK y, si no encuentra KLayout, descarga el .zip oficial en `tools\app\klayout` (portable). Opciones: `-SinKLayout`, `-KLayoutUrl <url>`, `-Forzar`.

Para abrir la app: doble clic en `abrir_wd_sim.bat`. El menú «Herramientas» muestra el estado del entorno y compila los OSDI.

## Requisitos

| Qué | Dónde / versión |
|---|---|
| Python | 3.10 o superior (probado con 3.12) |
| ngspice | 47, en `ngspice_y_openvaf/Spice64/bin/ngspice_con.exe` |
| OpenVAF + Build Tools C++ | Para compilar los modelos OSDI (una vez por PC) |
| PDK IHP SG13G2 | `pdk/ihp-sg13g2` |
| KLayout oficial con Ruby (≥ 0.30.3, recomendado ≥ 0.30.14) | Solo para el PEX: kpex corre un LVS en Ruby, que el módulo de Python no puede ejecutar. Sin KLayout se reutiliza el último LVS si el GDS no cambió |

## Cómo arma el PEX (automático)

Copia del GDS sin etiquetas de subceldas (si no, aparecen como puertos), `--port-labels top`, `--blackbox true` (los MIM quedan como `cap_cmim` del PDK y responden a las esquinas), modo CC (capacidades acopladas, sin R de cableado), resistores con meandro con el largo físico del esquemático (el LVS informa el largo en su convención) y sin capacidades hacia islas flotantes. Los puertos extra del PEX se conectan a nodos propios y aparecen en el selector como `V(p_<nombre>)`.

Para ver redes internas en el PEX hay que nombrarlas: en `celdas/<celda>.json`, `"sondeos": [["VC", [30, 0], [30, 25], 80.0, 33.38]]` (nombre, capa del metal, capa del texto, x, y en µm sobre metal de la celda superior).

## Netlist del LVS

El netlist extraído por KLayout se convierte para simular (prefijo X para los dispositivos del PDK, parámetros admitidos y largo físico de los resistores con meandro). Sirve para separar el efecto de la topología del layout del de los parásitos.

## Pruebas

```powershell
python -m pytest -q tests
python tests\prueba_ngspice.py
```
