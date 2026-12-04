# setup_entorno.ps1
# Prepara una PC Windows para correr las pruebas de tools\app:
#   1. Python 3.10 o superior (winget si falta)
#   2. Visual Studio Build Tools con la carga de C++ (necesaria para OpenVAF)
#   3. Entorno MSVC en esta sesion (link.exe de MSVC primero en el PATH)
#   4. Verifica ngspice 47 y OpenVAF (no estan en winget: se copian con la carpeta ngspice_y_openvaf)
#   5. .venv con requirements.txt
#   6. Compila los modelos OSDI y corre una prueba de ngspice con un NMOS del PDK.
#   7. KLayout para el LVS de kpex: si no hay uno valido, descarga el .zip oficial de Windows y lo
#      descomprime en tools\app\klayout (portable, no instala nada en el sistema).
#      El PEX con kpex lo corre la app cuando hace falta.
#
# Uso: abrir PowerShell como administrador y ejecutar
#   powershell -ExecutionPolicy Bypass -File "<ruta>\tools\app\setup_entorno.ps1"
# Parametros opcionales:
#   -Forzar        recompila los OSDI aunque ya existan
#   -SinKLayout    no busca ni descarga KLayout (solo simulacion)
#   -KLayoutUrl    otra URL del .zip de KLayout para Windows (por defecto, 0.30.13 de klayout.org: la 0.30.14 no tiene build para Windows)

param(
  [switch]$Forzar,
  [switch]$SinKLayout,
  [string]$KLayoutUrl = 'https://www.klayout.org/downloads/Windows/klayout-0.30.13-win64.zip'
)

$ErrorActionPreference = 'Continue'
$App = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $App
$script:Fallas = @()

function Paso($t)  { Write-Host ""; Write-Host "== $t ==" -ForegroundColor Cyan }
function Bien($t)  { Write-Host "  OK: $t" -ForegroundColor Green }
function Falla($t) { Write-Host "  FALLA: $t" -ForegroundColor Red; $script:Fallas += $t }
function Aviso($t) { Write-Host "  AVISO: $t" -ForegroundColor Yellow; $script:Avisos += $t }
$script:Avisos = @()

