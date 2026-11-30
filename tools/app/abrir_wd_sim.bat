@echo off
rem Abre la app wd_sim con el Python del .venv (no hace falta activarlo).
rem Doble clic en este archivo para abrir la app.
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
if not exist ".venv\Scripts\python.exe" (
  echo Falta el entorno .venv. Correr primero:
  echo   powershell -ExecutionPolicy Bypass -File setup_entorno.ps1
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m wd_sim %*
if errorlevel 1 pause
