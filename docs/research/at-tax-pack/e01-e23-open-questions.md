# Austrian tax-pack E01–E23 open questions

**Status:** questions resolved by the owner on **2026-11-30** are marked `RESOLVED_OWNER_DECISION_2026-11-30`; items whose governing standard is fixed but whose official evidence is not supplied are `PENDING_EVIDENCE`; all other owner actions remain `PENDING_OWNER`. These questions are derived only from repository context and recorded owner decisions; none is answered by external research in this task.

**Companion documents:** [source map](e01-e23-source-map.md) · [research plan](e01-e23-research-plan.md)

**PR metadata:** current PR #186 head before this reconciliation commit de8cfbd5623532834f4d426534824b97b343c5f4; live PR base 7ff010d202e6399e6114ae5004e6edae5f3494fb; documented research baseline 7ade7187f9561e1d3cf9033e42c8427b26fb204b. PR #186 changes four files: docs/research/at-tax-pack/e01-e23-source-map.md, docs/research/at-tax-pack/e01-e23-research-plan.md, docs/research/at-tax-pack/e01-e23-open-questions.md, docs/research/at-tax-pack/owner-decisions-20261130.md. E17 relates to OQ-27, not OQ-14. The 10/27/33/14 unittest counts are documented historical results, not checks executed on the current host.

**Retrieval outcome (2026-11-30, owner GO):** the prior work order retrieved five authorized URLs; work order CA-ATTAX-EVIDENCE-20261130-B retrieved 10 further content pages (13 including robots checks) from the authorized hosts, with no crawling, logins or forms. Exact URLs, UTC times, SHA-256 digests, quoted spans, locators and licence/terms status are recorded in [the CA-ATTAX-B retrieval register](../../evidence/at-tax-pack/owner-supplied/CA-ATTAX-B/retrieval-register-20261130.md). Work order CA-ATTAX-EVIDENCE-20261130-C used 4 of 6 pages and recorded NoVAG §6 mismatches plus a fail-closed VersStG §6 in [the CA-ATTAX-C retrieval register](../../evidence/at-tax-pack/owner-supplied/CA-ATTAX-C/retrieval-register-20261130.md).

**E02 note:** `E02a` and `E02b` are two research rows under the **single original E02 evidence request**; no separate `E02b` evidence request was created or should be created.

## Owner-decision record — 2026-11-30

The following scoped decisions were recorded by the owner on **2026-11-30** for documentation only. They do not authorize retrieval, verification, promotion, pack/TCO change, or a legal conclusion.

| Item | Recorded owner decision | Status effect and boundary |
| --- | --- | --- |
| E04 | VAT non-recovery statement not yet supplied. | Remains `PENDING_OWNER`; both official net-base rule and dated owner statement are still required. |
| E06 | **Official BMF wording governs** the statutory mass basis; `curb_mass_kg` remains an **unverified implementation assumption**. | Remains `PENDING_OWNER` until official BMF wording is supplied; no curb-mass finding is made. |
| E08 | PHEV 2024–2029 is **excluded from the current verification scope**. | Exclusion path selected (`OWNER_DECIDED`); values remain unverified and **must not be promoted**. |
| E09 | Authoritative **ÖAMTC/ARBÖ or statutory wording** governs the grace-period interpretation; **no owner interpretation is imposed**. | KFG § 57a statutory text retrieved in work-order B; E09 is `RETRIEVED_PARTIAL`/unverified with no cost effect. |
| E10 | EUR 35.00 average inspection and EUR 15.00 reinspection are approved as dated **owner modelling proxies**, not official fees. | `OWNER_DECIDED`; LOW confidence and proxy labelling retained; no membership-discount derivation. |
| E17 | **5 years** and **15,000 km/year** are approved as the default TCO scenario. | `OWNER_DECIDED`; fixes the horizon for E14–E16 and into E22, but does not close those items or change any TCO output. |
| E19 | OD-09 fixes the rule-review **cut-off at 2026-11-30** and defines material as **any enacted or pending rule that could change either accepted result's TCO**. | Scope decision only; E19 remains `PENDING_OWNER` until a dated owner statement or commissioned attestation is supplied. E22 is explicitly connected. |

