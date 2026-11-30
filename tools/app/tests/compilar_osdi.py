#!/usr/bin/env python3
"""Compila los modelos OSDI del PDK (PSP103, PSP103_NQS, R3_CMC, MOSVAR, CMOM). Wrapper de wd_sim.osdi.

Uso, desde tools/app:
    python tests/compilar_osdi.py            # salta los que ya existen
    python tests/compilar_osdi.py --forzar   # recompila todo"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from wd_sim.config import cargar_config  # noqa: E402
from wd_sim.osdi import compilar  # noqa: E402
from wd_sim.backend import ErrorProceso  # noqa: E402


def main() -> int:
    try:
        ok, err = compilar(cargar_config(), forzar="--forzar" in sys.argv)
    except ErrorProceso as e:
        print(f"FALLA: {e}")
        return 1
    print("listo" if not err else f"{err} modelo(s) con error")
    return 1 if err else 0


if __name__ == "__main__":
    sys.exit(main())
