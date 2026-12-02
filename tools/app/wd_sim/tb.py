"""Banco de simulación armado desde la configuración de la ventana (como un esquemático de LTspice con una
fuente por puerto): esquinas del PDK, netlist del DUT, fuentes/cargas por puerto y un análisis .tran o .dc.

La misma configuración se aplica al esquemático, al PEX y al netlist del LVS, así que las tres corridas
quedan en la misma condición."""
from __future__ import annotations

import os
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

# ---------------------------------------------------------------- netlists

def lineas_logicas(texto: str) -> list[str]:
    """Une las continuaciones «+» de SPICE."""
    out: list[str] = []
    for ln in texto.splitlines():
        if ln.startswith("+") and out:
            out[-1] += " " + ln[1:].strip()
        else:
            out.append(ln)
    return out


def normalizar_xschem(texto: str) -> str:
    """Cuando xschem exporta el esquemático como celda de nivel superior, deja el subcircuito comentado
    («**.subckt nombre puertos» … «**.ends») y sus instancias sueltas. Se descomenta para que sea un
    .subckt normal: si no, el banco tendría la celda dos veces (sus instancias sueltas y X1)."""
    texto = re.sub(r"(?im)^\*\*(\.subckt\b|\.ends\b)", r"\1", texto)
    # Un «.end» suelto (p. ej. en el medio, al concatenar netlists) cortaría la lectura: el banco pone el suyo.
    return re.sub(r"(?im)^[ \t]*\.end[ \t]*$", "* .end (quitado por wd_sim)", texto)


def _leer(p) -> str:
    return normalizar_xschem(Path(p).read_text(encoding="utf-8", errors="replace"))


def subcircuitos(netlist) -> list[tuple[str, list[str]]]:
    """[(nombre, puertos)] de cada .subckt del archivo, en orden."""
    out = []
    for ln in lineas_logicas(_leer(netlist)):
        t = ln.split()
        if len(t) >= 2 and t[0].lower() == ".subckt":
            out.append((t[1], [x for x in t[2:] if "=" not in x]))
    return out


def subckt_principal(netlist, preferido: str = "") -> tuple[str, list[str]]:
    """El subcircuito de la celda: el preferido si está; si no, el que ningún otro instancia (el de arriba)."""
    subs = subcircuitos(netlist)
    if not subs:
        raise ValueError(f"{Path(netlist).name}: no tiene ningún .subckt")
    por_nombre = {n.lower(): (n, p) for n, p in subs}
    if preferido and preferido.lower() in por_nombre:
        return por_nombre[preferido.lower()]
    usados = set()
    for ln in lineas_logicas(_leer(netlist)):
        t = ln.split()
        if t and t[0][0] in "Xx":
            sin = [x for x in t[1:] if "=" not in x]
            if sin:
                usados.add(sin[-1].lower())
    raiz = [s for s in subs if s[0].lower() not in usados]
    return (raiz or subs)[0]


def redes_primer_nivel(netlist, subckt: str) -> list[str]:
    """Redes que aparecen en las líneas del propio .subckt (sin entrar en las subceldas)."""
    dentro, redes = False, []
    for ln in lineas_logicas(_leer(netlist)):
        t = ln.split()
        if not t or t[0].startswith("*"):
            continue
        if t[0].lower() == ".subckt":
            dentro = len(t) > 1 and t[1].lower() == subckt.lower()
            continue
        if t[0].lower() == ".ends":
            dentro = False
            continue
        if dentro and t[0][0].upper() in "XRCMDLV":
            sin = [x for x in t[1:] if "=" not in x]
            nodos = sin[:-1] if t[0][0] in "Xx" else sin[:2] if t[0][0] in "RrCcLlVv" else sin[:-1]
            for n in nodos:
                if re.match(r"^[A-Za-z_][\w.\[\]<>:$|#-]*$", n) and n not in redes:
                    redes.append(n)
    return redes


