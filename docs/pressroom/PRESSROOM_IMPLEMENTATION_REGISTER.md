# PRESSROOM implementation register

Base `e4447f3de98ba43d3fe40074d1ed34bae2e687dd`. See `PRESSROOM_ARCHITECTURE.md` for the rules and `PRESSROOM_EXISTING_COMPONENTS_INVENTORY.json` for facts.
Lanes: Claude, OpenCode, Qwen. DeepSeek is BLOCKED: deepseek-v4-pro on OpenCode Go fails with a region error, and no DeepSeek API route is set up.
Status values: PLANNED (no code), BLOCKED (waiting on a named dependency).

## Acceptance tests P01–P30

All tests are offline and use synthetic data only. They run under `python -m unittest` (`tests/test_pressroom_*.py`) unless marked node.

| ID | Assertion | Module |
|---|---|---|
| P01 | The report-result JSON validates against `schemas/report-result.schema.json`. Unknown keys are rejected. | A |
| P02 | Canonical bytes and sha256 are stable across runs. The report ID embeds the hash. | A |
| P03 | Money is integer cents with a currency code. The float engine output is converted once, and `rounding_source` is recorded. | A |
| P04 | Zero distance gives `cost_per_km: null`. Missing inputs are listed and not defaulted. | A |
| P05 | The current main (AT and DE packs draft) can never produce VERIFIED_ANALYSIS. | B |
| P06 | Any research-only, SCENARIO or LOCAL_ONLY input gives at most CONDITIONAL_SCENARIO. | B |
| P07 | A required input that is retracted or held (#280 manifest) gives BLOCKED, with no figures emitted. | B |
| P08 | A classifier exception, or the #280 gate missing from the checkout, gives BLOCKED (fail closed). | B |
| P09 | The report mode equals the weakest block mode. No input flag can set the mode. | B |
| P10 | A 0% loan's schedule equals the cash price split; interest is 0. | C |
| P11 | An ordinary amortising loan matches a hand-computed schedule to the cent, and the final payment absorbs the rounding. | C |
| P12 | A balloon loan shows the balloon balance and the settlement at the horizon. The principal is not counted twice in economic cost. | C |
| P13 | An operating lease includes the down payment, rentals, non-refundable fees, expected excess-km and wear charges, minus refundable deposits. It has no resale unless ownership transfers. | C |
| P14 | Early exit and negative equity are handled. A horizon mismatch is rejected. | C |
| P15 | A finance-linked discount is kept separate and is never assumed eligible. APR is kept distinct from the nominal rate. | C |
| P16 | Business VAT is recovered only when eligibility is evidenced, with no double count. A currency mismatch is rejected. | C |
| P17 | NPV uses an explicit discount rate, and nominal vs real is kept consistent. | C |
| P18 | The monthly energy mix (home/work/public AC/DC) sums to annual energy. Charging losses are applied exactly once. | D |
| P19 | The seasonal consumption profile is normalised: annual totals do not change when the season profile changes. | D |
| P20 | Every chart's SVG values equal its JSON series. Each chart has alt text and a table equivalent. | E |
| P21 | The JSON renderer output is byte-identical to the canonical result. | F |
| P22 | CSV round-trip: every money cell equals its JSON value, with no recomputed column. | F |
| P23 | Every number in the HTML appears in the JSON (diff test). Output is escaped, and there are no external URLs or scripts. | F |
| P24 | The same inputs at the same commit give byte-identical JSON, CSV and HTML. | F |
| P25 | If a PDF was rendered, its text (via pdfplumber) contains every headline figure, the report ID and the hash. If not, the manifest says `NOT_RENDERED`. | F |
| P26 | Synthetic samples (personal, business, fleet) carry SYNTHETIC and NOT_FOR_PUBLICATION labels, contain no PII, and regenerate deterministically. | H |
| P27 | The 8 ÖAMTC benchmark rows (#282 receipt) reproduce in SOURCE_BENCHMARK mode to the cent, and the 1-cent Elroq 85 difference is preserved. | H |
| P28 | No PRESSROOM code writes to `apps/web/public/data/autopsies.json`, the catalogue, country packs or `tco-contract.json` (path guard). | H |
| P29 (node) | The `/report` route renders the fixture JSON without recomputing values, shows mode and limitations, and keeps BLOCKED reports free of figures. | G |
| P30 (node/runner) | `/report` passes typecheck, lint and build on the runner. Keyboard and table alternatives are present. No personal data appears in logs. | G |

## Register

| ID | Scope | Files (new unless noted) | Extends | Depends on | Tests | Lane | Status |
|---|---|---|---|---|---|---|---|
| PRESSROOM-A | Report-result JSON Schema, assembler wrapping `calculate_tco` output, canonical bytes and hash, cents conversion, null rules | `schemas/report-result.schema.json`, `engine/report/__init__.py`, `engine/report/assemble.py`, `tests/test_pressroom_schema.py` | #284 report contract; #282 fields; `tco_publication.canonical_bytes` (reuse) | none | P01–P04 | Claude | PLANNED |
| PRESSROOM-B | Mode classifier (5 modes), evidence binding, mapping table to #282 names | `engine/report/modes.py`, `tests/test_pressroom_modes.py` | #280 `engine/field_provenance.py` (call only); `engine/provenance.py`; #282 | A. Its VERIFIED path also depends on #280 being merged | P05–P09 | Claude | PLANNED (VERIFIED path BLOCKED on #280) |
| PRESSROOM-C | Finance/leasing engine: cash, loan, balloon, operating lease, finance lease, fleet contract; decimal schedules; NPV; business VAT separation | `engine/finance/{__init__,schedules,lease,npv}.py`, `tests/test_pressroom_finance.py`, `tests/fixtures/pressroom/finance/*.json` | #284 (implements its design; no existing code) | A | P10–P17 | Qwen (implementation) + Claude (review) | PLANNED |
| PRESSROOM-D | Offline monthly energy and charging mix, seasonal profile (issue #281 E2 only). No live tariffs, PV API or E3. | `engine/energy/{__init__,mix,seasonal}.py`, `tests/test_pressroom_energy.py` | issue #281 (design only) | A | P18–P19 | Qwen | PLANNED |
| PRESSROOM-E | Pure-Python SVG charts from JSON series: cumulative cost, monthly cash flow, break-even, seasonal energy, sensitivity, finance schedule | `engine/report/charts.py`, `tests/test_pressroom_charts.py` | #283 chart list | A; consumes C and D series | P20 | OpenCode | PLANNED |
| PRESSROOM-F | JSON/CSV/HTML renderers (stdlib), optional PDF via an existing headless Edge/Chromium, manifest | `scripts/pressroom_render.py`, `engine/report/render_{json,csv,html,pdf}.py`, `templates/pressroom/report.html`, `tests/test_pressroom_render.py` | #284 ("canonical JSON first, HTML/PDF from same payload") | A, B, E | P21–P25 | Claude | PLANNED (PDF on the runner: browser availability UNKNOWN, OD-2) |
| PRESSROOM-H | Synthetic personal, business and fleet sample reports; ÖAMTC benchmark reproduction; path guard; full P01–P30 suite | `scripts/pressroom_samples.py`, `docs/pressroom/samples/*`, `tests/fixtures/pressroom/*`, `tests/test_pressroom_samples.py` | #273 harness (citation verification); #282 receipt | A–F | P26–P28 | Claude | PLANNED |
| PRESSROOM-G | `/report` route rendering fixture report JSON: mode banner, limitations, charts as SVG, table alternatives, link from `/estimate`; no engine math in TS | `apps/web/src/app/report/page.tsx`, `apps/web/src/app/report/fixtures/*.json`, `apps/web/tests/report.test.mjs` | #283 SHOWROOM; `apps/web/src/app/estimate` (edit for the link only) | F, H; runner VM for the build (no local npm) | P29–P30 | OpenCode (per #283) | PLANNED |
| — (not PRESSROOM) | Engine statutory and NoVA changes; decimal migration of `tco_engine` | `scripts/tco_engine.py`, `engine/countries/*` | #272 / #267 | — | — | Codex | out of scope |
| — (not PRESSROOM) | Integrity gate | `engine/field_provenance.py` | #280 | Kilo audit | — | integrity lane | out of scope |
| — | Any module assigned to DeepSeek | — | — | — | — | DeepSeek | BLOCKED (region error on OpenCode Go; no API route) |

Build order: A → B → (C ∥ D) → E → F → H → G. Each module is its own draft PR and gets one consolidated exact-head review. Merging is owner-only.
