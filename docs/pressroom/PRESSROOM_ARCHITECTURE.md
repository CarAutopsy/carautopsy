# PRESSROOM architecture (Phase 1)

Status: design record. Snapshot base (the facts measured): `origin/main` at `e4447f3de98ba43d3fe40074d1ed34bae2e687dd` (2026-12-05). This is not the merge base.

> **Status update (main `52ff7b0`, 2026-12-05).** This document and its inventory are a snapshot taken at `e4447f3`. Since then, main has merged #288 (PRESSROOM-A: `schemas/report-result.schema.json`, `engine/report/assemble.py`, `engine/report/validate.py`), #293 (PRESSROOM-B and C: `engine/report/modes.py`, `engine/finance/`), #291 (energy E1/E2 offline: `engine/energy/`, module D) and #279 (intake digest). For modules A to D, the merged code and its tests are now the source of truth, and the outlines below are historical. Modules E to H remain open. #280 was still unmerged at this update, so VERIFIED_ANALYSIS is still unreachable. The inventory's `open_prs` list is the snapshot at `e4447f3` and is not current.
The facts behind this document are in `PRESSROOM_EXISTING_COMPONENTS_INVENTORY.json`. Anything not measured is marked UNKNOWN.
This document changes no runtime, publication path, gate, country pack or catalogue record.

## 1. Scope and existing work

PRESSROOM is a report factory. It produces personal, business and fleet TCO reports, with finance/leasing, energy and seasonal analysis, charts, and HTML/PDF/CSV/JSON output from one canonical result. Most of it is already designed in owner design PRs. None of it existed as code at the snapshot (see the status update above). PRESSROOM implements those designs and does not write competing specs.

| Existing item | What it is | PRESSROOM relation |
|---|---|---|
| #284 TREASURY | Design: offer schema, finance/lease cash-flow and economic-cost rules, report contract ("canonical JSON first, HTML/PDF from same payload, no renderer recomputation") | **Normative spec** for PRESSROOM-A, C and F. Implement it; do not restate it. |
| #283 SHOWROOM | Design: customer journey, dashboard, report workflow, lanes, tests | **Normative spec** for PRESSROOM-E (chart list) and G (web). |
| #282 IGNITION | Execution/report contract (mode, verdict, expected/actual cents) and receipt: 8 ÖAMTC rows reconciled to the cent; 4 conditional trials BLOCKED_FOR_VERIFIED_TCO | Mode and verdict vocabulary for PRESSROOM-B. Benchmark fixtures for PRESSROOM-H. |
| issue #281 ENERGY INTELLIGENCE | Design brief only (E1 tariff schema, E2 monthly mix, E3 hourly schedule). No PR. | **Normative spec** for PRESSROOM-D. Scope is limited to E2, offline and synthetic. (Since then, #291 has merged the offline E1 observation/tariff contract and the E2 monthly model; live tariff endpoints remain unlicensed.) |
| #280 integrity containment | `engine/field_provenance.py` field-level acceptance gate plus retraction manifest, wired into the catalogue, adapter, engine and publication | **Hard dependency** for VERIFIED_ANALYSIS. Consume it; never reimplement or bypass it. |
| #272 engine 0.5.1 (Codex) | NoVA cutoffs and statutory helpers | PRESSROOM-A records `engine_version`. Engine changes stay in the Codex lane. |
| #273 trial harness | Hash-verified offline runs through `calculate_tco` | Pattern for the PRESSROOM-H sample generator. Reuse its citation verification. |
| main: `engine/provenance.py`, `scripts/tco_engine.py`, `scripts/tco_publication.py`, `apps/web/src/app/estimate` | Provenance classes, calculation, attested publication, manual estimator | Building blocks. They are extended additively, never forked. |

## 2. Target architecture

