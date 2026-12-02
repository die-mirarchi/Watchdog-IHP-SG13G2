"""Corre ngspice para una configuración y devuelve las formas de onda (lectura del .raw ASCII).
Caché: si el deck no cambió y el .raw existe, no se vuelve a simular."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .backend import ejecutar, ErrorProceso
from .tb import Config, deck

TIMEOUT_S = 1800.0


@dataclass
class Ondas:
    etiqueta: str                 # «Esquemático», «PEX», «LVS»
    eje: str = ""                 # time | v-sweep …
    datos: dict = field(default_factory=dict)   # nombre → np.array (nombres en minúsculas, como ngspice)
    log: Path | None = None
    nota: str = ""
    desde_cache: bool = False
    firma: str = ""               # huella del deck sin .control: misma firma = misma trayectoria

    @property
    def ok(self) -> bool:
        return bool(self.datos)

    @property
    def x(self) -> np.ndarray:
        return self.datos.get(self.eje, np.array([]))

    def senales(self) -> list[str]:
        return [k for k in self.datos if k != self.eje]


def leer_raw(ruta: Path) -> tuple[str, dict]:
    """Archivo .raw ASCII de ngspice (un solo plot). Devuelve (variable del eje x, {nombre: datos})."""
    lineas = Path(ruta).read_text(encoding="utf-8", errors="replace").splitlines()
    nvars = npts = 0
    nombres: list[str] = []
    i = 0
    while i < len(lineas):
        ln = lineas[i]
        bajo = ln.lower()
        if bajo.startswith("no. variables:"):
            nvars = int(ln.split(":")[1])
        elif bajo.startswith("no. points:"):
            npts = int(ln.split(":")[1])
        elif bajo.startswith("variables:"):
            for k in range(nvars):
                partes = lineas[i + 1 + k].split()
                nombres.append(partes[1].lower())
            i += nvars
        elif bajo.startswith("values:"):
            i += 1
            break
        i += 1
    vals = np.full((npts, nvars), np.nan)
    p = -1
    j = 0
    for ln in lineas[i:]:
        t = ln.split()
        if not t:
            continue
        if j == 0:
            p = int(t[0])
            if p >= npts:
                break
            t = t[1:]
        if t:
            vals[p, j] = float(t[0].split(",")[0])
            j += 1
            if j == nvars:
                j = 0
    n = p + 1 if j == 0 else p
    datos = {nombre: vals[:max(n, 0), k] for k, nombre in enumerate(nombres)}
    return (nombres[0] if nombres else ""), datos


def simular(cfg_app, conf: Config, netlist: Path, puertos_sch: list[str], carpeta: Path,
            etiqueta: str, extra: str = "", sufijo: str = "", control: str = "", tras_run: str = "") -> Ondas:
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    corto = {"Esquemático": "sch", "PEX": "pex", "LVS": "lvs"}.get(etiqueta, etiqueta)
    base = f"{conf.subckt}_{corto}{sufijo}"   # nombres de archivo sin acentos (ngspice en Windows)
    raw = f"{base}.raw"
    texto = deck(cfg_app, conf, Path(netlist), puertos_sch, carpeta, raw, extra, control, tras_run)
    # La huella incluye el netlist y la fecha/tamaño de los OSDI y librerías de esquina: si se recompilan los
    # modelos o cambia el PDK, se vuelve a simular (idea tomada de WatchdogLab).
    modelos = [cfg_app.osdi_dir / n for n in cfg_app.osdi] + sorted(Path(cfg_app.modelos).glob("corner*.lib"))
    sellos = "".join(f"{m.name}:{m.stat().st_size}:{int(m.stat().st_mtime)};" for m in modelos if m.is_file())
    huella = hashlib.sha256((texto + sellos + Path(netlist).read_text(encoding="utf-8", errors="replace"))
                            .encode()).hexdigest()
    cir, log, marca = carpeta / f"{base}.cir", carpeta / f"{base}.log", carpeta / f"{base}.huella"
    res = Ondas(etiqueta=etiqueta, log=log, firma=hashlib.sha256(texto.split(".control")[0].encode()).hexdigest())
    errores: list[str] = []
    if (carpeta / raw).is_file() and marca.is_file() and marca.read_text() == huella:
        res.desde_cache = True
    else:
        ng = cfg_app.exe("ngspice")
        if not ng:
            raise ErrorProceso("no encuentro ngspice (ver Configuración)")
        (carpeta / raw).unlink(missing_ok=True)
        cir.write_text(texto, encoding="utf-8")
        _, salida = ejecutar([ng, "-b", cir], cwd=carpeta, timeout=TIMEOUT_S, log=log)
        errores = [l.strip() for l in salida.splitlines() if "error" in l.lower()][:5]
        if not (carpeta / raw).is_file():
            res.nota = "ngspice no terminó. " + (" | ".join(errores) or f"Ver {log.name}")
            return res
        if any("fatal" in l.lower() for l in errores):
            res.nota = "ngspice: " + " | ".join(errores)
            return res
    res.eje, res.datos = leer_raw(carpeta / raw)
    # Si el análisis no corrió, ngspice igual escribe el plot «constants» (eje «yes»): no es un resultado.
    if res.eje != "time" and "sweep" not in res.eje:   # .tran: time; .dc: v(v-sweep)
        res.datos = {}
        res.desde_cache = False
        marca.unlink(missing_ok=True)
        res.nota = f"ngspice no produjo el análisis (ver {log.name})" + (": " + " | ".join(errores) if errores else "")
        return res
    if not res.datos:
        res.nota = f"el .raw está vacío (ver {log.name})"
        return res
    if not res.desde_cache:
        marca.write_text(huella)
    return res
