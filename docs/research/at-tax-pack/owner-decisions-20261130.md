# Owner decisions record — 2026-11-30

**Authorization:** owner GO granted **2026-11-30** for OD-01–OD-10 below. This authorizes documentation updates only. It does **not** authorize retrieval, provider calls, credential access, pack/TCO/guard/catalog changes, promotion, merge, or push to `main`. The proposed OD-11 retrieval-GO block later in this record is **not granted**.

**Branch / PR:** `research/at-tax-pack-e01-e23-source-map-20261130`, existing draft PR #186.

**Companion documents:** [source map](e01-e23-source-map.md) · [research plan](e01-e23-research-plan.md) · [open questions](e01-e23-open-questions.md)

**E02 note:** `E02a` and `E02b` are two research rows under the **single original E02 evidence request**; no separate `E02b` evidence request was created or should be created.

## Decision register

| ID | Item(s) | Owner decision (2026-11-30) | Documentation effect | Verification caveat |
| --- | --- | --- | --- | --- |
| OD-01 | E02a, E17 | NoVA attaches to the **first-registration date**; the 2025 cut-over is **2025-07-01**. | OQ-04 resolved; E02a becomes `READY_TO_RESEARCH`. | Does not verify the 2025 formula value or supply the complete-formula document (OQ-23 remains open). |
| OD-02 | E07, E22 | Insurance tax attaches to the **calculation year within the horizon**. | OQ-25 resolved; E07 acceptance criterion records the attachment rule. | Does not verify the 2026 ICE row. E22 remains `BLOCKED_BY_SCOPE`; no 2028–2029 ICE rule may be inferred from 2026 or 2027. |
| OD-03 | E06 | The **official BMF wording governs** the statutory mass basis; `curb_mass_kg` in the implementation is **unverified**. | **Status corrected 2026-11-30:** OQ-08 updated; E06 remains gated on official mass-basis wording and is `PENDING_OWNER`, not `PENDING_EVIDENCE`. | No official excerpt was retrieved; no pack, TCO, guard, catalog or engine logic changed. The correction is documented in draft PR #186 revision 7. |
| OD-04 | E08 | PHEV rules are **excluded from verification scope**; PHEV values remain **unverified**. | Acceptance path B selected; E08 becomes `OWNER_DECIDED`; OQ-10 resolved. | Pack completeness is unchanged; no yearly PHEV value was verified. |
| OD-05 | E03 | Verification is narrowed to **BEV**; FCEV is **unverified and out of scope**. | OQ-07 resolved as an owner scope decision; E03 remains `READY_TO_RESEARCH` for BEV only. | No FCEV eligibility is asserted or inferred from zero-CO2 wording. |
| OD-06 | E09 | **Official wording governs** the §57a schedule/grace interpretation; the grace period **must not affect costs until evidenced**. | OQ-15 updated with a cost guard; E09 remains `READY_TO_RESEARCH`. | No ÖAMTC/ARBÖ page was retrieved; no cost calculation changed. |
| OD-07 | E10 | EUR **35.00** average inspection and EUR **15.00** reinspection are approved as **owner modelling proxies**, dated **2026-11-30**. | Acceptance path B satisfied; E10 becomes `OWNER_DECIDED`; OQ-26 resolved. | Not derived from membership discounts; no official-source retrieval performed. |
| OD-08 | E17 | **5 years** and **15,000 km/year** are approved as the default scenario, dated **2026-11-30**. | OQ-27 recorded as resolved; E17 becomes `OWNER_DECIDED`. | No TCO output, pack default or published artifact changed. |
| OD-09 | E19 | The cut-off is **2026-11-30**; material means changes that affect either accepted result. | OQ-17 scope definition resolved; E19 remains `PENDING_OWNER` pending the actual dated statement. | No forward-looking legal-change research was performed. |
| OD-10 | E04 | VAT non-recovery is **PENDING owner confirmation**. | E04 remains `PENDING_OWNER`; both required acceptance fields still apply. | Neither the official net-base rule nor VAT non-recovery was verified. |

## Status effects summary

| Status | Items | Count |
| --- | --- | --- |
| READY_TO_RESEARCH | E01, E02a, E03 (BEV only), E05, E07, E09 | 6 |
| BLOCKED_BY_SCOPE | E02b, E14, E15, E16, E22 | 5 |
| OWNER_DECIDED | E08, E10, E17 | 3 |
| PENDING_OWNER | E04, E06, E11, E12, E13, E18, E19, E20, E21, E23 | 10 |
| **Total** | 23 evidence requests; E02a/E02b are two research rows under one request | **24** |

