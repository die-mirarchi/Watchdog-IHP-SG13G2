# Binarios externos para la app (Windows)

Acá van los binarios que la app usa y que no se versionan en git:

| Archivo esperado | Origen | Versión |
|---|---|---|
| `Spice64/` (ngspice_con.exe, libomp140.x86_64.dll) | `ngspice-47_64.7z` de https://sourceforge.net/projects/ngspice/files/ng-spice-rework/47/ | 47 |
| `ngspice-47_dll_64/Spice64_dll/` (ngspice.dll) | `ngspice-47_dll_64.7z`, mismo sitio | 47 |
| `openvaf-r.exe` (OpenVAF-Reloaded, OSDI 0.4) | https://fides.fe.uni-lj.si/openvaf/download/ (`openvaf-reloaded-20260616-3-g0e83f1ed-win_x64.zip`) | 20260616-3 |
| `*.osdi` (PSP103, r3_cmc, compilados con openvaf-r) | Generados desde las fuentes `.va` del PDK | — |

Los `.dll`, `.exe` y `.osdi` están excluidos de git (ver `.gitignore`).
