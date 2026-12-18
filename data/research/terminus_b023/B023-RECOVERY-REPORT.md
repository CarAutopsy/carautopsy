# TERMINUS B023 — Existing Evidence Recovery and Owner Decision Pack

**Operation:** TERMINUS B023  
**Agent:** FreeBUF  
**Generated:** 2026-12-18  
**Authorized PR:** https://github.com/CarAutopsy/carautopsy/pull/543 (branch `research/rosetta-europe-ii-terminus-b002`)  
**Start head / tree:** `be2dd8cda2c96586353380a60826c849b1dd379a` / `9ebc130bd0d5d61090a8c2fa6ecfe6dcf36ec67f`  
**Engineering reference:** `c79e9100947273ad9851083f9100bfded627e1aa` / `3cccca008d9557235630934448a0b02cd9411ef1`  
**Scope:** Existing-evidence recovery for the 89 European market pairs, targeted primary-source recovery, Tesla six, positive controls, conflict resolution, Germany-only six, owner decision batches and external-request reconciliation. No merge, deploy, approval, admission, external contact or form submission.

## Executive result

B023 recovered and matched actual primary documents rather than producing another classification-only register. Existing archives were reused and targeted official fetches were verified by SHA-256. All findings are candidates and are separated from production data; no inventory, SQLite, admission or production-readiness state was changed.

### Newly recovered in B023 versus previously known baseline

| Area | Newly recovered / matched in B023 | Previously known baseline retained |
|---|---|---|
| Source documents | 57 new fetched HTTP-200 documents (minority used in evidence); 1 pre-existing archived documents reused | B005/B002 archive manifest and B020 gap distribution; B018 0 serialization parity failures |
| Offers (89 pairs) | 72 offers document-verified; 71 metadata candidates; 38 explicit day dates; 107/114 have a resolved source URL (40 were missing) | 114 offers examined; all 114 lacked source_kind/source_market/value_status at start; 103 legacy price_basis; 86 no ISO-day date |
| Technical assertions (317 unique row assertions) | 202 document-verified; 165 statutory evidence candidates | 317 assertions across 45 configurations; 0 previously had admissible source classes/basis/value_status |
| Conflicts | 7 of 13 in-89 conflict pairs resolved by document evidence; 6 remain held; Kia EV6 GT-Line outside 89 resolved by B018 quarantine removal (no accepted value) | 9 multi-offer price conflicts + 4 held technical conflict pairs in 89 |
| Tesla Model Y Juniper six | 3/6 pairs have official market price document + identity candidates; 0/6 fully complete | DE ADAC pages fetched; AT official Tesla pages returned HTTP 403 |
| Positive controls | 5/5 controls have recovered supporting documents; 8 secondary JSON-projection findings documented; 30 machine-readable repair candidates | Historic demonstrations, catalog assertions, approximations and research-only assumptions separated per control |
| Germany-only six | 6/6 DE prices document-verified; 1/6 explicit day date; 1/6 complete for proposed DE-only review (Renault R4 Advance) | 6 documented AT non-availability archive hashes verified; AT Eigengewicht not required for proposed DE-only review |
| Owner decisions | 112/112 revalidated against c79; 72 ready decisions batched A–H; 24 conditional; 2 stale digests (0 among ready) | All 112 previous decisions had PENDING human approval; 8 B020 policy proposals kept separate |
| External acquisition | 19 groups reconciled: 9 confirmed, 10 conditional; 3 conditional non-offer groups potentially unnecessary if owner accepts AT non-availability; 19 private German drafts prepared | 19 groups from B017/B012; 0 communications sent |
| Migration / unrecoverable | 1661 migration candidates (0 applied, 0 auto-verified); 417 genuinely unrecoverable field entries of 682 gap entries | Existing inventory gaps remain unmodified until owner approval and OpenCode 2 import |

## 1. Baseline and source-document recovery

