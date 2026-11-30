# Austrian tax-pack evidence source map — E01–E23

**Purpose:** make each owner evidence request reviewable by mapping it to exact repository paths, official-source pointers already recorded in the repository, effective-date scope, expected evidence type, and acceptance criterion.

**Scope:** repository-context research only. No official page was retrieved, no source was verified, no tax-pack value was confirmed, and no legal conclusion is asserted. Every source URL below is a **TO_VERIFY** placeholder even where the repository records a URL.

**Current PR head (before this reconciliation commit):** `de8cfbd5623532834f4d426534824b97b343c5f4`. **Live PR base:** `7ff010d202e6399e6114ae5004e6edae5f3494fb`. **Documented research baseline:** `7ade7187f9561e1d3cf9033e42c8427b26fb204b` (`main` at handover `CARAUTOPSY-SESSION-OPENCODE-20261129-2130-001`).

**Evidence-request location:** the E01–E23 `EVIDENCE_REQUEST.md` files are present on open PR #185 head `05f228378d846258d09ba0e35c04f24053f4fe98`, at `docs/evidence/at-tax-pack/owner-supplied/E<NN>/EVIDENCE_REQUEST.md`. They are **not** present at the branch base or on `main`; the task's alternative directory name `docs/at-tax-pack-evidence-requests-20261129/` was not found in any fetched ref. Paths below are the exact paths on PR #185 and are not rendered as internal links because those files do not exist on this research branch.

**Revision note:** `E02a` and `E02b` are two research rows under the **single original E02 evidence request** (`docs/evidence/at-tax-pack/owner-supplied/E02/EVIDENCE_REQUEST.md`); no separate `E02b` evidence request was created or should be created. All 23 evidence requests remain covered; the status table below therefore totals 24 research rows.

**Changed files on PR #186 (four):** docs/research/at-tax-pack/e01-e23-source-map.md, docs/research/at-tax-pack/e01-e23-research-plan.md, docs/research/at-tax-pack/e01-e23-open-questions.md, docs/research/at-tax-pack/owner-decisions-20261130.md. The 10/27/33/14 unittest counts recorded for this PR are documented historical results on an earlier head, not checks freshly executed on the current host.

**Retrieval outcome (2026-11-30, owner GO):** the prior work order retrieved five authorized URLs; work order CA-ATTAX-EVIDENCE-20261130-B retrieved 10 further content pages (13 including robots checks) from the authorized hosts, with no crawling, logins or forms. Exact URLs, UTC times, SHA-256 digests, quoted spans, locators and licence/terms status are recorded in [the CA-ATTAX-B retrieval register](../../evidence/at-tax-pack/owner-supplied/CA-ATTAX-B/retrieval-register-20261130.md). Work order CA-ATTAX-EVIDENCE-20261130-C used 4 of 6 pages and recorded NoVAG §6 mismatches plus a fail-closed VersStG §6 in [the CA-ATTAX-C retrieval register](../../evidence/at-tax-pack/owner-supplied/CA-ATTAX-C/retrieval-register-20261130.md).

