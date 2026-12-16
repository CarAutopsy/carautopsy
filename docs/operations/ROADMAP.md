# CarAutopsy engineering roadmap

**Last reconciled:** 2026-12-05  
**Default branch:** `main` at `e4447f3` (read 2026-12-05 ~10:10 CET, after #270). The tables below were last fully reconciled at `22a3c01`; merged since then: #205, #247, #242, #240, #243, #244, #241, #246, #245, #249, #248, plus everything in the "merged since" tables for 2026-12-04 and 2026-12-05 below. [TRACE_EXECUTION]  
**Operating model:** one-person, zero-budget project; owner-led human review with cross-review from designated independent review services. [STATIC_READ]

This is the project engineering roadmap for CarAutopsy, not an operational roadmap for the Hive workstream. GitHub issues remain the source of truth for discussion and acceptance; this document provides dependency order and project-level status. [OWNER_DECISION]

## Current operating state (2026-12-03 reconciliation; status rows updated 2026-12-05)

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

### Merged on 2026-12-04

[TRACE_EXECUTION] Source: `gh pr list --state merged`, read 2026-12-05. Listed by PR number.

| PR | Title | Merge SHA |
|---|---|---|
| #201 | FIRST DRIVE manual ownership-cost estimator | `7547608` |
| #203 | Reconcile AT tax pack (NoVA, motor tax, §57a) against statute | `abf1bf2` |
| #204 | Depreciation v1 with user resale or labelled default curve | `31c44f3` |
| #208 | Retire CURRENT_STATE/NEXT_ACTIONS and document the lean review loop (D4, #206) | `7195330` |
| #219 | Offline ASTRA IVZ/TARGA adapter and EEA enrichment bridge (#212) | `c630417` |
| #220 | Offline ADEME, UK VCA and multi-source cross-check engine (#212) | `6f67d42` |
| #222 | § 57a inspection schedule and cost provenance labels (#209) | `f865563` |
| #223 | Germany country adapter with retained KraftStG/StVZO evidence | `88326d8` |
| #224 | Sourced German fuel, electricity and HU market estimates (stacked on #223) | `8b7cae8` |
| #228 | Separate model readiness from scenario registration date (#212 D-04) | `5303b04` |
| #231 | Autobahn Gold II evidence register and remaining dossiers (#212 M2) | `ed6852a` |
| #232 | Milestone 1 verified Kia EV3 Air Long Range FWD AT TCO | `29a0e0c` |
| #234 | MOTOR-ATLAS-MISTRAL-B001 | `aaaf8ca` |
| #235 | Tax DE hybrids by their combustion engine (#226 G6 part 1, stacked on #224) | `8109c96` |
| #236 | MOTOR-ATLAS-MISTRAL-B002 | `05203e0` |
| #237 | MOTOR-ATLAS-MISTRAL-B003 | `c27664e` |
| #238 | MOTOR-ATLAS-MISTRAL-B004 | `bc5f2c3` |
| #239 | Roadmap reconciliation with main at `22a3c01` (2026-12-03) | `894b43c` |
| #240 | Offline ADEME Car Labelling adapter (A22) | `cd35a1c` |
| #241 | Staged European coverage scaling plan (A25) | `78ff6fe` |
| #242 | Offline RDW Socrata adapter (A21) | `bb47f5f` |
| #243 | Reproducible GOLD source hunt evidence handover (A24) | `233ef27` |
| #244 | Cross-source vehicle reconciliation engine (A23) | `5ebe541` |
| #245 | Offline Qwen & Mistral MOTOR ATLAS normalizer (A26) | `6b649bc` |
| #246 | Dataset source permission manifest (A28) | `604727e` |
| #248 | End-to-end offline DATA BRIDGE pipeline rehearsal (A30) | `0d8021b` |
| #249 | GOLD per-vehicle per-market readiness matrix (A29) | `007d494` |
| #250 | MOTOR-ATLAS-MISTRAL-B005 | `b208dab` |
| #251 | MOTOR-ATLAS-MISTRAL-B006 | `9a89da7` |
| #256 | MOTOR-ATLAS-MISTRAL-B011 | `af2b86f` |
| #257 | MOTOR-ATLAS-MISTRAL-B012 | `818a123` |
| #260 | MOTOR-ATLAS-MISTRAL-B015: Mercedes-Benz AT research dataset | `fc0ada3` |
| #261 | § 57a inspection price as an unverified research range; drop dead ÖAMTC/ARBÖ sources | `c56231d` |
| #263 | Retain NoVAG § 3 and § 5 for the BEV/FCEV exemption and price base (CA-ATTAX-F) | `caa2b0f` |
| #264 | Owner-decision amendment: §57a condition accepts the tagged research range | `32bffea` |
| #265 | D-03 VW Tiguan 4Me 2.0 TDI 110 kW DSG AT/DE evidence | `b40690b` |

### Merged on 2026-12-05

[TRACE_EXECUTION] Source: `gh pr list --state merged`, read 2026-12-05 ~10:10 CET (merge dates in UTC). Listed by PR number.

| PR | Title | Merge SHA |
|---|---|---|
| #252 | MOTOR-ATLAS-MISTRAL-B007 | `266c84f` |
| #253 | MOTOR-ATLAS-MISTRAL-B008 | `dae73d8` |
| #254 | MOTOR-ATLAS-MISTRAL-B009 | `6dbca5a` |
| #255 | MOTOR-ATLAS-MISTRAL-B010 | `dd9be30` |
| #259 | MOTOR-ATLAS-MISTRAL-B014 — BMW Austria research dataset (44 records, UNVERIFIED/RESEARCH_ONLY) | `4104d82` |
| #266 | FIRST100: deterministic 90-family consolidation ledger (research-only, nexus #173) | `fac1293` |
| #268 | FIRST100: ledger delta 20261205 - nexus #176-#194 + intake digestion register (research-only) | `1f8cfdb` |
| #270 | docs: record 2026-12-04 owner decision on EUR 15 reinspection (UNSOURCED_DEFAULT, AT+DE) | `e4447f3` |

### Coverage terms and counts (recomputed on `main` `22a3c01`)

[STATIC_READ] These terms are distinct. A count in one tier is never reported as a count in another.

| Term | Definition | Count on `main` |
|---|---|---:|
| Raw catalog records | JSON files in `catalog/variants/` | **120** (114 EEA imports `eea-*`, 6 hand-curated) |
| Canonical technical configurations | Raw records not marked `deduplication_role: duplicate`. Aliases (for example the Kia EV3 RWD → FWD alias) create no record. | **112** (8 duplicates; all 8 are Nissan Leaf 40 kWh EEA rows) |
| Model families | Distinct make + model among canonical configurations | **11** across 7 makes, recomputed from catalog identities: 8 populated make + model pairs plus 3 make-only records (Fiat 500e, Renault 5 and Tesla Model Y carry only `identity.make`). The committed A05 manifest snapshot (`docs/data-sources/eu-coverage-manifest.json`) still lists Kia as `unknown` (7 populated + 4 unknown buckets). Škoda has 105 of 112 canonical configurations: Octavia 64, Fabia 19, Superb 18, Rapid 4. |
| Submitted research candidates | Research records submitted for review, outside `catalog/` | **Now on `main` as research datasets, still UNVERIFIED.** Status update 2026-12-05: the MOTOR ATLAS PRs (#234, #236–#238, #250, #251, #256, #257, #260 on 2026-12-04; #252–#255, #259 on 2026-12-05) merged, so their research JSON is committed — under `data/research/`, not `catalog/`, and none of it is a verified catalog addition. [OWNER_REPORTED] The latest GPT-audited MOTOR ATLAS inventory is 306 submitted records, with 25 more held for ID correction. |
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
- [TRACE_EXECUTION] PRs formerly listed as open adjacent to this path — #203 (statute reconciliation), #222 (#209 labels) and #228 (scenario registration date) — all merged on 2026-12-04 (`abf1bf2`, `f865563`, `5303b04`). No merge is inferred for anything else.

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
| 1 | Austrian tax-pack verification evidence | `AT@1.2.0-draft`; #203 merged 2026-12-04 (`abf1bf2`) | Critical path; TCO withheld | Owner evidence decision [OWNER_DECISION] |
| 2 | Inspection schedule and cost provenance | #222 (#209) merged 2026-12-04 (`f865563`); follow-up tracked on issue #209 | Closed as PR; issue #209 remains open for the owner's acceptance sign-off (issue state read with `gh issue view`, 2026-12-05) | — |
| 3 | Germany country adapter stack | #223 → #224 → #235 (#211, #226 G6) all merged 2026-12-04 (`88326d8`, `8b7cae8`, `8109c96`) | Merged; DE pack stays `draft` | — |
| 4 | Scenario registration date (D-04) | #228 (contains #223) merged 2026-12-04 (`5303b04`) | Merged | — |
| 5 | Gold evidence: evidence register, Kia EV3 M1, VW Tiguan D-03 | #231 (`ed6852a`), #232 (`29a0e0c`), #265 (`b40690b`) merged 2026-12-04; #233 closed unmerged | #231/#232/#265 merged; #233 closed without merge | — |
| 6 | Offline ASTRA/TARGA, ADEME and UK VCA adapters | #219 (`c630417`), #220 (`6f67d42`) merged 2026-12-04 | Merged | — |
| 7 | AUTOBAHN catalog expansion (A05/A06/A07) | #212 | Planning lane: 112 canonical configurations in 11 model families (8 populated + 3 make-only, recomputed from catalog identities) against the A05 target of 1,000 / 100 (see "Coverage terms and counts") | Owner acquisition decisions; no activation |
| 8 | DACH completion decision packs (P2–P4) | #226 | Issue still open; G6 part 1 (#235, `8109c96`, 2026-12-04) and G7 (#227, `50651c9`, 2026-12-03) merged; owner acceptance of the readings recorded in the DE evidence register is pending | Owner decision |
| 9 | FIRST DRIVE manual estimator and depreciation | #200 (issue, open), #201 (`7547608`), #204 (`31c44f3`) merged 2026-12-04 | #201/#204 merged; #200 issue open | AT critical path for any published figure |
| 10 | Governance: retire CURRENT_STATE/NEXT_ACTIONS | #208 (#206) merged 2026-12-04 (`7195330`) | Merged | — |
| 11 | MOTOR ATLAS research batches | #234, #236–#238, #250, #251, #256, #257, #260 merged 2026-12-04; #252–#255, #259 merged 2026-12-05; #266 and #268 (FIRST100 ledger and delta) merged 2026-12-05 | Research datasets merged to `main`, UNVERIFIED/RESEARCH_ONLY — not catalog records. [OWNER_REPORTED] 306 submitted, plus 25 held for ID correction | Owner review; no promotion |
| 12 | Retrieval/provenance hardening | #37 | PARKED [OWNER_DECISION] | Owner un-park decision |
| 13 | Reuse of proven CivLab automation patterns | #114 | PARKED [OWNER_DECISION] | Owner un-park decision |

### Merge sequence (owner-revised, 2026-12-03)

[OWNER_DECISION] Merge commits only, each after an owner GO and green exact-head acceptance. Stacked PRs are retargeted to `main` once their prerequisites land:

`#215 → #225 → #227 → #229 → #230` (done) `→ #222 → #223 → #228 → #224 → #235 → #231 → #232 → #233 → #219 → #220`

- [TRACE_EXECUTION] A throwaway simulation of the remaining sequence on `main` `bef7d5b` merged without conflicts. That simulation was recorded on #226 and claims no CI result for future merge commits.
- [OWNER_DECISION] Wave 3 (#222 → #223) awaits a separate owner GO.
- [TRACE_EXECUTION] Status update 2026-12-05: every PR in the sequence through #220 is merged (Wave 3 #222 `f865563` and #223 `88326d8` merged 2026-12-04), except #233, which was closed unmerged and was superseded by #265 (D-03 VW Tiguan evidence, `b40690b`).
- [TRACE_EXECUTION] The documentation PR #239 merged 2026-12-04T02:18Z (`894b43c`); #208 merged the same day at 13:30Z (`7195330`), after #239 (merge timestamps from `gh pr view`).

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

## Global expansion (#387, owner request 2026-12-14)

[OWNER_DECISION] Take CarAutopsy beyond AT/DE: first the rest of Europe, then the USA, Canada and the Philippines, with location-aware features. Plan and design: `docs/expansion/GLOBAL_EXPANSION_PLAN.md`; reviewer checklist: `docs/expansion/AGENT_AUDIT_CHECKLIST.md`. Phases P0–P7. Every new market lands as `draft`, and the live AT/DE output must not change.
