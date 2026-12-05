# FIRST100 family ledger — deterministic consolidation (2026-12-04)

Authority: FareGraph/nexus issue #173 (OPERATION CONVERGENCE, PRIORITY P1). Generated from 32 digest-verified nexus intake payloads — exactly issues #135–#148, #150–#157, #159, #160, #162–#166, #168, #169, #171 (one payload per issue; #149 contributed no FIRST100 intake payload and is recorded as excluded; #161/#167 are report-only receipts without payloads) — and the staged PR #170 / PR #172 file manifests, cross-referenced against CarAutopsy main @ `caa2b0f`.

Source provenance comes in three classes: (1) 130 intake source entries carry nexus issue + inbox locator + payload SHA-256 (over LF-normalized bytes); (2) 19 CarAutopsy-main entries carry the pinned main commit `caa2b0f` + batch IDs (repo-pinned provenance, no nexus locator/SHA); (3) 24 staged-PR entries carry the nexus PR number + pinned head SHA + file manifest (commit-pinned provenance, no payload SHA). Nothing is inferred.

## Headline counts

| Metric | Value |
|---|---|
| Roster size | 100 |
| Roster positions with a published rank (1, 3–23) | 22 |
| Roster positions with NO published rank (2, 24–100) | 78 |
| Distinct model families observed | 90 |
| **Researched** (≥1 observation-backed source, UNVERIFIED) | **88** |
| — of the 22 published ranks | 22 |
| — unranked observed families | 66 |
| **Verified** (independent second review) | **0** |
| **TCO-ready** (verified + fail-closed mandatory fields complete) | **0** |
| Families touching LOCAL_ONLY sources (contents never forwarded) | 9 |

Why verified = 0: every intake payload and both staged PRs carry evidence grade `UNVERIFIED` / `UNVERIFIED_PENDING_*`. No family can be promoted until independent Kilo review and OpenCode TCO regression complete on the integration PRs.