- `OWNER_DECIDED` means the owner path is satisfied in documentation; it is **not** a verification claim.
- `PENDING_EVIDENCE` is **no longer used**: E06 was corrected to `PENDING_OWNER` because the official wording has not been supplied and a recorded governing standard does not close the item.
- `READY_TO_RESEARCH` still does **not** authorize retrieval.

## Proposed final retrieval-GO decision block (not granted)

**Status:** PROPOSED ONLY. This block does **not** grant retrieval, evidence acceptance, pack amendment, TCO regeneration, publication-proposal, or catalog-promotion authority. Each gate in the checklist below requires a **separate dated owner `GO`**; a combined, undated, or implied GO is invalid.

| Field | Required proposed wording |
| --- | --- |
| Decision ID | **OD-11 (proposed; not granted)** |
| Decision date | **TO_BE_DATED_BY_OWNER** — the owner must insert an explicit `YYYY-MM-DD`; no date is implied by this documentation-only revision. |
| Authorized hosts | Exactly the owner-specified hosts `bmf.gv.at`, `oeamtc.at`, and `arboe.at`; the only permitted URL authorities are the exact `www.` forms in the candidate URL list below (`www.bmf.gv.at`, `www.oeamtc.at`, `www.arboe.at`). No other host, redirect target, provider service, paid source, credentialed source, or search-discovery expansion is authorized. |
| In-scope items | **Only** E01, E02a, E03 BEV scope, E05, E06 conditional, E07 and E09. |
| E06 condition | **Conditional:** E06 retrieval is limited to official BMF mass-basis and tier-method wording, remains `PENDING_OWNER`, and is subordinate to the unresolved E23 source-authority decision. No `curb_mass_kg` finding may be inferred. |
| Excluded items | **E02b, E14, E15, E16 and E22 are excluded** from this retrieval request and remain `BLOCKED_BY_SCOPE`. No official source discovery for them is authorized. |
| Candidate URLs | Only the exact URLs listed under "Exact candidate URLs requiring owner authorization" below; all are `TO_VERIFY`. |
| Exact fields to extract | Only the fields listed under "Exact fields to extract per item" below; no additional item, year, or rule may be added without a new dated owner decision. |
| Required artifact metadata | For every artifact: **URL, title, publication date if available, retrieval date, licence/terms, relevant excerpt, page/section**. |
| Fail-closed rule | If any required value, excerpt, metadata field, host authorization, or URL authorization is absent, stop for that item; mark it not verified, record the gap, and do not amend a pack, regenerate TCO, promote, or publish. |
| Inferred-value prohibition | No value, date, scope, mass basis, tier method, grace-period direction, or later-year ICE rule may be inferred, interpolated, extrapolated, derived from repository YAML/tests, or carried over from another item. |
| Promotion/publication prohibition | Retrieval GO does **not** authorize evidence acceptance, pack amendment, TCO regeneration, publication proposal, or catalog promotion. Each of those requires its own separate, explicitly dated owner GO. |

### Exact candidate URLs requiring owner authorization (all `TO_VERIFY`)

- E01 — TO_VERIFY — `https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/normverbrauchsabgabe-uebersicht/nova-steuersatz/rechtslage_ab_1_juli_2025.html`; TO_VERIFY — `STATUTORY_PROVISION_OR_OFFICIAL_BMF_DOCUMENT_FOR_COMPLETE_2026_NOVA_FORMULA`.
- E02a — TO_VERIFY — `https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/normverbrauchsabgabe-uebersicht/nova-steuersatz/rechtslage_ab_1_juli_2025.html`; TO_VERIFY — `STATUTORY_PROVISION_OR_OFFICIAL_BMF_DOCUMENT_FOR_COMPLETE_2025_NOVA_FORMULA`.
- E03 (BEV only) — TO_VERIFY — `https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/normverbrauchsabgabe-uebersicht/nova-befreiung.html`.
- E05 — TO_VERIFY — `https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/motorbezogene-versicherungsteuer/steuersatz-motorbezogene-vers.html`; TO_VERIFY — `https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/motorbezogene-versicherungsteuer/befreiungen-motorbezogene-vers/informationen-zur-gratis-vignette.html`.
- E06 (conditional) — TO_VERIFY — `https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/motorbezogene-versicherungsteuer/steuersatz-motorbezogene-vers.html`.
- E07 — TO_VERIFY — `https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/motorbezogene-versicherungsteuer/steuersatz-motorbezogene-vers.html`.
- E09 — TO_VERIFY — `https://www.oeamtc.at/fahrzeug/begutachtung/`; TO_VERIFY — `https://www.arboe.at/themen/auto-fuehrerschein/pickerl/`.

