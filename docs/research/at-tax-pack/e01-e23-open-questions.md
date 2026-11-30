# Austrian tax-pack E01–E23 open questions

**Status:** every item below is `PENDING_OWNER`. These questions are derived only from repository context; none is answered by external research in this task.

**Companion documents:** [source map](e01-e23-source-map.md) · [research plan](e01-e23-research-plan.md)

**E02 note:** `E02a` and `E02b` are two research rows under the **single original E02 evidence request**; no separate `E02b` evidence request was created or should be created.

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
- **Why it blocks research or verification:** without the attachment rule, an official rate table cannot be mapped to a vehicle reliably. E02a is PENDING_OWNER until this is confirmed and becomes READY_TO_RESEARCH only afterward; E02b remains separately blocked by missing yearly sources.
- **Recommended owner decision:** specify the temporal attachment rule and the 2025 cut-over date in writing; confirm that no interpolation between years is permitted.
- **Current status:** PENDING_OWNER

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
- **Why it blocks research or verification:** E03 now requires separate BEV and FCEV acceptance criteria; FCEV eligibility may not be inferred from CO2 = 0, from the BEV/zero-CO2 statute, or from the pack's own exemption list. The repository has no FCEV-specific excerpt.
- **Recommended owner decision:** supply the official hydrogen/FCEV eligibility wording with date and scope, or narrow the pack exemption scope by owner decision.
- **Current status:** PENDING_OWNER

### OQ-08 — BEV weight-tax basis and tier interpretation (E06)

- **Question:** Does official evidence establish each E06 field: the `900 kg` deduction, `200 kg` minimum taxable mass, `0.015`/`0.030`/`0.045 EUR/kg` tiers, the exact statutory mass basis (own weight/curb mass versus maximum permissible mass), and the tier application method (progressive versus flat rate within band)?
- **Affected E01–E23 item(s):** E06
- **Why it blocks research or verification:** E06 is PENDING_OWNER until the owner confirms the statutory mass basis; it becomes READY_TO_RESEARCH only after that confirmation. Wrong mass basis or tier interpretation changes monthly tax for the Tesla result.
- **Recommended owner decision:** confirm the statutory mass basis under official wording, then require official evidence for the deduction, minimum, tiers and tier application method.
- **Current status:** PENDING_OWNER

### OQ-09 — Effective-date split between NoVA and motor-related insurance tax

- **Question:** `manifest.yaml` has `effective_from: 2025-04-01`, `taxes.yaml.nova.effective_from` is `2025-07-01`, and BEV motor-tax tiers are `2025-04-01`. Should the manifest date be interpreted as the earliest component date, and does it create any additional transition rule for vehicles registered between those dates?
- **Affected E01–E23 item(s):** E01, E02a, E02b, E03, E04, E05, E06, E07, E08, E19
- **Why it blocks research or verification:** transition claims could be misdated.
- **Recommended owner decision:** document the intended meaning of the manifest date and any transition cases.
- **Current status:** PENDING_OWNER

### OQ-10 — PHEV full-evidence versus dated-exclusion paths (E08)

- **Question:** Under E08, will the owner choose path A — full official evidence for every yearly value from 2024–2029 (power deductions 61/60/59/58/57/56 kW; CO2 deductions 13/12/24/24/36/35 g/km; 5 kW/5 g/km minima; 0.72 EUR rate) — or path B — a dated formal exclusion of PHEV rules from verification scope? The paths are mutually exclusive.
- **Affected E01–E23 item(s):** E08, E18, E19, E23
- **Why it blocks research or verification:** no official excerpt explains the non-monotonic CO2 sequence, and pack completeness versus verification scope is unresolved. Partial yearly evidence does not satisfy path A.
- **Recommended owner decision:** select one path; if path A, supply an official explanation of the non-monotonic CO2 sequence with every yearly value; if path B, issue a dated exclusion decision.
- **Current status:** PENDING_OWNER

### OQ-11 — Definitions of tyre, maintenance and insurance proxies

- **Question:** `defaults.yaml` gives single BEV/ICE values for tyres (30,000 km / EUR 800), maintenance (EUR 150/450 per year) and insurance (EUR 900/1100 per year). What scope, vehicle class, coverage level, price basis and as-of date do these proxies represent?
- **Affected E01–E23 item(s):** E11, E12, E13
- **Why it blocks research or verification:** without definitions, an attributable source or owner approval cannot be evaluated.
- **Recommended owner decision:** provide dated written definitions/approvals for all three proxy families.
- **Current status:** PENDING_OWNER

