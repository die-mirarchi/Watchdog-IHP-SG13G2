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
from .tb import Config, fuente_barrido, lineas_logicas, normalizar_xschem, subckt_principal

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
    crudo = Path(conf.netlist).read_text(encoding="utf-8", errors="replace")
    texto = normalizar_xschem(crudo)
    lvs = _es_lvs_xschem(texto)
    if not lvs and texto == crudo:
        return Path(conf.netlist)
    carpeta = carpeta_corridas(cfg_app, conf.subckt) / "sch"
    carpeta.mkdir(parents=True, exist_ok=True)
    salida = carpeta / f"{conf.subckt}_sim.spice"
    out = [f"* {Path(conf.netlist).name} preparado por wd_sim para simular"]
    meandros = []
    for ln in lineas_logicas(texto):
        t = ln.split()
        if lvs and t and not ln.lstrip().startswith("*") and t[0][0] in "MmRrCc":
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
    if lvs:
        avisar(f"El netlist estaba en modo LVS de xschem: lo convertí para simular ({salida.name}).")
    if re.search(r"(?im)^\*\*\.subckt\b", crudo):
        avisar("El netlist trae la celda como nivel superior (**.subckt comentado): la armé como .subckt.")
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
    if conf.analisis.tipo == "dc":   # antes de gastar minutos en el PEX
        try:
            fuente_barrido(conf)
        except ValueError as e:
            raise ErrorProceso(str(e)) from None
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


# ---------------------------------------------------------------- zoom de flanco

def _valores(v: str) -> list[str]:
    return v.replace(",", " ").split()


def desplazar(e, t0: float, an, t1: float = float("inf")):
    try:
        return _desplazar(e, t0, an, t1)
    except (ValueError, IndexError, OverflowError) as ex:
        raise ValueError(f"zoom de flanco: no puedo correr en el tiempo la fuente de {e.puerto} "
                         f"({e.tipo} {e.valor}). Los tiempos tienen que ser números (1n, 2.5u…), no "
                         f"expresiones como {{td}}. Detalle: {ex}") from None


def _desplazar(e, t0: float, an, t1: float = float("inf")):
    """Fuente equivalente para una simulación que arranca en t0 (su t = 0 es el t0 original).
    PULSE y PWL pasan a PWL con los vértices posteriores a t0; SIN corrige fase y amortiguamiento; la
    rampa de VDD («arranque») se trata como PWL."""
    import math
    from .tb import Estimulo, numero
    tipo, v = e.tipo, e.valor
    if tipo == "VDD" and an.tipo == "tran" and an.arranque and not an.uic:
        tipo, v = "PWL", f"0 0 {an.t_rampa} {{vdd}}"
    if tipo not in ("PULSE", "PWL", "SIN"):
        return e
    p = _valores(v)
    if tipo == "SIN":
        vo, va, f = p[0], p[1], numero(p[2])
        td = numero(p[3]) if len(p) > 3 else 0.0
        th = numero(p[4]) if len(p) > 4 else 0.0
        ph = float(p[5]) if len(p) > 5 else 0.0
        if t0 > td:
            dt = t0 - td
            ph += 360.0 * f * dt
            va = f"({va})*{math.exp(-th * dt):.10g}"
            td = 0.0
        else:
            td -= t0
        return Estimulo(e.puerto, "SIN", f"{vo} {va} {f:.10g} {td:.10g} {th:.10g} {ph % 360:.10g}")
    if tipo == "PWL":
        pts = [(numero(p[i]), p[i + 1]) for i in range(0, len(p) - 1, 2)]
    else:   # PULSE V1 V2 TD TR TF PW PER [N]: vértices de los períodos que tocan [t0, t1]
        v1, v2 = p[0], p[1]
        td, tr, tf = (numero(x) for x in (p[2:5] + ["0"] * 3)[:3])
        pw = numero(p[5]) if len(p) > 5 else float("inf")
        per = numero(p[6]) if len(p) > 6 else float("inf")
        n = int(float(p[7])) if len(p) > 7 else None
        pts = [(0.0, v1)]
        if per == float("inf") or per <= 0:
            ks = [0]
        else:
            k0 = max(0, math.floor((t0 - td) / per) - 1)
            if math.isinf(t1):   # sin fin pedido: 10 períodos después de t0 (después la PWL se queda fija)
                t1 = t0 + 10 * per
            k1 = max(k0, math.ceil((t1 - td) / per) + 1)
            if n is not None:
                k1 = min(k1, n - 1)
            ks = range(k0, k1 + 1)
        for k in ks:
            base = td + k * per
            pts += [(base, v1), (base + tr, v2)]
            if pw != float("inf"):
                pts += [(base + tr + pw, v2), (base + tr + pw + tf, v1)]
        pts.sort(key=lambda q: q[0])
    # valor en t0 (los valores pueden ser expresiones como {vdd}: se conserva la del tramo)
    antes = [q for q in pts if q[0] <= t0]
    despues = [q for q in pts if q[0] > t0]
    if not antes:
        inicio = pts[0][1]
    elif not despues or antes[-1][1] == despues[0][1]:
        inicio = antes[-1][1]
    else:   # en medio de un flanco: interpolación con la expresión de ngspice
        (ta, va), (tb, vb) = antes[-1], despues[0]
        a = (t0 - ta) / (tb - ta)
        inicio = f"{{({_sin_llaves(va)})*{1 - a:.10g}+({_sin_llaves(vb)})*{a:.10g}}}"
    nuevos = [f"0 {inicio}"] + [f"{t - t0:.10g} {val}" for t, val in despues]
    if len(nuevos) == 1:   # ngspice evalúa mal una PWL de un solo punto (PWL(0 0) da otro valor en el OP)
        fin = (t1 - t0) if math.isfinite(t1) and t1 > t0 else 1.0
        nuevos.append(f"{2 * fin:.10g} {inicio}")
    return Estimulo(e.puerto, "PWL", " ".join(nuevos))