- 89 market pairs, 45 unique configurations, 114 offers and 317 unique row-level technical assertions were revalidated against c79; all 89 pair rows are unchanged from B020.
- 112 existing owner decisions were revalidated against c79: **72 READY_FOR_OWNER_DECISION**, **24 CONDITIONAL_DECISION**, **10 MISSING_EVIDENCE**, **3 RESEARCH_ONLY**, **2 DUPLICATE_OBSERVATION**, **1 ALREADY_RESOLVED**. Exactly **2 stale digests**, both Tesla Model 3 Highland Standard RWD missing-evidence technical decisions (`TECH-TESLA-STANDARD-RWD-AT_OWN_WEIGHT_KG`, `TECH-TESLA-STANDARD-RWD-GROSS_VEHICLE_WEIGHT_KG`); **0 of the 72 ready decisions are stale**.
- Source registry: 144 unique documents; 87 pre-existing archive documents available, 1 reused in B023 evidence; 57 new primary documents retrieved; 150/150 hash checks verified, 0 failed; 64 fetch URLs attempted, 57 HTTP 200, 7 failed.
- Restricted raw source bytes remain outside Git. Only URLs, hashes, metadata, extracted fields and locators are published; private German drafts remain outside Git.
- Failed or inaccessible official sources include Tesla official AT/DE design and power pages (HTTP 403); Tesla AT price/CoC evidence is recorded as blocked, not available.

## 2. Offers — 114 examined

- Document-verified offers: **72**; metadata recovery candidates: **71**; value-status VERIFIED candidates: **38**; explicit day price dates recovered: **38**; source URLs resolved: **107/114** (40 were missing).
- Every offer has a full record in `offer_114_recovery.json` with current values, resolved references, source documents, document match, proposed metadata, gaps, conflicts and locators.
- Date rule: only explicit document wording (`Datenstand`, `Stand`, `Preisliste`) was used; copyright, page metadata and test dates were not treated as price effective dates. No dates were manufactured.

## 3. Technical assertions — 317 unique row assertions examined

- Document-verified: **202**; statutory evidence recovered candidates: **165**; by source category: `{"nexus": {"examined": 107, "document_verified": 57, "statutory_recovered": 44}, "R-INT": {"examined": 87, "document_verified": 42, "statutory_recovered": 21}, "atlas": {"examined": 93, "document_verified": 93, "statutory_recovered": 93}, "catalog": {"examined": 30, "document_verified": 10, "statutory_recovered": 7}}`.
- AT own-weight statutory assertions recovered: **0** (all recovered mass values are curb/EU weight, Leergewicht, broad range or derived values; none qualifies as AT Eigengewicht without a manufacturer/CoC source). Continuous-power 30-minute basis recovered: **15**.
- Every assertion has target row/index/field path, record value check, source document hash, locator, verification level and gaps in `assertion_317_recovery.json`.

## 4. Tesla Model Y Juniper six — exact account

- Assessed 6 pairs (Long Range AWD, Long Range RWD, Performance × AT/DE). Official price document recovered for **3/6** pairs, gross basis candidates **3/6**, explicit day price date **0/6**, fully complete documentary reconstruction **0/6**.
- DE: ADAC exact pages 339445 (52,990), 339444 (49,990), 343407 (62,990) were fetched (HTTP 200) and matched with hashes and locators.
- AT: offers resolve to official Tesla design URLs but Tesla returned HTTP 403; no AT price document or AT Eigengewicht was verified. DE assessments do not impose AT-specific requirements. Existing price dates were not promoted to verified day dates where the document did not state an explicit day.
- Full per-pair checklist, conflicts, hashes, locators and remaining review requirements: `tesla_six_complete_assessment.json`.

## 5. Positive controls and secondary projection findings

