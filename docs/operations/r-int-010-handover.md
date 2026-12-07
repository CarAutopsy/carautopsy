# R-INT-010 Handover — Cross-Artifact End-to-End Consistency & Owner Decision Packet

Work order: **R-INT-010** (Wave 1 + Wave 2 + Wave 3), branch `feat/r10-cline-handover-e2e`.
Status: all artifacts verified locally on the owner runner workstation; **nothing pushed, nothing merged**.
This document summarizes the verified R-INT-010 architecture and gives the owner exact commands to
inspect, preview, and (only if the owner decides) publish/merge. Every number below was read back
from the artifacts on this branch (see "Verification" at the bottom).

## 1. Exact data-pipeline flow

```
scripts/consolidate_vehicle_inventory.py
        |  reads NEXUS observations + MOTOR ATLAS batches + research packets;
        |  writes data/inventory/consolidated_vehicle_inventory.json
        |  (1240 configurations, 29 FIRST100 family gaps) and the SQLite
        |  ledger data/inventory/carautopsy.db
        v
scripts/first100_alias_reconciler.py            (R-INT-010 Wave 1)
        |  deterministically reconciles the 12 OC-ALIAS-RECON FIRST100 families
        |  against verified existing config slugs; never fabricates configurations;
        |  writes data/inventory/first100_alias_reconciliation_report.{json,md}
        v
scripts/build_r_int_009_artifacts.py
        |  writes data/inventory/tco_readiness_matrix.{json,md},
        |  data/inventory/ev_tco_scenarios_10.{json,md},
        |  data/inventory/first100_missing_41_assignments.{json,md},
        |  data/inventory/rosetta_r_int_009_report.json
        v
scripts/build_r_int_010_tco_suite.py            (R-INT-010 Wave 2)
        |  reads inventory + readiness matrix (zero fabrication) and computes
        |  every scenario live via scripts/tco_engine.calculate_tco(...,
        |  allow_draft=True, scenario_registration_date="2026-01-15");
        |  writes data/inventory/ev_tco_scenarios_expanded.{json,md} and
        |  data/inventory/tco_near_ready_queue.{json,md}
        v
scripts/rosetta_exact_lookup.py
        |  read-only, fail-closed exact national-code lookup over carautopsy.db
        |  (AT_NATCODE, DE_HSN_TSN, DE_KBA_HHN_PARTIAL via "TSN:", CH_TG incl.
        |  AX*, EU_TYPE_APPROVAL_TVV); Python counterpart of the web lookup
        v
apps/web/                                       (R-INT-010 Wave 1 UI)
   ledger-data.mjs / ledger-preview.mjs   - consolidated catalogue, TCO tiers,
                                            exact-code search, TCO panel
   tco-compare.mjs                        - interactive side-by-side EV TCO
                                            comparator (mileage toggle, URL-hash state)
```

Each stage consumes only the previous stage's outputs; no stage fabricates values, and every
artifact carries `generated_at` / `schema_version` plus per-row provenance.

## 2. What changed in R-INT-010

### 2.1 XPENG B003 intake (`c9a0615`, NEXUS #302 lane) + MG Europe B001 lane (`a9d9208`)

