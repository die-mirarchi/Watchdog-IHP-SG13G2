#!/usr/bin/env python3
"""Prueba rápida del entorno: un NMOS del PDK en ngspice con los modelos OSDI (la usa setup_entorno.ps1).
Uso, desde tools/app: python tests/prueba_ngspice.py  → «RESULTADO: PASA» si el transistor conduce."""
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from wd_sim.backend import ejecutar  # noqa: E402
from wd_sim.config import cargar_config  # noqa: E402


def main() -> int:
    cfg = cargar_config()
    ng = cfg.exe("ngspice")
    if not ng:
        print("FALTA ngspice"); return 1
    faltan = [n for n in cfg.osdi if not (cfg.osdi_dir / n).is_file()]
    if faltan:
        print("FALTAN modelos OSDI:", ", ".join(faltan)); return 1
    m = str(cfg.modelos).replace("\\", "/")
    pre = "\n".join(f"pre_osdi {str(cfg.osdi_dir / n).replace(chr(92), '/')}" for n in cfg.osdi)
    deck = f"""* prueba NMOS
.lib "{m}/cornerMOSlv.lib" mos_tt
X1 d g 0 0 sg13_lv_nmos w=1u l=0.13u ng=1 m=1
VD d 0 1.2
VG g 0 1.2
.control
{pre}
op
print -i(VD)
.endc
.end
"""
    with tempfile.TemporaryDirectory() as tmp:
        cir = Path(tmp) / "nmos.cir"
        cir.write_text(deck)
        _, salida = ejecutar([ng, "-b", cir], cwd=tmp, timeout=120)
    v = re.search(r"-i\(vd\)\s*=\s*([-+0-9.eE]+)", salida, re.I)
    i = float(v.group(1)) if v else 0.0
    print(f"I_D (W/L = 1/0,13 µm, VGS = VDS = 1,2 V) = {i * 1e6:.1f} µA")
    ok = i > 1e-5
    print("RESULTADO:", "PASA" if ok else "NO PASA")
    if not ok:
        print(salida[-1500:])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
