# Austrian tax-pack E01–E23 research plan

**Status:** planning only. No retrieval, provider call, paid call, credential access, pack edit, TCO regeneration, guard change, catalog promotion, or merge is authorized or performed here.

**Inputs:** [owner-decision record 2026-11-30](e01-e23-open-questions.md#owner-decision-record--2026-11-30), [source map](e01-e23-source-map.md) and [open questions](e01-e23-open-questions.md). Base `7ade7187f9561e1d3cf9033e42c8427b26fb204b`; E-request files on open PR #185 head `05f228378d846258d09ba0e35c04f24053f4fe98`.

**E02 note:** `E02a` and `E02b` are two research rows under the **single original E02 evidence request**; no separate `E02b` evidence request was created or should be created.

**Owner gating rule:** a "READY_TO_RESEARCH" label means only that an official pointer is identifiable from repository context. It does not authorize retrieval. Every batch stays on hold until the owner supplies evidence or explicitly authorizes retrieval under the controlled source policy. Owner decisions dated 2026-11-30 are recorded in the [owner-decision record](e01-e23-open-questions.md#owner-decision-record--2026-11-30): `E02a` is READY_TO_RESEARCH under OD-01/OQ-04; `E02b` remains BLOCKED_BY_SCOPE; `E06` remains PENDING_OWNER because OD-03 fixes official BMF wording as controlling while `curb_mass_kg` remains unverified; `E08`, `E10` and `E17` are OWNER_DECIDED, not verified; `E09` remains READY_TO_RESEARCH with no owner interpretation imposed.

## Batch 0 — Owner scope and source-authority decisions (blocks all other batches)

| Field | Content |
| --- | --- |
| Items | E23, E18, E19 (scope fixed by OD-09; statement still pending); plus cross-cutting OQ-01/OQ-02/OQ-03/OQ-14. E08 is resolved as OWNER_DECIDED under OD-04. |
| Exact sources to inspect | Repository only: inline owner-decision record in `e01-e23-open-questions.md`, `country-packs/AT/sources.yaml`, `country-packs/AT/taxes.yaml`, `data/research/taxation_dossiers_20261129.json`, `docs/operations/AT_TAX_PACK_EVIDENCE_GAPS_ADDENDUM_2026-11-29.md`, PR #185 head |
| Factual values to extract | Authoritative BMF URL + document title/version (still open); PHEV exclusion recorded 2026-11-30; exception-register scope (still open); E19 cut-off 2026-11-30 and materiality = changes affecting either accepted result (OD-09) |
| Mapping to CarAutopsy fields/calculations | `sources.yaml` IDs `at-bmf-motorbez`, `at-bmf-nova`, `at-econtrol`; `taxes.yaml.motorbezogene_versicherungssteuer.annual_rules.*.phev`; scope filters in `scripts/tco_engine.py::motor_monthly` |
| Validation / cross-check | Confirm that the URL in `sources.yaml` and the URL in `taxes.yaml`/dossier are reconciled by owner decision before any rate research is accepted; do not treat OD-04 exclusion as PHEV verification or promotion |
| Dependencies | E23 source authority still blocks B2; E18 statement and E19 dated statement remain owner-pending; E08 no longer blocks |
| Offline vs owner | Offline identification only; E08 and E19 scope decisions are recorded, but source authority and exception register still require owner action |

## Batch 1 — NoVA statutory rules (E01, E02a, E02b, E03, E04)

| Field | Content |
| --- | --- |
| Items | E01 (complete 2026 formula), E02a (2025; READY under OD-01), E02b (2027–2029; BLOCKED_BY_SCOPE), E03 (BEV only under OD-05; FCEV out of scope), E04 (price base/VAT; VAT confirmation still PENDING under OD-10) |
| Exact official sources to inspect once authorized | Publisher **BMF**: NoVA → NoVA-Steuersatz → "Rechtslage ab 1. Juli 2025" (`https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/normverbrauchsabgabe-uebersicht/nova-steuersatz/rechtslage_ab_1_juli_2025.html`, overview/legal-position pointer only); the **underlying statutory provision or official BMF document stating the complete formula** for 2026 (E01) and 2025 (E02a); NoVA → Befreiung (`.../nova-befreiung.html`) for BEV wording only — FCEV wording is out of scope under OD-05; historical path `https://www.bmf.gv.at/themen/steuern/verkehr-und-immobilien/normverbrauchsabgabe.html`. All URLs TO_VERIFY. |
| Factual values to extract | 2026: 91 g/km, divisor 5, 0–80 %, commercial half-up, malus 155 g/km / EUR 80, fixed deduction EUR 350, plus the complete-formula provision/document. E02a: 2025 value 94 plus shared parameters; temporal attachment is owner-decided as first-registration date with 2025-07-01 cut-over (OD-01). E02b: 2027 88, 2028 85, 2029 82, one official yearly source each — **no interpolation**. E03: BEV zero-CO2/electric wording only; FCEV unverified and out of scope (OD-05). E04: two fields — official net-of-VAT/NoVA purchase-base rule and dated owner statement that VAT is not recoverable (still pending under OD-10). |
| Mapping to CarAutopsy fields/calculations | `country-packs/AT/taxes.yaml` → `nova.annual_rules.<year>`, `nova.exemptions`, `nova.description`, `nova.effective_from`; consumed by `scripts/tco_engine.py::nova` and `assert_tax_pack_publishable`; affects accepted result `tesla.model-3.highland.rwd-60` |
| Validation / cross-check | Cross-check yearly rows against one another for consistent divisor/min/max/malus/fixed deduction and against `tests/test_at_tax_2026_rules.py` arithmetic; never use test expectations as legal evidence. Do not accept a BMF overview page alone for E01/E02a. OQ-04 is resolved by OD-01; E02a is READY_TO_RESEARCH. Explicitly prohibit interpolation for E02a/E02b. For E03, require BEV wording only; FCEV eligibility is out of scope and unverified. For E04, require both acceptance fields, with VAT confirmation still pending. |
| Dependencies | E02a is unblocked by OD-01 but still requires authorization for retrieval; E02b remains BLOCKED_BY_SCOPE until yearly sources are supplied/discovery authorized; E01 complete-formula document remains required; E03 FCEV is out of scope under OD-05; E04 needs both official rule and owner VAT statement; E19 covers later legal changes within the OD-09 scope. |
| Offline vs owner | E01/E03 BEV/E02a source pointers identifiable offline; E02a owner temporal decision recorded 2026-11-30; E02b no yearly source identifiable offline; E04 owner statement remains owner-gated. |

## Batch 2 — Motorbezogene Versicherungssteuer tables (E05, E06, E07, E08, E22, E23)

| Field | Content |
| --- | --- |
| Items | E23 (source authority) → E05 (BEV power), E06 (BEV weight; PENDING_OWNER under OD-03), E07 (ICE 2026; attachment decided by OD-02), E08 (PHEV; OWNER_DECIDED exclusion under OD-04, unverified and not promotable), E22 (ICE 2028–2029; BLOCKED_BY_SCOPE) |
| Exact official sources to inspect once authorized | Publisher **BMF**: Motorbezogene Versicherungssteuer → Steuersatz (`https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/motorbezogene-versicherungsteuer/steuersatz-motorbezogene-vers.html`, TO_VERIFY); for E06, the same page must state the official mass basis and tier application method; for E07, it must state the 2026 ICE row and M1 petrol/diesel/HEV scope. E08 requires no source under OD-04 exclusion. BMF Befreiungen page recorded in `docs/data-sources/statutory/at-rules-v1.json` for the pre-2025-04-01 BEV exemption; owner-supplied official document for ICE 2028–2029 if the rate page is insufficient. All URLs TO_VERIFY; no retrieval here. |
| Factual values to extract | E05 BEV power: 45 kW deduction, 10 kW minimum, tiers 35/0.25, 60/0.35, >60/0.45 EUR/kW, **plus explicit transition evidence from the pre-2025-04-01 BEV exemption to the new power-tier regime** (termination date, start date, applicable first-registration rule). E06 BEV weight: 900 kg deduction, 200 kg minimum, tiers 500/0.015, 1200/0.030, >1200/0.045 EUR/kg, **plus official BMF mass basis (OD-03; `curb_mass_kg` remains an unverified implementation assumption) and tier application method (progressive vs flat within band)**. E07 ICE 2026: 59 kW deduction, 97 g/km deduction, 5 kW and 5 g/km minima, 0.72 EUR rate, effective date, M1 petrol/diesel/HEV scope; attachment fixed by OD-02 as calculation year within the horizon (OQ-25 resolved). E08 PHEV 2024–2029: excluded from verification scope under OD-04; values remain unverified and **must not be promoted**. E22: explicit ICE 2028/2029 determination, not inferred from 2026 or 2027. E23: title/version, publication/retrieval dates, licence/terms, full rate extract. |
| Mapping to CarAutopsy fields/calculations | `country-packs/AT/taxes.yaml` → `motorbezogene_versicherungssteuer.bev_m1.power`, `.weight`, `.annual_rules.<year>.ice`, `.annual_rules.<year>.phev`; consumed by `scripts/tco_engine.py::motor_monthly`, `tests/test_at_tax_2026_rules.py`, accepted results `tesla.model-3.highland.rwd-60` and `vw.tiguan.2026.tdi-150` |
| Validation / cross-check | E23 authority decision first; reproduce BMF-style examples in `tests/test_at_tax_2026_rules.py` only as arithmetic checks; verify each tier boundary and minimum; for E05 require explicit transition evidence (OQ-24) establishing the end of the pre-2025-04-01 BEV exemption, the start of the power-tier regime, and the first-registration rule — do not treat `BSMG 2025, BGBl. I Nr. 7/2025` as sufficient without the official wording; for E06 require official BMF mass-basis wording under OD-03/OQ-08 and evidence for progressive vs flat tier application, while treating `curb_mass_kg` as unverified; for E07 the attachment rule is owner-decided under OQ-25/OD-02 and **no** 2028–2029 ICE rule may be inferred from 2026 or 2027 (E22 remains blocked); for E08 path B is satisfied by OD-04 and PHEV values remain unverified and must not be promoted. |
| Dependencies | E23 → E05/E06/E07; E06 is PENDING_OWNER pending official mass-basis wording; E07 attachment resolved by OD-02 but E22 remains BLOCKED_BY_SCOPE; E08 no longer blocks (OWNER_DECIDED exclusion) but cannot be promoted; E23 depends on Batch 0 authority decision. |
| Offline vs owner | Publisher/page pointers identifiable offline; E06 awaits official wording; E08 path decision recorded with promotion prohibited; all remaining values, tiers, dates and the E22 determination require owner-supplied or authorized official evidence. No retrieval in this task. |

## Batch 3 — §57a inspection rules and cost proxies (E09, E10)

| Field | Content |
| --- | --- |
| Items | E09 (intervals/grace; READY_TO_RESEARCH with OD-06 cost guard and no owner interpretation), E10 (average/reinspection cost; OWNER_DECIDED proxy approval under OD-07, not official fees) |
| Exact official sources to inspect once authorized | Publisher **ÖAMTC**: Fahrzeug → Begutachtung (`https://www.oeamtc.at/fahrzeug/begutachtung/`, TO_VERIFY); publisher **ARBÖ**: Themen → Auto/Führerschein → Pickerl-Check (`https://www.arboe.at/themen/auto-fuehrerschein/pickerl/`, TO_VERIFY) |
| Factual values to extract | E09 authoritative ÖAMTC/ARBÖ or statutory wording for the `3-2-1-1-1` interval schedule, the four-month grace period, whether grace applies before/after/both due date, and vehicle-class scope; OD-06 requires that grace must not affect costs until evidenced and imposes no owner interpretation. E10 path B satisfied by OD-07: EUR 35.00 average and EUR 15.00 reinspection approved as **owner modelling proxies**, not official fees, on 2026-11-30; LOW confidence retained. |
| Mapping to CarAutopsy fields/calculations | `country-packs/AT/inspections.yaml` → `rules.intervals_years`, `rules.grace_period_months`, `applies_to`, `defaults.average_cost_eur`, `defaults.reinspection_cost_eur`; consumed by `scripts/tco_engine.py` inspection calculation and both accepted results |
| Validation / cross-check | For E09, cross-check ÖAMTC and ARBÖ wording independently and record agreement/discrepancy; do not retrieve either source here, do not impose an owner interpretation, and do not apply any grace-period effect to costs until authoritative wording is evidenced (OD-06). For E10, path B is satisfied by dated owner proxy approval; retain proxy labelling and LOW confidence, and **do not derive costs from membership discounts or present them as official fees**. |
| Dependencies | E09 scope feeds E18 and remains READY_TO_RESEARCH/evidence-gated; E10 is OWNER_DECIDED under OD-07; no retrieval performed here and no cost output changed. |
| Offline vs owner | Two official pointers identifiable offline for E09; E09 cross-check requires authorized retrieval later; E10 owner proxy approval recorded 2026-11-30 with no official-fee claim. |

## Batch 4 — Owner-supplied modelling assumptions (E04, E11–E17)

| Field | Content |
| --- | --- |
| Items | E04 (VAT non-recovery still PENDING_OWNER), E11 (tyres; dated owner approval or attributable source plus vehicle class and inclusion scope), E12 (maintenance; dated owner approval or attributable source plus included work and vehicle class), E13 (insurance proxy; dated owner approval or attributable source plus coverage level and scope; not motorbezogene Versicherungssteuer), E14 (electricity; BLOCKED_BY_SCOPE), E15 (petrol; BLOCKED_BY_SCOPE with out-of-scope question open), E16 (diesel; BLOCKED_BY_SCOPE), E17 (horizon/km; OWNER_DECIDED default TCO scenario) |
| Exact official sources to inspect once authorized | E-Control Austria homepage pointer only (`https://www.e-control.at/`, TO_VERIFY) for E14; no exact tariff page/document, value, effective date or tariff type identified. No repository source pointer for E11–E13/E15–E16; E15/E16 require an attributable dated official price series/source if in scope. E04 VAT confirmation still owner-pending; E17 owner decision recorded in the inline 2026-11-30 record. |
| Factual values to extract | Net price-base rule + VAT non-recovery date (E04; VAT still PENDING); 30,000 km / EUR 800 with date, vehicle class and inclusion scope (E11); EUR 150 BEV / EUR 450 ICE annual with date, included work and vehicle class (E12); EUR 900 BEV / EUR 1100 ICE annual with date, coverage level and scope, not a tax statement (E13); EUR 0.35/kWh with exact E-Control page/document, value, effective date and tariff type (E14); EUR 1.65/L with dated source or explicit owner out-of-scope decision (E15); EUR 1.55/L with attributable dated official price series/source (E16); 5 years / 15,000 km default scenario approved by OD-08 on 2026-11-30 (E17) |
| Mapping to CarAutopsy fields/calculations | `country-packs/AT/defaults.yaml` → `tyres`, `maintenance`, `insurance_proxy`, `electricity`, `fuel`, `horizon_years_default`, `annual_km_default`; consumed by `scripts/tco_engine.py::calculate_tco` and by `scripts/publish_tco.py` envelope assumptions |
| Validation / cross-check | For E11–E13 require a dated owner approval or attributable source and explicit scope definitions; for E13 never substitute `motorbezogene_versicherungssteuer` evidence. E14 stays BLOCKED_BY_SCOPE until the exact E-Control page/document, value, effective date and tariff type are identified or supplied. E15 stays BLOCKED_BY_SCOPE; determine whether it is out of scope for the accepted diesel Tiguan, but do not close it without an explicit owner decision (OQ-13). E16 stays BLOCKED_BY_SCOPE until an attributable dated official price series/source is identified or supplied. E17 fixes the horizon over which E14–E16 assumptions apply and extends the horizon into 2028–2029 for E22, which remains BLOCKED_BY_SCOPE; E04 VAT confirmation remains pending. |
| Dependencies | E17 affects E14–E16 and the E22 horizon question but does not close any of them; E04 affects both accepted results and remains pending; E14 affects Tesla only; E15/E16 affect Tiguan only. |
| Offline vs owner | E11–E13 and E15–E16 require owner-supplied or authorized attributable evidence; E14 has a homepage pointer only; E17 approval is recorded inline; no retrieval in this task. |

## Batch 5 — Scope, catalog acceptance and forward-looking determinations (E18–E21)

| Field | Content |
| --- | --- |
| Items | E18 (exceptions), E19 (changes through 2029), E20 (Tesla catalog acceptance), E21 (Tiguan catalog acceptance) |
| Exact official sources to inspect once authorized | No single official source identified in repository; owner-supplied dated statements and optional replacement attributable evidence. Repository records under review: `catalog/variants/tesla.model-3.highland.rwd-60.json` and `catalog/variants/vw.tiguan.2026.tdi-150.json`. |
| Factual values to extract | Exception register by region/class/fuel/ownership; material-rule timeline through 2029 with enacted/pending changes; explicit acceptance or replacement evidence for each catalog record (including the Tiguan placeholder price note) |
| Mapping to CarAutopsy fields/calculations | Catalog record identity/provenance fields; `reports/catalog-quality.json` is referenced by the decision package but not present in fetched refs; accepted published results in `apps/web/public/data/autopsies.json` |
| Validation / cross-check | Verify that acceptance does not silently promote a placeholder; align exception scope with E03/E08/E09/E22; confirm which published artifact figures are the "accepted results" given the `AT@1.0.0` envelope versus `AT@1.2.0-draft` pack (OQ-14). |
| Dependencies | E19 depends on E22 outcome; E20/E21 independent of pack verification but required for result attribution. |
| Offline vs owner | Offline path reading only; **owner decision required** for all four items. |

## Execution order (dependency-aware)

1. Batch 0 — E08 scope and E19 cut-off/materiality are resolved by OD-04/OD-09; E23 source authority and E18 exception register remain owner-pending.
2. Batch 1 — E01 complete-formula document; E02a is READY under OD-01 but needs authorized retrieval; E02b stays blocked; E03 is BEV-only under OD-05; E04 still needs both official net-base rule and dated VAT non-recovery statement.
3. Batch 2 — E23 evidence first, then E05; E06 remains PENDING_OWNER until official BMF mass-basis wording is supplied under OD-03, with `curb_mass_kg` unverified; E07 attachment is decided by OD-02 and does not infer E22; E08 is OWNER_DECIDED exclusion and must not be promoted.
4. Batch 3 — E09 stays READY_TO_RESEARCH: authoritative ÖAMTC/ARBÖ or statutory wording with cross-check under authorization, OD-06 cost guard, and no owner interpretation; E10 proxy path already satisfied by OD-07 with LOW-confidence proxy labelling, not official fees; no retrieval here.
5. Batch 4 — E17 default scenario is OWNER_DECIDED under OD-08 and sets the horizon for E14–E16 and into E22; E11–E13 still need dated approval/source plus scope definitions; E14/E15/E16 remain BLOCKED_BY_SCOPE with the E15 out-of-scope question open; E04 VAT confirmation remains pending.
6. Batch 5 — E20/E21 acceptance and E18/E19 statements last; E19 materiality/cut-off are fixed by OD-09 but the dated statement is still required.

## Offline-only checks available in this task

- `python3 -m unittest discover -s tests -p 'test_at_tax_2026_rules.py' -v` — 10 passed; confirms the pack is still `draft` and arithmetic examples are unchanged.
- Direct reading of YAML/JSON/docs at the exact base commit and fetched PR #185 head.
- Markdown rendering and internal-link verification for the three research files, including the inline 2026-11-30 owner-decision record.

**Not performed:** web retrieval of any BMF/ÖAMTC/ARBÖ/E-Control page, provider call, paid call, credential access, pack/status change, TCO regeneration, guard change, catalog/staging write, issue closure, merge, or push to `main`.
