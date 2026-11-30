"""Búsqueda y chequeo de KLayout (versión y Ruby), modo sin KLayout (LVS previo) y mensajes."""
import os
import stat
import time
from pathlib import Path

import pytest

from wd_sim.backend import ErrorProceso

pytestmark = pytest.mark.skipif(os.name == "nt", reason="usa ejecutables falsos de shell")


def _klayout_falso(carpeta: Path, version="0.30.14", ruby=True, nombre="klayout") -> Path:
    carpeta.mkdir(parents=True, exist_ok=True)
    p = carpeta / nombre
    rb = 'echo "WD_RUBY_OK 3.3.0"' if ruby else 'echo "ERROR: Can\'t run macro (no interpreter)"'
    p.write_text(f'#!/bin/sh\necho "$@" >> "{carpeta}/llamadas.txt"\n'
                 f'case "$1" in -v) echo "KLayout {version}";; -b) {rb};; esac\n', encoding="utf-8")
    p.chmod(p.stat().st_mode | stat.S_IEXEC)
    return p


def test_encuentra_klayout_en_subcarpeta_del_zip(cfg, tmp_path, monkeypatch):
    monkeypatch.delenv("WD_KLAYOUT", raising=False)
    exe = _klayout_falso(tmp_path / "kl" / "klayout-0.30.14-win64")
    cfg.datos["klayout"]["linux"] = str(tmp_path / "kl")   # carpeta: busca adentro
    assert cfg.klayout() == str(exe)


def test_info_ok_y_cache(cfg, tmp_path, monkeypatch):
    exe = _klayout_falso(tmp_path / "kl")
    monkeypatch.setenv("WD_KLAYOUT", str(exe))
    i = cfg.klayout_info()
    assert i["ok"] and i["version"] == (0, 30, 14) and i["ruby"]
    n = len((tmp_path / "kl" / "llamadas.txt").read_text().splitlines())
    assert cfg.klayout_info()["ok"]
    assert len((tmp_path / "kl" / "llamadas.txt").read_text().splitlines()) == n, "la segunda vez sale de la caché"


def test_info_sin_ruby(cfg, tmp_path, monkeypatch):
    monkeypatch.setenv("WD_KLAYOUT", str(_klayout_falso(tmp_path / "kl", ruby=False)))
    i = cfg.klayout_info()
    assert not i["ok"] and "Ruby" in i["detalle"]


def test_info_version_vieja(cfg, tmp_path, monkeypatch):
    monkeypatch.setenv("WD_KLAYOUT", str(_klayout_falso(tmp_path / "kl", version="0.28.16")))
    i = cfg.klayout_info()
    assert not i["ok"] and "0.30.3" in i["detalle"]


def test_info_recomienda_actualizar(cfg, tmp_path, monkeypatch):
    monkeypatch.setenv("WD_KLAYOUT", str(_klayout_falso(tmp_path / "kl", version="0.30.12")))
    i = cfg.klayout_info()
    assert i["ok"] and "0.30.14" in i["detalle"]


def test_no_encontrado_da_instruccion(cfg, monkeypatch):
    monkeypatch.setattr(type(cfg), "klayout", lambda self: None)
    i = cfg.klayout_info()
    assert not i["ok"] and "setup_entorno.ps1" in i["detalle"]
    fila = [f for f in cfg.estado() if f[0].startswith("KLayout")][0]
    assert fila[1] is False


def test_extraer_sin_klayout_falla_antes_de_correr(cfg, tmp_path, monkeypatch):
    from wd_sim.pex import kpex
    monkeypatch.setattr(type(cfg), "klayout", lambda self: None)
    monkeypatch.setattr(type(cfg), "kpex", lambda self: "kpex")
    llamado = []
    monkeypatch.setattr(kpex, "ejecutar", lambda *a, **k: llamado.append(a) or (0, ""))
    with pytest.raises(ErrorProceso, match="LVS previo|lvsdb"):
        kpex.extraer(cfg, tmp_path / "x.gds", "celda", tmp_path / "x.spice", tmp_path / "pex")
    assert not llamado


def test_extraer_con_lvs_previo_no_usa_klayout(cfg, tmp_path, monkeypatch):
    from wd_sim.pex import kpex
    monkeypatch.setattr(type(cfg), "klayout", lambda self: None)
    monkeypatch.setattr(type(cfg), "kpex", lambda self: "kpex")
    lvsdb = tmp_path / "celda.lvsdb.gz"
    lvsdb.write_bytes(b"x")
    visto = {}

    def falso(cmd, cwd, timeout, env_extra, log):
        visto["cmd"], visto["env"] = [str(c) for c in cmd], env_extra
        (Path(cwd) / "celda_pex.spice").write_text("* pex\n")
        return 0, ""
    monkeypatch.setattr(kpex, "ejecutar", falso)
    gds = _gds_minimo(tmp_path / "x.gds")
    r = kpex.extraer(cfg, gds, "celda", tmp_path / "x.spice", tmp_path / "pex", lvsdb=lvsdb, sondeos=[])
    assert r.ok and "LVS previo" in r.resumen
    cmd = visto["cmd"]
    assert "--lvsdb" in cmd and cmd[cmd.index("--gds") + 1].endswith("celda_kpex.gds")
    for op in ("--port-labels", "top", "--blackbox", "true"):
        assert op in cmd
    assert "KPEX_KLAYOUT_EXE" not in visto["env"]
    assert lvsdb.is_file(), "la base original no se toca (se copia)"


def test_ultimo_lvsdb_y_desactualizado(tmp_path):
    from wd_sim.pex import ultimo_lvsdb, lvs_desactualizado
    assert ultimo_lvsdb(tmp_path, "osc") is None
    viejo = tmp_path / "kpex_run" / "osc_flat__osc"   # corrida vieja, sin sondeos: no cuenta
    viejo.mkdir(parents=True)
    (viejo / "osc.lvsdb.gz").write_bytes(b"x")
    assert ultimo_lvsdb(tmp_path, "osc") is None
    d = tmp_path / "kpex_run" / "osc_kpex__osc"
    d.mkdir(parents=True)
    gds = tmp_path / "osc.gds"
    gds.write_bytes(b"g")
    time.sleep(0.01)
    db = d / "osc.lvsdb.gz"
    db.write_bytes(b"x")
    assert ultimo_lvsdb(tmp_path, "osc") == db
    assert not lvs_desactualizado(db, gds)
    os.utime(gds, (time.time() + 10, time.time() + 10))
    assert lvs_desactualizado(db, gds)


def _gds_minimo(ruta: Path) -> Path:
    kdb = pytest.importorskip("klayout.db")
    lay = kdb.Layout()
    c = lay.create_cell("celda")
    c.shapes(lay.layer(10, 0)).insert(kdb.Box(0, 0, 1000, 1000))
    lay.write(str(ruta))
    return ruta
