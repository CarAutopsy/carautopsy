# TERMINUS B010 — Owner Evidence Review Package

- Operation: TERMINUS B010
- Agent: FreeBUF
- Date: 2026-12-18
- Repository: https://github.com/CarAutopsy/carautopsy
- PR: https://github.com/CarAutopsy/carautopsy/pull/543
- Branch: `research/rosetta-europe-ii-terminus-b002`
- Start HEAD: `6addbf3ff357c04535ee9c40dfe84bf47b32c751` (start tree `fd3963c5c8a2b1312e542be794f0857b0682c64b`)
- Reference database (OpenCode B006): HEAD `f4e23a396800dcb28ca6ae2b3ba31805e36b34cb`, tree `c267bc490e8f1034b3662a09f9f7e0bae6f001c5` (read-only isolated extraction)
- All human approval states remain **PENDING**. No production SQLite, inventory JSON, readiness matrix, admission rule or human approval register was modified.
- No new external vehicle research. No manufacturer contact. No restricted source bytes are published. Only metadata, URLs, hashes and extracted fields are included.

## 1. How to read this package

Every decision has a status:
- **READY_FOR_OWNER_DECISION** — Evidence is complete enough for owner decision; human_approval_status is still PENDING.
- **CONDITIONAL_DECISION** — Decision depends on an unresolved identity or equivalence assumption.
- **MISSING_EVIDENCE** — Required official evidence is absent; no approval possible.
- **RESEARCH_ONLY** — Research candidate only; not acceptable for production approval.
- **ALREADY_RESOLVED** — Already verified/deduplicated; recorded once for completeness.
- **DUPLICATE_OBSERVATION** — Duplicate observation/row; resolve mapping without double counting.

Status counts: **READY_FOR_OWNER_DECISION=83**, **CONDITIONAL_DECISION=14**, **MISSING_EVIDENCE=9**, **RESEARCH_ONLY=3**, **DUPLICATE_OBSERVATION=2**, **ALREADY_RESOLVED=1**; total decisions **112**.

Candidate row digests use the real repository implementation `scripts/ledger_admission.py::digest(row)` on the exact reference inventory row from commit `f4e23a396800dcb28ca6ae2b3ba31805e36b34cb`. They bind the current reference row under review and are not an approval or a signature. 112 of 112 decisions carry a digest; any decision without a matching reference row would carry null.

## 2. Evidence population reconciliation

- Recorded `research_receipt.json` entries: **152** (file header counts 82 VERIFIED, 3 RESEARCH_ONLY, 67 BLOCKED).
- Actual structure: **148** original B002 assertion slots (37 configurations x 4 fields: DE price, WLTP, AT price, AT weight) plus **4** B005-appended entries (1 verified Toyota AT price, 3 research-only Hyundai dealer AT prices).
- Unique receipt keys: **148**; duplicate entries: **4** (blocked entries 89/92/95/98 superseded by appended 148/149/150/151).
- **B005 supplemental entries: 118** — 4 appended receipt entries + 29 AT price resolutions excluding the Toyota dedup + 37 generation proposals + 26 B005 identity reviews + 12 technical cells + 4 XPENG AT offer records + 6 smart price offers.
- Unique assertions across B002 receipt and B005 supplements: **262**; duplicate assertions: **4**.
- The 67 remaining BLOCKED receipt entries are **not** eligible for human approval. They are reconciled one by one in `non_actionable_evidence_gaps.json` (`receipt_entry_reconciliation`). 37 are AT own weight blocked (external document acquisition), the rest are AT price gaps/source blocks/market non-offer. Verified DE price and WLTP entries mostly verify current values and are row-level evidence only; they are not independent approvals. Unavailable evidence is never counted as actionable approval.
- Toyota Urban Cruiser Teamplayer EUR 38,990 appears once as a unique AT price observation. It was already verified in B002; B005 deduplicated it (`progress_counted=false`). It is excluded from progress counting.
- B005 supplemental sources: 28 retrieval events; 93 archive records total (65 B002 + 28 B005), 91 unique byte streams, 2 duplicate byte streams across B002/B005 (S029=S012, S054=S011). See B008 report and local manifest outside git.

## 3. Decision summary by group

| Group | Name | Decisions | Status counts |
|---|---|---:|---|
| A | Smart duplicate mappings | 4 | READY_FOR_OWNER_DECISION=4 |
| B | XPENG G9L | 6 | DUPLICATE_OBSERVATION=2, READY_FOR_OWNER_DECISION=4 |
| C | XPENG Austrian offers | 4 | READY_FOR_OWNER_DECISION=4 |
| D | Renault WLTP | 2 | READY_FOR_OWNER_DECISION=2 |
| E | Smart price attribution | 6 | READY_FOR_OWNER_DECISION=5, RESEARCH_ONLY=1 |
| F | Generation proposals | 37 | CONDITIONAL_DECISION=13, READY_FOR_OWNER_DECISION=24 |
| G | Austrian prices | 15 | ALREADY_RESOLVED=1, MISSING_EVIDENCE=1, READY_FOR_OWNER_DECISION=11, RESEARCH_ONLY=2 |
| H | Market non-availability | 6 | READY_FOR_OWNER_DECISION=6 |
| I | Identity resolutions | 20 | READY_FOR_OWNER_DECISION=20 |
| J | Technical cells | 12 | CONDITIONAL_DECISION=1, MISSING_EVIDENCE=8, READY_FOR_OWNER_DECISION=3 |

## Group A — Smart duplicate mappings (4 decisions)

Three duplicate mappings and one distinct-trim confirmation. Preserve existing IDs. No deletion or reassignment. Pro+ remains distinct; the admission `+` stripping defect is recorded for OpenCode, not changed here.

### ID-SMART-PRO-MAP — READY_FOR_OWNER_DECISION

- **Decision ID:** `ID-SMART-PRO-MAP`
- **Vehicle:** smart #5 Pro (MY 2026, market DE/AT) — canonical `smart.5.pro.rwd.bev`; existing canonical `smart.5.pro.rwd.my2026.bev`
- **Decision category:** SMART_DUPLICATE_MAPPING; human approval status: **PENDING**
- **Current situation:** `canonical_id_mapping` = smart.5.pro.rwd.bev (B002 MY2026 Pro candidate) ; identity verification: CONFIRMED_DUPLICATE_RESEARCH_LEVEL; existing hold: SMART_5_PRO_DE_PRICE_CONFLICT on existing canonical row; candidate row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** map to existing smart.5.pro.rwd.my2026.bev; do not add a new configuration; required action: Owner approves the duplicate mapping and preserves the existing .my2026 canonical ID. Do not delete or reassign IDs.
- **Evidence:** ADAC autokatalog smart #5 Pro (page 339567); sha256: `efca39a1ad6291d78dbb9dd0b4df07e8ee55ec71d2080f8544ffa2dab019340f`; archive relative path: `b005_original/028.bin`
- **Exact source page or locator:** ADAC Technische Daten / Herstellerangabe — smart #5 Pro; full identity and price block; original label: Grundpreis; Technische Daten; original value: 45.900 EUR; 76/74.4 kWh; 250/78 kW; 2200 kg EU mass; HSN 2320/AAG; stock window 04/25-08/26
- **Recommended action:** Preserve smart.5.pro.rwd.my2026.bev and map B002 smart.5.pro.rwd.bev to it. Keep the price hold until separate price review.
- **Approval consequence:** B002 candidate is not added as a second configuration. Existing ID stays. Price conflict remains held.
- **Rejection consequence:** A duplicate Pro configuration and duplicate-key collision remain open; no production change happens.
- **Remaining risk:** Existing canonical row carries conflicting DE price evidence (51,400 vs ended 45,900) and needs separate dated-price review.
- **Candidate row digest (reference row, ledger_admission.digest):** `b10ba2c17279b639b8abfc92a52e17c7d0b9cb00aa144e1161063e76b29693b1`

### ID-SMART-PREMIUM-MAP — READY_FOR_OWNER_DECISION

- **Decision ID:** `ID-SMART-PREMIUM-MAP`
- **Vehicle:** smart #5 Premium (MY 2026, market DE/AT) — canonical `smart.5.premium.rwd.bev`; existing canonical `smart.5.premium.rwd.my2026.bev`
- **Decision category:** SMART_DUPLICATE_MAPPING; human approval status: **PENDING**
- **Current situation:** `canonical_id_mapping` = smart.5.premium.rwd.bev (B002 MY2026 Premium candidate) ; identity verification: CONFIRMED_DUPLICATE_RESEARCH_LEVEL; existing hold: dated-price hold on existing canonical row; candidate row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** map to existing smart.5.premium.rwd.my2026.bev; do not add a new configuration; required action: Owner approves the duplicate mapping and preserves the existing .my2026 canonical ID. Do not delete or reassign IDs.
- **Evidence:** ADAC autokatalog smart #5 Premium (page 339569); sha256: `d4d1f2a6352b4381103a735ad0d71d43095f6d075309ba74ce0d649ee7c9dffc`; archive relative path: `b005_original/032.bin`
- **Exact source page or locator:** ADAC Technische Daten / Herstellerangabe — smart #5 Premium; original label: Grundpreis; Technische Daten; original value: 55.900 EUR current; 100/94 kWh; 267/85 kW; 2260 kg; HSN 2320/AAH
- **Recommended action:** Preserve smart.5.premium.rwd.my2026.bev and map B002 smart.5.premium.rwd.bev to it. Keep price evidence in research until dated official review.
- **Approval consequence:** B002 candidate is not added as a second configuration. Existing ID stays. Price evidence remains under review.
- **Rejection consequence:** A duplicate Premium configuration remains open; no production change happens.
- **Remaining risk:** Existing canonical DE 55,400 and AT 54,100 lack accepted dated official evidence; current official DE 55,900 and AT launch 58,500 differ.
- **Candidate row digest (reference row, ledger_admission.digest):** `bd89116ac8bd019777caaf0b3dda421a87bfdc9ad04f183f10881eb3dbecd8d6`

### ID-SMART-BRABUS-MAP — READY_FOR_OWNER_DECISION

- **Decision ID:** `ID-SMART-BRABUS-MAP`
- **Vehicle:** smart #5 Brabus AWD (MY 2026, market DE/AT) — canonical `smart.5.brabus.awd.bev`; existing canonical `smart.5.brabus.awd.my2026.bev`
- **Decision category:** SMART_DUPLICATE_MAPPING; human approval status: **PENDING**
- **Current situation:** `canonical_id_mapping` = smart.5.brabus.awd.bev (B002 MY2026 BRABUS candidate; variant label "Brabus AWD") ; identity verification: CONFIRMED_DUPLICATE_RESEARCH_LEVEL; existing hold: dated-price hold on existing canonical row; candidate row identity_status=UNRESOLVED_OBSERVATION; admission duplicate key did not emit this pair
- **Proposed correction:** map to existing smart.5.brabus.awd.my2026.bev; do not add a new configuration; required action: Owner approves the semantic duplicate mapping and preserves the existing .my2026 canonical ID. Do not delete or reassign IDs.
- **Evidence:** ADAC autokatalog smart #5 BRABUS (page 339897); sha256: `4d2ad3db1c71036221511dece12dfc050fb77bc83e7f7572600505489c06459d`; archive relative path: `b005_original/034.bin`
- **Exact source page or locator:** ADAC Technische Daten / Herstellerangabe — smart #5 BRABUS; original label: Grundpreis; Technische Daten; original value: 61.900 EUR current; 100/94 kWh; 475/140 kW; HSN 2320/AAF
- **Recommended action:** Preserve smart.5.brabus.awd.my2026.bev and map B002 smart.5.brabus.awd.bev to it. Treat as addendum outside the 3 admission duplicate candidates.
- **Approval consequence:** B002 candidate is not added. Existing ID stays. Dated price evidence remains under review.
- **Rejection consequence:** A duplicate BRABUS configuration remains open; no production change happens.
- **Remaining risk:** Existing canonical DE 60,900 and AT 59,600/64,000 lack accepted dated official evidence; current official DE 61,900 differs.
- **Candidate row digest (reference row, ledger_admission.digest):** `76f3b682433f68f97ae749f2745a7c6503b60ecf8bd1ca124d2857f2e4cbb83c`

### ID-SMART-PROPLUS-DISTINCT — READY_FOR_OWNER_DECISION

- **Decision ID:** `ID-SMART-PROPLUS-DISTINCT`
- **Vehicle:** smart #5 Pro+ (MY 2026, market DE/AT) — canonical `smart.5.pro-plus.rwd.bev`
- **Decision category:** SMART_DUPLICATE_MAPPING; human approval status: **PENDING**
- **Current situation:** `duplicate_conclusion` = B002 Pro+ candidate; admission duplicate rule flags collision with smart.5.pro.rwd.my2026.bev because "+" is stripped in key() ; identity verification: CONFIRMED_DISTINCT_RESEARCH_LEVEL; existing hold: duplicate-key normalization defect in admission key(); no rule change in this PR
- **Proposed correction:** confirm distinct configuration; keep smart.5.pro-plus.rwd.bev; do not merge with Pro; required action: Owner confirms Pro+ remains distinct. Track the "+" normalization defect for a separate OpenCode admission-rule change.
- **Evidence:** ADAC autokatalog smart #5 Pro+ (page 339568); sha256: `791ba0b5a4648c63ca00442d131ac52ec7446f525c1ccc7371f580fafcf9237e`; archive relative path: `b005_original/030.bin`
- **Exact source page or locator:** ADAC Technische Daten / Herstellerangabe — smart #5 Pro+; original label: Grundpreis; Technische Daten; original value: 51.400 EUR; 100/94 kWh NCM; 267/85 kW; 2260 kg; HSN 2320/AAH
- **Recommended action:** Keep candidate smart.5.pro-plus.rwd.bev distinct from Pro. Do not merge. Do not change admission rules in this research branch.
- **Approval consequence:** Pro+ stays a separate configuration; Pro remains mapped to existing my2026 row. No collision merge happens.
- **Rejection consequence:** A false duplicate merge would lose the Pro+ trim; keep pending until owner decides.
- **Remaining risk:** Admission duplicate check still treats "Pro+" as "Pro" until a separate rule fix; this PR cannot change admission code.
- **Candidate row digest (reference row, ledger_admission.digest):** `147561574c3d51b7a01a3de19abdddce27bfbd51f3c263bfc330e7156ae6b5df`


## Group B — XPENG G9L (6 decisions)

XPENG G9L conflated identity. The original `xpeng.g9l.standard.rwd.my2026.bev` ID stays quarantined. Three official variant IDs already exist. No automatic migration. Observations 1151, 1152, 1153, notice 702 and the EUR 74,600 vs 75,600 conflict are handled separately.

### ID-G9L-QUARANTINE — READY_FOR_OWNER_DECISION

- **Decision ID:** `ID-G9L-QUARANTINE`
- **Vehicle:** XPeng G9L Standard (MY 2026, market AT/DE) — canonical `xpeng.g9l.standard.rwd.my2026.bev`
- **Decision category:** XPENG_G9L; human approval status: **PENDING**
- **Current situation:** `identity_status` = RESOLVED_CONFIGURATION in reference HEAD with quarantine notice 716; conflates RWD and AWD specifications ; identity verification: CONFLATED_IDENTITY_QUARANTINED; existing hold: quarantine notice 716; identity_status RESOLVED_CONFIGURATION in reference DB
- **Proposed correction:** preserve xpeng.g9l.standard.rwd.my2026.bev as quarantined; no automatic migration; do not delete or reassign the ID; required action: Owner confirms the original conflated ID stays quarantined and is not deleted or auto-migrated. Supported observations may map only through separate owner decisions.
- **Evidence:** TERMINUS-B005-S005 — XPENG G9L Technische Daten & Preisliste (AT) PDF; sha256: `18624cfe41f1241b12745763e51245bd2ae60242e0874142806b2e8ae38ea2c7`; archive relative path: `b005_supplemental/005.bin`
- **Exact source page or locator:** Technische Daten & Preisliste_XPENG G9L — table columns Performance Ultra 6-seat / Long Range Ultra 7-seat / Performance Ultra 7-seat; original label: Preis / Technische Daten — variant columns; original value: Long Range Ultra 7-seat RWD: EUR 74.600, 270/110 kW, 21.1 kWh/100km, 2700/2725 kg, GVW 3300 kg; Performance Ultra 6-seat AWD: EUR 85.600, 430/160 kW, 22.5 kWh/100km, 2760/2785 kg, GVW 3360 kg; Performance Ultra 7-seat AWD: EUR 79.600, 430/160 kW, 22.5 kWh/100km, 2800/2825 kg, GVW 3400 kg
- **Recommended action:** Preserve the ID as quarantined. Map supported evidence only to the three existing official variant IDs. Do not use G9L to validate ordinary G9 rows.
- **Approval consequence:** Original ID stays visible as quarantined. No calculation/admission uses it. The three official variant IDs remain the only mapping targets.
- **Rejection consequence:** The conflated row stays in the active identity set and keeps wrong RWD/AWD technical values.
- **Remaining risk:** Row still holds AT 86,600 (obs 1152), DE 79,600 (obs 1306), WLTP 22.5 and range 553 until separate decisions are applied.
- **Candidate row digest (reference row, ledger_admission.digest):** `06d4b7f90d05b1506bf0c15387fcd4960689da8a4f50eb12717e19425776e41d`

### ID-G9L-OBS-1151 — READY_FOR_OWNER_DECISION

- **Decision ID:** `ID-G9L-OBS-1151`
- **Vehicle:** XPeng G9L RWD Long Range Ultra (7-seater) (MY 2026, market AT) — canonical `xpeng.g9l.2026-launch.rwd-long-range-ultra-7-seater.my2026.bev`; existing canonical `xpeng.g9l.2026-launch.rwd-long-range-ultra-7-seater.my2026.bev`
- **Decision category:** XPENG_G9L; human approval status: **PENDING**
- **Current situation:** `market_observations.AT.price_value` = 75600 EUR; identity verification: RESOLVED_VARIANT_ID; existing hold: observation 1151 is from German newsroom construction; quarantine notices 530/531/702 on row
- **Proposed correction:** 74600 EUR; required action: Replace AT observation 1151 (75,600, German-derived AT conversion, price_date 2026-10-12) with official AT PDF price 74,600, or clear it as unverified. Keep DE observation 1150 as DE evidence only.
- **Evidence:** TERMINUS-B005-S005 — XPENG G9L Technische Daten & Preisliste (AT) PDF; sha256: `18624cfe41f1241b12745763e51245bd2ae60242e0874142806b2e8ae38ea2c7`; archive relative path: `b005_supplemental/005.bin`
- **Exact source page or locator:** Technische Daten & Preisliste_XPENG G9L — table columns Performance Ultra 6-seat / Long Range Ultra 7-seat / Performance Ultra 7-seat; original label: Preis / Technische Daten — variant columns; original value: Long Range Ultra 7-seat RWD: EUR 74.600, 270/110 kW, 21.1 kWh/100km, 2700/2725 kg, GVW 3300 kg; Performance Ultra 6-seat AWD: EUR 85.600, 430/160 kW, 22.5 kWh/100km, 2760/2785 kg, GVW 3360 kg; Performance Ultra 7-seat AWD: EUR 79.600, 430/160 kW, 22.5 kWh/100km, 2800/2825 kg, GVW 3400 kg
- **Effective date:** null (NONE_DOCUMENTED)
- **Recommended action:** Use official AT EUR 74,600 for the AT offer of Long Range Ultra 7-seat RWD. Remove 75,600 from AT use. Do not infer AT from the German price by assumption.
- **Approval consequence:** AT offer for this variant becomes EUR 74,600 with official PDF source; AT effective date still needs documentation before admission.
- **Rejection consequence:** AT observation remains EUR 75,600 from a German-source construction and conflicts with the official AT PDF.
- **Remaining risk:** Official PDF price has no documented effective date; admission requires ISO price_date and complete row evidence, including AT own weight.
- **Candidate row digest (reference row, ledger_admission.digest):** `d5e30c6fa3449352f652ef577531efb2237fedd8e9afd27b07621f54754cff0c`

### ID-G9L-OBS-1152 — READY_FOR_OWNER_DECISION