### OQ-01 — Evidence-request directory name and merge state

- **Question:** The assignment names `docs/at-tax-pack-evidence-requests-20261129/`; the actual E01–E23 `EVIDENCE_REQUEST.md` files are at `docs/evidence/at-tax-pack/owner-supplied/E<NN>/EVIDENCE_REQUEST.md` on open PR #185 head `05f228378d846258d09ba0e35c04f24053f4fe98`. Which path is authoritative for this research series, and should these research documents link to PR #185 or await its merge?
- **Affected E01–E23 item(s):** all (E01–E23)
- **Why it blocks research or verification:** internal links to request files cannot resolve on this branch; audit trail needs one canonical request location.
- **Recommended owner decision:** confirm the PR #185 path as canonical and decide whether PR #185 must merge before final evidence intake; do not rename or edit request files here.
- **Current status:** PENDING_OWNER

### OQ-02 — Missing staging/candidate artifacts named in handover

- **Question:** `docs/research/staging-research-task-queue-2026-11-29.json`, `docs/research/staging-owner-decision-dossier-2026-11-29.json`, `docs/research/staging-completion-worksheet-2026-11-29.csv`, and `reports/catalog-quality.json` are named in the handover/decision package but are absent at the branch base, `main`, and fetched PR refs. Should they be supplied to the research branch, or treated as local-only evidence outside repository scope?
- **Affected E01–E23 item(s):** E20, E21; indirectly E18/E19
- **Why it blocks research or verification:** candidate/staging evidence cannot be cross-checked against repository records; catalog-quality provenance referenced by the decision package is unavailable.
- **Recommended owner decision:** supply the exact artifacts or confirm that catalog acceptance (E20/E21) relies solely on the two `catalog/variants/*.json` records.
- **Current status:** PENDING_OWNER

### OQ-03 — Base commit versus latest handover

- **Question:** The task fixes base `7ade7187f9561e1d3cf9033e42c8427b26fb204b`, whose `CURRENT.md` points to handover `...20261129-1905-001`, while the requested latest handover `...20261129-2130-001` and the evidence-gaps addendum exist only on later `main` commits from PR #181/#182. Should research deliverables be based strictly on `7ade718`, or rebased onto current `main`?
- **Affected E01–E23 item(s):** all (E01–E23)
- **Why it blocks research or verification:** the authoritative handover and E22/E23 addendum are not present in the working branch; audits may compare against different baselines.
- **Recommended owner decision:** confirm `7ade718` as the research baseline and accept external references to later handover/addendum commits, or authorize a rebase onto current `main`.
- **Current status:** PENDING_OWNER

### OQ-04 — NoVA temporal basis and 2025 partial year

- **Question:** `taxes.yaml` sets `nova.effective_from: 2025-07-01`, but E02 asks for "2025" parameters. Does the 2025 value (94 g/km) apply only from 2025-07-01, and are rules keyed by first-registration year or by calculation year across a five-year horizon?
- **Affected E01–E23 item(s):** E01, E02a, E02b, E17
- **Owner decision 2026-11-30 (OD-01):** NoVA attaches to the **first-registration date**; the 2025 cut-over is **2025-07-01**. E02a is `RETRIEVED_PARTIAL` after retrieval; E02b remains `BLOCKED_BY_SCOPE` because yearly sources are still missing; interpolation remains prohibited.
- **Current status:** RESOLVED_OWNER_DECISION_2026-11-30

### OQ-05 — 2027–2029 NoVA values: enacted law or draft projection

- **Question:** Repository contains yearly deductions 94/91/88/85/82 with no official source pointer for 2027–2029. Are these enacted statutory values, draft projections, or placeholders requiring replacement?
- **Affected E01–E23 item(s):** E02b
- **Why it blocks research or verification:** E02b remains BLOCKED_BY_SCOPE because no official yearly source can be targeted from repository context; interpolation or extrapolation from 2025/2026 is explicitly forbidden.
- **Recommended owner decision:** supply one official BMF document/page per year (2027, 2028, 2029) or approve authorized discovery; do not accept pattern-based values.
- **Current status:** PENDING_OWNER

