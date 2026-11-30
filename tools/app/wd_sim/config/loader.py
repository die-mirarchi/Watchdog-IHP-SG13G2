"""Configuración portable: rutas relativas a tools/app, overrides por PC y validación de esquinas y binarios."""
from __future__ import annotations

import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


APP = Path(__file__).resolve().parents[2]          # tools/app
REPO = APP.parents[1]                              # raíz del repo
SISTEMA = "windows" if platform.system() == "Windows" else "linux"

# Esquinas válidas por tipo de dispositivo. Cada una corresponde a una sección .LIB del PDK.
ESQUINAS = {
    "mos": (["tt", "ss", "ff"], "cornerMOSlv.lib", "mos_"),
    "res": (["typ", "wcs", "bcs"], "cornerRES.lib", "res_"),
    "cap": (["typ", "wcs", "bcs"], "cornerCAP.lib", "cap_"),
    "dio": (["tt", "ss", "ff"], "cornerDIO.lib", "dio_"),
}

VARIABLES = {"ngspice": "WD_NGSPICE", "klayout": "WD_KLAYOUT", "xschem": "WD_XSCHEM",
             "openvaf": "WD_OPENVAF"}

# KLayout: kpex lo usa solo para el LVS (script Ruby). El módulo klayout de Python no trae Ruby.
KLAYOUT_MIN = (0, 30, 3)           # mínimo que exige kpex 0.12 (extracción de resistencias)
KLAYOUT_RECOMENDADO = (0, 30, 14)  # kpex avisa por debajo (0.30.14 conserva toda la geometría de terminales)
KLAYOUT_LOCAL = "klayout"          # carpeta portable dentro de tools/app (el .zip de Windows descomprimido)
NOMBRES_KLAYOUT = ("klayout_app.exe", "klayout.exe") if SISTEMA == "windows" else ("klayout",)


def _version(texto: str) -> tuple[int, int, int] | None:
    m = re.search(r"KLayout\s+(\d+)\.(\d+)(?:\.(\d+))?", texto)
    return (int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)) if m else None


def _txt_version(v: tuple[int, int, int]) -> str:
    return ".".join(map(str, v))


def _correr(cmd: list[str], timeout: float) -> str:
    banderas = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=timeout, stdin=subprocess.DEVNULL, creationflags=banderas)
        return (r.stdout or "") + (r.stderr or "")
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"ERROR {e}"


def _fusionar(base: dict, extra: dict) -> dict:
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _fusionar(base[k], v)
        else:
            base[k] = v
    return base


