# FIRST100 BEV pilot TCO test plan ΓÇö Tesla Model Y, ┼ákoda Elroq, Kia EV3

Status: RESEARCH_ONLY. Activation: FORBIDDEN. Production promotion: none. Owner-only merge.
Authority: FareGraph/nexus issue #173 (OPERATION CONVERGENCE, PRIORITY P1).

## 1. Pilot scope

| Family | Pilot role | Ranked? | Observation sources (nexus, digest-verified) |
|---|---|---|---|
| Tesla Model Y | rank-6 BEV anchor | rank 6 (nexus #143 S007 `priority_rank: 6`) | #137 S003, #143 S007, #147 S008, #165 D01, #169 D05 |
| ┼ákoda Elroq | statutory NoVA net-price basis resolved via #140 (`gross / 1.20`); Austrian Eigengewicht still outstanding | unranked (roster rank not published) | #140 QWEN-S004, #146, #147 S008, #148 S009, #153, #165 D01, #169 D05 |
| Kia EV3 | ├ûAMTC benchmark-dense BEV | unranked (roster rank not published) | #136 S002, #147 S008, #148 S009, #165 D01, #169 D05 |

Pilot families are `researched` in `data/research/first100/first100_family_ledger_20261204.json`; none is `verified` or `tco_ready`. This plan defines the gates to change that.

## 2. Statutory tax truth (Austria) ΓÇö must be independently checked

The following statutory elements are taken from retained intake evidence and are **UNVERIFIED** until independently confirmed against RIS (Rechtsinformationssystem des Bundes) current on the execution date. No statutory value may be used in a TCO run before that check.

| Element | Retained evidence | Independent check required |
|---|---|---|
| VAT 20% (`USt`) on passenger cars | #137 S003 exact netΓåÆgross reconciliations (e.g. Peugeot 208: `Γé¼17,576.00 ├ù 1.20 + Γé¼17,576.00 ├ù 0.05 ΓêÆ Γé¼350.00 = Γé¼21,620.00`) | RIS: UStG 1994 current rate |
| NoVA base rate and CO2-based increment; 0% for BEVs | #140 (Elroq 0% NoVA net basis `gross / 1.20`, `Γé¼0.00` deduction), #151 (S011 net-price publication rule; NoVA-Abschlag lt. ┬º 6 NoVAG) | RIS: NoVAG 1991 current ┬º 5/┬º 6 (CO2-Schadenausgleich, Mindest-NoVA, BEV exemption window) |
| `Γé¼350.00` Abzug (deduction) | #137 S003 reconciliation formulas (Toyota Yaris Cross, Peugeot 208) | RIS: NoVAG current Abzug value |
| ICE/HEV net-price basis (`purchase_price_excl_vat_eur`) | #135/#138: printed `Nettopreis` vs importer NoVA-basis ruling is **open** | **Owner ruling still pending ΓÇö blocks ICE/HEV families, not the BEV pilot** |
| Eigengewicht (Austrian homologated own weight) | COC/Typenschein basis missing for pilot families; #153 obtained Elroq 50/60/85 published Eigengewicht with undocumented measurement definition | Austrian approval documents (COC field / Typenschein) per configuration; DE/EU kerb weight must NEVER substitute |
| 57a Pickerl (inspection) | CarAutopsy nexus #123/#126/#132 (PICKERL IΓÇôIV) and existing main evidence | Reuse accepted main evidence; do not re-derive |

Hard rule: statutory truth section is computed only from independently confirmed RIS/Austrian-official values. ├ûAMTC/ADAC data never feeds the statutory block.

## 3. Scenario benchmarks ΓÇö strictly separated from statutory truth

├ûAMTC Autotest benchmark records (nexus #147 S008: Model Y, Elroq, EV3, Explorer EV; #148 S009: Elroq, EV3 gap closure; #136 S002 ADAC measured BEV consumption; #169 D05 30-minute Dauerleistung corrections) are **scenario inputs** used only for: measured consumption assumptions, benchmark cost cross-checks, and configuration identity resolution. They are labeled `SCENARIO_BENCHMARK` in TCO artifacts and are never written into statutory fields. Evidence grade of all benchmark inputs is UNVERIFIED until Kilo review completes.

## 4. Fail-closed rules

A TCO computation for a pilot family fails (no output artifact) if any of the following is missing or unresolved:

1. `at_homologated_eigengewicht_kg` with Austrian COC/Typenschein basis (no foreign-mass substitution, no EU-kerb fallback).
2. Dated AT official list price with explicit NoVA basis (BEV: 0% NoVA reconciliation must reproduce `gross / 1.20` exactly).
3. Statutory block independently confirmed against RIS on execution date (┬º 2 checklist fully green).
4. Exact-configuration real-world consumption with retained source excerpt (non-exact `reference_only_non_exact_ecotest` may not populate the verified field).
5. Configuration identity resolved (e.g. Model Y Juniper vs pre-facelift; Elroq 50/60/85; EV3 Air 58.3 vs 81.4 kWh ΓÇö D05 corrections applied).
6. Any value traced to another market's page must be declared `FOREIGN_MARKET_SPEC` and excluded from AT statutory inputs.

On failure the run must produce no output artifact and must surface the exhaustive missing-field list; no defaults, no interpolation, no partial artifacts.

**Plan-defined contract extensions (not existing engine behavior).** `tco-contract.json` engine 0.5.0 defines only `engine_version`, `max_artifact_age_days`, `max_future_skew_minutes`. The following fields/labels are **new, defined by this plan** and require a contract/schema extension before they exist in the engine: `at_homologated_eigengewicht_kg` (record field), `TCO_FAIL` (failure outcome), `SCENARIO_BENCHMARK`, `FOREIGN_MARKET_SPEC`, `NON_EXACT` / `reference_only_non_exact_ecotest`, `DO_NOT_POPULATE_EXACT` (labels/guardrails). Until that extension is merged, tests T01ΓÇôT06 are acceptance criteria for the extension and depend on the proposed fields/labels above ΓÇö OpenCode would be **implementing** the contract, not regression-testing it. Only T07 (artifact age Γëñ 7 days, future skew Γëñ 5 min per `tco-contract.json`) can run against engine 0.5.0 as delivered.

## 5. Test matrix (OpenCode TCO regression)

| Test ID | Scenario | Expected outcome |
|---|---|---|
| BEV-P1-T01 | Model Y with complete AT statutory block + ├ûAMTC S008 benchmark | TCO artifact; statutory fields sourced only from confirmed RIS values |
| BEV-P1-T02 | Elroq with #153-retracted S006 continuous-power value reinjected | FAIL: retracted value-identity promotion rejected; only Enyaq-RS-named-variant/Tier-2 ├ûAMTC basis allowed |
| BEV-P1-T03 | EV3 Air 58.3 vs 81.4 kWh identity swap | FAIL: configuration identity mismatch detected (D05 CONFLICT corrections) |
| BEV-P1-T04 | DE `Leergewicht (EU)` substituted for AT `Eigengewicht` | FAIL: foreign mass rejected |
| BEV-P1-T05 | Non-exact ADAC Ecotest (prior generation) written to verified consumption field | FAIL: `NON_EXACT ... DO_NOT_POPULATE_EXACT` guardrail enforced (#137 S003) |
| BEV-P1-T06 | Expired promo price (e.g. #153 coupe promo expiry) used as list price | FAIL: dated current AT list price required |
| BEV-P1-T07 | Stale artifact (> 7 days) or future-skewed capture (> 5 min) | FAIL per `tco-contract.json` limits |

Regression suite must run green with all FAIL cases actually failing closed before any pilot family can move `researched ΓåÆ verified ΓåÆ tco_ready`.

## 6. Independent review and merge gates

- **Kilo** (independent review): verify ┬º 2 statutory elements against RIS, verify benchmark/statutory separation, verify the ledger's LOCAL_ONLY handling (#150, #157, #163, #167, #168, #171 referenced by locator + SHA-256 only).
- **OpenCode** (TCO regression): implement the ┬º 5 test matrix: T01ΓÇôT06 are acceptance criteria for the proposed `tco-contract.json` extension (they depend on fields/labels engine 0.5.0 does not define); only T07 runs against engine 0.5.0 as delivered; publish results on this PR. Merge gate: **PR #266 (the FIRST100 ledger) must be merged before or with this PR** ΓÇö the ┬º 1 `researched`-status claim references `data/research/first100/first100_family_ledger_20261204.json`, which does not exist at this head until #266 lands.
- **Owner-only merge.** No activation, no production promotion, no external forwarding of LOCAL_ONLY content.
