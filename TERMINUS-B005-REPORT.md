# TERMINUS B005 — Final Source Recovery and Targeted Evidence Closure

- Operation: TERMINUS B005
- Agent: Freebuff (FreeBUF)
- Date: 2026-12-17
- Repository: https://github.com/CarAutopsy/carautopsy
- PR: https://github.com/CarAutopsy/carautopsy/pull/543
- Branch: `research/rosetta-europe-ii-terminus-b002`
- Start HEAD: `0eda410ccfcb31d3927ae77458503d454c870c1c`
- Start tree: `04841dc144fd5a7c7b563c509a561a11b2513df4`
- OpenCode reference HEAD: `65226261937d0bdfcb9a34bfc4af84efa0dec49a`
- Production SQLite modified: **No**
- Admission rules modified: **No**
- Merge performed: **No**
- Human review claimed: **No**

## 1. Source archive

All 65 B002 source byte streams were located in the local restricted cache and copied to a separate local restricted archive outside public git. Each archived copy was re-hashed and matched its original SHA-256 exactly. Raw restricted documents are not committed to the public repository; URLs, hashes, sizes, timestamps and storage restrictions are recorded in `source_archive_receipt.json`.

- Original source documents: 65
- Original bytes recovered and hash verified: 65/65
- Supplemental B005 sources retrieved and archived: 28
- Total archived bytes hash-verified: 93
- B005 retrieval failures (`SOURCE_UNAVAILABLE`): 20
- Restricted archive entries: 91 (all except two public RIS statute texts)

## 2. Twelve technical cells

- Tesla Model 3 Highland cells (8): **UNRESOLVED / SOURCE_BLOCKED**. Every official Tesla AT/DE attempt returned HTTP 403; candidate weights and WLTP values remain unverified. No snippet or third-party value was accepted.
- XPENG G9L (4 cells): **RESOLVED AT VARIANT LEVEL, EXISTING CANONICAL ROW QUARANTINED**. Official Austrian G9L price/specification PDF proves Europe has no “Standard” trim and offers Long Range Ultra 7-seat RWD, Performance Ultra 6-seat AWD and Performance Ultra 7-seat AWD. The existing `xpeng.g9l.standard.rwd.my2026.bev` row conflates RWD and AWD data:
  - RWD Long Range Ultra: 110 kW continuous, WLTP 21.1 kWh/100km, 2700 kg without AHK / 2725 kg with AHK, gross 3300 kg, EUR 74,600.
  - AWD Performance Ultra 6-seat: 160 kW continuous, WLTP 22.5, 2760/2785 kg, gross 3360 kg, EUR 85,600.
  - AWD Performance Ultra 7-seat: 160 kW continuous, WLTP 22.5, 2800/2825 kg, gross 3400 kg, EUR 79,600.
- SQLite assertion 4233 (22.5 with `NEXUS-301` provenance on the RWD row) is incorrect for the RWD identity and must not be admitted. Recommendation: quarantine and split into exact official variants.

## 3. smart Pro Austrian price conflict

| Offer | Trim | Market / status | Disposition |
|---|---|---|---|
| EUR 44,600 | smart #5 Pro, 76 kWh, 250 kW, RWD | AT, Pappas dealer page, Stand 07/2026 | Current Pro dealer price candidate; research-only until official OEM/importer gross list is preserved |
| EUR 49,600 | smart #5 Pro+, 100 kWh, 267 kW, RWD | AT, Pappas dealer page | Mis-assigned to Pro; correct trim is Pro+; remove from Pro row |
| EUR 41,790 | Unverified smart #5 card, “Ab 41.790 €” | AT official financing/leasing/cashbuy page | Promotional “ab” price without trim/date/battery/power; quarantine as gross list price |
| EUR 51,400 | smart #5 Pro+ | DE official Line Overview, 12.08.2026 | Current DE Pro+ price, not Pro; keep out of AT |
| EUR 45,900 | smart #5 Pro | DE ended/historical (ADAC ended 08/2026) | Historical/ended; do not substitute into AT |
| EUR 49,000 | smart #5 Pro | AT launch 08.05.2025 | Historical launch price with EcoLift context; not current |

Keep hold `SMART_5_PRO_DE_PRICE_CONFLICT` until owner review.

## 4. XPENG cross-market offers