class Config:
    """Rutas y herramientas de esta PC. Todas las rutas relativas se resuelven desde tools/app."""

    def __init__(self, datos: dict, archivos: list[Path]):
        self.datos = datos
        self.archivos = archivos

    # --- rutas
    def ruta(self, rel: str | Path) -> Path:
        p = Path(rel)
        return p if p.is_absolute() else (APP / p).resolve()

    @property
    def pdk(self) -> Path:
        if os.environ.get("WD_PDK"):
            return Path(os.environ["WD_PDK"])
        return self.ruta(self.datos["pdk_raiz"])

    @property
    def modelos(self) -> Path:
        return self.pdk / "libs.tech" / "ngspice" / "models"

    @property
    def osdi_dir(self) -> Path:
        if os.environ.get("WD_OSDI"):
            return Path(os.environ["WD_OSDI"])
        return self.ruta(self.datos["osdi_dir"])

    @property
    def osdi(self) -> dict:
        return self.datos["osdi"]

    @property
    def carpeta_corridas(self) -> Path:
        return self.ruta(self.datos.get("carpeta_corridas", "corridas"))


    # --- ejecutables
    def exe(self, clave: str) -> str | None:
        """Ruta del ejecutable o None si no está. Busca primero la variable de entorno, después la config y el PATH."""
        if clave == "klayout":
            return self.klayout()
        cand = os.environ.get(VARIABLES.get(clave, ""), "") or self.datos.get(clave, {}).get(SISTEMA, "")
        if not cand:
            return None
        p = Path(cand)
        if not p.is_absolute():
            p = self.ruta(cand)
        if p.is_file():
            return str(p)
        return shutil.which(cand)

    def klayout(self) -> str | None:
        """KLayout para el LVS de kpex. Orden: WD_KLAYOUT, config, carpeta portable tools/app/klayout,
        PATH y lugares de instalación habituales de Windows."""
        cands: list[str] = []
        for c in (os.environ.get("WD_KLAYOUT", ""), self.datos.get("klayout", {}).get(SISTEMA, "")):
            if c:
                cands.append(c)
        for c in cands:
            p = Path(c) if Path(c).is_absolute() else self.ruta(c)
            if p.is_dir():
                encontrado = self._buscar_en(p)
                if encontrado:
                    return encontrado
            elif p.is_file():
                return str(p)
            elif shutil.which(c):
                return shutil.which(c)
        local = self._buscar_en(self.ruta(KLAYOUT_LOCAL))
        if local:
            return local
        for nombre in ("klayout_app", "klayout"):
            if shutil.which(nombre):
                return shutil.which(nombre)
        if SISTEMA == "windows":
            for var in ("APPDATA", "ProgramFiles", "LOCALAPPDATA", "ProgramFiles(x86)"):
                base = os.environ.get(var)
                if not base:
                    continue
                for sub in ("KLayout", os.path.join("Programs", "KLayout")):
                    encontrado = self._buscar_en(Path(base) / sub, profundidad=0)
                    if encontrado:
                        return encontrado
        return None

    @staticmethod
    def _buscar_en(carpeta: Path, profundidad: int = 2) -> str | None:
        """Busca el ejecutable de KLayout en la carpeta y hasta `profundidad` niveles abajo
        (el .zip de Windows se descomprime dentro de una subcarpeta klayout-0.30.x-win64)."""
        if not carpeta.is_dir():
            return None
        niveles = [carpeta]
        for _ in range(profundidad + 1):
            siguientes = []
            for d in niveles:
                for nombre in NOMBRES_KLAYOUT:
                    if (d / nombre).is_file():
                        return str(d / nombre)
                try:
                    siguientes += sorted(x for x in d.iterdir() if x.is_dir())
                except OSError:
                    pass
            niveles = siguientes
        return None

    def klayout_info(self, ruta: str | None = None) -> dict:
        """Versión y soporte de Ruby del KLayout encontrado. El resultado se guarda en
        corridas/.klayout_check.json (por ruta, tamaño y fecha) para no repetir la prueba."""
        ruta = ruta or self.klayout()
        info = {"ruta": ruta, "version": None, "ruby": False, "ok": False, "detalle": ""}
        if not ruta:
            info["detalle"] = ("no encontrado. Correr setup_entorno.ps1 (lo descarga en tools\\app\\klayout) o "
                               "descomprimir el .zip oficial de KLayout para Windows en tools\\app\\klayout")
            return info
        try:
            st = Path(ruta).stat()
            clave = f"{Path(ruta).resolve()}|{st.st_size}|{int(st.st_mtime)}"
        except OSError:
            clave = ruta
        cache = self.carpeta_corridas / ".klayout_check.json"
        try:
            guardado = json.loads(cache.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            guardado = {}
        if clave in guardado:
            datos = guardado[clave]
        else:
            ver = _version(_correr([ruta, "-v"], 60))
            with tempfile.TemporaryDirectory() as tmp:
                rb = Path(tmp) / "wd_ruby.rb"
                rb.write_text('puts "WD_RUBY_OK #{RUBY_VERSION}"\n', encoding="utf-8")
                salida = _correr([ruta, "-b", "-r", str(rb)], 120)
            m = re.search(r"WD_RUBY_OK\s+(\S+)", salida)
            datos = {"version": list(ver) if ver else None, "ruby": m.group(1) if m else ""}
            if ver:  # solo se guarda si KLayout respondió
                guardado[clave] = datos
                try:
                    cache.parent.mkdir(parents=True, exist_ok=True)
                    cache.write_text(json.dumps(guardado, indent=1), encoding="utf-8")
                except OSError:
                    pass
        ver = tuple(datos["version"]) if datos["version"] else None
        info["version"], info["ruby"] = ver, bool(datos["ruby"])
        if not ver:
            info["detalle"] = f"{ruta}: no respondió a «-v» (¿es un ejecutable de KLayout?)"
        elif ver < KLAYOUT_MIN:
            info["detalle"] = (f"{ruta}: versión {_txt_version(ver)}; kpex necesita ≥ {_txt_version(KLAYOUT_MIN)} "
                               f"(recomendada ≥ {_txt_version(KLAYOUT_RECOMENDADO)})")
        elif not info["ruby"]:
            info["detalle"] = (f"{ruta}: KLayout {_txt_version(ver)} sin intérprete Ruby; el LVS de kpex es un "
                               "script Ruby. Usar el KLayout oficial de klayout.de (.zip o instalador)")
        else:
            info["ok"] = True
            extra = "" if ver >= KLAYOUT_RECOMENDADO else f" (se recomienda ≥ {_txt_version(KLAYOUT_RECOMENDADO)})"
            info["detalle"] = f"{ruta} · KLayout {_txt_version(ver)} · Ruby {datos['ruby']}{extra}"
        return info

    def kpex(self) -> str | None:
        """kpex se instala en el .venv de la app (Scripts\\ en Windows, bin/ en Linux)."""
        carpeta = Path(sys.executable).parent
        for nombre in ("kpex.exe", "kpex"):
            if (carpeta / nombre).is_file():
                return str(carpeta / nombre)
        return shutil.which("kpex")

    # --- validación
    def secciones_corner(self, tipo: str) -> set[str]:
        _, archivo, _ = ESQUINAS[tipo]
        texto = (self.modelos / archivo).read_text(encoding="latin-1")
        return {m.group(1).lower() for m in re.finditer(r"^\s*\.LIB\s+(\S+)", texto, re.I | re.M)}

    def validar_esquinas(self, cond: dict) -> list[str]:
        errores = []
        for tipo, (validas, _, prefijo) in ESQUINAS.items():
            valor = str(cond.get(tipo, "")).lower()
            if valor not in validas:
                errores.append(f"Esquina de {tipo} «{valor}» no existe. Opciones: {', '.join(validas)}.")
                continue
            if prefijo + valor not in self.secciones_corner(tipo):
                errores.append(f"El PDK no tiene la sección {prefijo + valor} en {ESQUINAS[tipo][1]}.")
        return errores

    def estado(self, probar_klayout: bool = True) -> list[tuple[str, bool, str]]:
        """Lista (nombre, ok, detalle) para la pestaña Configuración y para la validación previa.
        probar_klayout=False solo mira si el ejecutable existe (no lo ejecuta)."""
        filas = []
        ng = self.exe("ngspice")
        filas.append(("ngspice", bool(ng), ng or "no encontrado (ver config/entorno.json o WD_NGSPICE)"))
        for lib in [v[1] for v in ESQUINAS.values()]:
            ok = (self.modelos / lib).is_file()
            filas.append((f"PDK: {lib}", ok, str(self.modelos / lib) if ok else "falta el archivo del PDK"))
        faltan = [n for n in self.osdi if not (self.osdi_dir / n).is_file()]
        filas.append(("Modelos OSDI", not faltan,
                      "todos presentes" if not faltan else f"faltan: {', '.join(faltan)} (correr compilar_osdi)"))
        if probar_klayout:
            kl = self.klayout_info()
            filas.append(("KLayout (LVS de kpex, necesario para el PEX)", kl["ok"], kl["detalle"]))
        else:
            ruta = self.klayout()
            filas.append(("KLayout (LVS de kpex, necesario para el PEX)", bool(ruta), ruta or "no encontrado"))
        kp = self.kpex()
        filas.append(("kpex", bool(kp), kp or "no instalado en el .venv (correr setup_entorno.ps1)"))
        xs = self.exe("xschem")
        filas.append(("xschem (opcional, para exportar .sch)", bool(xs), xs or "no configurado"))
        return filas


def cargar_config() -> Config:
    base = APP / "config" / "entorno.json"
    datos = json.loads(base.read_text(encoding="utf-8"))
    archivos = [base]
    local = APP / "config" / "entorno.local.json"
    if local.is_file():
        datos = _fusionar(datos, json.loads(local.read_text(encoding="utf-8")))
        archivos.append(local)
    return Config(datos, archivos)
