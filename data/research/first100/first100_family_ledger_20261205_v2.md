# FIRST100 family ledger - delta consolidation #195-#206 (2026-12-05, v2)

Supersedes by pointer `first100_family_ledger_20261205.json` (JSON SHA-256 over LF bytes `de6d9d4a1a260cedd66f5420684cf0d788a2c606aee7a74e775784969842a8c4`); the old files are retained unchanged. This ledger is named `_v2` because the plain `20261205` name is already taken by the ledger merged earlier the same day via PR #268; the generation date 2026-12-05 is kept truthful. Digests nexus intake #195-#206 (10 PUBLIC_ONLY payloads digest-verified, #201 S020 held LOCAL_ONLY, #202 is the Z09 staging pull request and not an intake submission). Research-only; no catalog write; no activation.

This ledger JSON SHA-256 over LF bytes: `9b4357f78b745038eb6ad9067b8e0043475541acae2bca5d26c168e11b53af10`

All 10 PUBLIC_ONLY payloads were fetched at their pinned commits and SHA-256 verified. Plain bytes mismatch for all 10 (the inbox files wrap the payload in a 4-backtick fence plus header); the repo rule was applied: inline payload from the fence line to the end of the file minus the final byte - all 10 match. #201 (S020, LOCAL_ONLY) was NOT read: it is recorded by nexus locator + SHA-256 only, per the privacy rule.

## Headline counts

| Metric | Value |
|---|---|
| roster_size | 100 |
| roster_positions_with_published_rank | 22 |
| roster_positions_rank_unknown | 78 |
| distinct_families_observed | 152 |
| families_researched | 144 |
| families_unattempted | 8 |
| families_verified | 0 |
| families_tco_ready | 0 |
| ranked_families_researched | 22 |
| unranked_families_researched | 122 |
| families_touching_local_only_sources | 9 |
| families_with_europe_fy2025_sales_rank_s017 | 12 |
| non_roster_n1_observations (Maxus N1, registered separately) | 7 |

## Supersede pointer (informational only)

The `supersedes` block in the v2 JSON is informational provenance. No code, index or registry in this repository reads it, and nothing resolves "the current ledger" automatically. Resolution rule for human and tool readers: among `first100_family_ledger_20261205*.json`, the file with the highest `_vN` suffix is the current one (no suffix = v1); earlier files are retained unchanged for audit.

## Hash verification

`tests/test_first100_ledger_hashes.py` recomputes the SHA-256 over LF-normalized bytes and asserts the declared values: the superseded v1 ledger JSON (`de6d9d4a...`, declared in the v2 JSON `supersedes` block and above), this v2 ledger JSON (`9b4357f7...`, declared above; it was `7728b8db...` before the review fix added the `family_source_recount` blocks), and `trial_input_candidates_20261205.json` (LF SHA-256 `c66102f11a038e3ea3967043ea2371ac95cebdc8e5bc52f94c145a6af828ab4c`; the earlier `ac612ca4...` in the PR body predates the review fixes). Nexus `payload_sha256` values are NOT re-verified by that test: the nexus payloads are not in this repository; they were verified at digest time only.

## Count scopes

The counts in this ledger measure different things:

