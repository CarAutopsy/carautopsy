@echo off
setlocal EnableExtensions
title CarAutopsy - Shadow
cd /d "%~dp0"

echo CarAutopsy - Schattentest starten
echo.

where node >nul 2>nul || (echo [FEHLER] Node.js ist nicht installiert. & pause & exit /b 1)
where py >nul 2>nul || (echo [FEHLER] Python ist nicht installiert. & pause & exit /b 1)
py -3 --version >nul 2>nul || (echo [FEHLER] Python 3 wurde nicht gefunden ^(py -3^). & pause & exit /b 1)

if not exist "apps\web\node_modules" (
  echo [1/5] Installiere Web-Abhangigkeiten ...
  pushd apps\web
  call npm ci --no-audit --no-fund || (echo [FEHLER] npm ci fehlgeschlagen. & popd & pause & exit /b 1)
  popd
) else (
  echo [1/5] Web-Abhangigkeiten vorhanden.
)

set "PIN="
if defined CHRONOS_ROOT if exist "%CHRONOS_ROOT%\." set "PIN=%CHRONOS_ROOT%"
if not defined PIN if exist "..\chronos-pin\." set "PIN=..\chronos-pin"
if not defined PIN (
  echo [FEHLER] Der CHRONOS-Pin fehlt. Bitte neben diesem Projekt anlegen:
  echo    git clone https://github.com/CarAutopsy/carautopsy.git chronos-pin
  echo    git -C chronos-pin fetch origin edab39be54e2eb6d3b26ae64fddb82d298b1e362
  echo    git -C chronos-pin checkout edab39be54e2eb6d3b26ae64fddb82d298b1e362
  echo Alternativ CHRONOS_ROOT auf einen vorhandenen Pin-Checkout setzen.
  pause
  exit /b 1
)
echo [2/5] CHRONOS-Pin: %PIN%

echo [3/5] Suche freie Ports ...
set "PORT="
for %%P in (3199 3200 3201 3202 3203 3204 3205 3206 3207 3208 3209) do (
  if not defined PORT (
    powershell -NoProfile -Command "if (-not (Get-NetTCPConnection -LocalPort %%P -State Listen -ErrorAction SilentlyContinue)) { exit 0 } else { exit 7 }"
    if not errorlevel 7 set "PORT=%%P"
  )
)
if not defined PORT (
  echo [FEHLER] Ports 3199-3209 sind belegt. Bitte einen Dienst beenden.
  pause
  exit /b 7
)
set "GPORT="
for %%P in (8800 8801 8802 8803 8804 8805 8806 8807 8808 8809) do (
  if not defined GPORT (
    powershell -NoProfile -Command "if (-not (Get-NetTCPConnection -LocalPort %%P -State Listen -ErrorAction SilentlyContinue)) { exit 0 } else { exit 7 }"
    if not errorlevel 7 set "GPORT=%%P"
  )
)
if not defined GPORT (
  echo [FEHLER] Ports 8800-8809 sind belegt. Bitte einen Dienst beenden.
  pause
  exit /b 7
)
set "URL=http://127.0.0.1:%PORT%"
echo      Web: %URL%   Gateway: http://127.0.0.1:%GPORT%/health

echo [4/5] Starte den Shadow-Stack in einem eigenen Fenster ...
start "CarAutopsy - Shadow (%PORT%)" py -3 scripts\shadow_up.py --chronos-root "%PIN%" --web --web-port %PORT% --gateway-port %GPORT%
if errorlevel 1 (echo [FEHLER] Der Shadow-Stack konnte nicht gestartet werden. & pause & exit /b 1)

echo [5/5] Warte auf %URL% und offne den Browser ...
powershell -NoProfile -Command "$u='%URL%/'; for($i=0;$i -lt 600;$i++){ try { $r=Invoke-WebRequest -UseBasicParsing $u -TimeoutSec 3; if($r.StatusCode -eq 200){ exit 0 } } catch { }; Start-Sleep -Seconds 1 }; exit 1"
if errorlevel 1 (
  echo [FEHLER] Anwendung ist nicht rechtzeitig bereit geworden. Fenster "CarAutopsy - Shadow" prufen.
  pause
  exit /b 1
)

start "" "%URL%"
echo.
echo CarAutopsy lauft unter %URL%  -  Fenster nicht schliessen, solange die App genutzt wird.
ping -n 6 127.0.0.1 >nul
exit /b 0