def direcciones(netlist, subckt: str = "") -> dict[str, str]:
    """Dirección de los puertos del subcircuito ({puerto: I|O|B}) según «*.PININFO» o «*.ipin / *.opin /
    *.iopin» de xschem. Solo se leen las líneas del bloque de ese subcircuito (cada celda declara las suyas)."""
    subckt = subckt or subckt_principal(netlist)[0]
    d, fuera, dentro, en_otro = {}, {}, False, False
    for ln in _leer(netlist).splitlines():
        t = ln.split()
        if not t:
            continue
        if t[0].lower() == ".subckt":
            dentro = len(t) > 1 and t[1].lower() == subckt.lower()
            en_otro = not dentro
            continue
        if t[0].lower() == ".ends":
            dentro = en_otro = False
            continue
        if en_otro:
            continue
        destino = d if dentro else fuera     # fuera de todo .subckt: vale si la celda no declara nada
        clave = t[0].lower()
        if clave == "*.pininfo":
            for x in t[1:]:
                if ":" in x:
                    n, k = x.rsplit(":", 1)
                    destino[n.upper()] = k.upper()
        elif clave in ("*.ipin", "*.opin", "*.iopin") and len(t) > 1:
            for n in t[1:]:
                destino[n.upper()] = {"*.ipin": "I", "*.opin": "O", "*.iopin": "B"}[clave]
    return d or fuera


