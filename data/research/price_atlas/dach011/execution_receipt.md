# DACH-011 execution receipt — German ownership TCO

Research only. Draft PR `feat/dach011-de-ownership` targeting PR #420's branch
(`fix/calibration-tco-integrity`). #420, #432 and #433 are untouched; nothing
was merged, deployed or published, no database/inventory/country pack/engine
pin was changed, and no website code was touched. Both packs remain draft.

- Engine base / PR #420: `b42d8d9347782f9b9f4b104bedde8bb36444d1e7`
- Ledger / PR #432 (read-only replay input): `443fed8fe8f33d35cfe00a02967b704bb8eab41e`
- Reference date: `2026-12-16`

## Replay command

```text
python scripts/dach011_de_ownership_replay.py \
  --ledger-root <LEDGER_ROOT_AT_443fed8f> \
  --engine-root . \
  --as-of 2026-12-16 \
  --expect-ledger-head 443fed8fe8f33d35cfe00a02967b704bb8eab41e \
  --expect-engine-base-head b42d8d9347782f9b9f4b104bedde8bb36444d1e7 \
  --out-dir data/research/price_atlas/dach011
```

The harness (`scripts/dach011_de_ownership_replay.py`, new in this branch)
loads the ledger bridge from the ledger checkout, replays the exact
DACH-010-R1 population through the standard adapter (research mode) and this
engine tree's operating calculation in a subprocess rooted here, then calls
this tree's `ownership_cost` directly. Two independent runs are
byte-identical (all five artifacts and `SHA256SUMS`).

## Mission A — architecture findings

- AT-only guard: `ownership_cost` required `country_pack` literally starting
  `AT@` and EUR (`engine/valuation/depreciation.py`); ledger callers
  (`rosetta_engine_bridge.ownership_plan` / runner, not modified here) also
  gate ownership to AT, which is why this mission's replay is a separate
  cross-worktree harness instead of a ledger change.
- Curves: `data/valuation/default_depreciation_curves.yaml` is
  `status: ASSUMPTION`, `verified: false`, `source: null`, with no market
  applicability stated ("No … market adjustment in v1"). It is therefore
  undocumented for Germany — it may not be silently reused for DE.
- Acquisition/residual: bare EUR amounts, integer cents half-up, resale may
  not exceed acquisition (existing documented contract, preserved).
- One-off taxes: AT `nova_eur` is already inside the operating total; when
  the acquisition price includes it, the engine removes it exactly once from
  running costs. DE pack one-off registration tax is explicitly EUR 0
  (`registration_tax_eur: 0`, `country-packs/DE/taxes.yaml`), so DE results
  carry `nova_eur = 0` and no Austrian NoVA amount ever enters a DE result.
- Existing tests: `tests/test_depreciation.py` (AT curve, NoVA
  double-count, horizon, EUR/pack metadata). Its AT-only pack assertion was
  updated for the new contract: `DE@<version>` moved from "refused" to the
  supported set, while malformed/unsupported packs and non-EUR currencies
  remain refused (assertions expanded, not weakened).

## Missions B/C — implementation (`engine/valuation/depreciation.py`)

- `ownership_cost` accepts well-formed `AT@<version>` and `DE@<version>`
  EUR packs; unknown/malformed/unsupported packs and non-EUR results are
  refused (`AT/EUR or DE/EUR` error). Horizon must equal the TCO inputs
  horizon (existing validation preserved, incl. bool/float refusal).
- Customer resale: an explicitly supplied `resale_value_eur` works for DE
  (`method: user_resale`, "USER ASSUMPTION — NOT VERIFIED"), including an
  explicit customer-provided acquisition price.
- Hypothetical sensitivity: `hypothetical_scenario=True` with an explicit
  resale yields `method: user_resale_hypothetical_scenario`, confidence
  `hypothetical_scenario`, label "HYPOTHETICAL SCENARIO ASSUMPTION — NOT
  VERIFIED; not a market forecast or observed residual value".
- DE curve gate: without a resale value, DE requires a curve set declaring
  `DE` in `applicable_markets`; otherwise fail-closed
  `RESIDUAL_VALUE_REQUIRED`. The default curve file now declares
  `applicable_markets: ["AT"]` (verified: false), so
  `DE_VERIFIED_CURVE_AVAILABLE = false` and DE never silently reuses it.
  AT default-curve behaviour is byte-for-byte the previous behaviour.
- Acquisition provenance: a bare amount proves nothing, so callers attest
  `acquisition_market` / `acquisition_customer_provided`; mismatches are
  `cross-market acquisition reference refused`. The harness additionally
  enforces German-market evidence before calling the engine. Austrian
  prices are never transferred into Germany (51 refusals demonstrated).