- **DRAGON-XPENG-EUROPE-B003** - branch `research/dragon-xpeng-europe-b003`, commit `c9a0615`
  ("final coverage + B002 provenance repair"; NEXUS #302 intake lane, building on NEXUS #301 B002):
  - 12-source manifest (`b003-source-manifest.json`, sha256-pinned `g6-no-2024-01`), 0 future-dated retrievals.
  - B002 correction addendum: 13 target-scoped corrections flattened (X9 Long Range NCM/110 kW/106.7 kWh/542 km
    in both editions; G6 LR rated 110 kW & 440 Nm; G6 AWD DC 451 kW; G9 DC/AC mapping; L03 confirmed),
    RDX-C05 retraction preserved, original #301 submission untouched.
  - G9L: 3 Ultra variants (DE 74.600 / 79.600 / 85.600 EUR incl. 19% VAT; AT from 75.600 incl. 20%;
    110-kWh-NCM; 270/430 kW; 591/553 km; 540 kW DC), provisional-WLTP notice preserved verbatim.
  - 5 duplicate collisions (RDX-D01..D05) + 4 document anomalies preserved; 9 gaps preserved with reasons.
- **DRAGON-MG-EUROPE-B001** - branch `research/dragon-mg-europe-b001`, commit `a9d9208`
  ("MG/SAIC lane kickoff, non-overlapping"): 7 sha256-pinned official documents from media.mgmotor.eu,
  6 observations (MG4 Urban x3 full tech tables, MGS5 EV partial, MG HS PHEV, MG IM5 DE prices) targeting
  exactly the 8 under-covered MG ledger configs; nulls stay null. Cross-brand finding: MG4 Urban WLTP
  arithmetic shows the same ~1.20x consumption-vs-capacity pattern as XPENG (independent corroboration
  of the wall-to-wall hypothesis).
- Both packets are digested verbatim (no inferred values, missing values stay null with reasons) in
  `data/inventory/rosetta_r_int_010_digest.json` (`scope: PUBLIC_ONLY`, `scope_scan_clean: true`,
  all expected-value checks `all_ok`), audited in `data/inventory/rosetta_r_int_010_audit.md`.

### 2.2 12/12 `OC-ALIAS-RECON` alias reconciliation (41 -> 29 remaining gaps; 123/152 FIRST100 families populated)

- `first100_missing_41_assignments.json`: 41 missing FIRST100 families split non-overlapping across
  Cline 10 / DeepSeek 10 / Gemini 9 / OpenCode 12 (`non_overlapping_verified: true`).
- OpenCode's 12 families (BYD Seal U / Seal U DM-i, BYD Shark, Ford Puma, Ford Tourneo Courier /
  E-Tourneo Courier, JAECOO 8, MG HS, MG ZS, MG4 EV, MGS5 EV, OMODA 5, OMODA 7, OMODA 9) are
  **12/12 `RESOLVED_VIA_ALIAS`** against 18 real configurations - no family left unpopulated.
- Open gaps: **41 -> 29** remaining (`remaining_open_gaps: 29`, == the 29 `family_gaps` rows in the
  consolidated inventory and SQLite). FIRST100 coverage: **123/152 families populated**
  (`first100_families_total: 152`, `first100_families_with_configs: 123`, `first100_families_without_configs: 29`).
- The reconciler is deterministic and safe to re-run: `canonical_family_for_config()` maps by
  verified `make_slug` + `config_id` prefixes only.


### 2.3 20 expanded AT/DE EV TCO scenarios across 15 make+model families (Wave 2)

- `ev_tco_scenarios_expanded.json`: 20 distinct (config_id, market) European-commercial BEV pairs -
  **8 AT + 12 DE** across **15 distinct make+model families** - every scenario computed live through
  `tco_engine.calculate_tco` (engine 0.5.0, `allow_draft=True`, `scenario_registration_date=2026-01-15`).
- `total_5y_eur` = "5y Operating + Tax (list price excluded; depreciation not modeled in engine v0.5.0)";
  NOVA is 0.0 for BEVs and DE motor tax is 0.0 (electric tax exempt), AT motor tax > 0.
- Selection is strictly derived from `tco_readiness_matrix.json` ready tiers (`TCO_READY_AT` /
  `TCO_READY_DE` / `TCO_READY_AT_AND_DE`), AT pairs first, then editorial brand popularity.
- The fixed baseline suite `ev_tco_scenarios_10.json` (10 scenarios: 8 AT + 2 DE) is unchanged.

### 2.4 212-entry near-ready research queue (59 one-field-away)

- `tco_near_ready_queue.json`: **212 entries** (AT 68 / DE 144) of European-commercial BEV
  (config_id, market) pairs that are only 1 or 2 missing statutory fields away from TCO readiness.
- **59 entries are 1-field-away (P1)**, 153 are 2-field-away (P2). Blocking fields come from the fixed
  six-field statutory catalog (`at_eur_price`, `de_eur_price`, `consumption_kwh_100km`,
  `electric_continuous_power_kw`, `at_own_weight_kg`, `gross_vehicle_weight_kg`) with a concrete
  research action per field.