function Es-Admin {
  $id = [Security.Principal.WindowsIdentity]::GetCurrent()
  return ([Security.Principal.WindowsPrincipal]$id).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Actualizar-Path {
  $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
}

$ChkPy = "import sys; print(sys.version_info[0]*100+sys.version_info[1])"

function Get-PyLauncher {
  if (Get-Command py -ErrorAction SilentlyContinue) {
    $v = & py -3 -c $ChkPy 2>$null
    if ($LASTEXITCODE -eq 0 -and ([int](@($v)[-1]) -ge 310)) { return ,@('py', '-3') }
  }
  if (Get-Command python -ErrorAction SilentlyContinue) {
    $v = & python -c $ChkPy 2>$null
    if ($LASTEXITCODE -eq 0 -and ([int](@($v)[-1]) -ge 310)) { return ,@('python') }
  }
  return $null
}

# 1. Python
Paso "1/7 Python 3.10 o superior"
$PyCmd = Get-PyLauncher
if (-not $PyCmd) {
  Write-Host "  No encontrado. Instalando Python 3.12 con winget..."
  winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements
  Actualizar-Path
  $PyCmd = Get-PyLauncher
}
if ($PyCmd) { Bien ("Python: " + ($PyCmd -join ' ')) } else { Falla "Python 3.10+ no disponible (reabrir PowerShell y reintentar)" }

# 2. Visual Studio Build Tools con C++
Paso "2/7 Visual Studio Build Tools (carga C++)"
$PFx86   = ${env:ProgramFiles(x86)}
$VsWhere = Join-Path $PFx86 'Microsoft Visual Studio\Installer\vswhere.exe'
$Setup   = Join-Path $PFx86 'Microsoft Visual Studio\Installer\setup.exe'

function Get-VsCpp {
  if (-not (Test-Path $VsWhere)) { return $null }
  return (& $VsWhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath)
}

$VsPath = Get-VsCpp
if ($VsPath) {
  Bien "C++ ya instalado: $VsPath"
} elseif (-not (Es-Admin)) {
  Falla "Falta Build Tools con C++. Volver a ejecutar este script como administrador."
} else {
  $Existe = $null
  if (Test-Path $VsWhere) { $Existe = & $VsWhere -latest -products * -property installationPath }
  if ($Existe -and (Test-Path $Setup)) {
    Write-Host "  Agregando la carga C++ a $Existe ..."
    $args2 = "modify --installPath `"$Existe`" --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended --passive --norestart"
    Start-Process -FilePath $Setup -ArgumentList $args2 -Wait
  } else {
    Write-Host "  Instalando VS 2022 Build Tools con C++ (varios GB, tarda)..."
    winget install -e --id Microsoft.VisualStudio.2022.BuildTools --accept-package-agreements --accept-source-agreements --override "--wait --passive --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended"
  }
  $VsPath = Get-VsCpp
  if ($VsPath) { Bien "C++ instalado: $VsPath" } else { Falla "No se pudo instalar la carga C++ (revisar %TEMP%\dd_setup_*.log)" }
}

# 3. Entorno MSVC en esta sesion
Paso "3/7 Entorno MSVC (link.exe de Visual Studio primero en el PATH)"
if ($VsPath) {
  $VcVars = Join-Path $VsPath 'VC\Auxiliary\Build\vcvars64.bat'
  if (Test-Path $VcVars) {
    cmd /c ('call "' + $VcVars + '" >nul 2>&1 && set') | ForEach-Object {
      if ($_ -match '^([^=]+)=(.*)$') { Set-Item -Path ("env:" + $matches[1]) -Value $matches[2] }
    }
    $link = (Get-Command link.exe -All -ErrorAction SilentlyContinue | Select-Object -First 1).Source
    if ($link -and $link -match 'VC\\Tools\\MSVC') { Bien "link.exe: $link" }
    else { Falla "link.exe de MSVC no quedo primero en el PATH (primero: $link)" }
  } else { Falla "No existe $VcVars" }
} else { Falla "Sin Visual Studio no hay entorno MSVC" }

# 4. Binarios externos
Paso "4/7 Binarios externos: ngspice 47 y OpenVAF"
$Requeridos = @(
  'ngspice_y_openvaf\Spice64\bin\ngspice_con.exe',
  'ngspice_y_openvaf\Spice64\bin\libomp140.x86_64.dll',
  'ngspice_y_openvaf\ngspice-47_dll_64\Spice64_dll\dll-vs\ngspice.dll',
  'ngspice_y_openvaf\openvaf-r.exe'
)
foreach ($r in $Requeridos) {
  if (Test-Path (Join-Path $App $r)) { Bien $r }
  else { Falla "Falta $r (copiar la carpeta ngspice_y_openvaf desde la PC original o desde OneDrive)" }
}

# 5. Entorno Python de la app
Paso "5/7 .venv y paquetes (requirements.txt)"
$VenvDir = Join-Path $App '.venv'
$VenvPy  = Join-Path $VenvDir 'Scripts\python.exe'
$VenvRuns = $false
if (Test-Path $VenvPy) { & $VenvPy -c "import sys" *> $null; $VenvRuns = ($LASTEXITCODE -eq 0) }
if (-not $VenvRuns -and $PyCmd) {
  if (Test-Path $VenvDir) { Remove-Item -Recurse -Force $VenvDir }
  $exe = $PyCmd[0]; $pre = @($PyCmd | Select-Object -Skip 1)
  & $exe @pre -m venv $VenvDir
}
if (Test-Path $VenvPy) {
  & $VenvPy -m pip install --upgrade pip --quiet
  & $VenvPy -m pip install -r (Join-Path $App 'requirements.txt')
  if ($LASTEXITCODE -eq 0) { Bien ".venv listo con requirements.txt" } else { Falla "pip install fallo (ver mensajes arriba)" }
} else { Falla "No se pudo crear .venv" }

# 6. Modelos OSDI y pruebas de humo
Paso "6/7 Modelos OSDI y pruebas de humo"
if ($script:Fallas.Count -gt 0) {
  Falla "Se omite este paso hasta resolver lo anterior"
} else {
  $cmp = @('tests\compilar_osdi.py')
  if ($Forzar) { $cmp += '--forzar' }
  & $VenvPy @cmp
  if ($LASTEXITCODE -ne 0) { Falla "compilar_osdi.py (ver mensajes arriba)" }
  Write-Host "  -- prueba de ngspice con un NMOS del PDK --"
  & $VenvPy tests\prueba_ngspice.py
  if ($LASTEXITCODE -ne 0) { Falla "prueba de ngspice (ver mensajes arriba)" }
}

# 7. KLayout (solo para el PEX)
Paso "7/7 KLayout para el LVS de kpex (solo hace falta para el PEX)"
$ChkKl = "from wd_sim.config import cargar_config; i = cargar_config().klayout_info(); print('OK' if i['ok'] else 'NO'); print(i['detalle'])"
function Estado-KLayout {
  if (-not (Test-Path $VenvPy)) { return @('NO', 'sin .venv') }
  return @(& $VenvPy -c $ChkKl 2>&1)
}
if ($SinKLayout) {
  Aviso "Se omitio KLayout (-SinKLayout). La simulacion funciona; el PEX necesita KLayout o un LVS previo."
} else {
  $kl = Estado-KLayout
  if ($kl[0] -eq 'OK') {
    Bien $kl[1]
  } else {
    Write-Host "  $($kl[1])"
    $Destino = Join-Path $App 'klayout'
    $Zip = Join-Path $env:TEMP ([IO.Path]::GetFileName($KLayoutUrl))
    Write-Host "  Descargando $KLayoutUrl ..."
    try {
      $ProgressPreference = 'SilentlyContinue'
      Invoke-WebRequest -Uri $KLayoutUrl -OutFile $Zip -UseBasicParsing
      New-Item -ItemType Directory -Force -Path $Destino | Out-Null
      Write-Host "  Descomprimiendo en $Destino ..."
      Expand-Archive -Path $Zip -DestinationPath $Destino -Force
      Remove-Item $Zip -Force -ErrorAction SilentlyContinue
      $kl = Estado-KLayout
      if ($kl[0] -eq 'OK') { Bien $kl[1] } else { Aviso "KLayout descargado pero no valido: $($kl[1])" }
    } catch {
      Aviso ("No se pudo descargar KLayout: " + $_.Exception.Message)
      Aviso "Manual: bajar el .zip de Windows 64 bit desde https://www.klayout.de/build.html y descomprimirlo en $Destino"
    }
  }
}

Write-Host ""
if ($script:Avisos.Count -gt 0) {
  Write-Host "Avisos (no impiden simular):" -ForegroundColor Yellow
  $script:Avisos | ForEach-Object { Write-Host "  - $_" }
}
if ($script:Fallas.Count -eq 0) {
  Write-Host "TODO LISTO: entorno verificado." -ForegroundColor Green
} else {
  Write-Host "Quedaron pendientes:" -ForegroundColor Yellow
  $script:Fallas | ForEach-Object { Write-Host "  - $_" }
  exit 1
}
