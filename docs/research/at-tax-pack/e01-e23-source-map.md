# Austrian tax-pack evidence source map — E01–E23

**Purpose:** make each owner evidence request reviewable by mapping it to exact repository paths, official-source pointers already recorded in the repository, effective-date scope, expected evidence type, and acceptance criterion.

**Scope:** repository-context research only. No official page was retrieved, no source was verified, no tax-pack value was confirmed, and no legal conclusion is asserted. Every source URL below is a **TO_VERIFY** placeholder even where the repository records a URL.

**Branch base:** `7ade7187f9561e1d3cf9033e42c8427b26fb204b` (`main` at handover `CARAUTOPSY-SESSION-OPENCODE-20261129-2130-001`).

**Evidence-request location:** the E01–E23 `EVIDENCE_REQUEST.md` files are present on open PR #185 head `05f228378d846258d09ba0e35c04f24053f4fe98`, at `docs/evidence/at-tax-pack/owner-supplied/E<NN>/EVIDENCE_REQUEST.md`. They are **not** present at the branch base or on `main`; the task's alternative directory name `docs/at-tax-pack-evidence-requests-20261129/` was not found in any fetched ref. Paths below are the exact paths on PR #185 and are not rendered as internal links because those files do not exist on this research branch.

**Companion documents:** [research plan](e01-e23-research-plan.md) · [open questions](e01-e23-open-questions.md)

## Status definitions

- **READY_TO_RESEARCH** — an official source pointer (publisher plus page/section) is identifiable from repository context; retrieval still requires owner authorization.
- **BLOCKED_BY_SCOPE** — repository context does not identify an exact official source and the hard boundary forbids open-ended source discovery; owner-supplied evidence or an authorized source discovery decision is required.
- **PENDING_OWNER** — the request needs a dated owner statement, acceptance, scope decision, or exclusion decision independent of source retrieval.

**Confidence** describes the strength of the *repository pointer*, not verification of the underlying law: HIGH = repository contains a named instrument, publisher, page and date; MEDIUM = publisher/page identifiable but title/version/excerpt unchecked; LOW = no exact page, conflicting pointers, or owner-only value.

## Repository path index

