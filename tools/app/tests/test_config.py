import pytest

from wd_sim.config import cargar_config, ESQUINAS


def test_rutas_relativas_a_tools_app(cfg):
    assert cfg.pdk.is_dir(), "el PDK vendorizado debe estar en tools/app/pdk"
    assert cfg.modelos.name == "models"


def test_esquinas_validas_contra_el_pdk(cfg):
    ok = {"mos": "tt", "res": "typ", "cap": "typ", "dio": "tt"}
    assert cfg.validar_esquinas(ok) == []
    peor = {"mos": "ss", "res": "wcs", "cap": "wcs", "dio": "ss"}
    assert cfg.validar_esquinas(peor) == []


@pytest.mark.parametrize("tipo,valor", [("mos", "xx"), ("res", "tt"), ("cap", "ss"), ("dio", "typ")])
def test_esquina_inexistente_se_reporta(cfg, tipo, valor):
    cond = {"mos": "tt", "res": "typ", "cap": "typ", "dio": "tt"}
    cond[tipo] = valor
    errores = cfg.validar_esquinas(cond)
    assert len(errores) == 1 and tipo in errores[0]


def test_secciones_del_pdk_coinciden_con_las_esquinas(cfg):
    for tipo, (validas, _, prefijo) in ESQUINAS.items():
        secciones = cfg.secciones_corner(tipo)
        for v in validas:
            assert prefijo + v in secciones, (tipo, v)


def test_override_local_se_fusiona(tmp_path, monkeypatch):
    from wd_sim.config import loader
    local = loader.APP / "config" / "entorno.local.json"
    existia = local.exists()
    if existia:
        pytest.skip("ya hay un entorno.local.json; no se toca")
    try:
        local.write_text('{"ngspice": {"linux": "/opt/ng/bin/ngspice"}}', encoding="utf-8")
        c = cargar_config()
        assert c.datos["ngspice"]["linux"] == "/opt/ng/bin/ngspice"
        assert c.datos["openvaf"]["linux"] == "openvaf-r"  # lo demás se conserva
    finally:
        local.unlink()
