"""El flujo de la app: detectar archivos de una celda, preparar los netlists (PEX con kpex, LVS de KLayout)
y simular todos en la misma condición."""
from __future__ import annotations

import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .backend import ErrorProceso
from .config.loader import APP, REPO
from .pex import extraer, ajustar_resistores, ultimo_lvsdb, lvs_desactualizado
from .sim import Ondas, simular
from .tb import Config, lineas_logicas, subckt_principal

CARPETA_CELDAS = APP / "celdas"


# ---------------------------------------------------------------- archivos de la celda

def _primero(cands) -> str:
    for c in cands:
        if c and Path(c).is_file():
            return str(Path(c).resolve())
    return ""


def detectar(sch: str | Path) -> dict:
    """A partir del .sch (design/blocks/<bloque>/schematic/<celda>.sch) busca netlist de xschem, GDS y
    netlist del LVS de KLayout con las convenciones del repo. Lo que no encuentra queda vacío."""
    sch = Path(sch)
    c = sch.stem
    bloque = sch.parent.parent if sch.parent.name == "schematic" else sch.parent
    ver = REPO / "verification"
    netlist = _primero([sch.parent / "simulation" / f"{c}.spice", *sorted(ver.glob(f"pex/*/{c}_sch.spice")),
                        sch.with_suffix(".spice"), *sorted(bloque.glob(f"**/{c}.spice"))])
    gds = _primero([bloque / "layout" / f"{c}.gds", *sorted(bloque.glob(f"**/{c}.gds")),
                    *sorted((REPO / "design").glob(f"**/{c}.gds"))])
    lvs = _primero([*sorted(bloque.glob(f"layout/{c}*.cir")), *sorted(bloque.glob(f"**/{c}*extracted*.cir")),
                    *sorted(ver.glob(f"**/{c}*extracted*.cir")), *sorted(bloque.glob(f"**/{c}*.cir"))])
    return {"netlist": netlist, "gds": gds, "lvs": lvs}


def archivo_celda(subckt: str) -> Path:
    return CARPETA_CELDAS / f"{subckt}.json"


def guardar(conf: Config) -> Path:
    """Guarda la configuración de la celda con rutas relativas a tools/app (portable)."""
    d = conf.a_dict()
    for k in ("sch", "netlist", "lvs", "gds"):
        if d[k]:
            try:
                d[k] = Path(d[k]).resolve().relative_to(APP.resolve(), walk_up=True).as_posix()  # py ≥ 3.12
            except (TypeError, ValueError):
                try:
                    import os
                    d[k] = Path(os.path.relpath(Path(d[k]).resolve(), APP)).as_posix()
                except ValueError:
                    pass
    p = archivo_celda(conf.subckt)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")
    return p


def cargar(subckt: str) -> Config | None:
    p = archivo_celda(subckt)
    if not p.is_file():
        return None
    d = json.loads(p.read_text(encoding="utf-8"))
    for k in ("sch", "netlist", "lvs", "gds"):
        if d.get(k) and not Path(d[k]).is_absolute():
            d[k] = str((APP / d[k]).resolve())
    return Config.de_dict(d)


def celdas_guardadas() -> list[str]:
    return sorted(p.stem for p in CARPETA_CELDAS.glob("*.json"))


# ---------------------------------------------------------------- netlists derivados

def carpeta_corridas(cfg_app, subckt: str) -> Path:
    return cfg_app.carpeta_corridas / subckt


def _huella(*archivos, extra: str = "") -> str:
    h = hashlib.sha256(extra.encode())
    for a in archivos:
        if a and Path(a).is_file():
            h.update(Path(a).read_bytes())
    return h.hexdigest()


def preparar_pex(cfg_app, conf: Config, avisar=print) -> Path:
    """Netlist PEX de la celda. Corre kpex solo si falta o si cambió el GDS (o los sondeos)."""
    carpeta = carpeta_corridas(cfg_app, conf.subckt) / "pex"
    salida = carpeta / f"{conf.subckt}_pex.spice"
    marca = carpeta / "pex.huella"
    huella = _huella(conf.gds, conf.netlist, extra=json.dumps(conf.sondeos) + conf.subckt)
    if salida.is_file() and marca.is_file() and marca.read_text() == huella:
        avisar("PEX al día (no se volvió a extraer).")
        return salida
    if not conf.gds or not Path(conf.gds).is_file():
        raise ErrorProceso("falta el GDS para extraer el PEX")
    lvsdb = None
    if not cfg_app.klayout_info()["ok"]:
        previo = ultimo_lvsdb(carpeta, conf.subckt)
        if previo and not lvs_desactualizado(previo, conf.gds):
            lvsdb = previo
            avisar("Sin KLayout: se reutiliza el LVS anterior de kpex.")
    avisar("Extrayendo el PEX con kpex (puede tardar unos minutos)…")
    r = extraer(cfg_app, Path(conf.gds), conf.subckt, None, carpeta, lvsdb=lvsdb, sondeos=conf.sondeos,
                netlist_sch=Path(conf.netlist) if conf.netlist else None,
                obligatorias=[s[0] for s in conf.sondeos])
    for w in r.advertencias:
        avisar("kpex: " + w)
    if not r.ok:
        raise ErrorProceso(r.resumen)
    marca.write_text(huella)
    avisar("PEX listo.")
    return salida