- Validation preserved/extended: negative/zero acquisition, negative
  resale, bool/NaN/infinity/non-numeric, resale above acquisition
  (existing contract), invalid horizons — all refused. Half-up cent
  conventions unchanged. Input TCO results are never mutated.
- Operating results unchanged: this branch does not touch
  `scripts/tco_engine.py`, `engine/countries/*` or any country pack.

## Missions D/E — end-to-end replay and financial acceptance

Exact DACH-010-R1 population: 148 pairs (AT 92, DE 56, 124 distinct
`ca_id`, strict/research adapter counts recomputed 12/148).

Operating: 148/148 OK (AT 92, DE 56), max total delta vs DACH-010-R1
**EUR 0.00**, consumption provenance preserved on every row
(measured 12, WLTP fallback 136 from the R1 replay).

Austria: 82 ownership OK preserved exactly (same cents as R1), 10
foreign-reference blocks preserved.

Germany — 51 current-price candidates (verified-local DE price evidence):
primary ownership without a resale input is blocked
`RESIDUAL_VALUE_REQUIRED` ×51 (the additional missing-resale replay), and
each candidate is calculated at 30/40/50% hypothetical residuals:
**51 OK per scenario (153 total)**, all labelled hypothetical, AT curve not
used, `nova_eur = 0` on every row (no NoVA leakage), DE pack retained.

Germany — 5 historical candidates: classified historical, never promoted
to current offers; current ownership blocked ×5
(`CUSTOMER_ACQUISITION_PRICE_REQUIRED` — an explicit customer acquisition
price is the legitimate current path), with separately labelled historical
research scenarios 5 per percentage (15 rows, excluded from the 153
current-price counts).

Financial reconciliation (250 successful ownership calculations: AT 82 +
DE current 153 + DE historical 15): `depreciation = acquisition −
residual`, `ownership = running + depreciation` with the one-off tax
removed exactly once (AT NoVA; DE EUR 0), monthly = ownership/months
half-up (max exact rounding residual 0.5 cent), per-km = ownership/total
distance, operating components unchanged by resale in every row, German
pack retained throughout. Max ownership/component delta **EUR 0.00**,
0 discrepancies over EUR 0.01. Market leaks 0.

Artifacts: `ownership_results.jsonl` (148 landings: AT OK/blocked, DE
primary blocked), `sensitivity_results.jsonl` (168 = 153 current + 15
historical, classified), `financial_reconciliation.jsonl` (250),
`remaining_blockers.jsonl` (66 = AT 10 + DE residual 51 + DE historical
customer-price 5; all ownership-only, operating unaffected).

## Mission F — tests

New `tests/test_dach011_de_ownership.py` (21 tests): DE customer resale,
DE missing-residual refusal, DE hypothetical 30/40/50 labelling, DE curve
only when established, historical isolation gates, Austrian unchanged
ownership (exact known totals), invalid pack/currency, invalid
acquisition/resale/horizon values, foreign-market refusal (engine +
harness), DE ownership without continuous motor power, no duplicate
one-off taxation, no input mutation, deterministic replay, non-publishable
research outputs.

Results (this tree): depreciation + DACH-011 + TCO engine + calibration +
country adapters + known-answer + precision: **138 passed, 156 subtests
passed**. Clean base `b42d8d93` same suites (without the new file):
**117 passed** — the delta is exactly the 21 new tests; no failures on
either side, no assertion weakened (the one AT-only pack assertion was
retargeted to the new supported-pack contract with strictly more refusal
cases). Ledger bridge/replay suites against this engine tree also pass
(87 passed), confirming AT ownership through the ledger runner is unchanged.

## Hashes

```text
c562d61d9c719525f400ae4098509cf33443fd156d8320b0d5042a8ee226508b  financial_reconciliation.jsonl
81396a1bd957c98fd53af52146fc0ddde98bd1d9e275968acef969cc4a8524ef  ownership_results.jsonl
c51f9acf302e92656966ee5e058f2f5b98655de810e3edc5b24dba51a048cbdf  remaining_blockers.jsonl
e00f14fb23a1ea77d271a4286d6dad375d3e3aa41143b83e4eaeb92229586f87  sensitivity_results.jsonl
e47cadbd707c7fcf549249ab71e03fce79d73d90ba366cfaf037bce9c87f5119  summary.json
```

## Remaining blockers

No customer resale values exist in the population (DE primary ownership
stays `RESIDUAL_VALUE_REQUIRED`; hypothetical scenarios are not customer
valuations); no DE-established depreciation curve (default curves are an
AT-only labelled assumption, verified: false); 5 historical DE rows need
an explicit customer acquisition price for current ownership; 10 AT rows
need an AT acquisition price; measured consumption evidence remains
missing for 136 configs (R1 fallback disclosure stands); draft packs —
publication remains disabled.
