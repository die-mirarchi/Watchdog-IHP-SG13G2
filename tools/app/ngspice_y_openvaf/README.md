# Binarios externos para la app (Windows)

Acá van los binarios que la app usa y que no se versionan en git:

| Archivo esperado | Origen | Versión |
|---|---|---|
| `libngspice` (DLL de ngspice compartido, 64 bits) | https://ngspice.sourceforge.io/download.html | 42 |
| `openvaf-r.exe` (OpenVAF-Reloaded) | https://openvaf.semimod.de | última |
| `*.osdi` (PSP103, r3_cmc, compilados con openvaf-r) | Generados desde las fuentes `.va` del PDK | — |

Los `.dll`, `.exe` y `.osdi` están excluidos de git (ver `.gitignore`).