- Five controls examined: Renault 5 E-Tech Techno 150, Renault Scenic Iconic 220 Long Range, Kia EV3 Air Standard, Tesla Model Y RWD Juniper, Volkswagen ID.3 Neo 79 Style. Supporting documents recovered for **5/5**; 4 are in the 89 pairs.
- Historic demonstrations, catalog accepted assertions, approximate/non-official fields and research-only assumptions are separated per control in `positive_control_recovery.json`; none is an approval.
- **8 secondary JSON-projection findings** (4 controls in 89 pairs × AT/DE) are documented as legacy catalog `field_provenance`/evidence records outside the consolidated inventory projection, consistent with B018's 0 SQLite/JSON serialization parity failures. **30 machine-readable repair candidates** supply target canonical IDs, field paths, original catalog/evidence artifact hashes, source URLs and recovered source document hashes for OpenCode 2.

## 6. Conflicts — 13 in-89 pairs plus Kia EV6 GT-Line

- **7 resolved**, **6 remaining held** among the 13 conflict-affected pairs in the 89.
- Resolved by document evidence: Dacia Spring Journey AT keep 19,690 (PDF Datenstand 26.11.2026); Leapmotor B05 AT keep 28,490 (26,990 promotional); Renault 5 Roland Garros AT keep 36,590 (34,890 Iconic Five); Renault 5 Techno DE keep 29,490 (31,490 rejected/quarantined; official DE page 29,490); Skoda Enyaq 60 AT keep 43,980; Enyaq Coupé 60 AT keep 46,680; Enyaq Coupé 85 AT keep 53,750.
- Remaining held: smart #3 Pro AT (36,300 vs 35,700; official page dynamic/no stable price text), smart #5 Pulse AT (54,100 vs 50,990), plus Dacia Spring Expression AT/DE WLTP range 245 vs 246 and Tesla Model Y Standard RWD AT/DE consumption 13.1 (ADAC test PDF/catalog) vs 13.4 (ADAC online/Nexus) — both alternatives preserved, no accepted value.
- Kia EV6 GT-Line AWD 522/546 range conflict (outside the 89 pairs) is resolved by B018 removal of accepted `wltp_range_km` with both alternatives preserved in quarantine; no accepted value is proposed.

## 7. Germany-only six

- DE prices document-verified for **6/6**; explicit day date **1/6** (Renault R4 Advance, official DE press PDF Stand 14.04.2026, 31,880 EUR); technical assertions fully recovered **1/6** (R4 Advance 7/7); complete proposed DE-only evidence **1/6**; AT non-availability archive hashes verified **6/6**.
- Lucid Gravity Grand Touring and the four Hyundai Inster rows have verified DE prices and 6/7 technical assertions; the remaining gap is 30-minute continuous-power basis on the ADAC page, plus explicit iso-day price dates are not documented (month-only). AT Eigengewicht is not required for the proposed DE-only assessment. All six carry `proposed_decision: PROPOSE_DE_ONLY_MARKET_APPLICABILITY_FOR_OWNER_REVIEW`, not admitted, owner approval required.

## 8. Owner decision pack

- 72 ready factual decisions split into batches A–H: A (20), B (3), C (1), D (13), E (6), F (23), G (5), H (1).
- Each batch and decision in `owner_decision_batches.json` and `OWNER-REVIEW-BATCHES.md` includes decision IDs, canonical IDs, current/proposed values, evidence links, source hashes, locators, conflict disclosure, expected database impact, dependencies, current digest, proposed-resulting-digest status, recommendation and rejection consequence.
- **2 stale digests** are disclosed and isolated from the ready batches; 8 B020 policy proposals are kept separate and are not factual A–H decisions. No approvals are created.

## 9. External acquisition

- 19 groups reconciled: **9 confirmed**, **10 conditional**; **3** conditional non-offer groups (Lucid, Renault, Hyundai = 6 Germany-only rows) are potentially unnecessary if the owner accepts the verified AT non-availability archive evidence and DE-only path.
- All other confirmed/conditional requests still need the stated statutory fields; no request was sent, no form submitted, no owner authorization granted. Drafts are updated in German in a private package outside Git; public official routes only are recorded.

