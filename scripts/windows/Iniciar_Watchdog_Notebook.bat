@echo off
setlocal
set "ROOT=D:\OneDrive\12.FULGOR\Watchdog_IHP_SG13G2\Watchdog-IHP-SG13G2"
set "WSL=%SystemRoot%\System32\wsl.exe"
if exist "%SystemRoot%\Sysnative\wsl.exe" set "WSL=%SystemRoot%\Sysnative\wsl.exe"
set "PDK=/home/eamtastudent/tesis/Watchdog-IHP-SG13G2/.local/pdks/IHP-Open-PDK"
set "ACTION=shell"
if /i "%~1"=="--check" set "ACTION=check"
if /i "%~1"=="--klayout" set "ACTION=klayout"
if /i "%~1"=="--xschem" set "ACTION=xschem"
echo FULGOR - Watchdog IHP SG13G2
echo /workspace = %ROOT%
echo Para abrir las herramientas escribi xschem ^& o klayout -e ^&
if not exist "%ROOT%\scripts\eda.sh" (
    echo ERROR: Verifica la ruta y la disponibilidad local en OneDrive.
    if "%ACTION%"=="shell" pause
    exit /b 1
)
"%WSL%" -d Ubuntu-24.04 -u eamtastudent --cd "%ROOT%" --exec env WD_PDK=%PDK% bash scripts/eda.sh %ACTION%
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" if "%ACTION%"=="shell" pause
exit /b %RC%
