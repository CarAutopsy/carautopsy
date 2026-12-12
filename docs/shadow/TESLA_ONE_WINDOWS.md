# Tesla One: owner-local demonstration (Windows or a VM)

Unverified shadow demo on this computer only (127.0.0.1). Every figure is a labelled user assumption, not a quotation. Nothing is published, imported or deployed.

## You need
- Windows 10/11 or a Linux/macOS VM, Python 3.11+, Node.js 22 with npm, Git, Google Chrome or Edge.
- A clean checkout of this repository at the reviewed head, and a clean checkout of CHRONOS at the pin
  `edab39be54e2eb6d3b26ae64fddb82d298b1e362`. The launcher refuses any other commit or a dirty checkout.
- Once: `cd apps\web` then `npm ci`.

## Start (PowerShell, from the repository root)
```powershell
.\scripts\shadow_demo.ps1 start -ChronosRoot C:\path\to\chronos-pin
```
It checks the pin and the ports, builds the shadow pack from `data\inventory\carautopsy.db`, starts the pinned engine, the gateway (8800) and the website (3199), waits until the site answers, then runs `scripts\shadow_verify.py`. Open http://127.0.0.1:3199/ only if every check printed PASS.

Without PowerShell (Linux, macOS, VM shell):
```
python scripts/shadow_up.py --chronos-root /path/to/chronos-pin --web
python scripts/shadow_verify.py
```

## What the verification proves
Engine commit equals the pin; inventory digest equals `e8847e1f9f84186b12075c4ce002b18943617686dbb87ca54c9c2c1ce1dfdebc`; 34 Tesla configurations (33 estimable, 1 blocked) are served; one live calculation (Tesla Model Y Standard RWD, Austria, the recorded FIRST FOUR inputs) returns 30,464.04 EUR total, 634.67 per month, 0.51 per km with all 9 gateway checks; a request without the acknowledgement is refused. The engine and catalogue revision it prints are those the engine reports.

## Stop
```powershell
.\scripts\shadow_demo.ps1 stop
```
It ends only the process tree this script started. If you started the launcher by hand, close that terminal.

## Limits
- Vehicle inputs, above all the unladen weight, are unverified assumptions. The Austrian statutory unladen weight (certificate of conformity mass minus 75 kg) is not established for any configuration, so the motor-related tax is indicative.
- Insurance, maintenance, tyres, inspection and tax come from draft engine country packs and contain unsourced values.
- The German run holds the Austrian vehicle inputs fixed and is a jurisdiction comparison, not a German quotation.
- The PowerShell script has not been run on Windows by its author. Treat the first Windows start as untested and read the `shadow_verify` output.
