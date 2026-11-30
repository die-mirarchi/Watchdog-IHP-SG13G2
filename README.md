# Watchdog IHP SG13G2

Tesis: watchdog para microcontrolador en IHP SG13G2. Derivado de
[EAMTA2026-VLSI](https://github.com/Fundacion-Fulgor/EAMTA2026-VLSI), con su historial y licencia
([procedencia](docs/PROVENANCE.md)).

**Estado (30/11/2026):** esquemáticos v1.0 cerrados y validados en simulación (16/11). Layout validado hasta el
oscilador: schmitt, bias, comp_sup, comp_inf y wd_oscillater con DRC/LVS oficiales y PEX. Siguiente: wd_clkmon.

## Diseño — versión 1.0

Watchdog autónomo, núcleo de 1,2 V, con reloj propio (oscilador RC de 10,24 kHz), reset de encendido propio y
detector de pérdida de reloj. El microcontrolador debe dar un flanco ascendente en `WDI_IN` antes del timeout; si no,
`RESET_OUT` = 1 durante 100 ms.

| Parámetro | Valor |
|---|---|
| Alimentación | VDD 1,2 V ±10 % (1,08–1,32 V) |
| Temperatura | −40 a 85 °C |
| Consumo | ≈ 8,9 µA (tt, 27 °C, 1,2 V); ≈ 6–14 µA en PVT |
| Reloj interno | 10,24 kHz (T = 97,66 µs); 96,95–99,0 µs en PVT con R/C típicos; −21…+24 % con esquinas de R/C |
| Tolerancia de tiempos | −22 / +26 % sin trim (especificación); cubre el peor caso apilado de R y C (−21,9 / +25,7 %) |
| Timeout normal | `SET1 SET0` = 00 → 1 s, 01 → 0,1 s, 10 → 10 s, 11 → deshabilitado |
| Timeout de arranque | 10 s (tras encendido, tras cada pulso y tras una pérdida de reloj) |
| Pulso de reset | 100 ms (1025·T), `RESET_OUT` activo en alto |
| POR | sube 0,49–1,02 V, baja 0,39–0,81 V; `POR_B` se libera en el flanco 34 (≈ 3,3 ms) |
| Pérdida de reloj | detección 0,23–2,02 ms; reinicia el watchdog sin activar `RESET_OUT` |
| Dispositivos | CMOS lv (L ≤ 10 µm), rhigh, rppd, MIM; sin pads en el top |

Pines del top `wd_watchdog`: `SET1`, `SET0`, `WDI_IN`, `RESET_OUT`, `VDD`, `VSS`.

| Bloque | Carpeta | Función | Layout |
|---|---|---|---|
| `wd_watchdog` | `design/top/` | Top; `POR_RAW_N = POR_DET_N · ¬CLK_LOST`; `RESET_OUT = RESET` | F4 |
| `wd_oscillater` | `design/blocks/oscillator/` | Oscilador de relajación RC ratiométrico | [cerrado](docs/layout/wd_oscillater_layout.md) |
| `bias` | `design/blocks/bias/` | Polarización de los comparadores | [cerrado](docs/layout/bias_layout.md) |
| `comp_sup`, `comp_inf` | `design/blocks/comparator/` | Comparadores de dos etapas | [cerrados](docs/layout/comp_sup_layout.md) |
| `schmitt` | `design/blocks/schmitt/` | Inversor Schmitt 6T | [cerrado](docs/layout/flujo_y_lecciones.md) |
| `wd_clkmon` | `design/blocks/clkmon/` | Detector de pérdida de reloj | siguiente |
| `wd_por`, `wd_reset_sync` | `design/blocks/por/` | Detector de nivel de VDD y liberación síncrona del reset | pendiente |
| `WDI_INPUT` | `design/blocks/wd_input/` | Sincronizador de 2 FF y detector de flanco | macro digital |
| `wd_digital` (`wd_control`, `counter17`, `one_bit`) | `digital/`, `counter_bit/` | Contador de 17 bits y control autorreparable | macro digital |

Verificación de esquemático (detalle en `design/top/schematic/simulation/LEEME_simulacion_top.txt`): lógica del top
38/38 chequeos y 5 654 058 ciclos sin diferencias contra el modelo; oscilador 45/45 en PVT; POR + sincronizador
18/18; `wd_clkmon` 34/34; analógico del top 52/53 (falla un brown-out a 0,40 V en ff/85 °C/R wcs, falta la spec).
Sin Monte Carlo.

Pendiente para el chip: specs de brown-out y de tolerancia de tiempos, layout de wd_clkmon, wd_por y macro digital,
floorplan e integración, anillo de pads ([output](design/blocks/output/README.md)), Monte Carlo.

## Organización

| Carpeta | Contenido |
|---|---|
| `design/blocks/<bloque>/` | `schematic/` (xschem v1.0), `layout/` (GDS) y README del bloque |
| `design/top/` | Top `wd_watchdog` y bancos de simulación del top (`schematic/simulation/`) |
| `docs/layout/` | [Flujo y lecciones](docs/layout/flujo_y_lecciones.md), [buenas prácticas](docs/layout/buenas_practicas_analogico.md) y un `.md` por bloque cerrado |
| `docs/decisions/` | Decisiones de diseño ([0001 resistores](docs/decisions/0001-resistores-para-layout.md)) |
| `docs/reports/` | Resumen de validación tt/ss (PDF), informe de instalación |
| `docs/thesis/` | Capítulos, figuras y referencias de la tesis |
| `verification/layout/` | Generadores de layout (`<bloque>_build.py`) |
| `verification/pex/` | Extracción y comparación esquemático vs PEX por bloque |
| `verification/testbenches/` | Barrido tt/ss de las celdas (genera `graphs/`) |
| `graphs/` | Gráficos de validación ([README](graphs/README.md)) |
| `scripts/` | Lanzador, diagnóstico, librerías de KLayout, utilidades de LVS y lógica |
| `tools-config/` | Imagen y PDK fijados (`toolchain.lock`) |
| `build/`, `results/`, `.local/` | Generados y preferencias locales; excluidos de git |

## Entorno

Herramientas en la imagen IIC-OSIC fijada por digest e IHP Open PDK `main` en la revisión
`5e6d592e4002946a4616f798c357f0f3c06cf3b6` (ambos en `tools-config/toolchain.lock`).

- **Instalar** (Ubuntu 24.04 o WSL2, fuera de Distrobox, ≥ 30 GB libres): clonar el repo y correr `bash setup.sh`.
  Instala Podman si falta, baja la imagen, descarga el PDK en `.local/pdks/IHP-Open-PDK`, compila los seis modelos
  OSDI y corre el diagnóstico (`build/environment-check/report.json`).
- **Abrir**: en Windows, `scripts/windows/Iniciar-Watchdog.bat` (ajustar `LINUX_USER` y `STARTDIR`; `--check` solo
  prueba el arranque). En Linux, `bash scripts/eda.sh xschem | klayout | shell | check`. El proyecto queda en
  `/workspace` dentro del contenedor.
- **Actualizar el PDK**: cambiar `IHP_PDK_COMMIT` en el lock y volver a correr `bash setup.sh`.

Problemas frecuentes: [TROUBLESHOOTING](docs/TROUBLESHOOTING.md).
