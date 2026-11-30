# Owner decisions record — 2026-11-30

**Authorization:** owner GO granted **2026-11-30** for the decisions below. This authorizes documentation updates only. It does **not** authorize retrieval, provider calls, credential access, pack/TCO/guard/catalog changes, promotion, merge, or push to `main`.

**Branch / PR:** `research/at-tax-pack-e01-e23-source-map-20261130`, existing draft PR #186.

**Companion documents:** [source map](e01-e23-source-map.md) · [research plan](e01-e23-research-plan.md) · [open questions](e01-e23-open-questions.md)

**E02 note:** `E02a` and `E02b` are two research rows under the **single original E02 evidence request**; no separate `E02b` evidence request was created or should be created.

## Decision register

| ID | Item(s) | Owner decision (2026-11-30) | Documentation effect | Verification caveat |
| --- | --- | --- | --- | --- |
| OD-01 | E02a, E17 | NoVA attaches to the **first-registration date**; the 2025 cut-over is **2025-07-01**. | OQ-04 resolved; E02a becomes `READY_TO_RESEARCH`. | Does not verify the 2025 formula value or supply the complete-formula document (OQ-23 remains open). |
| OD-02 (corrected 2026-11-30) | E07, E22 | Insurance-tax deductions attach to the **first-registration year**, according to the official BMF source retrieved 2026-11-30. This replaces the prior calculation-year decision. | OQ-25 corrected; E07 is `RETRIEVED_AND_ACCEPTABLE` after the offline field audit. | Supplies no standalone calendar-day effective date and no 2028–2029 ICE rule; E22 remains `BLOCKED_BY_SCOPE`. |
| OD-03 | E06 | The **official BMF wording governs** the statutory mass basis; `curb_mass` in the implementation is **unverified**. | Retrieved BMF wording states `Eigengewicht` with progressive bands; E06 is `RETRIEVED_PARTIAL`. | Effective date and transition wording remain missing; no pack or engine logic changed. |
| OD-04 | E08 | PHEV rules are **excluded from verification scope**; PHEV values remain **unverified**. | Acceptance path B selected; E08 becomes `OWNER_DECIDED`; OQ-10 resolved. | Pack completeness is unchanged; no yearly PHEV value was verified. |
| OD-05 | E03 | Verification is narrowed to **BEV**; FCEV is **unverified and out of scope**. | OQ-07 resolved; E03 BEV is `RETRIEVED_AND_ACCEPTABLE` after retrieval. | FCEV eligibility is not asserted or inferred from zero-CO2 wording. |
| OD-06 | E09 | **Official wording governs** the §57a schedule/grace interpretation; the grace period **must not affect costs until evidenced**. | OQ-15 updated with a cost guard; E09 is `RETRIEVED_PARTIAL` after KFG § 57a retrieval. | ÖAMTC/ARBÖ pages remain 404 and no publisher cross-check was possible; no cost calculation changed. |
| OD-07 | E10 | EUR **35.00** average inspection and EUR **15.00** reinspection are approved as **owner modelling proxies**, dated **2026-11-30**. | Acceptance path B satisfied; E10 becomes `OWNER_DECIDED`; OQ-26 resolved. | Not derived from membership discounts; no official-source retrieval performed. |
| OD-08 | E17 | **5 years** and **15,000 km/year** are approved as the default scenario, dated **2026-11-30**. | OQ-27 recorded as resolved; E17 becomes `OWNER_DECIDED`. | No TCO output, pack default or published artifact changed. |
| OD-09 | E19 | The cut-off is **2026-11-30**; material means changes that affect either accepted result. | OQ-17 scope definition resolved; E19 remains `PENDING_OWNER` pending the actual dated statement. | No forward-looking legal-change research was performed. |
| OD-10 | E04 | VAT non-recovery is **PENDING owner confirmation**. | E04 remains `PENDING_OWNER`; both required acceptance fields still apply. | Neither the official net-base rule nor VAT non-recovery was verified. |

## Status effects summary

| Status | Items | Count |
| --- | --- | --- |
| RETRIEVED_PARTIAL | E01, E02a, E05, E06, E09 | 5 |
| BLOCKED_BY_SCOPE | E02b, E14, E15, E16, E22 | 5 |
| OWNER_DECIDED | E08, E10, E17 | 3 |
| RETRIEVED_AND_ACCEPTABLE | E03 (BEV only), E07 | 2 |
| PENDING_OWNER | E04, E11, E12, E13, E18, E19, E20, E21, E23 | 9 |
| **Total** | 23 evidence requests; E02a/E02b are two research rows under one request | **24** |

- `OWNER_DECIDED` means the owner path is satisfied in documentation; it is **not** a verification claim.
- `PENDING_EVIDENCE` means the owner has fixed the governing standard but the required official wording has not been supplied; it is **not** a verification claim.
- `RETRIEVED_*` and `RETRIEVAL_FAILED` are evidence outcomes, not verification claims; no pack, TCO, catalog or status promotion followed.

## Boundaries reaffirmed

Revision 7 (OD-11 proposed/not granted) was superseded by the executed owner retrieval GO dated 2026-11-30. Retrieval occurred on 2026-11-30 only for the five owner-authorized URLs; no follow-on link, provider, paid or credentialed call occurred. Five artifacts are recorded in `/tmp/opencode/carautopsy-finalization/retrieval-20261130/` with SHA-256 digests in the source map. BMF pages state last update 2026-01-01; licence/terms are not stated in retrieved content and are recorded as unmet. ÖAMTC and ARBÖ returned 404. No EVIDENCE_REQUEST.md file, tax pack, TCO output, guard, catalog record, promotion state, issue, merge, or direct push to `main` was changed. All external URLs in the companion documents remain marked `TO_VERIFY`.