### OQ-06 — Conflicting BMF NoVA source pointers

- **Question:** `country-packs/AT/sources.yaml` records TO_VERIFY — `https://www.bmf.gv.at/themen/steuern/verkehr-und-immobilien/normverbrauchsabgabe.html`, while `taxes.yaml` and `data/research/taxation_dossiers_20261129.json` record the `nova-steuersatz/rechtslage_ab_1_juli_2025.html` path. Which is the authoritative source register entry for the tax base and rate table?
- **Affected E01–E23 item(s):** E01, E02a, E03, E04
- **Why it blocks research or verification:** evidence may be attributed to the wrong official page.
- **Recommended owner decision:** choose the authoritative URL(s) and require the register to be reconciled in a later, separately authorized change.
- **Current status:** PENDING_OWNER

### OQ-07 — FCEV NoVA exemption wording

- **Question:** The pack lists `exemptions: [bev, fcev]`, while the repository's named statutory rule covers zero-CO2 electric/hydrogen vehicles under `§ 3 Abs. 1 Z 1 NoVAG 1991`. Does this expressly cover FCEV M1 vehicles for 2026, and what separate FCEV acceptance wording is required?
- **Affected E01–E23 item(s):** E03 (FCEV acceptance field), E18
- **Owner decision 2026-11-30 (OD-05):** E03 verification is narrowed to **BEV**; FCEV is **unverified and out of scope**. No FCEV eligibility is inferred from CO2 = 0, the BEV/zero-CO2 statute, or the pack's exemption list.
- **Current status:** RESOLVED_OWNER_DECISION_2026-11-30 (scope decision only; not FCEV verification)

### OQ-08 — BEV weight-tax basis and tier interpretation (E06)

- **Question:** Does official evidence establish each E06 field: the `900 kg` deduction, `200 kg` minimum taxable mass, `0.015`/`0.030`/`0.045 EUR/kg` tiers, the exact statutory mass basis (own weight/curb mass versus maximum permissible mass), and the tier application method (progressive versus flat rate within band)?
- **Affected E01–E23 item(s):** E06
- **Owner decision 2026-11-30 (OD-03):** **official BMF wording governs** the statutory mass basis; `curb_mass_kg` remains an **unverified implementation assumption**. E06 remains gated on official mass-basis wording.
- **Why it still blocks research or verification:** no official excerpt identifying the mass basis or tier application method has been supplied; wrong mass basis or tier interpretation would change monthly tax for the Tesla result.
- **Current status:** PENDING_EVIDENCE (mass basis evidenced as Eigengewicht; effective date and transition wording not supplied)

### OQ-09 — Effective-date split between NoVA and motor-related insurance tax

- **Question:** `manifest.yaml` has `effective_from: 2025-04-01`, `taxes.yaml.nova.effective_from` is `2025-07-01`, and BEV motor-tax tiers are `2025-04-01`. Should the manifest date be interpreted as the earliest component date, and does it create any additional transition rule for vehicles registered between those dates?
- **Affected E01–E23 item(s):** E01, E02a, E02b, E03, E04, E05, E06, E07, E08, E19
- **Owner decisions 2026-11-30:** OD-01 fixes NoVA to first-registration date with a 2025-07-01 cut-over; OD-02 (corrected 2026-11-30) fixes insurance-tax deductions to the first-registration year per the retrieved BMF source. These rules affect mapping but do not interpret the manifest date.
- **Why it still blocks research or verification:** transition claims could be misdated; the manifest-date meaning and any transition cases remain undecided.
- **Current status:** PENDING_OWNER (partially informed by OD-01/OD-02; not resolved)

### OQ-10 — PHEV full-evidence versus dated-exclusion paths (E08)