Four AT offers in the OpenCode reference cited German NEXUS sources. The official Austrian XPENG configurator confirms the same gross prices for the exact trims:

- G6 RWD Long Range: EUR 47,600 (AT configurator)
- G6 AWD Performance: EUR 51,600
- G9 RWD Long Range: EUR 63,600
- G9 AWD Performance: EUR 72,600

Disposition: keep the German NEXUS assertions as German evidence; re-attribute the AT offers to the official Austrian configurator. Quarantine is not required for the values, but the source attribution must be corrected. No production SQLite edits were made.

## 5. Austrian statutory own-weight route

Official legal texts were retrieved:

- KFG 1967 §2 Z31 defines Eigengewicht as the weight of a fully equipped, ready-to-operate vehicle without load, including a full fuel tank or battery.
- KDV 1967 §1k sets the statutory determination for M/N vehicles using actual vehicle mass per EU 2021/535 Annex XIII Part 2 A 1.5 or the CoC, minus 75 kg; for a stated mass range, the maximum value applies; where the CoC explicitly states actual vehicle mass, that stated mass is used.

CarAutopsy admission requires `basis == AT_EIGENGEWICHT`, source kind `OEM`, `COC` or `REGISTRATION`, and market `AT`. This pass did **not** perform the minus-75-kg arithmetic or infer values. No alternative label has been accepted as equivalent. Any equivalence requires authoritative documentation and owner approval before ingestion rules change.

The acquisition register specifies 37 targets, all `UNAVAILABLE`, with the exact required document and official contact/source route per vehicle. No external communication was sent.

## 6. Remaining 30 Austrian prices

- Verified official AT price: **5**
  - Zeekr 7X Core 54,990; Long Range 57,990; Privilege AWD 64,990
  - Hyundai Inster Cross Line 49 kWh 33,590 (trim alias Cross Line)
  - Toyota Urban Cruiser Teamplayer 61 kWh 38,990 (deduplicated against existing B002 verification)
- Not offered in AT: **6** (Lucid Gravity; Hyundai Trend 42, Trend 49, Lounge 49, Prime 49; Renault R4 Advance)
- Identity unresolved: **14** (Volvo ES90 ×4; Fiat Grande Panda 52.8 kWh Pop; Suzuki e Vitara ×3; smart Pro+ Black Collection; smart Premium AWD; Mazda 6e ×3; BMW iX3)
- Source blocked: **5** (smart Pro, Pro+, Premium, BRABUS; Opel Frontera GS)
- Announced not priced: **0**
- Remaining unresolved AT price targets: **19**

## 7. Identity review and generation proposals

- Reviewed the 26 B002 configurations outside the 11 named conflict groups.
- Resolved commercial identity on evidence: **13** (Zeekr 3, Nissan Micra 3, Toyota 1, Lucid 1 not offered AT, Hyundai Inster 5 with trim-alias/not-offered distinctions).
- Still unresolved: **13** (Volvo 4, Fiat 1, Suzuki 3, Mazda 3, Opel 1, BMW 1).
- Generation mapping proposals: **37/37**, all `PROPOSED_NOT_APPROVED`, zero human-approved. Existing taxonomy values were reused where available (`gen1-2026` for VW ID Polo; existing Suzuki e Vitara string; existing Renault E-Tech string); otherwise the existing `genN-YYYY` convention was used and marked for human confirmation. 13 proposals are conditional on identity resolution.

## 8. Deliverables

- `data/research/terminus_b002/source_archive_receipt.json`
- `data/research/terminus_b002/technical_12_cell_resolution.json`
- `data/research/terminus_b002/smart_pro_price_conflict.json`
- `data/research/terminus_b002/xpeng_market_isolation_research.json`
- `data/research/terminus_b002/at_weight_acquisition_register.json`
- `data/research/terminus_b002/remaining_at_price_resolution.json`
- `data/research/terminus_b002/identity_review_b005.json`
- `data/research/terminus_b002/generation_mapping_proposals.json`
- `data/research/terminus_b002/remaining_research_blockers.json` (updated)
- `data/research/terminus_b002/SHA256SUMS` (updated)
- `TERMINUS-B005-REPORT.md`

All source bytes remain in the local restricted archive; only metadata, hashes and extracts are committed. No accepted assertion is marked human-reviewed.
