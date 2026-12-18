@echo off
setlocal EnableExtensions
title FIRST TEN B002 - Austria Demo
cd /d "%~dp0"

where node >nul 2>nul || (echo [FEHLER] Node.js ist nicht installiert. & pause & exit /b 1)
where python >nul 2>nul || (echo [FEHLER] Python ist nicht installiert. & pause & exit /b 1)

if not exist "apps\web\node_modules" (
  echo [1/4] Installiere Web-Abhangigkeiten ...
  pushd apps\web
  call npm install --no-audit --no-fund || (echo [FEHLER] npm install fehlgeschlagen. & popd & pause & exit /b 1)
  popd
) else (
  echo [1/4] Web-Abhangigkeiten vorhanden.
)

echo [2/4] Suche freien Port (bevorzugt 3199) ...
set "PORT="
for %%P in (3199 3200 3201 3202) do (
  powershell -NoProfile -Command "if (-not (Get-NetTCPConnection -LocalPort %%P -State Listen -ErrorAction SilentlyContinue)) { exit 0 } else { exit 7 }"
  if not errorlevel 7 (
    if not defined PORT set "PORT=%%P"
  )
)
if not defined PORT (
  echo [FEHLER] Ports 3199-3202 sind belegt. Bitte einen Dienst beenden.
  pause & exit /b 7
)
set "URL=http://127.0.0.1:%PORT%"
echo      Verwende Port %PORT%.

echo [3/4] Starte Next.js Anwendung ...
if not exist "apps\web\.next\BUILD_ID" (
  echo      Produktions-Build fehlt - erstelle ihn einmalig ...
  pushd apps\web
  call npx next build || (echo [FEHLER] Next.js Build fehlgeschlagen. & popd & pause & exit /b 1)
  popd
)
pushd apps\web
start "FIRST TEN - Next.js (%PORT%)" cmd /c "npx next start -p %PORT%"
popd

echo [4/4] Warte auf Bereitschaft und offne %URL% ...
set "READY="
for /l %%i in (1,1,120) do (
  if not defined READY (
    powershell -NoProfile -Command "try { $r=Invoke-WebRequest -UseBasicParsing '%URL%/api/first-ten/vehicles' -TimeoutSec 3; if($r.StatusCode -eq 200){ exit 0 } } catch { }; exit 1"
    if not errorlevel 1 set "READY=1"
    if not defined READY timeout /t 1 >nul
  )
)
if not defined READY (
  echo [FEHLER] Anwendung ist nicht rechtzeitig bereit geworden. Fenster "FIRST TEN - Next.js" prufen.
  pause & exit /b 1
)

start "" "%URL%"
echo.
echo FIRST TEN lauft unter %URL%  -  Fenster nicht schliessen, solange die App genutzt wird.
timeout /t 5 >nul
exit /b 0
