<#
Owner-local demonstration of the CarAutopsy first-drive shadow calculator (Windows PowerShell 5.1 or 7).
Usage:  .\scripts\shadow_demo.ps1 start -ChronosRoot C:\path\to\chronos-pin-checkout
        .\scripts\shadow_demo.ps1 verify     (pin, inventory, 34 Tesla configurations, one live calculation, acknowledgement refusal)
        .\scripts\shadow_demo.ps1 finance    (live financial matrix against the running engine, about 30 seconds)
        .\scripts\shadow_demo.ps1 stop
Loopback only (127.0.0.1). Shadow data, unverified. Nothing is published or imported.
#>
param([Parameter(Position = 0)][ValidateSet("start", "verify", "finance", "stop")][string]$Action = "start", [string]$ChronosRoot = "", [int]$GatewayPort = 8800, [int]$WebPort = 3199)
$ErrorActionPreference = "Stop"
$Repo = Split-Path -Parent $PSScriptRoot
$Pin = "edab39be54e2eb6d3b26ae64fddb82d298b1e362"
$PidFile = Join-Path $Repo ".shadow\demo.pid"
$Py = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $Py) { throw "Python 3.11+ was not found on PATH." }
function Assert-Prerequisites {
  & $Py -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)"
  if ($LASTEXITCODE -ne 0) { throw "Python 3.11 or newer is required." }
  & $Py -c "import zoneinfo; zoneinfo.ZoneInfo('Europe/Vienna')" 2>$null
  if ($LASTEXITCODE -ne 0) { throw "Python time-zone data is missing: run   $Py -m pip install tzdata" }
  $node = Get-Command node -ErrorAction SilentlyContinue
  if (-not $node) { throw "Node.js was not found on PATH." }
  # --version requires no embedded JavaScript quotes, which PowerShell 5.1 can strip.
  $nodeVersion = (& node --version)
  if ($LASTEXITCODE -ne 0 -or $nodeVersion -notmatch '^v(22|26)\.\d+\.\d+') { throw "Node.js 22 or 26 is required (found $nodeVersion)." }
  if (-not (Test-Path (Join-Path $Repo "apps\web\node_modules"))) { throw "Run once:  cd apps\web ; npm ci" }
}
switch ($Action) {
  "start" {
    Assert-Prerequisites
    if (-not $ChronosRoot) { throw "Pass -ChronosRoot: a clean checkout of CHRONOS commit $Pin" }
    $head = (& git -C $ChronosRoot rev-parse HEAD).Trim()
    if ($head -ne $Pin) { throw "ChronosRoot is at $head, expected the pin $Pin" }
    if ((& git -C $ChronosRoot status --porcelain)) { throw "ChronosRoot is not a clean checkout" }
    foreach ($port in $GatewayPort, $WebPort) { if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) { throw "Port $port is already in use" } }
    New-Item -ItemType Directory -Force (Split-Path $PidFile) | Out-Null
    $p = Start-Process -PassThru -WindowStyle Hidden -FilePath $Py -WorkingDirectory $Repo -RedirectStandardOutput (Join-Path $Repo ".shadow\demo.log") -RedirectStandardError (Join-Path $Repo ".shadow\demo.err.log") `
         -ArgumentList @("scripts\shadow_up.py", "--chronos-root", ('"{0}"' -f $ChronosRoot), "--web", "--gateway-port", $GatewayPort, "--web-port", $WebPort)
    $p.Id | Set-Content $PidFile
    Write-Host "Starting (first start builds the site, about 1-2 minutes). Process $($p.Id)."
    for ($i = 0; $i -lt 120; $i++) { Start-Sleep 3; try { Invoke-WebRequest "http://127.0.0.1:$WebPort/" -UseBasicParsing -TimeoutSec 3 | Out-Null; break } catch { if ($p.HasExited) { throw "The launcher exited; see .shadow\demo.err.log" } } }
    & $Py "scripts\shadow_verify.py" --gateway "http://127.0.0.1:$GatewayPort" --web "http://127.0.0.1:$WebPort"
    if ($LASTEXITCODE -ne 0) { throw "Verification failed: do not use this demo." }
    Write-Host "Open http://127.0.0.1:$WebPort/  (unverified shadow demo; stop with: .\scripts\shadow_demo.ps1 stop)"
  }
  "finance" { & $Py "scripts\shadow_finance_matrix.py" --gateway "http://127.0.0.1:$GatewayPort"; exit $LASTEXITCODE }
  "verify" { & $Py "scripts\shadow_verify.py" --gateway "http://127.0.0.1:$GatewayPort" --web "http://127.0.0.1:$WebPort"; exit $LASTEXITCODE }
  "stop" {
    if (-not (Test-Path $PidFile)) { Write-Host "No demo recorded as started by this script."; return }
    $id = [int](Get-Content $PidFile)
    & taskkill /T /F /PID $id | Out-Null   # only the process tree this script started: launcher, engine and website
    Remove-Item $PidFile
    Write-Host "Stopped."
  }
}