| Count | Scope | Where |
|---|---|---|
| 159 | entries in `digestion_register` (every nexus issue registered so far, intake or not) | JSON `digestion_register` |
| 152 | value stated in `digestion_summary.intake_issues`; the register itself classes 151 entries as `intake submission`, and the data does not break the 152 down further | JSON `digestion_summary.intake_issues` |
| 150 | register entries with `payload_verified: true` (payload SHA-256 checked at digest time); the other 9 are `null` (work orders/epics/meta #3, #14, #39, #53, #158, #173; report-only #161; LOCAL_ONLY held #201; staging PR #202) | JSON `digestion_register` |
| 50 | register entries with `digested: true` (payload content folded into families) | JSON `digestion_summary.digested` |
| 42 | issues listed in `evidence_policy.intake_payload_provenance.issue_enumeration_exact` (the 32 from v1 plus the 10 of this delta) | JSON `digest_verified_intake_payload_count` |
| 173 | 130 + 19 + 24 in `evidence_policy.source_provenance_classes`; these per-class source-entry counts are carried over from v1 and were NOT recomputed for v2 | JSON `source_provenance_classes` |

Recomputed from the committed v2 `families` array (asserted by the same test): 351 family source entries (297 with nexus locator + payload SHA-256, 35 staged nexus PR entries, 19 CarAutopsy-main entries), covering 50 distinct (nexus_issue, payload_sha256) pairs. The 42-issue enumeration omits #176, #177, #179, #182, #189, #190, #191 and #193, which do appear in family sources; and the 173 class total does not match 351. Both stated values are therefore stale or narrower than the family data. The JSON keeps them as originally stated and records the recount in-file under `evidence_policy.intake_payload_provenance.family_source_recount` and `evidence_policy.source_provenance_classes.family_source_recount` (same `correction` pattern as the earlier 33->42 fix); use the recount.

Verified = 0 and TCO-ready = 0 remain (fail-closed; unchanged reasons; the #195-#206 payloads carry evidence grade UNVERIFIED and their trial fixtures are explicitly NOT_EXECUTED).

## DIGESTED / NOT-DIGESTED per issue (#195-#206)

| Issue | Title | Class | Scope | Payload verified | Digested | Reason |
|---|---|---|---|---|---|---|
| #195 | Deliverable 1: G12-AFFORDABLE-BEV.md | intake submission | PUBLIC_ONLY | yes (fence rule) | DIGESTED | G12 affordable BEV: 8 new families + enrichments to BYD/MG/Chery/OMODA/JAECOO/XPENG |
| #196 | OPERATION MAINSTREAM - QWEN S018 | intake submission | PUBLIC_ONLY | yes (fence rule) | DIGESTED | S018: BMW X1/iX1 11 configs, Audi Q3 5, Audi Q5 4 (enrichments) |
| #197 | Deliverable 1: G13-LEAPMOTOR-SMART.md | intake submission | PUBLIC_ONLY | yes (fence rule) | DIGESTED | G13: 21 new families + corrections G13-COR-01..08 on G12 + 7 N1 Maxus rows (non-roster) |
| #198 | OPERATION MAINSTREAM - QWEN S019 | intake submission | PUBLIC_ONLY | yes (fence rule) | DIGESTED | S019: Peugeot 2008 historical rows + BMW 3 Series 2 candidates (new family); stray trailing brace parsed via raw_decode |
| #199 | Mission A - Independent Verification of BMW Austria Research | intake submission | PUBLIC_ONLY | yes (fence rule) | DIGESTED | G14: 20 verification verdicts; verification only, no new vehicles |
| #200 | Deliverable 1: G15-BMW-RESOLUTION.md | intake submission | PUBLIC_ONLY | yes (fence rule) | DIGESTED | G15: 14 grouped verdicts + 5 partial pilot dossiers; provider owner-corrected qwen->gemini |
| #201 | OPERATION MAINSTREAM - QWEN S020 | intake submission | LOCAL_ONLY | no - held (payload not read per privacy rule) | NOT-DIGESTED | recorded by locator + SHA-256 only; content reserved to authorized local lanes |
| #202 | FIRST100: stage Z09 Austrian ownership-cost evidence (pull request, not an intake issue) | staging pull request | n/a | no - not an intake payload | NOT-DIGESTED | Z09 staging PR, not an intake submission; not eligible |
| #203 | OPERATION FIRST DRIVE - QWEN S021 | intake submission | PUBLIC_ONLY | yes (fence rule) | DIGESTED | S021: TCO benchmark reproduction + 62 fixtures + 18 guards, NOT_EXECUTED; P0 arithmetic corrected by #206 |
| #204 | Deliverable 1: G16-ORIGINAL-BENCHMARKS.md | intake submission | PUBLIC_ONLY | yes (fence rule) | DIGESTED | G16: OeAMTC benchmarks (4), statutes, 10 vehicle identity records, 10 conditional dossiers |
| #205 | Deliverable 1: G17-GOLF-TERMINAL-BENCHMARK.md | intake submission | PUBLIC_ONLY | yes (fence rule) | DIGESTED | G17: Golf terminal benchmark (PARTIAL, source blocked), Model Y evidence set, Elroq/EV3 resolutions, 5 scenarios |
| #206 | OPERATION FIRST DRIVE - QWEN S022 | intake submission | PUBLIC_ONLY | yes (fence rule) | DIGESTED | S022: repairs of S021 arithmetic, 32 adversarial fixtures NOT_EXECUTED |

## Delta notes

- New families (30): Leapmotor C10, Leapmotor B10, Leapmotor T03, Leapmotor B05, smart #1, smart #3, smart #5, MG4 EV, MGS5 EV, MG3 Hybrid+, Dongfeng Box, Dongfeng Mage, Forthing 4er, Forthing 5er, Forthing 7er, Forthing 9er, NIO ET5, NIO ET5 Touring, NIO EL6, Firefly, Geely E5, Geely Starray EM-i, GAC AION UT, GAC AION V, KGM Tivoli, KGM Korando, KGM Torres EVX, KGM Actyon, Maxus Mifa 9, BMW 3 Series.
- NOT families: GWM ORA 03 (UNAVAILABLE_AT, launch early 2027 - non-current rule); Maxus N1 vans (eTERRON 9, eDELIVER 3/5/7/9, DELIVER 7/9 Diesel - recorded under non_roster_observations); Voyah/M-Hero (unavailable brands); MG ZS EV (historical; family MG ZS retained).
- #197 G13-COR-01..08 correct #195 G12 records (price basis, dealer vs OEM separation, MG HS power, Seal U DM-i CO2/battery mapping, Tiggo 9 depleted WLTP note, OMODA 5 ICE power unresolved, C10 REEV classification, Dongfeng Box GVW vs Eigengewicht); both source entries retained.
- #199/#200 verification verdicts: CONTRADICTED verdicts (Peugeot 2008 #199, Dacia Sandero #199, VW ID.3 #199) recorded in family evidence_conflicts; nothing re-attributed by inference. #200 provider corrected qwen->gemini by the owner; recorded as-is.
- #206 repairs/retractions: S021 energy arithmetic corrected (Elroq85 2475.00->3786.75 WLTP, 2945.25->4504.50 measured; Model Y 1965.00->3242.25, proxy 2445.75->4059.00); corrected subtotals Elroq85 39972.75, Model Y 34039.65; NoVA rounding established HALF-UP empirically (BMW/Audi pairs), legal acceptance separate.
- TCO trial (#273) inputs: see `trial_input_candidates_20261205.json` - exact values for Model Y Standard (114 kW 30-min, 1981 kg, WLTP 13.1, 40990 gross), Elroq 50 (70 kW, 1949 kg, WLTP 15.8, 43980), Elroq 85 (89 kW, 2125 kg, WLTP 15.3, measured 18.2, 53850 with edition conflict), EV3 Air (50 kW, 1725 kg, 37490; consumption NOT substitutable from Earth trim), Golf (ICE 110 kW = the 1.5 TSI ACT 110 kW (150 PS); CO2 123-150 range only; AT list price absent). Note: #273 refused the Golf TSI 85 kW (115 PS) (record golf-at-tsi-115); the 110 kW values are a different powertrain and do not fill the refused car. Renault 5 and Tiguan: no exact values in #195-#206. No payload states an explicit M1 class or a zuluessiges Gesamtgewicht for any of the 6 cars.
- No new target_rank published in #195-#206; rank 2 and 24-100 stay unpublished. No new europe_fy2025_sales_rank_s017 entries.

## Conventions

- Status rule inherited unchanged from `first100_family_ledger_20261205.md`: `researched` = at least one extracted observation (list price, configuration/trim, or technical value) in a non-report-only, non-retracted source; promo-only price, URL resolution, or accounting/discontinuation mention without extracted values = `unattempted`; non-current (upcoming/historical/unavailable) models create no family.
- Verification method for this delta: plain-bytes hash first, then the repo rule (inline payload from the fence line to end of file minus the final byte) - all 10 PUBLIC_ONLY payloads match under the repo rule.
- LOCAL_ONLY: #201 recorded by locator + SHA-256 only; contents never copied into CarAutopsy.
- New source kinds used: `verification` (#199/#200 verdicts), `benchmark` (dossiers/benchmarks #200/#203/#204/#205), `enrichment` (#197 corrections, #206 repairs) alongside the existing `obs`.
