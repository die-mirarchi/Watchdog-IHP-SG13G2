import os

import pytest

from wd_sim.pex import diagnosticar


def test_diagnostico_sin_ruby_y_version():
    assert "Ruby" in diagnosticar("ERROR: Can't run macro (no interpreter)")
    assert "0.30.13" in diagnosticar("undefined method `name' for LVSEngine")
    assert diagnosticar("otra cosa rara") == ""


def test_aplanar_quita_jerarquia(tmp_path):
    kdb = pytest.importorskip("klayout.db")
    from wd_sim.pex import aplanar
    lay = kdb.Layout()
    sub = lay.create_cell("sub")
    sub.shapes(lay.layer(1, 0)).insert(kdb.Box(0, 0, 1000, 1000))
    top = lay.create_cell("top")
    top.insert(kdb.CellInstArray(sub.cell_index(), kdb.Trans()))
    top.insert(kdb.CellInstArray(sub.cell_index(), kdb.Trans(5000, 0)))
    gds = tmp_path / "t.gds"
    lay.write(str(gds))
    out = aplanar(gds, "top", tmp_path / "flat.gds")
    l2 = kdb.Layout()
    l2.read(str(out))
    t2 = l2.cell("top")
    assert len(list(t2.each_inst())) == 0, "tras aplanar no debe quedar ninguna instancia"
    assert sum(1 for _ in t2.shapes(l2.layer(1, 0)).each()) == 2, "las dos copias de la subcelda"


@pytest.mark.skipif(os.name == "nt", reason="prueba con KLayout del sandbox")
def test_extraccion_con_klayout_sin_ruby_da_error_claro(cfg, tmp_path, monkeypatch):
    kenv = "/tmp/kenv/bin/klayout"
    if not os.path.exists(kenv) or not cfg.kpex():
        pytest.skip("requiere kpex y el KLayout de prueba del sandbox")
    from wd_sim.pex import extraer
    from wd_sim.config import REPO
    gds = REPO / "design/blocks/oscillator/layout/wd_oscillater.gds"
    if not gds.is_file():
        pytest.skip("falta el GDS en el espejo del repo")
    monkeypatch.setenv("WD_KLAYOUT", kenv)
    from wd_sim.backend import ErrorProceso
    with pytest.raises(ErrorProceso, match="Ruby"):  # se detecta antes de correr kpex
        extraer(cfg, gds, "wd_oscillater", None, tmp_path / "pex", timeout_s=600)