- Ordered deterministically: fewest missing fields first, then AT before DE, then editorial brand popularity.

### 2.5 Interactive side-by-side EV TCO comparator (apps/web)

- `apps/web/tco-compare.mjs` (+ integration in the ledger preview): interactive side-by-side comparison
  of the EV TCO scenarios with a mileage toggle and URL-hash state so a comparison survives reload/share.
- `apps/web/ledger-data.mjs` / `ledger-preview.mjs` keep serving the consolidated catalogue, TCO tiers,
  and the fail-closed exact national-code search (`lookupExactNationalCode`), which
  `scripts/rosetta_exact_lookup.py` mirrors 1:1 in Python.

### 2.6 `OWNER_INTERNAL` vs `PUBLIC_ONLY` isolation guarantees

- **Owner-internal workspace** (`consolidated_vehicle_inventory.json` `nexus_scope: OWNER_INTERNAL_ALL_SCOPES`,
  `scope: RESEARCH_CONSOLIDATED_OWNER_INTERNAL`, LOCAL ONLY - NEVER PUSH): full SQLite ledger
  (208,474 identifier_observations incl. LOCAL_ONLY #294-#296, bulk #314/#315/#316, EUROTAX_RESTRICTED),
  42,265 configuration links, 5,166 JSON-exported observations.
- **Sanitized PUBLIC_ONLY workspace** (branch `feat/website-inventory-tco-integration`, branched from
  `origin/audit/rosetta-public-only` at `842d942`): 1,105 configurations, **zero** LOCAL_ONLY / bulk /
  EUROTAX_RESTRICTED rows, no `DE_KBA_HHN_PARTIAL` / `CH_TG` identifier systems, JSON
  `identifier_observations` empty, and every exported row inside the public-rights allowlist
  (`CC BY 4.0`, `CC BY 4.0 (EEA type-approval microdata)`, `CC0 1.0`, `DL_DE_BY_2_0`).
- Fail-closed gates hold in both workspaces: non-allowlisted observations are hidden when
  `owner_internal=False` (e.g. `1JC201` resolves cleanly internally as `FAMILY_CANDIDATE` to
  `jaecoo.8-plug-in-hybrid-shs-awd.standard.phev` and is hidden publicly); `EXACT_CONFIGURATION`
  links stay at 0 until independent peer verification; `EUROTAX_RESTRICTED` rows are never
  `public_export_allowed`.
- Scenario visibility is derived from source kinds (`INTERNAL` vs `PUBLIC_ONLY`, 5/15 in the
  owner-internal expanded suite), never hand-assigned; `rosetta_r_int_010_digest.json` itself is
  `scope: PUBLIC_ONLY` with a clean scope scan (no restricted-scope strings).
- `tests/test_r_int_010_end_to_end.py` (this wave) replays the full cross-artifact referential-integrity
  suite against BOTH workspaces - the owner-internal working tree and a temp-dir materialization of the
  sanitized PUBLIC_ONLY branch (with the Wave 1/2 artifacts rebuilt by the real pipeline builders) -
  with zero hardcoded internal-only counts.

## 3. Owner command packet (exact commands - nothing is executed automatically)

All commands are run from the repository root of the worktree
(`C:\Users\Architekt\Documents\GitHub\Projects\_wt_r10\cline-w3`). The agent did **not** push, merge,
or publish anything; every state-changing command below is owner-executed.

### 3.1 Inspect the verified artifacts

```powershell
# Head + branch (expect c222f62 on feat/r10-cline-handover-e2e)
git log --oneline -12
git status

# Artifact inventory (owner-internal workspace)
Get-ChildItem data\inventory\*.json, data\inventory\*.md, data\inventory\carautopsy.db

# Top-level numbers of the R-INT-010 suite
python -c "import json; d=json.load(open(r'data/inventory/tco_readiness_matrix.json', encoding='utf-8')); print(d['total_configurations'], d['counts_by_segment'], d['counts_by_tier'])"
python -c "import json; d=json.load(open(r'data/inventory/ev_tco_scenarios_expanded.json', encoding='utf-8')); print(d['scenarios_count'], d['markets'], d['visibility_counts'], d['distinct_make_model_families'])"
python -c "import json; d=json.load(open(r'data/inventory/tco_near_ready_queue.json', encoding='utf-8')); print(d['counts'])"
python -c "import json; d=json.load(open(r'data/inventory/first100_alias_reconciliation_report.json', encoding='utf-8')); print(d['resolved_families_count'], d['remaining_family_gaps_count'], len(d['config_to_canonical_family']))"
python -c "import json; d=json.load(open(r'data/inventory/rosetta_r_int_010_digest.json', encoding='utf-8')); print(d['scope'], d['verification'])"

# Human-readable summaries
Get-Content data\inventory\ev_tco_scenarios_expanded.md -TotalCount 12
Get-Content data\inventory\tco_near_ready_queue.md -TotalCount 12
Get-Content data\inventory\first100_alias_reconciliation_report.md -TotalCount 20
```

### 3.2 Run the R-INT-010 test suites

```powershell
# Wave 3 cross-artifact end-to-end consistency (OWNER_INTERNAL + PUBLIC_ONLY replay)
python -m unittest tests.test_r_int_010_end_to_end -v

# Whole R-INT-010 wave set (Waves 1-2 + exact lookup + consolidated inventory)
python -m unittest tests.test_r_int_010_alias_reconciliation tests.test_r_int_010_tco_suite tests.test_r_int_010_xpeng_b003_mg_b001 tests.test_rosetta_exact_lookup tests.test_consolidated_inventory -v
```

### 3.3 Preview the catalogue + comparator locally

```powershell
Set-Location apps\web
npm install
npm start          # node ledger-preview.mjs - local preview server
Set-Location ..\..
```

### 3.4 Deterministic exact-code lookup (read-only)

```powershell
python scripts\rosetta_exact_lookup.py --code 1JC201 --owner-internal   # owner-internal view
python scripts\rosetta_exact_lookup.py --code AXK103                    # fail-closed public view
```

### 3.5 Review / publish / merge (owner-only, step by step)

```powershell
# Review the Wave 3 delta of this branch against main
git log --oneline main..feat/r10-cline-handover-e2e
git diff main...feat/r10-cline-handover-e2e --stat
git diff main...feat/r10-cline-handover-e2e -- docs/operations/r-int-010-handover.md tests/test_r_int_010_end_to_end.py

# Publish the branch (owner executes; the agent never pushes)
git push -u origin feat/r10-cline-handover-e2e
gh pr create --base main --head feat/r10-cline-handover-e2e --fill

# Merge only after the consolidated independent review of the exact head (owner decision; never automatic)
gh pr checks <PR-number>
gh pr merge <PR-number> --squash     # or --merge / --rebase, per owner preference

# XPENG B003 / MG B001 research lanes (already committed locally; publish only if the owner accepts)
git push -u origin research/dragon-xpeng-europe-b003
git push -u origin research/dragon-mg-europe-b001
```

Reminders (from `AGENTS.md`): CI/audits run on the owner's self-hosted runner VM; ask for one
consolidated independent review per exact head; the author never approves their own PR; a queued job
on the runner is normal and not a finding.

## 4. Verification (this wave)

- `python -m unittest tests.test_r_int_010_end_to_end -v` - passes in the owner-internal working tree
  and replays against the sanitized PUBLIC_ONLY workspace.
- Referential integrity verified across artifacts: every `config_id` referenced by
  `tco_readiness_matrix.json` (1240), `ev_tco_scenarios_10.json` (10), `ev_tco_scenarios_expanded.json`
  (20) and `tco_near_ready_queue.json` (212) exists in `consolidated_vehicle_inventory.json` (1240
  configurations) AND in the SQLite `configurations` table; matrix totals and segment/tier sums close
  exactly; every scenario maps to a ready tier and `European commercial` segment; all 18
  `config_to_canonical_family` pointers resolve to real configurations.
- Lookup consistency verified for non-restricted samples per identifier system (AT `267620`,
  DE `0603/CKV`-family, CH `1JC201`/`1TD801`/`AXK103`, EU TVV `e9*2007/46*6537*00`): SQLite and JSON
  agree, matched `config_id`s all exist in both stores, and non-allowlisted observations stay hidden
  when `owner_internal=False`.