### OQ-12 — E-Control tariff source and tariff type

- **Question:** `sources.yaml` records only the E-Control homepage for `at-econtrol`. Which exact E-Control page/document provides EUR 0.35/kWh, what is its effective date, and is it a regulated tariff, a published average, or a household offer?
- **Affected E01–E23 item(s):** E14
- **Why it blocks research or verification:** homepage is not attributable evidence and tariff type affects applicability.
- **Recommended owner decision:** supply the exact page/document with effective date or authorize controlled source discovery.
- **Current status:** PENDING_OWNER

### OQ-13 — Fuel-price geography, series and relevance

- **Question:** Petrol EUR 1.65/L and diesel EUR 1.55/L have no date or geography in `defaults.yaml`. Which official series/location/date applies, and should E15 (petrol) be excluded from scope because the accepted Tiguan is `ice_diesel`?
- **Affected E01–E23 item(s):** E15, E16
- **Why it blocks research or verification:** no target source can be identified; scope of E15 is ambiguous.
- **Recommended owner decision:** provide dated attributable price evidence and decide whether E15 is excluded for the accepted results.
- **Current status:** PENDING_OWNER

### OQ-14 — Accepted results versus current draft pack

- **Question:** The published artifact envelope is `engine_version: 0.4.0`, `country_pack: AT@1.0.0`, generated `2026-11-10T08:52:24.474152+00:00`, with results 198.60 (Tesla) and 387.16 (Tiguan) EUR/month; the repository pack is `AT@1.2.0-draft`. Which figures are the "accepted results" the E-requests refer to, and under what owner decision may `scripts/publish_tco.py` regenerate the artifact after verification?
- **Affected E01–E23 item(s):** E20, E21; indirectly all items affecting TCO values
- **Why it blocks research or verification:** acceptance evidence may attach to a different pack version than current rules.
- **Recommended owner decision:** identify the accepted artifact/pack identity and keep regeneration draft-PR-only until explicit owner GO.
- **Current status:** PENDING_OWNER

### OQ-15 — §57a authoritative wording and source cross-check (E09)

- **Question:** Does authoritative wording establish the `3-2-1-1-1` interval schedule, the four-month grace period, whether grace applies before, after, or both before and after the due date, and the vehicle-class scope? Can the owner authorize later cross-checking of both ÖAMTC and ARBÖ sources without any retrieval in this task?
- **Affected E01–E23 item(s):** E09
- **Why it blocks research or verification:** E09 requires explicit authoritative wording for all four fields and cross-checking of both publisher sources; a YAML comment is not sufficient. Neither source was retrieved here.
- **Recommended owner decision:** supply the ÖAMTC/ARBÖ or statutory wording, record any discrepancy between publishers, and authorize controlled retrieval later if needed.
- **Current status:** PENDING_OWNER

### OQ-16 — Exception register for regional/class/fuel/ownership scope

- **Question:** E18 asks for "every" exception, but the repository has only `inspections.yaml.applies_to`/`exemptions` and no tax-wide exception register. What is the exhaustive exception list and which accepted results does each exception touch?
- **Affected E01–E23 item(s):** E18, E03, E08, E09, E22
- **Why it blocks research or verification:** unstated exceptions could invalidate either accepted result.
- **Recommended owner decision:** provide a dated exception register or commission an attestation covering both results.
- **Current status:** PENDING_OWNER

### OQ-17 — "Material rule" and cut-off for pending changes through 2029

- **Question:** E19 requires a statement on "all material rules through 2029" and any enacted or pending change. Which rules count as material, and what is the statement's "as of" cut-off date?
- **Affected E01–E23 item(s):** E19, E22
- **Why it blocks research or verification:** an unbounded future-law question cannot be closed with a finite evidence set.
- **Recommended owner decision:** define materiality, cut-off date and accepted attestation form.
- **Current status:** PENDING_OWNER

### OQ-18 — Tesla catalog acceptance with low-confidence provenance

- **Question:** `catalog/variants/tesla.model-3.highland.rwd-60.json` has `provenance.confidence: low`, `reviewed_by: null`, and a source described as "field inventory check only". Does the owner accept this record as-is under E20, or supply replacement attributable evidence?
- **Affected E01–E23 item(s):** E20
- **Why it blocks research or verification:** catalog `status: current` is not equivalent to evidenced acceptance.
- **Recommended owner decision:** issue a dated acceptance statement or supply replacement evidence; do not promote the record silently.
- **Current status:** PENDING_OWNER

### OQ-19 — Tiguan catalog acceptance with placeholder price