- **Question:** Under E08, will the owner choose path A — full official evidence for every yearly value from 2024–2029 (power deductions 61/60/59/58/57/56 kW; CO2 deductions 13/12/24/24/36/35 g/km; 5 kW/5 g/km minima; 0.72 EUR rate) — or path B — a dated formal exclusion of PHEV rules from verification scope? The paths are mutually exclusive.
- **Affected E01–E23 item(s):** E08, E18, E19, E23
- **Owner decision 2026-11-30 (OD-04):** path B selected; PHEV 2024–2029 rules are **excluded from the current verification scope** and PHEV values remain **unverified**. Pack completeness is unchanged and values **must not be promoted**.
- **Current status:** RESOLVED_OWNER_DECISION_2026-11-30 (exclusion, not verification or promotion)

### OQ-11 — Definitions of tyre, maintenance and insurance proxies

- **Question:** `defaults.yaml` gives single BEV/ICE values for tyres (30,000 km / EUR 800), maintenance (EUR 150/450 per year) and insurance (EUR 900/1100 per year). What scope and as-of date do these proxies represent? For E11, what vehicle class and inclusion scope apply? For E12, what work is included and for which vehicle class? For E13, what coverage level and scope apply, and how is this proxy kept distinct from `motorbezogene Versicherungssteuer`?
- **Affected E01–E23 item(s):** E11, E12, E13
- **Why it blocks research or verification:** each value needs either dated owner approval or an attributable source; without scope definitions the approval/source cannot be evaluated. Tax-statement evidence must not be substituted for the insurance proxy.
- **Recommended owner decision:** provide dated written approvals or attributable sources for all three families, with vehicle class, inclusion scope, included work, coverage level and scope as applicable.
- **Current status:** PENDING_OWNER (expanded 2026-11-30)

### OQ-12 — E-Control tariff source and tariff type

- **Question:** `sources.yaml` records only the E-Control homepage for `at-econtrol`. Which exact E-Control page/document provides EUR 0.35/kWh, what is its effective date, and is it a regulated tariff, a published average, or a household offer?
- **Affected E01–E23 item(s):** E14
- **Why it blocks research or verification:** E14 remains `BLOCKED_BY_SCOPE` until the exact E-Control tariff page/document, value, effective date and tariff type are identified or supplied; the homepage is not attributable evidence.
- **Recommended owner decision:** supply the exact page/document with value, effective date and tariff type, or authorize controlled source discovery.
- **Current status:** PENDING_OWNER (E14 remains BLOCKED_BY_SCOPE)

### OQ-13 — Fuel-price geography, series and relevance

- **Question:** Petrol EUR 1.65/L and diesel EUR 1.55/L have no date or geography in `defaults.yaml`. Which attributable dated official price series/location/date applies, and should E15 (petrol) be excluded from scope because the accepted Tiguan is `ice_diesel`?
- **Affected E01–E23 item(s):** E15, E16
- **Why it blocks research or verification:** E15 and E16 remain `BLOCKED_BY_SCOPE`; no target official dated series can be identified. E15's possible out-of-scope status cannot be treated as closure without an explicit owner decision.
- **Recommended owner decision:** provide an attributable dated official price series/source, and explicitly decide whether E15 is out of scope for the accepted diesel Tiguan result.
- **Current status:** PENDING_OWNER (E15/E16 remain BLOCKED_BY_SCOPE; E15 scope question open)

### OQ-14 — Accepted results versus current draft pack

- **Question:** The published artifact envelope is `engine_version: 0.4.0`, `country_pack: AT@1.0.0`, generated `2026-11-10T08:52:24.474152+00:00`, with results 198.60 (Tesla) and 387.16 (Tiguan) EUR/month; the repository pack is `AT@1.2.0-draft`. Which figures are the "accepted results" the E-requests refer to, and under what owner decision may `scripts/publish_tco.py` regenerate the artifact after verification?
- **Affected E01–E23 item(s):** E20, E21; indirectly all items affecting TCO values
- **Why it blocks research or verification:** acceptance evidence may attach to a different pack version than current rules.
- **Recommended owner decision:** identify the accepted artifact/pack identity and keep regeneration draft-PR-only until explicit owner GO.
- **Current status:** PENDING_OWNER

### OQ-15 — §57a authoritative wording and source cross-check (E09)