_SUF = {"f": 1e-15, "p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "m": 1e-3, "k": 1e3, "meg": 1e6, "g": 1e9}


def numero(x: str) -> float:
    """Número SPICE con sufijo (100u, 1.2, 10meg)."""
    m = re.match(r"\s*([-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?)\s*(meg|[fpnuµmkg])?", str(x).lower())
    if not m:
        raise ValueError(f"no es un número SPICE: {x}")
    return float(m.group(1)) * _SUF.get(m.group(2) or "", 1.0)


# ---------------------------------------------------------------- configuración

TIPOS = ["VDD", "GND", "DC", "PULSE", "SIN", "PWL", "Carga C", "Carga R", "Abierto"]
AYUDA_TIPO = {
    "VDD": "Alimentación: vale la VDD de la condición.",
    "GND": "0 V (fuente, para poder ver su corriente).",
    "DC": "Valor en V. Admite {vdd}, p. ej. {vdd/2}.",
    "PULSE": "V1 V2 Tdelay Trise Tfall Ton Tperiod [Ncycles] (como LTspice)",
    "SIN": "Voffset Vamp Freq [Td Theta Phi]",
    "PWL": "t1 v1 t2 v2 …",
    "Carga C": "Capacidad a tierra, p. ej. 10f",
    "Carga R": "Resistencia a tierra, p. ej. 100k",
    "Abierto": "Sin conexión (salida libre).",
}


@dataclass
class Estimulo:
    puerto: str
    tipo: str = "DC"
    valor: str = "0"


@dataclass
class Analisis:
    tipo: str = "tran"           # tran | dc
    # .tran (mismos campos que el diálogo de LTspice)
    tstop: str = "100u"
    tstart: str = "0"
    tmax: str = ""
    arranque: bool = False       # «Start external DC supply voltages at 0V»: rampa de VDD
    t_rampa: str = "20u"
    uic: bool = False            # «Skip initial operating point solution»
    # .dc
    fuente: str = ""             # puerto barrido (su fuente), o VDD
    inicio: str = "0"
    fin: str = "{vdd}"
    paso: str = "1m"
    # qué se guarda: «nivel1» = puertos y redes del primer nivel de la celda (archivos chicos, permite pasos
    # finos en simulaciones largas); «todo» = también los nodos internos de cada subcelda
    guardar: str = "nivel1"
    tpaso: str = ""               # paso de impresión explícito (el zoom de flanco repite el de la corrida original)

    def directiva(self, ngspice: bool = False) -> str:
        """La línea SPICE, como la que LTspice pone en el esquemático. Con ngspice=True, el paso de impresión
        (que LTspice deja en 0) se completa con tstop/1000, porque ngspice no acepta 0."""
        if self.tipo == "dc":
            return f".dc V_{nodo(self.fuente or 'VDD')} {self.inicio} {self.fin} {self.paso}"
        paso = "0"
        if ngspice:
            try:
                paso = self.tpaso or f"{numero(self.tstop) / 1000:.4g}"
            except ValueError:
                paso = "1n"
        partes = [".tran", paso, self.tstop, self.tstart or "0"]
        if self.tmax:
            partes.append(self.tmax)
        elif ngspice and self.uic:
            partes.append(f"{numero(self.tstop) / 1000:.4g}")
        if self.uic:
            partes.append("uic")
        return " ".join(partes)


@dataclass
class Condicion:
    mos: str = "tt"
    res: str = "typ"
    cap: str = "typ"
    dio: str = "tt"
    temp: float = 27
    vdd: float = 1.2


PRESETS = {
    "peor": Condicion("ss", "wcs", "wcs", "ss", -40, 1.08),
    "tipico": Condicion("tt", "typ", "typ", "tt", 27, 1.2),
    "mejor": Condicion("ff", "bcs", "bcs", "ff", 85, 1.32),
}


def estimulos_por_defecto(puertos: list[str], dirs: dict[str, str] | None = None) -> list[Estimulo]:
    """VDD/VSS por nombre; entradas a 0 V; salidas abiertas."""
    dirs = dirs or {}
    out = []
    for p in puertos:
        u = p.upper()
        if re.match(r"^(VDD|VCC|AVDD|DVDD|VPWR)", u):
            out.append(Estimulo(p, "VDD", "{vdd}"))
        elif re.match(r"^(VSS|GND|AVSS|DVSS|VGND|0$)", u):
            out.append(Estimulo(p, "GND", "0"))
        elif dirs.get(u) == "O":
            out.append(Estimulo(p, "Abierto", ""))
        else:
            out.append(Estimulo(p, "DC", "0"))
    return out


# ---------------------------------------------------------------- deck

def _ng(p) -> str:
    return str(p).replace("\\", "/")


def _relativa(p: Path, desde: Path) -> str:
    try:
        return _ng(os.path.relpath(p, desde))
    except ValueError:
        return _ng(p)


def nodo(puerto: str) -> str:
    """Nodo del banco para un puerto (nombre del puerto, en minúsculas y sin caracteres raros)."""
    return re.sub(r"[^A-Za-z0-9_]", "_", puerto).lower()


def instancia(subckt: str, puertos_netlist: list[str], puertos_sch: list[str]) -> tuple[str, dict[str, str]]:
    """Línea X1 para un netlist cuyos puertos pueden incluir extras (sondeos del PEX) o venir en otro orden.
    Cada puerto del esquemático va a su nodo del banco; los extras, a nodos propios (p_<nombre>)."""
    sch_u = {p.upper(): p for p in puertos_sch}
    nodos, mapa = [], {}
    for p in puertos_netlist:
        alias = [a.upper() for a in p.split("|")]
        propio = next((sch_u[a] for a in alias if a in sch_u), None)
        n = nodo(propio) if propio else "p_" + nodo(p)
        nodos.append(n)
        for a in alias:
            mapa[a] = n
    faltan = [p for p in puertos_sch if p.upper() not in mapa]
    if faltan:
        raise ValueError(f"al subcircuito {subckt} le faltan los puertos {faltan} (tiene {puertos_netlist})")
    return f"X1 {' '.join(nodos)} {subckt}", mapa


def _fuente(e: Estimulo, an: Analisis) -> str:
    n = nodo(e.puerto)
    v = (e.valor or "").strip()
    if e.tipo == "VDD":
        if an.tipo == "tran" and an.arranque and not an.uic:
            return f"V_{n} {n} 0 PWL(0 0 {an.t_rampa} {{vdd}})"
        return f"V_{n} {n} 0 {{vdd}}"
    if e.tipo == "GND":
        return f"V_{n} {n} 0 0"
    if e.tipo == "DC":
        return f"V_{n} {n} 0 {v or 0}"
    if e.tipo in ("PULSE", "SIN", "PWL"):
        return f"V_{n} {n} 0 {e.tipo}({v})"
    if e.tipo == "Carga C":
        return f"C_{n} {n} 0 {v or '10f'}"
    if e.tipo == "Carga R":
        return f"R_{n} {n} 0 {v or '1meg'}"
    return f"* {e.puerto}: abierto"


@dataclass
class Config:
    """Todo lo que define una simulación (se guarda por celda en tools/app/celdas/<celda>.json)."""
    sch: str = ""
    netlist: str = ""
    lvs: str = ""
    gds: str = ""
    subckt: str = ""
    condicion: Condicion = field(default_factory=Condicion)
    analisis: Analisis = field(default_factory=Analisis)
    estimulos: list = field(default_factory=list)
    sondeos: list = field(default_factory=list)   # avanzado: etiquetas para nombrar redes del PEX

    def a_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def de_dict(cls, d: dict) -> "Config":
        c = cls(**{k: v for k, v in d.items() if k in ("sch", "netlist", "lvs", "gds", "subckt", "sondeos")})
        c.condicion = _construir(Condicion, d.get("condicion"))
        c.analisis = _construir(Analisis, d.get("analisis"))
        c.estimulos = [_construir(Estimulo, e) for e in d.get("estimulos", []) if isinstance(e, dict) and e.get("puerto")]
        return c


def _construir(clase, d):
    """Instancia el dataclass ignorando claves desconocidas (JSON de una versión vieja o nueva de la app)."""
    from dataclasses import fields
    validos = {f.name for f in fields(clase)}
    return clase(**{k: v for k, v in (d or {}).items() if k in validos})


FUENTES_V = ("VDD", "GND", "DC", "PULSE", "SIN", "PWL")


def fuente_barrido(conf: "Config") -> str:
    """Puerto a barrer en .dc: el elegido si tiene fuente de tensión; si no, la primera entrada DC o la
    alimentación. Error claro si no hay ninguna (ngspice da «Fatal error … not in the circuit»)."""
    con_v = [e.puerto for e in conf.estimulos if e.tipo in FUENTES_V]
    elegido = conf.analisis.fuente
    if elegido:
        if elegido in con_v:
            return elegido
        raise ValueError(f"el barrido DC usa «{elegido}», pero ese puerto no tiene fuente de tensión "
                         f"(es {next((e.tipo for e in conf.estimulos if e.puerto == elegido), 'inexistente')}). "
                         f"Elegí uno de: {', '.join(con_v) or '—'}")
    for tipos in (("DC",), ("VDD",), FUENTES_V):
        for e in conf.estimulos:
            if e.tipo in tipos:
                return e.puerto
    raise ValueError("no hay ningún puerto con fuente de tensión para barrer")


def deck(cfg_app, conf: Config, netlist: Path, puertos_sch: list[str], carpeta: Path, raw: str,
         extra: str = "", control: str = "", tras_run: str = "") -> str:
    """Deck completo para ngspice. Escribe todas las señales en `raw` (formato ASCII).
    extra: líneas que se agregan antes del análisis (p. ej. las .ic del zoom de flanco)."""
    c, an = conf.condicion, conf.analisis
    if an.tipo == "dc":
        from dataclasses import replace
        an = replace(an, fuente=fuente_barrido(conf))
    _, puertos_net = subckt_principal(netlist, conf.subckt)
    x1, _ = instancia(conf.subckt, puertos_net, puertos_sch)
    m = _ng(cfg_app.modelos)
    pre = "\n".join(f"pre_osdi {_relativa(cfg_app.osdi_dir / n, carpeta)}" for n in cfg_app.osdi)
    fuentes = "\n".join(_fuente(e, an) for e in conf.estimulos)
    guardar = ""
    if an.guardar != "todo":
        _, mapa = instancia(conf.subckt, puertos_net, puertos_sch)
        externos = sorted(set(mapa.values()))
        internos = [f"x1.{n.lower()}" for n in redes_primer_nivel(netlist, conf.subckt)
                    if n.upper() not in mapa and n not in ("0",)]
        ramas = [f"v_{nodo(e.puerto)}#branch" for e in conf.estimulos if e.tipo in ("VDD", "GND", "DC", "PULSE",
                                                                                       "SIN", "PWL")]
        guardar = ".save " + " ".join([f"v({n})" for n in externos + internos] + ramas)
    return f"""* {conf.subckt} - {Path(netlist).name} - mos {c.mos}, R {c.res}, C {c.cap}, diodos {c.dio}, {c.temp:g} C, {c.vdd:g} V
.lib "{m}/cornerMOSlv.lib" mos_{c.mos}
.lib "{m}/cornerRES.lib" res_{c.res}
.lib "{m}/cornerCAP.lib" cap_{c.cap}
.lib "{m}/cornerDIO.lib" dio_{c.dio}
.include "{_ng(netlist)}"
.temp {c.temp:g}
.param vdd={c.vdd:g}
.option method=gear maxord=2 reltol=1e-3
{x1}
{fuentes}
{guardar}
{extra}
{an.directiva(ngspice=True)}
.control
{pre}
{control}
run
{tras_run}
set filetype=ascii
write {raw}
.endc
.end
"""
