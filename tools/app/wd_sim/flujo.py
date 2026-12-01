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


def detectar(celda: str) -> dict:
    """Busca en el repo el GDS y el netlist del LVS de KLayout de la celda (por el nombre del subcircuito).
    Lo que no encuentra queda vacío."""
    c = celda
    dis, ver = REPO / "design", REPO / "verification"
    gds = _primero([*sorted(dis.glob(f"**/layout/{c}.gds")), *sorted(dis.glob(f"**/{c}.gds"))])
    lvs = _primero([*sorted(dis.glob(f"**/layout/{c}*.cir")), *sorted(dis.glob(f"**/{c}*extracted*.cir")),
                    *sorted(ver.glob(f"**/{c}*extracted*.cir"))])
    return {"gds": gds, "lvs": lvs}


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
                netlist_sch=preparar_sch(cfg_app, conf, lambda m: None) if conf.netlist else None,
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


def _es_lvs_xschem(texto: str) -> bool:
    """Netlist exportado de xschem en modo LVS: dispositivos del PDK con prefijo M/R/C (ngspice los necesita
    como subcircuitos, con X) o resistores con la sintaxis $SUB=… $[modelo]."""
    for ln in lineas_logicas(texto):
        t = ln.split()
        if not t or t[0][0] not in "MmRrCc":
            continue
        if "$[" in ln or any(x.lower().startswith(("sg13_", "cap_cmim", "cap_rfcmim")) for x in t[1:]):
            return True
    return False


def preparar_sch(cfg_app, conf: Config, avisar=print) -> Path:
    """Netlist del esquemático listo para ngspice. Si viene en modo LVS (xschem sin prefijo X), lo convierte
    como make_sch.py: MOS, R y C del PDK pasan a subcircuitos X; «R a b valor $SUB=n $[modelo] params» →
    «XR a b n modelo params»."""
    texto = Path(conf.netlist).read_text(encoding="utf-8", errors="replace")
    if not _es_lvs_xschem(texto):
        return Path(conf.netlist)
    carpeta = carpeta_corridas(cfg_app, conf.subckt) / "sch"
    carpeta.mkdir(parents=True, exist_ok=True)
    salida = carpeta / f"{conf.subckt}_sim.spice"
    out = [f"* {Path(conf.netlist).name} convertido por wd_sim (netlist LVS de xschem → simulación)"]
    meandros = []
    for ln in lineas_logicas(texto):
        t = ln.split()
        if t and not ln.lstrip().startswith("*") and t[0][0] in "MmRrCc":
            k = t[0][0].upper()
            if k == "M" and len(t) > 5 and t[5].lower().startswith("sg13_"):
                ln = "X" + ln.strip() + ("" if " m=" in ln else " m=1")
            elif k == "R" and "$[" in ln:
                sub = re.search(r"\$SUB=(\S+)", ln)
                mod = re.search(r"\$\[(\w+)\\?\]", ln)
                par = " ".join(x for x in t[4:] if "=" in x and not x.startswith("$"))
                ln = f"X{t[0]} {t[1]} {t[2]} {sub.group(1) if sub else '0'} {mod.group(1)} {par} m=1"
                if mod.group(1) in ("rppd", "rhigh", "rsil") and re.search(r"\bb=([1-9]\d*)", par):
                    meandros.append(t[0])
            elif k == "C" and len(t) > 3 and t[3].lower().startswith("cap_"):
                ln = "X" + ln.strip() + ("" if " m=" in ln else " m=1")
        out.append(ln)
    salida.write_text("\n".join(out) + "\n", encoding="utf-8")
    avisar(f"El netlist estaba en modo LVS de xschem: lo convertí para simular ({salida.name}).")
    if meandros:
        avisar(f"Atención: {', '.join(meandros)} tienen meandro (b > 0). En modo LVS xschem escribe el largo en "
               "la convención del LVS (l_lvs), no el físico: exportá el netlist en modo simulación para esos.")
    return salida


# ---------------------------------------------------------------- simulación

def simular_todo(cfg_app, conf: Config, que: list[str], avisar=print) -> list[Ondas]:
    """Simula los netlists pedidos («Esquemático», «PEX», «LVS») en la misma condición, en paralelo."""
    if not conf.netlist or not Path(conf.netlist).is_file():
        raise ErrorProceso("falta el netlist del esquemático (xschem)")
    _, puertos_sch = subckt_principal(conf.netlist, conf.subckt)
    redes = []
    if "Esquemático" in que:
        redes.append(("Esquemático", preparar_sch(cfg_app, conf, avisar)))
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


# ---------------------------------------------------------------- lógica interactiva

TIPOS_ENTRADA = ("DC", "PULSE", "SIN", "PWL")


def puertos_logicos(conf: Config) -> tuple[list[str], list[str]]:
    """(entradas, salidas) para el modo lógico: las entradas son los puertos con fuente (DC, PULSE…); las
    salidas, los abiertos o con carga. VDD y VSS quedan como están."""
    ent = [e.puerto for e in conf.estimulos if e.tipo in TIPOS_ENTRADA]
    sal = [e.puerto for e in conf.estimulos if e.tipo in ("Abierto", "Carga C", "Carga R")]
    return ent, sal


def simular_logica(cfg_app, conf: Config, red: str, historia: list[dict], paso: str = "20n",
                   avisar=print) -> tuple[Ondas, list[dict]]:
    """Simulación lógica: cada elemento de `historia` es el estado de las entradas ({puerto: 0|1}) durante un
    paso. Se simula un transitorio con todos los pasos (así los latches y flip-flops guardan su estado) y se
    devuelven las ondas y el nivel de cada puerto al final de cada paso (umbral VDD/2)."""
    import copy
    from .tb import Analisis, Estimulo, nodo, numero
    if not historia:
        raise ValueError("sin pasos para simular")
    c = copy.deepcopy(conf)
    dt = numero(paso)
    flanco = min(dt / 20, 100e-12)
    vdd = c.condicion.vdd
    ent, sal = puertos_logicos(c)
    nuevos = []
    for e in c.estimulos:
        if e.puerto in ent:
            pts = [f"0 {vdd * historia[0].get(e.puerto, 0):g}"]
            for k in range(1, len(historia)):
                a, b = historia[k - 1].get(e.puerto, 0), historia[k].get(e.puerto, 0)
                if a != b:
                    t = k * dt
                    pts += [f"{t:.6g} {vdd * a:g}", f"{t + flanco:.6g} {vdd * b:g}"]
            nuevos.append(Estimulo(e.puerto, "PWL", " ".join(pts)))
        else:
            nuevos.append(e)
    c.estimulos = nuevos
    c.analisis = Analisis(tipo="tran", tstop=f"{len(historia) * dt:.6g}", tmax=f"{dt / 50:.6g}")
    netlist = preparar_sch(cfg_app, conf, avisar) if red == "Esquemático" else preparar_pex(cfg_app, conf, avisar)
    _, puertos_sch = subckt_principal(conf.netlist, conf.subckt)
    o = simular(cfg_app, c, netlist, puertos_sch, carpeta_corridas(cfg_app, conf.subckt) / "logica",
                "logica_" + ("sch" if red == "Esquemático" else "pex"))
    niveles = []
    if o.ok:
        import numpy as np
        for k in range(len(historia)):
            t = (k + 0.98) * dt
            fila = {}
            for p in ent + sal:
                y = o.datos.get(f"v({nodo(p)})")
                if y is not None and len(y):
                    v = float(np.interp(t, o.x, y))
                    fila[p] = (v, int(v > vdd / 2))
            niveles.append(fila)
    return o, niveles
