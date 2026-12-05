# FIRST100 family ledger - delta consolidation (2026-12-05)

Supersedes by pointer `first100_family_ledger_20261204.json` (JSON SHA-256 over LF bytes `0235422c49ec4bac79302b57d563088e203d7e05183e86db093a00876922f0e3`); the old files are retained unchanged. Adds nexus intake #176, #177, #179, #181, #182, #189, #190, #191, #193, #194 and registers staged PRs #174, #175, #178, #180, #183, #184, #188, #192 (staged #170 and #172 stay as credited in the base ledger and are also listed in the staged PR register). Research-only; no catalog write; no activation.

All 140 open nexus intake payloads (excluding the three owner-excluded issues) were fetched at their pinned commits and SHA-256 verified (convention: stripped section after `## Raw sanitized response`, equivalent to fence-to-EOF minus the final byte). LOCAL_ONLY entries carry locator + SHA-256 only; their content is not reproduced.

## Headline counts

| Metric | Value |
|---|---|
| roster_size | 100 |
| roster_positions_with_published_rank | 22 |
| roster_positions_rank_unknown | 78 |
| distinct_families_observed | 122 |
| families_researched | 114 |
| families_unattempted | 8 |
| families_verified | 0 |
| families_tco_ready | 0 |
| ranked_families_researched | 22 |
| unranked_families_researched | 92 |
| families_touching_local_only_sources | 9 |
| families_with_europe_fy2025_sales_rank_s017 | 12 |

Verified = 0 and TCO-ready = 0 remain (fail-closed; unchanged reasons).

## Delta notes

- New families: Audi A3, Audi A4, Audi A5, Audi Q3, Audi Q5, BYD Dolphin, BYD Dolphin G DM-i, BYD Dolphin Surf, BYD Seal, BYD Seal 6 DM-i Touring, BYD Sealion 7, BYD Shark, BYD Tang, Chery Tiggo 4, Chery Tiggo 7, Chery Tiggo 8, Chery Tiggo 9, JAECOO 5, JAECOO 7, JAECOO 8, OMODA 5, OMODA 7, OMODA 9, Skoda Superb, VW Passat, VW Taigo, XPENG G6, XPENG G9, XPENG G9L, XPENG L03, XPENG P7+, XPENG X9.
- #191 publishes Europe FY2025 sales ranks (secondary source best-selling-cars.com, tier 3) recorded under europe_fy2025_sales_rank_s017; this is NOT the FIRST100 priority_rank anchor (target_rank), e.g. Tiguan sales rank 4 vs target_rank 5, Clio 2 vs 4. No target_rank was changed; rank 2 and 24-100 stay unpublished.
- #191 reports OAMTC Eigengewicht and ADAC Leergewicht (EU) are the same number: recorded as an unverified claim, not adopted.
- PR #174 VW row-count: RESOLVED locally: structured walk of the VW JSON finds 12 gross rows / 0 non-null net (claimed 12/0); total 103 gross / 82 net confirmed. The dispatcher 104/83 came from a naive key count.
- Attribution: #176 sits under a deepseek-labelled issue but is titled QWEN S014; recorded as-is.
- #181 (LOCAL_ONLY, Audi wave lane a) and #182 (PUBLIC_ONLY lane b) overlap in title; family credit is taken from #182 only, #181 is locator + SHA only, counted once.
- #193 non-current models (upcoming, historical, unavailable) create no family: XPENG L05, XPENG P7 (Gen 1), BYD Han, BYD Seal 5 DM-i / Seal 6 DM-i Sedan / Sealion 5 DM-i, OMODA 4.

## Conventions

