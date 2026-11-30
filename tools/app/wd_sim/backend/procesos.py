"""Ejecución de programas externos (ngspice, KLayout, kpex) en Windows o Linux, sin WSL."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path


class ErrorProceso(RuntimeError):
    """Un programa externo falló o no respondió. El mensaje es para el usuario."""


def ejecutar(cmd: list, cwd: Path | str | None = None, timeout: float | None = None,
             env_extra: dict | None = None, log: Path | str | None = None) -> tuple[int, str]:
    """Corre cmd sin ventana de consola. Devuelve (código de salida, salida combinada)."""
    entorno = os.environ.copy()
    entorno.update(env_extra or {})
    extra = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}
    try:
        r = subprocess.run([str(c) for c in cmd], cwd=str(cwd) if cwd else None, env=entorno,
                           capture_output=True, text=True, errors="replace", timeout=timeout, **extra)
    except subprocess.TimeoutExpired as e:
        raise ErrorProceso(f"el programa superó el tiempo máximo ({timeout:.0f} s)") from e
    except FileNotFoundError as e:
        raise ErrorProceso(f"no se encontró el programa {cmd[0]}") from e
    salida = (r.stdout or "") + (r.stderr or "")
    if log:
        Path(log).write_text(salida, encoding="utf-8", errors="replace")
    return r.returncode, salida
