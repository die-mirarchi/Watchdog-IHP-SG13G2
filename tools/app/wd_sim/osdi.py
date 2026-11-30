"""Compilación de los modelos OSDI del PDK con openvaf-r (-D__NGSPICE__). Lo usan la GUI y tests/compilar_osdi.py."""
from __future__ import annotations

from typing import Callable

from .backend import ejecutar, ErrorProceso
from .config import Config

PISTA_LINKER = ("El enlazado falló: en Windows, OpenVAF necesita el linker de Visual Studio (link.exe de MSVC). "
                "Instalar «Build Tools para Visual Studio» con la carga C++ y correr setup_entorno.ps1.")


def compilar(cfg: Config, forzar: bool = False, emitir: Callable[[str], None] = print) -> tuple[int, int]:
    """Compila los seis modelos. Devuelve (correctos, con error). Salta los que ya existen si no se fuerza."""
    exe = cfg.exe("openvaf")
    if not exe:
        raise ErrorProceso("no encuentro openvaf-r (ver la pestaña Configuración o config/entorno.json)")
    fuentes = cfg.ruta(cfg.datos["pdk_verilog_a"])
    salida = cfg.osdi_dir
    salida.mkdir(parents=True, exist_ok=True)
    ok = err = 0
    for nombre, fuente in cfg.osdi.items():
        destino = salida / nombre
        if destino.is_file() and not forzar:
            emitir(f"[ya existe] {nombre}")
            ok += 1
            continue
        if destino.exists():
            destino.unlink()
        codigo, texto = ejecutar([exe, "-D__NGSPICE__", "-o", nombre, fuentes / fuente], cwd=salida,
                                 timeout=900)
        if codigo == 0 and destino.is_file():
            emitir(f"[OK] {nombre}")
            ok += 1
        else:
            err += 1
            emitir(f"[FALLA] {nombre}")
            resto = texto.strip().splitlines()[-6:]
            for linea in resto:
                emitir("    " + linea)
            if "link" in texto.lower() and ("linking" in texto.lower() or "extra operand" in texto.lower()):
                emitir("    → " + PISTA_LINKER)
    return ok, err