PARAMS = {
    "mos": ("w", "l", "as", "ad", "ps", "pd", "m", "ng"),
    "res": ("w", "l", "ps", "b", "m"),
    "cap": ("w", "l", "m"),
}


def preparar_lvs(cfg_app, conf: Config, avisar=print) -> Path:
    """Netlist del LVS de KLayout (sin parásitos) convertido para simular: los dispositivos del PDK son
    subcircuitos (prefijo X) y los resistores con meandro toman el largo físico del esquemático."""
    carpeta = carpeta_corridas(cfg_app, conf.subckt) / "lvs"
    carpeta.mkdir(parents=True, exist_ok=True)
    salida = carpeta / f"{conf.subckt}_lvs.spice"
    out = [f"* {Path(conf.lvs).name} convertido por wd_sim para simular (prefijo X, parámetros del PDK)"]
    for ln in lineas_logicas(Path(conf.lvs).read_text(encoding="utf-8", errors="replace")):
        t = ln.split()
        if t and t[0][0] in "MmRrCcDd" and len(t) > 3:
            sin = [x for x in t[1:] if "=" not in x]
            modelo = sin[-1].lower()
            if modelo.startswith("sg13_"):
                tipo = "mos"
            elif modelo in ("rppd", "rhigh", "rsil"):
                tipo = "res"
            elif modelo.startswith("cap_"):
                tipo = "cap"
            else:
                tipo = None
            if tipo or t[0][0] in "Dd":
                par = [x for x in t if "=" in x and (tipo is None or x.split("=")[0].lower() in PARAMS[tipo])]
                ln = " ".join([("X" + t[0]) if t[0][0] not in "Xx" else t[0]] + sin +
                              [p.split("=")[0].lower() + "=" + p.split("=", 1)[1] for p in par])
        out.append(ln)
    salida.write_text("\n".join(out) + "\n", encoding="utf-8")
    if conf.netlist:
        for w in ajustar_resistores(salida, Path(conf.netlist)):
            avisar("LVS: " + w)
    return salida


# ---------------------------------------------------------------- simulación

def simular_todo(cfg_app, conf: Config, que: list[str], avisar=print) -> list[Ondas]:
    """Simula los netlists pedidos («Esquemático», «PEX», «LVS») en la misma condición, en paralelo."""
    if not conf.netlist or not Path(conf.netlist).is_file():
        raise ErrorProceso("falta el netlist del esquemático (xschem)")
    _, puertos_sch = subckt_principal(conf.netlist, conf.subckt)
    redes = []
    if "Esquemático" in que:
        redes.append(("Esquemático", Path(conf.netlist)))
    if "PEX" in que:
        redes.append(("PEX", preparar_pex(cfg_app, conf, avisar)))
    if "LVS" in que:
        if not conf.lvs or not Path(conf.lvs).is_file():
            raise ErrorProceso("falta el netlist del LVS de KLayout")
        redes.append(("LVS", preparar_lvs(cfg_app, conf, avisar)))
    carpeta = carpeta_corridas(cfg_app, conf.subckt)
    avisar(f"Simulando {', '.join(n for n, _ in redes)}: {conf.analisis.directiva()}")
    with ThreadPoolExecutor(max_workers=len(redes) or 1) as pool:
        futuros = [pool.submit(simular, cfg_app, conf, red, puertos_sch, carpeta, nombre) for nombre, red in redes]
        return [f.result() for f in futuros]


def nombre_bonito(senal: str) -> str:
    """v(x1.mid) → V(x1.mid); i(v_vdd) → I(VDD), como en LTspice."""
    m = re.match(r"([vi])\((.*)\)$", senal)
    if not m:
        return senal
    k, n = m.groups()
    if k == "i":
        return f"I({n[2:].upper() if n.startswith('v_') else n})"
    return f"V({n})"
