# CarAutopsy engineering roadmap

**Last reconciled:** 2026-12-03  
**Default branch:** `main` at `0d8021b` (read 2026-12-04 ~02:45 CET). The tables below were reconciled at `22a3c01`; merged since then: #205, #247, #242, #240, #243, #244, #241, #246, #245, #249, #248. [TRACE_EXECUTION]  
**Operating model:** one-person, zero-budget project; owner-led human review with cross-review from designated independent review services. [STATIC_READ]

This is the project engineering roadmap for CarAutopsy, not an operational roadmap for the Hive workstream. GitHub issues remain the source of truth for discussion and acceptance; this document provides dependency order and project-level status. [OWNER_DECISION]

## Current operating state (2026-12-03 reconciliation)

[STATIC_READ] Claim tags:
- `[TRACE_EXECUTION]`: observed by running a command.
- `[STATIC_READ]`: read from committed files.
- `[OWNER_DECISION]`: a ruling by the owner.
- `[OWNER_REPORTED]`: a figure supplied by the owner that is not recomputable from `main`.

- [TRACE_EXECUTION] GitHub state was read with `gh` on 2026-12-03 after the AUTOBAHN Wave 2 merges. `main` is `22a3c01`. The Wave 2 receipt on #212 records hosted Repository Audit and Validate Catalog as successful on that commit. This document claims no CI result of its own.
- [TRACE_EXECUTION] Issues #37 and #114 remain OPEN and **PARKED** by owner decision. No further status, consolidation or decision-package documents will be produced for them until the owner un-parks them. [OWNER_DECISION]
- [TRACE_EXECUTION] The open PRs listed by the 2026-11-30 reconciliation (#178, #183, #185, #186) were merged on 2026-11-30. Their instructions are historical.
- [STATIC_READ] `data-connectors/approved-source-hosts.json` remains empty (`approved_hosts: []`). `VERIFIED_RETRIEVAL_AVAILABLE` remains `False` (`scripts/autonomous_pipeline.py`) and `HIVE_RESEARCH_PAUSED` remains active. [OWNER_DECISION]
- [OWNER_DECISION] Two retrieval cases remain distinct:
  - Statute and evidence retrieval under a per-work-order owner GO is permitted. Examples: the AT tax-pack work orders of 2026-11-30; the DE KraftStG/StVZO retrieval of 2026-12-03, retained in `docs/evidence/de-tax-pack/retained-20261203/`; the EC monitoring guidelines read for #226 G7.
  - Hive/OEM retrieval stays OFF. No paid provider call, research dispatch, source activation or catalog promotion is authorized by this reconciliation.
- [STATIC_READ] TCO figures are withheld. The `apps/web/public/data/autopsies.json` envelope is still engine `0.4.0`, country pack `AT@1.0.0`, generated `2026-11-10T08:52:24.474152+00:00`, while `tco-contract.json` requires engine `0.5.0` and a maximum artifact age of 7 days.

### Binding governance rules (carried over from the retired status documents)

[OWNER_DECISION] These rules were previously stated in `CURRENT_STATE.md` / `NEXT_ACTIONS.md`, which #208 retires. They remain binding wherever they are written.

- [OWNER_DECISION] **Quarantine:** the vehicle queue (`tasks/queue.json`) and the failed-candidate ledger (`tasks/failed.json`) remain quarantined.
  - Do not dispatch, retry (manually or automatically) or promote queued or failed records.
  - Do not treat them as verified data.
- [OWNER_DECISION] **No forced readiness:** do not change the contract, engine data, catalog, country packs, gates or the approved-host manifest to force the published artifact to match `tco-contract.json`.
- [OWNER_DECISION] **Exact-head verification:** before a merge, the responsible lane runs these on the exact candidate SHA, with hosted exact-head checks green:
  - the full Python suite;
  - catalog validation;
  - recursive compilation;
  - the Repository Audit.
  - A result recorded for any other SHA does not carry over.

### Merged since the last reconciliation (2026-11-30 → 2026-12-03)

[TRACE_EXECUTION] All of this work landed on `main`. Most entries are merge commits; #190, #191, #192, #193 and #195 landed as single-parent commits (#190 is reachable through the #188 merge `e322d79`).

| Area | PRs |
|---|---|
| AT tax-pack evidence docs and staging | #183, #185, #186, #187, #178 |
| Runner VM, agent rules, hermetic tests | #195, #199, #191, #198 |
| Fail-closed engine and readiness fixes | #190 (own weight > max mass), #192 (non-finite statutory inputs), #193 (explicit price eligibility) |
| EEA data correctness | #188 (honest mass fields), #213 (A08: approved 114-record mass repair), #214 (A09: duplicate detection) |
| Engine structure | #202 (Austrian statute behind a `CountryAdapter` seam) |
| Austrian motor tax rounding | #205 (round fractional kW, kg and g/km up for motor tax; merged `ddd9c73`) |
| AUTOBAHN offline acquisition lane (#212) | #216 (A13 lifecycle planning), #217 (A11 research intake), #218 (A12 coverage manifest), #215 (A10 streaming EEA ingestion), #225 (D3 coverage extension) |
| AUTOBAHN Wave 1/2 corrections | #227 (#226 G7: EEA fuel type/mode contract, engine capacity, PHEV weighted CO2), #229 (D-02 Tesla M3 battery-unit quarantine), #230 (D-01 Kia EV3 FWD canonical ID and alias) |

### Coverage terms and counts (recomputed on `main` `22a3c01`)

[STATIC_READ] These terms are distinct. A count in one tier is never reported as a count in another.

| Term | Definition | Count on `main` |
|---|---|---:|
| Raw catalog records | JSON files in `catalog/variants/` | **120** (114 EEA imports `eea-*`, 6 hand-curated) |
| Canonical technical configurations | Raw records not marked `deduplication_role: duplicate`. Aliases (for example the Kia EV3 RWD → FWD alias) create no record. | **112** (8 duplicates; all 8 are Nissan Leaf 40 kWh EEA rows) |
| Model families | Distinct make + model among canonical configurations | **11** across 7 makes, recomputed from catalog identities: 8 populated make + model pairs plus 3 make-only records (Fiat 500e, Renault 5 and Tesla Model Y carry only `identity.make`). The committed A05 manifest snapshot (`docs/data-sources/eu-coverage-manifest.json`) still lists Kia as `unknown` (7 populated + 4 unknown buckets). Škoda has 105 of 112 canonical configurations: Octavia 64, Fabia 19, Superb 18, Rapid 4. |
| Submitted research candidates | Research records submitted for review, outside `catalog/` | **Not on `main`.** MOTOR ATLAS draft PRs #234, #236–#238 hold research JSON only. [OWNER_REPORTED] The latest GPT-audited MOTOR ATLAS inventory is 306 submitted records, with 25 more held for ID correction. They are **not** verified catalog additions. |
| Independently verified records | Catalog records with a recorded independent review (`provenance.reviewed_by` set) | **0**. One record carries `provenance.confidence: official` (`kia.ev3.my25.long-range-fwd`), but no independent review is recorded. Gold evidence packages #232 (Kia EV3) and #233 (VW Tiguan) are open. |
| TCO-ready configurations | Records with no findings from `python scripts/validate_tco_readiness.py --json` | **0 of 120**. Typical gaps: no committed EEA record has a statutory mass value (all 114 carry `max_permissible_mass_kg: null`; new mapper output omits the key); curated records lack an evidenced `first_registration_date`. |

- [OWNER_DECISION] The A05 target (#212) is 1,000 selectable configurations and 100 model families, measured as canonical technical configurations and model families, not raw records.

## Austrian tax-pack critical path (two published vehicles)

[OWNER_DECISION] Scope is limited to the two published vehicles `tesla.model-3.highland.rwd-60` and `vw.tiguan.2026.tdi-150`. Ordered sequence:

1. [OWNER_DECISION] Close E01/E02a (NoVAG §6, version valid in 2026), E05/E06 (VersStG §6), E22 (ICE 2028–2029), and E09 (done via KFG §57a, partial).
2. [OWNER_DECISION] Owner verifies the AT pack for that scope only.
3. [OWNER_DECISION] Regenerate `apps/web/public/data/autopsies.json` with engine `0.5.0`.
4. [OWNER_DECISION] Publish only after the owner verification and regeneration are complete. This docs-only PR changes no pack, contract, engine output or gate.

- [STATIC_READ] Pack identity is still `version: "1.2.0-draft"`, `status: draft` in `country-packs/AT/taxes.yaml`.
- [TRACE_EXECUTION] Open PRs adjacent to this path:
  - #203: AT tax-pack reconciliation against statute;
  - #222: § 57a inspection schedule and cost provenance labels (#209);
  - #228: scenario registration date kept separate from model readiness.
  - No merge is inferred.

### Known data defects

- [STATIC_READ] **EEA masses: resolved.**
  - #188 corrected the mapper: `m (kg)` maps to `mass_in_running_order_kg` and `Mt` to `test_mass_kg`. `max_permissible_mass_kg` and `own_weight_kg` stay absent because the source has neither.
  - #213 (A08) applied the owner-approved repair to the committed records. Re-counted on `22a3c01`: all 114 EEA records (`catalog/variants/eea-*`) carry the honest fields, and none carries an inverted legacy pair.
  - The readiness gate still rejects records that lack a statutory weight, by design.
- [STATIC_READ] **Tesla Model 3 battery unit:** quarantined by #229 (`quarantine.status=quarantined`, `battery_unit_defect`). The battery guard (`MIN/MAX_PASSENGER_EV_BATTERY_WH`, usable ≤ gross) is enforced in `scripts/validate_catalog.py`.
- [STATIC_READ] **EEA reporting years after 2020** stay `unverified_year`: no powertrain, no CO2 and no engine facts are derived. Reporting years 2021–2025 have been reviewed (`docs/data-sources/eea-fuel-codes-by-year.md`) but are not enabled.
  - Enabling a year needs a committed EEA sample for it, a year-specific Ft/Fm table (2024+ changes the Petrol-NG bi-fuel code) and an evidenced mapping of `Dr` (date of first registration).
  - In new mapper output the dataset reporting year is kept as `registration.dataset_year_proxy` and is never a first-registration date. The legacy committed catalog predates this rule: all 114 committed EEA records carry `registration.first_registration_date: "2018-01-01"` and none carries `dataset_year_proxy`.

## Open work and dependencies

| Order | Workstream | GitHub issue / PR | Status | Depends on |
|---:|---|---|---|---|
| 1 | Austrian tax-pack verification evidence | `AT@1.2.0-draft`; #203 (#205 merged) | Critical path; TCO withheld | Owner evidence decision [OWNER_DECISION] |
| 2 | Inspection schedule and cost provenance | #222 (#209) | Open, under repair: Claude repair rounds answer successive Codex CHANGES_REQUESTED reviews (first at `8c6f52c`); the €35 inspection-price label (OD-07 owner proxy vs `MARKET_ESTIMATE`) awaits an owner decision. Current head and verdicts: see #222 | Owner GO (Wave 3) |
| 3 | Germany country adapter stack | #223 → #224 → #235 (#211, #226 G6) | Open, stacked, accepted at head; DE pack stays `draft` | #222; then retarget each to `main` |
| 4 | Scenario registration date (D-04) | #228 (contains #223) | Open | #223; retarget to `main` |
| 5 | Gold evidence: evidence register, Kia EV3 M1, VW Tiguan D-03 | #231, #232, #233 (#212) | Open; #232 targets `main` but its branch contains #222 and #228 commits; #233 is stacked on #228 | #228 (and #222) for #232 and #233 |
| 6 | Offline ASTRA/TARGA, ADEME and UK VCA adapters | #219, #220 (#212) | Open | Sequence position below |
| 7 | AUTOBAHN catalog expansion (A05/A06/A07) | #212 | Planning lane: 112 canonical configurations in 11 model families (8 populated + 3 make-only, recomputed from catalog identities) against the A05 target of 1,000 / 100 (see "Coverage terms and counts") | Owner acquisition decisions; no activation |
| 8 | DACH completion decision packs (P2–P4) | #226 | G6/G7 delivered to PR stage; owner acceptance of the readings recorded in the DE evidence register is pending | Owner decision |
| 9 | FIRST DRIVE manual estimator and depreciation | #200, #201 (draft), #204 | Open | AT critical path for any published figure |
| 10 | Governance: retire CURRENT_STATE/NEXT_ACTIONS | #208 (#206) | Open; reconciled onto this roadmap (its safeguards are above) | This PR (#239) |
| 11 | MOTOR ATLAS research batches | #234, #236, #237, #238 (drafts) | Submitted research candidates, UNVERIFIED. [OWNER_REPORTED] 306 submitted, plus 25 held for ID correction. Not catalog records. | Owner review; no promotion |
| 12 | Retrieval/provenance hardening | #37 | PARKED [OWNER_DECISION] | Owner un-park decision |
| 13 | Reuse of proven CivLab automation patterns | #114 | PARKED [OWNER_DECISION] | Owner un-park decision |

### Merge sequence (owner-revised, 2026-12-03)

[OWNER_DECISION] Merge commits only, each after an owner GO and green exact-head acceptance. Stacked PRs are retargeted to `main` once their prerequisites land:

`#215 → #225 → #227 → #229 → #230` (done) `→ #222 → #223 → #228 → #224 → #235 → #231 → #232 → #233 → #219 → #220`

- [TRACE_EXECUTION] A throwaway simulation of the remaining sequence on `main` `bef7d5b` merged without conflicts. That simulation was recorded on #226 and claims no CI result for future merge commits.
- [OWNER_DECISION] Wave 3 (#222 → #223) awaits a separate owner GO.
- [STATIC_READ] The documentation PRs #239 (this roadmap) and #208 (status-document retirement) are independent of the code sequence. Merge #239 before #208; #208 is reconciled on top of #239.

[STATIC_READ] Issues #44 and #45 are closed; their guarantees remain mandatory regression requirements.

## Parked workstreams (frozen documentation state)

- [OWNER_DECISION] #37 (Hive activation) and #114 (engineering controller activation) are parked. Sections M2, M3 and M4 remain historical checklists only; no new status, consolidation or decision-package documents will be produced for them until the owner explicitly un-parks them.
- [STATIC_READ] All technical gates recorded below remain in force; parking does not weaken or activate anything.

## M1 — Owner audit of prompt/schema contract (#47; closed, historical checklist)

- [STATIC_READ] Owner PASS recorded historically at reviewed PR #43 head `492390abec21ea268b22829f1017242d9b930121`. This is not a fresh audit and no activation follows from it.

## M2 — Retrieval, provenance and security acceptance (#37; parked)

- [STATIC_READ] Historical requirements: pinned exact source SHA, owner human security review covering SSRF/DNS pinning, TLS, URL parsing, robots/terms, extraction safety, prompt injection, evidence semantics, candidate validation, auditor ordering and retry/restart invariants; designated independent cross-review; full validation at exact SHA; owner review of every manifest entry.
- [OWNER_DECISION] No new status, consolidation or decision-package documents for this workstream while parked.

## M3 — No-bypass and no-spend regression proof (parked with #37)

- [STATIC_READ] Historical requirements: deny before target fetch on empty/malformed manifest or denied robots; zero provider calls and durable changes on transport/parser failure; zero auditor calls on malformed evidence; equivalent immutable inputs to both auditors; no retry/restart bypass; distinct provider-failure, provenance-rejection and operational-pause outcomes. No new execution is claimed here.

## M4 — Separate activation decision (parked with #37)

- [OWNER_DECISION] No activation decision is requested. Source permissions, automated-access terms and explicit owner authorization remain mandatory before any manifest change or activation.

## Vehicle-data backlog

- [STATIC_READ] `tasks/queue.json` and `tasks/failed.json` contain reserved variants and previously rejected candidates/diagnostics.
- [OWNER_DECISION] Do not dispatch or automatically retry these records while research is paused. Preserve rejected candidates and diagnostics; do not silently overwrite or promote them.
- [STATIC_READ] Schema validity or HTTP 2xx is not verified vehicle data.

## Safety invariants

1. [STATIC_READ] Candidate/model output never controls source hosts, URLs, variant identity or policy approval.
2. [STATIC_READ] Empty or invalid owner policy fails closed.
3. [STATIC_READ] HTTPS transport remains DNS-pinned, redirect-rejecting, bounded and exact-host constrained.
4. [STATIC_READ] Raw source bodies, secrets and untrusted page instructions are not persisted in retry/state records.
5. [STATIC_READ] No candidate reaches either research auditor before deterministic validation succeeds.
6. [STATIC_READ] Two independent research-vendor PASS verdicts remain mandatory for candidate acceptance; designated independent cross-review is a separate activity.
7. [OWNER_DECISION] No live retrieval, paid provider call or research activation without explicit owner authorization.
8. [STATIC_READ] The owner records the final human verdict; AI cross-review remains advisory and traceable.

## Offline vehicle catalog quality milestone (historical)

- [STATIC_READ] `scripts/catalog_quality.py` is an additive quality layer over `validate_catalog.py` with normalization, duplicate/conflict detection, completeness metrics, refresh planning and a machine-readable report. CI integration exists in `.github/workflows/validate-catalog.yml`.
- [TRACE_EXECUTION] Historical measurements: main `4e4398f` — 6 variants, 0 errors, 0 blocking findings, completeness 0.3277; main `245f8fd` — 120 variants, 0 errors, 0 blocking findings, completeness 0.2633. These are tool-quality metrics, not verified vehicle data.

## Change control

- [STATIC_READ] Update this roadmap when an issue changes state, a PR merges, a dependency is discovered or an acceptance criterion changes; record exact SHAs for validation and review claims.
- [OWNER_DECISION] Never mark an audit complete based only on documentation, mocked tests or AI-generated output. No test, CI, approval or activation result is claimed by this reconciliation.