- **Question:** Does authoritative wording establish the `3-2-1-1-1` interval schedule, the four-month grace period, whether grace applies before, after, or both before and after the due date, and the vehicle-class scope? Can the owner authorize later cross-checking of both ÖAMTC and ARBÖ sources without any retrieval in this task?
- **Affected E01–E23 item(s):** E09
- **Owner decision 2026-11-30 (OD-06):** authoritative **ÖAMTC/ARBÖ or statutory wording governs** the grace-period interpretation; **no owner interpretation is imposed**. The grace period **must not affect costs until evidenced**. E09 is `RETRIEVED_PARTIAL` after KFG § 57a retrieval; no cost effect.
- **Why it still blocks verification:** explicit authoritative wording for all four fields and cross-checking of both publisher sources are still required; a YAML comment is not sufficient. Neither source was retrieved here and no cost output changed.
- **Current status:** PENDING_OWNER (source wording not supplied; no owner interpretation recorded)

### OQ-16 — Exception register for regional/class/fuel/ownership scope

- **Question:** E18 asks for "every" exception, but the repository has only `inspections.yaml.applies_to`/`exemptions` and no tax-wide exception register. What is the exhaustive dated owner register or commissioned attestation for all seven candidate dimensions — regional, vehicle class, fuel type, ownership, use, registration date and transitional rules — and which E-items and accepted results does each exception touch?
- **Affected E01–E23 item(s):** E18, E03, E08, E09, E15, E16, E22
- **Why it blocks research or verification:** unstated exceptions could invalidate either accepted result; each dimension must be mapped to E-items and to Tesla, Tiguan, both or neither.
- **Recommended owner decision:** provide a dated exception register or commissioned attestation with the seven-dimension mapping; do not treat the candidate mapping in the source map as evidence.
- **Current status:** PENDING_OWNER (expanded 2026-11-30; E18 remains PENDING_OWNER)

### OQ-17 — "Material rule" and cut-off for pending changes through 2029

- **Question:** E19 requires a statement on "all material rules through 2029" and any enacted or pending change. Which rules count as material, what is the statement's "as of" cut-off date, and how must the statement connect to E22?
- **Affected E01–E23 item(s):** E19, E22
- **Owner decision 2026-11-30 (OD-09):** cut-off is **2026-11-30**; **material** means any enacted or pending rule that could change either accepted result's TCO. E19 remains `PENDING_OWNER` because the dated owner statement or commissioned attestation has not been supplied. The statement must explicitly connect to E22.
- **Current status:** RESOLVED_OWNER_DECISION_2026-11-30 (scope and E22 connection only; statement still pending)

### OQ-18 — Tesla catalog acceptance with low-confidence provenance

- **Question:** `catalog/variants/tesla.model-3.highland.rwd-60.json` has `provenance.confidence: low`, `reviewed_by: null`, and a source described as "field inventory check only". Does the owner issue a dated acceptance of this exact record under E20, or supply replacement attributable evidence?
- **Affected E01–E23 item(s):** E20
- **Why it blocks research or verification:** catalog `status: current` is **not** equivalent to evidenced acceptance; the low-confidence provenance warning is preserved.
- **Recommended owner decision:** issue a dated acceptance statement identifying the record or supply replacement evidence; no catalog or promotion state may change in this documentation-only revision.
- **Current status:** PENDING_OWNER (E20 remains PENDING_OWNER)

### OQ-19 — Tiguan catalog acceptance with placeholder price

- **Question:** `catalog/variants/vw.tiguan.2026.tdi-150.json` explicitly notes "Placeholder AT list price; verify against VW AT configurator" and has `provenance.confidence: low`. Does the owner issue a dated acceptance of this exact record under E21, or supply replacement attributable evidence?
- **Affected E01–E23 item(s):** E21
- **Why it blocks research or verification:** the request explicitly forbids **silent placeholder promotion**; an undated or implicit acceptance is insufficient.
- **Recommended owner decision:** state with a date whether the placeholder price is accepted or must be replaced; do not promote the placeholder in this revision.
- **Current status:** PENDING_OWNER (E21 remains PENDING_OWNER)

### OQ-20 — ICE 2028–2029 applicability and remedy