- **Question:** `catalog/variants/vw.tiguan.2026.tdi-150.json` explicitly notes "Placeholder AT list price; verify against VW AT configurator" and has `provenance.confidence: low`. Can E21 be satisfied by owner acceptance of the placeholder, or is replacement evidence mandatory?
- **Affected E01–E23 item(s):** E21
- **Why it blocks research or verification:** the request explicitly forbids silent placeholder promotion.
- **Recommended owner decision:** state whether the placeholder price is accepted with a date or must be replaced.
- **Current status:** PENDING_OWNER

### OQ-20 — ICE 2028–2029 applicability and remedy

- **Question:** E22 requires an explicit determination for ICE 2028/2029. If the tax applies, does the owner authorize a later, separately scoped pack amendment with the new rule; if it does not apply, which official termination/expiry source closes the item?
- **Affected E01–E23 item(s):** E22, E07, E17, E19
- **Why it blocks research or verification:** repository has no ICE 2028/2029 rule; `scripts/tco_engine.py::motor_monthly` fails closed, and this task cannot change pack logic.
- **Recommended owner decision:** supply the official determination and decide the downstream remediation lane separately.
- **Current status:** PENDING_OWNER

### OQ-21 — Authoritative BMF Versicherungssteuer source

- **Question:** E23 requires confirmation that the rate page recorded in `taxes.yaml`/`data/research/taxation_dossiers_20261129.json` is authoritative, while `country-packs/AT/sources.yaml` records only TO_VERIFY — `https://www.bmf.gv.at/`. What exact title/version/publication date/licence applies, and which URL is canonical?
- **Affected E01–E23 item(s):** E23, E05, E06, E07, E08, E22
- **Why it blocks research or verification:** every Versicherungssteuer value depends on the chosen source; the register conflict is unresolved.
- **Recommended owner decision:** confirm the authoritative source and record the discrepancy resolution in a later authorized change.
- **Current status:** PENDING_OWNER

### OQ-22 — Retrieval authorization and evidence-type precedence

- **Question:** Which owner action authorizes retrieval for READY_TO_RESEARCH items, and when an official page and a commissioned attestation disagree, which evidence type prevails for verification?
- **Affected E01–E23 item(s):** all (E01–E23)
- **Why it blocks research or verification:** no retrieval or validation may occur without a clear gate; precedence affects acceptance.
- **Recommended owner decision:** define the controlled-retrieval GO and precedence rule before any research execution.
- **Current status:** PENDING_OWNER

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

- **Question:** Does official evidence establish every E07 field — `59 kW` power deduction, `97 g/km` CO2 deduction, `5 kW` and `5 g/km` minima, `0.72 EUR` rate, effective date, M1 petrol/diesel/HEV scope, and first-registration-year versus calculation-year attachment? Can the owner confirm that no 2028–2029 ICE rule may be inferred from 2026 or 2027?
- **Affected E01–E23 item(s):** E07 (with E22 kept separate)
- **Why it blocks research or verification:** acceptance requires explicit official wording for each field; the attachment rule changes vehicle mapping, and later-year ICE applicability is outside E07.
- **Recommended owner decision:** supply the official excerpt with scope and attachment wording, and confirm that E22 requires its own determination.
- **Current status:** PENDING_OWNER

### OQ-26 — Inspection-cost acceptance path (E10)

- **Question:** Under E10, will the owner accept path A — attributable official source plus retrieval date for EUR 35.00 average inspection and EUR 15.00 reinspection — or path B — dated owner approval of both amounts as modelling proxies? Can the owner confirm that no cost may be derived from membership discounts?
- **Affected E01–E23 item(s):** E10
- **Why it blocks research or verification:** repository context contains neither attributable cost evidence nor dated proxy approval; membership-discount derivation is not permitted.
- **Recommended owner decision:** select one path and provide the dated source/approval with scope for both values.
- **Current status:** PENDING_OWNER

## Owner decision summary

All 26 questions are `PENDING_OWNER`. The highest-priority decisions are OQ-21 (source authority), OQ-01/OQ-03 (baseline and request path), OQ-23 (complete NoVA formula document), OQ-04/OQ-05 (NoVA temporal scope and E02a/E02b split), OQ-07 (FCEV wording), OQ-24 (E05 transition), OQ-08 (E06 mass basis), OQ-25 (E07 attachment), OQ-10 (E08 path), OQ-15 (E09 wording/cross-check), OQ-26 (E10 proxy path), OQ-14 (accepted-result identity), and OQ-20 (ICE 2028–2029 determination). No question is resolved by this research deliverable.
