"""Extracción PEX con kpex 2.5D (LVS de KLayout + motor 2.5D), y aplanado opcional del GDS.

Por qué hace falta el ejecutable de KLayout aunque kpex y el módulo klayout estén en el .venv:
kpex corre primero un LVS (su script sg13g2.lvs, escrito en el lenguaje de reglas de KLayout, que es Ruby).
Eso solo lo ejecuta la aplicación KLayout; el módulo klayout de Python no trae intérprete Ruby.
Después del LVS, kpex lee la base de datos (.lvsdb) y hace la extracción 2.5D con el módulo de Python.

Sin KLayout se puede extraer solo a partir de un .lvsdb.gz generado antes por kpex (misma versión de kpex),
con lvsdb=<archivo>. Ese archivo queda en <carpeta>/kpex_run/<gds>__<celda>/<celda>.lvsdb.gz."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from ..backend import ejecutar, ErrorProceso

# Mensajes de error conocidos y qué hacer. Clave: fragmento del texto de error.
DIAGNOSTICOS = [
    ("no interpreter", "Este KLayout no tiene intérprete de Ruby, y el LVS de kpex está en Ruby. "
                       "Usar el KLayout oficial de klayout.de (.zip descomprimido en tools\\app\\klayout)."),
    ("undefined method", "La versión de KLayout no es compatible con el LVS de kpex. Usar KLayout 0.30.13 o superior."),
    ("Can't locate KLayout", "kpex no encontró KLayout. Revisar la fila KLayout en la pestaña Configuración."),
    ("status code", "El LVS de KLayout falló. Revisar el log del LVS en la carpeta de la corrida (kpex_run)."),
    ("Netlists do not match", "El layout y el esquemático no coinciden en el LVS. No se puede extraer PEX hasta resolverlo."),
]


def diagnosticar(texto: str) -> str:
    for clave, mensaje in DIAGNOSTICOS:
        if clave.lower() in texto.lower():
            return mensaje
    return ""


@dataclass
class ResultadoPex:
    ok: bool
    netlist: Path | None = None
    gds_usado: Path | None = None
    advertencias: list = field(default_factory=list)
    errores: list = field(default_factory=list)
    resumen: str = ""
    carpeta: Path | None = None


# Opciones fijas de kpex, validadas con la base LVS de la PC del usuario (30/11/2026):
#   --port-labels top : solo las etiquetas de la celda superior son puertos (CLK VDD VSS). Sin esto, las
#                       etiquetas internas de las subceldas (A, B, Y, OUT…) aparecen como puertos extra.
#   --blackbox true   : los MIM (cap_cmim) quedan como dispositivos del PDK. Sin esto, kpex los reemplaza
#                       por capacitores ideales y las esquinas de capacitores (cap wcs/bcs) dejan de actuar.
# Modo por defecto de kpex: CC (capacidades acopladas, sin resistencia de interconexión), igual que el
# PEX de magic de referencia (que tampoco tiene resistencias de cableado).
OPCIONES_KPEX = ["--port-labels", "top", "--blackbox", "true"]


def preparar_gds(gds_in: Path, celda: str, gds_out: Path, sondeos: list | None = None,
                 aplanar_gds: bool = False, obligatorias=None) -> tuple[Path, list[str]]:
    """GDS temporal para kpex (el del repo no se toca), como flatten_osc.py del flujo de magic:
    1) borra las etiquetas de las subceldas: si no, se mezclan en los nombres de red (p. ej. «CLK|X») y, al
       aplanar, pasan a ser puertos;
    2) opcionalmente aplana;
    3) agrega etiquetas de sondeo (VC, VH, VL, SET, RST, …) sobre pistas de la celda superior, para que esas
       redes tengan nombre en el PEX y el banco las pueda medir.
    sondeos: [[nombre, [capa, tipo] del metal, [capa, tipo] del texto, x_um, y_um], …].
    obligatorias: nombres que, si no caen sobre metal, cortan con error (las redes que mide el banco).
    Devuelve (gds, avisos)."""
    obligatorias = {o.upper() for o in (obligatorias if obligatorias is not None else [s[0] for s in sondeos or []])}
    try:
        import klayout.db as kdb
    except ImportError as e:
        raise ErrorProceso("falta el módulo klayout de Python (instalar con setup_entorno.ps1)") from e
    layout = kdb.Layout()
    layout.read(str(gds_in))
    top = layout.cell(celda)
    if top is None:
        raise ErrorProceso(f"la celda «{celda}» no existe en {Path(gds_in).name}")
    for c in layout.each_cell():
        if c.cell_index() == top.cell_index():
            continue
        for li in layout.layer_indexes():
            textos = [s for s in c.shapes(li).each() if s.is_text()]
            for s in textos:
                c.shapes(li).erase(s)
    if aplanar_gds:
        top.flatten(-1, True)
    avisos = []
    for nombre, metal, texto, x, y in (sondeos or []):
        li = layout.find_layer(*metal)
        p = kdb.DPoint(x, y).to_itype(layout.dbu)
        caja = kdb.Region(kdb.Box(p, p).enlarged(1))
        hay = li is not None and not kdb.Region(top.shapes(li)).interacting(caja).is_empty()
        if not hay:
            msg = (f"sondeo {nombre}: no hay metal {metal[0]}/{metal[1]} de la celda superior en ({x}, {y}) µm. "
                   "Si cambió el layout, actualizar «sondeos» en tools/app/celdas/<celda>.json")
            if nombre.upper() in obligatorias:
                raise ErrorProceso(msg)
            avisos.append(msg)
            continue
        top.shapes(layout.layer(*texto)).insert(kdb.DText(nombre, kdb.DTrans(kdb.DVector(x, y))))
    layout.write(str(gds_out))
    return Path(gds_out), avisos


def aplanar(gds_in: Path, celda: str, gds_out: Path) -> Path:
    """Aplana la celda (borrando antes las etiquetas de las subceldas)."""
    return preparar_gds(gds_in, celda, gds_out, None, aplanar_gds=True)[0]


def quitar_islas(netlist: Path) -> list[str]:
    """Borra las capacidades hacia nodos que solo tienen capacidades (metal flotante, p. ej. relleno): sin
    camino de continua, ngspice no encuentra el punto de operación. Mismo criterio que prep_pex.py (magic).
    Devuelve los nodos quitados."""
    from ..tb import lineas_logicas
    lineas = lineas_logicas(Path(netlist).read_text(encoding="utf-8", errors="replace"))
    tipos: dict[str, set] = {}
    puertos_: set[str] = set()
    for ln in lineas:
        t = ln.split()
        if not t or t[0].startswith("*"):
            continue
        if t[0].lower() == ".subckt":
            puertos_.update(x for x in t[2:] if "=" not in x)
            continue
        if t[0][0] in "XxRrCcMmDd":
            sin_param = [x for x in t[1:] if "=" not in x]
            nodos = sin_param[:2] if t[0][0] in "RrCc" else sin_param[:-1]
            for n in nodos:
                tipos.setdefault(n, set()).add(t[0][0].upper())
    islas = {n for n, k in tipos.items() if k == {"C"} and n not in puertos_ and n not in ("0", "VSS", "VDD")}
    if not islas:
        return []
    salida = [f"* quitar_islas (wd_sim): se borraron las C hacia nodos sin camino de continua: {' '.join(sorted(islas))}"]
    for ln in lineas:
        t = ln.split()
        if t and t[0][0] in "Cc" and len(t) > 2 and (t[1] in islas or t[2] in islas):
            continue
        salida.append(ln)
    Path(netlist).write_text("\n".join(salida) + "\n", encoding="utf-8")
    return sorted(islas)


RESISTORES = ("rppd", "rhigh", "rsil")
_SUF = {"f": 1e-15, "p": 1e-12, "n": 1e-9, "u": 1e-6, "m": 1e-3, "k": 1e3, "meg": 1e6, "g": 1e9}


def _num(x: str) -> float:
    m = re.match(r"([-+]?[0-9.]+(?:e[-+]?\d+)?)(meg|[fpnumkg])?", x.strip().lower())
    if not m:
        raise ValueError(x)
    return float(m.group(1)) * _SUF.get(m.group(2) or "", 1.0)


def _meandros(lineas: list[str]) -> dict[tuple, list[int]]:
    """Resistores con meandro (b > 0), agrupados por (modelo, w, b)."""
    grupos: dict[tuple, list[int]] = {}
    for i, ln in enumerate(lineas):
        t = ln.split()
        if not t or t[0][0] not in "Xx":
            continue
        bajos = [x.lower() for x in t]
        mod = next((m for m in RESISTORES if m in bajos), None)
        if not mod:
            continue
        par = {x.split("=", 1)[0].lower(): x.split("=", 1)[1] for x in t if "=" in x}
        try:
            b, w = int(round(_num(par.get("b", "0")))), _num(par["w"])
        except (KeyError, ValueError):
            continue
        if b > 0:
            grupos.setdefault((mod, round(w * 1e9), b), []).append(i)
    return grupos


def ajustar_resistores(netlist_pex: Path, netlist_sch: Path) -> list[str]:
    """El LVS informa el largo de los resistores con meandro (b > 0) en su convención (p. ej. el RT del
    oscilador: l_lvs = 107,175 µm en kpex, 106,875 µm en xschem), no el largo físico de la PCell que usa el
    modelo (104,70 µm, ver make_sch.py). Simularlo tal cual daría R ≈ +2,4 %. Como prep_pex.py del flujo de
    magic, se copian w, l, ps y b del netlist de simulación del esquemático, emparejando por (modelo, w, b) y
    en orden de largo. Si no se puede emparejar, avisa y no toca nada. Devuelve los avisos."""
    from ..tb import lineas_logicas
    pex = lineas_logicas(Path(netlist_pex).read_text(encoding="utf-8", errors="replace"))
    sch = lineas_logicas(Path(netlist_sch).read_text(encoding="utf-8", errors="replace"))
    gp, gs = _meandros(pex), _meandros(sch)
    avisos, cambios = [], {}

    def largo(lineas, i):
        par = {x.split("=", 1)[0].lower(): x.split("=", 1)[1] for x in lineas[i].split() if "=" in x}
        return _num(par.get("l", "0"))

    for clave, ip in gp.items():
        is_ = gs.get(clave, [])
        if len(ip) != len(is_):
            avisos.append(f"{clave[0]} con w={clave[1] / 1000:g} µm y b={clave[2]}: {len(ip)} en el PEX y "
                          f"{len(is_)} en el esquemático; no se ajustó el largo (el LVS lo informa en su "
                          "convención, no el largo físico). Revisar a mano.")
            continue
        for i_p, i_s in zip(sorted(ip, key=lambda i: largo(pex, i)), sorted(is_, key=lambda i: largo(sch, i))):
            tp, ts = pex[i_p].split(), sch[i_s].split()
            k = [x.lower() for x in tp].index(clave[0])
            par_s = {x.split("=", 1)[0].lower(): x.split("=", 1)[1] for x in ts if "=" in x}
            orig = " ".join(x for x in tp[k + 1:] if "=" in x)
            nuevos = [f"{x.split('=', 1)[0]}={par_s[x.split('=', 1)[0].lower()]}"
                      if "=" in x and x.split("=", 1)[0].lower() in ("w", "l", "ps", "b")
                      and x.split("=", 1)[0].lower() in par_s else x for x in tp[k + 1:]]
            nueva = " ".join(tp[:k + 1] + nuevos)
            if nueva != pex[i_p]:
                cambios[i_p] = (nueva, orig)
                avisos.append(f"{clave[0]} {tp[0]}: kpex informó {orig} (convención del LVS); se simula con los "
                              f"parámetros físicos del esquemático (l={par_s.get('l')}), como en el flujo de magic.")
    if cambios:
        salida = []
        for i, ln in enumerate(pex):
            if i in cambios:
                salida.append(f"* ajustar_resistores (wd_sim): parámetros de la PCell del esquemático; kpex daba "
                              f"{cambios[i][1]}")
                salida.append(cambios[i][0])
            else:
                salida.append(ln)
        Path(netlist_pex).write_text("\n".join(salida) + "\n", encoding="utf-8")
    return avisos


def ajustar_rppd(netlist_pex: Path, netlist_sch: Path) -> str:
    """Compatibilidad: ajusta todos los resistores con meandro y une los avisos."""
    return " ".join(ajustar_resistores(netlist_pex, netlist_sch))


def ultimo_lvsdb(carpeta: Path, celda: str) -> Path | None:
    """El .lvsdb.gz más reciente que dejó kpex para esa celda con el GDS preparado por la app
    (<celda>_kpex.gds). Las bases de corridas viejas, sin etiquetas de sondeo, no sirven."""
    cands = sorted(Path(carpeta).glob(f"kpex_run/{celda}_kpex__{celda}/{celda}.lvsdb.gz"),
                   key=lambda p: p.stat().st_mtime, reverse=True)
    return cands[0] if cands else None


def lvs_desactualizado(lvsdb: Path, gds: Path) -> bool:
    """True si el GDS se modificó después de generar la base LVS (el PEX saldría del layout viejo)."""
    try:
        return Path(gds).stat().st_mtime > Path(lvsdb).stat().st_mtime
    except OSError:
        return False


def extraer(cfg, gds: Path, celda: str, esquematico: Path, carpeta: Path, aplanar_gds: bool = False,
            hilos: int = 4, timeout_s: float = 3600, lvsdb: Path | None = None,
            sondeos: list | None = None, netlist_sch: Path | None = None,
            obligatorias=None) -> ResultadoPex:
    """celda: nombre de la celda en el GDS. netlist_sch: netlist de simulación del esquemático (para el ajuste
    de resistores con meandro). obligatorias: sondeos que deben caer sobre metal."""
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    kpex = cfg.kpex()
    if not kpex:
        raise ErrorProceso("kpex no está instalado en el .venv (correr setup_entorno.ps1)")
    env_extra = {}
    if lvsdb is None:
        kl = cfg.klayout_info()
        if not kl["ok"]:
            raise ErrorProceso("El LVS de kpex necesita la aplicación KLayout con Ruby: " + kl["detalle"] +
                               ". Alternativa sin KLayout: usar un .lvsdb.gz de una extracción anterior.")
        env_extra["KPEX_KLAYOUT_EXE"] = kl["ruta"]
    elif not Path(lvsdb).is_file():
        raise ErrorProceso(f"no existe la base LVS: {lvsdb}")

    res = ResultadoPex(ok=False, carpeta=carpeta)
    netlist = carpeta / f"{celda}_pex.spice"
    resultado_json = carpeta / "kpex_result.json"
    for viejo in (netlist, resultado_json):  # que un resultado anterior no pase por el de esta corrida
        if viejo.exists():
            viejo.unlink()
    gds_uso, avisos_prep = preparar_gds(Path(gds), celda, carpeta / f"{celda}_kpex.gds", sondeos or [],
                                        aplanar_gds, obligatorias)
    res.gds_usado = gds_uso
    cmd = [kpex, "extract", "--pdk", "ihp-sg13g2", *OPCIONES_KPEX]
    if lvsdb is None:
        cmd += ["--gds", gds_uso, "--cell", celda]
    else:
        # Copia fuera de kpex_run: kpex nombra la carpeta de la corrida por el archivo de entrada y no debe
        # escribir donde está la base original. El GDS (jerárquico) da las etiquetas de la celda superior.
        import shutil
        copia = carpeta / "lvs_reusado.lvsdb.gz"
        if Path(lvsdb).resolve() != copia.resolve():
            shutil.copy2(lvsdb, copia)
        cmd += ["--lvsdb", copia, "--gds", gds_uso, "--cell", celda]
    if esquematico:   # opcional: kpex lo usa para el orden de puertos y los nombres de dispositivos
        cmd += ["--schematic", esquematico]
    cmd += ["--2.5D", "--out-netlist", netlist, "--out-dir", carpeta / "kpex_run",
            "--out-result", resultado_json, "--tool-version-checks", "warn", "--threads", str(hilos),
            "--log-level", "info"]
    codigo, salida = ejecutar(cmd, cwd=carpeta, timeout=timeout_s, env_extra=env_extra, log=carpeta / "kpex.log")

    info = {}
    if resultado_json.is_file():
        info = json.loads(resultado_json.read_text(encoding="utf-8"))
    res.advertencias = avisos_prep + [str(w) for w in info.get("warnings", [])]
    res.errores = [str(e) for e in info.get("errors", [])]
    if codigo == 0 and netlist.is_file():
        res.ok = True
        res.netlist = netlist
        if netlist_sch is not None:
            try:
                res.advertencias += ajustar_resistores(netlist, netlist_sch)
            except (OSError, KeyError, ValueError) as e:
                res.advertencias.append(f"resistores con meandro: no se pudieron ajustar ({e})")
        islas = quitar_islas(netlist)
        if islas:
            res.advertencias.append(f"wd_sim quitó las capacidades hacia {len(islas)} nodos flotantes "
                                    f"({', '.join(islas)}): sin camino de continua, ngspice no arranca.")
        res.resumen = "Extracción PEX lista (kpex 2.5D" + (", a partir de un LVS previo)." if lvsdb else ").")
    else:
        pista = diagnosticar(salida + " ".join(res.errores))
        etapa = info.get("stage", "desconocida")
        res.resumen = f"La extracción falló en la etapa «{etapa}» (código {codigo}). {pista}".strip()
    return res