### Exact fields to extract per item

- E01 — the complete 2026 NoVA formula: all eight parameters (`co2_deduction_gkm`, `divisor`, `min_percentage`, `max_percentage`, `rounding`, `malus_threshold_gkm`, `malus_eur_per_gkm`, `fixed_deduction_eur`), effective date and M1 scope. An overview page alone is insufficient.
- E02a — the complete 2025 NoVA formula: 2025 `co2_deduction_gkm` plus divisor, min/max, rounding, malus threshold/rate, fixed deduction where applicable, effective date and M1 scope. No interpolation from 2026 is permitted.
- E03 (BEV only) — explicit zero-CO2/electric BEV NoVA exemption wording, effective date, M1 scope and hybrid/other-fuel exclusion wording where stated. FCEV eligibility is **not** in scope.
- E05 — `45 kW` deduction, `10 kW` minimum, power tiers 35/0.25, 60/0.35, above 60/0.45 EUR/kW, 2025-04-01 effective date, M1 BEV scope, plus transition evidence for the end of the pre-2025-04-01 exemption, tier start date and first-registration rule.
- E06 (conditional) — `900 kg` deduction, `200 kg` minimum, tiers 500/0.015, 1200/0.030, above 1200/0.045 EUR/kg, exact statutory mass basis, tier application method, 2025-04-01 effective date and M1 BEV scope. `curb_mass_kg` is not evidence.
- E07 — `59 kW` power deduction, `97 g/km` CO2 deduction, `5 kW` and `5 g/km` minima, `0.72 EUR` rate, effective date, M1 petrol/diesel/HEV scope and calculation-year attachment wording if stated; no 2028–2029 inference.
- E09 — `3-2-1-1-1` interval schedule, four-month grace period, whether grace applies before/after/both due date, vehicle-class scope, and agreement or discrepancy between ÖAMTC and ARBÖ. No cost effect until evidenced.

## Final owner-GO checklist (separate, explicitly dated gates)

A single blanket GO is not sufficient. Each row below must receive its own dated owner `GO` entry before that action occurs.

| Gate | Scope authorized if GO is dated | Dated owner GO required | Current state |
| --- | --- | --- | --- |
| Retrieval GO | Exact hosts, exact candidate URLs, exact fields and metadata as specified in OD-11 (proposed) only. | `GO` + `YYYY-MM-DD` entered by owner for this gate only. | **NOT GRANTED — date required** |
| Evidence acceptance GO | Acceptance or rejection of each retrieved artifact and its fields; E23 source-authority resolution where applicable. | `GO` + `YYYY-MM-DD` per accepted item/set. | **NOT GRANTED — date required** |
| Pack amendment GO | Any `country-packs/AT/*.yaml` or tax-rule data change. | `GO` + `YYYY-MM-DD` identifying the exact amendment. | **NOT GRANTED — date required** |
| TCO regeneration GO | Any regeneration of TCO results or artifact inputs. | `GO` + `YYYY-MM-DD` identifying the allowed run and outputs. | **NOT GRANTED — date required** |
| Publication proposal GO | Any draft publication proposal only; not a live publication. | `GO` + `YYYY-MM-DD` identifying the proposal scope. | **NOT GRANTED — date required** |
| Catalog promotion GO | Any catalog, staging, variant, or promotion-state change. | `GO` + `YYYY-MM-DD` identifying the exact record and promotion boundary. | **NOT GRANTED — date required** |

## Boundaries reaffirmed

No external page was retrieved. No provider, paid or credentialed call occurred. No EVIDENCE_REQUEST.md file, tax pack, TCO output, guard, catalog record, promotion state, issue, merge, or direct push to `main` was changed. All external URLs in the companion documents remain marked `TO_VERIFY`.