- **Decision ID:** `ID-G9L-OBS-1152`
- **Vehicle:** XPeng G9L Standard (MY 2026, market AT) — canonical `xpeng.g9l.standard.rwd.my2026.bev`
- **Decision category:** XPENG_G9L; human approval status: **PENDING**
- **Current situation:** `market_observations.AT.price_value` = 86600 EUR; identity verification: UNSUPPORTED_STANDARD_TRIM; existing hold: quarantine notice 716; observation 1152 price_date 2026-12-05; source NEXUS #193
- **Proposed correction:** null EUR; required action: Reject observation 1152 (EUR 86,600, NEXUS #193). No Standard trim exists in Europe. Do not migrate this offer to a variant.
- **Evidence:** TERMINUS-B005-S005 — XPENG G9L Technische Daten & Preisliste (AT) PDF; sha256: `18624cfe41f1241b12745763e51245bd2ae60242e0874142806b2e8ae38ea2c7`; archive relative path: `b005_supplemental/005.bin`
- **Exact source page or locator:** Technische Daten & Preisliste_XPENG G9L — table columns Performance Ultra 6-seat / Long Range Ultra 7-seat / Performance Ultra 7-seat; original label: Preis / Technische Daten — variant columns; original value: Long Range Ultra 7-seat RWD: EUR 74.600, 270/110 kW, 21.1 kWh/100km, 2700/2725 kg, GVW 3300 kg; Performance Ultra 6-seat AWD: EUR 85.600, 430/160 kW, 22.5 kWh/100km, 2760/2785 kg, GVW 3360 kg; Performance Ultra 7-seat AWD: EUR 79.600, 430/160 kW, 22.5 kWh/100km, 2800/2825 kg, GVW 3400 kg
- **Effective date:** null (NONE_DOCUMENTED)
- **Recommended action:** Remove or quarantine the AT 86,600 Standard observation. Keep the ID preserved as quarantined per ID-G9L-QUARANTINE. Map only documented variant evidence through separate decisions.
- **Approval consequence:** Unsupported AT 86,600 is not used; original ID remains quarantined; no variant receives this price.
- **Rejection consequence:** An unsupported Standard row keeps a phantom AT offer in the reference database.
- **Remaining risk:** DE observation 1306 (EUR 79,600) also sits on the conflated row; it matches the Performance Ultra 7-seat AWD price and needs a separate mapping decision.
- **Candidate row digest (reference row, ledger_admission.digest):** `06d4b7f90d05b1506bf0c15387fcd4960689da8a4f50eb12717e19425776e41d`

### ID-G9L-OBS-1153 — DUPLICATE_OBSERVATION

- **Decision ID:** `ID-G9L-OBS-1153`
- **Vehicle:** XPeng G9L Long Range 2WD 7-seat Ultra (MY null, market AT) — canonical `xpeng.g9l.long-range-2wd-7-seat-ultra.rwd.bev`; existing canonical `xpeng.g9l.2026-launch.rwd-long-range-ultra-7-seater.my2026.bev`
- **Decision category:** XPENG_G9L; human approval status: **PENDING**
- **Current situation:** `market_observations.AT.price_value` = 75600 EUR; identity verification: DUPLICATE_VARIANT_ROW; existing hold: duplicate row identity_status UNRESOLVED_OBSERVATION; observation 1153 price_basis "Austrian indicative purchase price (Kaufpreis/UVP)", price_date 2026-11-22, source candidate JSON
- **Proposed correction:** null EUR; required action: Treat observation 1153 as a duplicate of the Long Range Ultra 7-seat RWD variant. Redirect only after owner approval; record official AT price 74,600 for the existing variant. Do not count 75,600 as a second price observation.
- **Evidence:** TERMINUS-B005-S005 — XPENG G9L Technische Daten & Preisliste (AT) PDF; sha256: `18624cfe41f1241b12745763e51245bd2ae60242e0874142806b2e8ae38ea2c7`; archive relative path: `b005_supplemental/005.bin`
- **Exact source page or locator:** Technische Daten & Preisliste_XPENG G9L — table columns Performance Ultra 6-seat / Long Range Ultra 7-seat / Performance Ultra 7-seat; original label: Preis / Technische Daten — variant columns; original value: Long Range Ultra 7-seat RWD: EUR 74.600, 270/110 kW, 21.1 kWh/100km, 2700/2725 kg, GVW 3300 kg; Performance Ultra 6-seat AWD: EUR 85.600, 430/160 kW, 22.5 kWh/100km, 2760/2785 kg, GVW 3360 kg; Performance Ultra 7-seat AWD: EUR 79.600, 430/160 kW, 22.5 kWh/100km, 2800/2825 kg, GVW 3400 kg
- **Effective date:** null (NONE_DOCUMENTED)
- **Recommended action:** Resolve duplicate row into existing xpeng.g9l.2026-launch.rwd-long-range-ultra-7-seater.my2026.bev. Use official AT 74,600. Do not auto-migrate.
- **Approval consequence:** Duplicate AT 75,600 candidate and duplicate row are retired or linked; one canonical variant holds the official price.
- **Rejection consequence:** Two AT prices (75,600 and 74,600) remain for the same variant across duplicate rows.
- **Remaining risk:** Duplicate row also carries DE 79,600 (obs 1307, NEXUS-301) which may belong to another variant; separate review needed.
- **Candidate row digest (reference row, ledger_admission.digest):** `08b5efffc8c242f1c257244df4bb9f141f80358ef89b2d12b59cdfcab1ffda0b`

### ID-G9L-NOTICE-702 — DUPLICATE_OBSERVATION

- **Decision ID:** `ID-G9L-NOTICE-702`
- **Vehicle:** XPeng G9L Long Range 2WD 7-seat Ultra (MY null, market AT/DE) — canonical `xpeng.g9l.long-range-2wd-7-seat-ultra.rwd.bev`; existing canonical `xpeng.g9l.2026-launch.rwd-long-range-ultra-7-seater.my2026.bev`
- **Decision category:** XPENG_G9L; human approval status: **PENDING**
- **Current situation:** `quarantine_notice.702` = Notice 702 on rwd-long-range-ultra row: "duplicate of xpeng.g9l.long-range-2wd-7-seat-ultra.rwd.bev (same variant)" ; identity verification: DUPLICATE_VARIANT_ROW; existing hold: quarantine notice 702 (source R-INT-105) on rwd-long-range-ultra row; duplicate row has identity_status UNRESOLVED_OBSERVATION
- **Proposed correction:** resolve duplicate in favor of existing official variant xpeng.g9l.2026-launch.rwd-long-range-ultra-7-seater.my2026.bev; retire duplicate row only after owner approval; required action: Owner confirms notice 702 resolution. Retire or redirect the duplicate row to the existing official variant. Do not auto-migrate.
- **Evidence:** TERMINUS-B005-S005 — XPENG G9L Technische Daten & Preisliste (AT) PDF; sha256: `18624cfe41f1241b12745763e51245bd2ae60242e0874142806b2e8ae38ea2c7`; archive relative path: `b005_supplemental/005.bin`
- **Exact source page or locator:** Technische Daten & Preisliste_XPENG G9L — table columns Performance Ultra 6-seat / Long Range Ultra 7-seat / Performance Ultra 7-seat; original label: Preis / Technische Daten — variant columns; original value: Long Range Ultra 7-seat RWD: EUR 74.600, 270/110 kW, 21.1 kWh/100km, 2700/2725 kg, GVW 3300 kg; Performance Ultra 6-seat AWD: EUR 85.600, 430/160 kW, 22.5 kWh/100km, 2760/2785 kg, GVW 3360 kg; Performance Ultra 7-seat AWD: EUR 79.600, 430/160 kW, 22.5 kWh/100km, 2800/2825 kg, GVW 3400 kg
- **Recommended action:** Close notice 702 by mapping the duplicate row to the existing Long Range Ultra 7-seat RWD variant. Keep the original Standard ID quarantined.
- **Approval consequence:** Duplicate row and notice 702 are closed by an explicit mapping; no automatic data migration occurs.
- **Rejection consequence:** Notice 702 stays open and two rows remain for the same variant.
- **Remaining risk:** Duplicate row carries DE 79,600 and an indicative AT price; both need cleanup after mapping.
- **Candidate row digest (reference row, ledger_admission.digest):** `08b5efffc8c242f1c257244df4bb9f141f80358ef89b2d12b59cdfcab1ffda0b`

### ID-G9L-PRICE-74600-VS-75600 — READY_FOR_OWNER_DECISION

- **Decision ID:** `ID-G9L-PRICE-74600-VS-75600`
- **Vehicle:** XPeng G9L RWD Long Range Ultra (7-seater) (MY 2026, market AT) — canonical `xpeng.g9l.2026-launch.rwd-long-range-ultra-7-seater.my2026.bev`; existing canonical `xpeng.g9l.2026-launch.rwd-long-range-ultra-7-seater.my2026.bev`
- **Decision category:** XPENG_G9L; human approval status: **PENDING**
- **Current situation:** `market_observations.AT.price_value` = 75600 EUR; identity verification: RESOLVED_VARIANT_ID; existing hold: observations 1151 and 1153 both use 75,600; notice 702; German newsroom source R-INT-010:c9a0615:xpeng-europe-b003:g9l-newsroom-de-2026-10-12
- **Proposed correction:** 74600 EUR; required action: Owner resolves the AT price conflict in favor of the official AT PDF EUR 74,600. Reject the EUR 75,600 German-derived construction for AT. Keep DE EUR 74,600 as DE evidence only.
- **Evidence:** TERMINUS-B005-S005 — XPENG G9L Technische Daten & Preisliste (AT) PDF; sha256: `18624cfe41f1241b12745763e51245bd2ae60242e0874142806b2e8ae38ea2c7`; archive relative path: `b005_supplemental/005.bin`
- **Exact source page or locator:** Technische Daten & Preisliste_XPENG G9L — table columns Performance Ultra 6-seat / Long Range Ultra 7-seat / Performance Ultra 7-seat; original label: Preis / Technische Daten — variant columns; original value: Long Range Ultra 7-seat RWD: EUR 74.600, 270/110 kW, 21.1 kWh/100km, 2700/2725 kg, GVW 3300 kg; Performance Ultra 6-seat AWD: EUR 85.600, 430/160 kW, 22.5 kWh/100km, 2760/2785 kg, GVW 3360 kg; Performance Ultra 7-seat AWD: EUR 79.600, 430/160 kW, 22.5 kWh/100km, 2800/2825 kg, GVW 3400 kg
- **Effective date:** null (NONE_DOCUMENTED)
- **Recommended action:** Accept official AT EUR 74,600. Reject 75,600 as an AT list price. Record that source hierarchy is official AT PDF over German newsroom-derived AT conversion.
- **Approval consequence:** Single official AT price observation for Long Range Ultra 7-seat RWD is EUR 74,600; admission still needs documented effective date and complete evidence.
- **Rejection consequence:** Conflicting AT prices 75,600 and 74,600 remain and the unsupported value may be used for AT.
- **Remaining risk:** Official AT PDF does not state an effective date; EUR 74,600 cannot silently become an approved dated offer.
- **Candidate row digest (reference row, ledger_admission.digest):** `d5e30c6fa3449352f652ef577531efb2237fedd8e9afd27b07621f54754cff0c`


## Group C — XPENG Austrian offers (4 decisions)

Source re-attribution of four AT offers (observations 1302–1305) from German NEXUS-301 sources to official Austrian XPENG configurator sources. Values are identical and supported by official AT pages. Source re-attribution is NOT admission approval: AT own weight, generation and ISO dates remain open.

### PR-XPENG-AT-1302 — READY_FOR_OWNER_DECISION

- **Decision ID:** `PR-XPENG-AT-1302`
- **Vehicle:** XPeng G6 AWD Performance (MY 2026, market AT) — canonical `xpeng.g6.oct-2026-facelift.awd-performance.my2026.bev`; existing canonical `xpeng.g6.oct-2026-facelift.awd-performance.my2026.bev`
- **Decision category:** XPENG_AT_PRICE_REATTRIBUTION; human approval status: **PENDING**
- **Current situation:** `market_observations.AT.source_id` = observation 1302 AT EUR 51600 cites German source NEXUS-301:g6-de-2026-10 for AT EUR; identity verification: EXACT_TRIM_AND_AT_CONFIGURATOR_MATCH; existing hold: quarantine notice 709/710/711/712 family: AT gross offer cites DE-dated NEXUS-301 source; AT price unverified
- **Proposed correction:** re-attribute AT offer to official AT source TERMINUS-B005-S003; value remains EUR 51600 EUR; required action: Owner approves re-attribution of the AT offer source from NEXUS-301 German source to TERMINUS-B005-S003 (official XPENG Österreich configurator, sha256 2e8170309b544a18). This is source re-attribution only, not admission approval.
- **Evidence:** TERMINUS-B005-S003 — XPENG Österreich configurator (G9); sha256: `2e8170309b544a188783992be31bd45e250d41a2fc98ab7e1449263822603283`; archive relative path: `b005_supplemental/003.bin`
- **Exact source page or locator:** Official XPENG Österreich configurator; observed price text "AWD Performance EUR 51.600"; observation id 1302; original label: AT configurator model price; original value: AWD Performance EUR 51.600
- **Effective date:** Stand: Oktober 2026 (UNSPECIFIED_STRING)
- **Recommended action:** Keep the German NEXUS-301 offer as DE evidence only. Re-attribute the AT offer to the official AT configurator because the official AT page shows the same exact trim and price EUR 51600. Do not transfer a German price by assumption.
- **Approval consequence:** AT offer source becomes the official AT configurator; the exact value is supported. Admission still requires a complete row (AT own weight, generation, ISO price date, full assertions).
- **Rejection consequence:** AT offer keeps a German source and remains quarantined; value is not usable for AT admission.
- **Remaining risk:** The official AT price is proven, but the row is not admission-ready: AT own weight, generation, effective-date ISO format and other admission conditions remain open.
- **Candidate row digest (reference row, ledger_admission.digest):** `c5555a73b8e1950b86197016427290d5b1432061bcd90f45aec7161f6a37cfc2`

### PR-XPENG-AT-1303 — READY_FOR_OWNER_DECISION

- **Decision ID:** `PR-XPENG-AT-1303`
- **Vehicle:** XPeng G6 Long Range (MY 2026, market AT) — canonical `xpeng.g6.oct-2026-facelift.rwd-long-range.my2026.bev`; existing canonical `xpeng.g6.oct-2026-facelift.rwd-long-range.my2026.bev`
- **Decision category:** XPENG_AT_PRICE_REATTRIBUTION; human approval status: **PENDING**
- **Current situation:** `market_observations.AT.source_id` = observation 1303 AT EUR 47600 cites German source NEXUS-301:g6-de-2026-10 for AT EUR; identity verification: EXACT_TRIM_AND_AT_CONFIGURATOR_MATCH; existing hold: quarantine notice 709/710/711/712 family: AT gross offer cites DE-dated NEXUS-301 source; AT price unverified
- **Proposed correction:** re-attribute AT offer to official AT source TERMINUS-B005-S003; value remains EUR 47600 EUR; required action: Owner approves re-attribution of the AT offer source from NEXUS-301 German source to TERMINUS-B005-S003 (official XPENG Österreich configurator, sha256 2e8170309b544a18). This is source re-attribution only, not admission approval.
- **Evidence:** TERMINUS-B005-S003 — XPENG Österreich configurator (G9); sha256: `2e8170309b544a188783992be31bd45e250d41a2fc98ab7e1449263822603283`; archive relative path: `b005_supplemental/003.bin`
- **Exact source page or locator:** Official XPENG Österreich configurator; observed price text "RWD Long Range EUR 47.600"; observation id 1303; original label: AT configurator model price; original value: RWD Long Range EUR 47.600
- **Effective date:** Stand: Oktober 2026 (UNSPECIFIED_STRING)
- **Recommended action:** Keep the German NEXUS-301 offer as DE evidence only. Re-attribute the AT offer to the official AT configurator because the official AT page shows the same exact trim and price EUR 47600. Do not transfer a German price by assumption.
- **Approval consequence:** AT offer source becomes the official AT configurator; the exact value is supported. Admission still requires a complete row (AT own weight, generation, ISO price date, full assertions).
- **Rejection consequence:** AT offer keeps a German source and remains quarantined; value is not usable for AT admission.
- **Remaining risk:** The official AT price is proven, but the row is not admission-ready: AT own weight, generation, effective-date ISO format and other admission conditions remain open.
- **Candidate row digest (reference row, ledger_admission.digest):** `b1c3e9e5c986a3dc44bfea12fea6e9c1b1d3bd0e12325eceedf3fae4a1688624`

### PR-XPENG-AT-1304 — READY_FOR_OWNER_DECISION

- **Decision ID:** `PR-XPENG-AT-1304`
- **Vehicle:** XPeng G9 AWD Performance (MY 2026, market AT) — canonical `xpeng.g9.oct-2026-facelift.awd-performance.my2026.bev`; existing canonical `xpeng.g9.oct-2026-facelift.awd-performance.my2026.bev`
- **Decision category:** XPENG_AT_PRICE_REATTRIBUTION; human approval status: **PENDING**
- **Current situation:** `market_observations.AT.source_id` = observation 1304 AT EUR 72600 cites German source NEXUS-301:g9-de-2026-10 for AT EUR; identity verification: EXACT_TRIM_AND_AT_CONFIGURATOR_MATCH; existing hold: quarantine notice 709/710/711/712 family: AT gross offer cites DE-dated NEXUS-301 source; AT price unverified
- **Proposed correction:** re-attribute AT offer to official AT source TERMINUS-B005-S004; value remains EUR 72600 EUR; required action: Owner approves re-attribution of the AT offer source from NEXUS-301 German source to TERMINUS-B005-S004 (official XPENG Österreich configurator, sha256 970c31f16c1c03bc). This is source re-attribution only, not admission approval.
- **Evidence:** TERMINUS-B005-S004 — XPENG Österreich configurator (G9); sha256: `970c31f16c1c03bc1e459bb5ca3e95306a6a0f05007ba623a4bfeb01c0644a4d`; archive relative path: `b005_supplemental/004.bin`
- **Exact source page or locator:** Official XPENG Österreich configurator; observed price text "AWD Performance EUR 72.600"; observation id 1304; original label: AT configurator model price; original value: AWD Performance EUR 72.600
- **Effective date:** Stand: Oktober 2026 (UNSPECIFIED_STRING)
- **Recommended action:** Keep the German NEXUS-301 offer as DE evidence only. Re-attribute the AT offer to the official AT configurator because the official AT page shows the same exact trim and price EUR 72600. Do not transfer a German price by assumption.
- **Approval consequence:** AT offer source becomes the official AT configurator; the exact value is supported. Admission still requires a complete row (AT own weight, generation, ISO price date, full assertions).
- **Rejection consequence:** AT offer keeps a German source and remains quarantined; value is not usable for AT admission.
- **Remaining risk:** The official AT price is proven, but the row is not admission-ready: AT own weight, generation, effective-date ISO format and other admission conditions remain open.
- **Candidate row digest (reference row, ledger_admission.digest):** `730879e308d5fe089bf8a6b8b7621b1cc03db1165aa1e30ac0c64875f3808037`

### PR-XPENG-AT-1305 — READY_FOR_OWNER_DECISION

- **Decision ID:** `PR-XPENG-AT-1305`
- **Vehicle:** XPeng G9 Long Range (MY 2026, market AT) — canonical `xpeng.g9.oct-2026-facelift.rwd-long-range.my2026.bev`; existing canonical `xpeng.g9.oct-2026-facelift.rwd-long-range.my2026.bev`
- **Decision category:** XPENG_AT_PRICE_REATTRIBUTION; human approval status: **PENDING**
- **Current situation:** `market_observations.AT.source_id` = observation 1305 AT EUR 63600 cites German source NEXUS-301:g9-de-2026-10 for AT EUR; identity verification: EXACT_TRIM_AND_AT_CONFIGURATOR_MATCH; existing hold: quarantine notice 709/710/711/712 family: AT gross offer cites DE-dated NEXUS-301 source; AT price unverified
- **Proposed correction:** re-attribute AT offer to official AT source TERMINUS-B005-S004; value remains EUR 63600 EUR; required action: Owner approves re-attribution of the AT offer source from NEXUS-301 German source to TERMINUS-B005-S004 (official XPENG Österreich configurator, sha256 970c31f16c1c03bc). This is source re-attribution only, not admission approval.
- **Evidence:** TERMINUS-B005-S004 — XPENG Österreich configurator (G9); sha256: `970c31f16c1c03bc1e459bb5ca3e95306a6a0f05007ba623a4bfeb01c0644a4d`; archive relative path: `b005_supplemental/004.bin`
- **Exact source page or locator:** Official XPENG Österreich configurator; observed price text "RWD Long Range EUR 63.600"; observation id 1305; original label: AT configurator model price; original value: RWD Long Range EUR 63.600
- **Effective date:** Stand: Oktober 2026 (UNSPECIFIED_STRING)
- **Recommended action:** Keep the German NEXUS-301 offer as DE evidence only. Re-attribute the AT offer to the official AT configurator because the official AT page shows the same exact trim and price EUR 63600. Do not transfer a German price by assumption.
- **Approval consequence:** AT offer source becomes the official AT configurator; the exact value is supported. Admission still requires a complete row (AT own weight, generation, ISO price date, full assertions).
- **Rejection consequence:** AT offer keeps a German source and remains quarantined; value is not usable for AT admission.
- **Remaining risk:** The official AT price is proven, but the row is not admission-ready: AT own weight, generation, effective-date ISO format and other admission conditions remain open.
- **Candidate row digest (reference row, ledger_admission.digest):** `d8f3517e18de75a7a061cef6fe228d614b3c4e3a7b903aca440e3866f4b8b7d7`


## Group D — Renault WLTP (2 decisions)

Renault WLTP corrections from ADAC exact-variant single values. No averaging across publication sources.

### TECH-RENAULT-WLTP-ADVANCE — READY_FOR_OWNER_DECISION

- **Decision ID:** `TECH-RENAULT-WLTP-ADVANCE`
- **Vehicle:** Renault R4 E-Tech 52 kWh Advance (MY 2026, market DE) — canonical `renault.r4-e-tech.52-kwh.advance.bev`; existing canonical `renault.r4-e-tech.52-kwh.advance.bev`
- **Decision category:** RENAULT_WLTP; human approval status: **PENDING**
- **Current situation:** `specs.wltp_consumption_kwh_100km` = 14.8 kWh/100km; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: identity_status=UNRESOLVED_OBSERVATION; generation null; row held in research
- **Proposed correction:** 14.9 kWh/100km; required action: Owner approves correction of specs.wltp_consumption_kwh_100km from 14.8 to 14.9 using the ADAC exact-variant single value. Do not average cross-source values.
- **Evidence:** ADAC autokatalog Renault 4 E-Tech 52 kWh Advance (page 348051); sha256: `75c8ed50b99734f6951f7544521aee14c88d9b38719a792c7187cbaaf2cfb3ec`; archive relative path: `b005_original/018.bin`
- **Exact source page or locator:** ADAC Technische Daten — Verbrauch kombiniert (WLTP), exact variant page; wheel size 195/60 R18; original label: Verbrauch kombiniert (WLTP); original value: Verbrauch kombiniert (WLTP): 14.9 kWh/100km (single value; 195/60 R18)
- **Effective date:** null (NONE_DOCUMENTED)
- **Recommended action:** Adopt 14.9 kWh/100km for the exact variant. ADAC current DE exact-variant page is the primary source hierarchy for this field. Cross-source values (Renault DE 14.04.2026 weighted, AT 16.10.2026 15.1, global 07.10.2026) are recorded but not averaged.
- **Approval consequence:** Field becomes 14.9 kWh/100km and the WLTP assertion is replaced with the exact-variant value; row admission still needs generation, AT own weight and other fields.
- **Rejection consequence:** Inventory keeps 14.8 kWh/100km, which differs from the current ADAC exact-variant page.
- **Remaining risk:** ADAC page retrieved 2026-12-17 has no effective date; other sources report different cycle/publication values; equipment (canvas roof and mass/CwA) explains the variant difference, so no averaging is valid.
- **Candidate row digest (reference row, ledger_admission.digest):** `ca774454256ab8d5d8450078c70df599179e78b3c38f1f9d05d6ef57817273eb`

### TECH-RENAULT-WLTP-ICONIC — READY_FOR_OWNER_DECISION

- **Decision ID:** `TECH-RENAULT-WLTP-ICONIC`
- **Vehicle:** Renault R4 E-Tech 52 kWh Iconic plein sud (MY 2026, market DE) — canonical `renault.r4-e-tech.52-kwh.iconic-plein-sud.bev`; existing canonical `renault.r4-e-tech.52-kwh.iconic-plein-sud.bev`
- **Decision category:** RENAULT_WLTP; human approval status: **PENDING**
- **Current situation:** `specs.wltp_consumption_kwh_100km` = 14.9 kWh/100km; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: identity_status=UNRESOLVED_OBSERVATION; generation null; row held in research
- **Proposed correction:** 15.6 kWh/100km; required action: Owner approves correction of specs.wltp_consumption_kwh_100km from 14.9 to 15.6 using the ADAC exact-variant single value. Do not average cross-source values.
- **Evidence:** ADAC autokatalog Renault 4 E-Tech 52 kWh Iconic plein sud (page 350728); sha256: `7d66e3bf13bf7f7288cede0385eb33b9dedfbcd827bb466491590372a946b60a`; archive relative path: `b005_original/019.bin`
- **Exact source page or locator:** ADAC Technische Daten — Verbrauch kombiniert (WLTP), exact variant page; wheel size 195/60 R18; original label: Verbrauch kombiniert (WLTP); original value: Verbrauch kombiniert (WLTP): 15.6 kWh/100km (single value; 195/60 R18)
- **Effective date:** null (NONE_DOCUMENTED)
- **Recommended action:** Adopt 15.6 kWh/100km for the exact variant. ADAC current DE exact-variant page is the primary source hierarchy for this field. Cross-source values (Renault DE 14.04.2026 weighted, AT 16.10.2026 15.1, global 07.10.2026) are recorded but not averaged.
- **Approval consequence:** Field becomes 15.6 kWh/100km and the WLTP assertion is replaced with the exact-variant value; row admission still needs generation, AT own weight and other fields.
- **Rejection consequence:** Inventory keeps 14.9 kWh/100km, which differs from the current ADAC exact-variant page.
- **Remaining risk:** ADAC page retrieved 2026-12-17 has no effective date; other sources report different cycle/publication values; equipment (canvas roof and mass/CwA) explains the variant difference, so no averaging is valid.
- **Candidate row digest (reference row, ledger_admission.digest):** `9709060ffa26925aaf65577d8dc19498027d32908f254e78a72801df89fc037e`


## Group E — Smart price attribution (6 decisions)

Smart price attribution. Do not recommend production approval for unsupported dealer prices. Dealer Pappas (Stand 07/2026), promotional 41,790 and historical 49,000/45,900 are separated from official OEM evidence.

### PRICE-SMART-AT-44600-PRO — RESEARCH_ONLY

- **Decision ID:** `PRICE-SMART-AT-44600-PRO`
- **Vehicle:** smart #5 Pro (MY 2026, market AT) — canonical `smart.5.pro.rwd.my2026.bev`; existing canonical `smart.5.pro.rwd.my2026.bev`
- **Decision category:** SMART_PRICE_ATTRIBUTION; human approval status: **PENDING**
- **Current situation:** `market_observations.AT.price_value` = 44600 EUR; identity verification: DEALER_PAGE_IDENTIFIES_PRO_MY2026; existing hold: SMART_5_PRO_DE_PRICE_CONFLICT; AT observation 1203; dealer page only (Stand 07/2026)
- **Proposed correction:** 44600 EUR; required action: Owner keeps EUR 44,600 as a research-only AT Pro dealer candidate. Do not approve it as an official OEM/importer gross list price. Obtain an official OEM AT price list for production approval.
- **Evidence:** TERMINUS-B005-S010 — smart #5 price evidence (authorized Austrian dealer Pappas (not OEM/importer price list)); sha256: `e1ec982bef2e5f31340e959097c50573c24b7d93d705833027723a03591d5c00`; archive relative path: `b005_supplemental/010.bin`
- **Exact source page or locator:** Authorized dealer page pappas.at — smart #5 Pro card; Stand 07/2026; original label: Bruttopreis; original value: 44.600,00 €
- **Effective date:** 2026-07 (MONTH)
- **Recommended action:** Record EUR 44,600 as current authorized dealer candidate for Pro (76/74.4 kWh, 250/78 kW, RWD). Do not recommend production approval for this dealer price.
- **Approval consequence:** Only research-only status is approved; production admission remains blocked until an official OEM/importer AT gross list price is preserved.
- **Rejection consequence:** Dealer candidate is not recorded; the official AT Pro price gap remains open.
- **Remaining risk:** Pappas is an authorized dealer, not OEM/importer. Date precision is month only (Stand 07/2026).
- **Candidate row digest (reference row, ledger_admission.digest):** `b3e270db9a813131a6894ff5a9668bcaa48a99a441092215eb55a05d0739a020`

### PRICE-SMART-AT-49600-MISASSIGNED — READY_FOR_OWNER_DECISION

- **Decision ID:** `PRICE-SMART-AT-49600-MISASSIGNED`
- **Vehicle:** smart #5 Pro (MY 2026, market AT) — canonical `smart.5.pro.rwd.my2026.bev`; existing canonical `smart.5.pro-plus.rwd.bev`
- **Decision category:** SMART_PRICE_ATTRIBUTION; human approval status: **PENDING**
- **Current situation:** `market_observations.AT.price_value` = 49600 EUR; identity verification: MISASSIGNED_TO_PRO; CORRECT_TRIM_IS_PRO_PLUS; existing hold: observation 1204 sits on Pro row; SMART_5_PRO_DE_PRICE_CONFLICT; dealer page only
- **Proposed correction:** 49600 EUR; required action: Owner approves removal of EUR 49,600 from Pro AT observation 1204 and reassigns it as a research-only Pro+ dealer candidate (100 kWh, 267 kW, RWD). Do not approve production.
- **Evidence:** TERMINUS-B005-S010 — smart #5 price evidence (authorized Austrian dealer Pappas (not OEM/importer price list)); sha256: `e1ec982bef2e5f31340e959097c50573c24b7d93d705833027723a03591d5c00`; archive relative path: `b005_supplemental/010.bin`
- **Exact source page or locator:** Authorized dealer page pappas.at — smart #5 Pro+ card; Stand 07/2026; original label: Bruttopreis; original value: 49.600,00 €
- **Effective date:** 2026-07 (MONTH)
- **Recommended action:** Correct the commercial trim attribution: EUR 49,600 belongs to Pro+ (100/94 kWh, 267/85 kW, RWD), not Pro. Keep it research-only for Pro+ pending official OEM/importer AT price.
- **Approval consequence:** Pro AT row no longer carries a Pro+ price; Pro+ research record holds EUR 49,600 dealer candidate; no production approval.
- **Rejection consequence:** A Pro+ price remains wrongly attached to Pro, keeping the Pro price conflict alive.
- **Remaining risk:** Dealer source and month-only date; Pro+ official AT OEM price still missing.
- **Candidate row digest (reference row, ledger_admission.digest):** `b3e270db9a813131a6894ff5a9668bcaa48a99a441092215eb55a05d0739a020`

### PRICE-SMART-AT-41790-PROMO — READY_FOR_OWNER_DECISION

- **Decision ID:** `PRICE-SMART-AT-41790-PROMO`
- **Vehicle:** smart #5 Pro (MY 2026, market AT) — canonical `smart.5.pro.rwd.my2026.bev`; existing canonical `smart.5.pro.rwd.my2026.bev`
- **Decision category:** SMART_PRICE_ATTRIBUTION; human approval status: **PENDING**
- **Current situation:** `market_observations.AT.price_value` = 41790 EUR; identity verification: PROMOTIONAL_NO_TRIM_OR_DATE; existing hold: observation 1206 sits on Pro row; source R-INT-062:BMW_SMART_AT_PRICES
- **Proposed correction:** null EUR; required action: Owner rejects or quarantines EUR 41,790 as a list price. Page shows "Ab 41.790 €" in a financing/leasing cash-buy marketing card with no commercial trim, battery, power or date. Do not accept as gross list price.
- **Evidence:** TERMINUS-B005-S013 — smart #5 price evidence (official smart Österreich financing-and-leasing/cashbuy page (Storyblok embedded text)); sha256: `5cc9b22e9baf92a15155196fd1a7deca3e7e346c1fa408771637d7cf3c40195b`; archive relative path: `b005_supplemental/013.bin`
- **Exact source page or locator:** smart.at financing-and-leasing/cashbuy page — embedded Storyblok marketing card; original label: Ab-Preis (embedded marketing card); original value: Ab 41.790 €
- **Effective date:** null (NONE_DOCUMENTED)
- **Recommended action:** Reject as gross list price. Keep only as promotional context. If shown in research, label PROMOTIONAL_FINANCING_NOT_LIST_PRICE.
- **Approval consequence:** No list price is recorded; a promotional card no longer looks like an official gross list price.
- **Rejection consequence:** A financing "Ab" price remains represented as an AT list price for Pro.
- **Remaining risk:** Page text is only "Ab 41.790 €" in an embedded Storyblok marketing card; trim and effective date cannot be established.
- **Candidate row digest (reference row, ledger_admission.digest):** `b3e270db9a813131a6894ff5a9668bcaa48a99a441092215eb55a05d0739a020`

### PRICE-SMART-DE-51400-PROPLUS — READY_FOR_OWNER_DECISION

- **Decision ID:** `PRICE-SMART-DE-51400-PROPLUS`
- **Vehicle:** smart #5 Pro (MY 2026, market DE) — canonical `smart.5.pro.rwd.my2026.bev`; existing canonical `smart.5.pro.rwd.my2026.bev`
- **Decision category:** SMART_PRICE_ATTRIBUTION; human approval status: **PENDING**
- **Current situation:** `market_observations.DE.price_value` = 51400 EUR; identity verification: OFFICIAL_DE_PRO_PLUS_PRICE_NOT_PRO; existing hold: observation 1205 sits on Pro row; SMART_5_PRO_DE_PRICE_CONFLICT
- **Proposed correction:** 51400 EUR; required action: Owner removes EUR 51,400 from the Pro DE offer because it is the official current Pro+ DE price. Keep it as DE Pro+ reference only. Do not transfer to AT.
- **Evidence:** TERMINUS-B002-S106 — smart #5 price evidence (official smart Deutschland Line Overview (Stand 12.08.2026)); sha256: `aa1b70e37837686563eecdb63513571b1ffa5eb3595a9245534ea2c9900760c5`; archive relative path: `b005_original/106.bin`
- **Exact source page or locator:** Official smart Deutschland Line Overview PDF — Stand 12.08.2026; original label: Pro+ list price (DE); original value: Pro+ 51.400 EUR
- **Effective date:** 2026-08-12 (DAY)
- **Recommended action:** Re-attribute EUR 51,400 to Pro+ DE official price (Stand 12.08.2026). Keep the Pro DE conflict hold until a valid current Pro DE price is established.
- **Approval consequence:** Pro DE row no longer carries a Pro+ price; Pro+ DE reference is correct; AT remains untouched.
- **Rejection consequence:** Pro DE row keeps the Pro+ price, and the SMART_5_PRO_DE_PRICE_CONFLICT hold cannot be cleared.
- **Remaining risk:** No current official DE Pro price in hand; ended 45,900 cannot substitute for current.
- **Candidate row digest (reference row, ledger_admission.digest):** `b3e270db9a813131a6894ff5a9668bcaa48a99a441092215eb55a05d0739a020`

### PRICE-SMART-DE-45900-HISTORICAL — READY_FOR_OWNER_DECISION

- **Decision ID:** `PRICE-SMART-DE-45900-HISTORICAL`
- **Vehicle:** smart #5 Pro (MY 2026, market DE) — canonical `smart.5.pro.rwd.my2026.bev`; existing canonical `smart.5.pro.rwd.my2026.bev`
- **Decision category:** SMART_PRICE_ATTRIBUTION; human approval status: **PENDING**
- **Current situation:** `market_observations.DE.price_value` = 45900 EUR; identity verification: HISTORICAL_ENDED_OFFER; existing hold: observation 1263 on B002 candidate row; ended model window 04/25-08/26; DE launch price 28.04.2025
- **Proposed correction:** null EUR; required action: Owner keeps EUR 45,900 as historical ended DE Pro evidence only. Do not substitute it as current DE or AT price.
- **Evidence:** TERMINUS-B002-S028 — smart #5 price evidence (ADAC ended model window 04/25-08/26 and smart DE launch press release 28.04.2025); sha256: `efca39a1ad6291d78dbb9dd0b4df07e8ee55ec71d2080f8544ffa2dab019340f`; archive relative path: `b005_original/028.bin`
- **Exact source page or locator:** ADAC smart #5 Pro page 339567 — stock window 04/25-08/26; smart DE launch release 28.04.2025; original label: Grundpreis (historical); original value: 45.900 EUR (ended 08/2026)
- **Effective date:** null (MONTH)
- **Recommended action:** Mark historical/ended (ADAC window 04/25-08/26; DE launch 28.04.2025). Do not use for admission as active offer.
- **Approval consequence:** Historical offer is excluded from active admission; Pro DE current price remains unresolved.
- **Rejection consequence:** Ended 45,900 may be mistakenly used as current price.
- **Remaining risk:** Effective end is month only; same amount recurs in AT historical 49,000 context with EcoLift; no current official Pro price.
- **Candidate row digest (reference row, ledger_admission.digest):** `b3e270db9a813131a6894ff5a9668bcaa48a99a441092215eb55a05d0739a020`

### PRICE-SMART-AT-49000-HISTORICAL — READY_FOR_OWNER_DECISION

- **Decision ID:** `PRICE-SMART-AT-49000-HISTORICAL`
- **Vehicle:** smart #5 Pro (MY 2026, market AT) — canonical `smart.5.pro.rwd.my2026.bev`; existing canonical `smart.5.pro.rwd.my2026.bev`
- **Decision category:** SMART_PRICE_ATTRIBUTION; human approval status: **PENDING**
- **Current situation:** `market_observations.AT.price_value` = 49000 EUR; identity verification: HISTORICAL_LAUNCH_OFFER; existing hold: launch release 08.05.2025 with EcoLift bonus context; not current AT list price
- **Proposed correction:** null EUR; required action: Owner keeps EUR 49,000 as historical AT launch price with EcoLift context only. Do not use as current AT price.
- **Evidence:** TERMINUS-B005-S014 — smart #5 price evidence (official smart Newsroom AT launch release); sha256: `45368129a933fa6264d47d36bb53006124c595e22afe23fddf10a5223f373351`; archive relative path: `b005_supplemental/014.bin`
- **Exact source page or locator:** Official smart Newsroom AT launch release 08.05.2025; original label: launch price (AT, historical); original value: smart #5 Pro 49.000 EUR (launch, EcoLift context)
- **Effective date:** 2025-05-08 (DAY)
- **Recommended action:** Mark historical launch (08.05.2025, with EcoLift bonus context). Do not use as current AT offer.
- **Approval consequence:** Historical launch offer stays out of active admission.
- **Rejection consequence:** May 2025 launch price could be used as current AT price.
- **Remaining risk:** Launch context included an EcoLift bonus; current official OEM AT Pro gross list remains source-blocked.
- **Candidate row digest (reference row, ledger_admission.digest):** `b3e270db9a813131a6894ff5a9668bcaa48a99a441092215eb55a05d0739a020`


## Group F — Generation proposals (37 decisions)

37 generation proposals: 24 non-conditional evidence-supported proposals (READY_FOR_OWNER_DECISION) and 13 conditional proposals on unresolved identity (CONDITIONAL_DECISION). No automatic adoption.

### GEN-ZEEKR-7X-LONG-RANGE-RWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `GEN-ZEEKR-7X-LONG-RANGE-RWD-BEV`
- **Vehicle:** Zeekr 7X Long Range (MY 2026, market DE/AT) — canonical `zeekr.7x.long-range.rwd.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** gen1-2026; required action: Owner confirms proposed generation "gen1-2026" for zeekr.7x.long-range.rwd.bev. No automatic adoption. Identity evidence is at research level; owner confirmation is still pending.
- **Evidence:** TERMINUS-B005-S025 — generation proposal evidence; sha256: `acdeaca1e63a80dba2f16b9047d25c0dfa958661f53ee6f5b28d3a103624100d`; archive relative path: `b005_supplemental/025.bin`
- **Exact source page or locator:** B005 generation_mapping_proposals.json — source evidence for proposed generation; original label: generation proposal evidence; original value: gen1-2026
- **Recommended action:** gen1-2026 Proposal confidence MEDIUM. Adopt only in a later owner-approved change after checking the naming convention.
- **Approval consequence:** Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Generation numeral/label is a taxonomy proposal; not proven by a primary registration document in this pass.
- **Candidate row digest (reference row, ledger_admission.digest):** `314922bf252ddca3802873c293af73b8266a26fd23975542e5236c9a51477fce`

### GEN-ZEEKR-7X-CORE-RWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `GEN-ZEEKR-7X-CORE-RWD-BEV`
- **Vehicle:** Zeekr 7X Core (MY 2026, market DE/AT) — canonical `zeekr.7x.core.rwd.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** gen1-2026; required action: Owner confirms proposed generation "gen1-2026" for zeekr.7x.core.rwd.bev. No automatic adoption. Identity evidence is at research level; owner confirmation is still pending.
- **Evidence:** TERMINUS-B005-S025 — generation proposal evidence; sha256: `acdeaca1e63a80dba2f16b9047d25c0dfa958661f53ee6f5b28d3a103624100d`; archive relative path: `b005_supplemental/025.bin`
- **Exact source page or locator:** B005 generation_mapping_proposals.json — source evidence for proposed generation; original label: generation proposal evidence; original value: gen1-2026
- **Recommended action:** gen1-2026 Proposal confidence MEDIUM. Adopt only in a later owner-approved change after checking the naming convention.
- **Approval consequence:** Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Generation numeral/label is a taxonomy proposal; not proven by a primary registration document in this pass.
- **Candidate row digest (reference row, ledger_admission.digest):** `1e1b52e29db97444d7086c73dd9ffda5a9f1137a1f2733701f2e0c9f550b4aca`

### GEN-ZEEKR-7X-PRIVILEGE-AWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `GEN-ZEEKR-7X-PRIVILEGE-AWD-BEV`
- **Vehicle:** Zeekr 7X Privilege AWD (MY 2026, market DE/AT) — canonical `zeekr.7x.privilege.awd.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** gen1-2026; required action: Owner confirms proposed generation "gen1-2026" for zeekr.7x.privilege.awd.bev. No automatic adoption. Identity evidence is at research level; owner confirmation is still pending.
- **Evidence:** TERMINUS-B005-S025 — generation proposal evidence; sha256: `acdeaca1e63a80dba2f16b9047d25c0dfa958661f53ee6f5b28d3a103624100d`; archive relative path: `b005_supplemental/025.bin`
- **Exact source page or locator:** B005 generation_mapping_proposals.json — source evidence for proposed generation; original label: generation proposal evidence; original value: gen1-2026
- **Recommended action:** gen1-2026 Proposal confidence MEDIUM. Adopt only in a later owner-approved change after checking the naming convention.
- **Approval consequence:** Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Generation numeral/label is a taxonomy proposal; not proven by a primary registration document in this pass.
- **Candidate row digest (reference row, ledger_admission.digest):** `dd2f4bcfdaf7e92d208144c33c33df49d53b9952666d5e385e4db492463a2126`

### GEN-LUCID-GRAVITY-GRAND-TOURING-AWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `GEN-LUCID-GRAVITY-GRAND-TOURING-AWD-BEV`
- **Vehicle:** Lucid Gravity Grand Touring AWD (MY 2026, market DE/AT) — canonical `lucid.gravity.grand-touring.awd.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** gen1-2026; required action: Owner confirms proposed generation "gen1-2026" for lucid.gravity.grand-touring.awd.bev. No automatic adoption. Identity evidence is at research level; owner confirmation is still pending.
- **Evidence:** null; sha256: `null`; archive relative path: `null`
- **Exact source page or locator:** null; original label: null; original value: null
- **Recommended action:** gen1-2026 Proposal confidence MEDIUM. Adopt only in a later owner-approved change after checking the naming convention.
- **Approval consequence:** Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Generation numeral/label is a taxonomy proposal; not proven by a primary registration document in this pass.
- **Candidate row digest (reference row, ledger_admission.digest):** `0fecb791f02e8b160cdcef9d97d1ff2ebb9d44060f9e1ea44281c5bfe56e24e7`

### GEN-VOLVO-ES90-SINGLE-MOTOR-EXTENDED-RANGE-PLUS-RWD-BEV — CONDITIONAL_DECISION

- **Decision ID:** `GEN-VOLVO-ES90-SINGLE-MOTOR-EXTENDED-RANGE-PLUS-RWD-BEV`
- **Vehicle:** Volvo ES90 Single Motor Extended Range Plus (MY 2026, market DE/AT) — canonical `volvo.es90.single-motor-extended-range.plus.rwd.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: UNRESOLVED; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** gen1-2026; required action: Owner confirms proposed generation "gen1-2026" for volvo.es90.single-motor-extended-range.plus.rwd.bev. No automatic adoption. Identity is unresolved; resolve identity first.
- **Evidence:** TERMINUS-B005-S028 — generation proposal evidence; sha256: `617a4b907c0f9093aabfbf92fe0413420a903ed75cdd92af866b04006eed0e84`; archive relative path: `b005_supplemental/028.bin`
- **Exact source page or locator:** B005 generation_mapping_proposals.json — source evidence for proposed generation; original label: generation proposal evidence; original value: gen1-2026
- **Recommended action:** gen1-2026 Proposal confidence LOW. Do not adopt until identity is resolved.
- **Approval consequence:** Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Identity is unresolved; proposal is conditional.
- **Candidate row digest (reference row, ledger_admission.digest):** `b7f6be35c64603644ba11cbf14c6e2ed2fa6cd00e632e373af249eb3647bbd37`

### GEN-VOLVO-ES90-SINGLE-MOTOR-EXTENDED-RANGE-ULTRA-RWD-BEV — CONDITIONAL_DECISION

- **Decision ID:** `GEN-VOLVO-ES90-SINGLE-MOTOR-EXTENDED-RANGE-ULTRA-RWD-BEV`
- **Vehicle:** Volvo ES90 Single Motor Extended Range Ultra (MY 2026, market DE/AT) — canonical `volvo.es90.single-motor-extended-range.ultra.rwd.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: UNRESOLVED; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** gen1-2026; required action: Owner confirms proposed generation "gen1-2026" for volvo.es90.single-motor-extended-range.ultra.rwd.bev. No automatic adoption. Identity is unresolved; resolve identity first.
- **Evidence:** TERMINUS-B005-S028 — generation proposal evidence; sha256: `617a4b907c0f9093aabfbf92fe0413420a903ed75cdd92af866b04006eed0e84`; archive relative path: `b005_supplemental/028.bin`
- **Exact source page or locator:** B005 generation_mapping_proposals.json — source evidence for proposed generation; original label: generation proposal evidence; original value: gen1-2026
- **Recommended action:** gen1-2026 Proposal confidence LOW. Do not adopt until identity is resolved.
- **Approval consequence:** Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Identity is unresolved; proposal is conditional.
- **Candidate row digest (reference row, ledger_admission.digest):** `95d76db8e499e3cfbc171e727ecd542bc9198bda37d8ba1633db231712dd2233`

### GEN-VOLVO-ES90-TWIN-MOTOR-PERFORMANCE-PLUS-AWD-BEV — CONDITIONAL_DECISION

- **Decision ID:** `GEN-VOLVO-ES90-TWIN-MOTOR-PERFORMANCE-PLUS-AWD-BEV`
- **Vehicle:** Volvo ES90 Twin Motor Performance Plus AWD (MY 2026, market DE/AT) — canonical `volvo.es90.twin-motor-performance.plus.awd.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: UNRESOLVED; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** gen1-2026; required action: Owner confirms proposed generation "gen1-2026" for volvo.es90.twin-motor-performance.plus.awd.bev. No automatic adoption. Identity is unresolved; resolve identity first.
- **Evidence:** TERMINUS-B005-S028 — generation proposal evidence; sha256: `617a4b907c0f9093aabfbf92fe0413420a903ed75cdd92af866b04006eed0e84`; archive relative path: `b005_supplemental/028.bin`
- **Exact source page or locator:** B005 generation_mapping_proposals.json — source evidence for proposed generation; original label: generation proposal evidence; original value: gen1-2026
- **Recommended action:** gen1-2026 Proposal confidence LOW. Do not adopt until identity is resolved.
- **Approval consequence:** Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Identity is unresolved; proposal is conditional.
- **Candidate row digest (reference row, ledger_admission.digest):** `dd7c4b96987e676dc6a17814da4066ae521e185f2462117678236397c374e474`

### GEN-VOLVO-ES90-TWIN-MOTOR-ULTRA-AWD-BEV — CONDITIONAL_DECISION

- **Decision ID:** `GEN-VOLVO-ES90-TWIN-MOTOR-ULTRA-AWD-BEV`
- **Vehicle:** Volvo ES90 Twin Motor Ultra AWD (MY 2026, market DE/AT) — canonical `volvo.es90.twin-motor.ultra.awd.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: UNRESOLVED; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** gen1-2026; required action: Owner confirms proposed generation "gen1-2026" for volvo.es90.twin-motor.ultra.awd.bev. No automatic adoption. Identity is unresolved; resolve identity first.
- **Evidence:** TERMINUS-B005-S028 — generation proposal evidence; sha256: `617a4b907c0f9093aabfbf92fe0413420a903ed75cdd92af866b04006eed0e84`; archive relative path: `b005_supplemental/028.bin`
- **Exact source page or locator:** B005 generation_mapping_proposals.json — source evidence for proposed generation; original label: generation proposal evidence; original value: gen1-2026
- **Recommended action:** gen1-2026 Proposal confidence LOW. Do not adopt until identity is resolved.
- **Approval consequence:** Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Identity is unresolved; proposal is conditional.
- **Candidate row digest (reference row, ledger_admission.digest):** `7caeaf9a666e233342629dfb903e1dcc27837e498340abc1f05f90d31aeaa17d`

### GEN-VOLKSWAGEN-ID-POLO-37-KWH-LIFE-FWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `GEN-VOLKSWAGEN-ID-POLO-37-KWH-LIFE-FWD-BEV`
- **Vehicle:** Volkswagen ID. Polo 37 kWh Life (MY 2026, market DE/AT) — canonical `volkswagen.id-polo.37-kwh.life.fwd.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** gen1-2026; required action: Owner confirms proposed generation "gen1-2026" for volkswagen.id-polo.37-kwh.life.fwd.bev. No automatic adoption. Identity evidence is at research level; owner confirmation is still pending.
- **Evidence:** null; sha256: `null`; archive relative path: `null`
- **Exact source page or locator:** null; original label: null; original value: null
- **Recommended action:** gen1-2026 Proposal confidence HIGH. Adopt only in a later owner-approved change after checking the naming convention.
- **Approval consequence:** Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Generation numeral/label is a taxonomy proposal; not proven by a primary registration document in this pass.
- **Candidate row digest (reference row, ledger_admission.digest):** `4659019345c643abf63da699b6cf9034faf91a0a2bf9132aac6debb673f78bfd`

### GEN-VOLKSWAGEN-ID-POLO-52-KWH-LIFE-FWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `GEN-VOLKSWAGEN-ID-POLO-52-KWH-LIFE-FWD-BEV`
- **Vehicle:** Volkswagen ID. Polo 52 kWh Life (MY 2026, market DE/AT) — canonical `volkswagen.id-polo.52-kwh.life.fwd.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** gen1-2026; required action: Owner confirms proposed generation "gen1-2026" for volkswagen.id-polo.52-kwh.life.fwd.bev. No automatic adoption. Identity evidence is at research level; owner confirmation is still pending.
- **Evidence:** null; sha256: `null`; archive relative path: `null`
- **Exact source page or locator:** null; original label: null; original value: null
- **Recommended action:** gen1-2026 Proposal confidence HIGH. Adopt only in a later owner-approved change after checking the naming convention.
- **Approval consequence:** Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Generation numeral/label is a taxonomy proposal; not proven by a primary registration document in this pass.
- **Candidate row digest (reference row, ledger_admission.digest):** `f3ec22f36f979c5babdbe88e2a61913502acc063e279588cda2c5404042c15b3`

### GEN-VOLKSWAGEN-ID-POLO-52-KWH-STYLE-FWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `GEN-VOLKSWAGEN-ID-POLO-52-KWH-STYLE-FWD-BEV`
- **Vehicle:** Volkswagen ID. Polo 52 kWh Style (MY 2026, market DE/AT) — canonical `volkswagen.id-polo.52-kwh.style.fwd.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** gen1-2026; required action: Owner confirms proposed generation "gen1-2026" for volkswagen.id-polo.52-kwh.style.fwd.bev. No automatic adoption. Identity evidence is at research level; owner confirmation is still pending.
- **Evidence:** null; sha256: `null`; archive relative path: `null`
- **Exact source page or locator:** null; original label: null; original value: null
- **Recommended action:** gen1-2026 Proposal confidence HIGH. Adopt only in a later owner-approved change after checking the naming convention.
- **Approval consequence:** Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Generation numeral/label is a taxonomy proposal; not proven by a primary registration document in this pass.
- **Candidate row digest (reference row, ledger_admission.digest):** `23bd31e105d368432f42003a9587b7787027eddcf4152c40e30174b0a1f3db21`

### GEN-FIAT-GRANDE-PANDA-ELECTRIC-52-8-KWH-POP-BEV — CONDITIONAL_DECISION

- **Decision ID:** `GEN-FIAT-GRANDE-PANDA-ELECTRIC-52-8-KWH-POP-BEV`
- **Vehicle:** Fiat Grande Panda Electric 52.8 kWh Pop (MY 2026, market DE/AT) — canonical `fiat.grande-panda-electric.52-8-kwh.pop.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: UNRESOLVED; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** gen1-2026; required action: Owner confirms proposed generation "gen1-2026" for fiat.grande-panda-electric.52-8-kwh.pop.bev. No automatic adoption. Identity is unresolved; resolve identity first.
- **Evidence:** TERMINUS-B005-S040 — generation proposal evidence; sha256: `973a2c57cd9375879c854651d6fd17660c7c63a3733e88a103e32d1ed750b492`; archive relative path: `b005_supplemental/040.bin`
- **Exact source page or locator:** B005 generation_mapping_proposals.json — source evidence for proposed generation; original label: generation proposal evidence; original value: gen1-2026
- **Recommended action:** gen1-2026 Proposal confidence LOW. Do not adopt until identity is resolved.
- **Approval consequence:** Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Identity is unresolved; proposal is conditional.
- **Candidate row digest (reference row, ledger_admission.digest):** `9f7482c4f74103955f0802528c0f0a805dcd049921f2711d918b93f568987ed4`

### GEN-RENAULT-R4-E-TECH-52-KWH-ADVANCE-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `GEN-RENAULT-R4-E-TECH-52-KWH-ADVANCE-BEV`
- **Vehicle:** Renault R4 E-Tech 52 kWh Advance (MY 2026, market DE/AT) — canonical `renault.r4-e-tech.52-kwh.advance.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** I (E-Tech elektrisch, seit 2025); required action: Owner confirms proposed generation "I (E-Tech elektrisch, seit 2025)" for renault.r4-e-tech.52-kwh.advance.bev. No automatic adoption. Identity evidence is at research level; owner confirmation is still pending.
- **Evidence:** null; sha256: `null`; archive relative path: `null`
- **Exact source page or locator:** null; original label: null; original value: null
- **Recommended action:** I (E-Tech elektrisch, seit 2025) Proposal confidence MEDIUM. Adopt only in a later owner-approved change after checking the naming convention.
- **Approval consequence:** Generation field may be set to "I (E-Tech elektrisch, seit 2025)" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Generation numeral/label is a taxonomy proposal; not proven by a primary registration document in this pass.
- **Candidate row digest (reference row, ledger_admission.digest):** `ca774454256ab8d5d8450078c70df599179e78b3c38f1f9d05d6ef57817273eb`

### GEN-RENAULT-R4-E-TECH-52-KWH-ICONIC-PLEIN-SUD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `GEN-RENAULT-R4-E-TECH-52-KWH-ICONIC-PLEIN-SUD-BEV`
- **Vehicle:** Renault R4 E-Tech 52 kWh Iconic plein sud (MY 2026, market DE/AT) — canonical `renault.r4-e-tech.52-kwh.iconic-plein-sud.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** I (E-Tech elektrisch, seit 2025); required action: Owner confirms proposed generation "I (E-Tech elektrisch, seit 2025)" for renault.r4-e-tech.52-kwh.iconic-plein-sud.bev. No automatic adoption. Identity evidence is at research level; owner confirmation is still pending.
- **Evidence:** null; sha256: `null`; archive relative path: `null`
- **Exact source page or locator:** null; original label: null; original value: null
- **Recommended action:** I (E-Tech elektrisch, seit 2025) Proposal confidence MEDIUM. Adopt only in a later owner-approved change after checking the naming convention.
- **Approval consequence:** Generation field may be set to "I (E-Tech elektrisch, seit 2025)" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Generation numeral/label is a taxonomy proposal; not proven by a primary registration document in this pass.
- **Candidate row digest (reference row, ledger_admission.digest):** `9709060ffa26925aaf65577d8dc19498027d32908f254e78a72801df89fc037e`

### GEN-NISSAN-MICRA-40-KWH-ENGAGE-FWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `GEN-NISSAN-MICRA-40-KWH-ENGAGE-FWD-BEV`
- **Vehicle:** Nissan Micra 40 kWh Engage (MY 2026, market DE/AT) — canonical `nissan.micra.40-kwh.engage.fwd.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** gen1-2026; required action: Owner confirms proposed generation "gen1-2026" for nissan.micra.40-kwh.engage.fwd.bev. No automatic adoption. Identity evidence is at research level; owner confirmation is still pending.
- **Evidence:** null; sha256: `null`; archive relative path: `null`
- **Exact source page or locator:** null; original label: null; original value: null
- **Recommended action:** gen1-2026 Proposal confidence MEDIUM. Adopt only in a later owner-approved change after checking the naming convention.
- **Approval consequence:** Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Generation numeral/label is a taxonomy proposal; not proven by a primary registration document in this pass.
- **Candidate row digest (reference row, ledger_admission.digest):** `e2f2029166eb074cc56e2e7879ce81bbe1141f296d07ed84f9ee2df93a115df0`

### GEN-NISSAN-MICRA-40-KWH-ADVANCE-FWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `GEN-NISSAN-MICRA-40-KWH-ADVANCE-FWD-BEV`
- **Vehicle:** Nissan Micra 40 kWh Advance (MY 2026, market DE/AT) — canonical `nissan.micra.40-kwh.advance.fwd.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** gen1-2026; required action: Owner confirms proposed generation "gen1-2026" for nissan.micra.40-kwh.advance.fwd.bev. No automatic adoption. Identity evidence is at research level; owner confirmation is still pending.
- **Evidence:** null; sha256: `null`; archive relative path: `null`
- **Exact source page or locator:** null; original label: null; original value: null
- **Recommended action:** gen1-2026 Proposal confidence MEDIUM. Adopt only in a later owner-approved change after checking the naming convention.
- **Approval consequence:** Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Generation numeral/label is a taxonomy proposal; not proven by a primary registration document in this pass.
- **Candidate row digest (reference row, ledger_admission.digest):** `a298cc8c627077ab525c816bb0c16383777ac452124f55c35f5b6583fb00b42e`

### GEN-NISSAN-MICRA-52-KWH-EVOLVE-FWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `GEN-NISSAN-MICRA-52-KWH-EVOLVE-FWD-BEV`
- **Vehicle:** Nissan Micra 52 kWh Evolve (MY 2026, market DE/AT) — canonical `nissan.micra.52-kwh.evolve.fwd.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** gen1-2026; required action: Owner confirms proposed generation "gen1-2026" for nissan.micra.52-kwh.evolve.fwd.bev. No automatic adoption. Identity evidence is at research level; owner confirmation is still pending.
- **Evidence:** null; sha256: `null`; archive relative path: `null`
- **Exact source page or locator:** null; original label: null; original value: null
- **Recommended action:** gen1-2026 Proposal confidence MEDIUM. Adopt only in a later owner-approved change after checking the naming convention.
- **Approval consequence:** Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Generation numeral/label is a taxonomy proposal; not proven by a primary registration document in this pass.
- **Candidate row digest (reference row, ledger_admission.digest):** `76554855407942c511f6e1c0608c13de4484015076c5de8b7e70d2fb8b567d99`

### GEN-SUZUKI-E-VITARA-49-KWH-CLUB-FWD-BEV — CONDITIONAL_DECISION

- **Decision ID:** `GEN-SUZUKI-E-VITARA-49-KWH-CLUB-FWD-BEV`
- **Vehicle:** Suzuki e Vitara 49 kWh Club (MY 2026, market DE/AT) — canonical `suzuki.e-vitara.49-kwh.club.fwd.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: UNRESOLVED; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** Vitara II Facelift (ab 07/2024) & e Vitara (ab 01/2026); required action: Owner confirms proposed generation "Vitara II Facelift (ab 07/2024) & e Vitara (ab 01/2026)" for suzuki.e-vitara.49-kwh.club.fwd.bev. No automatic adoption. Identity is unresolved; resolve identity first.
- **Evidence:** null; sha256: `null`; archive relative path: `null`
- **Exact source page or locator:** null; original label: null; original value: null
- **Recommended action:** Vitara II Facelift (ab 07/2024) & e Vitara (ab 01/2026) Proposal confidence HIGH. Do not adopt until identity is resolved.
- **Approval consequence:** Generation field may be set to "Vitara II Facelift (ab 07/2024) & e Vitara (ab 01/2026)" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Identity is unresolved; proposal is conditional.
- **Candidate row digest (reference row, ledger_admission.digest):** `fe59ec3c4eeef823cc56d5e2229b80d7358bc50ff2ce09d506840f483d1fa8fe`

### GEN-SUZUKI-E-VITARA-61-KWH-COMFORT-PLUS-FWD-BEV — CONDITIONAL_DECISION

- **Decision ID:** `GEN-SUZUKI-E-VITARA-61-KWH-COMFORT-PLUS-FWD-BEV`
- **Vehicle:** Suzuki e Vitara 61 kWh Comfort+ (MY 2026, market DE/AT) — canonical `suzuki.e-vitara.61-kwh.comfort-plus.fwd.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: UNRESOLVED; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** Vitara II Facelift (ab 07/2024) & e Vitara (ab 01/2026); required action: Owner confirms proposed generation "Vitara II Facelift (ab 07/2024) & e Vitara (ab 01/2026)" for suzuki.e-vitara.61-kwh.comfort-plus.fwd.bev. No automatic adoption. Identity is unresolved; resolve identity first.
- **Evidence:** null; sha256: `null`; archive relative path: `null`
- **Exact source page or locator:** null; original label: null; original value: null
- **Recommended action:** Vitara II Facelift (ab 07/2024) & e Vitara (ab 01/2026) Proposal confidence HIGH. Do not adopt until identity is resolved.
- **Approval consequence:** Generation field may be set to "Vitara II Facelift (ab 07/2024) & e Vitara (ab 01/2026)" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Identity is unresolved; proposal is conditional.
- **Candidate row digest (reference row, ledger_admission.digest):** `0e1bd944a28c18a7fbe59638d5affabdb7a1732c38efda5e5acf7637ebf3d3c6`

### GEN-SUZUKI-E-VITARA-61-KWH-COMFORT-ALLGRIP-E-AWD-BEV — CONDITIONAL_DECISION

- **Decision ID:** `GEN-SUZUKI-E-VITARA-61-KWH-COMFORT-ALLGRIP-E-AWD-BEV`
- **Vehicle:** Suzuki e Vitara 61 kWh Comfort ALLGRIP-e (MY 2026, market DE/AT) — canonical `suzuki.e-vitara.61-kwh.comfort-allgrip-e.awd.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: UNRESOLVED; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** Vitara II Facelift (ab 07/2024) & e Vitara (ab 01/2026); required action: Owner confirms proposed generation "Vitara II Facelift (ab 07/2024) & e Vitara (ab 01/2026)" for suzuki.e-vitara.61-kwh.comfort-allgrip-e.awd.bev. No automatic adoption. Identity is unresolved; resolve identity first.
- **Evidence:** null; sha256: `null`; archive relative path: `null`
- **Exact source page or locator:** null; original label: null; original value: null
- **Recommended action:** Vitara II Facelift (ab 07/2024) & e Vitara (ab 01/2026) Proposal confidence HIGH. Do not adopt until identity is resolved.
- **Approval consequence:** Generation field may be set to "Vitara II Facelift (ab 07/2024) & e Vitara (ab 01/2026)" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Identity is unresolved; proposal is conditional.
- **Candidate row digest (reference row, ledger_admission.digest):** `133e75bf0f0091c86af4702cccb7c5a7db2ddaaf91c5102eec9208ab5ca0adbe`

### GEN-SMART-5-PRO-RWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `GEN-SMART-5-PRO-RWD-BEV`
- **Vehicle:** smart #5 Pro (MY 2026, market DE/AT) — canonical `smart.5.pro.rwd.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** gen1-2026; required action: Owner confirms proposed generation "gen1-2026" for smart.5.pro.rwd.bev. No automatic adoption. Identity evidence is at research level; owner confirmation is still pending.
- **Evidence:** null; sha256: `null`; archive relative path: `null`
- **Exact source page or locator:** null; original label: null; original value: null
- **Recommended action:** gen1-2026 Proposal confidence MEDIUM. Adopt only in a later owner-approved change after checking the naming convention.
- **Approval consequence:** Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Generation numeral/label is a taxonomy proposal; not proven by a primary registration document in this pass.
- **Candidate row digest (reference row, ledger_admission.digest):** `b10ba2c17279b639b8abfc92a52e17c7d0b9cb00aa144e1161063e76b29693b1`

### GEN-SMART-5-PRO-PLUS-RWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `GEN-SMART-5-PRO-PLUS-RWD-BEV`
- **Vehicle:** smart #5 Pro+ (MY 2026, market DE/AT) — canonical `smart.5.pro-plus.rwd.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** gen1-2026; required action: Owner confirms proposed generation "gen1-2026" for smart.5.pro-plus.rwd.bev. No automatic adoption. Identity evidence is at research level; owner confirmation is still pending.
- **Evidence:** null; sha256: `null`; archive relative path: `null`
- **Exact source page or locator:** null; original label: null; original value: null
- **Recommended action:** gen1-2026 Proposal confidence MEDIUM. Adopt only in a later owner-approved change after checking the naming convention.
- **Approval consequence:** Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Generation numeral/label is a taxonomy proposal; not proven by a primary registration document in this pass.
- **Candidate row digest (reference row, ledger_admission.digest):** `147561574c3d51b7a01a3de19abdddce27bfbd51f3c263bfc330e7156ae6b5df`

### GEN-SMART-5-PRO-PLUS-BLACK-COLLECTION-RWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `GEN-SMART-5-PRO-PLUS-BLACK-COLLECTION-RWD-BEV`
- **Vehicle:** smart #5 Pro+ Black Collection (MY 2026, market DE/AT) — canonical `smart.5.pro-plus-black-collection.rwd.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** gen1-2026; required action: Owner confirms proposed generation "gen1-2026" for smart.5.pro-plus-black-collection.rwd.bev. No automatic adoption. Identity evidence is at research level; owner confirmation is still pending.
- **Evidence:** null; sha256: `null`; archive relative path: `null`
- **Exact source page or locator:** null; original label: null; original value: null
- **Recommended action:** gen1-2026 Proposal confidence MEDIUM. Adopt only in a later owner-approved change after checking the naming convention.
- **Approval consequence:** Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Generation numeral/label is a taxonomy proposal; not proven by a primary registration document in this pass.
- **Candidate row digest (reference row, ledger_admission.digest):** `da7365da9b5f873953ed0acfc80c7297a0a3b182db24bfe36ddec407e1e5ce9a`

### GEN-SMART-5-PREMIUM-RWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `GEN-SMART-5-PREMIUM-RWD-BEV`
- **Vehicle:** smart #5 Premium (MY 2026, market DE/AT) — canonical `smart.5.premium.rwd.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** gen1-2026; required action: Owner confirms proposed generation "gen1-2026" for smart.5.premium.rwd.bev. No automatic adoption. Identity evidence is at research level; owner confirmation is still pending.
- **Evidence:** null; sha256: `null`; archive relative path: `null`
- **Exact source page or locator:** null; original label: null; original value: null
- **Recommended action:** gen1-2026 Proposal confidence MEDIUM. Adopt only in a later owner-approved change after checking the naming convention.
- **Approval consequence:** Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Generation numeral/label is a taxonomy proposal; not proven by a primary registration document in this pass.
- **Candidate row digest (reference row, ledger_admission.digest):** `bd89116ac8bd019777caaf0b3dda421a87bfdc9ad04f183f10881eb3dbecd8d6`

### GEN-SMART-5-PREMIUM-AWD-AWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `GEN-SMART-5-PREMIUM-AWD-AWD-BEV`
- **Vehicle:** smart #5 Premium AWD (MY 2026, market DE/AT) — canonical `smart.5.premium-awd.awd.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** gen1-2026; required action: Owner confirms proposed generation "gen1-2026" for smart.5.premium-awd.awd.bev. No automatic adoption. Identity evidence is at research level; owner confirmation is still pending.
- **Evidence:** null; sha256: `null`; archive relative path: `null`
- **Exact source page or locator:** null; original label: null; original value: null
- **Recommended action:** gen1-2026 Proposal confidence MEDIUM. Adopt only in a later owner-approved change after checking the naming convention.
- **Approval consequence:** Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Generation numeral/label is a taxonomy proposal; not proven by a primary registration document in this pass.
- **Candidate row digest (reference row, ledger_admission.digest):** `40e972ca6e69e111577e23e74a7db0459868c719108285974803be7b398b7803`

### GEN-SMART-5-BRABUS-AWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `GEN-SMART-5-BRABUS-AWD-BEV`
- **Vehicle:** smart #5 Brabus AWD (MY 2026, market DE/AT) — canonical `smart.5.brabus.awd.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** gen1-2026; required action: Owner confirms proposed generation "gen1-2026" for smart.5.brabus.awd.bev. No automatic adoption. Identity evidence is at research level; owner confirmation is still pending.
- **Evidence:** null; sha256: `null`; archive relative path: `null`
- **Exact source page or locator:** null; original label: null; original value: null
- **Recommended action:** gen1-2026 Proposal confidence MEDIUM. Adopt only in a later owner-approved change after checking the naming convention.
- **Approval consequence:** Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Generation numeral/label is a taxonomy proposal; not proven by a primary registration document in this pass.
- **Candidate row digest (reference row, ledger_admission.digest):** `76f3b682433f68f97ae749f2745a7c6503b60ecf8bd1ca124d2857f2e4cbb83c`

### GEN-MAZDA-6E-258-TAKUMI-RWD-BEV — CONDITIONAL_DECISION

- **Decision ID:** `GEN-MAZDA-6E-258-TAKUMI-RWD-BEV`
- **Vehicle:** Mazda 6e 258 Takumi (MY 2026, market DE/AT) — canonical `mazda.6e.258-takumi.rwd.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: UNRESOLVED; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** gen1-2026; required action: Owner confirms proposed generation "gen1-2026" for mazda.6e.258-takumi.rwd.bev. No automatic adoption. Identity is unresolved; resolve identity first.
- **Evidence:** TERMINUS-B005-S047 — generation proposal evidence; sha256: `b7b5388be7f783788d924d57c3e11a63f61142f933a914eaaacff4b16fd9190e`; archive relative path: `b005_supplemental/047.bin`
- **Exact source page or locator:** B005 generation_mapping_proposals.json — source evidence for proposed generation; original label: generation proposal evidence; original value: gen1-2026
- **Recommended action:** gen1-2026 Proposal confidence LOW. Do not adopt until identity is resolved.
- **Approval consequence:** Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Identity is unresolved; proposal is conditional.
- **Candidate row digest (reference row, ledger_admission.digest):** `39b0123e9db497f57e32b7dc498a58d9cefce8b7cba3b4babc9940dfb124d5f9`

### GEN-MAZDA-6E-245-LONG-RANGE-TAKUMI-PLUS-RWD-BEV — CONDITIONAL_DECISION

- **Decision ID:** `GEN-MAZDA-6E-245-LONG-RANGE-TAKUMI-PLUS-RWD-BEV`
- **Vehicle:** Mazda 6e 245 Long Range Takumi Plus (MY 2026, market DE/AT) — canonical `mazda.6e.245-long-range-takumi-plus.rwd.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: UNRESOLVED; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** gen1-2026; required action: Owner confirms proposed generation "gen1-2026" for mazda.6e.245-long-range-takumi-plus.rwd.bev. No automatic adoption. Identity is unresolved; resolve identity first.
- **Evidence:** TERMINUS-B005-S047 — generation proposal evidence; sha256: `b7b5388be7f783788d924d57c3e11a63f61142f933a914eaaacff4b16fd9190e`; archive relative path: `b005_supplemental/047.bin`
- **Exact source page or locator:** B005 generation_mapping_proposals.json — source evidence for proposed generation; original label: generation proposal evidence; original value: gen1-2026
- **Recommended action:** gen1-2026 Proposal confidence LOW. Do not adopt until identity is resolved.
- **Approval consequence:** Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Identity is unresolved; proposal is conditional.
- **Candidate row digest (reference row, ledger_admission.digest):** `ed40945d4c9324b6ebdaa11dba6d6718b6df0de74c97f962797f872e49892ae4`

### GEN-MAZDA-6E-258-HOMURA-PLUS-RWD-BEV — CONDITIONAL_DECISION

- **Decision ID:** `GEN-MAZDA-6E-258-HOMURA-PLUS-RWD-BEV`
- **Vehicle:** Mazda 6e 258 Homura Plus (MY 2026, market DE/AT) — canonical `mazda.6e.258-homura-plus.rwd.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: UNRESOLVED; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** gen1-2026; required action: Owner confirms proposed generation "gen1-2026" for mazda.6e.258-homura-plus.rwd.bev. No automatic adoption. Identity is unresolved; resolve identity first.
- **Evidence:** TERMINUS-B005-S047 — generation proposal evidence; sha256: `b7b5388be7f783788d924d57c3e11a63f61142f933a914eaaacff4b16fd9190e`; archive relative path: `b005_supplemental/047.bin`
- **Exact source page or locator:** B005 generation_mapping_proposals.json — source evidence for proposed generation; original label: generation proposal evidence; original value: gen1-2026
- **Recommended action:** gen1-2026 Proposal confidence LOW. Do not adopt until identity is resolved.
- **Approval consequence:** Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Identity is unresolved; proposal is conditional.
- **Candidate row digest (reference row, ledger_admission.digest):** `e1b02284916d44849ba26254d9cd2506da55dcae26ebd65b203e949b23f1ac27`

### GEN-TOYOTA-URBAN-CRUISER-61-KWH-TEAMPLAYER-FWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `GEN-TOYOTA-URBAN-CRUISER-61-KWH-TEAMPLAYER-FWD-BEV`
- **Vehicle:** Toyota Urban Cruiser 61 kWh Teamplayer (MY 2026, market DE/AT) — canonical `toyota.urban-cruiser.61-kwh.teamplayer.fwd.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** gen1-2026; required action: Owner confirms proposed generation "gen1-2026" for toyota.urban-cruiser.61-kwh.teamplayer.fwd.bev. No automatic adoption. Identity evidence is at research level; owner confirmation is still pending.
- **Evidence:** null; sha256: `null`; archive relative path: `null`
- **Exact source page or locator:** null; original label: null; original value: null
- **Recommended action:** gen1-2026 Proposal confidence MEDIUM. Adopt only in a later owner-approved change after checking the naming convention.
- **Approval consequence:** Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Generation numeral/label is a taxonomy proposal; not proven by a primary registration document in this pass.
- **Candidate row digest (reference row, ledger_admission.digest):** `585a8f051d51b5338a87b3772efdfef68ec81388a544da027acd0f77a7bf5ecf`

### GEN-HYUNDAI-INSTER-42-KWH-TREND-FWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `GEN-HYUNDAI-INSTER-42-KWH-TREND-FWD-BEV`
- **Vehicle:** Hyundai Inster 42 kWh Trend (MY 2026, market DE/AT) — canonical `hyundai.inster.42-kwh.trend.fwd.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** gen1-2026; required action: Owner confirms proposed generation "gen1-2026" for hyundai.inster.42-kwh.trend.fwd.bev. No automatic adoption. Identity evidence is at research level; owner confirmation is still pending.
- **Evidence:** TERMINUS-B005-S017 — generation proposal evidence; sha256: `2141b441a7014fdf1b953f907d5de2a9c5768b950dd3c33523c5ae9e1313c7b8`; archive relative path: `b005_supplemental/017.bin`
- **Exact source page or locator:** B005 generation_mapping_proposals.json — source evidence for proposed generation; original label: generation proposal evidence; original value: gen1-2026
- **Recommended action:** gen1-2026 Proposal confidence MEDIUM. Adopt only in a later owner-approved change after checking the naming convention.
- **Approval consequence:** Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Generation numeral/label is a taxonomy proposal; not proven by a primary registration document in this pass.
- **Candidate row digest (reference row, ledger_admission.digest):** `8c8f41701951f6ee79da83693feb0d370a97d9c1e63816651be2e8dcb7c80572`

### GEN-HYUNDAI-INSTER-49-KWH-TREND-FWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `GEN-HYUNDAI-INSTER-49-KWH-TREND-FWD-BEV`
- **Vehicle:** Hyundai Inster 49 kWh Trend (MY 2026, market DE/AT) — canonical `hyundai.inster.49-kwh.trend.fwd.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** gen1-2026; required action: Owner confirms proposed generation "gen1-2026" for hyundai.inster.49-kwh.trend.fwd.bev. No automatic adoption. Identity evidence is at research level; owner confirmation is still pending.
- **Evidence:** TERMINUS-B005-S017 — generation proposal evidence; sha256: `2141b441a7014fdf1b953f907d5de2a9c5768b950dd3c33523c5ae9e1313c7b8`; archive relative path: `b005_supplemental/017.bin`
- **Exact source page or locator:** B005 generation_mapping_proposals.json — source evidence for proposed generation; original label: generation proposal evidence; original value: gen1-2026
- **Recommended action:** gen1-2026 Proposal confidence MEDIUM. Adopt only in a later owner-approved change after checking the naming convention.
- **Approval consequence:** Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Generation numeral/label is a taxonomy proposal; not proven by a primary registration document in this pass.
- **Candidate row digest (reference row, ledger_admission.digest):** `1ea32c880e407bd6fef8a7850d33b0864e87075d879d9af74771f14488e8aa91`

### GEN-HYUNDAI-INSTER-49-KWH-CROSS-FWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `GEN-HYUNDAI-INSTER-49-KWH-CROSS-FWD-BEV`
- **Vehicle:** Hyundai Inster 49 kWh Cross (MY 2026, market DE/AT) — canonical `hyundai.inster.49-kwh.cross.fwd.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** gen1-2026; required action: Owner confirms proposed generation "gen1-2026" for hyundai.inster.49-kwh.cross.fwd.bev. No automatic adoption. Identity evidence is at research level; owner confirmation is still pending.
- **Evidence:** TERMINUS-B005-S017 — generation proposal evidence; sha256: `2141b441a7014fdf1b953f907d5de2a9c5768b950dd3c33523c5ae9e1313c7b8`; archive relative path: `b005_supplemental/017.bin`
- **Exact source page or locator:** B005 generation_mapping_proposals.json — source evidence for proposed generation; original label: generation proposal evidence; original value: gen1-2026
- **Recommended action:** gen1-2026 Proposal confidence MEDIUM. Adopt only in a later owner-approved change after checking the naming convention.
- **Approval consequence:** Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Generation numeral/label is a taxonomy proposal; not proven by a primary registration document in this pass.
- **Candidate row digest (reference row, ledger_admission.digest):** `716e55b2b52e01ffebf71da8782d2b9e3d05abbbe9e2ffe75702750d0752b3e6`

### GEN-HYUNDAI-INSTER-49-KWH-LOUNGE-FWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `GEN-HYUNDAI-INSTER-49-KWH-LOUNGE-FWD-BEV`
- **Vehicle:** Hyundai Inster 49 kWh Lounge (MY 2026, market DE/AT) — canonical `hyundai.inster.49-kwh.lounge.fwd.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** gen1-2026; required action: Owner confirms proposed generation "gen1-2026" for hyundai.inster.49-kwh.lounge.fwd.bev. No automatic adoption. Identity evidence is at research level; owner confirmation is still pending.
- **Evidence:** TERMINUS-B005-S017 — generation proposal evidence; sha256: `2141b441a7014fdf1b953f907d5de2a9c5768b950dd3c33523c5ae9e1313c7b8`; archive relative path: `b005_supplemental/017.bin`
- **Exact source page or locator:** B005 generation_mapping_proposals.json — source evidence for proposed generation; original label: generation proposal evidence; original value: gen1-2026
- **Recommended action:** gen1-2026 Proposal confidence MEDIUM. Adopt only in a later owner-approved change after checking the naming convention.
- **Approval consequence:** Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Generation numeral/label is a taxonomy proposal; not proven by a primary registration document in this pass.
- **Candidate row digest (reference row, ledger_admission.digest):** `0a84cfe847ac78e27b5e8d793c6d07df9bb038c4db7e47054d3f990ba4f329a1`

### GEN-HYUNDAI-INSTER-49-KWH-PRIME-FWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `GEN-HYUNDAI-INSTER-49-KWH-PRIME-FWD-BEV`
- **Vehicle:** Hyundai Inster 49 kWh Prime (MY 2026, market DE/AT) — canonical `hyundai.inster.49-kwh.prime.fwd.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** gen1-2026; required action: Owner confirms proposed generation "gen1-2026" for hyundai.inster.49-kwh.prime.fwd.bev. No automatic adoption. Identity evidence is at research level; owner confirmation is still pending.
- **Evidence:** TERMINUS-B005-S017 — generation proposal evidence; sha256: `2141b441a7014fdf1b953f907d5de2a9c5768b950dd3c33523c5ae9e1313c7b8`; archive relative path: `b005_supplemental/017.bin`
- **Exact source page or locator:** B005 generation_mapping_proposals.json — source evidence for proposed generation; original label: generation proposal evidence; original value: gen1-2026
- **Recommended action:** gen1-2026 Proposal confidence MEDIUM. Adopt only in a later owner-approved change after checking the naming convention.
- **Approval consequence:** Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Generation numeral/label is a taxonomy proposal; not proven by a primary registration document in this pass.
- **Candidate row digest (reference row, ledger_admission.digest):** `f1673c34d9b8df4d073f44a1beb3323a0721ae757019a27620a562ee24dfbd44`

### GEN-OPEL-FRONTERA-ELECTRIC-GS-FWD-BEV — CONDITIONAL_DECISION

- **Decision ID:** `GEN-OPEL-FRONTERA-ELECTRIC-GS-FWD-BEV`
- **Vehicle:** Opel Frontera Electric GS (MY 2026, market DE/AT) — canonical `opel.frontera-electric.gs.fwd.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: UNRESOLVED; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** gen1-2026; required action: Owner confirms proposed generation "gen1-2026" for opel.frontera-electric.gs.fwd.bev. No automatic adoption. Identity is unresolved; resolve identity first.
- **Evidence:** null; sha256: `null`; archive relative path: `null`
- **Exact source page or locator:** null; original label: null; original value: null
- **Recommended action:** gen1-2026 Proposal confidence LOW. Do not adopt until identity is resolved.
- **Approval consequence:** Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Identity is unresolved; proposal is conditional.
- **Candidate row digest (reference row, ledger_admission.digest):** `9080c20d840896777a64b0538fc751eebe0155b9fb38d70caccd17be6c42bd23`

### GEN-BMW-IX3-50-M-SPORTPAKET-XDRIVE-AWD-BEV — CONDITIONAL_DECISION

- **Decision ID:** `GEN-BMW-IX3-50-M-SPORTPAKET-XDRIVE-AWD-BEV`
- **Vehicle:** BMW iX3 50 M Sportpaket xDrive (MY 2026, market DE/AT) — canonical `bmw.ix3.50-m-sportpaket.xdrive.awd.bev`
- **Decision category:** GENERATION_MAPPING; human approval status: **PENDING**
- **Current situation:** `generation` = null ; identity verification: UNRESOLVED; existing hold: generation is null in reference row; row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** gen1-2026; required action: Owner confirms proposed generation "gen1-2026" for bmw.ix3.50-m-sportpaket.xdrive.awd.bev. No automatic adoption. Identity is unresolved; resolve identity first.
- **Evidence:** null; sha256: `null`; archive relative path: `null`
- **Exact source page or locator:** null; original label: null; original value: null
- **Recommended action:** gen1-2026 Proposal confidence LOW. Do not adopt until identity is resolved.
- **Approval consequence:** Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields.
- **Rejection consequence:** Generation stays null and row remains held; no museum of the proposal occurs automatically.
- **Remaining risk:** Identity is unresolved; proposal is conditional.
- **Candidate row digest (reference row, ledger_admission.digest):** `5fbea0787e4c1ac21a943a2e112ecda71a9d84bd5676fb7f8e69c8f4a277357b`


## Group G — Austrian prices (15 decisions)

Unique AT price observations reconciled from B002 and B005. 12 verified official observations (Toyota deduplicated, not double counted), 2 research-only dealer observations (official AT list does not offer Trend), 1 source-blocked Opel gap. Effective-date precision is explicit: day, month or undocumented. Undocumented dates stay null and cannot silently become approved dates.

### PRICE-AT-VW-37-LIFE-29990 — READY_FOR_OWNER_DECISION

- **Decision ID:** `PRICE-AT-VW-37-LIFE-29990`
- **Vehicle:** Volkswagen ID. Polo 37 kWh Life (MY 2026, market AT) — canonical `volkswagen.id-polo.37-kwh.life.fwd.bev`; existing canonical `volkswagen.id-polo.37-kwh.life.fwd.bev`
- **Decision category:** AT_PRICE_OBSERVATION; human approval status: **PENDING**
- **Current situation:** `market_observations.AT.price_value` = null EUR; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: AT offer not yet in reference inventory; B002 candidate AT observations absent in reference DB; row held in research
- **Proposed correction:** 29990 EUR; required action: Owner approves official Austrian gross list price EUR 29990 for the exact variant; source page has no effective date, so owner must not treat any date as approved.
- **Evidence:** TERMINUS-B002-S009 — Volkswagen AT ID. Polo price list — 37 kWh Life 99 kW; sha256: `04c01e17dc5319c05b3a74f55f0396368689e6672247300137ddc5fd617bcaaf`; archive relative path: `b005_original/009.bin`
- **Exact source page or locator:** Preisliste — ID. Polo Life 99 kW - 37 kWh; original label: Preis ab; original value: 29.990 EUR gross (incl. NoVA, 20% MwSt., Frachtkosten)
- **Effective date:** null (NONE_DOCUMENTED)
- **Recommended action:** Adopt EUR 29990 as AT gross list price for the exact variant. Effective date is undocumented; admission needs a documented ISO date or an explicit owner policy decision.
- **Approval consequence:** Official AT price is accepted at research level; effective date remains null and admission stays blocked until a date policy/evidence is supplied.
- **Rejection consequence:** Variant keeps no accepted AT price.
- **Remaining risk:** Source page has no effective date; no documented date may silently become approved.
- **Candidate row digest (reference row, ledger_admission.digest):** `4659019345c643abf63da699b6cf9034faf91a0a2bf9132aac6debb673f78bfd`

### PRICE-AT-VW-52-LIFE-33790 — READY_FOR_OWNER_DECISION

- **Decision ID:** `PRICE-AT-VW-52-LIFE-33790`
- **Vehicle:** Volkswagen ID. Polo 52 kWh Life (MY 2026, market AT) — canonical `volkswagen.id-polo.52-kwh.life.fwd.bev`; existing canonical `volkswagen.id-polo.52-kwh.life.fwd.bev`
- **Decision category:** AT_PRICE_OBSERVATION; human approval status: **PENDING**
- **Current situation:** `market_observations.AT.price_value` = null EUR; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: AT offer not yet in reference inventory; B002 candidate AT observations absent in reference DB; row held in research
- **Proposed correction:** 33790 EUR; required action: Owner approves official Austrian gross list price EUR 33790 for the exact variant; source page has no effective date, so owner must not treat any date as approved.
- **Evidence:** TERMINUS-B002-S009 — Volkswagen AT ID. Polo price list — 52 kWh Life 155 kW; sha256: `04c01e17dc5319c05b3a74f55f0396368689e6672247300137ddc5fd617bcaaf`; archive relative path: `b005_original/009.bin`
- **Exact source page or locator:** Preisliste — ID. Polo Life 155 kW - 52 kWh; original label: Preis ab; original value: 33.790 EUR gross (incl. NoVA, 20% MwSt., Frachtkosten)
- **Effective date:** null (NONE_DOCUMENTED)
- **Recommended action:** Adopt EUR 33790 as AT gross list price for the exact variant. Effective date is undocumented; admission needs a documented ISO date or an explicit owner policy decision.
- **Approval consequence:** Official AT price is accepted at research level; effective date remains null and admission stays blocked until a date policy/evidence is supplied.
- **Rejection consequence:** Variant keeps no accepted AT price.
- **Remaining risk:** Source page has no effective date; no documented date may silently become approved.
- **Candidate row digest (reference row, ledger_admission.digest):** `f3ec22f36f979c5babdbe88e2a61913502acc063e279588cda2c5404042c15b3`

### PRICE-AT-VW-52-STYLE-37490 — READY_FOR_OWNER_DECISION

- **Decision ID:** `PRICE-AT-VW-52-STYLE-37490`
- **Vehicle:** Volkswagen ID. Polo 52 kWh Style (MY 2026, market AT) — canonical `volkswagen.id-polo.52-kwh.style.fwd.bev`; existing canonical `volkswagen.id-polo.52-kwh.style.fwd.bev`
- **Decision category:** AT_PRICE_OBSERVATION; human approval status: **PENDING**
- **Current situation:** `market_observations.AT.price_value` = null EUR; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: AT offer not yet in reference inventory; B002 candidate AT observations absent in reference DB; row held in research
- **Proposed correction:** 37490 EUR; required action: Owner approves official Austrian gross list price EUR 37490 for the exact variant; source page has no effective date, so owner must not treat any date as approved.
- **Evidence:** TERMINUS-B002-S009 — Volkswagen AT ID. Polo price list — 52 kWh Style 155 kW; sha256: `04c01e17dc5319c05b3a74f55f0396368689e6672247300137ddc5fd617bcaaf`; archive relative path: `b005_original/009.bin`
- **Exact source page or locator:** Preisliste — ID. Polo Style 155 kW - 52 kWh; original label: Preis ab; original value: 37.490 EUR gross (incl. NoVA, 20% MwSt., Frachtkosten)
- **Effective date:** null (NONE_DOCUMENTED)
- **Recommended action:** Adopt EUR 37490 as AT gross list price for the exact variant. Effective date is undocumented; admission needs a documented ISO date or an explicit owner policy decision.
- **Approval consequence:** Official AT price is accepted at research level; effective date remains null and admission stays blocked until a date policy/evidence is supplied.
- **Rejection consequence:** Variant keeps no accepted AT price.
- **Remaining risk:** Source page has no effective date; no documented date may silently become approved.
- **Candidate row digest (reference row, ledger_admission.digest):** `23bd31e105d368432f42003a9587b7787027eddcf4152c40e30174b0a1f3db21`

### PRICE-AT-RENAULT-ICONIC-38590 — READY_FOR_OWNER_DECISION

- **Decision ID:** `PRICE-AT-RENAULT-ICONIC-38590`
- **Vehicle:** Renault R4 E-Tech 52 kWh Iconic plein sud (MY 2026, market AT) — canonical `renault.r4-e-tech.52-kwh.iconic-plein-sud.bev`; existing canonical `renault.r4-e-tech.52-kwh.iconic-plein-sud.bev`
- **Decision category:** AT_PRICE_OBSERVATION; human approval status: **PENDING**
- **Current situation:** `market_observations.AT.price_value` = 38360 EUR; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: AT offer not yet in reference inventory; B002 candidate AT observations absent in reference DB; row held in research
- **Proposed correction:** 38590 EUR; required action: Owner approves corrected official AT gross price EUR 38,590 for exact Iconic plein sud. Recovery candidate EUR 38,360 does not match the official list. Correct the candidate.
- **Evidence:** TERMINUS-B002-S051 — Renault AT R4 E-Tech price list; sha256: `8afb0ed6b9c58f84f57886488c8c7e05763b5cc41a36765a78eec4f9697f2d1a`; archive relative path: `b005_original/051.bin`
- **Exact source page or locator:** Seite 2 — Preise, Iconic „plein sud®“ 150 PS comfort range; Bruttopreis; original label: Bruttopreis; original value: 38.590 EUR gross (Datenstand 16.10.2026)
- **Effective date:** 2026-10-16 (DAY)
- **Recommended action:** Adopt EUR 38,590 gross. Documented Datenstand 16.10.2026 is a day-precision date. Do not carry 38,360 forward.
- **Approval consequence:** Official AT price becomes EUR 38,590 with day-dated list evidence.
- **Rejection consequence:** Wrong recovery candidate 38,360 remains.
- **Remaining risk:** Price list includes EUR 350 net delivery fee note; VAT treatment documented.
- **Candidate row digest (reference row, ledger_admission.digest):** `9709060ffa26925aaf65577d8dc19498027d32908f254e78a72801df89fc037e`

### PRICE-AT-NISSAN-ENGAGE-27990 — READY_FOR_OWNER_DECISION

- **Decision ID:** `PRICE-AT-NISSAN-ENGAGE-27990`
- **Vehicle:** Nissan Micra 40 kWh Engage (MY 2026, market AT) — canonical `nissan.micra.40-kwh.engage.fwd.bev`; existing canonical `nissan.micra.40-kwh.engage.fwd.bev`
- **Decision category:** AT_PRICE_OBSERVATION; human approval status: **PENDING**
- **Current situation:** `market_observations.AT.price_value` = null EUR; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: AT offer not yet in reference inventory; B002 candidate AT observations absent in reference DB; row held in research
- **Proposed correction:** 27990 EUR; required action: Owner approves official AT gross price EUR 27990 for the exact Micra variant. Price list says Gültig ab 05. August 2026.
- **Evidence:** TERMINUS-B002-S100 — Nissan AT Micra price list; sha256: `22ce6c60b9b8fe96ef1946e8a245c35b522c8188c3dfc07357f0ce3a3de06962`; archive relative path: `b005_original/100.bin`
- **Exact source page or locator:** Seite 2 — VERSIONEN, ENGAGE 40 kWh 122 PS (90 kW); original label: Preis inkl. NoVA und inkl. MwSt. (Euro); original value: 27.990 EUR
- **Effective date:** 2026-08-05 (DAY)
- **Recommended action:** Adopt EUR 27990 gross for the exact variant with effective date 2026-08-05.
- **Approval consequence:** Official AT price with day-precision validity is accepted at research level; row still needs other admission fields.
- **Rejection consequence:** No accepted AT price for the variant.
- **Remaining risk:** Identity row still held in research; 52 kWh Advance EUR 33,390 explicitly excluded.
- **Candidate row digest (reference row, ledger_admission.digest):** `e2f2029166eb074cc56e2e7879ce81bbe1141f296d07ed84f9ee2df93a115df0`

### PRICE-AT-NISSAN-ADVANCE-30590 — READY_FOR_OWNER_DECISION

- **Decision ID:** `PRICE-AT-NISSAN-ADVANCE-30590`
- **Vehicle:** Nissan Micra 40 kWh Advance (MY 2026, market AT) — canonical `nissan.micra.40-kwh.advance.fwd.bev`; existing canonical `nissan.micra.40-kwh.advance.fwd.bev`
- **Decision category:** AT_PRICE_OBSERVATION; human approval status: **PENDING**
- **Current situation:** `market_observations.AT.price_value` = null EUR; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: AT offer not yet in reference inventory; B002 candidate AT observations absent in reference DB; row held in research
- **Proposed correction:** 30590 EUR; required action: Owner approves official AT gross price EUR 30590 for the exact Micra variant. Price list says Gültig ab 05. August 2026.
- **Evidence:** TERMINUS-B002-S100 — Nissan AT Micra price list; sha256: `22ce6c60b9b8fe96ef1946e8a245c35b522c8188c3dfc07357f0ce3a3de06962`; archive relative path: `b005_original/100.bin`
- **Exact source page or locator:** Seite 2 — VERSIONEN, ADVANCE 40 kWh 122 PS (90 kW); original label: Preis inkl. NoVA und inkl. MwSt. (Euro); original value: 30.590 EUR
- **Effective date:** 2026-08-05 (DAY)
- **Recommended action:** Adopt EUR 30590 gross for the exact variant with effective date 2026-08-05.
- **Approval consequence:** Official AT price with day-precision validity is accepted at research level; row still needs other admission fields.
- **Rejection consequence:** No accepted AT price for the variant.
- **Remaining risk:** Identity row still held in research; 52 kWh Advance EUR 33,390 explicitly excluded.
- **Candidate row digest (reference row, ledger_admission.digest):** `a298cc8c627077ab525c816bb0c16383777ac452124f55c35f5b6583fb00b42e`

### PRICE-AT-NISSAN-EVOLVE-34990 — READY_FOR_OWNER_DECISION

- **Decision ID:** `PRICE-AT-NISSAN-EVOLVE-34990`
- **Vehicle:** Nissan Micra 52 kWh Evolve (MY 2026, market AT) — canonical `nissan.micra.52-kwh.evolve.fwd.bev`; existing canonical `nissan.micra.52-kwh.evolve.fwd.bev`
- **Decision category:** AT_PRICE_OBSERVATION; human approval status: **PENDING**
- **Current situation:** `market_observations.AT.price_value` = null EUR; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: AT offer not yet in reference inventory; B002 candidate AT observations absent in reference DB; row held in research
- **Proposed correction:** 34990 EUR; required action: Owner approves official AT gross price EUR 34990 for the exact Micra variant. Price list says Gültig ab 05. August 2026.
- **Evidence:** TERMINUS-B002-S100 — Nissan AT Micra price list; sha256: `22ce6c60b9b8fe96ef1946e8a245c35b522c8188c3dfc07357f0ce3a3de06962`; archive relative path: `b005_original/100.bin`
- **Exact source page or locator:** Seite 2 — VERSIONEN, EVOLVE 52 kWh 150 PS (110 kW); original label: Preis inkl. NoVA und inkl. MwSt. (Euro); original value: 34.990 EUR
- **Effective date:** 2026-08-05 (DAY)
- **Recommended action:** Adopt EUR 34990 gross for the exact variant with effective date 2026-08-05.
- **Approval consequence:** Official AT price with day-precision validity is accepted at research level; row still needs other admission fields.
- **Rejection consequence:** No accepted AT price for the variant.
- **Remaining risk:** Identity row still held in research; 52 kWh Advance EUR 33,390 explicitly excluded.
- **Candidate row digest (reference row, ledger_admission.digest):** `76554855407942c511f6e1c0608c13de4484015076c5de8b7e70d2fb8b567d99`

### PRICE-AT-TOYOTA-38990 — ALREADY_RESOLVED

- **Decision ID:** `PRICE-AT-TOYOTA-38990`
- **Vehicle:** Toyota Urban Cruiser 61 kWh Teamplayer (MY 2026, market AT) — canonical `toyota.urban-cruiser.61-kwh.teamplayer.fwd.bev`; existing canonical `toyota.urban-cruiser.61-kwh.teamplayer.fwd.bev`
- **Decision category:** AT_PRICE_OBSERVATION; human approval status: **PENDING**
- **Current situation:** `market_observations.AT.price_value` = null EUR; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: AT offer not yet in reference inventory; B002 candidate AT observations absent in reference DB; row held in research
- **Proposed correction:** 38990 EUR; required action: Owner accepts the already verified AT price EUR 38,990 once. B005 deduplicated it against B002; do not count it again as new progress. Stand Juli 2026 gives month precision only.
- **Evidence:** TERMINUS-B002-S039 — Toyota AT Urban Cruiser price list; sha256: `7b9cf8fbc81a68b58c3478eb0c393e80b8d29243f4b4b42b43dccd4f36ba92e9`; archive relative path: `b005_original/039.bin`
- **Exact source page or locator:** Seite 2 — URBAN CRUISER TEAMPLAYER 61 FWD 128/174; Listenpreis Brutto in €; original label: Listenpreis Brutto in €; original value: 38.990 EUR (Stand Juli 2026, month only)
- **Effective date:** 2026-07 (MONTH)
- **Recommended action:** Keep one unique price observation EUR 38,990. Do not double count. Month-only date does not satisfy a full ISO admission date without owner policy.
- **Approval consequence:** Deduplicated observation stays single; month-only precision is explicit.
- **Rejection consequence:** Duplicate counting or undocumented date remains.
- **Remaining risk:** Month precision only (Stand Juli 2026); cannot become a day-dated approved offer silently.
- **Candidate row digest (reference row, ledger_admission.digest):** `585a8f051d51b5338a87b3772efdfef68ec81388a544da027acd0f77a7bf5ecf`

### PRICE-AT-ZEEKR-LR-57990 — READY_FOR_OWNER_DECISION

- **Decision ID:** `PRICE-AT-ZEEKR-LR-57990`
- **Vehicle:** Zeekr 7X Long Range (MY 2026, market AT) — canonical `zeekr.7x.long-range.rwd.bev`; existing canonical `zeekr.7x.long-range.rwd.bev`
- **Decision category:** AT_PRICE_OBSERVATION; human approval status: **PENDING**
- **Current situation:** `market_observations.AT.price_value` = null EUR; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: AT offer not yet in reference inventory; B002 candidate AT observations absent in reference DB; row held in research
- **Proposed correction:** 57990 EUR; required action: Owner approves official AT gross price EUR 57990 for exact trim Long Range. Price list Stand 30.11.2026; exact battery/power match.
- **Evidence:** TERMINUS-B005-S025 — Zeekr Austria 7X price list PDF; sha256: `acdeaca1e63a80dba2f16b9047d25c0dfa958661f53ee6f5b28d3a103624100d`; archive relative path: `b005_supplemental/025.bin`
- **Exact source page or locator:** Preisliste Zeekr 7X, Stand 30.11.2026 / Dezember 2026 — trim Long Range; gross incl. 20% USt.; original label: gross list price (AT); original value: 57990 EUR
- **Effective date:** 2026-11-30 (DAY)
- **Recommended action:** Adopt EUR 57990 gross for Long Range. Exact battery/power match: Core 75 kWh/310 kW; Long Range 100 kWh/310 kW; Privilege AWD 100 kWh/475 kW.
- **Approval consequence:** Official AT price with documented Stand date is accepted at research level; row still needs AT own weight and generation approval.
- **Rejection consequence:** No accepted AT price for the trim.
- **Remaining risk:** Stand date may be a publication date, not a legal price validity start; owner should confirm interpretation.
- **Candidate row digest (reference row, ledger_admission.digest):** `314922bf252ddca3802873c293af73b8266a26fd23975542e5236c9a51477fce`

### PRICE-AT-ZEEKR-CORE-54990 — READY_FOR_OWNER_DECISION

- **Decision ID:** `PRICE-AT-ZEEKR-CORE-54990`
- **Vehicle:** Zeekr 7X Core (MY 2026, market AT) — canonical `zeekr.7x.core.rwd.bev`; existing canonical `zeekr.7x.core.rwd.bev`
- **Decision category:** AT_PRICE_OBSERVATION; human approval status: **PENDING**
- **Current situation:** `market_observations.AT.price_value` = null EUR; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: AT offer not yet in reference inventory; B002 candidate AT observations absent in reference DB; row held in research
- **Proposed correction:** 54990 EUR; required action: Owner approves official AT gross price EUR 54990 for exact trim Core. Price list Stand 30.11.2026; exact battery/power match.
- **Evidence:** TERMINUS-B005-S025 — Zeekr Austria 7X price list PDF; sha256: `acdeaca1e63a80dba2f16b9047d25c0dfa958661f53ee6f5b28d3a103624100d`; archive relative path: `b005_supplemental/025.bin`
- **Exact source page or locator:** Preisliste Zeekr 7X, Stand 30.11.2026 / Dezember 2026 — trim Core; gross incl. 20% USt.; original label: gross list price (AT); original value: 54990 EUR
- **Effective date:** 2026-11-30 (DAY)
- **Recommended action:** Adopt EUR 54990 gross for Core. Exact battery/power match: Core 75 kWh/310 kW; Long Range 100 kWh/310 kW; Privilege AWD 100 kWh/475 kW.
- **Approval consequence:** Official AT price with documented Stand date is accepted at research level; row still needs AT own weight and generation approval.
- **Rejection consequence:** No accepted AT price for the trim.
- **Remaining risk:** Stand date may be a publication date, not a legal price validity start; owner should confirm interpretation.
- **Candidate row digest (reference row, ledger_admission.digest):** `1e1b52e29db97444d7086c73dd9ffda5a9f1137a1f2733701f2e0c9f550b4aca`

### PRICE-AT-ZEEKR-PRIVILEGE-64990 — READY_FOR_OWNER_DECISION

- **Decision ID:** `PRICE-AT-ZEEKR-PRIVILEGE-64990`
- **Vehicle:** Zeekr 7X Privilege AWD (MY 2026, market AT) — canonical `zeekr.7x.privilege.awd.bev`; existing canonical `zeekr.7x.privilege.awd.bev`
- **Decision category:** AT_PRICE_OBSERVATION; human approval status: **PENDING**
- **Current situation:** `market_observations.AT.price_value` = null EUR; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: AT offer not yet in reference inventory; B002 candidate AT observations absent in reference DB; row held in research
- **Proposed correction:** 64990 EUR; required action: Owner approves official AT gross price EUR 64990 for exact trim Privilege AWD. Price list Stand 30.11.2026; exact battery/power match.
- **Evidence:** TERMINUS-B005-S025 — Zeekr Austria 7X price list PDF; sha256: `acdeaca1e63a80dba2f16b9047d25c0dfa958661f53ee6f5b28d3a103624100d`; archive relative path: `b005_supplemental/025.bin`
- **Exact source page or locator:** Preisliste Zeekr 7X, Stand 30.11.2026 / Dezember 2026 — trim Privilege AWD; gross incl. 20% USt.; original label: gross list price (AT); original value: 64990 EUR
- **Effective date:** 2026-11-30 (DAY)
- **Recommended action:** Adopt EUR 64990 gross for Privilege AWD. Exact battery/power match: Core 75 kWh/310 kW; Long Range 100 kWh/310 kW; Privilege AWD 100 kWh/475 kW.
- **Approval consequence:** Official AT price with documented Stand date is accepted at research level; row still needs AT own weight and generation approval.
- **Rejection consequence:** No accepted AT price for the trim.
- **Remaining risk:** Stand date may be a publication date, not a legal price validity start; owner should confirm interpretation.
- **Candidate row digest (reference row, ledger_admission.digest):** `dd2f4bcfdaf7e92d208144c33c33df49d53b9952666d5e385e4db492463a2126`

### PRICE-AT-HYUNDAI-CROSS-33590 — READY_FOR_OWNER_DECISION

- **Decision ID:** `PRICE-AT-HYUNDAI-CROSS-33590`
- **Vehicle:** Hyundai Inster 49 kWh Cross (MY 2026, market AT) — canonical `hyundai.inster.49-kwh.cross.fwd.bev`; existing canonical `hyundai.inster.49-kwh.cross.fwd.bev`
- **Decision category:** AT_PRICE_OBSERVATION; human approval status: **PENDING**
- **Current situation:** `market_observations.AT.price_value` = 33990 EUR; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: AT offer not yet in reference inventory; B002 candidate AT observations absent in reference DB; row held in research
- **Proposed correction:** 33590 EUR; required action: Owner approves official AT gross price EUR 33,590 for Inster CROSS LINE 49 kWh and the trim alias Cross -> Cross Line. Supersede dealer-domain 33,990 research-only price. Month-only date (Juli 2026) needs explicit treatment.
- **Evidence:** TERMINUS-B005-S017 — Hyundai Austria Inster Preisliste Juli 2026; sha256: `2141b441a7014fdf1b953f907d5de2a9c5768b950dd3c33523c5ae9e1313c7b8`; archive relative path: `b005_supplemental/017.bin`
- **Exact source page or locator:** Preisliste Juli 2026 — CROSS LINE 49 kWh 84,5/115 kW; gross incl. NoVA, MwSt and transport; original label: CROSS LINE 49 kWh list price (AT); original value: 33.590 EUR
- **Effective date:** 2026-07 (MONTH)
- **Recommended action:** Adopt EUR 33,590. Official Hyundai Austria July 2026 price list lists CROSS LINE 49 kWh 84,5/115 kW at EUR 33,590 gross. Map B002 trim Cross to AT Cross Line. Discard dealer 33,990 as superseded.
- **Approval consequence:** Official AT price EUR 33,590 replaces dealer research-only 33,990; month precision is explicit.
- **Rejection consequence:** Dealer-domain 33,990 remains the only price candidate for Cross.
- **Remaining risk:** Effective date month only; dealer 33,990 from January 2026 was already research-only.
- **Candidate row digest (reference row, ledger_admission.digest):** `716e55b2b52e01ffebf71da8782d2b9e3d05abbbe9e2ffe75702750d0752b3e6`

### PRICE-AT-HYUNDAI-TREND42-29390 — RESEARCH_ONLY

- **Decision ID:** `PRICE-AT-HYUNDAI-TREND42-29390`
- **Vehicle:** Hyundai Inster 42 kWh Trend (MY 2026, market AT) — canonical `hyundai.inster.42-kwh.trend.fwd.bev`; existing canonical `hyundai.inster.42-kwh.trend.fwd.bev`
- **Decision category:** AT_PRICE_OBSERVATION; human approval status: **PENDING**
- **Current situation:** `market_observations.AT.price_value` = null EUR; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: AT price candidate is dealer-domain only; official July 2026 AT lineup does not list Trend
- **Proposed correction:** 29390 EUR; required action: Do not approve production. Keep EUR 29390 as research-only dealer evidence. Official Hyundai Austria July 2026 price list lists only Smart Line / Comfort Line / Cross Line, so Trend is not offered in AT.
- **Evidence:** B002 AT price register — dealer lietz.hyundai.at Inster Preisblatt Jänner 2026; sha256: `fb8f73eb7e2b98ccd48157fb60785abd5c8fdeb17bf87b8380e5c61000508b0a`; archive relative path: `b005_original/041.bin`
- **Exact source page or locator:** Seite 1 — Preisliste Jänner 2026, TREND LINE 42 kWh 115 PS (85 kW); original label: UVP inkl. NoVA + MwSt in €; original value: 29390 EUR
- **Effective date:** null (MONTH_ONLY)
- **Recommended action:** Keep as research-only dealer candidate and mark AT not offered via the market decision. Obtain official OEM/importer evidence if owner wants to revisit.
- **Approval consequence:** No production approval; dealer candidate stays research-only.
- **Rejection consequence:** Dealer price may look like approved list price.
- **Remaining risk:** Dealer source (not OEM/importer), trim line mapping unconfirmed, month-only date, and evidence of non-offer in AT.
- **Candidate row digest (reference row, ledger_admission.digest):** `8c8f41701951f6ee79da83693feb0d370a97d9c1e63816651be2e8dcb7c80572`

### PRICE-AT-HYUNDAI-TREND49-31390 — RESEARCH_ONLY

- **Decision ID:** `PRICE-AT-HYUNDAI-TREND49-31390`
- **Vehicle:** Hyundai Inster 49 kWh Trend (MY 2026, market AT) — canonical `hyundai.inster.49-kwh.trend.fwd.bev`; existing canonical `hyundai.inster.49-kwh.trend.fwd.bev`
- **Decision category:** AT_PRICE_OBSERVATION; human approval status: **PENDING**
- **Current situation:** `market_observations.AT.price_value` = null EUR; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: AT price candidate is dealer-domain only; official July 2026 AT lineup does not list Trend
- **Proposed correction:** 31390 EUR; required action: Do not approve production. Keep EUR 31390 as research-only dealer evidence. Official Hyundai Austria July 2026 price list lists only Smart Line / Comfort Line / Cross Line, so Trend is not offered in AT.
- **Evidence:** B002 AT price register — dealer lietz.hyundai.at Inster Preisblatt Jänner 2026; sha256: `fb8f73eb7e2b98ccd48157fb60785abd5c8fdeb17bf87b8380e5c61000508b0a`; archive relative path: `b005_original/041.bin`
- **Exact source page or locator:** Seite 1 — Preisliste Jänner 2026, TREND LINE 49 kWh 115 PS (85 kW); original label: UVP inkl. NoVA + MwSt in €; original value: 31390 EUR
- **Effective date:** null (MONTH_ONLY)
- **Recommended action:** Keep as research-only dealer candidate and mark AT not offered via the market decision. Obtain official OEM/importer evidence if owner wants to revisit.
- **Approval consequence:** No production approval; dealer candidate stays research-only.
- **Rejection consequence:** Dealer price may look like approved list price.
- **Remaining risk:** Dealer source (not OEM/importer), trim line mapping unconfirmed, month-only date, and evidence of non-offer in AT.
- **Candidate row digest (reference row, ledger_admission.digest):** `1ea32c880e407bd6fef8a7850d33b0864e87075d879d9af74771f14488e8aa91`

### PRICE-AT-OPEL-34610 — MISSING_EVIDENCE

- **Decision ID:** `PRICE-AT-OPEL-34610`
- **Vehicle:** Opel Frontera Electric GS (MY 2026, market AT) — canonical `opel.frontera-electric.gs.fwd.bev`; existing canonical `opel.frontera-electric.gs.fwd.bev`
- **Decision category:** AT_PRICE_OBSERVATION; human approval status: **PENDING**
- **Current situation:** `market_observations.AT.price_value` = null EUR; identity verification: IDENTITY_UNRESOLVED; existing hold: identity unresolved; all official AT sources 403/404
- **Proposed correction:** null EUR; required action: Obtain official Opel Austria price evidence for exact Frontera Electric GS variant and official identity confirmation. Do not accept the 34,610 candidate from search snippets.
- **Evidence:** TERMINUS-B005-S020/S034/S035/S043/S045 — Opel AT sources (HTTP 403/404; no bytes); sha256: `null`; archive relative path: `null`
- **Exact source page or locator:** Official Opel AT datasheet/offer pages returned HTTP 403; Denzel PDF returned 404; search snippets not accepted; original label: null; original value: candidate 34.610 EUR — unverified
- **Effective date:** null (NONE_DOCUMENTED)
- **Recommended action:** Keep candidate EUR 34,610 unverified. Treat as missing evidence until official source bytes are available.
- **Approval consequence:** No price approved; gap remains recorded.
- **Rejection consequence:** Unverified candidate remains unresolved.
- **Remaining risk:** Official pages blocked (403) and Denzel PDF 404; trim naming/identity unresolved.
- **Candidate row digest (reference row, ledger_admission.digest):** `9080c20d840896777a64b0538fc751eebe0155b9fb38d70caccd17be6c42bd23`


## Group H — Market non-availability (6 decisions)

Six reported NOT_OFFERED_IN_AT configurations. Owner must approve market scope. Do not automatically treat any as admitted in Germany.

### MKT-NOT-OFFERED-LUCID-GRAVITY — READY_FOR_OWNER_DECISION

- **Decision ID:** `MKT-NOT-OFFERED-LUCID-GRAVITY`
- **Vehicle:** Lucid Gravity Grand Touring AWD (MY 2026, market AT) — canonical `lucid.gravity.grand-touring.awd.bev`; existing canonical `lucid.gravity.grand-touring.awd.bev`
- **Decision category:** MARKET_NON_AVAILABILITY; human approval status: **PENDING**
- **Current situation:** `applicable_markets.AT` = DE-only research identity; DE price 119300.0; B002 AT price candidate/gap exists ; identity verification: IDENTITY_RESOLVED_NOT_OFFERED_IN_AT; existing hold: row identity_status=UNRESOLVED_OBSERVATION; AT not offered in official evidence
- **Proposed correction:** AT NOT_OFFERED; exclude AT from applicable_markets pending owner approval; do not automatically admit in DE; required action: Owner approves market scope as DE-only (AT excluded) based on the official non-availability evidence. Do not treat this vehicle as automatically admitted in Germany.
- **Evidence:** TERMINUS-B005-S036 — Lucid de-de Gravity page; sha256: `e71605cb4580a11befa54bfcf2c3ca049a86ab903bab70a9bdcd1f3857d65eb2`; archive relative path: `b005_supplemental/036.bin`
- **Exact source page or locator:** Official Lucid de-de model page: Germany/Switzerland market only; no Austria offer; original label: market availability; original value: Germany/Switzerland only; no Austria market/offer
- **Recommended action:** Exclude AT for this configuration. Keep DE as a separate research scope only; admission in DE still needs the full admission review.
- **Approval consequence:** AT is removed from proposed applicable markets; the row stays out of admission until all DE requirements and an independent review pass.
- **Rejection consequence:** AT remains an open missing-price gap for a configuration that is not offered in Austria.
- **Remaining risk:** Owner may require an importer non-availability statement for a formal scope record; DE admission is not granted by this decision.
- **Candidate row digest (reference row, ledger_admission.digest):** `0fecb791f02e8b160cdcef9d97d1ff2ebb9d44060f9e1ea44281c5bfe56e24e7`

### MKT-NOT-OFFERED-RENAULT-ADVANCE — READY_FOR_OWNER_DECISION

- **Decision ID:** `MKT-NOT-OFFERED-RENAULT-ADVANCE`
- **Vehicle:** Renault R4 E-Tech 52 kWh Advance (MY 2026, market AT) — canonical `renault.r4-e-tech.52-kwh.advance.bev`; existing canonical `renault.r4-e-tech.52-kwh.advance.bev`
- **Decision category:** MARKET_NON_AVAILABILITY; human approval status: **PENDING**
- **Current situation:** `applicable_markets.AT` = DE-only research identity; DE price 31880.0; B002 AT price candidate/gap exists ; identity verification: IDENTITY_RESOLVED_NOT_OFFERED_IN_AT; existing hold: row identity_status=UNRESOLVED_OBSERVATION; AT not offered in official evidence
- **Proposed correction:** AT NOT_OFFERED; exclude AT from applicable_markets pending owner approval; do not automatically admit in DE; required action: Owner approves market scope as DE-only (AT excluded) based on the official non-availability evidence. Do not treat this vehicle as automatically admitted in Germany.
- **Evidence:** TERMINUS-B002-S051 — Renault AT R4 E-Tech price list; sha256: `8afb0ed6b9c58f84f57886488c8c7e05763b5cc41a36765a78eec4f9697f2d1a`; archive relative path: `b005_original/051.bin`
- **Exact source page or locator:** Official Renault AT R4 E-Tech price list — model lineup Evolution/Techno/Iconic; Advance not listed; original label: AT model lineup; original value: Evolution / Techno / Iconic; Advance is not in the Austrian lineup
- **Recommended action:** Exclude AT for this configuration. Keep DE as a separate research scope only; admission in DE still needs the full admission review.
- **Approval consequence:** AT is removed from proposed applicable markets; the row stays out of admission until all DE requirements and an independent review pass.
- **Rejection consequence:** AT remains an open missing-price gap for a configuration that is not offered in Austria.
- **Remaining risk:** Owner may require an importer non-availability statement for a formal scope record; DE admission is not granted by this decision.
- **Candidate row digest (reference row, ledger_admission.digest):** `ca774454256ab8d5d8450078c70df599179e78b3c38f1f9d05d6ef57817273eb`

### MKT-NOT-OFFERED-HYUNDAI-42-TREND — READY_FOR_OWNER_DECISION

- **Decision ID:** `MKT-NOT-OFFERED-HYUNDAI-42-TREND`
- **Vehicle:** Hyundai Inster 42 kWh Trend (MY 2026, market AT) — canonical `hyundai.inster.42-kwh.trend.fwd.bev`; existing canonical `hyundai.inster.42-kwh.trend.fwd.bev`
- **Decision category:** MARKET_NON_AVAILABILITY; human approval status: **PENDING**
- **Current situation:** `applicable_markets.AT` = DE-only research identity; DE price 26650.0; B002 AT price candidate/gap exists ; identity verification: IDENTITY_RESOLVED_NOT_OFFERED_IN_AT; existing hold: row identity_status=UNRESOLVED_OBSERVATION; AT not offered in official evidence
- **Proposed correction:** AT NOT_OFFERED; exclude AT from applicable_markets pending owner approval; do not automatically admit in DE; required action: Owner approves market scope as DE-only (AT excluded) based on the official non-availability evidence. Do not treat this vehicle as automatically admitted in Germany.
- **Evidence:** TERMINUS-B005-S017 — Hyundai Austria Inster Preisliste Juli 2026; sha256: `2141b441a7014fdf1b953f907d5de2a9c5768b950dd3c33523c5ae9e1313c7b8`; archive relative path: `b005_supplemental/017.bin`
- **Exact source page or locator:** Preisliste Juli 2026 and hyundai.at/inster/preise — lineup Smart Line / Comfort Line / Cross Line only; original label: AT model lineup; original value: only Smart Line / Comfort Line / Cross Line; Trend is not offered in AT
- **Recommended action:** Exclude AT for this configuration. Keep DE as a separate research scope only; admission in DE still needs the full admission review.
- **Approval consequence:** AT is removed from proposed applicable markets; the row stays out of admission until all DE requirements and an independent review pass.
- **Rejection consequence:** AT remains an open missing-price gap for a configuration that is not offered in Austria.
- **Remaining risk:** Owner may require an importer non-availability statement for a formal scope record; DE admission is not granted by this decision.
- **Candidate row digest (reference row, ledger_admission.digest):** `8c8f41701951f6ee79da83693feb0d370a97d9c1e63816651be2e8dcb7c80572`

### MKT-NOT-OFFERED-HYUNDAI-49-TREND — READY_FOR_OWNER_DECISION

- **Decision ID:** `MKT-NOT-OFFERED-HYUNDAI-49-TREND`
- **Vehicle:** Hyundai Inster 49 kWh Trend (MY 2026, market AT) — canonical `hyundai.inster.49-kwh.trend.fwd.bev`; existing canonical `hyundai.inster.49-kwh.trend.fwd.bev`
- **Decision category:** MARKET_NON_AVAILABILITY; human approval status: **PENDING**
- **Current situation:** `applicable_markets.AT` = DE-only research identity; DE price 28150.0; B002 AT price candidate/gap exists ; identity verification: IDENTITY_RESOLVED_NOT_OFFERED_IN_AT; existing hold: row identity_status=UNRESOLVED_OBSERVATION; AT not offered in official evidence
- **Proposed correction:** AT NOT_OFFERED; exclude AT from applicable_markets pending owner approval; do not automatically admit in DE; required action: Owner approves market scope as DE-only (AT excluded) based on the official non-availability evidence. Do not treat this vehicle as automatically admitted in Germany.
- **Evidence:** TERMINUS-B005-S017 — Hyundai Austria Inster Preisliste Juli 2026; sha256: `2141b441a7014fdf1b953f907d5de2a9c5768b950dd3c33523c5ae9e1313c7b8`; archive relative path: `b005_supplemental/017.bin`
- **Exact source page or locator:** Preisliste Juli 2026 and hyundai.at/inster/preise — lineup Smart Line / Comfort Line / Cross Line only; original label: AT model lineup; original value: only Smart Line / Comfort Line / Cross Line; Trend is not offered in AT
- **Recommended action:** Exclude AT for this configuration. Keep DE as a separate research scope only; admission in DE still needs the full admission review.
- **Approval consequence:** AT is removed from proposed applicable markets; the row stays out of admission until all DE requirements and an independent review pass.
- **Rejection consequence:** AT remains an open missing-price gap for a configuration that is not offered in Austria.
- **Remaining risk:** Owner may require an importer non-availability statement for a formal scope record; DE admission is not granted by this decision.
- **Candidate row digest (reference row, ledger_admission.digest):** `1ea32c880e407bd6fef8a7850d33b0864e87075d879d9af74771f14488e8aa91`

### MKT-NOT-OFFERED-HYUNDAI-49-LOUNGE — READY_FOR_OWNER_DECISION

- **Decision ID:** `MKT-NOT-OFFERED-HYUNDAI-49-LOUNGE`
- **Vehicle:** Hyundai Inster 49 kWh Lounge (MY 2026, market AT) — canonical `hyundai.inster.49-kwh.lounge.fwd.bev`; existing canonical `hyundai.inster.49-kwh.lounge.fwd.bev`
- **Decision category:** MARKET_NON_AVAILABILITY; human approval status: **PENDING**
- **Current situation:** `applicable_markets.AT` = DE-only research identity; DE price 29850.0; B002 AT price candidate/gap exists ; identity verification: IDENTITY_RESOLVED_NOT_OFFERED_IN_AT; existing hold: row identity_status=UNRESOLVED_OBSERVATION; AT not offered in official evidence
- **Proposed correction:** AT NOT_OFFERED; exclude AT from applicable_markets pending owner approval; do not automatically admit in DE; required action: Owner approves market scope as DE-only (AT excluded) based on the official non-availability evidence. Do not treat this vehicle as automatically admitted in Germany.
- **Evidence:** TERMINUS-B005-S017 — Hyundai Austria Inster Preisliste Juli 2026; sha256: `2141b441a7014fdf1b953f907d5de2a9c5768b950dd3c33523c5ae9e1313c7b8`; archive relative path: `b005_supplemental/017.bin`
- **Exact source page or locator:** Preisliste Juli 2026 and hyundai.at/inster/preise — lineup Smart Line / Comfort Line / Cross Line only; original label: AT model lineup; original value: only Smart Line / Comfort Line / Cross Line; Lounge is not offered in AT
- **Recommended action:** Exclude AT for this configuration. Keep DE as a separate research scope only; admission in DE still needs the full admission review.
- **Approval consequence:** AT is removed from proposed applicable markets; the row stays out of admission until all DE requirements and an independent review pass.
- **Rejection consequence:** AT remains an open missing-price gap for a configuration that is not offered in Austria.
- **Remaining risk:** Owner may require an importer non-availability statement for a formal scope record; DE admission is not granted by this decision.
- **Candidate row digest (reference row, ledger_admission.digest):** `0a84cfe847ac78e27b5e8d793c6d07df9bb038c4db7e47054d3f990ba4f329a1`

### MKT-NOT-OFFERED-HYUNDAI-49-PRIME — READY_FOR_OWNER_DECISION

- **Decision ID:** `MKT-NOT-OFFERED-HYUNDAI-49-PRIME`
- **Vehicle:** Hyundai Inster 49 kWh Prime (MY 2026, market AT) — canonical `hyundai.inster.49-kwh.prime.fwd.bev`; existing canonical `hyundai.inster.49-kwh.prime.fwd.bev`
- **Decision category:** MARKET_NON_AVAILABILITY; human approval status: **PENDING**
- **Current situation:** `applicable_markets.AT` = DE-only research identity; DE price 30850.0; B002 AT price candidate/gap exists ; identity verification: IDENTITY_RESOLVED_NOT_OFFERED_IN_AT; existing hold: row identity_status=UNRESOLVED_OBSERVATION; AT not offered in official evidence
- **Proposed correction:** AT NOT_OFFERED; exclude AT from applicable_markets pending owner approval; do not automatically admit in DE; required action: Owner approves market scope as DE-only (AT excluded) based on the official non-availability evidence. Do not treat this vehicle as automatically admitted in Germany.
- **Evidence:** TERMINUS-B005-S017 — Hyundai Austria Inster Preisliste Juli 2026; sha256: `2141b441a7014fdf1b953f907d5de2a9c5768b950dd3c33523c5ae9e1313c7b8`; archive relative path: `b005_supplemental/017.bin`
- **Exact source page or locator:** Preisliste Juli 2026 and hyundai.at/inster/preise — lineup Smart Line / Comfort Line / Cross Line only; original label: AT model lineup; original value: only Smart Line / Comfort Line / Cross Line; Prime is not offered in AT
- **Recommended action:** Exclude AT for this configuration. Keep DE as a separate research scope only; admission in DE still needs the full admission review.
- **Approval consequence:** AT is removed from proposed applicable markets; the row stays out of admission until all DE requirements and an independent review pass.
- **Rejection consequence:** AT remains an open missing-price gap for a configuration that is not offered in Austria.
- **Remaining risk:** Owner may require an importer non-availability statement for a formal scope record; DE admission is not granted by this decision.
- **Candidate row digest (reference row, ledger_admission.digest):** `f1673c34d9b8df4d073f44a1beb3323a0721ae757019a27620a562ee24dfbd44`


## Group I — Identity resolutions (20 decisions)

Resolved identities at research level outside Group A. Owner confirmation is still pending and does not approve admission.

### ID-RESOLVE-HYUNDAI-INSTER-42-KWH-TREND-FWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `ID-RESOLVE-HYUNDAI-INSTER-42-KWH-TREND-FWD-BEV`
- **Vehicle:** Hyundai Inster 42 kWh Trend (MY 2026, market DE) — canonical `hyundai.inster.42-kwh.trend.fwd.bev`
- **Decision category:** IDENTITY_RESOLUTION; human approval status: **PENDING**
- **Current situation:** `identity_status` = UNRESOLVED_OBSERVATION ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** RESOLVED_RESEARCH_LEVEL; required action: Owner confirms the research-level identity resolution for this configuration. Confirmation does not approve admission.
- **Evidence:** TERMINUS-B005-S017 — B005 identity review evidence; sha256: `2141b441a7014fdf1b953f907d5de2a9c5768b950dd3c33523c5ae9e1313c7b8`; archive relative path: `b005_supplemental/017.bin`
- **Exact source page or locator:** B005 identity_review_b005.json — evidence for identity resolution of hyundai.inster.42-kwh.trend.fwd.bev; original label: identity evidence; original value: German ADAC market identity exists, but official Hyundai Austria July 2026 price list lists only Smart Line / Comfort Line / Cross Line; this trim is not offered in Austria.
- **Recommended action:** Accept the commercial identity as resolved at research level based on the cited source evidence; keep admission pending until the full row is reviewed.
- **Approval consequence:** Identity status may later be set to resolved in an owner-approved change if the full row passes admission.
- **Rejection consequence:** Identity stays unresolved and the row remains held in research.
- **Remaining risk:** Identity resolved for DE market; AT is not offered; DE admission is not automatic.
- **Candidate row digest (reference row, ledger_admission.digest):** `8c8f41701951f6ee79da83693feb0d370a97d9c1e63816651be2e8dcb7c80572`

### ID-RESOLVE-HYUNDAI-INSTER-49-KWH-CROSS-FWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `ID-RESOLVE-HYUNDAI-INSTER-49-KWH-CROSS-FWD-BEV`
- **Vehicle:** Hyundai Inster 49 kWh Cross (MY 2026, market DE/AT) — canonical `hyundai.inster.49-kwh.cross.fwd.bev`
- **Decision category:** IDENTITY_RESOLUTION; human approval status: **PENDING**
- **Current situation:** `identity_status` = UNRESOLVED_OBSERVATION ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** RESOLVED_RESEARCH_LEVEL; required action: Owner confirms the research-level identity resolution for this configuration. Confirmation does not approve admission.
- **Evidence:** TERMINUS-B005-S017 — B005 identity review evidence; sha256: `2141b441a7014fdf1b953f907d5de2a9c5768b950dd3c33523c5ae9e1313c7b8`; archive relative path: `b005_supplemental/017.bin`
- **Exact source page or locator:** B005 identity_review_b005.json — evidence for identity resolution of hyundai.inster.49-kwh.cross.fwd.bev; original label: identity evidence; original value: Official Hyundai Austria July 2026 list CROSS LINE 49 kWh 84.5/115 kW matches B002 Cross 49 kWh 85 kW; AT alias Cross Line.
- **Recommended action:** Accept the commercial identity as resolved at research level based on the cited source evidence; keep admission pending until the full row is reviewed.
- **Approval consequence:** Identity status may later be set to resolved in an owner-approved change if the full row passes admission.
- **Rejection consequence:** Identity stays unresolved and the row remains held in research.
- **Remaining risk:** Human approval pending; generation, AT own weight and AT price/effective-date evidence remain open.
- **Candidate row digest (reference row, ledger_admission.digest):** `716e55b2b52e01ffebf71da8782d2b9e3d05abbbe9e2ffe75702750d0752b3e6`

### ID-RESOLVE-HYUNDAI-INSTER-49-KWH-LOUNGE-FWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `ID-RESOLVE-HYUNDAI-INSTER-49-KWH-LOUNGE-FWD-BEV`
- **Vehicle:** Hyundai Inster 49 kWh Lounge (MY 2026, market DE) — canonical `hyundai.inster.49-kwh.lounge.fwd.bev`
- **Decision category:** IDENTITY_RESOLUTION; human approval status: **PENDING**
- **Current situation:** `identity_status` = UNRESOLVED_OBSERVATION ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** RESOLVED_RESEARCH_LEVEL; required action: Owner confirms the research-level identity resolution for this configuration. Confirmation does not approve admission.
- **Evidence:** TERMINUS-B005-S017 — B005 identity review evidence; sha256: `2141b441a7014fdf1b953f907d5de2a9c5768b950dd3c33523c5ae9e1313c7b8`; archive relative path: `b005_supplemental/017.bin`
- **Exact source page or locator:** B005 identity_review_b005.json — evidence for identity resolution of hyundai.inster.49-kwh.lounge.fwd.bev; original label: identity evidence; original value: German ADAC market identity exists, but official Hyundai Austria July 2026 price list lists only Smart Line / Comfort Line / Cross Line; this trim is not offered in Austria.
- **Recommended action:** Accept the commercial identity as resolved at research level based on the cited source evidence; keep admission pending until the full row is reviewed.
- **Approval consequence:** Identity status may later be set to resolved in an owner-approved change if the full row passes admission.
- **Rejection consequence:** Identity stays unresolved and the row remains held in research.
- **Remaining risk:** Identity resolved for DE market; AT is not offered; DE admission is not automatic.
- **Candidate row digest (reference row, ledger_admission.digest):** `0a84cfe847ac78e27b5e8d793c6d07df9bb038c4db7e47054d3f990ba4f329a1`

### ID-RESOLVE-HYUNDAI-INSTER-49-KWH-PRIME-FWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `ID-RESOLVE-HYUNDAI-INSTER-49-KWH-PRIME-FWD-BEV`
- **Vehicle:** Hyundai Inster 49 kWh Prime (MY 2026, market DE) — canonical `hyundai.inster.49-kwh.prime.fwd.bev`
- **Decision category:** IDENTITY_RESOLUTION; human approval status: **PENDING**
- **Current situation:** `identity_status` = UNRESOLVED_OBSERVATION ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** RESOLVED_RESEARCH_LEVEL; required action: Owner confirms the research-level identity resolution for this configuration. Confirmation does not approve admission.
- **Evidence:** TERMINUS-B005-S017 — B005 identity review evidence; sha256: `2141b441a7014fdf1b953f907d5de2a9c5768b950dd3c33523c5ae9e1313c7b8`; archive relative path: `b005_supplemental/017.bin`
- **Exact source page or locator:** B005 identity_review_b005.json — evidence for identity resolution of hyundai.inster.49-kwh.prime.fwd.bev; original label: identity evidence; original value: German ADAC market identity exists, but official Hyundai Austria July 2026 price list lists only Smart Line / Comfort Line / Cross Line; this trim is not offered in Austria.
- **Recommended action:** Accept the commercial identity as resolved at research level based on the cited source evidence; keep admission pending until the full row is reviewed.
- **Approval consequence:** Identity status may later be set to resolved in an owner-approved change if the full row passes admission.
- **Rejection consequence:** Identity stays unresolved and the row remains held in research.
- **Remaining risk:** Identity resolved for DE market; AT is not offered; DE admission is not automatic.
- **Candidate row digest (reference row, ledger_admission.digest):** `f1673c34d9b8df4d073f44a1beb3323a0721ae757019a27620a562ee24dfbd44`

### ID-RESOLVE-HYUNDAI-INSTER-49-KWH-TREND-FWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `ID-RESOLVE-HYUNDAI-INSTER-49-KWH-TREND-FWD-BEV`
- **Vehicle:** Hyundai Inster 49 kWh Trend (MY 2026, market DE) — canonical `hyundai.inster.49-kwh.trend.fwd.bev`
- **Decision category:** IDENTITY_RESOLUTION; human approval status: **PENDING**
- **Current situation:** `identity_status` = UNRESOLVED_OBSERVATION ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** RESOLVED_RESEARCH_LEVEL; required action: Owner confirms the research-level identity resolution for this configuration. Confirmation does not approve admission.
- **Evidence:** TERMINUS-B005-S017 — B005 identity review evidence; sha256: `2141b441a7014fdf1b953f907d5de2a9c5768b950dd3c33523c5ae9e1313c7b8`; archive relative path: `b005_supplemental/017.bin`
- **Exact source page or locator:** B005 identity_review_b005.json — evidence for identity resolution of hyundai.inster.49-kwh.trend.fwd.bev; original label: identity evidence; original value: German ADAC market identity exists, but official Hyundai Austria July 2026 price list lists only Smart Line / Comfort Line / Cross Line; this trim is not offered in Austria.
- **Recommended action:** Accept the commercial identity as resolved at research level based on the cited source evidence; keep admission pending until the full row is reviewed.
- **Approval consequence:** Identity status may later be set to resolved in an owner-approved change if the full row passes admission.
- **Rejection consequence:** Identity stays unresolved and the row remains held in research.
- **Remaining risk:** Identity resolved for DE market; AT is not offered; DE admission is not automatic.
- **Candidate row digest (reference row, ledger_admission.digest):** `1ea32c880e407bd6fef8a7850d33b0864e87075d879d9af74771f14488e8aa91`

### ID-RESOLVE-LUCID-GRAVITY-GRAND-TOURING-AWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `ID-RESOLVE-LUCID-GRAVITY-GRAND-TOURING-AWD-BEV`
- **Vehicle:** Lucid Gravity Grand Touring AWD (MY 2026, market DE) — canonical `lucid.gravity.grand-touring.awd.bev`
- **Decision category:** IDENTITY_RESOLUTION; human approval status: **PENDING**
- **Current situation:** `identity_status` = UNRESOLVED_OBSERVATION ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** RESOLVED_RESEARCH_LEVEL; required action: Owner confirms the research-level identity resolution for this configuration. Confirmation does not approve admission.
- **Evidence:** TERMINUS-B005-S036 — B005 identity review evidence; sha256: `e71605cb4580a11befa54bfcf2c3ca049a86ab903bab70a9bdcd1f3857d65eb2`; archive relative path: `b005_supplemental/036.bin`
- **Exact source page or locator:** B005 identity_review_b005.json — evidence for identity resolution of lucid.gravity.grand-touring.awd.bev; original label: identity evidence; original value: German ADAC commercial identity Grand Touring AWD exists; official Lucid de-de pages show no Austrian market offering.
- **Recommended action:** Accept the commercial identity as resolved at research level based on the cited source evidence; keep admission pending until the full row is reviewed.
- **Approval consequence:** Identity status may later be set to resolved in an owner-approved change if the full row passes admission.
- **Rejection consequence:** Identity stays unresolved and the row remains held in research.
- **Remaining risk:** Identity resolved for DE market; AT is not offered; DE admission is not automatic.
- **Candidate row digest (reference row, ledger_admission.digest):** `0fecb791f02e8b160cdcef9d97d1ff2ebb9d44060f9e1ea44281c5bfe56e24e7`

### ID-RESOLVE-NISSAN-MICRA-40-KWH-ADVANCE-FWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `ID-RESOLVE-NISSAN-MICRA-40-KWH-ADVANCE-FWD-BEV`
- **Vehicle:** Nissan Micra 40 kWh Advance (MY 2026, market DE/AT) — canonical `nissan.micra.40-kwh.advance.fwd.bev`
- **Decision category:** IDENTITY_RESOLUTION; human approval status: **PENDING**
- **Current situation:** `identity_status` = UNRESOLVED_OBSERVATION ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** RESOLVED_RESEARCH_LEVEL; required action: Owner confirms the research-level identity resolution for this configuration. Confirmation does not approve admission.
- **Evidence:** Official AT price evidence — nissan.micra.40-kwh.advance.fwd.bev; sha256: `22ce6c60b9b8fe96ef1946e8a245c35b522c8188c3dfc07357f0ce3a3de06962`; archive relative path: `b005_original/100.bin`
- **Exact source page or locator:** Seite 2 — VERSIONEN, ADVANCE 40 kWh 122 PS (90 kW); original label: Preis inkl. NoVA und inkl. MwSt. (Euro); original value: 30590
- **Recommended action:** Accept the commercial identity as resolved at research level based on the cited source evidence; keep admission pending until the full row is reviewed.
- **Approval consequence:** Identity status may later be set to resolved in an owner-approved change if the full row passes admission.
- **Rejection consequence:** Identity stays unresolved and the row remains held in research.
- **Remaining risk:** Human approval pending; generation, AT own weight and AT price/effective-date evidence remain open.
- **Candidate row digest (reference row, ledger_admission.digest):** `a298cc8c627077ab525c816bb0c16383777ac452124f55c35f5b6583fb00b42e`

### ID-RESOLVE-NISSAN-MICRA-40-KWH-ENGAGE-FWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `ID-RESOLVE-NISSAN-MICRA-40-KWH-ENGAGE-FWD-BEV`
- **Vehicle:** Nissan Micra 40 kWh Engage (MY 2026, market DE/AT) — canonical `nissan.micra.40-kwh.engage.fwd.bev`
- **Decision category:** IDENTITY_RESOLUTION; human approval status: **PENDING**
- **Current situation:** `identity_status` = UNRESOLVED_OBSERVATION ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** RESOLVED_RESEARCH_LEVEL; required action: Owner confirms the research-level identity resolution for this configuration. Confirmation does not approve admission.
- **Evidence:** Official AT price evidence — nissan.micra.40-kwh.engage.fwd.bev; sha256: `22ce6c60b9b8fe96ef1946e8a245c35b522c8188c3dfc07357f0ce3a3de06962`; archive relative path: `b005_original/100.bin`
- **Exact source page or locator:** Seite 2 — VERSIONEN, ENGAGE 40 kWh 122 PS (90 kW); original label: Preis inkl. NoVA und inkl. MwSt. (Euro); original value: 27990
- **Recommended action:** Accept the commercial identity as resolved at research level based on the cited source evidence; keep admission pending until the full row is reviewed.
- **Approval consequence:** Identity status may later be set to resolved in an owner-approved change if the full row passes admission.
- **Rejection consequence:** Identity stays unresolved and the row remains held in research.
- **Remaining risk:** Human approval pending; generation, AT own weight and AT price/effective-date evidence remain open.
- **Candidate row digest (reference row, ledger_admission.digest):** `e2f2029166eb074cc56e2e7879ce81bbe1141f296d07ed84f9ee2df93a115df0`

### ID-RESOLVE-NISSAN-MICRA-52-KWH-EVOLVE-FWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `ID-RESOLVE-NISSAN-MICRA-52-KWH-EVOLVE-FWD-BEV`
- **Vehicle:** Nissan Micra 52 kWh Evolve (MY 2026, market DE/AT) — canonical `nissan.micra.52-kwh.evolve.fwd.bev`
- **Decision category:** IDENTITY_RESOLUTION; human approval status: **PENDING**
- **Current situation:** `identity_status` = UNRESOLVED_OBSERVATION ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** RESOLVED_RESEARCH_LEVEL; required action: Owner confirms the research-level identity resolution for this configuration. Confirmation does not approve admission.
- **Evidence:** Official AT price evidence — nissan.micra.52-kwh.evolve.fwd.bev; sha256: `22ce6c60b9b8fe96ef1946e8a245c35b522c8188c3dfc07357f0ce3a3de06962`; archive relative path: `b005_original/100.bin`
- **Exact source page or locator:** Seite 2 — VERSIONEN, EVOLVE 52 kWh 150 PS (110 kW); original label: Preis inkl. NoVA und inkl. MwSt. (Euro); original value: 34990
- **Recommended action:** Accept the commercial identity as resolved at research level based on the cited source evidence; keep admission pending until the full row is reviewed.
- **Approval consequence:** Identity status may later be set to resolved in an owner-approved change if the full row passes admission.
- **Rejection consequence:** Identity stays unresolved and the row remains held in research.
- **Remaining risk:** Human approval pending; generation, AT own weight and AT price/effective-date evidence remain open.
- **Candidate row digest (reference row, ledger_admission.digest):** `76554855407942c511f6e1c0608c13de4484015076c5de8b7e70d2fb8b567d99`

### ID-RESOLVE-RENAULT-R4-E-TECH-52-KWH-ADVANCE-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `ID-RESOLVE-RENAULT-R4-E-TECH-52-KWH-ADVANCE-BEV`
- **Vehicle:** Renault R4 E-Tech 52 kWh Advance (MY 2026, market DE) — canonical `renault.r4-e-tech.52-kwh.advance.bev`
- **Decision category:** IDENTITY_RESOLUTION; human approval status: **PENDING**
- **Current situation:** `identity_status` = UNRESOLVED_OBSERVATION ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** RESOLVED_RESEARCH_LEVEL; required action: Owner confirms the research-level identity resolution for this configuration. Confirmation does not approve admission.
- **Evidence:** B002 identity resolution register evidence — renault.r4-e-tech.52-kwh.advance.bev; sha256: `75c8ed50b99734f6951f7544521aee14c88d9b38719a792c7187cbaaf2cfb3ec`; archive relative path: `b005_original/018.bin`
- **Exact source page or locator:** B002 identity_resolution_register.json — supporting evidence; original label: identity evidence; original value: Consumption discrepancy resolved to exact variant and equipment; adopt current ADAC exact-variant values without averaging. Generation field remains null in ledger and must be supplied/human-reviewed.
- **Recommended action:** Accept the commercial identity as resolved at research level based on the cited source evidence; keep admission pending until the full row is reviewed.
- **Approval consequence:** Identity status may later be set to resolved in an owner-approved change if the full row passes admission.
- **Rejection consequence:** Identity stays unresolved and the row remains held in research.
- **Remaining risk:** Identity resolved for DE market; AT is not offered; DE admission is not automatic.
- **Candidate row digest (reference row, ledger_admission.digest):** `ca774454256ab8d5d8450078c70df599179e78b3c38f1f9d05d6ef57817273eb`

### ID-RESOLVE-RENAULT-R4-E-TECH-52-KWH-ICONIC-PLEIN-SUD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `ID-RESOLVE-RENAULT-R4-E-TECH-52-KWH-ICONIC-PLEIN-SUD-BEV`
- **Vehicle:** Renault R4 E-Tech 52 kWh Iconic plein sud (MY 2026, market DE/AT) — canonical `renault.r4-e-tech.52-kwh.iconic-plein-sud.bev`
- **Decision category:** IDENTITY_RESOLUTION; human approval status: **PENDING**
- **Current situation:** `identity_status` = UNRESOLVED_OBSERVATION ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** RESOLVED_RESEARCH_LEVEL; required action: Owner confirms the research-level identity resolution for this configuration. Confirmation does not approve admission.
- **Evidence:** B002 identity resolution register evidence — renault.r4-e-tech.52-kwh.iconic-plein-sud.bev; sha256: `7d66e3bf13bf7f7288cede0385eb33b9dedfbcd827bb466491590372a946b60a`; archive relative path: `b005_original/019.bin`
- **Exact source page or locator:** B002 identity_resolution_register.json — supporting evidence; original label: identity evidence; original value: Consumption discrepancy resolved to exact variant and equipment; adopt current ADAC exact-variant values without averaging. Generation field remains null in ledger and must be supplied/human-reviewed.
- **Recommended action:** Accept the commercial identity as resolved at research level based on the cited source evidence; keep admission pending until the full row is reviewed.
- **Approval consequence:** Identity status may later be set to resolved in an owner-approved change if the full row passes admission.
- **Rejection consequence:** Identity stays unresolved and the row remains held in research.
- **Remaining risk:** Human approval pending; generation, AT own weight and AT price/effective-date evidence remain open.
- **Candidate row digest (reference row, ledger_admission.digest):** `9709060ffa26925aaf65577d8dc19498027d32908f254e78a72801df89fc037e`

### ID-RESOLVE-SMART-5-PREMIUM-AWD-AWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `ID-RESOLVE-SMART-5-PREMIUM-AWD-AWD-BEV`
- **Vehicle:** smart #5 Premium AWD (MY 2026, market DE/AT) — canonical `smart.5.premium-awd.awd.bev`
- **Decision category:** IDENTITY_RESOLUTION; human approval status: **PENDING**
- **Current situation:** `identity_status` = UNRESOLVED_OBSERVATION ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** RESOLVED_RESEARCH_LEVEL; required action: Owner confirms the research-level identity resolution for this configuration. Confirmation does not approve admission.
- **Evidence:** B002 identity resolution register evidence — smart.5.premium-awd.awd.bev; sha256: `74e03a62ee44eec03066b5dd360df43cf08cda7c74de7e4bd030d161f455015b`; archive relative path: `b005_original/033.bin`
- **Exact source page or locator:** B002 identity_resolution_register.json — supporting evidence; original label: identity evidence; original value: Identity resolved against official smart/ADAC evidence; does not remove human review or the MY2026 smart Pro hold.
- **Recommended action:** Accept the commercial identity as resolved at research level based on the cited source evidence; keep admission pending until the full row is reviewed.
- **Approval consequence:** Identity status may later be set to resolved in an owner-approved change if the full row passes admission.
- **Rejection consequence:** Identity stays unresolved and the row remains held in research.
- **Remaining risk:** Human approval pending; generation, AT own weight and AT price/effective-date evidence remain open.
- **Candidate row digest (reference row, ledger_admission.digest):** `40e972ca6e69e111577e23e74a7db0459868c719108285974803be7b398b7803`

### ID-RESOLVE-SMART-5-PRO-PLUS-BLACK-COLLECTION-RWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `ID-RESOLVE-SMART-5-PRO-PLUS-BLACK-COLLECTION-RWD-BEV`
- **Vehicle:** smart #5 Pro+ Black Collection (MY 2026, market DE/AT) — canonical `smart.5.pro-plus-black-collection.rwd.bev`
- **Decision category:** IDENTITY_RESOLUTION; human approval status: **PENDING**
- **Current situation:** `identity_status` = UNRESOLVED_OBSERVATION ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** RESOLVED_RESEARCH_LEVEL; required action: Owner confirms the research-level identity resolution for this configuration. Confirmation does not approve admission.
- **Evidence:** B002 identity resolution register evidence — smart.5.pro-plus-black-collection.rwd.bev; sha256: `f6db18c8e4e1a1dca47a34869bcb1e20ec096794ea45fd058512d56fe5b08918`; archive relative path: `b005_original/031.bin`
- **Exact source page or locator:** B002 identity_resolution_register.json — supporting evidence; original label: identity evidence; original value: Identity resolved against official smart/ADAC evidence; does not remove human review or the MY2026 smart Pro hold.
- **Recommended action:** Accept the commercial identity as resolved at research level based on the cited source evidence; keep admission pending until the full row is reviewed.
- **Approval consequence:** Identity status may later be set to resolved in an owner-approved change if the full row passes admission.
- **Rejection consequence:** Identity stays unresolved and the row remains held in research.
- **Remaining risk:** Human approval pending; generation, AT own weight and AT price/effective-date evidence remain open.
- **Candidate row digest (reference row, ledger_admission.digest):** `da7365da9b5f873953ed0acfc80c7297a0a3b182db24bfe36ddec407e1e5ce9a`

### ID-RESOLVE-TOYOTA-URBAN-CRUISER-61-KWH-TEAMPLAYER-FWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `ID-RESOLVE-TOYOTA-URBAN-CRUISER-61-KWH-TEAMPLAYER-FWD-BEV`
- **Vehicle:** Toyota Urban Cruiser 61 kWh Teamplayer (MY 2026, market DE/AT) — canonical `toyota.urban-cruiser.61-kwh.teamplayer.fwd.bev`
- **Decision category:** IDENTITY_RESOLUTION; human approval status: **PENDING**
- **Current situation:** `identity_status` = UNRESOLVED_OBSERVATION ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** RESOLVED_RESEARCH_LEVEL; required action: Owner confirms the research-level identity resolution for this configuration. Confirmation does not approve admission.
- **Evidence:** TERMINUS-B002-S039 — B005 identity review evidence; sha256: `7b9cf8fbc81a68b58c3478eb0c393e80b8d29243f4b4b42b43dccd4f36ba92e9`; archive relative path: `b005_original/039.bin`
- **Exact source page or locator:** B005 identity_review_b005.json — evidence for identity resolution of toyota.urban-cruiser.61-kwh.teamplayer.fwd.bev; original label: identity evidence; original value: Official Toyota Austria price list verifies TEAMPLAYER 61 kWh FWD 128/174; matches B002 Teamplayer 61 kWh.
- **Recommended action:** Accept the commercial identity as resolved at research level based on the cited source evidence; keep admission pending until the full row is reviewed.
- **Approval consequence:** Identity status may later be set to resolved in an owner-approved change if the full row passes admission.
- **Rejection consequence:** Identity stays unresolved and the row remains held in research.
- **Remaining risk:** Human approval pending; generation, AT own weight and AT price/effective-date evidence remain open.
- **Candidate row digest (reference row, ledger_admission.digest):** `585a8f051d51b5338a87b3772efdfef68ec81388a544da027acd0f77a7bf5ecf`

### ID-RESOLVE-VOLKSWAGEN-ID-POLO-37-KWH-LIFE-FWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `ID-RESOLVE-VOLKSWAGEN-ID-POLO-37-KWH-LIFE-FWD-BEV`
- **Vehicle:** Volkswagen ID. Polo 37 kWh Life (MY 2026, market DE/AT) — canonical `volkswagen.id-polo.37-kwh.life.fwd.bev`
- **Decision category:** IDENTITY_RESOLUTION; human approval status: **PENDING**
- **Current situation:** `identity_status` = UNRESOLVED_OBSERVATION ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** RESOLVED_RESEARCH_LEVEL; required action: Owner confirms the research-level identity resolution for this configuration. Confirmation does not approve admission.
- **Evidence:** B002 identity resolution register evidence — volkswagen.id-polo.37-kwh.life.fwd.bev; sha256: `1f8b91974265e795c4ad70731b78329735b7c5dea8010bfc79f16d30e61d61ac`; archive relative path: `b005_original/011.bin`
- **Exact source page or locator:** B002 identity_resolution_register.json — supporting evidence; original label: identity evidence; original value: Identity resolved; power and battery variants kept separate.
- **Recommended action:** Accept the commercial identity as resolved at research level based on the cited source evidence; keep admission pending until the full row is reviewed.
- **Approval consequence:** Identity status may later be set to resolved in an owner-approved change if the full row passes admission.
- **Rejection consequence:** Identity stays unresolved and the row remains held in research.
- **Remaining risk:** Human approval pending; generation, AT own weight and AT price/effective-date evidence remain open.
- **Candidate row digest (reference row, ledger_admission.digest):** `4659019345c643abf63da699b6cf9034faf91a0a2bf9132aac6debb673f78bfd`

### ID-RESOLVE-VOLKSWAGEN-ID-POLO-52-KWH-LIFE-FWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `ID-RESOLVE-VOLKSWAGEN-ID-POLO-52-KWH-LIFE-FWD-BEV`
- **Vehicle:** Volkswagen ID. Polo 52 kWh Life (MY 2026, market DE/AT) — canonical `volkswagen.id-polo.52-kwh.life.fwd.bev`
- **Decision category:** IDENTITY_RESOLUTION; human approval status: **PENDING**
- **Current situation:** `identity_status` = UNRESOLVED_OBSERVATION ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** RESOLVED_RESEARCH_LEVEL; required action: Owner confirms the research-level identity resolution for this configuration. Confirmation does not approve admission.
- **Evidence:** B002 identity resolution register evidence — volkswagen.id-polo.52-kwh.life.fwd.bev; sha256: `518fad6c9797c90393944f93e579a87bc1a1e15f1898fea976acd8b203c009b8`; archive relative path: `b005_original/012.bin`
- **Exact source page or locator:** B002 identity_resolution_register.json — supporting evidence; original label: identity evidence; original value: Identity resolved; power and battery variants kept separate.
- **Recommended action:** Accept the commercial identity as resolved at research level based on the cited source evidence; keep admission pending until the full row is reviewed.
- **Approval consequence:** Identity status may later be set to resolved in an owner-approved change if the full row passes admission.
- **Rejection consequence:** Identity stays unresolved and the row remains held in research.
- **Remaining risk:** Human approval pending; generation, AT own weight and AT price/effective-date evidence remain open.
- **Candidate row digest (reference row, ledger_admission.digest):** `f3ec22f36f979c5babdbe88e2a61913502acc063e279588cda2c5404042c15b3`

### ID-RESOLVE-VOLKSWAGEN-ID-POLO-52-KWH-STYLE-FWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `ID-RESOLVE-VOLKSWAGEN-ID-POLO-52-KWH-STYLE-FWD-BEV`
- **Vehicle:** Volkswagen ID. Polo 52 kWh Style (MY 2026, market DE/AT) — canonical `volkswagen.id-polo.52-kwh.style.fwd.bev`
- **Decision category:** IDENTITY_RESOLUTION; human approval status: **PENDING**
- **Current situation:** `identity_status` = UNRESOLVED_OBSERVATION ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** RESOLVED_RESEARCH_LEVEL; required action: Owner confirms the research-level identity resolution for this configuration. Confirmation does not approve admission.
- **Evidence:** B002 identity resolution register evidence — volkswagen.id-polo.52-kwh.style.fwd.bev; sha256: `5164357f9df668e2c15780438ed2b9ed85f379a20fbf026281397287397eb866`; archive relative path: `b005_original/014.bin`
- **Exact source page or locator:** B002 identity_resolution_register.json — supporting evidence; original label: identity evidence; original value: Identity resolved; power and battery variants kept separate.
- **Recommended action:** Accept the commercial identity as resolved at research level based on the cited source evidence; keep admission pending until the full row is reviewed.
- **Approval consequence:** Identity status may later be set to resolved in an owner-approved change if the full row passes admission.
- **Rejection consequence:** Identity stays unresolved and the row remains held in research.
- **Remaining risk:** Human approval pending; generation, AT own weight and AT price/effective-date evidence remain open.
- **Candidate row digest (reference row, ledger_admission.digest):** `23bd31e105d368432f42003a9587b7787027eddcf4152c40e30174b0a1f3db21`

### ID-RESOLVE-ZEEKR-7X-CORE-RWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `ID-RESOLVE-ZEEKR-7X-CORE-RWD-BEV`
- **Vehicle:** Zeekr 7X Core (MY 2026, market DE/AT) — canonical `zeekr.7x.core.rwd.bev`
- **Decision category:** IDENTITY_RESOLUTION; human approval status: **PENDING**
- **Current situation:** `identity_status` = UNRESOLVED_OBSERVATION ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** RESOLVED_RESEARCH_LEVEL; required action: Owner confirms the research-level identity resolution for this configuration. Confirmation does not approve admission.
- **Evidence:** TERMINUS-B005-S025 — B005 identity review evidence; sha256: `acdeaca1e63a80dba2f16b9047d25c0dfa958661f53ee6f5b28d3a103624100d`; archive relative path: `b005_supplemental/025.bin`
- **Exact source page or locator:** B005 identity_review_b005.json — evidence for identity resolution of zeekr.7x.core.rwd.bev; original label: identity evidence; original value: Official Zeekr Austria price list (Stand 30.11.2026/Dez 2026) names exact trims Core/Long Range/Privilege with matching battery/power; commercial identity resolved, generation proposal separate.
- **Recommended action:** Accept the commercial identity as resolved at research level based on the cited source evidence; keep admission pending until the full row is reviewed.
- **Approval consequence:** Identity status may later be set to resolved in an owner-approved change if the full row passes admission.
- **Rejection consequence:** Identity stays unresolved and the row remains held in research.
- **Remaining risk:** Human approval pending; generation, AT own weight and AT price/effective-date evidence remain open.
- **Candidate row digest (reference row, ledger_admission.digest):** `1e1b52e29db97444d7086c73dd9ffda5a9f1137a1f2733701f2e0c9f550b4aca`

### ID-RESOLVE-ZEEKR-7X-LONG-RANGE-RWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `ID-RESOLVE-ZEEKR-7X-LONG-RANGE-RWD-BEV`
- **Vehicle:** Zeekr 7X Long Range (MY 2026, market DE/AT) — canonical `zeekr.7x.long-range.rwd.bev`
- **Decision category:** IDENTITY_RESOLUTION; human approval status: **PENDING**
- **Current situation:** `identity_status` = UNRESOLVED_OBSERVATION ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** RESOLVED_RESEARCH_LEVEL; required action: Owner confirms the research-level identity resolution for this configuration. Confirmation does not approve admission.
- **Evidence:** TERMINUS-B005-S025 — B005 identity review evidence; sha256: `acdeaca1e63a80dba2f16b9047d25c0dfa958661f53ee6f5b28d3a103624100d`; archive relative path: `b005_supplemental/025.bin`
- **Exact source page or locator:** B005 identity_review_b005.json — evidence for identity resolution of zeekr.7x.long-range.rwd.bev; original label: identity evidence; original value: Official Zeekr Austria price list (Stand 30.11.2026/Dez 2026) names exact trims Core/Long Range/Privilege with matching battery/power; commercial identity resolved, generation proposal separate.
- **Recommended action:** Accept the commercial identity as resolved at research level based on the cited source evidence; keep admission pending until the full row is reviewed.
- **Approval consequence:** Identity status may later be set to resolved in an owner-approved change if the full row passes admission.
- **Rejection consequence:** Identity stays unresolved and the row remains held in research.
- **Remaining risk:** Human approval pending; generation, AT own weight and AT price/effective-date evidence remain open.
- **Candidate row digest (reference row, ledger_admission.digest):** `314922bf252ddca3802873c293af73b8266a26fd23975542e5236c9a51477fce`

### ID-RESOLVE-ZEEKR-7X-PRIVILEGE-AWD-BEV — READY_FOR_OWNER_DECISION

- **Decision ID:** `ID-RESOLVE-ZEEKR-7X-PRIVILEGE-AWD-BEV`
- **Vehicle:** Zeekr 7X Privilege AWD (MY 2026, market DE/AT) — canonical `zeekr.7x.privilege.awd.bev`
- **Decision category:** IDENTITY_RESOLUTION; human approval status: **PENDING**
- **Current situation:** `identity_status` = UNRESOLVED_OBSERVATION ; identity verification: RESOLVED_RESEARCH_LEVEL; existing hold: row identity_status=UNRESOLVED_OBSERVATION
- **Proposed correction:** RESOLVED_RESEARCH_LEVEL; required action: Owner confirms the research-level identity resolution for this configuration. Confirmation does not approve admission.
- **Evidence:** TERMINUS-B005-S025 — B005 identity review evidence; sha256: `acdeaca1e63a80dba2f16b9047d25c0dfa958661f53ee6f5b28d3a103624100d`; archive relative path: `b005_supplemental/025.bin`
- **Exact source page or locator:** B005 identity_review_b005.json — evidence for identity resolution of zeekr.7x.privilege.awd.bev; original label: identity evidence; original value: Official Zeekr Austria price list (Stand 30.11.2026/Dez 2026) names exact trims Core/Long Range/Privilege with matching battery/power; commercial identity resolved, generation proposal separate.
- **Recommended action:** Accept the commercial identity as resolved at research level based on the cited source evidence; keep admission pending until the full row is reviewed.
- **Approval consequence:** Identity status may later be set to resolved in an owner-approved change if the full row passes admission.
- **Rejection consequence:** Identity stays unresolved and the row remains held in research.
- **Remaining risk:** Human approval pending; generation, AT own weight and AT price/effective-date evidence remain open.
- **Candidate row digest (reference row, ledger_admission.digest):** `dd2f4bcfdaf7e92d208144c33c33df49d53b9952666d5e385e4db492463a2126`


## Group J — Technical cells (12 decisions)

12 technical cells: 8 Tesla Highland cells are SOURCE_BLOCKED / MISSING_EVIDENCE; 4 XPENG G9L cells are variant-specific, with AT own weight conditional because the PDF value is OEM Leergewicht, not Austrian statutory Eigengewicht.

### TECH-TESLA-STANDARD-RWD-AT_OWN_WEIGHT_KG — MISSING_EVIDENCE

- **Decision ID:** `TECH-TESLA-STANDARD-RWD-AT_OWN_WEIGHT_KG`
- **Vehicle:** Tesla Model 3 (Highland) Standard RWD (MY 2026, market AT/DE) — canonical `tesla.model-3.highland.standard-rwd.bev`; existing canonical `tesla.model-3.highland.standard-rwd.bev`
- **Decision category:** TESLA_TECHNICAL_CELL; human approval status: **PENDING**
- **Current situation:** `specs.at_own_weight_kg` = 1772 kg; identity verification: RESOLVED_CONFIGURATION; existing hold: identity_status=RESOLVED_CONFIGURATION; value_status UNSUPPORTED_HISTORICAL
- **Proposed correction:** 1772 kg; required action: Obtain official Tesla CoC/Zulassungsbescheinigung or official technical PDF for this field. Do not use snippet or third-party value.
- **Evidence:** B001 technical_discrepancies.json candidate (unverified; Tesla official pages HTTP 403); sha256: `null`; archive relative path: `null`
- **Exact source page or locator:** B001 technical_discrepancies.json — candidate only; official Tesla AT/DE pages returned HTTP 403; original label: null; original value: candidate 1772 kg — unverified
- **Recommended action:** Keep candidate 1772 kg unverified. Keep cell OUT of calculation/admission until official source bytes exist.
- **Approval consequence:** No value approved; cell remains quarantined/unsupported.
- **Rejection consequence:** Candidate remains unverified and blocked.
- **Remaining risk:** Official Tesla AT/DE pages returned HTTP 403 on every attempt; no official CoC/registration document available; third-party/snippet values are not accepted.
- **Candidate row digest (reference row, ledger_admission.digest):** `f4ee034c5be9b49d4fb1c54a35cbada8f4ef9e702d83f3149555f56225c56283`

### TECH-TESLA-STANDARD-RWD-GROSS_VEHICLE_WEIGHT_KG — MISSING_EVIDENCE

- **Decision ID:** `TECH-TESLA-STANDARD-RWD-GROSS_VEHICLE_WEIGHT_KG`
- **Vehicle:** Tesla Model 3 (Highland) Standard RWD (MY 2026, market AT/DE) — canonical `tesla.model-3.highland.standard-rwd.bev`; existing canonical `tesla.model-3.highland.standard-rwd.bev`
- **Decision category:** TESLA_TECHNICAL_CELL; human approval status: **PENDING**
- **Current situation:** `specs.gross_vehicle_weight_kg` = 2199 kg; identity verification: RESOLVED_CONFIGURATION; existing hold: identity_status=RESOLVED_CONFIGURATION; value_status UNSUPPORTED_HISTORICAL
- **Proposed correction:** 2199 kg; required action: Obtain official Tesla CoC/Zulassungsbescheinigung or official technical PDF for this field. Do not use snippet or third-party value.
- **Evidence:** B001 technical_discrepancies.json candidate (unverified; Tesla official pages HTTP 403); sha256: `null`; archive relative path: `null`
- **Exact source page or locator:** B001 technical_discrepancies.json — candidate only; official Tesla AT/DE pages returned HTTP 403; original label: null; original value: candidate 2199 kg — unverified
- **Recommended action:** Keep candidate 2199 kg unverified. Keep cell OUT of calculation/admission until official source bytes exist.
- **Approval consequence:** No value approved; cell remains quarantined/unsupported.
- **Rejection consequence:** Candidate remains unverified and blocked.
- **Remaining risk:** Official Tesla AT/DE pages returned HTTP 403 on every attempt; no official CoC/registration document available; third-party/snippet values are not accepted.
- **Candidate row digest (reference row, ledger_admission.digest):** `f4ee034c5be9b49d4fb1c54a35cbada8f4ef9e702d83f3149555f56225c56283`

### TECH-TESLA-LONG-RANGE-RWD-WLTP_CONSUMPTION_KWH_100KM — MISSING_EVIDENCE

- **Decision ID:** `TECH-TESLA-LONG-RANGE-RWD-WLTP_CONSUMPTION_KWH_100KM`
- **Vehicle:** Tesla Model 3 (Highland) Long Range RWD (MY 2026, market AT/DE) — canonical `tesla.model-3.highland.long-range-rwd.bev`; existing canonical `tesla.model-3.highland.long-range-rwd.bev`
- **Decision category:** TESLA_TECHNICAL_CELL; human approval status: **PENDING**
- **Current situation:** `specs.wltp_consumption_kwh_100km` = 13.6 kWh/100km; identity verification: RESOLVED_CONFIGURATION; existing hold: identity_status=RESOLVED_CONFIGURATION; value_status UNSUPPORTED_HISTORICAL
- **Proposed correction:** 13.6 kWh/100km; required action: Obtain official Tesla CoC/Zulassungsbescheinigung or official technical PDF for this field. Do not use snippet or third-party value.
- **Evidence:** B001 technical_discrepancies.json candidate (unverified; Tesla official pages HTTP 403); sha256: `null`; archive relative path: `null`
- **Exact source page or locator:** B001 technical_discrepancies.json — candidate only; official Tesla AT/DE pages returned HTTP 403; original label: null; original value: candidate 13.6 kWh/100km — unverified
- **Recommended action:** Keep candidate 13.6 kWh/100km unverified. Keep cell OUT of calculation/admission until official source bytes exist.
- **Approval consequence:** No value approved; cell remains quarantined/unsupported.
- **Rejection consequence:** Candidate remains unverified and blocked.
- **Remaining risk:** Official Tesla AT/DE pages returned HTTP 403 on every attempt; no official CoC/registration document available; third-party/snippet values are not accepted.
- **Candidate row digest (reference row, ledger_admission.digest):** `16f3b6f388b4a75b72bdd9ae7222721bc7891ec6324567feafad0fb24d509548`

### TECH-TESLA-LONG-RANGE-RWD-AT_OWN_WEIGHT_KG — MISSING_EVIDENCE

- **Decision ID:** `TECH-TESLA-LONG-RANGE-RWD-AT_OWN_WEIGHT_KG`
- **Vehicle:** Tesla Model 3 (Highland) Long Range RWD (MY 2026, market AT/DE) — canonical `tesla.model-3.highland.long-range-rwd.bev`; existing canonical `tesla.model-3.highland.long-range-rwd.bev`
- **Decision category:** TESLA_TECHNICAL_CELL; human approval status: **PENDING**
- **Current situation:** `specs.at_own_weight_kg` = 1747 kg; identity verification: RESOLVED_CONFIGURATION; existing hold: identity_status=RESOLVED_CONFIGURATION; value_status UNSUPPORTED_HISTORICAL
- **Proposed correction:** 1747 kg; required action: Obtain official Tesla CoC/Zulassungsbescheinigung or official technical PDF for this field. Do not use snippet or third-party value.
- **Evidence:** B001 technical_discrepancies.json candidate (unverified; Tesla official pages HTTP 403); sha256: `null`; archive relative path: `null`
- **Exact source page or locator:** B001 technical_discrepancies.json — candidate only; official Tesla AT/DE pages returned HTTP 403; original label: null; original value: candidate 1747 kg — unverified
- **Recommended action:** Keep candidate 1747 kg unverified. Keep cell OUT of calculation/admission until official source bytes exist.
- **Approval consequence:** No value approved; cell remains quarantined/unsupported.
- **Rejection consequence:** Candidate remains unverified and blocked.
- **Remaining risk:** Official Tesla AT/DE pages returned HTTP 403 on every attempt; no official CoC/registration document available; third-party/snippet values are not accepted.
- **Candidate row digest (reference row, ledger_admission.digest):** `16f3b6f388b4a75b72bdd9ae7222721bc7891ec6324567feafad0fb24d509548`

### TECH-TESLA-LONG-RANGE-RWD-GROSS_VEHICLE_WEIGHT_KG — MISSING_EVIDENCE

- **Decision ID:** `TECH-TESLA-LONG-RANGE-RWD-GROSS_VEHICLE_WEIGHT_KG`
- **Vehicle:** Tesla Model 3 (Highland) Long Range RWD (MY 2026, market AT/DE) — canonical `tesla.model-3.highland.long-range-rwd.bev`; existing canonical `tesla.model-3.highland.long-range-rwd.bev`
- **Decision category:** TESLA_TECHNICAL_CELL; human approval status: **PENDING**
- **Current situation:** `specs.gross_vehicle_weight_kg` = 2149 kg; identity verification: RESOLVED_CONFIGURATION; existing hold: identity_status=RESOLVED_CONFIGURATION; value_status UNSUPPORTED_HISTORICAL
- **Proposed correction:** 2149 kg; required action: Obtain official Tesla CoC/Zulassungsbescheinigung or official technical PDF for this field. Do not use snippet or third-party value.
- **Evidence:** B001 technical_discrepancies.json candidate (unverified; Tesla official pages HTTP 403); sha256: `null`; archive relative path: `null`
- **Exact source page or locator:** B001 technical_discrepancies.json — candidate only; official Tesla AT/DE pages returned HTTP 403; original label: null; original value: candidate 2149 kg — unverified
- **Recommended action:** Keep candidate 2149 kg unverified. Keep cell OUT of calculation/admission until official source bytes exist.
- **Approval consequence:** No value approved; cell remains quarantined/unsupported.
- **Rejection consequence:** Candidate remains unverified and blocked.
- **Remaining risk:** Official Tesla AT/DE pages returned HTTP 403 on every attempt; no official CoC/registration document available; third-party/snippet values are not accepted.
- **Candidate row digest (reference row, ledger_admission.digest):** `16f3b6f388b4a75b72bdd9ae7222721bc7891ec6324567feafad0fb24d509548`

### TECH-TESLA-PERFORMANCE-WLTP_CONSUMPTION_KWH_100KM — MISSING_EVIDENCE

- **Decision ID:** `TECH-TESLA-PERFORMANCE-WLTP_CONSUMPTION_KWH_100KM`
- **Vehicle:** Tesla Model 3 (Highland) Performance (MY 2026, market AT/DE) — canonical `tesla.model-3.highland.performance.bev`; existing canonical `tesla.model-3.highland.performance.bev`
- **Decision category:** TESLA_TECHNICAL_CELL; human approval status: **PENDING**
- **Current situation:** `specs.wltp_consumption_kwh_100km` = 16.5 kWh/100km; identity verification: RESOLVED_CONFIGURATION; existing hold: identity_status=RESOLVED_CONFIGURATION; value_status UNSUPPORTED_HISTORICAL
- **Proposed correction:** 16.5 kWh/100km; required action: Obtain official Tesla CoC/Zulassungsbescheinigung or official technical PDF for this field. Do not use snippet or third-party value.
- **Evidence:** B001 technical_discrepancies.json candidate (unverified; Tesla official pages HTTP 403); sha256: `null`; archive relative path: `null`
- **Exact source page or locator:** B001 technical_discrepancies.json — candidate only; official Tesla AT/DE pages returned HTTP 403; original label: null; original value: candidate 16.5 kWh/100km — unverified
- **Recommended action:** Keep candidate 16.5 kWh/100km unverified. Keep cell OUT of calculation/admission until official source bytes exist.
- **Approval consequence:** No value approved; cell remains quarantined/unsupported.
- **Rejection consequence:** Candidate remains unverified and blocked.
- **Remaining risk:** Official Tesla AT/DE pages returned HTTP 403 on every attempt; no official CoC/registration document available; third-party/snippet values are not accepted.
- **Candidate row digest (reference row, ledger_admission.digest):** `f9d1ac8726e44a3b02ae790a273624affa1357b995c2c8aff608d7bb1d007aa1`

### TECH-TESLA-PERFORMANCE-AT_OWN_WEIGHT_KG — MISSING_EVIDENCE

- **Decision ID:** `TECH-TESLA-PERFORMANCE-AT_OWN_WEIGHT_KG`
- **Vehicle:** Tesla Model 3 (Highland) Performance (MY 2026, market AT/DE) — canonical `tesla.model-3.highland.performance.bev`; existing canonical `tesla.model-3.highland.performance.bev`
- **Decision category:** TESLA_TECHNICAL_CELL; human approval status: **PENDING**
- **Current situation:** `specs.at_own_weight_kg` = 1860 kg; identity verification: RESOLVED_CONFIGURATION; existing hold: identity_status=RESOLVED_CONFIGURATION; value_status UNSUPPORTED_HISTORICAL
- **Proposed correction:** 1860 kg; required action: Obtain official Tesla CoC/Zulassungsbescheinigung or official technical PDF for this field. Do not use snippet or third-party value.
- **Evidence:** B001 technical_discrepancies.json candidate (unverified; Tesla official pages HTTP 403); sha256: `null`; archive relative path: `null`
- **Exact source page or locator:** B001 technical_discrepancies.json — candidate only; official Tesla AT/DE pages returned HTTP 403; original label: null; original value: candidate 1860 kg — unverified
- **Recommended action:** Keep candidate 1860 kg unverified. Keep cell OUT of calculation/admission until official source bytes exist.
- **Approval consequence:** No value approved; cell remains quarantined/unsupported.
- **Rejection consequence:** Candidate remains unverified and blocked.
- **Remaining risk:** Official Tesla AT/DE pages returned HTTP 403 on every attempt; no official CoC/registration document available; third-party/snippet values are not accepted.
- **Candidate row digest (reference row, ledger_admission.digest):** `f9d1ac8726e44a3b02ae790a273624affa1357b995c2c8aff608d7bb1d007aa1`

### TECH-TESLA-PERFORMANCE-GROSS_VEHICLE_WEIGHT_KG — MISSING_EVIDENCE

- **Decision ID:** `TECH-TESLA-PERFORMANCE-GROSS_VEHICLE_WEIGHT_KG`
- **Vehicle:** Tesla Model 3 (Highland) Performance (MY 2026, market AT/DE) — canonical `tesla.model-3.highland.performance.bev`; existing canonical `tesla.model-3.highland.performance.bev`
- **Decision category:** TESLA_TECHNICAL_CELL; human approval status: **PENDING**
- **Current situation:** `specs.gross_vehicle_weight_kg` = 2232 kg; identity verification: RESOLVED_CONFIGURATION; existing hold: identity_status=RESOLVED_CONFIGURATION; value_status UNSUPPORTED_HISTORICAL
- **Proposed correction:** 2232 kg; required action: Obtain official Tesla CoC/Zulassungsbescheinigung or official technical PDF for this field. Do not use snippet or third-party value.
- **Evidence:** B001 technical_discrepancies.json candidate (unverified; Tesla official pages HTTP 403); sha256: `null`; archive relative path: `null`
- **Exact source page or locator:** B001 technical_discrepancies.json — candidate only; official Tesla AT/DE pages returned HTTP 403; original label: null; original value: candidate 2232 kg — unverified
- **Recommended action:** Keep candidate 2232 kg unverified. Keep cell OUT of calculation/admission until official source bytes exist.
- **Approval consequence:** No value approved; cell remains quarantined/unsupported.
- **Rejection consequence:** Candidate remains unverified and blocked.
- **Remaining risk:** Official Tesla AT/DE pages returned HTTP 403 on every attempt; no official CoC/registration document available; third-party/snippet values are not accepted.
- **Candidate row digest (reference row, ledger_admission.digest):** `f9d1ac8726e44a3b02ae790a273624affa1357b995c2c8aff608d7bb1d007aa1`

### TECH-G9L-CONTINUOUS-POWER — READY_FOR_OWNER_DECISION

- **Decision ID:** `TECH-G9L-CONTINUOUS-POWER`
- **Vehicle:** XPeng G9L Standard (MY 2026, market AT/DE) — canonical `xpeng.g9l.standard.rwd.my2026.bev`; existing canonical `xpeng.g9l.2026-launch.rwd-long-range-ultra-7-seater.my2026.bev`
- **Decision category:** XPENG_G9L_TECHNICAL; human approval status: **PENDING**
- **Current situation:** `specs.electric_continuous_power_kw` = 160 kW; identity verification: CONFLATED_IDENTITY_QUARANTINED; existing hold: quarantine notice 716; conflated Standard row; variant split pending
- **Proposed correction:** Variant split required: Long Range Ultra RWD 110 kW (Rear 110); Performance Ultra AWD 160 kW (Front 50 + Rear 110). Candidate 160 kW is not valid for the RWD Standard row.; required action: Owner approves the variant-specific power split and quarantines candidate 160 kW for the conflated RWD Standard row.
- **Evidence:** TERMINUS-B005-S005 — XPENG G9L Technische Daten & Preisliste (AT) PDF; sha256: `18624cfe41f1241b12745763e51245bd2ae60242e0874142806b2e8ae38ea2c7`; archive relative path: `b005_supplemental/005.bin`
- **Exact source page or locator:** Technische Daten & Preisliste_XPENG G9L — table columns Performance Ultra 6-seat / Long Range Ultra 7-seat / Performance Ultra 7-seat; field electric_continuous_power_kw; original label: electric_continuous_power_kw (per variant); original value: Variant split required: Long Range Ultra RWD 110 kW (Rear 110); Performance Ultra AWD 160 kW (Front 50 + Rear 110). Candidate 160 kW is not valid for the RWD Standard row.
- **Effective date:** null (NONE_DOCUMENTED)
- **Recommended action:** Split values by official variant; do not apply 160 kW to any RWD row.
- **Approval consequence:** Variant-specific values apply only after the identity split and owner approval; original Standard row stays quarantined.
- **Rejection consequence:** Conflated row keeps ambiguous/wrong technical value.
- **Remaining risk:** AWD variants receive 160 kW continuous; RWD Long Range receives 110 kW. Original Standard ID remains quarantined.
- **Candidate row digest (reference row, ledger_admission.digest):** `06d4b7f90d05b1506bf0c15387fcd4960689da8a4f50eb12717e19425776e41d`

### TECH-G9L-WLTP-CONSUMPTION — READY_FOR_OWNER_DECISION

- **Decision ID:** `TECH-G9L-WLTP-CONSUMPTION`
- **Vehicle:** XPeng G9L Standard (MY 2026, market AT/DE) — canonical `xpeng.g9l.standard.rwd.my2026.bev`; existing canonical `xpeng.g9l.2026-launch.rwd-long-range-ultra-7-seater.my2026.bev`
- **Decision category:** XPENG_G9L_TECHNICAL; human approval status: **PENDING**
- **Current situation:** `specs.wltp_consumption_kwh_100km` = 21.1 kWh/100km; identity verification: CONFLATED_IDENTITY_QUARANTINED; existing hold: quarantine notice 716; conflated Standard row; variant split pending
- **Proposed correction:** Variant split required: Long Range Ultra RWD 21.1 kWh/100km; Performance Ultra AWD 22.5 kWh/100km. SQLite 22.5 matches AWD; JSON 21.1 matches RWD.; required action: Owner approves the variant-specific WLTP split. Replace the wrong 22.5 assertion on a RWD row with 21.1 for RWD and 22.5 for AWD only.
- **Evidence:** TERMINUS-B005-S005 — XPENG G9L Technische Daten & Preisliste (AT) PDF; sha256: `18624cfe41f1241b12745763e51245bd2ae60242e0874142806b2e8ae38ea2c7`; archive relative path: `b005_supplemental/005.bin`
- **Exact source page or locator:** Technische Daten & Preisliste_XPENG G9L — table columns Performance Ultra 6-seat / Long Range Ultra 7-seat / Performance Ultra 7-seat; field wltp_consumption_kwh_100km; original label: wltp_consumption_kwh_100km (per variant); original value: Variant split required: Long Range Ultra RWD 21.1 kWh/100km; Performance Ultra AWD 22.5 kWh/100km. SQLite 22.5 matches AWD; JSON 21.1 matches RWD.
- **Effective date:** null (NONE_DOCUMENTED)
- **Recommended action:** Split: RWD Long Range -> 21.1; AWD Performance -> 22.5. Assertion 4233 (22.5 with NEXUS-301 provenance) is wrong for a RWD row.
- **Approval consequence:** Variant-specific values apply only after the identity split and owner approval; original Standard row stays quarantined.
- **Rejection consequence:** Conflated row keeps ambiguous/wrong technical value.
- **Remaining risk:** Correct WLTP value and provenance per official AT PDF; no single value on the conflated row.
- **Candidate row digest (reference row, ledger_admission.digest):** `06d4b7f90d05b1506bf0c15387fcd4960689da8a4f50eb12717e19425776e41d`

### TECH-G9L-AT-OWN-WEIGHT — CONDITIONAL_DECISION

- **Decision ID:** `TECH-G9L-AT-OWN-WEIGHT`
- **Vehicle:** XPeng G9L Standard (MY 2026, market AT/DE) — canonical `xpeng.g9l.standard.rwd.my2026.bev`
- **Decision category:** XPENG_G9L_TECHNICAL; human approval status: **PENDING**
- **Current situation:** `specs.at_own_weight_kg` = 2725 kg; identity verification: CONFLATED_IDENTITY_QUARANTINED; existing hold: quarantine notice 716; conflated Standard row; variant split pending
- **Proposed correction:** Variant-specific OEM Leergewicht only: RWD 2700 kg without AHK / 2725 kg with AHK; 6-seat AWD 2760/2785; 7-seat AWD 2800/2825. Candidate 2725 applies only to RWD with AHK. This is an OEM Leergewicht field, not Austrian statutory Eigengewicht; keep AT own weight unresolved.; required action: Owner decides whether to treat the official OEM Leergewicht as a conditional research value only. It cannot satisfy AT_EIGENGEWICHT without approved equivalence and an AT-labelled source.
- **Evidence:** TERMINUS-B005-S005 — XPENG G9L Technische Daten & Preisliste (AT) PDF; sha256: `18624cfe41f1241b12745763e51245bd2ae60242e0874142806b2e8ae38ea2c7`; archive relative path: `b005_supplemental/005.bin`
- **Exact source page or locator:** Technische Daten & Preisliste_XPENG G9L — table columns Performance Ultra 6-seat / Long Range Ultra 7-seat / Performance Ultra 7-seat; field at_own_weight_kg; original label: at_own_weight_kg (per variant); original value: Variant-specific OEM Leergewicht only: RWD 2700 kg without AHK / 2725 kg with AHK; 6-seat AWD 2760/2785; 7-seat AWD 2800/2825. Candidate 2725 applies only to RWD with AHK. This is an OEM Leergewicht field, not Austrian statutory Eigengewicht; keep AT own weight unresolved.
- **Effective date:** null (NONE_DOCUMENTED)
- **Recommended action:** Do not ingest candidate 2725 as at_own_weight_kg. Keep AT own weight unresolved until an official AT statutory Eigengewicht document is obtained.
- **Approval consequence:** Variant-specific values apply only after the identity split and owner approval; original Standard row stays quarantined.
- **Rejection consequence:** Conflated row keeps ambiguous/wrong technical value.
- **Remaining risk:** AT own weight remains missing; admission stays blocked for AT. Need official Austrian CoC/registration Eigengewicht.
- **Candidate row digest (reference row, ledger_admission.digest):** `06d4b7f90d05b1506bf0c15387fcd4960689da8a4f50eb12717e19425776e41d`

### TECH-G9L-GVW — READY_FOR_OWNER_DECISION

- **Decision ID:** `TECH-G9L-GVW`
- **Vehicle:** XPeng G9L Standard (MY 2026, market AT/DE) — canonical `xpeng.g9l.standard.rwd.my2026.bev`; existing canonical `xpeng.g9l.2026-launch.rwd-long-range-ultra-7-seater.my2026.bev`
- **Decision category:** XPENG_G9L_TECHNICAL; human approval status: **PENDING**
- **Current situation:** `specs.gross_vehicle_weight_kg` = 3400 kg; identity verification: CONFLATED_IDENTITY_QUARANTINED; existing hold: quarantine notice 716; conflated Standard row; variant split pending
- **Proposed correction:** Variant split: RWD Long Range 3300 kg; AWD Performance 6-seat 3360 kg; AWD Performance 7-seat 3400 kg. Candidate 3400 exact only for 7-seat AWD Performance Ultra.; required action: Owner approves variant-specific gross vehicle weight from the official AT PDF.
- **Evidence:** TERMINUS-B005-S005 — XPENG G9L Technische Daten & Preisliste (AT) PDF; sha256: `18624cfe41f1241b12745763e51245bd2ae60242e0874142806b2e8ae38ea2c7`; archive relative path: `b005_supplemental/005.bin`
- **Exact source page or locator:** Technische Daten & Preisliste_XPENG G9L — table columns Performance Ultra 6-seat / Long Range Ultra 7-seat / Performance Ultra 7-seat; field gross_vehicle_weight_kg; original label: gross_vehicle_weight_kg (per variant); original value: Variant split: RWD Long Range 3300 kg; AWD Performance 6-seat 3360 kg; AWD Performance 7-seat 3400 kg. Candidate 3400 exact only for 7-seat AWD Performance Ultra.
- **Effective date:** null (NONE_DOCUMENTED)
- **Recommended action:** Split: RWD 3300; AWD 6-seat 3360; AWD 7-seat 3400.
- **Approval consequence:** Variant-specific values apply only after the identity split and owner approval; original Standard row stays quarantined.
- **Rejection consequence:** Conflated row keeps ambiguous/wrong technical value.
- **Remaining risk:** Correct GVW per variant; no universal 3400 on the conflated row.
- **Candidate row digest (reference row, ledger_admission.digest):** `06d4b7f90d05b1506bf0c15387fcd4960689da8a4f50eb12717e19425776e41d`


## 4. Non-actionable evidence and gaps

- Total gap records: **75** (AT_OWN_WEIGHT_UNAVAILABLE=37, AT_PRICE_UNRESOLVED=17, TESLA_TECHNICAL_SOURCE_BLOCKED=8, UNRESOLVED_IDENTITY=13).
- Receipt entries: 152 total; unique keys 148; duplicate entries 4; actionable linked decisions **19**, non-actionable **133**.
- Unresolved identities: 13. Unresolved AT prices: 19. Tesla missing cells: 8. Unavailable source documents (26) are listed in `non_actionable_evidence_gaps.json`.
- Every one of the 152 receipt entries has a per-record classification, linked decision or gap and explanation in `non_actionable_evidence_gaps.json`.

## 5. External acquisition requirements

- Original Austrian own-weight targets: **37**. Confirmed AT-applicable requirements: **13**. Conditional requirements: **24**.
- Classification: AT_APPLICABLE=13, AT_NOT_OFFERED_EVIDENCE_PENDING_APPROVAL=6, DUPLICATE_MAPPING_PENDING=3, IDENTITY_UNRESOLVED=15.
- Distinct external document requirements: **38** (17 confirmed + 21 conditional) in **19** grouped requirements (8 confirmed manufacturer requests, 10 conditional). One request can cover multiple variant documents; 37 targets do not need 37 separate manufacturer inquiries.
- Tesla Highland missing fields: **8** across 3 variants (AT own weight, gross vehicle weight, WLTP consumption per relevant variant).
- Remaining official AT price gaps: **19** (14 identity unresolved + 5 source blocked; smart official AT OEM price list is one grouped confirmed requirement).
- No manufacturer contact, no emails, no new research, no inferred Austrian statutory weight. Equivalence is not approved. See `external_acquisition_requirements.json`.

## 6. Outputs and integrity

- `OWNER-DECISIONS.md`, `owner_decisions.json`, `identity_mapping_decisions.json`, `generation_decisions.json`, `price_decisions.json`, `technical_decisions.json`, `market_applicability_decisions.json`, `non_actionable_evidence_gaps.json`, `external_acquisition_requirements.json`, `source_artifact_index.json`, `SHA256SUMS`.
- All decision records contain the required fields. `human_approval_status` is `PENDING` in every record.
- Source input hashes and the local archive manifest hash are in `source_artifact_index.json`.