| Subject | Exact repository path(s) |
| --- | --- |
| Tax definitions and calculations | `country-packs/AT/taxes.yaml`, `country-packs/AT/manifest.yaml`, `country-packs/AT/sources.yaml`, `country-packs/AT/defaults.yaml`, `country-packs/AT/inspections.yaml`, `country-packs/AT/incentives.yaml`, `scripts/tco_engine.py` |
| TCO publication path and draft-pack guard | `scripts/publish_tco.py` (`assert_tax_pack_publishable(taxes)` at module import), `scripts/tco_engine.py` (`assert_tax_pack_publishable`, `calculate_tco`, `publication_metadata`), `scripts/tco_publication.py` (`PUBLICATION_PATH = apps/web/public/data/autopsies.json`, `draft_publication_proposal`), `apps/web/public/data/autopsies.json` |
| Accepted catalog records | `catalog/variants/tesla.model-3.highland.rwd-60.json`, `catalog/variants/vw.tiguan.2026.tdi-150.json` |
| Existing staging / candidate records | Named in handover as `docs/research/staging-research-task-queue-2026-11-29.json`, `docs/research/staging-owner-decision-dossier-2026-11-29.json`, `docs/research/staging-completion-worksheet-2026-11-29.csv`; **not present** at branch base, `main`, or fetched PR refs — see open question OQ-02 |
| Tests and validation scripts | `tests/test_at_tax_2026_rules.py`, `tests/test_tco_engine.py`, `tests/test_tco_publication.py`, `tests/test_tco_readiness.py`, `scripts/validate_tco_readiness.py`, `country-packs/AT/tests/test_tesla_model_3.yaml` |
| Owner decision / gaps context | `docs/operations/AT_TAX_PACK_VERIFICATION_DECISION_2026-11-29.md` and `docs/operations/AT_TAX_PACK_EVIDENCE_GAPS_ADDENDUM_2026-11-29.md` (present on current `main` after PR #181/#182, not at branch base) |
| Historical statutory pointers | `docs/data-sources/statutory/at-rules-v1.json`, `docs/data-sources/statutory/at-2017-2019-research.md`, `data/research/taxation_dossiers_20261129.json` |

## E01 — BMF NoVA rate formula — 2026 M1

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E01/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** 2026 `co2_deduction_gkm` (draft 91), `divisor` (5), `min_percentage` (0), `max_percentage` (80), `rounding` (`commercial_half_up`), `malus_threshold_gkm` (155), `malus_eur_per_gkm` (80), `fixed_deduction_eur` (350); each with effective date and M1 scope.
- **Official source to consult:** Bundesministerium für Finanzen (BMF); NoVA → NoVA-Steuersatz → "Rechtslage ab 1. Juli 2025" page path recorded in `country-packs/AT/taxes.yaml` (`at-bmf-nova`) and `data/research/taxation_dossiers_20261129.json`. Exact page title/version and relevant section heading: TO_VERIFY.
- **Current legal/instrument reference identifiable from repository:** BMF "Rechtslage ab 1. Juli 2025"; `taxes.yaml` sets `nova.effective_from: 2025-07-01`. The statute for the 2025–2029 formula is **not** identified in the repository (the named `NoVAG 1991 § 3 Abs. 1 Z 1` in `at-rules-v1.json` concerns the zero-CO2 exemption only).
- **Effective-date scope required:** M1 first registered in 2026; legal position from 2025-07-01; confirm whether rules attach to registration year or calculation year (see OQ-04).
- **Evidence type expected:** official BMF URL/PDF/document, or commissioned legal/tax attestation.
- **Acceptance criterion:** every listed 2026 parameter is explicitly stated in attributable official material; no value may be inferred (E01 request).
- **Research status:** READY_TO_RESEARCH.
- **Research notes:** all eight draft values are in `country-packs/AT/taxes.yaml` under `nova.annual_rules.2026`; `tests/test_at_tax_2026_rules.py` exercises them but is not evidence. The repository-recorded URL and retrieval date `2026-11-10` are unverified here.
- **Direct source URL:** TO_VERIFY — `https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/normverbrauchsabgabe-uebersicht/nova-steuersatz/rechtslage_ab_1_juli_2025.html` (repository-recorded pointer, not fetched).
- **Confidence:** MEDIUM.
- **Warning:** repository context does not supply an official excerpt or a statutory citation for the 2026 formula; the pointer alone cannot establish any value.

## E02 — BMF NoVA temporal schedule — 2025 and 2027–2029

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E02/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** 2025 `co2_deduction_gkm` (draft 94), 2027 (88), 2028 (85), 2029 (82), with divisor, min/max, rounding, malus threshold/rate and fixed deduction per year; effective dates and scope.
- **Official source to consult:** BMF NoVA → NoVA-Steuersatz → "Rechtslage ab 1. Juli 2025" for the post-July-2025 position; historical BMF NoVA 2014–2019 page path is recorded in `at-rules-v1.json` but does not cover 2027–2029. No repository pointer to official 2027, 2028 or 2029 NoVA pages.
- **Current legal/instrument reference identifiable from repository:** none for 2027–2029; repository contains only draft YAML values.
- **Effective-date scope required:** 2025 (partial-year ambiguity), 2027, 2028, 2029; M1; confirm registration-year basis.
- **Evidence type expected:** official BMF URL/PDF/document or commissioned attestation, one source per yearly value.
- **Acceptance criterion:** all yearly values explicitly stated in attributable official material; no interpolation permitted (E02 request).
- **Research status:** BLOCKED_BY_SCOPE.
- **Research notes:** the monotonic sequence 94/91/88/85/82 is present only in draft YAML; it must not be presented as enacted law. No source discovery is permitted in this task.
- **Direct source URL:** TO_VERIFY — `https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/normverbrauchsabgabe-uebersicht/nova-steuersatz/rechtslage_ab_1_juli_2025.html` for the 2025 position; TO_VERIFY — `NO_SOURCE_IN_REPOSITORY_FOR_2027_2028_2029`.
- **Confidence:** LOW.
- **Warning:** repository context is insufficient to identify the official source for 2027–2029; owner evidence or an authorized discovery decision is required.

## E03 — BMF NoVA exemption — BEV/FCEV

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E03/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** explicit BEV and FCEV NoVA exemptions, effective dates and scope for M1 in 2026.
- **Official source to consult:** BMF; NoVA → "nova-befreiung" page path recorded in `docs/data-sources/statutory/at-rules-v1.json` and `data/research/taxation_dossiers_20261129.json`; publisher recorded as Bundesministerium für Finanzen (BMF). Exact section heading/version: TO_VERIFY.
- **Current legal/instrument reference identifiable from repository:** `§ 3 Abs. 1 Z 1 NoVAG 1991` for zero-CO2 electric/hydrogen vehicles, applicable from 2014-03-01 per `at-rules-v1.json`; hybrids with another fuel source excluded. FCEV-specific wording beyond "hydrogen" is not identified in the repository.
- **Effective-date scope required:** 2026 M1 BEV and FCEV; historical starting date 2014-03-01 recorded but must be confirmed for the 2026 scope.
- **Evidence type expected:** official BMF URL/PDF/document or commissioned attestation.
- **Acceptance criterion:** both exemptions explicitly stated; exemption may not be inferred from `co2_wltp_gpkm = 0` (E03 request).
- **Research status:** READY_TO_RESEARCH.
- **Research notes:** pack has `nova.exemptions: [bev, fcev]`; `incentives.yaml` also states M1 BEV NoVA exemption. These are repository assertions, not verification.
- **Direct source URL:** TO_VERIFY — `https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/normverbrauchsabgabe-uebersicht/nova-befreiung.html` (repository-recorded pointer, not fetched).
- **Confidence:** MEDIUM (HIGH for the recorded citation string, MEDIUM because page/version/excerpt unchecked).
- **Warning:** only the BEV/zero-CO2 rule has a named statute in the repository; FCEV eligibility requires explicit official wording.

## E04 — NoVA price base / VAT treatment

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E04/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** official net-of-VAT/NoVA purchase-base rule; dated owner statement that VAT is not recoverable for the private-purchase TCO assumption.
- **Official source to consult:** BMF NoVA page path recorded in `country-packs/AT/taxes.yaml` (`at-bmf-nova`) and the older path in `country-packs/AT/sources.yaml`; exact section on the tax base: TO_VERIFY.
- **Current legal/instrument reference identifiable from repository:** none; only the `nova.description` sentence in `country-packs/AT/taxes.yaml`.
- **Effective-date scope required:** purchase used in the 2026 TCO assumption; owner statement must be dated.
- **Evidence type expected:** official BMF URL/PDF/document plus dated written owner statement or commissioned attestation.
- **Acceptance criterion:** both net-base rule and non-recovery assumption explicitly documented with dates and attribution (E04 request).
- **Research status:** PENDING_OWNER.
- **Research notes:** the owner-side VAT non-recovery statement is missing; official-source research alone cannot satisfy the request. Two repository URL variants exist for BMF NoVA (see OQ-06).
- **Direct source URL:** TO_VERIFY — `https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/normverbrauchsabgabe-uebersicht/nova-steuersatz/rechtslage_ab_1_juli_2025.html`; TO_VERIFY — `https://www.bmf.gv.at/themen/steuern/verkehr-und-immobilien/normverbrauchsabgabe.html`.
- **Confidence:** LOW.
- **Warning:** repository context supplies no legal citation for the price-base rule and no owner statement; neither factual field is established.

## E05 — Motorbezogene Versicherungssteuer — BEV M1 power tiers

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E05/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** `deduction_kw` 45, `minimum_taxable_kw` 10, tiers `up_to_kw: 35 → 0.25`, `up_to_kw: 60 → 0.35`, above 60 → `0.45` EUR/kW; effective 2025-04-01; M1 BEV scope.
- **Official source to consult:** BMF → Kraftfahrzeuge → Motorbezogene Versicherungssteuer → "Steuersatz motorbezogene Vers" page path recorded in `country-packs/AT/taxes.yaml` (`at-bmf-motorbez`), `data/research/taxation_dossiers_20261129.json`, and `docs/operations/AT_TAX_PACK_EVIDENCE_GAPS_ADDENDUM_2026-11-29.md`. Exact title/version/section: TO_VERIFY.
- **Current legal/instrument reference identifiable from repository:** `BSMG 2025, BGBl. I Nr. 7/2025, effective 2025-04-01` is recorded in `docs/data-sources/statutory/at-rules-v1.json` as ending the BEV motor-tax exemption; exact tier statute not recorded.
- **Effective-date scope required:** from 2025-04-01; M1 BEV first registrations; confirm transition from the pre-2025-04-01 exemption.
- **Evidence type expected:** official BMF URL/PDF/document or commissioned attestation.
- **Acceptance criterion:** all BEV power-tier values and the effective date explicitly stated in attributable official material (E05 request).
- **Research status:** READY_TO_RESEARCH.
- **Research notes:** values are in `country-packs/AT/taxes.yaml` → `motorbezogene_versicherungssteuer.bev_m1.power`; BMF examples are exercised in `tests/test_at_tax_2026_rules.py`, but tests are not legal evidence. E23 authority decision is a dependency.
- **Direct source URL:** TO_VERIFY — `https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/motorbezogene-versicherungsteuer/steuersatz-motorbezogene-vers.html` (repository-recorded pointer, not fetched).
- **Confidence:** MEDIUM.
- **Warning:** the repository records the page and a related instrument but no excerpt proving the tier table.

## E06 — Motorbezogene Versicherungssteuer — BEV M1 weight tiers

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E06/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** `deduction_kg` 900, `minimum_taxable_kg` 200, tiers `up_to_kg: 500 → 0.015`, `up_to_kg: 1200 → 0.030`, above 1200 → `0.045` EUR/kg; effective 2025-04-01; M1 BEV scope.
- **Official source to consult:** same BMF Versicherungssteuer rate page as E05; exact weight-tier section: TO_VERIFY.
- **Current legal/instrument reference identifiable from repository:** `BSMG 2025, BGBl. I Nr. 7/2025, effective 2025-04-01` recorded in `at-rules-v1.json`; exact weight-tier statute not recorded.
- **Effective-date scope required:** from 2025-04-01; M1 BEV; confirm whether `own_weight_kg` or `max_permissible_mass_kg` is the statutory basis (see OQ-08).
- **Evidence type expected:** official BMF URL/PDF/document or commissioned attestation.
- **Acceptance criterion:** all BEV weight-tier values and the effective date explicitly stated in attributable official material (E06 request).
- **Research status:** READY_TO_RESEARCH.
- **Research notes:** values are in `country-packs/AT/taxes.yaml` → `motorbezogene_versicherungssteuer.bev_m1.weight`.
- **Direct source URL:** TO_VERIFY — `https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/motorbezogene-versicherungsteuer/steuersatz-motorbezogene-vers.html` (repository-recorded pointer, not fetched).
- **Confidence:** MEDIUM.
- **Warning:** no repository excerpt or exact statutory section for weight tiers; the mass-basis definition is unresolved.

## E07 — Motorbezogene Versicherungssteuer — ICE 2026

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E07/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** 2026 ICE `power_deduction_kw` 59, `co2_deduction_gpkm` 97, `minimum_taxable_kw` 5, `minimum_taxable_gpkm` 5, `rate_eur` 0.72; effective date and M1 ICE scope.
- **Official source to consult:** same BMF Versicherungssteuer rate page as E05/E06; exact 2026 ICE row/section: TO_VERIFY.
- **Current legal/instrument reference identifiable from repository:** none for 2026 ICE values; repository has historical pre-2020 tiers in `at-rules-v1.json` only.
- **Effective-date scope required:** 2026 M1 diesel/petrol/HEV; confirm first-registration-year basis used by `scripts/tco_engine.py::motor_monthly`.
- **Evidence type expected:** official BMF URL/PDF/document or commissioned attestation.
- **Acceptance criterion:** each 2026 ICE value explicitly stated in attributable official material; no inference (E07 request).
- **Research status:** READY_TO_RESEARCH.
- **Research notes:** affected accepted result is `vw.tiguan.2026.tdi-150` (`ice_diesel`, CO2 152 g/km); E22 is a dependency for the five-year horizon reaching 2028–2029.
- **Direct source URL:** TO_VERIFY — `https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/motorbezogene-versicherungsteuer/steuersatz-motorbezogene-vers.html` (repository-recorded pointer, not fetched).
- **Confidence:** MEDIUM.
- **Warning:** repository identifies the publisher page but not an official excerpt or statutory citation for the 2026 ICE row.

## E08 — Motorbezogene Versicherungssteuer — PHEV temporal rules

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E08/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** PHEV yearly values 2024–2029: power deductions 61/60/59/58/57/56 kW; CO2 deductions 13/12/24/24/36/35 g/km; minima 5 kW and 5 g/km; `rate_eur` 0.72; or a dated owner decision excluding PHEV rules from verification scope.
- **Official source to consult:** same BMF Versicherungssteuer rate page as E05–E07; exact PHEV rows by year: TO_VERIFY.
- **Current legal/instrument reference identifiable from repository:** none for the PHEV schedule.
- **Effective-date scope required:** 2024 through 2029; M1 PHEV; no accepted result directly affected, retained for pack completeness.
- **Evidence type expected:** official BMF URL/PDF/document, commissioned attestation, or dated written owner statement of exclusion.
- **Acceptance criterion:** either all yearly PHEV values explicitly evidenced, or owner formally excludes them (E08 request).
- **Research status:** PENDING_OWNER.
- **Research notes:** owner scope decision may avoid six years of source verification; source research alone cannot close this item.
- **Direct source URL:** TO_VERIFY — `https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/motorbezogene-versicherungsteuer/steuersatz-motorbezogene-vers.html` (repository-recorded pointer, not fetched).
- **Confidence:** MEDIUM for the pointer, LOW for the values.
- **Warning:** draft PHEV CO2 deductions are non-monotonic (13, 12, 24, 24, 36, 35); no official excerpt in repository explains this.

## E09 — §57a inspection intervals and grace period

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E09/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** intervals `[3, 2, 1, 1, 1]` years and grace period `4` months; authoritative wording including whether grace applies before and/or after due date.
- **Official source to consult:** ÖAMTC; Fahrzeug → Begutachtung page, and ARBÖ; Themen → Auto/Führerschein → Pickerl-Check page, both recorded in `country-packs/AT/inspections.yaml` with publisher names ÖAMTC and ARBÖ. Exact page titles/sections: TO_VERIFY.
- **Current legal/instrument reference identifiable from repository:** `§57a Begutachtung (Pickerl)`; repository comment records effective from 2012-07-01 ("3-2-1-1-1" rule), unverified.
- **Effective-date scope required:** applicable to both accepted results; confirm vehicle-class scope from `applies_to` in `inspections.yaml`.
- **Evidence type expected:** official ÖAMTC/ARBÖ URL or PDF/document, or commissioned attestation.
- **Acceptance criterion:** schedule and grace period explicitly stated in attributable authoritative material (E09 request).
- **Research status:** READY_TO_RESEARCH.
- **Research notes:** repository contains two independent source pointers; cross-check both, but do not treat either as verified until inspected under authorization.
- **Direct source URL:** TO_VERIFY — `https://www.oeamtc.at/fahrzeug/begutachtung/`; TO_VERIFY — `https://www.arboe.at/themen/auto-fuehrerschein/pickerl/`.
- **Confidence:** MEDIUM.
- **Warning:** neither page's relevant excerpt nor the statutory §57a text is in the repository.

## E10 — §57a inspection cost proxy

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E10/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** `average_cost_eur` 35.00 and `reinspection_cost_eur` 15.00, each with retrieval date and scope.
- **Official source to consult:** ÖAMTC/ARBÖ pages from E09 if they publish cost figures; otherwise owner-supplied attributable material.
- **Current legal/instrument reference identifiable from repository:** none; these are `defaults` proxies in `country-packs/AT/inspections.yaml`, not statutory fees.
- **Effective-date scope required:** as-of date for both proxies; both accepted results.
- **Evidence type expected:** official ÖAMTC/ARBÖ URL/PDF, dated written owner statement, or commissioned attestation.
- **Acceptance criterion:** both costs explicitly attributable with a retrieval date (E10 request).
- **Research status:** PENDING_OWNER.
- **Research notes:** official pages may not state a single "average" cost; owner must approve the proxy even if a page is located.
- **Direct source URL:** TO_VERIFY — `https://www.oeamtc.at/fahrzeug/begutachtung/`; TO_VERIFY — `https://www.arboe.at/themen/auto-fuehrerschein/pickerl/`.
- **Confidence:** LOW.
- **Warning:** repository contains no attributable cost evidence or retrieval date for these values.

## E11 — Tyre replacement interval and cost

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E11/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** interval 30,000 km and cost EUR 800, both attributed/approved.
- **Official source to consult:** no official source pointer in repository; owner-supplied attributable URL/document or dated owner approval.
- **Current legal/instrument reference identifiable from repository:** none; values are `country-packs/AT/defaults.yaml` → `tyres`.
- **Effective-date scope required:** both accepted results; approval date required.
- **Evidence type expected:** official URL/PDF, dated owner statement, or commissioned attestation.
- **Acceptance criterion:** both values explicitly approved with attribution (E11 request).
- **Research status:** PENDING_OWNER.
- **Research notes:** no offline research path identifies an authoritative single interval/cost; invariant across powertrains must be confirmed (OQ-11).
- **Direct source URL:** TO_VERIFY — `NO_SOURCE_IN_REPOSITORY`.
- **Confidence:** LOW.
- **Warning:** repository context is insufficient to identify any official source for this item.

## E12 — Maintenance annual proxy — BEV and ICE

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E12/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** BEV EUR 150/year and ICE EUR 450/year, attributed/approved.
- **Official source to consult:** no official source pointer in repository; owner-supplied evidence or dated approval.
- **Current legal/instrument reference identifiable from repository:** none; values are `country-packs/AT/defaults.yaml` → `maintenance`.
- **Effective-date scope required:** both accepted results; approval date required.
- **Evidence type expected:** official URL/PDF, dated owner statement, or commissioned attestation.
- **Acceptance criterion:** both values explicitly approved with attribution (E12 request).
- **Research status:** PENDING_OWNER.
- **Research notes:** no definition of included maintenance work or vehicle class in repository (OQ-11).
- **Direct source URL:** TO_VERIFY — `NO_SOURCE_IN_REPOSITORY`.
- **Confidence:** LOW.
- **Warning:** repository context is insufficient to identify any official source; these are modelling proxies.

## E13 — Insurance annual proxy — BEV and ICE

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E13/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** BEV EUR 900/year and ICE EUR 1100/year, attributed/approved.
- **Official source to consult:** no official source pointer in repository; owner-supplied evidence or dated approval. Do not conflate with `motorbezogene_versicherungssteuer` in E05–E08/E22–E23.
- **Current legal/instrument reference identifiable from repository:** none; values are `country-packs/AT/defaults.yaml` → `insurance_proxy`.
- **Effective-date scope required:** both accepted results; approval date required.
- **Evidence type expected:** official URL/PDF, dated owner statement, or commissioned attestation.
- **Acceptance criterion:** both values explicitly approved with attribution (E13 request).
- **Research status:** PENDING_OWNER.
- **Research notes:** no coverage/scope definition in repository (OQ-11).
- **Direct source URL:** TO_VERIFY — `NO_SOURCE_IN_REPOSITORY`.
- **Confidence:** LOW.
- **Warning:** repository context is insufficient to identify any official source; these are modelling proxies.

## E14 — Electricity tariff — E-Control

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E14/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** EUR 0.35/kWh with exact value and effective date, from E-Control evidence.
- **Official source to consult:** E-Control Austria; exact tariff page/section not identified. Repository records only the E-Control homepage in `country-packs/AT/sources.yaml` (`at-econtrol`) and no tariff URL in `taxes.yaml`/`defaults.yaml`.
- **Current legal/instrument reference identifiable from repository:** none.
- **Effective-date scope required:** tariff effective date and applicability to the Tesla Model 3 assumption; 5-year horizon in E17.
- **Evidence type expected:** official E-Control URL/PDF/document or commissioned attestation.
- **Acceptance criterion:** tariff explicitly stated with effective date and exact value (E14 request).
- **Research status:** BLOCKED_BY_SCOPE.
- **Research notes:** homepage is not an attributable tariff source; owner must supply the exact page/document or authorize discovery (OQ-12).
- **Direct source URL:** TO_VERIFY — `https://www.e-control.at/` (homepage only, repository-recorded pointer, not fetched).
- **Confidence:** LOW.
- **Warning:** repository context is insufficient to identify the official tariff source; no effective date is recorded.

## E15 — Petrol price assumption

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E15/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** EUR 1.65/L, attributed with dates or formally excluded from scope.
- **Official source to consult:** no price-source pointer in repository; owner-supplied URL/PDF/statement required.
- **Current legal/instrument reference identifiable from repository:** none; value is `country-packs/AT/defaults.yaml` → `fuel.petrol_eur_l`.
- **Effective-date scope required:** date of price observation and applicability to the TCO horizon; affected result is `vw.tiguan.2026.tdi-150` (diesel, so petrol may be out of scope — see OQ-13).
- **Evidence type expected:** official URL/PDF, dated owner statement, or commissioned attestation.
- **Acceptance criterion:** value explicitly approved or formally excluded from scope (E15 request).
- **Research status:** BLOCKED_BY_SCOPE.
- **Research notes:** no date, geography, or series definition in repository.
- **Direct source URL:** TO_VERIFY — `NO_SOURCE_IN_REPOSITORY`.
- **Confidence:** LOW.
- **Warning:** repository context is insufficient to identify any official source or observation date.

## E16 — Diesel price assumption

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E16/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** EUR 1.55/L with dates and attribution.
- **Official source to consult:** no price-source pointer in repository; owner-supplied URL/PDF/statement required.
- **Current legal/instrument reference identifiable from repository:** none; value is `country-packs/AT/defaults.yaml` → `fuel.diesel_eur_l`.
- **Effective-date scope required:** date of observation and applicability over the 5-year horizon for `vw.tiguan.2026.tdi-150`.
- **Evidence type expected:** official URL/PDF, dated owner statement, or commissioned attestation.
- **Acceptance criterion:** value explicitly stated in attributable material with dates (E16 request).
- **Research status:** BLOCKED_BY_SCOPE.
- **Research notes:** no official series, geography, or date is recorded; do not substitute petrol evidence.
- **Direct source URL:** TO_VERIFY — `NO_SOURCE_IN_REPOSITORY`.
- **Confidence:** LOW.
- **Warning:** repository context is insufficient to identify any official source or observation date.

## E17 — Horizon and annual kilometres

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E17/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** 5-year horizon and 15,000 km/year, both with dated owner approval.
- **Official source to consult:** no official source applicable; dated owner statement required.
- **Current legal/instrument reference identifiable from repository:** none; values are `country-packs/AT/defaults.yaml` → `horizon_years_default`, `annual_km_default`, also mirrored in the published artifact envelope.
- **Effective-date scope required:** approval date; applied to both accepted results and to E14–E16 consumption calculations.
- **Evidence type expected:** dated written owner statement or commissioned attestation.
- **Acceptance criterion:** both values explicitly approved with a date (E17 request).
- **Research status:** PENDING_OWNER.
- **Research notes:** also drives the E22 five-year horizon reaching 2028–2029.
- **Direct source URL:** TO_VERIFY — `NO_SOURCE_IN_REPOSITORY` (owner statement, not a URL).
- **Confidence:** LOW.
- **Warning:** no dated approval exists in repository context.

## E18 — Regional, vehicle-class, fuel-type and ownership exceptions

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E18/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** dated statement enumerating every regional, vehicle-class, fuel-type and ownership exception that could affect either accepted result.
- **Official source to consult:** no single official source can close this; owner-supplied statement or commissioned attestation.
- **Current legal/instrument reference identifiable from repository:** none; `inspections.yaml` has `applies_to`/`exemptions`, but no tax-wide exception register.
- **Effective-date scope required:** statement date and coverage through the E17 horizon.
- **Evidence type expected:** dated written owner statement or commissioned attestation.
- **Acceptance criterion:** scope assumptions explicit and no unstated exception affects either accepted result (E18 request).
- **Research status:** PENDING_OWNER.
- **Research notes:** interacts with E03 (FCEV), E08 (PHEV), E09 (vehicle classes) and E22 (ICE applicability).
- **Direct source URL:** TO_VERIFY — `NO_SOURCE_IN_REPOSITORY` (owner statement, not a URL).
- **Confidence:** LOW.
- **Warning:** repository context contains no exception register for these dimensions.

## E19 — Pending legal or administrative changes through 2029

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E19/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** dated statement covering material rules through 2029 and identifying enacted or pending changes that could invalidate the pack.
- **Official source to consult:** owner-supplied statement or commissioned attestation; no repository pointer to a consolidated Austrian legislative watch source.
- **Current legal/instrument reference identifiable from repository:** `BSMG 2025, BGBl. I Nr. 7/2025` and historical NoVAG/BMF pointers only; no forward-looking register.
- **Effective-date scope required:** through 2029; statement date and "as of" cut-off required.
- **Evidence type expected:** dated written owner statement or commissioned attestation.
- **Acceptance criterion:** no unrecorded pending change can invalidate a material rule (E19 request).
- **Research status:** PENDING_OWNER.
- **Research notes:** E22 is a concrete instance of the gap this item must cover.
- **Direct source URL:** TO_VERIFY — `NO_SOURCE_IN_REPOSITORY` (owner statement, not a URL).
- **Confidence:** LOW.
- **Warning:** repository context provides no evidence about changes after the recorded 2026 rules.

## E20 — Accepted-catalog evidence — Tesla Model 3 Highland RWD 60

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E20/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** dated owner statement accepting `catalog/variants/tesla.model-3.highland.rwd-60.json`, or replacement attributable evidence for the accepted result.
- **Official source to consult:** no new official source required if owner accepts the existing record; otherwise owner-supplied attributable URL/PDF.
- **Current legal/instrument reference identifiable from repository:** not applicable (catalog acceptance, not legal rate).
- **Effective-date scope required:** acceptance date; record has offer `price_as_of: 2026-08-23` and `provenance.confidence: low` with an EV Database "field inventory check only" source.
- **Evidence type expected:** dated written owner statement, official URL/PDF, or commissioned attestation.
- **Acceptance criterion:** owner explicitly accepts the record or supplies replacement attributable evidence (E20 request).
- **Research status:** PENDING_OWNER.
- **Research notes:** published artifact result `tesla.model-3.highland.rwd-60` = EUR 198.60/month under envelope `AT@1.0.0`; do not treat that figure as newly verified.
- **Direct source URL:** TO_VERIFY — `https://ev-database.org/` (record-level pointer only, not fetched); owner statement TO_VERIFY.
- **Confidence:** LOW.
- **Warning:** repository context shows low-confidence provenance; acceptance cannot be inferred from catalog `status: current`.

## E21 — Accepted-catalog evidence — VW Tiguan 2026 TDI 150

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E21/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** dated owner statement accepting `catalog/variants/vw.tiguan.2026.tdi-150.json`, or replacement attributable evidence; no silent placeholder promotion.
- **Official source to consult:** no new official source required if owner accepts; otherwise owner-supplied attributable URL/PDF (record points to `https://www.volkswagen.at/`).
- **Current legal/instrument reference identifiable from repository:** not applicable (catalog acceptance, not legal rate).
- **Effective-date scope required:** acceptance date; offer `price_as_of: 2026-11-09`; record note says "Placeholder AT list price; verify against VW AT configurator"; `provenance.confidence: low`.
- **Evidence type expected:** dated written owner statement, official URL/PDF, or commissioned attestation.
- **Acceptance criterion:** owner explicitly accepts the record or supplies replacement attributable evidence; no placeholder may be silently promoted (E21 request).
- **Research status:** PENDING_OWNER.
- **Research notes:** published artifact result `vw.tiguan.2026.tdi-150` = EUR 387.16/month under envelope `AT@1.0.0`; do not treat that figure as newly verified.
- **Direct source URL:** TO_VERIFY — `https://www.volkswagen.at/` (record-level pointer only, not fetched); owner statement TO_VERIFY.
- **Confidence:** LOW.
- **Warning:** the repository itself labels the price a placeholder; acceptance requires an explicit owner decision.

## E22 — Motorbezogene Versicherungssteuer — ICE 2028–2029 applicability and rules

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E22/EVIDENCE_REQUEST.md` (PR #185 head); addendum `docs/operations/AT_TAX_PACK_EVIDENCE_GAPS_ADDENDUM_2026-11-29.md`.
- **Factual fields required:** explicit determination for ICE 2028 and 2029: applicability; rate, power/CO2 deductions, minima, thresholds, effective dates, vehicle/fuel scope, transition/phase-in/expiry/termination rules.
- **Official source to consult:** BMF Versicherungssteuer rate page path recorded in `taxes.yaml`/`data/research/taxation_dossiers_20261129.json`, plus any official BMF legal/administrative source supplied by owner. No repository pointer establishes ICE 2028–2029 applicability.
- **Current legal/instrument reference identifiable from repository:** none; `taxes.yaml` contains `annual_rules.2028` and `.2029` with `phev` only. `scripts/tco_engine.py::motor_monthly` fails closed when no yearly rule exists.
- **Effective-date scope required:** 2028 and 2029; M1 ICE; five-year horizon starting 2026 for `vw.tiguan.2026.tdi-150` (E17 dependency).
- **Evidence type expected:** official BMF URL/PDF/document or commissioned attestation.
- **Acceptance criterion:** explicit evidence-backed determination for both years; 2027 ICE rule may not be inferred to continue (E22 request).
- **Research status:** BLOCKED_BY_SCOPE.
- **Research notes:** repository context cannot answer applicability; owner evidence or authorized discovery required before any pack change (which is out of scope here).
- **Direct source URL:** TO_VERIFY — `https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/motorbezogene-versicherungsteuer/steuersatz-motorbezogene-vers.html` (repository-recorded pointer, not fetched).
- **Confidence:** LOW.
- **Warning:** repository context is insufficient to identify an official source for ICE 2028–2029; no inference from 2027 is permitted.

## E23 — Authoritative BMF source and full rate-table traceability

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E23/EVIDENCE_REQUEST.md` (PR #185 head); addendum `docs/operations/AT_TAX_PACK_EVIDENCE_GAPS_ADDENDUM_2026-11-29.md`.
- **Factual fields required:** exact document title/version, URL, publication date if available, retrieval date, licence/terms, and a rate-table extract covering BEV power/weight, ICE 2024–2027, PHEV 2024–2029, E22's ICE 2028–2029 determination, and transition/phase-in/expiry/termination rules.
- **Official source to consult:** BMF → Kraftfahrzeuge → Motorbezogene Versicherungssteuer → "Steuersatz motorbezogene Vers" page path recorded in `taxes.yaml`, `data/research/taxation_dossiers_20261129.json` and the addendum; publisher BMF. Exact title/version/section: TO_VERIFY.
- **Current legal/instrument reference identifiable from repository:** conflicting pointers — `country-packs/AT/sources.yaml` records `at-bmf-motorbez` as `https://www.bmf.gv.at/` while `taxes.yaml` and the dossier record the specific rate page; `at-rules-v1.json` records `BSMG 2025, BGBl. I Nr. 7/2025` for the 2025-04-01 BEV exemption end.
- **Effective-date scope required:** every Versicherungssteuer rule year used by both accepted results (2024–2029 where applicable), with document publication/retrieval dates.
- **Evidence type expected:** official BMF URL/PDF/document or commissioned attestation.
- **Acceptance criterion:** every Versicherungssteuer value traceable to the specific official BMF source or another dated official BMF source (E23 request).
- **Research status:** PENDING_OWNER.
- **Research notes:** E23 gates E05–E08 and E22 because it establishes source authority; the source-register discrepancy requires an owner decision, not a unilateral edit.
- **Direct source URL:** TO_VERIFY — `https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/motorbezogene-versicherungsteuer/steuersatz-motorbezogene-vers.html`; TO_VERIFY — `https://www.bmf.gv.at/` (conflicting register value).
- **Confidence:** LOW.
- **Warning:** repository context conflicts on the authoritative URL and contains no verified rate-table extract.

## Coverage summary

| Status | Items | Count |
| --- | --- | --- |
| READY_TO_RESEARCH | E01, E03, E05, E06, E07, E09 | 6 |
| BLOCKED_BY_SCOPE | E02, E14, E15, E16, E22 | 5 |
| PENDING_OWNER | E04, E08, E10, E11, E12, E13, E17, E18, E19, E20, E21, E23 | 12 |
| **Total** | E01–E23 | **23** |

No item is marked VERIFIED. No source URL, effective date, rate, threshold, or legal citation was checked against an official publication in this task.