Why TCO-ready = 0 (fail-closed): mandatory fields are incomplete or null for every family — `at_homologated_eigengewicht_kg` lacks an Austrian COC/Typenschein basis almost everywhere, exact-configuration real-world consumption is largely `null` behind `reference_only_non_exact_ecotest`, dated AT list prices with explicit NoVA basis are partially open, and the ICE/HEV `purchase_price_excl_vat_eur` NoVA-basis owner ruling (#135/#138) is still undecided.

## Roster provenance

- Rank anchors: rank 1 = VW Golf (nexus #143 S007); ranks 3–10 = nexus #137 (S003); 11–13 = #139 (S004); 14–18 = #141 (S005); 19–23 = #142 (S006).
- **Rank 2 and ranks 24–100 are not published in any retained accessible source.** They are recorded as unknown; observed families beyond rank 23 carry `target_rank: null` and are NOT assigned invented positions.
- CarAutopsy `data/research/model_priority_inventory_20261129.json` (30 entries; BYD Atto 3 = 1, Tesla Model 3 = 7, Model Y = 8) uses a **different ordering** than the FIRST100 anchors (Golf = 1, Model Y = 6, Model 3 = 23). Both are retained as-is; the S-batch `priority_rank` anchors are authoritative for this ledger.

## Deduplication and counting decisions

- **Enrichments are not vehicles:** #166 (QWEN S012, 5 records) and #171 (QWEN S013, LOCAL_ONLY — record count not reproduced in public metadata) only enrich existing families (family level only: VW Golf, VW T-Roc, VW Polo, VW T-Cross); no target-level detail of #171 is recorded.
- **Retractions honored:** #153 retracts 3 S006 value-identity promotions (Enyaq 85x, Elroq 85x AWD, Elroq RS AWD; 77 kW continuous-power) and withdraws 5 CONVENTION_SUPPORTED gradations; only the Enyaq RS 77 kW named-variant basis survives.
- **Duplicate submissions counted once:** #144/#145 (Enyaq revisions); #163/#164 (T-Roc/Tiguan lane-a/lane-b; lane-a is LOCAL_ONLY and is not forwarded).
- **Report-only artifacts excluded:** #161 (ZAI bulk receipt — 18 files/88 observations whose original bytes are NOT on GitHub; only the 15 Z07 files staged in PR #172 are verifiable) and #167 (G01 progress report, LOCAL_ONLY).
- **Historical/discontinued flagged:** Ford Focus, Hyundai i10, MG ZS (ZS EV) and Nissan Leaf ZE1 are flagged historical in family notes. Historical-only mentions that produced no ledger family (Tesla Model S/X in D01/D05 conflict records; MINI Cooper-adjacent entries in #136) are not ledger rows and create no coverage.
- **Conflict-only families unattempted:** Kia EV6 and Nissan X-Trail appear only inside D01/D05 conflict records — no observation-backed source exists, so they stay `unattempted`.

## Provider attribution (recorded, not guessed)

- Issue #165 is qwen-labeled but its content is `DEEPSEEK-D01-TESLA`; corrected lineage arrives via #169 (DEEPSEEK-D05). Recorded as-is.
- Qwen lane Q surrendered Asian manufacturers and Tesla (Atto 3, EV3, Model 3) to z.ai (#153).

## LOCAL_ONLY handling

LOCAL_ONLY intakes: #150, #157, #163, #167, #168, #171. Their contents stay local; the CarAutopsy integration PRs reference only nexus issue + locator + payload SHA-256. Families touching LOCAL_ONLY sources: VW Tiguan, VW Polo, Skoda Fabia, VW T-Roc, VW T-Cross, Citroen e-C3, Ford Explorer EV, Nissan Leaf, VW ID.Buzz.

## Family ledger

| Rank | Family | Status | Sources (nexus locators) | Conflicts / notes |
|---|---|---|---|---|
| 1 | VW Golf | researched | #143, #151, #160, #166 ·enrich | rank 1 evidenced by S007 (#143) priority_rank=1 |
| 3 | Dacia Sandero | researched | main:B001 Sandero Stepway,B002 Sandero, #137 |  |
| 4 | Renault Clio | researched | main:B002, #137, #139 |  |
| 5 | VW Tiguan | researched | #137, #139, #143, #151, #163 ·LOCAL-dup, #164 | #163 (LOCAL_ONLY) and #164 both contain 5 T-Roc/Tiguan-lane observations; lane-a/lane-b duplication recorded, counted once |
| 6 | Tesla Model Y | researched | #137, #143, #147, #165, #169 | BEV pilot candidate; provider attribution: deepseek content under qwen-labeled issue #165 (mismatch recorded, not resolved by guessing) |
| 7 | Toyota Yaris Cross | researched | #137, #143, #169 |  |
| 8 | VW Polo | researched | #137, #143, #151, #171 | #171 enrichment is LOCAL_ONLY; referenced by nexus locator only, not copied to CarAutopsy |
| 9 | Dacia Duster | researched | main:B001, #137, #139 |  |
| 10 | Peugeot 208 | researched | nexus#172 (staged), #136, #137 |  |
| 11 | Skoda Fabia | researched | #139, #148, #152, #157 ·LOCAL | #157 (LOCAL_ONLY) Fabia submission referenced by locator only |
| 12 | Hyundai Tucson | researched | #139 |  |
| 13 | Toyota Corolla | researched | #139, #152 |  |
| 14 | Skoda Kamiq | researched | #141 |  |
| 15 | VW T-Roc | researched | #141, #163 ·LOCAL-dup, #164, #171 | #163 (LOCAL_ONLY) and #164 both contain 5 T-Roc-lane observations; lane-a/lane-b duplication recorded, counted once |
| 16 | Opel Corsa | researched | main:B006, #136, #141 |  |
| 17 | Hyundai i30 | researched | #141 |  |
| 18 | Hyundai i20 | researched | #141 |  |
| 19 | VW T-Cross | researched | #142, #171 |  |
| 20 | SEAT Ibiza | researched | #142 |  |
| 21 | Skoda Karoq | researched | #142 |  |
| 22 | BMW X1 | researched | #142 |  |
| 23 | Tesla Model 3 | researched | #136, #142, #147, #165, #169 |  |
| — | Audi A6 | researched | #138 |  |
| — | BYD Atto 2 | researched | #148 |  |
| — | BYD Atto 3 | researched | nexus#170 (staged), #136 | qwen lane surrendered Atto 3 to z.ai per #153 |
| — | BYD Seal U / Seal U DM-i | researched | nexus#170 (staged) |  |
| — | Citroen C3 | researched | #135, #136 |  |
| — | Citroen C3 Aircross | researched | nexus#172 (staged), #135 |  |
| — | Citroen C4 / e-C4 | researched | nexus#172 (staged) |  |
| — | Citroen C5 Aircross | researched | #135 |  |
| — | Citroen e-C3 | researched | #150 ·LOCAL | #150 LOCAL_ONLY; referenced by nexus locator only |
| — | Cupra Born | researched | #138, #148 |  |
| — | Dacia Bigster | researched | main:B001, #154 |  |
| — | Dacia Jogger | researched | main:B001, #154 |  |
| — | Dacia Spring | researched | main:B002, #148 |  |
| — | Fiat 600e | researched | #148 |  |
| — | Fiat Grande Panda | researched | #135 |  |
| — | Ford Explorer EV | researched | #147, #150 ·LOCAL |  |
| — | Ford Focus | researched | nexus#172 (staged) | discontinued; historical scope |
| — | Ford Kuga | researched | nexus#172 (staged) |  |
| — | Ford Puma | researched | #159 |  |
| — | Ford Tourneo Courier / E-Tourneo Courier | researched | nexus#172 (staged) | LCV-derived; scope check pending owner ruling |
| — | Honda CR-V | researched | nexus#172 (staged) |  |
| — | Honda Civic | researched | nexus#172 (staged) |  |
| — | Honda HR-V | researched | nexus#172 (staged) |  |
| — | Honda Jazz | researched | nexus#172 (staged) |  |
| — | Hyundai Kona | researched | #156 |  |
| — | Hyundai i10 | researched | nexus#170 (staged) | discontinued in 2026 per G02 file; historical scope |
| — | Kia EV3 | researched | #136, #147, #148, #165, #169 | BEV pilot candidate; qwen lane surrendered EV3 to z.ai per #153 |
| — | Kia EV6 | unattempted | #165 ·conflict, #169 ·conflict | appears only in D01/D05 conflict records (CONFLICT-03 / CONFLICT-03-CORR); no observation-backed source retained, therefore unattempted |
| — | Kia Niro | researched | nexus#170 (staged), #162 |  |
| — | Kia Sportage | researched | #156, #165 ·conflict, #169 ·conflict |  |
| — | MG HS | researched | nexus#170 (staged) |  |
| — | MG ZS | researched | nexus#170 (staged) | includes discontinued ZS EV; historical scope separated |
| — | MINI Cooper | researched | #136 |  |
| — | Mazda 3 | researched | nexus#172 (staged) |  |
| — | Mazda CX-30 | researched | #159 |  |
| — | Mazda CX-5 | researched | nexus#172 (staged) |  |
| — | Mitsubishi ASX | researched | nexus#172 (staged) |  |
| — | Nissan Leaf | researched | nexus#170 (staged), #168 ·LOCAL | #168 LOCAL_ONLY; Gen 3 ZE2A current vs Gen 2 ZE1 discontinued |
| — | Nissan X-Trail | unattempted | #165 ·conflict, #169 ·conflict |  |
| — | Opel Astra / Astra ST | researched | main:B006, #138 |  |
| — | Opel Frontera | researched | main:B006 |  |
| — | Opel Grandland | researched | main:B006, #138 |  |
| — | Opel Mokka | researched | main:B006, #159 |  |
| — | Peugeot 2008 | researched | #156 |  |
| — | Peugeot 3008 | researched | nexus#172 (staged), #138 |  |
| — | Peugeot 308 / 308 SW / e-308 | researched | nexus#170 (staged), #162 |  |
| — | Peugeot 5008 | researched | nexus#172 (staged), #138 |  |
| — | Renault 5 E-Tech | researched | main:B003 Renault 5, #136, #152, #154 |  |
| — | Renault Austral | researched | main:B003 |  |
| — | Renault Captur | researched | main:B002, #154 |  |
| — | Renault Megane | researched | main:B003 |  |
| — | Renault R4 | researched | main:B003 |  |
| — | Renault Rafale | researched | main:B003 |  |
| — | Renault Scenic | researched | main:B003 |  |
| — | Renault Symbioz | researched | main:B002 |  |
| — | Skoda Elroq | researched | #140, #146, #147, #148, #153, #165, #169 | #153 retracts 3 S006 value-identity promotions (Enyaq 85x AWD, Elroq 85x AWD, Elroq RS AWD continuous power 77 kW) and withdraws 5 CONVENTION_SUPPORTED gradations; only Enyaq RS 77 kW named-variant basis retained — BEV pilot candidate |
| — | Skoda Enyaq | researched | #144, #145, #146, #153, #165, #169 | #144 (S005-A) and #145 (S005-B) are overlapping Enyaq revisions; both retained, counted once for family coverage; #153 retracts Enyaq 85x continuous-power promotion to UNCONFIRMED |
| — | Skoda Octavia | researched | #151, #155 |  |
| — | Suzuki Swift | researched | #156, #159 |  |
| — | Suzuki Vitara / e Vitara | researched | #159 |  |
| — | Toyota C-HR | researched | nexus#170 (staged), #162 | C-HR (X20 Gen 2) strictly separated from C-HR+ BEV per G01 file |
| — | Toyota Corolla Cross | researched | #152 |  |
| — | Toyota Yaris | researched | #154, #165 ·conflict, #169 ·conflict |  |
| — | VW ID. Polo | researched | #151 |  |
| — | VW ID.3 | researched | #136 |  |
| — | VW ID.4 / ID. Tiguan | researched | #138, #162 |  |
| — | VW ID.7 | researched | #138 |  |
| — | VW ID.Buzz | researched | #150 ·LOCAL | #150 LOCAL_ONLY; referenced by nexus locator only |

*Status definitions:* `researched` = at least one observation-backed, non-report-only, non-retracted source; evidence grade remains UNVERIFIED. `verified` requires independent second-agent review with retained source excerpts (none yet). `tco_ready` additionally requires all mandatory TCO fields populated under fail-closed rules (none yet).

*Machine-readable ledger:* `data/research/first100/first100_family_ledger_20261204.json` (this file's companion). Ledger JSON SHA-256: `0235422c49ec4bac79302b57d563088e203d7e05183e86db093a00876922f0e3` — digest over LF-normalized file bytes (as stored in git with `eol=lf` pinned for `data/research/first100/` via `.gitattributes`); a CRLF working-tree checkout hashes differently.
