"""Fixtures comunes."""
import shutil
import sys
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[1]
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))


@pytest.fixture()
def cfg(tmp_path):
    """Config de la app con corridas en tmp_path."""
    from wd_sim.config import cargar_config
    c = cargar_config()
    c.datos["carpeta_corridas"] = str(tmp_path / "corridas")
    return c


@pytest.fixture()
def pdk_vacio(tmp_path, monkeypatch, cfg):
    """PDK de juguete (secciones de esquina vacías) y sin OSDI, para correr ngspice real con R y C ideales."""
    if not shutil.which("ngspice"):
        pytest.skip("requiere ngspice en el PATH")
    mod = tmp_path / "pdk" / "libs.tech" / "ngspice" / "models"
    mod.mkdir(parents=True)
    for lib, pre, esq in (("cornerMOSlv.lib", "mos", "tt ss ff"), ("cornerRES.lib", "res", "typ wcs bcs"),
                          ("cornerCAP.lib", "cap", "typ wcs bcs"), ("cornerDIO.lib", "dio", "tt ss ff")):
        (mod / lib).write_text("".join(f".LIB {pre}_{e}\n.ENDL {pre}_{e}\n" for e in esq.split()))
    monkeypatch.setenv("WD_PDK", str(tmp_path / "pdk"))
    monkeypatch.setenv("WD_NGSPICE", shutil.which("ngspice"))
    monkeypatch.setenv("WD_OSDI", str(tmp_path))
    cfg.datos["osdi"] = {}
    return cfg


RC = """* celda de prueba
*.PININFO IN:I OUT:O VDD:B VSS:B
.subckt rc IN OUT VDD VSS
R1 IN MID 1k
R2 MID OUT 1k
C1 OUT VSS 1p
R3 VDD VSS 1meg
.ends
"""
# PEX: puertos en otro orden, un sondeo extra (MID) y una C parásita
RC_PEX = """.SUBCKT rc VSS VDD IN|A OUT MID
R1 IN|A MID 1k
R2 MID OUT 1k
C1 OUT VSS 1p
Cext_1 MID VSS 0.5p
R3 VDD VSS 1meg
.ENDS rc
"""


@pytest.fixture()
def rc(tmp_path):
    (tmp_path / "rc.spice").write_text(RC)
    (tmp_path / "rc_pex.spice").write_text(RC_PEX)
    return tmp_path / "rc.spice", tmp_path / "rc_pex.spice"