- Status rule (applied uniformly): `researched` = at least one extracted observation (list price, configuration/trim, or technical value) in a non-report-only, non-retracted source; a located price-list document/portal, promo-only price, URL resolution, or accounting/discontinuation mention without extracted values = `unattempted`. Staged-PR observations count the same way (BYD Atto 3 and BYD Seal U are `researched` through the base ledger's nexus#170 staged observations; Dolphin/Dolphin Surf/Dolphin G DM-i have only a located price-list document and stay `unattempted`).
- Grouping rule: variants sharing one nameplate in a source are one family (e.g. C4/e-C4, 308/308 SW/e-308, Seal U/Seal U DM-i, Atto 2 incl. DM-i, Atto 3 incl. EVO); base-ledger rows are retained as published and not re-litigated here (e.g. Citroen C3 and e-C3 stay separate as in the base ledger).
- Non-current rule: models marked upcoming/historical/unavailable by #193 create no family. Base-ledger rows for discontinued models (Ford Focus, Hyundai i10, MG ZS EV scope, Nissan Leaf ZE1) are flagged historical in their notes and kept as published; Audi A4 is `unattempted` (0 observations).
- `BEV pilot candidate` in notes is an annotation inherited from the base ledger, not a status.
- `families_touching_local_only_sources` counts families credited from a LOCAL_ONLY source (9). #181 and #194 are LOCAL_ONLY but credited to no family.
- `main:` entries cite CarAutopsy main batch ids (B001-B003, B006) pinned at the base ledger's main commit; B004/B005 and later batches exist only on open CarAutopsy PRs and are not credited.
- Report-only artifacts: #167 is payload-verified and counted among the 140 verified payloads but excluded from family coverage; #161 has no payload. Notes citing staged G01/G02 files are sourced from the staged PRs, not from #167.
- This Markdown carries issue numbers only; locators and payload SHA-256 values (including LOCAL_ONLY entries) live in the companion JSON `digestion_register` and `families[].sources`.
- Staged-PR family credit for nexus#174 and nexus#184 comes from file names and `model_family` headers of the staged files and is not independently content-verified. #175/#178/#180/#183/#188/#192 are cross-cutting packages with no attribution.
- Excluded from the digestion register: the three owner-excluded issues (identity withheld by owner instruction) and open nexus pull requests #55, #115, #121, #149, #185, #186, #187 (docs/reconciliation/CI/tooling PRs, not intake issues, no payload). Arithmetic: 140 intake payloads + 7 non-payload issues (#3, #14, #39, #53, #158, #161, #173) = 147 listed issues.
- PR #174 VW row count was resolved locally by a structured walk of the staged JSON; the dispatcher's 104/83 was a naive key count (no repo artifact; reproducible from the staged file).

## Digestion register (every open nexus issue except the owner-excluded three)

DIGESTED = every payload SHA-256 verified AND represented in a ledger family source. This is not a statement of correctness (evidence stays UNVERIFIED).

| Issue | Class | Period | Verified | Digested | Reason |
|---|---|---|---|---|---|
| #3 | work order | - | n/a | no | not an intake submission with a payload; not eligible for digestion |
| #14 | work order / epic | - | n/a | no | not an intake submission with a payload; not eligible for digestion |
| #16 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #18 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #19 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #20 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #21 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #23 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #26 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #27 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #28 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #29 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #30 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #31 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #32 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #33 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #34 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #36 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #37 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #38 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #39 | meta/process | - | n/a | no | not an intake submission with a payload; not eligible for digestion |
| #40 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #41 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #42 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #43 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #46 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #47 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #48 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #49 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #50 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #51 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #53 | epic / decision record | - | n/a | no | not an intake submission with a payload; not eligible for digestion |
| #58 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #59 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #60 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #61 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #62 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #63 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #64 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #65 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #66 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #67 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #68 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #69 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #70 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #71 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #72 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #73 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #74 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #75 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #76 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #77 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #78 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #79 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #80 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #81 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #82 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #83 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #84 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #85 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #86 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #87 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #88 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #89 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #90 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #91 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #92 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #93 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #94 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #95 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #96 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #98 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #99 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #100 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #102 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #104 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #107 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #108 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #109 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #111 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #112 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #113 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #114 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #116 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #117 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #118 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #119 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #120 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #122 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #123 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #124 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #125 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #126 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #127 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #128 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #129 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #130 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #131 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #132 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #133 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #134 | intake submission | OLD | yes | no | outside FIRST100 family-ledger scope (ledger consolidates #135 onward); earlier ATLAS/MOTOR-ATLAS/PICKERL/engine-room material is not mapped to ledger families here |
| #135 | intake submission | OLD | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #136 | intake submission | OLD | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #137 | intake submission | OLD | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #138 | intake submission | OLD | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #139 | intake submission | OLD | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #140 | intake submission | OLD | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #141 | intake submission | OLD | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #142 | intake submission | OLD | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #143 | intake submission | OLD | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #144 | intake submission | OLD | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #145 | intake submission | OLD | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #146 | intake submission | OLD | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #147 | intake submission | OLD | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #148 | intake submission | OLD | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #150 | intake submission | OLD | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #151 | intake submission | OLD | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #152 | intake submission | OLD | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #153 | intake submission | OLD | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #154 | intake submission | OLD | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #155 | intake submission | OLD | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #156 | intake submission | OLD | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #157 | intake submission | OLD | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #158 | meta/process (static audit) | - | n/a | no | not an intake submission with a payload; not eligible for digestion |
| #159 | intake submission | OLD | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #160 | intake submission | OLD | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #161 | report-only receipt (no payload) | - | n/a | no | not an intake submission with a payload; not eligible for digestion |
| #162 | intake submission | OLD | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #163 | intake submission | OLD | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #164 | intake submission | OLD | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #165 | intake submission | OLD | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #166 | intake submission | OLD | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #167 | intake submission | OLD | yes | no | G01 progress report: report-only artifact, excluded from coverage by the base ledger |
| #168 | intake submission | OLD | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #169 | intake submission | OLD | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #171 | intake submission | OLD | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #173 | epic (OPERATION CONVERGENCE) | - | n/a | no | not an intake submission with a payload; not eligible for digestion |
| #176 | intake submission | NEW | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #177 | intake submission | NEW | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #179 | intake submission | NEW | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #181 | intake submission | NEW | yes | no | LOCAL_ONLY Audi wave lane a: recorded by locator + SHA-256 only; content not digested into any family |
| #182 | intake submission | NEW | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #189 | intake submission | NEW | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #190 | intake submission | NEW | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #191 | intake submission | NEW | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #193 | intake submission | NEW | yes | DIGESTED | payload digest verified and represented in ledger family sources |
| #194 | intake submission | NEW | yes | no | LOCAL_ONLY DRAGON-G11: recorded by locator + SHA-256 only; content not digested into any family |

## Staged nexus PR register

| PR | Head | Files | Family credit |
|---|---|---|---|
| #170 | 2225a9c4206fccfa82b5fefd315fcbc8d03980c5 | AUDIT.md; first100_gemini_g01_kia_niro.md; first100_gemini_g01_peugeot_308_308_sw_e_308.md; first100_gemini_g01_toyota_c_hr.md; first100_gemini_g02_byd_atto_3.md; first100_gemini_g02_byd_seal_u.md; first100_gemini_g02_hyundai_i10.md; first100_gemini_g02_mg_hs.md; first100_gemini_g02_mg_zs.md; first100_gemini_g02_nissan_leaf.md | credited in the base ledger (see family rows citing nexus#170); unchanged by this delta |
| #172 | 66290780d8f59934d4ab676575151d992f4f1003 | AUDIT-COMPLETION.md; AUDIT.md; FIRST100-ZAI-Z07-CITROEN-C3-AIRCROSS.md; FIRST100-ZAI-Z07-CITROEN-C4.md; FIRST100-ZAI-Z07-FORD-FOCUS.md; FIRST100-ZAI-Z07-FORD-KUGA.md; FIRST100-ZAI-Z07-FORD-TOURNEO-COURIER.md; FIRST100-ZAI-Z07-HONDA-CIVIC.md; FIRST100-ZAI-Z07-HONDA-CR-V.md; FIRST100-ZAI-Z07-HONDA-HR-V.md; FIRST100-ZAI-Z07-HONDA-JAZZ.md; FIRST100-ZAI-Z07-MAZDA-3.md; FIRST100-ZAI-Z07-MAZDA-CX-5.md; FIRST100-ZAI-Z07-MITSUBISHI-ASX.md; FIRST100-ZAI-Z07-PEUGEOT-208.md; FIRST100-ZAI-Z07-PEUGEOT-3008.md; FIRST100-ZAI-Z07-PEUGEOT-5008.md; FIRST100-ZAI-Z07-PROGRESS-REPORT.md | credited in the base ledger (see family rows citing nexus#172); unchanged by this delta |
| #174 | 3257c5b959458b3030cee1c7e2831803918fbeec | AUDIT.md; final_mile_gemini_g03_asian_manufacturers_blocker_register.md; final_mile_gemini_g03_citro_n.md; final_mile_gemini_g03_ford_kuga.md; final_mile_gemini_g03_peugeot.md; final_mile_gemini_g03_volkswagen.md | Citroen C3 Aircross, C4/e-C4, Ford Kuga, Peugeot 208/3008/5008, VW T-Roc/Golf/Polo/T-Cross (per file names) |
| #175 | bd2d93dfafe5644b63394963485c9b9eb4812269 | AUDIT.md; FIRST100-ZAI-Z08-LANE-A-MAINTENANCE-P1.md; FIRST100-ZAI-Z08-LANE-A-MAINTENANCE-P2.md; FIRST100-ZAI-Z08-LANE-B-TYRES-P1.md; FIRST100-ZAI-Z08-LANE-B-TYRES-P2.md; FIRST100-ZAI-Z08-LANE-C-OVERHEAD-P1.md; FIRST100-ZAI-Z08-LANE-C-OVERHEAD-P2.md; FIRST100-ZAI-Z08-LANE-D-BENCHMARKS-P1.md; FIRST100-ZAI-Z08-LANE-D-BENCHMARKS-P2.md; FIRST100-ZAI-Z08-LANE-D-BENCHMARKS-P3.md; FIRST100-ZAI-Z08-PROGRESS-REPORT.md | none - cross-cutting package, no per-family attribution extracted, no coverage claimed |
| #178 | ac133da9e7a661d808f4a9b56d9ac2b52478261e | AUDIT.md; finish_line_gemini_g04_mission_a_final_price_recovery.md; finish_line_gemini_g04_mission_b_volkswagen_cross_reference.md; finish_line_gemini_g04_mission_c_maintenance_gap_closure.md; finish_line_gemini_g04_mission_d_austrian_workshop_costs.md | none - cross-cutting package, no per-family attribution extracted, no coverage claimed |
| #180 | aebf0a1553581efce553ed93e86c471aea2ba503 | AUDIT.md; g05_bev_residual_values_austria.md; g05_depreciation_methodology_published_studies.md; g05_hybrid_residual_values_austria.md; g05_ice_residual_values_austria.md; g05_phev_ownership_cost_benchmarks.md | none - cross-cutting package, no per-family attribution extracted, no coverage claimed |
| #183 | 74179a173d2d21c06c0ed3113904d7fc97b99198 | AUDIT.md; g06_austrian_motor_insurance_costs.md; g06_direct_amtc_eurotax_residual_validation.md; g06_phev_energy_model_synthetic_scenarios.md; g06_residual_value_completion_austria.md | none - cross-cutting package, no per-family attribution extracted, no coverage claimed |
| #184 | d63c0f11630a2452661332a4cedfd1a7e581e955 | AUDIT.md; g07_mission_a_elroq_tax_discrepancy.md; g07_mission_b_charging_loss_battery_verification.md; g07_mission_c_complete_residual_value_sample.md; g07_mission_d_ice_hev_energy_benchmarks.md | Skoda Elroq (per file name) |
| #188 | f8d53392d5c08da65660bc0b2a7ec922272309bb | AUDIT.md; D08-CORRECTED-REGRESSION.md; D08-PHEV-BENCHMARK.md; D08-STATUTORY-CORRECTIONS.md | none - cross-cutting package, no per-family attribution extracted, no coverage claimed |
| #192 | 9e9e2b9d0c3bb7f97ffd6bea5960dae40f8d3f58 | AUDIT.md; D09-ACCEPTANCE-REGISTER.md; D09-CALCULATION-SCRIPT.md; D09-REGRESSION-FIXTURES.md; D09-STATUTORY-REPAIRS.md | none - cross-cutting package, no per-family attribution extracted, no coverage claimed |

Rank column: numeric = FIRST100 priority_rank anchor; '-' = no published roster rank (the 78 unpublished roster slots are not family-attributable, and off-roster families also show '-').


## Family ledger

| Rank | Family | Status | Sources | Notes |
|---|---|---|---|---|
| 1 | VW Golf | researched | #143, #151, #160, #166 ·enrichment, #177 ·benchmark, #190, #191 ·ranking, nexus#174 (staged) | rank 1 evidenced by S007 (#143) priority_rank=1; #174: Golf Variant PDF is not Golf hatchback evidence (per dispatcher audit); S017 sales rank 5 (different basis from Rank column) |
| 3 | Dacia Sandero | researched | main:B001,B002, #137, #177 ·benchmark, #190, #191 ·ranking | S017 sales rank 1 (different basis from Rank column) |
| 4 | Renault Clio | researched | main:B002, #137, #139, #191 ·ranking | S017 sales rank 2 (different basis from Rank column) |
| 5 | VW Tiguan | researched | #137, #139, #143, #151, #163 ·local_only_duplicate_lane ·LOCAL, #164, #176, #191 ·ranking | #176: eHybrid name-kW vs field-kW conflict unresolved (per owner audit comment); do not assume typo; S017 sales rank 4 (different basis from Rank column) |
| 6 | Tesla Model Y | researched | #137, #143, #147, #165, #169, #177 ·benchmark, #190, #191 ·ranking | BEV pilot candidate; provider attribution: deepseek content under qwen-labeled issue #165 (mismatch recorded, not resolved by guessing); S017 sales rank 15 (different basis from Rank column) |
| 7 | Toyota Yaris Cross | researched | #137, #143, #169, #191 ·ranking | S017 sales rank 6 (different basis from Rank column) |
| 8 | VW Polo | researched | #137, #143, #151, #171 ·enrichment_local_only ·LOCAL, #189, nexus#174 (staged) | #171 enrichment is LOCAL_ONLY; referenced by nexus locator only, not copied to CarAutopsy; #189: no historical Austrian VW Polo PDF pricelist recovered (gap flagged by source) |
| 9 | Dacia Duster | researched | main:B001, #137, #139, #191 ·ranking | S017 sales rank 9 (different basis from Rank column) |
| 10 | Peugeot 208 | researched | nexus#172 (staged), #136, #137, #191 ·ranking, nexus#174 (staged) | S017 sales rank 7 (different basis from Rank column) |
| 11 | Skoda Fabia | researched | #139, #148, #152, #157 ·local_only ·LOCAL | #157 (LOCAL_ONLY) Fabia submission referenced by locator only |
| 12 | Hyundai Tucson | researched | #139 |  |
| 13 | Toyota Corolla | researched | #139, #152, #177 ·benchmark, #189, #190 |  |
| 14 | Skoda Kamiq | researched | #141, #176 |  |
| 15 | VW T-Roc | researched | #141, #163 ·local_only_duplicate_lane ·LOCAL, #164, #171 ·enrichment_local_only ·LOCAL, #191 ·ranking, nexus#174 (staged) | S017 sales rank 3 (different basis from Rank column) |
| 16 | Opel Corsa | researched | main:B006, #136, #141 |  |
| 17 | Hyundai i30 | researched | #141 |  |
| 18 | Hyundai i20 | researched | #141 |  |
| 19 | VW T-Cross | researched | #142, #171 ·enrichment_local_only ·LOCAL, nexus#174 (staged) |  |
| 20 | SEAT Ibiza | researched | #142 |  |
| 21 | Skoda Karoq | researched | #142 |  |
| 22 | BMW X1 | researched | #142 |  |
| 23 | Tesla Model 3 | researched | #136, #142, #147, #165, #169 |  |
| - | Audi A3 | researched | #182 | #182: 5 AT observations; AT price basis statement absent in source |
| - | Audi A4 | unattempted | #182 ·accounting | #182: 0 observations; accounted as discontinued/successor A5 per secondary press only; manufacturer confirmation absent |
| - | Audi A5 | researched | #182 | #182: 3 DE-market observations only (19 % VAT); AT prices null; not usable for AT configurations |
| - | Audi A6 | researched | #138 |  |
| - | Audi Q3 | unattempted | #182 ·accounting | #182 / #191: AT price-list URL resolved, not fetched; no observation |
| - | Audi Q5 | unattempted | #182 ·accounting | #182 / #191: AT price-list URL resolved, not fetched; no observation |
| - | BYD Atto 2 | researched | #148, #193 |  |
| - | BYD Atto 3 | researched | nexus#170 (staged), #136, #193 ·listing_only | qwen lane surrendered Atto 3 to z.ai per #153; #193: pricelist document/portal located or promo-only price; no list-price or technical observation extracted |
| - | BYD Dolphin | unattempted | #193 ·listing_only | #193: pricelist document/portal located or promo-only price; no list-price or technical observation extracted |
| - | BYD Dolphin G DM-i | unattempted | #193 ·listing_only | #193: pricelist document/portal located or promo-only price; no list-price or technical observation extracted |
| - | BYD Dolphin Surf | unattempted | #193 ·listing_only | #193: pricelist document/portal located or promo-only price; no list-price or technical observation extracted |
| - | BYD Seal | researched | #193 | #193 listing-level evidence only; statutory fields null per source |
| - | BYD Seal 6 DM-i Touring | researched | #193 | #193 listing-level evidence only; statutory fields null per source |
| - | BYD Seal U / Seal U DM-i | researched | nexus#170 (staged), #193 | #193: pricelist document/portal located or promo-only price; no list-price or technical observation extracted |
| - | BYD Sealion 7 | researched | #193 | #193 listing-level evidence only; statutory fields null per source |
| - | BYD Shark | researched | #193 | #193 listing-level evidence only; statutory fields null per source |
| - | BYD Tang | researched | #193 | #193 listing-level evidence only; statutory fields null per source |
| - | Chery Tiggo 4 | researched | #193 | #193 listing-level evidence only; statutory fields null per source |
| - | Chery Tiggo 7 | researched | #193 | #193 listing-level evidence only; statutory fields null per source |
| - | Chery Tiggo 8 | researched | #193 | #193 listing-level evidence only; statutory fields null per source |
| - | Chery Tiggo 9 | researched | #193 | #193 listing-level evidence only; statutory fields null per source |
| - | Citroen C3 | researched | #135, #136 |  |
| - | Citroen C3 Aircross | researched | nexus#172 (staged), #135, nexus#174 (staged) |  |
| - | Citroen C4 / e-C4 | researched | nexus#172 (staged), nexus#174 (staged) |  |
| - | Citroen C5 Aircross | researched | #135 |  |
| - | Citroen e-C3 | researched | #150 ·local_only ·LOCAL | #150 LOCAL_ONLY; referenced by nexus locator only |
| - | Cupra Born | researched | #138, #148 |  |
| - | Dacia Bigster | researched | main:B001, #154 |  |
| - | Dacia Jogger | researched | main:B001, #154 |  |
| - | Dacia Spring | researched | main:B002, #148 |  |
| - | Fiat 600e | researched | #148 |  |
| - | Fiat Grande Panda | researched | #135 |  |
| - | Ford Explorer EV | researched | #147, #150 ·local_only ·LOCAL |  |
| - | Ford Focus | researched | nexus#172 (staged) | discontinued; historical scope |
| - | Ford Kuga | researched | nexus#172 (staged), #177 ·benchmark, #189, #190, nexus#174 (staged) |  |
| - | Ford Puma | researched | #159 |  |
| - | Ford Tourneo Courier / E-Tourneo Courier | researched | nexus#172 (staged) | LCV-derived; scope check pending owner ruling |
| - | Honda CR-V | researched | nexus#172 (staged) |  |
| - | Honda Civic | researched | nexus#172 (staged) |  |
| - | Honda HR-V | researched | nexus#172 (staged) |  |
| - | Honda Jazz | researched | nexus#172 (staged), #177 ·benchmark |  |
| - | Hyundai Kona | researched | #156 |  |
| - | Hyundai i10 | researched | nexus#170 (staged) | discontinued in 2026 per G02 file; historical scope |
| - | JAECOO 5 | researched | #193 | #193 listing-level evidence only; statutory fields null per source |
| - | JAECOO 7 | researched | #193 | #193 listing-level evidence only; statutory fields null per source |
| - | JAECOO 8 | researched | #193 | #193 listing-level evidence only; statutory fields null per source |
| - | Kia EV3 | researched | #136, #147, #148, #165, #169, #190 | BEV pilot candidate; qwen lane surrendered EV3 to z.ai per #153 |
| - | Kia EV6 | unattempted | #165 ·conflict_reference, #169 ·conflict_reference | appears only in D01/D05 conflict records (CONFLICT-03 / CONFLICT-03-CORR); no observation-backed source retained, therefore unattempted |
| - | Kia Niro | researched | nexus#170 (staged), #162 |  |
| - | Kia Sportage | researched | #156, #165 ·conflict_reference, #169 ·conflict_reference, #177 ·benchmark, #189 |  |
| - | MG HS | researched | nexus#170 (staged) |  |
| - | MG ZS | researched | nexus#170 (staged) | includes discontinued ZS EV; historical scope separated |
| - | MINI Cooper | researched | #136 |  |
| - | Mazda 3 | researched | nexus#172 (staged) |  |
| - | Mazda CX-30 | researched | #159 |  |
| - | Mazda CX-5 | researched | nexus#172 (staged) |  |
| - | Mitsubishi ASX | researched | nexus#172 (staged) |  |
| - | Nissan Leaf | researched | nexus#170 (staged), #168 ·local_only ·LOCAL | #168 LOCAL_ONLY; referenced by locator only |
| - | Nissan X-Trail | unattempted | #165 ·conflict_reference, #169 ·conflict_reference |  |
| - | OMODA 5 | researched | #193 | #193 listing-level evidence only; statutory fields null per source |
| - | OMODA 7 | researched | #193 | #193 listing-level evidence only; statutory fields null per source |
| - | OMODA 9 | researched | #193 | #193 listing-level evidence only; statutory fields null per source |
| - | Opel Astra / Astra ST | researched | main:B006, #138 |  |
| - | Opel Frontera | researched | main:B006 |  |
| - | Opel Grandland | researched | main:B006, #138 |  |
| - | Opel Mokka | researched | main:B006, #159 |  |
| - | Peugeot 2008 | researched | #156, #191 ·ranking | S017 sales rank 8 (different basis from Rank column) |
| - | Peugeot 3008 | researched | nexus#172 (staged), #138, nexus#174 (staged) |  |
| - | Peugeot 308 / 308 SW / e-308 | researched | nexus#170 (staged), #162 |  |
| - | Peugeot 5008 | researched | nexus#172 (staged), #138, nexus#174 (staged) |  |
| - | Renault 5 E-Tech | researched | main:B003, #136, #152, #154 |  |
| - | Renault Austral | researched | main:B003 |  |
| - | Renault Captur | researched | main:B002, #154 |  |
| - | Renault Megane | researched | main:B003 |  |
| - | Renault R4 | researched | main:B003 |  |
| - | Renault Rafale | researched | main:B003 |  |
| - | Renault Scenic | researched | main:B003 |  |
| - | Renault Symbioz | researched | main:B002 |  |
| - | Skoda Elroq | researched | #140, #146, #147, #148, #153, #165, #169, #190, nexus#184 (staged) | BEV pilot candidate |
| - | Skoda Enyaq | researched | #144, #145, #146, #153, #165, #169 |  |
| - | Skoda Octavia | researched | #151, #155, #177 ·benchmark, #190, #191 ·ranking | S017 sales rank 13 (different basis from Rank column) |
| - | Skoda Superb | researched | #179 | new in #179 (S015, 5 observations) |
| - | Suzuki Swift | researched | #156, #159 |  |
| - | Suzuki Vitara / e Vitara | researched | #159 |  |
| - | Toyota C-HR | researched | nexus#170 (staged), #162, #177 ·benchmark | C-HR (X20 Gen 2) strictly separated from C-HR+ BEV per G01 file |
| - | Toyota Corolla Cross | researched | #152 |  |
| - | Toyota Yaris | researched | #154, #165 ·conflict_reference, #169 ·conflict_reference, #177 ·benchmark, #190, #191 ·ranking | S017 sales rank 10 (different basis from Rank column) |
| - | VW ID. Polo | researched | #151 |  |
| - | VW ID.3 | researched | #136 |  |
| - | VW ID.4 / ID. Tiguan | researched | #138, #162 |  |
| - | VW ID.7 | researched | #138 |  |
| - | VW ID.Buzz | researched | #150 ·local_only ·LOCAL | #150 LOCAL_ONLY; referenced by nexus locator only |
| - | VW Passat | researched | #176 | new in #176 (S014, 4 observations); NoVA absent from the source rows per payload |
| - | VW Taigo | researched | #176 | new in #176 (S014, 4 observations) |
| - | XPENG G6 | researched | #193 | #193 listing-level evidence only; statutory fields null per source |
| - | XPENG G9 | researched | #193 | #193 listing-level evidence only; statutory fields null per source |
| - | XPENG G9L | researched | #193 | #193 listing-level evidence only; statutory fields null per source |
| - | XPENG L03 | researched | #193 | #193 listing-level evidence only; statutory fields null per source |
| - | XPENG P7+ | researched | #193 | #193 listing-level evidence only; statutory fields null per source |
| - | XPENG X9 | researched | #193 | #193 listing-level evidence only; statutory fields null per source |

*Machine-readable ledger:* `data/research/first100/first100_family_ledger_20261205.json`. Ledger JSON SHA-256: `de6d9d4a1a260cedd66f5420684cf0d788a2c606aee7a74e775784969842a8c4` - digest over LF-normalized file bytes.