```
inputs (catalogue variant | user scenario | synthetic fixture | source benchmark)
   │  each value carries origin + provenance class + evidence ref
   ▼
calculation layer (Python, decimal money)
   scripts/tco_engine.calculate_tco   (statutory/operating, existing)
   engine/finance/*                   (PRESSROOM-C, new)
   engine/energy/*                    (PRESSROOM-D, new)
   ▼
report assembler (PRESSROOM-A) ── mode classifier (PRESSROOM-B, consumes #280 gate)
   ▼
REPORT RESULT JSON  (schemas/report-result.schema.json; canonical bytes + sha256)
   ▼            ▼             ▼            ▼
 JSON (copy)   CSV (flatten)  HTML (template)  PDF (HTML → print)
                                ▲
                       charts (PRESSROOM-E): SVG generated from series in the JSON
```

Binding rules:

1. **Single source.** Every figure, series, label and limitation shown in any output comes from the report-result JSON. Renderers format values: number formatting, locale and units. They never add, subtract, round again, convert currency or fill defaults. A renderer test diffs every number in the output against the JSON (P21–P23).
2. **Canonical bytes.** The result is serialised with the existing `tco_publication.canonical_bytes` and hashed. The hash is the report ID suffix and is printed in every output footer.
3. **Money.** Report money is integer minor units (cents) plus an ISO 4217 code. The calculation layer for new modules uses `decimal.Decimal` with documented ROUND_HALF_EVEN at the cent, as #284 requires. The existing `tco_engine` returns float euros rounded to 2 places. The assembler converts them once with `Decimal(str(x))` and records `rounding_source: "engine_float_2dp"`. It never re-derives totals. Migrating the engine to decimals is a Codex-lane change outside PRESSROOM.
4. **Null, not zero.** If distance is zero, cost/km is `null`, as #282 and the `/estimate` page already require. Missing inputs are `null` and listed in `missing_inputs`. Nothing defaults silently.
5. **Reproducibility.** The result carries `engine_commit`, `engine_version`, `schema_version`, input hashes, the country-pack digest (`tco_publication.country_pack_digest`) and source snapshot dates. The same inputs at the same commit give byte-identical JSON (P24).
6. **Offline.** No network access in calculation or rendering. No live tariffs, offers or prices (#281 E1 and #284 commercial permissions are still open).

### Report-result JSON (outline; PRESSROOM-A fixes it as JSON Schema)

`report_id, schema_version, generated_at (input, not wall clock in tests), mode, mode_reasons[], audience (personal|business|fleet), engine{commit,version}, inputs{…, origin, provenance_class, evidence_ref}, input_hashes, country_pack_digest, geography{country, region_code}, currency, horizon{months, km}, vehicles[] {identity, acquisition{cash|loan|balloon|lease|finance_lease}, schedules{monthly[], annual[]}, totals{cash_flow, economic_cost}, cost_per_km|null, residual{value, range}, energy{monthly_mix[], seasonal[]}}, comparisons{break_even, sensitivity[]}, charts[] {id, type, series_ref, alt_text, table_ref}, limitations[], missing_inputs[], evidence[] {ref, digest, status}, labels[] (e.g. SYNTHETIC, NOT_FOR_PUBLICATION)`.

Cash flow and economic cost are separate totals, following the #284 rules for principal versus expense.

## 3. Calculation modes

Every report and every vehicle block has exactly one mode. The report mode is the weakest mode of its blocks, using the same inheritance as `provenance.weakest()`.

| Mode | Meaning | May be shown as | Label |
|---|---|---|---|
| `SYNTHETIC_SCENARIO` | Invented or user-entered inputs. No claim about a real vehicle or price. | Illustrative report or sample | "Illustrative – synthetic" |
| `SOURCE_BENCHMARK` | Reproduces a published third-party calculation, such as the ÖAMTC rows in #282, with the source's own bundling and rounding | Benchmark comparison only | "Reproduction of <source, date>" |
| `CONDITIONAL_SCENARIO` | Real vehicle identity, but at least one input is research-only, a market estimate, an unsourced default or a user assumption | Conditional report listing every condition | "Conditional – not verified" |
| `VERIFIED_ANALYSIS` | Every numerical input passes the #280 field-level acceptance gate, the country pack is not draft, no UNSOURCED_DEFAULT is used, and the engine readiness checks pass | Verified report | "Verified analysis" |
| `BLOCKED` | A required input is missing, retracted, held or quarantined, or a gate raised an error | No figures. Lists reasons only. | "Blocked" |

Rules:

- **Nothing research-only, held or retracted is VERIFIED.** Inputs with RESEARCH_UNVERIFIED, SCENARIO, LOCAL_ONLY, or any entry in `RETRACTED_EVIDENCE_MANIFEST.json` (#280) can produce at most CONDITIONAL_SCENARIO. If a required input is retracted, the result is BLOCKED, never "conditional with that value".
- **VERIFIED_ANALYSIS is granted by gates, never by data.** The classifier calls the #280 acceptance function and the existing `assert_tax_pack_publishable` / `validate_tco_readiness`. No input, fixture or flag can set the mode directly. This matches the rule in `provenance.validate_entries` that packs cannot self-declare `verified`.
- **Today VERIFIED_ANALYSIS is unreachable.** AT and DE packs are `status: draft`, and #280 is not merged. This is correct, and P05 asserts it.
- **Fail closed.** If the classifier errors, or #280 is missing from the running checkout, the result is BLOCKED and does not fall back to CONDITIONAL.
- **Publication path unchanged.** PRESSROOM never writes to `apps/web/public/data/autopsies.json` and never calls `publish_tco.py`. Report files go to a new output directory: `reports/pressroom/` for local runs, and `docs/pressroom/samples/` for the committed synthetic samples only. These samples are labelled SYNTHETIC and NOT_FOR_PUBLICATION.
- **Relation to IGNITION modes.** #282 uses `SYNTHETIC / SOURCE_BENCHMARK / CONDITIONAL / VERIFIED` plus verdict `BLOCKED`. PRESSROOM uses the long names above and adds `BLOCKED` as a mode, because a report without figures is a mode, not a test verdict. PRESSROOM-A ships an explicit mapping table so IGNITION receipts stay readable. Owner decision OD-1: adopt the long names or align with #282.

## 4. Module boundaries (PRESSROOM-A..H)

| ID | Module | Extends | New code location | Must not touch |
|---|---|---|---|---|
| A (merged #288) | Report-result schema and assembler | #284 contract, #282 fields, `tco_publication.canonical_bytes` | `schemas/report-result.schema.json`, `engine/report/assemble.py` | `tco_engine` totals |
| B (merged #293) | Mode classifier and evidence binding | #280 `field_provenance`, `engine/provenance.py`, #282 vocabulary | `engine/report/modes.py` | #280 gate logic (call it only) |
| C (merged #293) | Finance/leasing engine | #284 (design only at the snapshot) | `engine/finance/` | Statutory tax logic |
| D (merged #291) | Energy and seasonal (offline E1 observation/tariff contract + E2 monthly model; no live endpoints) | issue #281 (design only at the snapshot) | `engine/energy/` | Live tariff endpoints (E1 licences open) |
| E | Charts (SVG from JSON series) | #283 chart list | `engine/report/charts.py` (pure Python SVG) | Any recalculation |
| F | Renderers: JSON/CSV/HTML/PDF | #284 report contract | `scripts/pressroom_render.py`, `engine/report/render_*.py`, `templates/pressroom/` | Publication path and gates |
| G | Website workflow | #283, `apps/web/src/app/estimate` | `apps/web/src/app/report/` (new route), fixture-backed | Engine logic in TS (no statutory or finance math in the frontend) |
| H | Synthetic samples and P01–P30 harness | #273 harness pattern, #282 benchmark receipt | `tests/test_pressroom_*.py`, `docs/pressroom/samples/`, `scripts/pressroom_samples.py` | Catalogue, country packs |

Nothing in A–H duplicates #272 (engine statutory work) or #280 (integrity). Both stay with their lanes, and PRESSROOM only consumes them.

## 5. Dependency order

```
A (schema) ─┬─► B (modes; needs #280 merged for VERIFIED path, else BLOCKED-only stub)
            ├─► C (finance) ──┐
            ├─► D (energy) ───┼─► E (charts) ─► F (renderers) ─► H (samples + full P01–P30)
            └─────────────────┘                      │
                                                     └─► G (web; consumes F's JSON/HTML via fixtures)
```

Recommended build order: **A → B → C ∥ D → E → F → H → G.** A to D are merged (see the status update); E, F, H and G remain.
- A comes first because every other module writes or reads its schema.
- B can ship before #280 merges. In that case the VERIFIED path is permanently disabled and returns BLOCKED with reason `field_provenance_gate_absent`. After #280 merges, a small follow-up turns that path on.
- C and D are independent and can run in parallel lanes.
- G comes last. It depends on the frontend toolchain, which cannot run locally (see risks), and on F's output.

## 6. PDF approach

Measured facts: `requirements.txt` has no rendering library. weasyprint, reportlab, fpdf, matplotlib, jinja2 and playwright are not installed. `pdfplumber` is installed and can read PDFs but cannot write them. `apps/web` has no chart or PDF dependency and no `node_modules`. Microsoft Edge is present on the workstation. Whether the runner VM has a browser is UNKNOWN.

**Recommendation (no new dependency):**
1. Write HTML using only the standard library: `string.Template` or f-strings, with escaping via `html.escape`. The output is a self-contained document with inline CSS, inline SVG charts from PRESSROOM-E, `@page` print CSS, and table equivalents for every chart.
2. Produce the PDF by printing that exact HTML with an existing headless Chromium-family browser: `msedge --headless --print-to-pdf=<out> --no-pdf-header-footer file:///…`. This is an optional step. If no browser is found, the renderer emits HTML only and records `pdf: NOT_RENDERED` in the manifest. It does not fail the report.
3. Run PDF checks (P25) with the already-installed `pdfplumber`. They extract the text and assert that every figure in the JSON appears verbatim and that the report ID and hash are in the footer.
4. CSV uses the stdlib `csv` module. JSON is the canonical bytes.

**Fallback options. Each needs owner approval and none is recommended now:**

| Option | Licence | Maintenance | Security notes |
|---|---|---|---|
| WeasyPrint | BSD-3-Clause | Active (CourtBouillon) | Needs native Pango/GTK libraries, which are awkward on Windows. Must disable remote URL fetching (custom `url_fetcher`) to avoid SSRF. |
| ReportLab (open-source) | BSD-style | Active, long-lived | Pure Python, no HTML. Layout would have to be written twice (HTML and PDF), which works against the single-template rule. |
| Playwright (Python) | Apache-2.0 | Active (Microsoft) | Downloads browser binaries at install time. Large footprint. Runs untrusted page JS unless content is static. |

The headless-browser path gives one template for HTML and PDF, so the PDF cannot disagree with the HTML. It adds nothing to `requirements.txt`. Owner decision OD-2 is needed only if the runner VM must produce PDFs and has no browser.

## 7. Risks and owner decisions

- **R1 – #280 not merged.** VERIFIED_ANALYSIS cannot be implemented safely without #280. B ships fail-closed until it merges.
- **R2 – No frontend toolchain locally.** There is no lockfile and no `node_modules`, and the owner has decided not to use local npm on the office PC. G can only be type-checked, linted and built on the runner VM (`web-build.yml`), and the node tests are not in CI. Adding a JS chart or PDF library would add a lockfile-less dependency and is avoided.
- **R3 – No real finance or tariff data.** The S028 audit (comment on #284) found zero complete loan or lease offers. Tariff licensing (#281 E1) is open. All finance and energy output is SYNTHETIC_SCENARIO or CONDITIONAL_SCENARIO until evidence is accepted.
- **R4 – Float money in `tco_engine`.** The engine returns float euros. A records how it converts them. Changing the engine is the Codex lane's (#272) responsibility.
- **R5 – Engine churn.** #267 and #272 change `tco_engine.py` and `tco-contract.json`. PRESSROOM only reads `calculate_tco` output and pins `engine_version`. It does not edit these files.
- **OD-1** Mode naming: long names vs #282 short names. **OD-2** PDF on the runner: is a browser available, or should a new dependency be approved? **OD-3** Where business/fleet tax scenarios may be shown before AT/DE packs leave draft.