- **Question:** E22 requires an **explicit official determination for both 2028 and 2029** for M1 ICE. If the tax applies, does the owner authorize a later, separately scoped pack amendment with the new rule; if it does not apply, which official termination/expiry source closes each year?
- **Affected E01–E23 item(s):** E22, E07, E17, E19
- **Owner decision 2026-11-30 (OD-02):** insurance-tax deductions attach to the first-registration year, according to the official BMF source retrieved 2026-11-30, but **no 2028–2029 ICE rule may be inferred from 2026 or 2027**. E22 remains `BLOCKED_BY_SCOPE`.
- **Why it still blocks research or verification:** repository has no ICE 2028/2029 rule; `scripts/tco_engine.py::motor_monthly` fails closed, and this task cannot change pack logic. The 2026 attachment decision supplies neither year's rule. Any downstream remediation must be a **separate, later authorized change**.
- **Current status:** PENDING_OWNER (E22 remains BLOCKED_BY_SCOPE; remediation not authorized here)

### OQ-21 — Authoritative BMF Versicherungssteuer source

- **Question:** E23 requires the exact document title, version, URL, publication date if available, retrieval date, licence/terms and full rate-table extract. Which URL is canonical given that `country-packs/AT/sources.yaml` points `at-bmf-motorbez` to TO_VERIFY — `https://www.bmf.gv.at/`, while `country-packs/AT/taxes.yaml` and `data/research/taxation_dossiers_20261129.json` record TO_VERIFY — `https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/motorbezogene-versicherungsteuer/steuersatz-motorbezogene-vers.html`?
- **Affected E01–E23 item(s):** E23, E05, E06, E07, E08, E22
- **Why it blocks research or verification:** every Versicherungssteuer value depends on the chosen source; the register conflict is unresolved. **E23 gates E05, E06, E07, E08 and E22.**
- **Recommended owner decision:** confirm the authoritative source and full metadata set, resolve the register discrepancy, and record the resolution in a later authorized change; no register was edited here.
- **Current status:** PENDING_OWNER (E23 remains PENDING_OWNER)

### OQ-22 — Retrieval authorization and evidence-type precedence

- **Question:** Which owner action authorizes retrieval for READY_TO_RESEARCH items, and when an official page and a commissioned attestation disagree, which evidence type prevails for verification? Does that GO apply to the final controlled-retrieval request prepared in the research plan?
- **Affected E01–E23 item(s):** all (E01–E23); final package limited to E01, E02a, E03 BEV scope, E05, E06, E07, E09
- **Why it blocks research or verification:** no retrieval or validation may occur without a clear gate; precedence affects acceptance. The final package is prepared only and does not itself authorize execution.
- **Recommended owner decision:** define the controlled-retrieval GO and precedence rule before any research execution; keep the package scope closed to the seven listed items unless the owner expands it explicitly.
- **Current status:** PENDING_OWNER (see OQ-28 for the scoped package GO)

### OQ-23 — Complete 2026/2025 NoVA formula document (E01/E02a)

- **Question:** Which statutory provision or official BMF document states the **complete** 2026 NoVA formula (all eight parameters) and the corresponding complete 2025 formula? Can the owner supply such a document, and confirm that a BMF overview page alone is not accepted?
- **Affected E01–E23 item(s):** E01, E02a
- **Why it blocks research or verification:** both items now require a complete-formula evidence field; repository context supplies only overview/legal-position page pointers and draft YAML values.
- **Recommended owner decision:** supply the exact statutory provision/official document with title, URL and excerpt for each year, and confirm the overview-page-only exclusion.
- **Current status:** PENDING_OWNER

### OQ-24 — Transition evidence from BEV exemption to power tiers (E05)

- **Question:** What official evidence establishes the change from the pre-2025-04-01 BEV motor-tax exemption to the new power-tier regime, including the exemption end date, tier start date, and the rule for first registrations on either side of 2025-04-01?
- **Affected E01–E23 item(s):** E05
- **Why it blocks research or verification:** E05 now has an explicit transition-evidence acceptance field; the repository records `BSMG 2025, BGBl. I Nr. 7/2025, effective 2025-04-01` but no official wording or transition rule.
- **Recommended owner decision:** supply the official transition document/excerpt or commissioned attestation with dates and scope.
- **Current status:** PENDING_OWNER

