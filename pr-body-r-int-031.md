# R-INT-031 — Renault 5 E-Tech: canonical trims and official AT prices

The owner supplied the official AT price list (Renault Österreich Preisliste Renault 5
E-Tech, unverbindlich empfohlener Verkaufspreis, supplied by the owner 2026-12-14;
confidence **verified**, needs_research=false; brutto inkl. 20 % USt, NoVA-Satz 0 %; zzgl.
€ 350 netto Auslieferungspauschale, not included). The ledger had held 13 overlapping R5
rows (garbled trim names, duplicate hardware, only one row with a proper list price).

## What changed
- **Canonical trims** (`scripts/consolidate_vehicle_inventory.py` + digest
  `data/inventory/rosetta_r_int_031_digest.json`): the 13 overlapping R5 rows fold into
  exactly five canonical MY2026 BEV FWD trims named "<Trim> 120 PS urban range" /
  "<Trim> 150 PS comfort range". Every old config_id is kept in the survivor's
  `merged_from` (JSON and SQLite `merged_from_json`), so no id is lost.
- **Iconic Five and Roland Garros** are created with the Techno 150 hardware values, marked
  `inferred:sibling_hardware:renault.r5.techno-150-ps-comfort-range.fwd.my2026.bev`
  (confidence `inferred`, flagged needs_research). Where the folded Roland Garros atlas row
  already carried the same value from its own source (e.g. GVW 1920 kg, verified), the
  stronger own provenance is kept.
- **Specs per hardware**: own weight, GVW, WLTP consumption/range and continuous power are
  shared across the trims of the same hardware (40 kWh urban: 1381/1865 kg, 14.1 kWh/100 km,
  315 km, 78 kW continuous; 52 kWh comfort: 1524/1920 kg, 14.2 kWh/100 km, 430 km, 78 kW
  continuous). Verified values are untouched.
- **Prices**: one AT `market_observation` per trim with the brutto price, date 2026-12,
  basis `list`, source `R-INT-031` (the owner-supplied price list). Older/weaker R5 AT
  observations stay in the ledger as history, marked `superseded_by: R-INT-031`; the DE
  observations are untouched.
- **Summary truthfulness**: `summary.unique_configurations` now reports the final count
  after every fold (same rule as the R-INT-030 console fix); it had drifted from the
  produced artifact (1798 snapshot vs 1795 rows).
- **Scenario target**: the R-INT-009 "Renault 5 E-Tech Techno (AT)" TCO scenario follows the
  surviving canonical Techno 150 row (same hardware, same AT list price).
- **Re-pin**: `scripts/shadow_verify.py` `INVENTORY` = sha256 of the rebuilt
  `data/inventory/carautopsy.db`.

## Results
| metric | value |
|---|---|
| CONFIGS before → after | **1795 → 1787** (13 R5 rows folded into 5 canonical trims) |
| R5 trims | Evolution 120 / Techno 120 / Techno 150 / Iconic Five 150 / Roland Garros 150 |
| AT prices (brutto, 2026-12, list) | 27,590 / 29,690 / 32,690 / 34,890 / 36,590 EUR |
| old R5 ids resolvable | 13 of 13 via `merged_from` |
| full suite | see Tests section |
| shadow_verify | see Verification section |
| journeys | see Verification section |

## Safety
- No `config_id` lost: all 13 folded ids resolve via `merged_from` (JSON mirrors SQLite).
- No verified value changed outside the R5 consolidation; the verified catalog/atlas values
  survive on the canonical rows (Techno 150: own 1524 / GVW 1920 verified; Roland Garros GVW
  1920 verified from its own atlas row).
- Tesla baseline intact: **26** cars, one config_id per car; FIRST-03 Austria still
  reproduces 30,464.04.
- JSON and SQLite agree (configurations, market_observations, conflicts, quarantine).

## Tests
`tests/test_r_int_031.py` (10 tests): exactly five visible R5 trims with the five
owner-verified prices (one current AT list observation per trim, older ones superseded),
canonical identity (MY2026/BEV/FWD/hatchback), every old R5 config_id resolves in JSON and
SQLite, specs shared per hardware, Iconic Five/Roland Garros carry the Techno 150 hardware
marked inferred_from_sibling, verified values kept, Tesla baseline intact.
Snapshot tests updated for the fold: `test_r_int_022` (market-status None bucket 1763 →
1755), `test_r_int_023` (Renault per-make delta 8 → 0), `test_r_int_024`/`test_r_int_016`
(old R5 ids resolved via `merged_from`), `test_r_int_026` (ledger total 1787),
`test_r_int_028`/`test_r_int_029` (baseline ids resolved via `merged_from`, verified-field
count 311 → 308 — duplicate verified pairs of folded rows consolidate onto the survivors),
`test_r_int_009_tco_and_catalog` (scenario target id), web `tco-comparator`/`ux-polish`
(scenario id).

## Pre-existing failures (not caused by this branch)
- `tests/test_roadworthy_readiness.py::test_adapter_accepts_renault_5_record` (adapter
  finding `offers.0.country`, `offers.0.currency` — documented in
  `docs/shadow/FIRST_DRIVE.md`, fails on the clean base as well).

## Verification
See the task report line: shadow_verify and the 34 first-drive journeys run once against
the rebuilt stack (gateway 8795 / web 3095, %TEMP% workspace, own processes only).
