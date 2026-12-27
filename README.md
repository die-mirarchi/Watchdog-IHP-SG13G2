# Watchdog IHP SG13G2

Watchdog autónomo para microcontrolador en IHP SG13G2 (130 nm). Tesis de Ingeniería Electrónica.

El microcontrolador debe dar un flanco ascendente en `WDI_IN` antes del timeout (0,1, 1 o 10 s, o deshabilitado);
si no, `RESET_OUT` = 1 durante 100 ms. Núcleo de 1,2 V y ≈ 9,2 µA, con reloj, reset de encendido y detector de pérdida
de reloj propios.

**Toda la documentación está en un solo documento:** [docs/Watchdog_SG13G2.md](docs/Watchdog_SG13G2.md) ·
[PDF](docs/Watchdog_SG13G2.pdf). El `.md` es la fuente; el PDF se genera con `docs/build_pdf.py`.

| Busco | Sección |
|---|---|
| Estado y pendientes | 1 |
| Especificación y arquitectura | 2 y 3 |
| Diseño y verificación por bloque | 4 a 6 |
| Layout, DRC, LVS y PEX | 7 y 9 |
| Instalación, herramientas y problemas frecuentes | 10 |
| Organización del repositorio | 11 |

**Instalar** (Ubuntu 24.04 o WSL2): `bash setup.sh`. **Abrir**: `scripts/windows/Iniciar-Watchdog.bat` en Windows, o
`bash scripts/eda.sh xschem | klayout | shell | check` en Linux.

Derivado de [EAMTA2026-VLSI](https://github.com/Fundacion-Fulgor/EAMTA2026-VLSI). Licencia: [LICENSE](LICENSE).
