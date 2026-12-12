# Tesla One: owner-local demonstration (Windows PC or Hyper-V Ubuntu VM)

Unverified shadow demo on one computer only (127.0.0.1). Every figure is a labelled user assumption, not a quotation. Nothing is published, imported or deployed. The demo needs nothing from any cloud workspace: everything below runs from two Git checkouts on your own machine.

## Execution status of this document
- Linux (`shadow_demo.sh`, bare system Python 3.13, Node 22): start, verify, finance and stop were run end to end by the author.
- Windows PowerShell (`shadow_demo.ps1`): **NOT RUN by the author** (no Windows machine available). Treat the first Windows start as untested and read every `PASS` or `FAIL` line.

## 1. Prerequisites
| | Windows PC | Ubuntu VM |
|---|---|---|
| Git | Git for Windows | `sudo apt install -y git curl` |
| Python 3.11+ (standard library only, no packages) | python.org installer, "Add to PATH" | `sudo apt install -y python3` |
| Windows only | `python -m pip install tzdata` | not needed |
| Node.js 22 or 26 with npm | nodejs.org 22.x or 26.x | `curl -fsSL https://deb.nodesource.com/setup_22.x \| sudo -E bash - ; sudo apt install -y nodejs` |
| Browser | Chrome or Edge | not needed (you view the site from Windows through an SSH tunnel) |

## 2. Get the code (once)
The reviewed head and CHRONOS are two checkouts of the same public repository. Tesla One is on the draft PR #362 branch `feat/first-drive-web-restoration`. Use the exact commit named in the latest receipt on that PR (written `<HEAD>` below) and check it with `git rev-parse HEAD`.

### Windows PowerShell
```powershell
$W = "C:\CarAutopsy"; New-Item -ItemType Directory -Force $W | Out-Null
git clone https://github.com/CarAutopsy/carautopsy.git "$W\carautopsy"
git clone https://github.com/CarAutopsy/carautopsy.git "$W\chronos-pin"
git -C "$W\chronos-pin" checkout --detach edab39be54e2eb6d3b26ae64fddb82d298b1e362
git -C "$W\carautopsy" fetch origin feat/first-drive-web-restoration
git -C "$W\carautopsy" checkout --detach <HEAD>
git -C "$W\carautopsy" rev-parse HEAD                                 # must equal <HEAD> from the receipt
Set-Location "$W\carautopsy\apps\web"; npm ci; Set-Location "$W\carautopsy"
python -m pip install tzdata
```

### Hyper-V Ubuntu VM (from Windows PowerShell, then inside the VM)
```powershell
ssh <user>@<vm-ip>
```
```bash
mkdir -p ~/ca && cd ~/ca
git clone https://github.com/CarAutopsy/carautopsy.git carautopsy
git clone https://github.com/CarAutopsy/carautopsy.git chronos-pin
git -C chronos-pin checkout --detach edab39be54e2eb6d3b26ae64fddb82d298b1e362
git -C carautopsy fetch origin feat/first-drive-web-restoration
git -C carautopsy checkout --detach <HEAD>
git -C carautopsy rev-parse HEAD                                         # must equal <HEAD> from the receipt
(cd carautopsy/apps/web && npm ci)
```

## 3. Start
The launcher compares the CHRONOS checkout's HEAD with the pin and refuses a dirty checkout; it stops if a git command fails. It builds the shadow pack from `data/inventory/carautopsy.db`, starts the pinned engine, the gateway (8800) and the website (3199), waits for the site, then runs `shadow_verify.py`. Open the site only if every line printed `PASS`.

### Windows PowerShell
```powershell
Set-Location C:\CarAutopsy\carautopsy
.\scripts\shadow_demo.ps1 start -ChronosRoot C:\CarAutopsy\chronos-pin
```
If script execution is blocked: `powershell -ExecutionPolicy Bypass -File .\scripts\shadow_demo.ps1 start -ChronosRoot C:\CarAutopsy\chronos-pin`. Then open http://127.0.0.1:3199/

### Ubuntu VM (view from Windows through an SSH tunnel)
In a Windows PowerShell window leave this open (it forwards the VM's loopback port to yours):
```powershell
ssh -L 3199:127.0.0.1:3199 <user>@<vm-ip>
```
In that SSH session:
```bash
cd ~/ca/carautopsy && bash scripts/shadow_demo.sh start ~/ca/chronos-pin
```
Then open http://127.0.0.1:3199/ in the Windows browser. The demo never listens on a non-loopback address.

## 4. Verify (any time while it runs)
```powershell
.\scripts\shadow_demo.ps1 verify      # pin, inventory digest, 34 Tesla configurations, one live calculation, refusal without acknowledgement
.\scripts\shadow_demo.ps1 finance     # 668 financing combinations against the live engine, about 30 seconds
```
VM: `bash scripts/shadow_demo.sh verify` and `bash scripts/shadow_demo.sh finance`.

`verify` checks that the engine commit reported by the service equals the pin and that the reported inventory digest equals `e8847e1f9f84186b12075c4ce002b18943617686dbb87ca54c9c2c1ce1dfdebc`; 34 Tesla research records are served (33 can be estimated once the required inputs are supplied, 1 is blocked; only part of them carry a ledger price, see Limits); one live calculation (Tesla Model Y Standard RWD, Austria, the recorded FIRST FOUR inputs) returns 30,464.04 EUR total, 634.67 per month, 0.51 per km with all 9 gateway checks; a request without the acknowledgement is refused.

`finance` proves: cash and loan scenarios (zero and 100 % residual, zero down payment, zero rate, terms from 1 to 600 months including loans longer than the ownership period, 1/4/10 years, Austria and Germany) are all accepted by the gateway's contract checks and reconcile to the cent against closed-form annuity identities.

## 5. Stop
```powershell
.\scripts\shadow_demo.ps1 stop
```
VM: `bash scripts/shadow_demo.sh stop`. Each attempts to end the process tree its own `start` recorded (launcher, engine, website); check the printed result and that ports 8800 and 3199 are free. If you started the launcher by hand, close that terminal.

## 6. Reports
Each calculation offers a one-page A4 customer summary (print it from the browser with Ctrl+P, paper A4, margins default) and a separate technical audit receipt. Reports live in the gateway's memory, last 200 only, and disappear when the demo stops.

## Limits
- Vehicle inputs, above all the unladen weight, are unverified assumptions. The Austrian statutory unladen weight (certificate of conformity mass minus 75 kg) is not established for any configuration, so the motor-related tax is indicative. The page requires you to acknowledge this and to adopt the inputs as your own.
- Insurance, maintenance, tyres, inspection and tax come from draft engine country packs and contain unsourced values.
- The German run holds the Austrian vehicle inputs fixed and is a jurisdiction comparison, not a German quotation.
- A loan longer than the ownership period is calculated with the outstanding balance settled at the end of ownership from the sale proceeds (the engine's documented settlement). If the proceeds do not cover it, the report states a cash shortfall. Real contracts may add early-repayment fees, insurance or an effective rate that differs from the nominal rate entered; none of these is modelled, and fees must be zero.
- `npm test` in `apps/web` fails on Node 22 (`node --test tests/` treats the folder as a file). This predates Tesla One. The 99 unit tests the author ran on this head pass with `node --test --experimental-strip-types tests/*.test.*`. The browser script defines 34 journeys. Both are author results; the independent receipts are on PR #362.