def _sin_llaves(v: str) -> str:
    v = str(v).strip()
    return v[1:-1] if v.startswith("{") and v.endswith("}") else v


def condiciones_iniciales(ondas: Ondas, excluir: set[str], k: int = -1) -> str:
    """Líneas .ic con la tensión de cada nodo en el punto k (por defecto, el último) de la corrida gruesa. Se excluyen los nodos que
    fijan las fuentes y los internos de los modelos OSDI (no se pueden fijar; se acomodan solos)."""
    lineas = []
    for nombre, y in ondas.datos.items():
        if not nombre.startswith("v(") or "#" in nombre or nombre.startswith("v(n.") or not len(y):
            continue
        nodo_ = nombre[2:-1]
        if nodo_ in excluir:
            continue
        lineas.append(f".ic v({nodo_})={float(y[k]):.9g}")
    return "\n".join(lineas)


def zoom_flanco(cfg_app, conf: Config, t0: float, t1: float, que: list[str], puntos: int = 4000,
                avisar=print, referencia: dict | None = None, margen: float | None = None) -> list[Ondas]:
    """Simula fino solo el tramo [t0 − margen, t1] (margen por defecto: 25 % de la ventana): corrida gruesa
    idéntica a la original hasta el margen, .ic con todas sus tensiones (sin uic: punto de operación con los
    nodos fijos) y corrida fina con las fuentes desplazadas y reltol 1e-4. Devuelve las ondas finas con el eje
    de tiempo absoluto (se superponen con la corrida completa)."""
    import copy
    from .tb import Analisis, nodo
    if conf.analisis.tipo != "tran":
        raise ValueError("el zoom de flanco es para análisis transitorio")
    if not (t1 > t0 > 0):
        raise ValueError("poné el cursor 1 antes del flanco y el cursor 2 después (con t > 0)")
    _, puertos_sch = subckt_principal(conf.netlist, conf.subckt)
    redes = []
    if "Esquemático" in que:
        redes.append(("Esquemático", preparar_sch(cfg_app, conf, avisar)))
    if "PEX" in que:
        redes.append(("PEX", preparar_pex(cfg_app, conf, avisar)))
    if "LVS" in que:
        redes.append(("LVS", preparar_lvs(cfg_app, conf, avisar)))
    carpeta = carpeta_corridas(cfg_app, conf.subckt) / "zoom"
    fijados = {nodo(e.puerto) for e in conf.estimulos if e.tipo in ("VDD", "GND", "DC", "PULSE", "SIN", "PWL")}
    import numpy as np
    from .medidas import eng, eng_rango

    # 1) Corrida gruesa: repite EXACTAMENTE el análisis original (ngspice elige los pasos según tstop; con otro
    #    tstop un oscilador acumula otro error de fase) y se corta con «stop when time > ta», con ta = t0 − margen.
    #    ngspice pone un quiebre en ta: se toma el estado del último punto ≤ ta.
    # 2) Tramo intermedio, solo si ese punto quedó antes de ta: hasta ta exacto con paso moderado.
    # 3) Corrida fina de ta a t1 con paso (t1 − t0)/puntos. El margen [ta, t0] también se muestra.
    # El estado pasa de una etapa a otra con .ic SIN «uic»: ngspice calcula un punto de operación con esos
    # nodos fijos y resuelve solo los nodos internos de los modelos (PSP: gate/source internos). Con «uic»
    # esos nodos internos arrancaban en 0 V: todos los PMOS conducían y todos los NMOS se cortaban durante
    # unos ps, y eso cambiaba el estado del circuito (CLK saltaba de 0 a 0.27 V en 40 fs).
    margen = margen if margen is not None else 0.25 * (t1 - t0)
    ta = max(t0 - margen, t0 / 2)
    paso = (t1 - t0) / puntos
    precision = ".option reltol=1e-4 vntol=1e-7 abstol=1e-13"   # más fino que el 1e-3 de la corrida completa

    def etapa(nombre, red, base, desde, hasta, tmax, ic, sufijo, guardar):
        c2 = copy.deepcopy(base)
        c2.estimulos = [desplazar(e, desde, conf.analisis, hasta) for e in conf.estimulos]
        c2.analisis = Analisis(tipo="tran", tstop=f"{hasta - desde:.12g}", tmax=f"{tmax:.6g}", guardar=guardar)
        o = simular(cfg_app, c2, red, puertos_sch, carpeta, nombre, extra=precision + "\n" + ic, sufijo=sufijo)
        if not o.ok:   # el punto de operación con .ic no convergió: último recurso, «uic»
            avisar(f"Atención ({nombre}): el punto de operación con .ic no convergió; reintento con uic "
                   "(los nodos internos de los transistores arrancan en 0 V y puede haber un salto al inicio).")
            c2.analisis.uic = True
            o = simular(cfg_app, c2, red, puertos_sch, carpeta, nombre, extra=precision + "\n" + ic,
                        sufijo=sufijo + "_uic")
        return o

    def una(nombre, red):
        an = conf.analisis
        ref = (referencia or {}).get(nombre)
        gruesa = copy.deepcopy(conf)
        gruesa.analisis = copy.deepcopy(an)
        gruesa.analisis.tstart = "0"
        gruesa.analisis.guardar = "todo"
        avisar(f"Zoom {nombre}: corrida gruesa hasta {eng(ta, 's', cifras=7)} (cursor 1 − margen)…")
        og = simular(cfg_app, gruesa, red, puertos_sch, carpeta, nombre, sufijo="_hasta_t0",
                     control=f"stop when time > {ta:.15g}")
        if not og.ok:
            og.nota = "corrida gruesa: " + og.nota
            return og
        tol = 0.05 * paso
        k = int(np.searchsorted(og.x, ta + tol, side="right")) - 1     # último punto ≤ ta
        if k < 0:
            og.nota = "la corrida gruesa no llegó al cursor 1"
            og.datos = {}
            return og
        ti = float(og.x[k])
        if ref is not None and ref.ok:
            comunes = [s for s in ref.datos if s in og.datos and s.startswith("v(") and s != ref.eje]
            if comunes:
                # en los puntos de la original (sin interpolarla: entre dos puntos gruesos la recta no es la señal)
                m = (ref.x >= ti * 0.9) & (ref.x <= ti)
                dev = max((float(np.max(np.abs(np.interp(ref.x[m], og.x, og.datos[s]) - ref.datos[s][m])))
                           for s in comunes), default=0.0) if m.any() else 0.0
                if dev > 0.05 * conf.condicion.vdd:
                    avisar(f"Atención ({nombre}): la corrida hasta t0 se aparta {dev * 1e3:.0f} mV de la original "
                           "cerca de t0; el zoom sigue a la corrida hasta t0. ¿Cambiaste la configuración después "
                           "de simular? Volvé a simular la corrida completa.")
        ic = condiciones_iniciales(og, fijados, k)
        estado = {s: float(v[k]) for s, v in og.datos.items() if s.startswith("v(")}
        inicio = ta if abs(ta - ti) <= tol else ti
        if inicio < ta:                                       # 2) tramo intermedio hasta ta exacto
            avisar(f"Zoom {nombre}: tramo de {eng(ta - ti, 's')} hasta el margen…")
            om = etapa(nombre, red, conf, ti, ta, (ta - ti) / puntos, ic, "_tramo", "todo")
            if not om.ok:
                om.nota = "tramo hasta el cursor 1: " + om.nota
                return om
            ic = condiciones_iniciales(om, fijados)
            estado = {s: float(v[-1]) for s, v in om.datos.items() if s.startswith("v(")}
            inicio = ti + float(om.x[-1])
            if abs(inicio - ta) < tol:                        # ngspice cierra en tstop ± algunos fs
                inicio = ta
        avisar(f"Zoom {nombre}: corrida fina {eng_rango(inicio, t1, 's')} con paso máximo de {eng(paso, 's')} "
               f"y reltol 1e-4…")
        of = etapa(nombre, red, conf, inicio, t1, paso, ic, "_zoom", an.guardar)
        if of.ok:
            # control: el primer punto tiene que continuar el estado de la etapa anterior
            saltos = {s: abs(float(of.datos[s][0]) - estado[s]) for s in of.datos
                      if s in estado and s != "v(vdd)" and len(of.datos[s])}
            peor = max(saltos.items(), key=lambda kv: kv[1], default=(None, 0.0))
            if peor[1] > 0.05 * conf.condicion.vdd:
                avisar(f"Atención ({nombre}): al arrancar el zoom {nombre_bonito(peor[0])} salta "
                       f"{peor[1] * 1e3:.0f} mV respecto de la corrida hasta t0: el estado no se conservó del todo.")
            of.datos[of.eje] = of.datos[of.eje] + inicio
        of.etiqueta = f"{nombre} (zoom)"
        return of

    with ThreadPoolExecutor(max_workers=len(redes) or 1) as pool:
        return [f.result() for f in [pool.submit(una, n, r) for n, r in redes]]