### OQ-25 — ICE 2026 evidence fields and attachment rule (E07)

- **Question:** Does official evidence establish every E07 field — `59 kW` power deduction, `97 g/km` CO2 deduction, `5 kW` and `5 g/km` minima, `0.72 EUR` rate, effective date, M1 petrol/diesel/HEV scope, and first-registration-year attachment? Can the owner confirm that no 2028–2029 ICE rule may be inferred from 2026 or 2027?
- **Affected E01–E23 item(s):** E07 (with E22 kept separate)
- **Owner decision 2026-11-30 (OD-02):** insurance-tax deductions attach to the **first-registration year**, according to the official BMF source retrieved 2026-11-30. No 2028–2029 ICE rule may be inferred from 2026 or 2027; E22 remains `BLOCKED_BY_SCOPE`.
- **Why evidence is still needed:** official wording for the remaining E07 fields has not been retrieved; the attachment rule is owner-decided, not verified.
- **Current status:** RESOLVED_OWNER_DECISION_2026-11-30 (attachment rule only)

### OQ-26 — Inspection-cost acceptance path (E10)

- **Question:** Under E10, will the owner accept path A — attributable official source plus retrieval date for EUR 35.00 average inspection and EUR 15.00 reinspection — or path B — dated owner approval of both amounts as modelling proxies? Can the owner confirm that no cost may be derived from membership discounts?
- **Affected E01–E23 item(s):** E10
- **Owner decision 2026-11-30 (OD-07):** path B satisfied; EUR 35.00 average inspection and EUR 15.00 reinspection are approved as **owner modelling proxies** dated **2026-11-30**, **not official fees**. No cost is derived from membership discounts; LOW confidence and proxy labelling are retained.
- **Current status:** RESOLVED_OWNER_DECISION_2026-11-30 (proxy approval, not verification or official-fee determination)

### OQ-27 — Default horizon and annual kilometres (E17)

- **Question:** Are the 5-year horizon and 15,000 km/year in `country-packs/AT/defaults.yaml` accepted as the default TCO scenario for both accepted results and for the consumption assumptions in E14–E16?
- **Affected E01–E23 item(s):** E17, E14, E15, E16, E22
- **Owner decision 2026-11-30 (OD-08):** **5 years** and **15,000 km/year** are approved as the default TCO scenario, dated **2026-11-30**. E17 becomes `OWNER_DECIDED`; the scenario fixes the horizon over which E14–E16 assumptions apply and reaches 2028–2029 for E22, but does not close E14, E15, E16 or E22.
- **Current status:** RESOLVED_OWNER_DECISION_2026-11-30 (scenario approval, not verification or downstream closure)

### OQ-28 — Final controlled-retrieval package GO

- **Question:** Does the owner authorize the final controlled-retrieval request exactly as prepared in the research plan, covering **E01, E02a, E03 BEV scope, E05, E06, E07 and E09**, and confirm the evidence-precedence rule before any retrieval or validation?
- **Affected E01–E23 item(s):** E01, E02a, E03 (BEV scope), E05, E06, E07, E09; generic gate in OQ-22
- **Why it blocks research or verification:** the package is prepared from repository context only; without an explicit GO nothing may be retrieved. E06 remains `PENDING_EVIDENCE` and E23 source authority remains unresolved, so package inclusion does not close either item.
- **Recommended owner decision:** record a dated GO with allowed candidate URLs, retrieval dates, required artifact metadata, cross-check obligations and evidence precedence; do not expand the package without a further decision.
- **Current status:** PENDING_OWNER (package prepared, not executed)

## Owner decision summary

### OQ-29 — KFG § 57a version expiry within the TCO horizon

- **Question:** the KFG 1967 § 57a text retrieved in work order B states Inkrafttretensdatum `30.07.2026` and Außerkrafttretensdatum `18.05.2027`. A later amendment therefore exists. How should the approved 5-year / 15,000 km default TCO scenario treat a § 57a rule that expires before the horizon ends?
- **Affected E01–E23 item(s):** E09, E17, E18, E22
- **Why it blocks verification:** the inspection interval/grace wording currently evidenced applies only until 2027-05-18; no later statutory version was retrieved under work order C.
- **Recommended owner decision:** record whether the current § 57a text is accepted as a dated modelling proxy for the whole horizon, or supply/authorize retrieval of the successor version. No grace-period cost effect may be applied merely by extrapolation.
- **Current status:** PENDING_OWNER (added 2026-11-30, work order C)