**Companion documents:** [owner-decision record 2026-11-30](e01-e23-open-questions.md#owner-decision-record--2026-11-30) · [research plan](e01-e23-research-plan.md) · [open questions](e01-e23-open-questions.md)

## Status definitions

- **READY_TO_RESEARCH** — an official source pointer (publisher plus page/section) is identifiable from repository context; retrieval still requires owner authorization.
- **BLOCKED_BY_SCOPE** — repository context does not identify an exact official source and the hard boundary forbids open-ended source discovery; owner-supplied evidence or an authorized source discovery decision is required.
- **OWNER_DECIDED** — the owner path (approval, exclusion or scenario decision) is satisfied in documentation dated 2026-11-30; this is **not** a verification claim and does not authorize promotion.
- **RETRIEVED_PARTIAL** — authorized retrieval produced at least one required field but not every acceptance field; **not** a verification claim.
- **RETRIEVED_AND_ACCEPTABLE** — the item's stated acceptance criterion is explicitly evidenced in retrieved official material; this is **not** a blanket VERIFIED status and does not amend a pack.
- **RETRIEVAL_FAILED** — the authorized source could not be retrieved; no field is evidenced.
- **PENDING_EVIDENCE** — the owner has fixed the governing standard, but required official wording/document has not been supplied; this is **not** a verification claim.
- **PENDING_OWNER** — the request still needs a dated owner statement, acceptance, scope decision, exclusion decision, or owner-supplied/authorized evidence. A recorded governing standard does not close the item.

**Confidence** describes the strength of the *repository pointer*, not verification of the underlying law: HIGH = repository contains a named instrument, publisher, page and date; MEDIUM = publisher/page identifiable but title/version/excerpt unchecked; LOW = no exact page, conflicting pointers, or owner-only value.

## Repository path index

| Subject | Exact repository path(s) |
| --- | --- |
| Tax definitions and calculations | `country-packs/AT/taxes.yaml`, `country-packs/AT/manifest.yaml`, `country-packs/AT/sources.yaml`, `country-packs/AT/defaults.yaml`, `country-packs/AT/inspections.yaml`, `country-packs/AT/incentives.yaml`, `scripts/tco_engine.py` |
| TCO publication path and draft-pack guard | `scripts/publish_tco.py` (`assert_tax_pack_publishable(taxes)` at module import), `scripts/tco_engine.py` (`assert_tax_pack_publishable`, `calculate_tco`, `publication_metadata`), `scripts/tco_publication.py` (`PUBLICATION_PATH = apps/web/public/data/autopsies.json`, `draft_publication_proposal`), `apps/web/public/data/autopsies.json` |
| Accepted catalog records | `catalog/variants/tesla.model-3.highland.rwd-60.json`, `catalog/variants/vw.tiguan.2026.tdi-150.json` |
| Existing staging / candidate records | Named in handover as `docs/research/staging-research-task-queue-2026-11-29.json`, `docs/research/staging-owner-decision-dossier-2026-11-29.json`, `docs/research/staging-completion-worksheet-2026-11-29.csv`; **not present** at branch base, `main`, or fetched PR refs — see open question OQ-02 |
| Tests and validation scripts | `tests/test_at_tax_2026_rules.py`, `tests/test_tco_engine.py`, `tests/test_tco_publication.py`, `tests/test_tco_readiness.py`, `scripts/validate_tco_readiness.py`, `country-packs/AT/tests/test_tesla_model_3.yaml` |
| Owner decision / gaps context | Owner-decision record in `docs/research/at-tax-pack/e01-e23-open-questions.md` (this revision); `docs/operations/AT_TAX_PACK_VERIFICATION_DECISION_2026-11-29.md` and `docs/operations/AT_TAX_PACK_EVIDENCE_GAPS_ADDENDUM_2026-11-29.md` (present on current `main` after PR #181/#182, not at branch base) |
| Historical statutory pointers | `docs/data-sources/statutory/at-rules-v1.json`, `docs/data-sources/statutory/at-2017-2019-research.md`, `data/research/taxation_dossiers_20261129.json` |

## E01 — BMF NoVA rate formula — 2026 M1

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E01/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** 2026 `co2_deduction_gkm` (draft 91), `divisor` (5), `min_percentage` (0), `max_percentage` (80), `rounding` (`commercial_half_up`), `malus_threshold_gkm` (155), `malus_eur_per_gkm` (80), `fixed_deduction_eur` (350); each with effective date and M1 scope.
- **Additional required evidence field:** the underlying statutory provision or official BMF document that states the **complete** 2026 NoVA formula (all eight parameters together). A BMF overview page, index page, or landing page is **not** sufficient on its own.
- **Official source to consult:** Bundesministerium für Finanzen (BMF); NoVA → NoVA-Steuersatz → "Rechtslage ab 1. Juli 2025" page path recorded in `country-packs/AT/taxes.yaml` (`at-bmf-nova`) and `data/research/taxation_dossiers_20261129.json` **only as a pointer**; the complete-formula statutory provision/official document must be supplied separately. Exact title/version and relevant section heading: TO_VERIFY.
- **Current legal/instrument reference identifiable from repository:** BMF "Rechtslage ab 1. Juli 2025"; `taxes.yaml` sets `nova.effective_from: 2025-07-01`. The statute for the 2025–2029 formula is **not** identified in the repository (the named `NoVAG 1991 § 3 Abs. 1 Z 1` in `at-rules-v1.json` concerns the zero-CO2 exemption only); the complete-formula provision remains TO_VERIFY (see OQ-23).
- **Effective-date scope required:** M1 first registered in 2026; legal position from 2025-07-01. Owner decision OD-01 (2026-11-30) fixes NoVA to the **first-registration date**, with the 2025 cut-over at **2025-07-01** (OQ-04 resolved).
- **Evidence type expected:** official statutory provision or official BMF document/PDF stating the complete formula, with URL and excerpt; commissioned legal/tax attestation may supplement but not replace that document.
- **Acceptance criterion:** every listed 2026 parameter is explicitly stated in attributable official material, and the underlying statutory provision/official document for the complete formula is supplied; no value may be inferred and the BMF overview page alone is not sufficient (E01 request plus this revision).
- **Research status:** RETRIEVED_PARTIAL — work-order C read NoVAG § 6 Abs. 2 in full (ELI NOR40269623) and work-order D retrieved the FassungVom=2026-08-01 NormDokument version; § 6 Abs. 2 values and § 6 Abs. 7 are unchanged against NOR40269623. Divisor 5, fixed deduction EUR 350, commercial rounding and no-credit minimum match the BMF 2026 page; deduction 112 vs 91 g, cap 50 % vs 80 %, malus threshold 200 vs 155 g/km and malus EUR 50 vs 80 mismatch. No value inferred; not `VERIFIED`.
- **Research notes:** all eight draft values are in `country-packs/AT/taxes.yaml` under `nova.annual_rules.2026`; `tests/test_at_tax_2026_rules.py` exercises them but is not evidence. The repository-recorded URL and retrieval date `2026-11-10` are unverified here and do not satisfy the new complete-formula evidence field.
- **Direct source URL:** TO_VERIFY — `https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/normverbrauchsabgabe-uebersicht/nova-steuersatz/rechtslage_ab_1_juli_2025.html` (repository-recorded pointer, not fetched, overview/legal-position page only); TO_VERIFY — `STATUTORY_PROVISION_OR_OFFICIAL_BMF_DOCUMENT_FOR_COMPLETE_2026_NOVA_FORMULA`.
- **Confidence:** MEDIUM.
- **Warning:** repository context supplies neither an official excerpt nor a statutory citation for the complete 2026 formula; an overview page alone cannot establish any value.

## E02a — BMF NoVA temporal schedule — 2025 (split from E02)

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E02/EVIDENCE_REQUEST.md` (PR #185 head; 2025 portion).
- **Factual fields required:** 2025 `co2_deduction_gkm` (draft 94), with divisor, min/max, rounding, malus threshold/rate and fixed deduction where applicable; effective date and M1 scope.
- **Additional required evidence field:** the underlying statutory provision or official BMF document stating the complete 2025 NoVA formula, consistent with E01's complete-formula requirement. A BMF overview page alone is not sufficient.
- **Official source to consult:** Bundesministerium für Finanzen (BMF); NoVA → NoVA-Steuersatz → "Rechtslage ab 1. Juli 2025" pointer recorded in `country-packs/AT/taxes.yaml` and `data/research/taxation_dossiers_20261129.json`; exact title/version and complete-formula document: TO_VERIFY.
- **Current legal/instrument reference identifiable from repository:** BMF "Rechtslage ab 1. Juli 2025"; `nova.effective_from: 2025-07-01`. The 2025 statutory provision for the full formula is not identified in repository context (OQ-23).
- **Effective-date scope required:** 2025 only; M1. Owner decision OD-01 (2026-11-30) resolves OQ-04: NoVA attaches to the **first-registration date**, with the 2025 cut-over at **2025-07-01**.
- **Evidence type expected:** official statutory provision/official BMF document or PDF, with URL and excerpt; commissioned attestation may supplement.
- **Acceptance criterion:** the 2025 value and all shared parameters are explicitly stated in attributable official material for the confirmed scope; **no interpolation is permitted** — the 2025 value may not be derived from 2026 or any other year.
- **Research status:** RETRIEVED_PARTIAL — same mismatches as E01 are recorded; 2025 deduction 94 g/km observed on the BMF rate page, but no explicit 2026 parameter row was found in RIS § 6 Abs. 2.
- **Research notes:** the draft 2025 value `94` exists only in `country-packs/AT/taxes.yaml`; no official excerpt was checked. This sub-item is one of two research rows under the single E02 request; the complete-formula document remains required under OQ-23.
- **Direct source URL:** TO_VERIFY — `https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/normverbrauchsabgabe-uebersicht/nova-steuersatz/rechtslage_ab_1_juli_2025.html` (repository-recorded pointer, not fetched); TO_VERIFY — `STATUTORY_PROVISION_OR_OFFICIAL_BMF_DOCUMENT_FOR_COMPLETE_2025_NOVA_FORMULA`.
- **Confidence:** LOW.
- **Warning:** the temporal attachment rule is owner-decided, but repository context still does not identify the complete-formula provision; official evidence remains required.

## E02b — BMF NoVA temporal schedule — 2027–2029 (split from E02)

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E02/EVIDENCE_REQUEST.md` (PR #185 head; 2027–2029 portion).
- **Factual fields required:** 2027 (draft 88), 2028 (85), 2029 (82) `co2_deduction_gkm`, with divisor, min/max, rounding, malus threshold/rate and fixed deduction per year; effective dates and M1 scope.
- **Official source to consult:** no official yearly source is identifiable from repository context. The "Rechtslage ab 1. Juli 2025" page pointer covers the post-July-2025 position but is not shown to contain 2027–2029 yearly values; the historical 2014–2019 page in `at-rules-v1.json` does not cover these years.
- **Current legal/instrument reference identifiable from repository:** none for 2027–2029; repository contains only draft YAML values (OQ-05).
- **Effective-date scope required:** 2027, 2028, 2029; M1. Owner decision OD-01 resolves the attachment rule as first-registration date, but E02b remains `BLOCKED_BY_SCOPE` because no yearly official source is identifiable.
- **Evidence type expected:** one official BMF URL/PDF/document per yearly value, or commissioned attestation; owner-supplied sources or authorized discovery required.
- **Acceptance criterion:** every yearly value is explicitly stated in attributable official material; **interpolation is explicitly prohibited** — no 2027/2028/2029 value may be inferred, extrapolated, or interpolated from 2025/2026, from neighboring years, or from a monotonic pattern.
- **Research status:** BLOCKED_BY_SCOPE — remains blocked until official yearly sources are supplied by the owner or authorized discovery is approved.
- **Research notes:** the draft sequence 94/91/88/85/82 appears only in YAML; the decreasing pattern is not evidence. No source discovery or web retrieval occurred here.
- **Direct source URL:** TO_VERIFY — `NO_SOURCE_IN_REPOSITORY_FOR_2027_2028_2029`.
- **Confidence:** LOW.
- **Warning:** repository context is insufficient to identify any official source for 2027–2029; owner-supplied documents or an authorized discovery decision are required before research can begin.

## E03 — BMF NoVA exemption — BEV/FCEV

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E03/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** explicit BEV NoVA exemption with effective date and M1 scope for 2026. FCEV is out of verification scope under owner decision OD-05 (2026-11-30).
- **Official source to consult:** BMF; NoVA → "nova-befreiung" page path recorded in `docs/data-sources/statutory/at-rules-v1.json` and `data/research/taxation_dossiers_20261129.json`; publisher recorded as Bundesministerium für Finanzen (BMF). Exact BEV section heading/version: TO_VERIFY.
- **Current legal/instrument reference identifiable from repository:** `§ 3 Abs. 1 Z 1 NoVAG 1991` for zero-CO2 electric/hydrogen vehicles, applicable from 2014-03-01 per `at-rules-v1.json`; hybrids with another fuel source excluded. FCEV-specific eligibility wording beyond "hydrogen" is **not** identified in the repository and must not be inferred from this citation (OQ-07 resolved as scope decision).
- **Effective-date scope required:** 2026 M1 BEV only for verification. FCEV scope is reduced by owner decision; no FCEV effective date or eligibility is asserted.
- **Evidence type expected:** official BMF URL/PDF/document or commissioned attestation with explicit zero-CO2/electric BEV exemption wording.
- **Acceptance criterion — BEV:** explicit zero-CO2/electric-vehicle exemption wording is present in attributable official material; the exemption may not be inferred solely from `co2_wltp_gpkm = 0`.
- **Acceptance criterion — FCEV:** out of verification scope under OD-05; FCEV remains **unverified** and no eligibility is inferred from the zero-CO2 electric statute, `co2_wltp_gpkm = 0`, or the pack's `exemptions: [bev, fcev]` entry.
- **Research status:** RETRIEVED_AND_ACCEPTABLE for BEV only — explicit zero-CO2/electric exemption wording retrieved 2026-11-30; FCEV remains out of scope and unverified.
- **Research notes:** pack has `nova.exemptions: [bev, fcev]`; `incentives.yaml` also states M1 BEV NoVA exemption. These are repository assertions, not verification, and neither establishes FCEV eligibility.
- **Direct source URL:** TO_VERIFY — `https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/normverbrauchsabgabe-uebersicht/nova-befreiung.html` (repository-recorded pointer, not fetched); TO_VERIFY — `OFFICIAL_WORDING_FOR_BEV_ZERO_CO2_EXEMPTION`.
- **Confidence:** MEDIUM for the BEV pointer (FCEV not assessed by owner decision).
- **Warning:** only the BEV/zero-CO2 rule has a named statute in the repository; FCEV eligibility is out of scope and unverified.

## E04 — NoVA price base / VAT treatment

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E04/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** (1) official net-of-VAT/NoVA purchase-base rule; (2) dated owner statement that VAT is not recoverable for the private-purchase TCO assumption. These are two distinct required evidence fields.
- **Official source to consult:** BMF NoVA page path recorded in `country-packs/AT/taxes.yaml` (`at-bmf-nova`) and the older path in `country-packs/AT/sources.yaml`; exact section on the tax base and the underlying provision: TO_VERIFY (see OQ-06).
- **Current legal/instrument reference identifiable from repository:** none; only the `nova.description` sentence in `country-packs/AT/taxes.yaml`.
- **Effective-date scope required:** purchase used in the 2026 TCO assumption; owner statement must be dated.
- **Evidence type expected:** official BMF URL/PDF/document for field (1); dated written owner statement or commissioned attestation for field (2).
- **Acceptance criterion — official net-of-VAT/NoVA purchase-base rule:** the rule is explicitly stated in attributable official material with date and attribution; a bare overview page is not sufficient.
- **Acceptance criterion — dated owner statement on VAT non-recovery:** a dated written owner statement explicitly confirms that VAT is not recoverable under the private-purchase TCO assumption.
- **Research status:** PENDING_OWNER — remains PENDING_OWNER until **both** acceptance fields are present; satisfying only one field does not close E04.
- **Research notes:** owner decision OD-10 (2026-11-30) records VAT non-recovery as **PENDING owner confirmation**; the owner-side statement is still missing. Official-source research alone cannot satisfy the request. Two repository URL variants exist for BMF NoVA (see OQ-06).
- **Direct source URL:** TO_VERIFY — `https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/normverbrauchsabgabe-uebersicht/nova-steuersatz/rechtslage_ab_1_juli_2025.html`; TO_VERIFY — `https://www.bmf.gv.at/themen/steuern/verkehr-und-immobilien/normverbrauchsabgabe.html`; TO_VERIFY — `DATED_OWNER_STATEMENT_VAT_NOT_RECOVERABLE`.
- **Confidence:** LOW.
- **Warning:** repository context supplies no legal citation for the price-base rule and no owner statement; neither factual field is established.

## E05 — Motorbezogene Versicherungssteuer — BEV M1 power tiers

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E05/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** `deduction_kw` 45, `minimum_taxable_kw` 10, tiers `up_to_kw: 35 → 0.25`, `up_to_kw: 60 → 0.35`, above 60 → `0.45` EUR/kW; effective 2025-04-01; M1 BEV scope.
- **Additional required evidence field — transition:** explicit official evidence for the change from the pre-2025-04-01 BEV motor-tax exemption to the new power-tier regime, including the termination date of the exemption, the start date of the tier regime, and the rule determining which applies to a given first registration (see OQ-24).
- **Official source to consult:** BMF → Kraftfahrzeuge → Motorbezogene Versicherungssteuer → "Steuersatz motorbezogene Vers" page path recorded in `country-packs/AT/taxes.yaml` (`at-bmf-motorbez`), `data/research/taxation_dossiers_20261129.json`, and `docs/operations/AT_TAX_PACK_EVIDENCE_GAPS_ADDENDUM_2026-11-29.md`; BMF Befreiungen path in `docs/data-sources/statutory/at-rules-v1.json` for the pre-2025-04-01 exemption. Exact title/version/section: TO_VERIFY.
- **Current legal/instrument reference identifiable from repository:** `BSMG 2025, BGBl. I Nr. 7/2025, effective 2025-04-01` is recorded in `docs/data-sources/statutory/at-rules-v1.json` as ending the BEV motor-tax exemption; exact tier statute and transition rule not recorded.
- **Effective-date scope required:** from 2025-04-01; M1 BEV first registrations; transition from the pre-2025-04-01 exemption must be evidenced, not assumed.
- **Evidence type expected:** official BMF URL/PDF/document or commissioned attestation, including a separate transition excerpt/document.
- **Acceptance criterion:** all BEV power-tier values and the effective date are explicitly stated in attributable official material, **and** explicit transition evidence establishes the change from the pre-2025-04-01 exemption to the power-tier regime (E05 request plus this revision).
- **Research status:** RETRIEVED_PARTIAL — power-tier values explicit; BMF page states 2025-04-01 and BSMG 2025. Work orders C/D could not retrieve VersStG 1953 § 6 because the authorized BMF page provides no RIS link and guessing a Gesetzesnummer is prohibited; **owner to supply VersStG 1953 § 6 text into owner-supplied/E05/**. § 6-specific wording remains missing.
- **Research notes:** values are in `country-packs/AT/taxes.yaml` → `motorbezogene_versicherungssteuer.bev_m1.power`; BMF examples are exercised in `tests/test_at_tax_2026_rules.py`, but tests are not legal evidence. E23 authority decision is a dependency.
- **Direct source URL:** TO_VERIFY — `https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/motorbezogene-versicherungsteuer/steuersatz-motorbezogene-vers.html` (repository-recorded pointer, not fetched); TO_VERIFY — `https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/motorbezogene-versicherungsteuer/befreiungen-motorbezogene-vers/informationen-zur-gratis-vignette.html` (repository-recorded pointer to the exemption end, not fetched); TO_VERIFY — `OFFICIAL_TRANSITION_EVIDENCE_BEV_EXEMPTION_TO_POWER_TIERS`.
- **Confidence:** MEDIUM.
- **Warning:** the repository records the page and a related instrument but no excerpt proving the tier table or the transition rule.

## E06 — Motorbezogene Versicherungssteuer — BEV M1 weight tiers

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E06/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** `deduction_kg` 900, `minimum_taxable_kg` 200, tiers `up_to_kg: 500 → 0.015`, `up_to_kg: 1200 → 0.030`, above 1200 → `0.045` EUR/kg; effective 2025-04-01; M1 BEV scope.
- **Additional required evidence fields:** explicit official evidence for each of the following:
  1. the `900 kg` deduction;
  2. the `200 kg` minimum taxable mass;
  3. the `0.015`, `0.030` and `0.045 EUR/kg` tiers, including their band boundaries;
  4. the exact statutory mass basis — own weight/curb mass versus maximum permissible mass;
  5. the tier application method — progressive calculation versus a flat rate within the applicable band.
- **Official source to consult:** same BMF Versicherungssteuer rate page as E05; exact weight-tier section, mass-basis definition and tier-method wording: TO_VERIFY.
- **Current legal/instrument reference identifiable from repository:** `BSMG 2025, BGBl. I Nr. 7/2025, effective 2025-04-01` recorded in `at-rules-v1.json`; exact weight-tier statute, mass basis and tier method not recorded.
- **Effective-date scope required:** from 2025-04-01; M1 BEV. Owner decision OD-03 (2026-11-30) states that **official BMF wording governs** the statutory mass basis; `curb_mass_kg` remains an **unverified implementation assumption**, not a legal finding. The tier application method remains an evidence requirement.
- **Evidence type expected:** official BMF URL/PDF/document or commissioned attestation, with an excerpt identifying the deduction, minimum, tiers, mass basis and tier method.
- **Acceptance criterion:** all five listed evidence fields and the effective date are explicitly stated in attributable official material (E06 request plus this revision).
- **Research status:** RETRIEVED_PARTIAL — mass basis `Eigengewicht` with progressive bands and the 2025-04-01 BSMG transition are evidenced. Work orders C/D fail-closed on VersStG 1953 § 6; **owner to supply VersStG 1953 § 6 text into owner-supplied/E05/**. No pack or status change.
- **Research notes:** values are in `country-packs/AT/taxes.yaml` → `motorbezogene_versicherungssteuer.bev_m1.weight`; `scripts/tco_engine.py` uses `dimensions.curb_mass_kg`, but that implementation assumption is unverified and is not legal evidence.
- **Direct source URL:** TO_VERIFY — `https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/motorbezogene-versicherungsteuer/steuersatz-motorbezogene-vers.html` (repository-recorded pointer, not fetched).
- **Confidence:** MEDIUM for the pointer, LOW for the unresolved mass basis and tier method.
- **Warning:** no repository excerpt or exact statutory section states the mass basis or tier application method; official BMF wording is required before research or any conclusion. `curb_mass_kg` must not be treated as verified mass-basis evidence.

## E07 — Motorbezogene Versicherungssteuer — ICE 2026

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E07/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** 2026 ICE `power_deduction_kw` 59, `co2_deduction_gpkm` 97, `minimum_taxable_kw` 5, `minimum_taxable_gpkm` 5, `rate_eur` 0.72; effective date and M1 ICE scope.
- **Additional required evidence fields:** explicit official evidence for each of the following:
  1. the `59 kW` power deduction;
  2. the `97 g/km` CO2 deduction;
  3. the `5 kW` and `5 g/km` minima;
  4. the `0.72 EUR` rate;
  5. the effective date;
  6. the M1 petrol/diesel/HEV scope;
  7. whether the rule attaches by first-registration year or by calculation year — OD-02 is corrected to **first-registration year** per the official BMF source retrieved 2026-11-30 (OQ-25).
- **Official source to consult:** same BMF Versicherungssteuer rate page as E05/E06; exact 2026 ICE row/section and scope wording: TO_VERIFY.
- **Current legal/instrument reference identifiable from repository:** none for 2026 ICE values; repository has historical pre-2020 tiers in `at-rules-v1.json` only.
- **Effective-date scope required:** 2026; M1 petrol/diesel/HEV. Insurance-tax deductions attach to the **first-registration year**, according to the official BMF source retrieved 2026-11-30 (OD-02 corrected); no 2028–2029 ICE rule is inferred.
- **Evidence type expected:** official BMF URL/PDF/document or commissioned attestation, with an excerpt covering every listed field.
- **Acceptance criterion:** each listed 2026 ICE field is explicitly stated in attributable official material; no value or scope may be inferred. **No 2028–2029 ICE rule may be inferred from the 2026 or 2027 rules**; that determination remains E22 and is outside this item.
- **Research status:** RETRIEVED_AND_ACCEPTABLE — the 2026-11-30 offline field audit found all acceptance fields explicit (59 kW, 97 g/km, 5 kW, 5 g/km, 0.72 EUR, M1/WLTP scope, first-registration-year attachment). No standalone calendar-day effective date is stated and no 2028–2029 ICE rule is inferred; this is not `VERIFIED`.
- **Research notes:** affected accepted result is `vw.tiguan.2026.tdi-150` (`ice_diesel`, CO2 152 g/km); work-order B found no official 2028 or 2029 ICE determination, so E22 remains `BLOCKED_BY_SCOPE` and must not be inferred from E07 or the 2027 deduction.
- **Direct source URL:** TO_VERIFY — `https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/motorbezogene-versicherungsteuer/steuersatz-motorbezogene-vers.html` (repository-recorded pointer, not fetched).
- **Confidence:** MEDIUM.
- **Warning:** repository identifies the publisher page but not an official excerpt for the 2026 ICE row; later-year ICE applicability is not established by this item.

## E08 — Motorbezogene Versicherungssteuer — PHEV temporal rules

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E08/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** PHEV yearly values 2024–2029: power deductions 61/60/59/58/57/56 kW; CO2 deductions 13/12/24/24/36/35 g/km; minima 5 kW and 5 g/km; `rate_eur` 0.72.
- **Acceptance path A — full official evidence:** every yearly value for 2024–2029 is explicitly stated in attributable official material, with the `5 kW`/`5 g/km` minima and `0.72 EUR` rate, and the official source explains the non-monotonic CO2 deduction sequence. **Not selected.**
- **Acceptance path B — dated owner exclusion:** a dated written owner decision formally excludes PHEV 2024–2029 rules from the current verification scope. Paths A and B are **mutually exclusive**; path B was selected by owner decision OD-04 on **2026-11-30**. Selecting B does not verify the values, does not change pack completeness, and **does not authorize promotion**.
- **Required explanation:** the non-monotonic CO2 deduction sequence `13, 12, 24, 24, 36, 35 g/km` required an official explanation under path A; under selected path B it is expressly out of verification scope (OQ-10 resolved).
- **Official source to consult:** no source research required under selected path B; if path A were later reopened by owner decision, the BMF Versicherungssteuer rate page pointer (`TO_VERIFY`) would apply.
- **Current legal/instrument reference identifiable from repository:** none for the PHEV schedule.
- **Effective-date scope required:** 2024 through 2029; M1 PHEV; out of verification scope under OD-04; pack completeness unchanged.
- **Evidence type expected:** selected path B — dated written owner exclusion decision recorded in the owner-decision record in [open questions](e01-e23-open-questions.md#owner-decision-record--2026-11-30).
- **Acceptance criterion:** path B satisfied by OD-04; PHEV values remain **unverified**, excluded from verification scope, and **must not be promoted**.
- **Research status:** OWNER_DECIDED (exclusion path satisfied on 2026-11-30; no verification claim).
- **Research notes:** the owner scope decision avoids six years of source verification; source research alone cannot verify the excluded values. No pack, guard, catalog or promotion state was changed.
- **Direct source URL:** TO_VERIFY — `https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/motorbezogene-versicherungsteuer/steuersatz-motorbezogene-vers.html` (repository-recorded pointer, not fetched; not needed under selected path B).
- **Confidence:** MEDIUM for the pointer, LOW for the values (values out of scope).
- **Warning:** no official excerpt explains the non-monotonic sequence; PHEV is unverified, excluded by owner decision, and must not be promoted.

## E09 — §57a inspection intervals and grace period

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E09/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** intervals `[3, 2, 1, 1, 1]` years and grace period `4` months.
- **Additional required evidence fields:** authoritative wording for each of the following:
  1. the `3-2-1-1-1` interval schedule;
  2. the four-month grace period;
  3. whether the grace period applies before, after, or both before and after the due date;
  4. the vehicle-class scope.
- **Official source to consult:** ÖAMTC; Fahrzeug → Begutachtung page, and ARBÖ; Themen → Auto/Führerschein → Pickerl-Check page, both recorded in `country-packs/AT/inspections.yaml` with publisher names ÖAMTC and ARBÖ. Exact page titles/sections: TO_VERIFY. Both sources must be cross-checked; neither was retrieved here.
- **Current legal/instrument reference identifiable from repository:** `§57a Begutachtung (Pickerl)`; repository comment records effective from 2012-07-01 ("3-2-1-1-1" rule), unverified.
- **Effective-date scope required:** applicable to both accepted results; vehicle-class scope must come from authoritative wording, not only from `applies_to` in `inspections.yaml`.
- **Evidence type expected:** official ÖAMTC and ARBÖ URL/PDF/document, or commissioned attestation, with cross-check of both publishers.
- **Owner interpretation:** none imposed. Owner decision OD-06 (2026-11-30) records that authoritative ÖAMTC/ARBÖ or statutory wording governs the grace-period interpretation; the owner did not supply an interpretation of before/after/both due date.
- **Acceptance criterion:** all four listed fields are explicitly stated in attributable authoritative material, and the ÖAMTC and ARBÖ sources are cross-checked with any agreement or discrepancy recorded (E09 request plus this revision). The grace period **must not affect costs until evidenced**.
- **Research status:** RETRIEVED_PARTIAL — KFG 1967 § 57a Abs. 3 Z 3 lit. a sublit. bb retrieved in work-order B states 3-2-1-1-1 for M1, with the statutory inspection window wording. ÖAMTC/ARBÖ 404 cross-check remains unavailable; no cost effect.
- **Research notes:** repository contains two independent source pointers; cross-check both, but do not treat either as verified until inspected under authorization. No retrieval occurred in this task. The OD-06 cost guard is recorded without changing any calculation or imposing an owner reading.
- **Direct source URL:** TO_VERIFY — `https://www.oeamtc.at/fahrzeug/begutachtung/`; TO_VERIFY — `https://www.arboe.at/themen/auto-fuehrerschein/pickerl/`.
- **Confidence:** MEDIUM.
- **Warning:** neither page's relevant excerpt nor the statutory §57a text is in the repository; the grace-period direction and vehicle-class scope remain unresolved, and no grace-related cost effect is permitted until authoritative wording is evidenced.

## E10 — §57a inspection cost proxy

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E10/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** `average_cost_eur` 35.00 and `reinspection_cost_eur` 15.00, each with retrieval date and scope.
- **Acceptance path A — attributable official source:** both costs are explicitly stated in an attributable official source, with a retrieval date and scope for each value.
- **Acceptance path B — dated owner proxy approval:** a dated written owner statement approves EUR 35.00 average inspection and EUR 15.00 reinspection as **modelling proxies**, with scope stated. Paths A and B are alternatives; path B was satisfied by owner decision OD-07 on **2026-11-30**. These are **not official fees**.
- **Prohibited derivation:** costs must **not** be derived from membership discounts or membership pricing; a discount-derived figure does not satisfy either path.
- **Official source to consult:** no source research required under selected path B; path A would remain available only if reopened by owner decision. Exact cost excerpts: TO_VERIFY.
- **Current legal/instrument reference identifiable from repository:** none; these are proxy-labelled `defaults` in `country-packs/AT/inspections.yaml`, not statutory or official fees.
- **Effective-date scope required:** owner approval date **2026-11-30** under OD-07; both accepted results.
- **Evidence type expected:** selected path B — dated owner proxy approval recorded in the owner-decision record in [open questions](e01-e23-open-questions.md#owner-decision-record--2026-11-30).
- **Acceptance criterion:** path B satisfied for both values as dated owner modelling proxies, with no membership-discount derivation (E10 request plus OD-07).
- **Research status:** OWNER_DECIDED (proxy approval dated 2026-11-30; not a verification claim).
- **Research notes:** official pages may not state a single "average" cost; the owner approved these as modelling proxies. No official source was retrieved and no cost output changed. Proxy labelling and LOW confidence are retained.
- **Direct source URL:** TO_VERIFY — `https://www.oeamtc.at/fahrzeug/begutachtung/`; TO_VERIFY — `https://www.arboe.at/themen/auto-fuehrerschein/pickerl/`.
- **Confidence:** LOW.
- **Warning:** repository contains no attributable official cost evidence or retrieval date; these values are owner modelling proxies, not official fees, and membership discounts are not a permitted substitute.

## E11 — Tyre replacement interval and cost

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E11/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** interval 30,000 km and cost EUR 800, each with **dated owner approval or an attributable source**, plus the defined vehicle class and inclusion scope.
- **Official source to consult:** no official source pointer in repository; supply either an attributable source with date and scope, or a dated owner approval defining vehicle class and what is included in the replacement cost.
- **Current legal/instrument reference identifiable from repository:** none; values are `country-packs/AT/defaults.yaml` → `tyres`.
- **Effective-date scope required:** both accepted results; source/approval date required; vehicle class and inclusion scope must be explicit.
- **Evidence type expected:** dated attributable URL/document, dated owner statement, or commissioned attestation covering both values and scope.
- **Acceptance criterion:** both values explicitly approved with attribution, and vehicle class plus inclusion scope defined (E11 request plus this revision).
- **Research status:** PENDING_OWNER.
- **Research notes:** no offline research path identifies an authoritative single interval/cost; invariance across powertrains, vehicle class and inclusion scope must be confirmed (OQ-11).
- **Direct source URL:** TO_VERIFY — `NO_SOURCE_IN_REPOSITORY`.
- **Confidence:** LOW.
- **Warning:** repository context is insufficient to identify any official source, dated approval, vehicle class or inclusion scope for this item.

## E12 — Maintenance annual proxy — BEV and ICE

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E12/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** BEV EUR 150/year and ICE EUR 450/year, each with **dated owner approval or an attributable source**, plus defined included work and vehicle class.
- **Official source to consult:** no official source pointer in repository; supply either an attributable source with date and scope, or a dated owner approval listing included maintenance work and vehicle class.
- **Current legal/instrument reference identifiable from repository:** none; values are `country-packs/AT/defaults.yaml` → `maintenance`.
- **Effective-date scope required:** both accepted results; source/approval date required; included work and vehicle class must be explicit.
- **Evidence type expected:** dated attributable URL/document, dated owner statement, or commissioned attestation covering both values and scope.
- **Acceptance criterion:** both values explicitly approved with attribution, and included work plus vehicle class defined (E12 request plus this revision).
- **Research status:** PENDING_OWNER.
- **Research notes:** no definition of included maintenance work or vehicle class exists in the repository (OQ-11).
- **Direct source URL:** TO_VERIFY — `NO_SOURCE_IN_REPOSITORY`.
- **Confidence:** LOW.
- **Warning:** repository context is insufficient to identify any official source, dated approval, included work or vehicle class; these remain modelling proxies.

## E13 — Insurance annual proxy — BEV and ICE

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E13/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** BEV EUR 900/year and ICE EUR 1100/year, each with **dated owner approval or an attributable source**, plus defined coverage level and scope. This is a voluntary/private insurance cost proxy, **not** `motorbezogene Versicherungssteuer`.
- **Official source to consult:** no official source pointer in repository; supply either an attributable source with date and scope, or a dated owner approval defining coverage level and scope. **Do not conflate with `motorbezogene_versicherungssteuer` in E05–E08/E22–E23.**
- **Current legal/instrument reference identifiable from repository:** none; values are `country-packs/AT/defaults.yaml` → `insurance_proxy`.
- **Effective-date scope required:** both accepted results; source/approval date required; coverage level and scope must be explicit.
- **Evidence type expected:** dated attributable URL/document, dated owner statement, or commissioned attestation covering both values and scope.
- **Acceptance criterion:** both values explicitly approved with attribution, and coverage level plus scope defined (E13 request plus this revision). No tax-statement source may be used to satisfy this insurance proxy.
- **Research status:** PENDING_OWNER.
- **Research notes:** no coverage/scope definition exists in the repository (OQ-11); motor-related insurance tax remains a separate evidence item set.
- **Direct source URL:** TO_VERIFY — `NO_SOURCE_IN_REPOSITORY`.
- **Confidence:** LOW.
- **Warning:** repository context is insufficient to identify any official source, dated approval, coverage level or scope; these remain modelling proxies and must not be conflated with motorbezogene Versicherungssteuer.

## E14 — Electricity tariff — E-Control

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E14/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** EUR 0.35/kWh with exact value, effective date and **tariff type**, from E-Control evidence.
- **Official source to consult:** E-Control Austria; exact tariff page/document/section not identified. Repository records only the E-Control homepage in `country-packs/AT/sources.yaml` (`at-econtrol`) and no tariff URL in `taxes.yaml`/`defaults.yaml`.
- **Current legal/instrument reference identifiable from repository:** none.
- **Effective-date scope required:** tariff effective date and applicability to the Tesla Model 3 assumption; 5-year horizon in E17.
- **Evidence type expected:** official E-Control URL/PDF/document or commissioned attestation identifying value, effective date and tariff type.
- **Acceptance criterion:** tariff explicitly stated with effective date, exact value and tariff type (E14 request plus this revision).
- **Research status:** BLOCKED_BY_SCOPE until the exact E-Control tariff page/document, value, effective date and tariff type are identified or owner-supplied.
- **Research notes:** homepage is not an attributable tariff source; owner must supply the exact page/document or authorize discovery (OQ-12).
- **Direct source URL:** TO_VERIFY — `https://www.e-control.at/` (homepage only, repository-recorded pointer, not fetched).
- **Confidence:** LOW.
- **Warning:** repository context is insufficient to identify the official tariff source, effective date or tariff type; the homepage must not be treated as tariff evidence.

## E15 — Petrol price assumption

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E15/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** EUR 1.65/L, attributed with dates **or** an explicit owner decision that it is out of scope for the accepted diesel Tiguan result.
- **Official source to consult:** no price-source pointer in repository; owner-supplied URL/PDF/statement required if the item remains in scope.
- **Current legal/instrument reference identifiable from repository:** none; value is `country-packs/AT/defaults.yaml` → `fuel.petrol_eur_l`.
- **Effective-date scope required:** date of price observation and applicability to the TCO horizon; affected result is `vw.tiguan.2026.tdi-150` (diesel). Determine whether petrol is out of scope, but **do not close E15 without an explicit owner decision** (OQ-13).
- **Evidence type expected:** official URL/PDF, dated owner statement, or commissioned attestation; an out-of-scope determination requires dated owner wording.
- **Acceptance criterion:** value explicitly approved with dated source, or explicitly excluded by the owner with scope stated (E15 request plus this revision).
- **Research status:** BLOCKED_BY_SCOPE (unchanged; possible out-of-scope finding is not a closure).
- **Research notes:** no date, geography, or series definition in repository; the diesel Tiguan result raises the scope question but does not answer it.
- **Direct source URL:** TO_VERIFY — `NO_SOURCE_IN_REPOSITORY`.
- **Confidence:** LOW.
- **Warning:** repository context is insufficient to identify any official source or observation date; petrol cannot be silently dropped merely because the accepted Tiguan is diesel.

## E16 — Diesel price assumption

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E16/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** EUR 1.55/L with dates and attribution from an **attributable dated official price series/source**.
- **Official source to consult:** no price-source pointer in repository; an attributable dated official price series/source must be identified or owner-supplied.
- **Current legal/instrument reference identifiable from repository:** none; value is `country-packs/AT/defaults.yaml` → `fuel.diesel_eur_l`.
- **Effective-date scope required:** date of observation and applicability over the 5-year horizon for `vw.tiguan.2026.tdi-150`.
- **Evidence type expected:** attributable dated official price series/document, or commissioned attestation tied to that series.
- **Acceptance criterion:** value explicitly stated in attributable dated official material with dates (E16 request plus this revision).
- **Research status:** BLOCKED_BY_SCOPE until an attributable dated official price series/source is identified or supplied.
- **Research notes:** no official series, geography, or date is recorded; do not substitute petrol evidence.
- **Direct source URL:** TO_VERIFY — `NO_SOURCE_IN_REPOSITORY`.
- **Confidence:** LOW.
- **Warning:** repository context is insufficient to identify any attributable dated official price series or observation date.

## E17 — Horizon and annual kilometres

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E17/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** 5-year horizon and 15,000 km/year, both with dated owner approval as the **default TCO scenario**.
- **Official source to consult:** no official source applicable; owner decision OD-08 supplies the dated approval recorded in the owner-decision record in [open questions](e01-e23-open-questions.md#owner-decision-record--2026-11-30).
- **Current legal/instrument reference identifiable from repository:** none; values are `country-packs/AT/defaults.yaml` → `horizon_years_default`, `annual_km_default`, also mirrored in the published artifact envelope.
- **Effective-date scope required:** owner approval date **2026-11-30** under OD-08; applied to both accepted results and to E14–E16 consumption calculations.
- **Evidence type expected:** dated owner decision recorded in the owner-decision record in [open questions](e01-e23-open-questions.md#owner-decision-record--2026-11-30).
- **Acceptance criterion:** both values explicitly approved with a date (E17 request satisfied by OD-08).
- **Research status:** OWNER_DECIDED (default scenario approved 2026-11-30; not a verification claim). Relates to **OQ-27**, not OQ-14; a decision, not verification or promotion.
- **Effect on E14–E16 and E22:** fixes the horizon over which electricity, petrol and diesel assumptions are applied but **does not close** E14, E15 or E16; it also extends the TCO horizon into 2028–2029 for E22, which remains `BLOCKED_BY_SCOPE`.
- **Research notes:** no TCO output, pack default or published artifact was changed; no official source was retrieved.
- **Direct source URL:** TO_VERIFY — `NO_SOURCE_IN_REPOSITORY` (owner decision, not a URL).
- **Confidence:** LOW.
- **Warning:** the scenario is owner-approved, but it is not source verification and does not authorize promotion or any downstream pack/TCO change.

## E18 — Regional, vehicle-class, fuel-type and ownership exceptions

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E18/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** a **dated owner exception register or commissioned attestation** enumerating every candidate exception dimension: **regional, vehicle class, fuel type, ownership, use, registration date, and transitional rules**. For each dimension, state the rule/exception, source or owner-statement date, affected E-items, and whether it affects the Tesla Model 3 result (`tesla.model-3.highland.rwd-60`), the Tiguan result (`vw.tiguan.2026.tdi-150`), both, or neither.
- **Official source to consult:** no single official source can close this; a dated owner register or commissioned attestation is required.
- **Current legal/instrument reference identifiable from repository:** none; `inspections.yaml` has `applies_to`/`exemptions`, but no tax-wide exception register.
- **Effective-date scope required:** register/attestation date and coverage through the E17 default horizon.
- **Evidence type expected:** dated written owner exception register or commissioned attestation, with each dimension mapped.
- **Candidate-dimension mapping (to be confirmed by the owner register; this mapping is not evidence):**

| Exception dimension | E-items to check | Accepted result(s) potentially affected |
| --- | --- | --- |
| Regional | E09, E18 | Tesla and Tiguan (inspection scope/timing); owner to confirm |
| Vehicle class | E03 (BEV), E08 (PHEV excluded), E09, E18, E22 | Tesla (BEV/M1) and Tiguan (ICE/M1); owner to confirm class definitions |
| Fuel type | E03, E08, E15, E16, E18, E22 | Tesla (BEV) and Tiguan (diesel ICE); FCEV/PHEV remain out of scope or unverified |
| Ownership | E18 plus E05–E08/E22 where ownership-based scope is asserted | Tesla and Tiguan unless the owner states no ownership-based exception |
| Use | E18 plus E09/E22 where use-based scope is asserted | Tesla and Tiguan; owner to confirm |
| Registration date | E02a, E02b, E05, E07, E08, E18, E22 | Tesla and Tiguan (OD-01 first registration and OD-02 first-registration year (corrected)) |
| Transitional rules | E02b cut-over, E05, E07, E08, E18, E22 | Tesla and Tiguan as applicable; owner to confirm effect or no effect |

- **Acceptance criterion:** all seven dimensions are explicitly enumerated and mapped to affected E-items and accepted results (or explicitly marked as no effect), with dates and scope; no unstated exception may affect either accepted result (E18 request).
- **Research status:** PENDING_OWNER.
- **Research notes:** interacts with E03 (FCEV), E08 (PHEV), E09 (vehicle classes), E15/E16 (fuel assumptions) and E22 (ICE applicability). The table above is a candidate map only and does not supply the required owner register.
- **Direct source URL:** TO_VERIFY — `NO_SOURCE_IN_REPOSITORY` (owner register/attestation, not a URL).
- **Confidence:** LOW.
- **Warning:** repository context contains no exception register; the candidate mapping is not a verification finding and does not close E18.

## E19 — Pending legal or administrative changes through 2029

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E19/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** a **dated owner statement or commissioned attestation** covering rules through **2029** as of the recorded cut-off, identifying every enacted or pending change that could change either accepted result's TCO.
- **Official source to consult:** dated owner statement or commissioned attestation; no repository pointer to a consolidated Austrian legislative watch source.
- **Current legal/instrument reference identifiable from repository:** `BSMG 2025, BGBl. I Nr. 7/2025` and historical NoVAG/BMF pointers only; no forward-looking register.
- **Effective-date scope required:** through 2029; owner cut-off fixed by OD-09 on **2026-11-30**.
- **Materiality definition:** **material** means any enacted or pending rule that could change either accepted result's TCO, including but not limited to rules currently modelled in the draft pack. This is the OD-09 scope decision; it is not a finding that any rule applies.
- **Evidence type expected:** dated written owner statement or commissioned attestation, with each material change identified and its possible effect on the Tesla or Tiguan result stated.
- **Acceptance criterion:** no unrecorded enacted or pending change that could change either accepted result's TCO remains unaddressed through 2029 (E19 request, scope fixed by OD-09). The statement must explicitly connect to E22.
- **Research status:** PENDING_OWNER (cut-off and materiality fixed on 2026-11-30, but the dated statement/attestation has not been supplied).
- **Research notes:** **E22 is the concrete forward-looking instance this item must cover**: the ICE 2028–2029 determination is not established, and E19 must record whether any enacted or pending rule could change the Tiguan's TCO in those years. OD-09 narrows the statement scope but verifies no legal change. Any resulting pack remediation is a separate, later authorized change, not part of this documentation-only PR.
- **Direct source URL:** TO_VERIFY — `NO_SOURCE_IN_REPOSITORY` (owner statement/attestation, not a URL).
- **Confidence:** LOW.
- **Warning:** repository context provides no evidence about changes after the recorded 2026 rules; E19 cannot be closed by inference and does not itself close E22.

## E20 — Accepted-catalog evidence — Tesla Model 3 Highland RWD 60

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E20/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** a **dated owner acceptance** of `catalog/variants/tesla.model-3.highland.rwd-60.json`, or **replacement attributable evidence** for the accepted result. Acceptance must identify the accepted record and date.
- **Official source to consult:** no new official source required if the owner accepts the existing record; otherwise owner-supplied attributable URL/PDF.
- **Current legal/instrument reference identifiable from repository:** not applicable (catalog acceptance, not legal rate).
- **Effective-date scope required:** owner acceptance date; record has offer `price_as_of: 2026-08-23` and `provenance.confidence: low` with an EV Database "field inventory check only" source.
- **Evidence type expected:** dated written owner acceptance statement, official URL/PDF, or commissioned attestation.
- **Acceptance criterion:** owner explicitly accepts the named catalog record with a date, or supplies replacement attributable evidence (E20 request). **Catalog `status: current` does not equal evidenced acceptance.**
- **Research status:** PENDING_OWNER.
- **Research notes:** published artifact result `tesla.model-3.highland.rwd-60` = EUR 198.60/month under envelope `AT@1.0.0`; do not treat that figure as newly verified. The low-confidence provenance warning is preserved.
- **Direct source URL:** TO_VERIFY — `https://ev-database.org/` (record-level pointer only, not fetched); owner statement TO_VERIFY.
- **Confidence:** LOW.
- **Warning:** provenance is `low`, `reviewed_by: null`, and the source is described as "field inventory check only"; acceptance **must not** be inferred from catalog `status: current`, and no catalog or promotion state was changed.

## E21 — Accepted-catalog evidence — VW Tiguan 2026 TDI 150

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E21/EVIDENCE_REQUEST.md` (PR #185 head).
- **Factual fields required:** a **dated owner acceptance** of `catalog/variants/vw.tiguan.2026.tdi-150.json`, or **replacement attributable evidence**. **Silent placeholder promotion is explicitly prohibited.**
- **Official source to consult:** no new official source required if the owner accepts; otherwise owner-supplied attributable URL/PDF (record points to TO_VERIFY — `https://www.volkswagen.at/`).
- **Current legal/instrument reference identifiable from repository:** not applicable (catalog acceptance, not legal rate).
- **Effective-date scope required:** owner acceptance date; offer `price_as_of: 2026-11-09`; record note says "Placeholder AT list price; verify against VW AT configurator"; `provenance.confidence: low`.
- **Evidence type expected:** dated written owner acceptance statement, official URL/PDF, or commissioned attestation.
- **Acceptance criterion:** owner explicitly accepts the named record with a date, or supplies replacement attributable evidence; the placeholder price must not be silently promoted (E21 request).
- **Research status:** PENDING_OWNER.
- **Research notes:** published artifact result `vw.tiguan.2026.tdi-150` = EUR 387.16/month under envelope `AT@1.0.0`; do not treat that figure as newly verified.
- **Direct source URL:** TO_VERIFY — `https://www.volkswagen.at/` (record-level pointer only, not fetched); owner statement TO_VERIFY.
- **Confidence:** LOW.
- **Warning:** the repository itself labels the price a placeholder; acceptance requires an explicit dated owner decision. No placeholder was promoted in this documentation-only revision.

## E22 — Motorbezogene Versicherungssteuer — ICE 2028–2029 applicability and rules

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E22/EVIDENCE_REQUEST.md` (PR #185 head); addendum `docs/operations/AT_TAX_PACK_EVIDENCE_GAPS_ADDENDUM_2026-11-29.md`.
- **Factual fields required:** an **explicit official determination for both 2028 and 2029** for M1 ICE: applicability or non-applicability; rate, power/CO2 deductions, minima, thresholds, effective dates, vehicle/fuel scope, and transition/phase-in/expiry/termination rules. One year's determination cannot satisfy the other.
- **Official source to consult:** BMF Versicherungssteuer rate page path recorded in `taxes.yaml`/`data/research/taxation_dossiers_20261129.json`, plus any official BMF legal/administrative source supplied by the owner. No repository pointer establishes ICE 2028–2029 applicability.
- **Current legal/instrument reference identifiable from repository:** none; `taxes.yaml` contains `annual_rules.2028` and `.2029` with `phev` only. `scripts/tco_engine.py::motor_monthly` fails closed when no yearly rule exists.
- **Effective-date scope required:** 2028 and 2029; M1 ICE; five-year horizon starting 2026 for `vw.tiguan.2026.tdi-150` (E17 dependency). E19 must record this forward-looking gap.
- **Evidence type expected:** official BMF URL/PDF/document or commissioned attestation covering each year separately.
- **Acceptance criterion:** an explicit evidence-backed determination exists for **2028** and a separate explicit determination exists for **2029**. **No 2028–2029 ICE rule may be inferred from the 2026 or 2027 rules**; OD-02 (corrected) fixes only first-registration-year attachment and supplies no later-year rule.
- **Research status:** BLOCKED_BY_SCOPE (unchanged by the 2026-11-30 owner decisions).
- **Research notes:** repository context cannot answer applicability; owner evidence or authorized discovery is required. Any downstream remediation (for example, adding an official 2028/2029 ICE rule to the draft pack or changing `scripts/tco_engine.py`) must be a **separate, later authorized change**; this documentation-only PR makes no pack, TCO, guard, catalog, or promotion change.
- **Direct source URL:** TO_VERIFY — `https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/motorbezogene-versicherungsteuer/steuersatz-motorbezogene-vers.html` (repository-recorded pointer, not fetched).
- **Confidence:** LOW.
- **Warning:** repository context is insufficient to identify an official source for ICE 2028–2029; inference from 2026 or 2027 is prohibited, and the item cannot be closed by E17, E07, or E19 scope decisions alone.

## E23 — Authoritative BMF source and full rate-table traceability

- **Evidence request:** `docs/evidence/at-tax-pack/owner-supplied/E23/EVIDENCE_REQUEST.md` (PR #185 head); addendum `docs/operations/AT_TAX_PACK_EVIDENCE_GAPS_ADDENDUM_2026-11-29.md`.
- **Factual fields required:** exact **document title, version, URL, publication date if available, retrieval date, licence/terms, and a full rate-table extract** covering BEV power/weight, ICE 2024–2027, PHEV 2024–2029, E22's ICE 2028–2029 determination, and transition/phase-in/expiry/termination rules.
- **Official source to consult:** BMF → Kraftfahrzeuge → Motorbezogene Versicherungssteuer → "Steuersatz motorbezogene Vers" page path recorded in `taxes.yaml`, `data/research/taxation_dossiers_20261129.json` and the addendum; publisher BMF. Exact title/version/section: TO_VERIFY.
- **Conflicting source-register entries to resolve:** `country-packs/AT/sources.yaml` points `at-bmf-motorbez` to TO_VERIFY — `https://www.bmf.gv.at/`, while `country-packs/AT/taxes.yaml` and `data/research/taxation_dossiers_20261129.json` record the specific rate page TO_VERIFY — `https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/motorbezogene-versicherungsteuer/steuersatz-motorbezogene-vers.html`. The owner must resolve which URL is canonical; this revision does not edit either register.
- **Current legal/instrument reference identifiable from repository:** `at-rules-v1.json` records `BSMG 2025, BGBl. I Nr. 7/2025` for the 2025-04-01 BEV exemption end; exact tier-statute text and canonical rate-page identity remain TO_VERIFY.
- **Effective-date scope required:** every Versicherungssteuer rule year used by both accepted results (2024–2029 where applicable), with document publication/retrieval dates.
- **Evidence type expected:** official BMF URL/PDF/document or commissioned attestation with the complete metadata set above.
- **Acceptance criterion:** every Versicherungssteuer value is traceable to a resolved, attributable official BMF source with the full rate-table extract and metadata (E23 request).
- **Research status:** PENDING_OWNER.
- **Research notes:** **E23 gates E05, E06, E07, E08, and E22** because it establishes source authority and the canonical URL; E06 additionally has its OD-03 mass-basis requirement, E08 is excluded but ungated values must not be promoted, and E22 remains blocked. The conflicting register entries require an owner decision, not a unilateral edit.
- **Direct source URL:** TO_VERIFY — `https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/motorbezogene-versicherungsteuer/steuersatz-motorbezogene-vers.html`; TO_VERIFY — `https://www.bmf.gv.at/` (conflicting register value).
- **Confidence:** LOW.
- **Warning:** repository context conflicts on the authoritative URL and contains no verified rate-table extract; no source was retrieved and no register was changed.

## Owner-reviewed NoVA arithmetic from committed § 6 text — [REASONED_ONLY]

Derived strictly from the committed NoVAG § 6 Abs. 2 base values (112 g deduction, 50 % cap, 200 g/km malus threshold, EUR 50/g malus, EUR 350 fixed deduction, commercial rounding, no tax credit) and § 6 Abs. 7 annual-adjustment mechanics (1.1.2022, 1.1.2023 and 1.1.2024 each: -5 g deduction, +10 percentage points cap, -15 g malus threshold, +EUR 10 malus; from 1.1.2025: -3 g deduction per year). No new official value is asserted; this is `[REASONED_ONLY]` arithmetic from committed text.

| Year | Deduction g/km (§6 Abs.2 + Abs.7) | Cap % (§6 Abs.2 + Abs.7) | Malus threshold g/km (§6 Abs.2 + Abs.7) | Malus EUR/g (§6 Abs.2 + Abs.7) | Fixed EUR (§6 Abs.2) | BMF 2026 rate page | `country-packs/AT/taxes.yaml` |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2025 | 94 | 80 | 155 | 80 | 350 | 2025 row: 94 / 80 % / 155 / 80 / 350 | 2025: 94 / 80 / 155 / 80 / 350 |
| 2026 | 91 | 80 | 155 | 80 | 350 | **exact match**: 91 / 80 % / 155 / 80 / 350 | 2026: 91 / 80 / 155 / 80 / 350 — match |
| 2027 | 88 | 80 | 155 | 80 | 350 | no 2027 row on BMF 2026 page; values not claimed as BMF-verified | 2027: 88 / 80 / 155 / 80 / 350 — match |
| 2028 | 85 | 80 | 155 | 80 | 350 | no 2028 row; not claimed | 2028: 85 / 80 / 155 / 80 / 350 — match |
| 2029 | 82 | 80 | 155 | 80 | 350 | no 2029 row; not claimed | 2029: 82 / 80 / 155 / 80 / 350 — match |

Locators: NoVAG 1991 § 6 Abs. 2 (base formula and values); § 6 Abs. 7 (annual adjustment); § 6 Abs. 2 no-credit sentence for `min_percentage = 0`. The § 6 Abs. 7 transition clause (irrevocable contract before 1 December + delivery before 1 April keeps prior-year values) is **not modelled** in the pack; see OQ-31.
## Coverage summary

| Status | Items | Count |
| --- | --- | --- |
| RETRIEVED_PARTIAL | E01, E02a, E05, E06, E09 | 5 |
| BLOCKED_BY_SCOPE | E02b, E14, E15, E16, E22 | 5 |
| OWNER_DECIDED | E08, E10, E17 | 3 |
| RETRIEVED_AND_ACCEPTABLE | E03 (BEV only), E07 | 2 |
| PENDING_OWNER | E04, E11, E12, E13, E18, E19, E20, E21, E23 | 9 |
| **Total** | 23 evidence requests (E02a/E02b are two research rows under the single E02 request) | **24** |

After the 2026-11-30 retrieval and offline field audit: E01/E02a/E05/E06 are `RETRIEVED_PARTIAL`; E03 (BEV only) and E07 are `RETRIEVED_AND_ACCEPTABLE` and FCEV remains excluded; E09 is `RETRIEVED_PARTIAL` after retrieval of KFG § 57a statutory text. OD-02 is corrected to first-registration-year attachment. `E04` remains PENDING_OWNER; `E08`, `E10` and `E17` remain OWNER_DECIDED and non-verifying; `E02b`, `E14`, `E15`, `E16`, `E22` remain BLOCKED_BY_SCOPE. No item is marked `VERIFIED`.

For E18–E23, the owner register/attestation (E18), dated rule statement/attestation (E19), catalog acceptances (E20/E21), BMF source authority (E23) and explicit ICE 2028/2029 determinations (E22) are still outstanding; E18, E19, E20, E21 and E23 remain `PENDING_OWNER`, while E22 stays `BLOCKED_BY_SCOPE`. E19 explicitly connects to E22; E22 remediation must be a separate later authorized change. E23 gates E05, E06, E07, E08 and E22 and requires resolution of the conflicting `sources.yaml` homepage pointer versus the specific `taxes.yaml`/dossier rate-page pointer.

The controlled-retrieval package was executed on 2026-11-30 under owner GO for **E01, E02a, E03 BEV scope, E05, E06, E07 and E09**; results are recorded above. Revision 7 (proposed OD-11 "not granted" gate) was superseded by that executed GO. No item was marked `VERIFIED` or changed in any pack/TCO output.

No item is marked VERIFIED. No source URL, effective date, rate, threshold, or legal citation was checked against an official publication in this task.
