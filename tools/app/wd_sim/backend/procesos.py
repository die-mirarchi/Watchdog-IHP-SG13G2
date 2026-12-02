"""Ejecución de programas externos (ngspice, KLayout, kpex) en Windows o Linux, con cancelación.

cancelar() mata todos los procesos en curso (con sus hijos: kpex lanza KLayout) y hace que las llamadas
siguientes fallen con «cancelado» hasta que se llame a rearmar(), así una simulación cancelada no sigue con
el paso siguiente (p. ej. simular después de extraer el PEX)."""
from __future__ import annotations

import os
import signal
import subprocess
import threading
from pathlib import Path


class ErrorProceso(RuntimeError):
    """Un programa externo falló o no respondió. El mensaje es para el usuario."""


class Cancelado(ErrorProceso):
    """El usuario canceló."""


_lock = threading.Lock()
_vivos: set[subprocess.Popen] = set()
_cancelado = threading.Event()


def rearmar() -> None:
    """Permite volver a ejecutar después de una cancelación (se llama al empezar cada simulación)."""
    _cancelado.clear()


def cancelado() -> bool:
    return _cancelado.is_set()


def _matar(p: subprocess.Popen) -> None:
    if p.poll() is not None:
        return
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True,
                           creationflags=subprocess.CREATE_NO_WINDOW)
        else:
            os.killpg(os.getpgid(p.pid), signal.SIGKILL)
    except (OSError, ProcessLookupError):
        try:
            p.kill()
        except OSError:
            pass


def cancelar() -> int:
    """Mata los procesos en curso. Devuelve cuántos había."""
    _cancelado.set()
    with _lock:
        vivos = list(_vivos)
    for p in vivos:
        _matar(p)
    return len(vivos)


def ejecutar(cmd: list, cwd: Path | str | None = None, timeout: float | None = None,
             env_extra: dict | None = None, log: Path | str | None = None) -> tuple[int, str]:
    """Corre cmd sin ventana de consola. Devuelve (código de salida, salida combinada)."""
    if _cancelado.is_set():
        raise Cancelado("cancelado")
    entorno = os.environ.copy()
    entorno.update(env_extra or {})
    extra = ({"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt"
             else {"start_new_session": True})
    try:
        p = subprocess.Popen([str(c) for c in cmd], cwd=str(cwd) if cwd else None, env=entorno,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                             text=True, errors="replace", **extra)
    except FileNotFoundError as e:
        raise ErrorProceso(f"no se encontró el programa {cmd[0]}") from e
    with _lock:
        _vivos.add(p)
    try:
        salida, _ = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired as e:
        _matar(p)
        p.communicate()
        raise ErrorProceso(f"el programa superó el tiempo máximo ({timeout:.0f} s)") from e
    finally:
        with _lock:
            _vivos.discard(p)
    salida = salida or ""
    if log:
        Path(log).write_text(salida, encoding="utf-8", errors="replace")
    if _cancelado.is_set():
        raise Cancelado("cancelado")
    return p.returncode, salida