### OQ-30 — NoVA year for `vw.tiguan.2026.tdi-150`

- **Question:** the accepted catalog record `vw.tiguan.2026.tdi-150` has no `registration.first_registration_date`. NoVA parameters attach by first-registration date/year under OD-01 and NoVAG § 1 Z 3; without that date the applicable year (and therefore the 59/97/5/5/0.72 insurance-tax row and the NoVA row) cannot be resolved from the record.
- **Affected E01–E23 item(s):** E01, E02a, E07, E20, E21, E22
- **Why it blocks verification:** no owner-supplied registration date exists; no date may be inferred from the model designation `2026`.
- **Recommended owner decision:** supply the dated first-registration evidence or an explicit owner modelling assumption recorded with scope.
- **Current status:** PENDING_OWNER (added 2026-11-30, work order D)

### OQ-31 — § 6 Abs. 7 prior-year transition clause not modelled

- **Question:** NoVAG § 6 Abs. 7 states that vehicles with an irrevocable written purchase contract concluded before 1 December of a year and delivery / intra-Community acquisition before 1 April of the following year may continue to use the values valid to 31 December of that year. Does the pack need this transition, and if so how should it be represented without a contract/delivery date field?
- **Affected E01–E23 item(s):** E01, E02a, E22
- **Why it blocks verification:** the clause is evidenced in committed § 6 text but not modelled in `country-packs/AT/taxes.yaml`; no contract or delivery date is present in accepted records.
- **Recommended owner decision:** confirm out-of-scope modelling assumption or supply the required dates and pack design (pack edits require a separate GO).
- **Current status:** PENDING_OWNER (added 2026-11-30, work order D)

The register contains 31 questions. The scoped owner decisions dated **2026-11-30** are recorded in the [owner-decision record](#owner-decision-record--2026-11-30) above.

| Status | Questions | Count |
| --- | --- | --- |
| RESOLVED_OWNER_DECISION_2026-11-30 | OQ-04, OQ-07, OQ-10, OQ-17, OQ-25, OQ-26, OQ-27 | 7 |
| PENDING_EVIDENCE | OQ-08 | 1 |
| PENDING_OWNER | OQ-01, OQ-02, OQ-03, OQ-05, OQ-06, OQ-09, OQ-11, OQ-12, OQ-13, OQ-14, OQ-15, OQ-16, OQ-18, OQ-19, OQ-20, OQ-21, OQ-22, OQ-23, OQ-24, OQ-28, OQ-29, OQ-30, OQ-31 | 23 |
| **Total** | — | **31** |

Resolved scope decisions are not verification claims: OQ-07 narrows FCEV out of scope, OQ-10 excludes PHEV without promotion, OQ-17 fixes the E19 cut-off/materiality and E22 connection while the dated statement is still pending, OQ-25 fixes only the E07 attachment rule, OQ-26 approves modelling proxies rather than official fees, and OQ-27 approves only the default TCO scenario. OQ-16 now requires the seven-dimension E18 register mapped to E-items and accepted results; OQ-20 requires separate explicit 2028/2029 determinations with later remediation out of scope; OQ-21 requires E23 metadata and canonical-URL resolution with gating over E05/E06/E07/E08/E22; OQ-28 records that the controlled-retrieval package was executed on 2026-11-30 under owner GO, with no follow-on links; OQ-29 records that the KFG § 57a version expires 2027-05-18 within the 5-year TCO horizon. OQ-08 remains `PENDING_EVIDENCE` because effective-date and transition wording are still required; OQ-15 remains `PENDING_OWNER` because authoritative wording is still required; E09 is `RETRIEVED_PARTIAL` with no owner interpretation imposed. No question was answered by external research in this task; all URLs remain `TO_VERIFY`.