## 10. Migration candidates, unrecoverable fields and boundary

- `evidence_migration_candidates.json`: **1661** proposed entries, all with target canonical ID, market, record path and exact source evidence; **0 applied**, **0 auto-verified**; entries proposing `VERIFIED` are candidate labels only and require human review and owner approval.
- `unrecoverable_fields.json`: **682** field gap entries; **417** genuinely unrecoverable from existing archives/targeted fetches (`{"GENUINELY_UNRECOVERABLE": 417, "REQUIRES_HUMAN_REVIEW": 76, "EXTERNAL_OR_ADDITIONAL_SOURCE_REQUIRED": 189}`).
- No inventory, scripts, SQLite, admission or production-readiness data was modified. No merge/deploy. No external contact. No approval or admission is claimed.

## 11. Artifact map

- `source_document_recovery.json` — recovered source overview and priority evidence
- `source_manifest.json` — document registry with portable SHA-256 metadata
- `offer_114_recovery.json` — 114 offer recovery records
- `assertion_317_recovery.json` — 317 unique row-assertion recovery records
- `tesla_six_complete_assessment.json` — six-pair Tesla documentary checklist
- `positive_control_recovery.json` — 5 controls and 8 projection findings with repair candidates
- `conflict_13_resolution.json` — 13 in-89 conflicts plus Kia EV6 outside-89 resolution
- `germany_only_six_recovery.json` — six DE-only recovery and proposed applicability decisions
- `evidence_migration_candidates.json` — proposed migration candidates for OpenCode 2
- `unrecoverable_fields.json` — unrecovered field register with reasons
- `owner_decision_batches.json` and `OWNER-REVIEW-BATCHES.md` — owner shortlist and batches A–H
- `external_requests_final.json` — reconciled external request groups (private drafts outside Git)
- `SHA256SUMS` — portable hashes for committed artifact blobs

## 12. Final receipt summary

```
OPERATION: TERMINUS B023
AGENT: FreeBUF
START_HEAD: be2dd8cda2c96586353380a60826c849b1dd379a
DATABASE_REFERENCE_HEAD: c79e9100947273ad9851083f9100bfded627e1aa
MARKET_PAIRS_REVALIDATED: 89
OFFERS_EXAMINED: 114
OFFERS_DOCUMENT_VERIFIED: 72
OFFER_METADATA_RECOVERED: 71
OFFICIAL_DATES_RECOVERED: 38
ASSERTIONS_EXAMINED: 317
ASSERTIONS_DOCUMENT_VERIFIED: 202
STATUTORY_EVIDENCE_RECOVERED: 165
SOURCE_DOCUMENTS_REUSED: 1
NEW_PRIMARY_DOCUMENTS_RETRIEVED: 57
SOURCE_HASHES_VERIFIED: 144
TESLA_SIX_RECOVERED: 3/6 price-document candidates; 0/6 fully complete
POSITIVE_CONTROLS_RECOVERED: 5/5 supporting-document candidates
CONFLICTS_RESOLVED: 7 in-89 + Kia EV6 outside-89 by B018 quarantine
CONFLICTS_REMAINING: 6
GERMANY_ONLY_EVIDENCE_COMPLETE: 1/6
OWNER_DECISIONS_READY: 72
OWNER_DECISIONS_CONDITIONAL: 24
STALE_DIGESTS: 2
MIGRATION_CANDIDATES: 1661
GENUINELY_UNRECOVERABLE_FIELDS: 417
CONFIRMED_EXTERNAL_REQUESTS: 9
CONDITIONAL_EXTERNAL_REQUESTS: 10
EXTERNAL_CONTACT_SENT: 0
RESULT_HEAD: see git commit that contains these artifacts (not self-referential inside report)
RESULT_TREE_SHA: see git commit that contains these artifacts
ARTIFACT_HASHES: see SHA256SUMS and final receipt
```

No approval or admission claims.
