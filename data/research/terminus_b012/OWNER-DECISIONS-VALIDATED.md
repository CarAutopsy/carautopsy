# TERMINUS B012 — Validated Owner Decisions

> **B012-R1 CORRECTIVE REVALIDATION UPDATE (2026-12-18):** Revalidated all 48 configurations against the published corrective reference `2509e0d1a3cfb4868ae269d6069b2120a7ff02b4` (tree `8cd5d54c782688be2a23df39d327ec7e0e1fdd9e`). 44 rows unchanged, 4 changed (3 Tesla Model 3 Highland rows and `xpeng.g9l.standard.rwd.my2026.bev`). 14 stale decisions found and repaired/reclassified; 0 stale digests remain. All human approval states remain PENDING; production admission ready is 0. See the B012-R1 section at the end; JSON companion `owner_decisions_validated.json` contains the updated corrective digests and current values.

- Operation: TERMINUS B012 — Owner Decision Validation
- Agent: FreeBUF; Date: 2026-12-18
- PR: https://github.com/CarAutopsy/carautopsy/pull/543 (branch `research/rosetta-europe-ii-terminus-b002`)
- Start HEAD: `912838199c270e6a7c4d039d218111eba82159a2`; start tree: `dfe850aabeba6e4094daa35d299ec5443f1a2e71`
- Database reference for digests: `ebf2c8d6816c3390d023ecf83f9a93df4bfc0183` (tree `7d2a7080b76db3440057716e5fa45647ab4633cd`), read from a separate read-only extraction. Old B010 reference: `f4e23a396800dcb28ca6ae2b3ba31805e36b34cb`.
- B011 reference: `d5fb8d31e25927d8f5f24462c081439fb3fc4e1e` (tree `850202b3d693b8bfe18e8cb47320d6eb39b9fe33`). B011 was published during B012; all 48 configurations were revalidated against the B011 snapshot. Rows changed versus B009: **0**; stale digests versus B011: **0**.
- **All human approval states remain PENDING. Production admission ready: 0. No production SQLite, inventory JSON, admission rule, readiness matrix, human approval register or B011 branch was modified. No merge.**
- **No new external research, no emails, no forms, no manufacturer contact. No restricted source bytes published. Private German drafts are outside Git.**

## 1. What the owner is deciding

Each decision now states a `decision_purpose`, an `approval_scope` and a plain `what_owner_is_approving`. A purpose is not interchangeable with another:
- **IDENTITY_MAPPING** — Maps/resolves commercial or canonical identity only.
- **DUPLICATE_MAPPING** — Maps duplicate to existing canonical row only; no deletion/reassignment.
- **GENERATION_MAPPING** — Proposes generation field designation only.
- **SOURCE_ATTRIBUTION** — Corrects source or trim attribution only; not price acceptance.
- **PRICE_CLASSIFICATION** — Classifies/rejects a price observation or marks historical/promotional; not current price acceptance or production admission.
- **PRICE_ACCEPTANCE** — Accepts a cited AT price amount at owner-review level only; production admission still needs full row and date contract.
- **TECHNICAL_VALUE_CORRECTION** — Corrects a technical field value only.
- **MARKET_APPLICABILITY** — Decides market scope only; DE admission is not automatic.
- **QUARANTINE** — Authorizes quarantine/preservation of an ID without accepting an unsupported value.
- **PRODUCTION_ADMISSION** — None issued in this package (count 0; production_admission_ready=0).
- **EXTERNAL_ACQUISITION** — Requires external evidence; no value/admission approved.

Decision purposes used: DUPLICATE_MAPPING=5, EXTERNAL_ACQUISITION=9, GENERATION_MAPPING=37, IDENTITY_MAPPING=21, MARKET_APPLICABILITY=6, PRICE_ACCEPTANCE=9, PRICE_CLASSIFICATION=12, QUARANTINE=1, SOURCE_ATTRIBUTION=6, TECHNICAL_VALUE_CORRECTION=6. **PRODUCTION_ADMISSION=0**.

## 2. Validated counts

| Status | Count |
|---|---:|
| READY_FOR_OWNER_DECISION | 72 |
| CONDITIONAL_DECISION | 24 |
| MISSING_EVIDENCE | 10 |
| RESEARCH_ONLY | 3 |
| DUPLICATE_OBSERVATION | 2 |
| ALREADY_RESOLVED | 1 |
| **Total decisions** | **112** |

- Original B010 decisions revalidated: **112**.
- Unique configurations requiring decisions: **48**.
- Ready decisions: **72** over **31** unique configurations. Ready decisions are not independently approvable vehicle admissions.
- Shared digest groups (configurations with more than one decision): **32**. Stale digests: **0**. Proposed final row digests available: **19**.
- Decisions with production_admission_eligible=false: **112 / 112**.

## 3. Generation evidence repair and downgrade

- Generation decisions with missing primary source_sha256 in B010: **16**.
- Evidence repaired and kept READY: **['GEN-VOLKSWAGEN-ID-POLO-37-KWH-LIFE-FWD-BEV', 'GEN-VOLKSWAGEN-ID-POLO-52-KWH-LIFE-FWD-BEV', 'GEN-VOLKSWAGEN-ID-POLO-52-KWH-STYLE-FWD-BEV', 'GEN-RENAULT-R4-E-TECH-52-KWH-ADVANCE-BEV', 'GEN-RENAULT-R4-E-TECH-52-KWH-ICONIC-PLEIN-SUD-BEV']** — VW ID. Polo x3 and Renault 4 E-Tech x2. Each now cites an archived exact-variant source plus an exact existing repository taxonomy row, with taxonomy identifier, immutable commit/tree and derivation.
- Downgraded because evidence is insufficient for READY: **['GEN-LUCID-GRAVITY-GRAND-TOURING-AWD-BEV', 'GEN-NISSAN-MICRA-40-KWH-ENGAGE-FWD-BEV', 'GEN-NISSAN-MICRA-40-KWH-ADVANCE-FWD-BEV', 'GEN-NISSAN-MICRA-52-KWH-EVOLVE-FWD-BEV', 'GEN-SMART-5-PRO-RWD-BEV', 'GEN-SMART-5-PRO-PLUS-RWD-BEV', 'GEN-SMART-5-PRO-PLUS-BLACK-COLLECTION-RWD-BEV', 'GEN-SMART-5-PREMIUM-RWD-BEV', 'GEN-SMART-5-PREMIUM-AWD-AWD-BEV', 'GEN-SMART-5-BRABUS-AWD-BEV', 'GEN-TOYOTA-URBAN-CRUISER-61-KWH-TEAMPLAYER-FWD-BEV']** — Nissan Micra x3, smart #5 x6, Toyota Urban Cruiser x1 downgraded to CONDITIONAL_DECISION (archived variant evidence exists; generation value is convention-only); Lucid Gravity x1 downgraded to MISSING_EVIDENCE (only archived source is a non-AT market page; no generation designation; ADAC technical page bytes not archived).
- Remaining generation decisions with missing primary hash after B012: **5**.
- Ready decisions failing completed evidence checks: **0**.

### Repaired generation decisions

- **GEN-VOLKSWAGEN-ID-POLO-37-KWH-LIFE-FWD-BEV** (`volkswagen.id-polo.37-kwh.life.fwd.bev`) — **READY_FOR_OWNER_DECISION**, purpose GENERATION_MAPPING. Owner approves only generation "gen1-2026" for 37 kWh Life MY2026. Source: TERMINUS-B002-S009 — Volkswagen AT ID. Polo price list — 37 kWh Life 99 kW, sha256 `04c01e17dc5319c05b3a74f55f0396368689e6672247300137ddc5fd617bcaaf`, locator: Preisliste — ID. Polo Life 99 kW - 37 kWh | Taxonomy: data/inventory/consolidated_vehicle_inventory.json rows volkswagen.id-polo.gen1-2026.gti.fwd.my2026.bev, volkswagen.id-polo.gen1-2026.trend-37-kwh.fwd.my2026.bev at commit ebf2c8d6816c3390d023ecf83f9a93df4bfc0183 use generation gen1-2026 for MY2026 ID. Polo.. Taxonomy: gen1-2026 from existing rows volkswagen.id-polo.gen1-2026.gti.fwd.my2026.bev, volkswagen.id-polo.gen1-2026.trend-37-kwh.fwd.my2026.bev at `ebf2c8d6816c3390d023ecf83f9a93df4bfc0183`. Risk: taxonomy reuse, not a manufacturer-stated generation designation.
- **GEN-VOLKSWAGEN-ID-POLO-52-KWH-LIFE-FWD-BEV** (`volkswagen.id-polo.52-kwh.life.fwd.bev`) — **READY_FOR_OWNER_DECISION**, purpose GENERATION_MAPPING. Owner approves only generation "gen1-2026" for 52 kWh Life MY2026. Source: TERMINUS-B002-S009 — Volkswagen AT ID. Polo price list — 52 kWh Life 155 kW, sha256 `04c01e17dc5319c05b3a74f55f0396368689e6672247300137ddc5fd617bcaaf`, locator: Preisliste — ID. Polo Life 155 kW - 52 kWh | Taxonomy: data/inventory/consolidated_vehicle_inventory.json rows volkswagen.id-polo.gen1-2026.gti.fwd.my2026.bev, volkswagen.id-polo.gen1-2026.trend-37-kwh.fwd.my2026.bev at commit ebf2c8d6816c3390d023ecf83f9a93df4bfc0183 use generation gen1-2026 for MY2026 ID. Polo.. Taxonomy: gen1-2026 from existing rows volkswagen.id-polo.gen1-2026.gti.fwd.my2026.bev, volkswagen.id-polo.gen1-2026.trend-37-kwh.fwd.my2026.bev at `ebf2c8d6816c3390d023ecf83f9a93df4bfc0183`. Risk: taxonomy reuse, not a manufacturer-stated generation designation.
- **GEN-VOLKSWAGEN-ID-POLO-52-KWH-STYLE-FWD-BEV** (`volkswagen.id-polo.52-kwh.style.fwd.bev`) — **READY_FOR_OWNER_DECISION**, purpose GENERATION_MAPPING. Owner approves only generation "gen1-2026" for 52 kWh Style MY2026. Source: TERMINUS-B002-S009 — Volkswagen AT ID. Polo price list — 52 kWh Style 155 kW, sha256 `04c01e17dc5319c05b3a74f55f0396368689e6672247300137ddc5fd617bcaaf`, locator: Preisliste — ID. Polo Style 155 kW - 52 kWh | Taxonomy: data/inventory/consolidated_vehicle_inventory.json rows volkswagen.id-polo.gen1-2026.gti.fwd.my2026.bev, volkswagen.id-polo.gen1-2026.trend-37-kwh.fwd.my2026.bev at commit ebf2c8d6816c3390d023ecf83f9a93df4bfc0183 use generation gen1-2026 for MY2026 ID. Polo.. Taxonomy: gen1-2026 from existing rows volkswagen.id-polo.gen1-2026.gti.fwd.my2026.bev, volkswagen.id-polo.gen1-2026.trend-37-kwh.fwd.my2026.bev at `ebf2c8d6816c3390d023ecf83f9a93df4bfc0183`. Risk: taxonomy reuse, not a manufacturer-stated generation designation.
- **GEN-RENAULT-R4-E-TECH-52-KWH-ADVANCE-BEV** (`renault.r4-e-tech.52-kwh.advance.bev`) — **READY_FOR_OWNER_DECISION**, purpose GENERATION_MAPPING. Owner approves only generation "I (E-Tech elektrisch, seit 2025)" for 52 kWh Advance MY2026. Source: ADAC autokatalog Renault 4 E-Tech 52 kWh Advance (page 348051), sha256 `75c8ed50b99734f6951f7544521aee14c88d9b38719a792c7187cbaaf2cfb3ec`, locator: ADAC Technische Daten — Verbrauch kombiniert (WLTP), exact variant page; wheel size 195/60 R18 | Taxonomy: data/inventory/consolidated_vehicle_inventory.json rows renault.r4.i-e-tech-elektrisch-seit-2025.evolution-e-tech-elektrisch-120-urban-range.fwd.bev, renault.r4.i-e-tech-elektrisch-seit-2025.techno-e-tech-elektrisch-150-comfort-range.fwd.bev at commit ebf2c8d6816c3390d023ecf83f9a93df4bfc0183 use generation "I (E-Tech elektrisch, seit 2025)".. Taxonomy: I (E-Tech elektrisch, seit 2025) from existing rows renault.r4.i-e-tech-elektrisch-seit-2025.evolution-e-tech-elektrisch-120-urban-range.fwd.bev, renault.r4.i-e-tech-elektrisch-seit-2025.techno-e-tech-elektrisch-150-comfort-range.fwd.bev at `ebf2c8d6816c3390d023ecf83f9a93df4bfc0183`. Risk: taxonomy reuse, not a manufacturer-stated generation designation.
- **GEN-RENAULT-R4-E-TECH-52-KWH-ICONIC-PLEIN-SUD-BEV** (`renault.r4-e-tech.52-kwh.iconic-plein-sud.bev`) — **READY_FOR_OWNER_DECISION**, purpose GENERATION_MAPPING. Owner approves only generation "I (E-Tech elektrisch, seit 2025)" for 52 kWh Iconic plein sud MY2026. Source: ADAC autokatalog Renault 4 E-Tech 52 kWh Iconic plein sud (page 350728), sha256 `7d66e3bf13bf7f7288cede0385eb33b9dedfbcd827bb466491590372a946b60a`, locator: ADAC Technische Daten — Verbrauch kombiniert (WLTP), exact variant page; wheel size 195/60 R18 | Taxonomy: data/inventory/consolidated_vehicle_inventory.json rows renault.r4.i-e-tech-elektrisch-seit-2025.evolution-e-tech-elektrisch-120-urban-range.fwd.bev, renault.r4.i-e-tech-elektrisch-seit-2025.techno-e-tech-elektrisch-150-comfort-range.fwd.bev at commit ebf2c8d6816c3390d023ecf83f9a93df4bfc0183 use generation "I (E-Tech elektrisch, seit 2025)".. Taxonomy: I (E-Tech elektrisch, seit 2025) from existing rows renault.r4.i-e-tech-elektrisch-seit-2025.evolution-e-tech-elektrisch-120-urban-range.fwd.bev, renault.r4.i-e-tech-elektrisch-seit-2025.techno-e-tech-elektrisch-150-comfort-range.fwd.bev at `ebf2c8d6816c3390d023ecf83f9a93df4bfc0183`. Risk: taxonomy reuse, not a manufacturer-stated generation designation.

### Downgraded generation decisions

- **GEN-LUCID-GRAVITY-GRAND-TOURING-AWD-BEV** (`lucid.gravity.grand-touring.awd.bev`) — **MISSING_EVIDENCE**. Proposed "gen1-2026" is not supported by a primary generation source or exact repository taxonomy. Generation proposal gen1-2026 is not supported by a primary source or exact repository taxonomy. Primary generation evidence is missing. Evidence linked: TERMINUS-B005-S036 — Lucid de-de Gravity page, sha256 `e71605cb4580a11befa54bfcf2c3ca049a86ab903bab70a9bdcd1f3857d65eb2`. Owner action: do not treat as READY; resolve identity/generation evidence or explicitly adopt convention.
- **GEN-NISSAN-MICRA-40-KWH-ENGAGE-FWD-BEV** (`nissan.micra.40-kwh.engage.fwd.bev`) — **CONDITIONAL_DECISION**. Proposed "gen1-2026" is not supported by a primary generation source or exact repository taxonomy. Generation proposal gen1-2026 is not supported by a primary source or exact repository taxonomy. Owner may still adopt the repository convention explicitly. Evidence linked: TERMINUS-B002-S100 — Nissan AT Micra price list, sha256 `22ce6c60b9b8fe96ef1946e8a245c35b522c8188c3dfc07357f0ce3a3de06962`. Owner action: do not treat as READY; resolve identity/generation evidence or explicitly adopt convention.
- **GEN-NISSAN-MICRA-40-KWH-ADVANCE-FWD-BEV** (`nissan.micra.40-kwh.advance.fwd.bev`) — **CONDITIONAL_DECISION**. Proposed "gen1-2026" is not supported by a primary generation source or exact repository taxonomy. Generation proposal gen1-2026 is not supported by a primary source or exact repository taxonomy. Owner may still adopt the repository convention explicitly. Evidence linked: TERMINUS-B002-S100 — Nissan AT Micra price list, sha256 `22ce6c60b9b8fe96ef1946e8a245c35b522c8188c3dfc07357f0ce3a3de06962`. Owner action: do not treat as READY; resolve identity/generation evidence or explicitly adopt convention.
- **GEN-NISSAN-MICRA-52-KWH-EVOLVE-FWD-BEV** (`nissan.micra.52-kwh.evolve.fwd.bev`) — **CONDITIONAL_DECISION**. Proposed "gen1-2026" is not supported by a primary generation source or exact repository taxonomy. Generation proposal gen1-2026 is not supported by a primary source or exact repository taxonomy. Owner may still adopt the repository convention explicitly. Evidence linked: TERMINUS-B002-S100 — Nissan AT Micra price list, sha256 `22ce6c60b9b8fe96ef1946e8a245c35b522c8188c3dfc07357f0ce3a3de06962`. Owner action: do not treat as READY; resolve identity/generation evidence or explicitly adopt convention.
- **GEN-SMART-5-PRO-RWD-BEV** (`smart.5.pro.rwd.bev`) — **CONDITIONAL_DECISION**. Proposed "gen1-2026" is not supported by a primary generation source or exact repository taxonomy. Generation proposal gen1-2026 is not supported by a primary source or exact repository taxonomy. Owner may still adopt the repository convention explicitly. Evidence linked: ADAC autokatalog smart #5 Pro (page 339567), sha256 `efca39a1ad6291d78dbb9dd0b4df07e8ee55ec71d2080f8544ffa2dab019340f`. Owner action: do not treat as READY; resolve identity/generation evidence or explicitly adopt convention.
- **GEN-SMART-5-PRO-PLUS-RWD-BEV** (`smart.5.pro-plus.rwd.bev`) — **CONDITIONAL_DECISION**. Proposed "gen1-2026" is not supported by a primary generation source or exact repository taxonomy. Generation proposal gen1-2026 is not supported by a primary source or exact repository taxonomy. Owner may still adopt the repository convention explicitly. Evidence linked: ADAC autokatalog smart #5 Pro+ (page 339568), sha256 `791ba0b5a4648c63ca00442d131ac52ec7446f525c1ccc7371f580fafcf9237e`. Owner action: do not treat as READY; resolve identity/generation evidence or explicitly adopt convention.
- **GEN-SMART-5-PRO-PLUS-BLACK-COLLECTION-RWD-BEV** (`smart.5.pro-plus-black-collection.rwd.bev`) — **CONDITIONAL_DECISION**. Proposed "gen1-2026" is not supported by a primary generation source or exact repository taxonomy. Generation proposal gen1-2026 is not supported by a primary source or exact repository taxonomy. Owner may still adopt the repository convention explicitly. Evidence linked: B002 identity resolution register evidence — smart.5.pro-plus-black-collection.rwd.bev, sha256 `f6db18c8e4e1a1dca47a34869bcb1e20ec096794ea45fd058512d56fe5b08918`. Owner action: do not treat as READY; resolve identity/generation evidence or explicitly adopt convention.
- **GEN-SMART-5-PREMIUM-RWD-BEV** (`smart.5.premium.rwd.bev`) — **CONDITIONAL_DECISION**. Proposed "gen1-2026" is not supported by a primary generation source or exact repository taxonomy. Generation proposal gen1-2026 is not supported by a primary source or exact repository taxonomy. Owner may still adopt the repository convention explicitly. Evidence linked: ADAC autokatalog smart #5 Premium (page 339569), sha256 `d4d1f2a6352b4381103a735ad0d71d43095f6d075309ba74ce0d649ee7c9dffc`. Owner action: do not treat as READY; resolve identity/generation evidence or explicitly adopt convention.
- **GEN-SMART-5-PREMIUM-AWD-AWD-BEV** (`smart.5.premium-awd.awd.bev`) — **CONDITIONAL_DECISION**. Proposed "gen1-2026" is not supported by a primary generation source or exact repository taxonomy. Generation proposal gen1-2026 is not supported by a primary source or exact repository taxonomy. Owner may still adopt the repository convention explicitly. Evidence linked: B002 identity resolution register evidence — smart.5.premium-awd.awd.bev, sha256 `74e03a62ee44eec03066b5dd360df43cf08cda7c74de7e4bd030d161f455015b`. Owner action: do not treat as READY; resolve identity/generation evidence or explicitly adopt convention.
- **GEN-SMART-5-BRABUS-AWD-BEV** (`smart.5.brabus.awd.bev`) — **CONDITIONAL_DECISION**. Proposed "gen1-2026" is not supported by a primary generation source or exact repository taxonomy. Generation proposal gen1-2026 is not supported by a primary source or exact repository taxonomy. Owner may still adopt the repository convention explicitly. Evidence linked: ADAC autokatalog smart #5 BRABUS (page 339897), sha256 `4d2ad3db1c71036221511dece12dfc050fb77bc83e7f7572600505489c06459d`. Owner action: do not treat as READY; resolve identity/generation evidence or explicitly adopt convention.
- **GEN-TOYOTA-URBAN-CRUISER-61-KWH-TEAMPLAYER-FWD-BEV** (`toyota.urban-cruiser.61-kwh.teamplayer.fwd.bev`) — **CONDITIONAL_DECISION**. Proposed "gen1-2026" is not supported by a primary generation source or exact repository taxonomy. Generation proposal gen1-2026 is not supported by a primary source or exact repository taxonomy. Owner may still adopt the repository convention explicitly. Evidence linked: TERMINUS-B002-S039 — Toyota AT Urban Cruiser price list, sha256 `7b9cf8fbc81a68b58c3478eb0c393e80b8d29243f4b4b42b43dccd4f36ba92e9`. Owner action: do not treat as READY; resolve identity/generation evidence or explicitly adopt convention.

## 4. Digest binding and decision dependencies

- Real implementation: `scripts/ledger_admission.py::digest(row)` at `ebf2c8d6816c3390d023ecf83f9a93df4bfc0183`. Algorithm did not change between old B010 reference `f4e23a396800dcb28ca6ae2b3ba31805e36b34cb` and current reference (only `check_delta` changed).
- The 48 canonical rows are byte-identical between B006, B009 and the published B011 snapshot, so **stale digests = 0** and **B011 stale digests = 0**. Legacy B010 digests equal current original_row_digest and B011 row digests.
- `candidate_row_digest_when_applicable` is null everywhere. `original_row_digest` binds the unchanged B009 row; it is NOT an approval digest for a modified future row.
- `proposed_final_row_digest_when_available` exists for 18 rows where all proposed changes are structurally applicable without conflict: 4 XPENG source-attribution rows, 12 single-generation rows, 2 smart rows with generation + identity changes. Other rows return null with an explicit reason; they need a jointly approved application plan.
- Every decision lists `depends_on_decision_ids`, `dependent_decision_ids`, `conflicting_decision_ids` and `proposed_changes`.

### Shared digest groups (multiple decisions on one configuration)

| Configuration | Decisions | IDs |
|---|---:|---|
| `hyundai.inster.42-kwh.trend.fwd.bev` | 4 | `GEN-HYUNDAI-INSTER-42-KWH-TREND-FWD-BEV`, `PRICE-AT-HYUNDAI-TREND42-29390`, `MKT-NOT-OFFERED-HYUNDAI-42-TREND`, `ID-RESOLVE-HYUNDAI-INSTER-42-KWH-TREND-FWD-BEV` |
| `hyundai.inster.49-kwh.cross.fwd.bev` | 3 | `GEN-HYUNDAI-INSTER-49-KWH-CROSS-FWD-BEV`, `PRICE-AT-HYUNDAI-CROSS-33590`, `ID-RESOLVE-HYUNDAI-INSTER-49-KWH-CROSS-FWD-BEV` |
| `hyundai.inster.49-kwh.lounge.fwd.bev` | 3 | `GEN-HYUNDAI-INSTER-49-KWH-LOUNGE-FWD-BEV`, `MKT-NOT-OFFERED-HYUNDAI-49-LOUNGE`, `ID-RESOLVE-HYUNDAI-INSTER-49-KWH-LOUNGE-FWD-BEV` |
| `hyundai.inster.49-kwh.prime.fwd.bev` | 3 | `GEN-HYUNDAI-INSTER-49-KWH-PRIME-FWD-BEV`, `MKT-NOT-OFFERED-HYUNDAI-49-PRIME`, `ID-RESOLVE-HYUNDAI-INSTER-49-KWH-PRIME-FWD-BEV` |
| `hyundai.inster.49-kwh.trend.fwd.bev` | 4 | `GEN-HYUNDAI-INSTER-49-KWH-TREND-FWD-BEV`, `PRICE-AT-HYUNDAI-TREND49-31390`, `MKT-NOT-OFFERED-HYUNDAI-49-TREND`, `ID-RESOLVE-HYUNDAI-INSTER-49-KWH-TREND-FWD-BEV` |
| `lucid.gravity.grand-touring.awd.bev` | 3 | `GEN-LUCID-GRAVITY-GRAND-TOURING-AWD-BEV`, `MKT-NOT-OFFERED-LUCID-GRAVITY`, `ID-RESOLVE-LUCID-GRAVITY-GRAND-TOURING-AWD-BEV` |
| `nissan.micra.40-kwh.advance.fwd.bev` | 3 | `GEN-NISSAN-MICRA-40-KWH-ADVANCE-FWD-BEV`, `PRICE-AT-NISSAN-ADVANCE-30590`, `ID-RESOLVE-NISSAN-MICRA-40-KWH-ADVANCE-FWD-BEV` |
| `nissan.micra.40-kwh.engage.fwd.bev` | 3 | `GEN-NISSAN-MICRA-40-KWH-ENGAGE-FWD-BEV`, `PRICE-AT-NISSAN-ENGAGE-27990`, `ID-RESOLVE-NISSAN-MICRA-40-KWH-ENGAGE-FWD-BEV` |
| `nissan.micra.52-kwh.evolve.fwd.bev` | 3 | `GEN-NISSAN-MICRA-52-KWH-EVOLVE-FWD-BEV`, `PRICE-AT-NISSAN-EVOLVE-34990`, `ID-RESOLVE-NISSAN-MICRA-52-KWH-EVOLVE-FWD-BEV` |
| `opel.frontera-electric.gs.fwd.bev` | 2 | `GEN-OPEL-FRONTERA-ELECTRIC-GS-FWD-BEV`, `PRICE-AT-OPEL-34610` |
| `renault.r4-e-tech.52-kwh.advance.bev` | 4 | `TECH-RENAULT-WLTP-ADVANCE`, `GEN-RENAULT-R4-E-TECH-52-KWH-ADVANCE-BEV`, `MKT-NOT-OFFERED-RENAULT-ADVANCE`, `ID-RESOLVE-RENAULT-R4-E-TECH-52-KWH-ADVANCE-BEV` |
| `renault.r4-e-tech.52-kwh.iconic-plein-sud.bev` | 4 | `TECH-RENAULT-WLTP-ICONIC`, `GEN-RENAULT-R4-E-TECH-52-KWH-ICONIC-PLEIN-SUD-BEV`, `PRICE-AT-RENAULT-ICONIC-38590`, `ID-RESOLVE-RENAULT-R4-E-TECH-52-KWH-ICONIC-PLEIN-SUD-BEV` |
| `smart.5.brabus.awd.bev` | 2 | `ID-SMART-BRABUS-MAP`, `GEN-SMART-5-BRABUS-AWD-BEV` |
| `smart.5.premium-awd.awd.bev` | 2 | `GEN-SMART-5-PREMIUM-AWD-AWD-BEV`, `ID-RESOLVE-SMART-5-PREMIUM-AWD-AWD-BEV` |
| `smart.5.premium.rwd.bev` | 2 | `ID-SMART-PREMIUM-MAP`, `GEN-SMART-5-PREMIUM-RWD-BEV` |
| `smart.5.pro-plus-black-collection.rwd.bev` | 2 | `GEN-SMART-5-PRO-PLUS-BLACK-COLLECTION-RWD-BEV`, `ID-RESOLVE-SMART-5-PRO-PLUS-BLACK-COLLECTION-RWD-BEV` |
| `smart.5.pro-plus.rwd.bev` | 2 | `ID-SMART-PROPLUS-DISTINCT`, `GEN-SMART-5-PRO-PLUS-RWD-BEV` |
| `smart.5.pro.rwd.bev` | 2 | `ID-SMART-PRO-MAP`, `GEN-SMART-5-PRO-RWD-BEV` |
| `smart.5.pro.rwd.my2026.bev` | 6 | `PRICE-SMART-AT-44600-PRO`, `PRICE-SMART-AT-49600-MISASSIGNED`, `PRICE-SMART-AT-41790-PROMO`, `PRICE-SMART-DE-51400-PROPLUS`, `PRICE-SMART-DE-45900-HISTORICAL`, `PRICE-SMART-AT-49000-HISTORICAL` |
| `tesla.model-3.highland.long-range-rwd.bev` | 3 | `TECH-TESLA-LONG-RANGE-RWD-WLTP_CONSUMPTION_KWH_100KM`, `TECH-TESLA-LONG-RANGE-RWD-AT_OWN_WEIGHT_KG`, `TECH-TESLA-LONG-RANGE-RWD-GROSS_VEHICLE_WEIGHT_KG` |
| `tesla.model-3.highland.performance.bev` | 3 | `TECH-TESLA-PERFORMANCE-WLTP_CONSUMPTION_KWH_100KM`, `TECH-TESLA-PERFORMANCE-AT_OWN_WEIGHT_KG`, `TECH-TESLA-PERFORMANCE-GROSS_VEHICLE_WEIGHT_KG` |
| `tesla.model-3.highland.standard-rwd.bev` | 2 | `TECH-TESLA-STANDARD-RWD-AT_OWN_WEIGHT_KG`, `TECH-TESLA-STANDARD-RWD-GROSS_VEHICLE_WEIGHT_KG` |
| `toyota.urban-cruiser.61-kwh.teamplayer.fwd.bev` | 3 | `GEN-TOYOTA-URBAN-CRUISER-61-KWH-TEAMPLAYER-FWD-BEV`, `PRICE-AT-TOYOTA-38990`, `ID-RESOLVE-TOYOTA-URBAN-CRUISER-61-KWH-TEAMPLAYER-FWD-BEV` |
| `volkswagen.id-polo.37-kwh.life.fwd.bev` | 3 | `GEN-VOLKSWAGEN-ID-POLO-37-KWH-LIFE-FWD-BEV`, `PRICE-AT-VW-37-LIFE-29990`, `ID-RESOLVE-VOLKSWAGEN-ID-POLO-37-KWH-LIFE-FWD-BEV` |
| `volkswagen.id-polo.52-kwh.life.fwd.bev` | 3 | `GEN-VOLKSWAGEN-ID-POLO-52-KWH-LIFE-FWD-BEV`, `PRICE-AT-VW-52-LIFE-33790`, `ID-RESOLVE-VOLKSWAGEN-ID-POLO-52-KWH-LIFE-FWD-BEV` |
| `volkswagen.id-polo.52-kwh.style.fwd.bev` | 3 | `GEN-VOLKSWAGEN-ID-POLO-52-KWH-STYLE-FWD-BEV`, `PRICE-AT-VW-52-STYLE-37490`, `ID-RESOLVE-VOLKSWAGEN-ID-POLO-52-KWH-STYLE-FWD-BEV` |
| `xpeng.g9l.2026-launch.rwd-long-range-ultra-7-seater.my2026.bev` | 2 | `ID-G9L-OBS-1151`, `ID-G9L-PRICE-74600-VS-75600` |
| `xpeng.g9l.long-range-2wd-7-seat-ultra.rwd.bev` | 2 | `ID-G9L-OBS-1153`, `ID-G9L-NOTICE-702` |
| `xpeng.g9l.standard.rwd.my2026.bev` | 6 | `ID-G9L-QUARANTINE`, `ID-G9L-OBS-1152`, `TECH-G9L-CONTINUOUS-POWER`, `TECH-G9L-WLTP-CONSUMPTION`, `TECH-G9L-AT-OWN-WEIGHT`, `TECH-G9L-GVW` |
| `zeekr.7x.core.rwd.bev` | 3 | `GEN-ZEEKR-7X-CORE-RWD-BEV`, `PRICE-AT-ZEEKR-CORE-54990`, `ID-RESOLVE-ZEEKR-7X-CORE-RWD-BEV` |
| `zeekr.7x.long-range.rwd.bev` | 3 | `GEN-ZEEKR-7X-LONG-RANGE-RWD-BEV`, `PRICE-AT-ZEEKR-LR-57990`, `ID-RESOLVE-ZEEKR-7X-LONG-RANGE-RWD-BEV` |
| `zeekr.7x.privilege.awd.bev` | 3 | `GEN-ZEEKR-7X-PRIVILEGE-AWD-BEV`, `PRICE-AT-ZEEKR-PRIVILEGE-64990`, `ID-RESOLVE-ZEEKR-7X-PRIVILEGE-AWD-BEV` |

### Conflicting proposed values on the same field

- **CONFLICT-SMART-5-PRO-RWD-MY2026-BEV-AT-price_value** (`smart.5.pro.rwd.my2026.bev`, field `market_observations.AT.price_value`): `PRICE-SMART-AT-44600-PRO`, `PRICE-SMART-AT-49600-MISASSIGNED`, `PRICE-SMART-AT-41790-PROMO`, `PRICE-SMART-AT-49000-HISTORICAL` — proposed values 44600, 49600, None, None. Do not independently apply two conflicting values. Owner must approve one joint price-attribution plan.
- **CONFLICT-SMART-5-PRO-RWD-MY2026-BEV-DE-price_value** (`smart.5.pro.rwd.my2026.bev`, field `market_observations.DE.price_value`): `PRICE-SMART-DE-51400-PROPLUS`, `PRICE-SMART-DE-45900-HISTORICAL` — proposed values 51400, None. Do not independently apply two conflicting values. Owner must approve one joint price-attribution plan.

## 5. Austrian price validation

| Decision | Status | Purpose | Effective date / precision | Price admission eligibility |
|---|---|---|---|---|
| `PR-XPENG-AT-1302` | READY_FOR_OWNER_DECISION | SOURCE_ATTRIBUTION | Stand: Oktober 2026 / UNSPECIFIED_STRING | NOT_ELIGIBLE_SOURCE_ATTRIBUTION_OR_CLASSIFICATION_ONLY |
| `PR-XPENG-AT-1303` | READY_FOR_OWNER_DECISION | SOURCE_ATTRIBUTION | Stand: Oktober 2026 / UNSPECIFIED_STRING | NOT_ELIGIBLE_SOURCE_ATTRIBUTION_OR_CLASSIFICATION_ONLY |
| `PR-XPENG-AT-1304` | READY_FOR_OWNER_DECISION | SOURCE_ATTRIBUTION | Stand: Oktober 2026 / UNSPECIFIED_STRING | NOT_ELIGIBLE_SOURCE_ATTRIBUTION_OR_CLASSIFICATION_ONLY |
| `PR-XPENG-AT-1305` | READY_FOR_OWNER_DECISION | SOURCE_ATTRIBUTION | Stand: Oktober 2026 / UNSPECIFIED_STRING | NOT_ELIGIBLE_SOURCE_ATTRIBUTION_OR_CLASSIFICATION_ONLY |
| `PRICE-SMART-AT-44600-PRO` | RESEARCH_ONLY | PRICE_CLASSIFICATION | 2026-07 / MONTH | NOT_ELIGIBLE_RESEARCH_ONLY_DEALER_SOURCE |
| `PRICE-SMART-AT-49600-MISASSIGNED` | READY_FOR_OWNER_DECISION | SOURCE_ATTRIBUTION | 2026-07 / MONTH | CLASSIFICATION_AND_TRIM_ATTRIBUTION_ONLY_NOT_CURRENT_PRICE_ACCEPTANCE |
| `PRICE-SMART-AT-41790-PROMO` | READY_FOR_OWNER_DECISION | PRICE_CLASSIFICATION | None / NONE_DOCUMENTED | NOT_A_LIST_PRICE_PROMOTIONAL_FINANCING_CARD |
| `PRICE-SMART-DE-51400-PROPLUS` | READY_FOR_OWNER_DECISION | SOURCE_ATTRIBUTION | 2026-08-12 / DAY | PRO_PLUS_DE_REFERENCE_NOT_PRO_PRICE_AND_NOT_AT |
| `PRICE-SMART-DE-45900-HISTORICAL` | READY_FOR_OWNER_DECISION | PRICE_CLASSIFICATION | None / MONTH | HISTORICAL_ENDED_OFFER_NOT_CURRENT |
| `PRICE-SMART-AT-49000-HISTORICAL` | READY_FOR_OWNER_DECISION | PRICE_CLASSIFICATION | 2025-05-08 / DAY | HISTORICAL_LAUNCH_OFFER_NOT_CURRENT |
| `PRICE-AT-VW-37-LIFE-29990` | READY_FOR_OWNER_DECISION | PRICE_CLASSIFICATION | None / NONE_DOCUMENTED | NOT_ELIGIBLE_MISSING_EFFECTIVE_DATE |
| `PRICE-AT-VW-52-LIFE-33790` | READY_FOR_OWNER_DECISION | PRICE_CLASSIFICATION | None / NONE_DOCUMENTED | NOT_ELIGIBLE_MISSING_EFFECTIVE_DATE |
| `PRICE-AT-VW-52-STYLE-37490` | READY_FOR_OWNER_DECISION | PRICE_CLASSIFICATION | None / NONE_DOCUMENTED | NOT_ELIGIBLE_MISSING_EFFECTIVE_DATE |
| `PRICE-AT-RENAULT-ICONIC-38590` | READY_FOR_OWNER_DECISION | PRICE_ACCEPTANCE | 2026-10-16 / DAY | EFFECTIVE_DATE_DAY_PRECISION_PRESENT_ROW_STILL_NOT_PRODUCTION_ADMISSION_READY |
| `PRICE-AT-NISSAN-ENGAGE-27990` | READY_FOR_OWNER_DECISION | PRICE_ACCEPTANCE | 2026-08-05 / DAY | EFFECTIVE_DATE_DAY_PRECISION_PRESENT_ROW_STILL_NOT_PRODUCTION_ADMISSION_READY |
| `PRICE-AT-NISSAN-ADVANCE-30590` | READY_FOR_OWNER_DECISION | PRICE_ACCEPTANCE | 2026-08-05 / DAY | EFFECTIVE_DATE_DAY_PRECISION_PRESENT_ROW_STILL_NOT_PRODUCTION_ADMISSION_READY |
| `PRICE-AT-NISSAN-EVOLVE-34990` | READY_FOR_OWNER_DECISION | PRICE_ACCEPTANCE | 2026-08-05 / DAY | EFFECTIVE_DATE_DAY_PRECISION_PRESENT_ROW_STILL_NOT_PRODUCTION_ADMISSION_READY |
| `PRICE-AT-TOYOTA-38990` | ALREADY_RESOLVED | PRICE_CLASSIFICATION | 2026-07 / MONTH | NOT_ELIGIBLE_EFFECTIVE_DATE_MONTH_ONLY_ALREADY_RESOLVED |
| `PRICE-AT-ZEEKR-LR-57990` | READY_FOR_OWNER_DECISION | PRICE_ACCEPTANCE | 2026-11-30 / DAY | EFFECTIVE_DATE_DAY_PRECISION_PRESENT_ROW_STILL_NOT_PRODUCTION_ADMISSION_READY |
| `PRICE-AT-ZEEKR-CORE-54990` | READY_FOR_OWNER_DECISION | PRICE_ACCEPTANCE | 2026-11-30 / DAY | EFFECTIVE_DATE_DAY_PRECISION_PRESENT_ROW_STILL_NOT_PRODUCTION_ADMISSION_READY |
| `PRICE-AT-ZEEKR-PRIVILEGE-64990` | READY_FOR_OWNER_DECISION | PRICE_ACCEPTANCE | 2026-11-30 / DAY | EFFECTIVE_DATE_DAY_PRECISION_PRESENT_ROW_STILL_NOT_PRODUCTION_ADMISSION_READY |
| `PRICE-AT-HYUNDAI-CROSS-33590` | READY_FOR_OWNER_DECISION | PRICE_CLASSIFICATION | 2026-07 / MONTH | NOT_ELIGIBLE_EFFECTIVE_DATE_MONTH_ONLY |
| `PRICE-AT-HYUNDAI-TREND42-29390` | RESEARCH_ONLY | PRICE_CLASSIFICATION | None / MONTH_ONLY | NOT_ELIGIBLE_RESEARCH_ONLY_DEALER_SOURCE |
| `PRICE-AT-HYUNDAI-TREND49-31390` | RESEARCH_ONLY | PRICE_CLASSIFICATION | None / MONTH_ONLY | NOT_ELIGIBLE_RESEARCH_ONLY_DEALER_SOURCE |
| `PRICE-AT-OPEL-34610` | MISSING_EVIDENCE | EXTERNAL_ACQUISITION | None / NONE_DOCUMENTED | NOT_ELIGIBLE_MISSING_EVIDENCE |

- **VW ID. Polo x3** lack an effective date. They stay READY only as PRICE_CLASSIFICATION / source observations; they are NOT eligible for production price admission (date contract not satisfied). Source observations are preserved.
- **PRICE-SMART-AT-41790-PROMO** is PRICE_CLASSIFICATION: promotional "Ab 41.790 €" financing card, not a list price. **PRICE-SMART-DE-45900-HISTORICAL** and **PRICE-SMART-AT-49000-HISTORICAL** are historical classifications, not current price acceptance.
- **PRICE-ACCEPTANCE (owner-review level)** applies to day-dated official AT observations (Renault Iconic, Nissan x3, Zeekr x3). Production admission remains false because rows are incomplete. Month-only dates (Hyundai Cross, Toyota) are not full ISO dates.
- **Toyota EUR 38,990** remains one unique ALREADY_RESOLVED observation; no double counting. **Hyundai Trend x2** remain RESEARCH_ONLY dealer candidates; official AT lineup does not offer Trend. **Opel** remains MISSING_EVIDENCE.

## 6. Market non-availability and Germany-only blockers

### MKT-NOT-OFFERED-LUCID-GRAVITY — Lucid Gravity Grand Touring AWD (READY_FOR_OWNER_DECISION)
- **What owner approves:** AT NOT OFFERED; exclude AT from applicable markets for MY2026. This does not admit the vehicle in Germany.
- **Evidence revalidated:** TERMINUS-B005-S036 — Lucid de-de Gravity page; sha256 `e71605cb4580a11befa54bfcf2c3ca049a86ab903bab70a9bdcd1f3857d65eb2`; archive hash match: True; locator: Official Lucid de-de model page: Germany/Switzerland market only; no Austria offer.
- **Consequence:** AT gap closes as non-offer. Germany-only remains potentially eligible: true; **Germany-only admission ready: false**.
- **Germany-only eligibility blockers:** identity_status=UNRESOLVED_OBSERVATION (not RESOLVED_CONFIGURATION); generation is null in B009 snapshot; B012 generation decision GEN-LUCID-GRAVITY-GRAND-TOURING-AWD-BEV status=MISSING_EVIDENCE; DE price observation has price_date='2026-12' (not a full ISO calendar date) and source_id='R-INT-EUROPE-II'; PRICE_EFFECTIVE_DATE_UNCONFIRMED; SOURCE_BYTES_NOT_ARCHIVED for the DE row source; archived source bytes for the DE price/technical evidence are absent; RESEARCH_ONLY_HOLD / research_visibility=INTERNAL_PREVIEW; No production admission decision exists in this package; all 112 decisions have production_admission_eligible=false.

### MKT-NOT-OFFERED-RENAULT-ADVANCE — Renault R4 E-Tech 52 kWh Advance (READY_FOR_OWNER_DECISION)
- **What owner approves:** AT NOT OFFERED; exclude AT from applicable markets for MY2026. This does not admit the vehicle in Germany.
- **Evidence revalidated:** TERMINUS-B002-S051 — Renault AT R4 E-Tech price list; sha256 `8afb0ed6b9c58f84f57886488c8c7e05763b5cc41a36765a78eec4f9697f2d1a`; archive hash match: True; locator: Official Renault AT R4 E-Tech price list — model lineup Evolution/Techno/Iconic; Advance not listed.
- **Consequence:** AT gap closes as non-offer. Germany-only remains potentially eligible: true; **Germany-only admission ready: false**.
- **Germany-only eligibility blockers:** identity_status=UNRESOLVED_OBSERVATION (not RESOLVED_CONFIGURATION); generation is null in B009 snapshot; B012 generation decision GEN-RENAULT-R4-E-TECH-52-KWH-ADVANCE-BEV status=READY_FOR_OWNER_DECISION; DE price observation has price_date='2026-12' (not a full ISO calendar date) and source_id='R-INT-EUROPE-II'; PRICE_EFFECTIVE_DATE_UNCONFIRMED; SOURCE_BYTES_NOT_ARCHIVED for the DE row source; archived source bytes for the DE price/technical evidence are absent; RESEARCH_ONLY_HOLD / research_visibility=INTERNAL_PREVIEW; HOLD_WLTP_CONFLICT (Renault Advance WLTP 14.8 vs 14.9); B012 decision TECH-RENAULT-WLTP-ADVANCE only proposes 14.9 and is not yet approved; No production admission decision exists in this package; all 112 decisions have production_admission_eligible=false.

### MKT-NOT-OFFERED-HYUNDAI-42-TREND — Hyundai Inster 42 kWh Trend (READY_FOR_OWNER_DECISION)
- **What owner approves:** AT NOT OFFERED; exclude AT from applicable markets for MY2026. This does not admit the vehicle in Germany.
- **Evidence revalidated:** TERMINUS-B005-S017 — Hyundai Austria Inster Preisliste Juli 2026; sha256 `2141b441a7014fdf1b953f907d5de2a9c5768b950dd3c33523c5ae9e1313c7b8`; archive hash match: True; locator: Preisliste Juli 2026 and hyundai.at/inster/preise — lineup Smart Line / Comfort Line / Cross Line only.
- **Consequence:** AT gap closes as non-offer. Germany-only remains potentially eligible: true; **Germany-only admission ready: false**.
- **Germany-only eligibility blockers:** identity_status=UNRESOLVED_OBSERVATION (not RESOLVED_CONFIGURATION); generation is null in B009 snapshot; B012 generation decision GEN-HYUNDAI-INSTER-42-KWH-TREND-FWD-BEV status=READY_FOR_OWNER_DECISION; DE price observation has price_date='2026-12' (not a full ISO calendar date) and source_id='R-INT-EUROPE-II'; PRICE_EFFECTIVE_DATE_UNCONFIRMED; SOURCE_BYTES_NOT_ARCHIVED for the DE row source; archived source bytes for the DE price/technical evidence are absent; RESEARCH_ONLY_HOLD / research_visibility=INTERNAL_PREVIEW; No production admission decision exists in this package; all 112 decisions have production_admission_eligible=false.

### MKT-NOT-OFFERED-HYUNDAI-49-TREND — Hyundai Inster 49 kWh Trend (READY_FOR_OWNER_DECISION)
- **What owner approves:** AT NOT OFFERED; exclude AT from applicable markets for MY2026. This does not admit the vehicle in Germany.
- **Evidence revalidated:** TERMINUS-B005-S017 — Hyundai Austria Inster Preisliste Juli 2026; sha256 `2141b441a7014fdf1b953f907d5de2a9c5768b950dd3c33523c5ae9e1313c7b8`; archive hash match: True; locator: Preisliste Juli 2026 and hyundai.at/inster/preise — lineup Smart Line / Comfort Line / Cross Line only.
- **Consequence:** AT gap closes as non-offer. Germany-only remains potentially eligible: true; **Germany-only admission ready: false**.
- **Germany-only eligibility blockers:** identity_status=UNRESOLVED_OBSERVATION (not RESOLVED_CONFIGURATION); generation is null in B009 snapshot; B012 generation decision GEN-HYUNDAI-INSTER-49-KWH-TREND-FWD-BEV status=READY_FOR_OWNER_DECISION; DE price observation has price_date='2026-12' (not a full ISO calendar date) and source_id='R-INT-EUROPE-II'; PRICE_EFFECTIVE_DATE_UNCONFIRMED; SOURCE_BYTES_NOT_ARCHIVED for the DE row source; archived source bytes for the DE price/technical evidence are absent; RESEARCH_ONLY_HOLD / research_visibility=INTERNAL_PREVIEW; No production admission decision exists in this package; all 112 decisions have production_admission_eligible=false.

### MKT-NOT-OFFERED-HYUNDAI-49-LOUNGE — Hyundai Inster 49 kWh Lounge (READY_FOR_OWNER_DECISION)
- **What owner approves:** AT NOT OFFERED; exclude AT from applicable markets for MY2026. This does not admit the vehicle in Germany.
- **Evidence revalidated:** TERMINUS-B005-S017 — Hyundai Austria Inster Preisliste Juli 2026; sha256 `2141b441a7014fdf1b953f907d5de2a9c5768b950dd3c33523c5ae9e1313c7b8`; archive hash match: True; locator: Preisliste Juli 2026 and hyundai.at/inster/preise — lineup Smart Line / Comfort Line / Cross Line only.
- **Consequence:** AT gap closes as non-offer. Germany-only remains potentially eligible: true; **Germany-only admission ready: false**.
- **Germany-only eligibility blockers:** identity_status=UNRESOLVED_OBSERVATION (not RESOLVED_CONFIGURATION); generation is null in B009 snapshot; B012 generation decision GEN-HYUNDAI-INSTER-49-KWH-LOUNGE-FWD-BEV status=READY_FOR_OWNER_DECISION; DE price observation has price_date='2026-12' (not a full ISO calendar date) and source_id='R-INT-EUROPE-II'; PRICE_EFFECTIVE_DATE_UNCONFIRMED; SOURCE_BYTES_NOT_ARCHIVED for the DE row source; archived source bytes for the DE price/technical evidence are absent; RESEARCH_ONLY_HOLD / research_visibility=INTERNAL_PREVIEW; No production admission decision exists in this package; all 112 decisions have production_admission_eligible=false.

### MKT-NOT-OFFERED-HYUNDAI-49-PRIME — Hyundai Inster 49 kWh Prime (READY_FOR_OWNER_DECISION)
- **What owner approves:** AT NOT OFFERED; exclude AT from applicable markets for MY2026. This does not admit the vehicle in Germany.
- **Evidence revalidated:** TERMINUS-B005-S017 — Hyundai Austria Inster Preisliste Juli 2026; sha256 `2141b441a7014fdf1b953f907d5de2a9c5768b950dd3c33523c5ae9e1313c7b8`; archive hash match: True; locator: Preisliste Juli 2026 and hyundai.at/inster/preise — lineup Smart Line / Comfort Line / Cross Line only.
- **Consequence:** AT gap closes as non-offer. Germany-only remains potentially eligible: true; **Germany-only admission ready: false**.
- **Germany-only eligibility blockers:** identity_status=UNRESOLVED_OBSERVATION (not RESOLVED_CONFIGURATION); generation is null in B009 snapshot; B012 generation decision GEN-HYUNDAI-INSTER-49-KWH-PRIME-FWD-BEV status=READY_FOR_OWNER_DECISION; DE price observation has price_date='2026-12' (not a full ISO calendar date) and source_id='R-INT-EUROPE-II'; PRICE_EFFECTIVE_DATE_UNCONFIRMED; SOURCE_BYTES_NOT_ARCHIVED for the DE row source; archived source bytes for the DE price/technical evidence are absent; RESEARCH_ONLY_HOLD / research_visibility=INTERNAL_PREVIEW; No production admission decision exists in this package; all 112 decisions have production_admission_eligible=false.

Summary: market non-availability decisions **6**; Germany-only potentially eligible **6**; Germany-only admission ready **0**.

## 7. External acquisition reconciliation

- 37 AT weight targets: AT_APPLICABLE **13**, AT_NOT_OFFERED_EVIDENCE_PENDING_APPROVAL **6**, IDENTITY_UNRESOLVED **15**, DUPLICATE_MAPPING_PENDING **3**, MARKET_UNDETERMINED **0**.
- Distinct documents: confirmed **17** + conditional **21** = **38**. Grouped document requirements: **19** (9 confirmed + 10 conditional).
- Contact requests: **8 confirmed manufacturer/importer requests** + **10 conditional**. The confirmed group that is not a separate manufacturer/importer contact is `EXT-CONTACT-SMART` document family `OFFICIAL_AT_OEM_GROSS_PRICE_LIST` (B010 `EXT-REQ-SMART-AT-PRICE-LIST`): it shares the smart contact with the smart AT CoC family.
- **15 vs 13 identity reconciliation:** 15 weight targets classified IDENTITY_UNRESOLVED = the 13 unresolved commercial identities + `smart.5.pro-plus-black-collection.rwd.bev` and `smart.5.premium-awd.awd.bev` (research-level commercial identity resolved, but AT trim/offer identity unresolved). Overlap = 13; extras = those 2.
- **Tesla:** 8 missing cells across 3 variants; 3 variant documents in one Tesla request; all official Tesla pages returned HTTP 403.
- **Unsent German drafts:** **8** prepared for the 8 confirmed contact groups. Location: `C:/Users/Architekt/Documents/GitHub/Projects/_b002_cache/archive/private/TERMINUS-B012-AT-INQUIRIES-DE-UNSENT.md` (private local owner workspace, outside Git). Emails sent: 0; forms submitted: 0.

## 8. All validated decisions (concise)

### A — Smart duplicate mappings (4)

#### ID-SMART-PRO-MAP — READY_FOR_OWNER_DECISION — DUPLICATE_MAPPING
- **Vehicle:** smart #5 Pro (MY 2026, DE/AT) — `smart.5.pro.rwd.bev`; existing canonical `smart.5.pro.rwd.my2026.bev`
- **What the owner is approving:** Owner approves only the duplicate mapping/resolution described in proposed_changes. No ID is deleted or reassigned and no production configuration is approved.
- **Change:** `canonical_id_mapping`: smart.5.pro.rwd.bev (B002 MY2026 Pro candidate) -> map to existing smart.5.pro.rwd.my2026.bev; do not add a new configuration; scope `DUPLICATE_MAPPING_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** ADAC autokatalog smart #5 Pro (page 339567); sha256 `efca39a1ad6291d78dbb9dd0b4df07e8ee55ec71d2080f8544ffa2dab019340f`; archive `b005_original/028.bin`; locator ADAC Technische Daten / Herstellerangabe — smart #5 Pro; full identity and price block
- **Consequences:** approval -> B002 candidate is not added as a second configuration. Existing ID stays. Price conflict remains held. Rejection -> A duplicate Pro configuration and duplicate-key collision remain open; no production change happens. Risk: Existing canonical row carries conflicting DE price evidence (51,400 vs ended 45,900) and needs separate dated-price review.
- **Digests:** original_row_digest `b10ba2c17279b639b8abfc92a52e17c7d0b9cb00aa144e1161063e76b29693b1`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### ID-SMART-PREMIUM-MAP — READY_FOR_OWNER_DECISION — DUPLICATE_MAPPING
- **Vehicle:** smart #5 Premium (MY 2026, DE/AT) — `smart.5.premium.rwd.bev`; existing canonical `smart.5.premium.rwd.my2026.bev`
- **What the owner is approving:** Owner approves only the duplicate mapping/resolution described in proposed_changes. No ID is deleted or reassigned and no production configuration is approved.
- **Change:** `canonical_id_mapping`: smart.5.premium.rwd.bev (B002 MY2026 Premium candidate) -> map to existing smart.5.premium.rwd.my2026.bev; do not add a new configuration; scope `DUPLICATE_MAPPING_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** ADAC autokatalog smart #5 Premium (page 339569); sha256 `d4d1f2a6352b4381103a735ad0d71d43095f6d075309ba74ce0d649ee7c9dffc`; archive `b005_original/032.bin`; locator ADAC Technische Daten / Herstellerangabe — smart #5 Premium
- **Consequences:** approval -> B002 candidate is not added as a second configuration. Existing ID stays. Price evidence remains under review. Rejection -> A duplicate Premium configuration remains open; no production change happens. Risk: Existing canonical DE 55,400 and AT 54,100 lack accepted dated official evidence; current official DE 55,900 and AT launch 58,500 differ.
- **Digests:** original_row_digest `bd89116ac8bd019777caaf0b3dda421a87bfdc9ad04f183f10881eb3dbecd8d6`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### ID-SMART-BRABUS-MAP — READY_FOR_OWNER_DECISION — DUPLICATE_MAPPING
- **Vehicle:** smart #5 Brabus AWD (MY 2026, DE/AT) — `smart.5.brabus.awd.bev`; existing canonical `smart.5.brabus.awd.my2026.bev`
- **What the owner is approving:** Owner approves only the duplicate mapping/resolution described in proposed_changes. No ID is deleted or reassigned and no production configuration is approved.
- **Change:** `canonical_id_mapping`: smart.5.brabus.awd.bev (B002 MY2026 BRABUS candidate; variant label "Brabus AWD") -> map to existing smart.5.brabus.awd.my2026.bev; do not add a new configuration; scope `DUPLICATE_MAPPING_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** ADAC autokatalog smart #5 BRABUS (page 339897); sha256 `4d2ad3db1c71036221511dece12dfc050fb77bc83e7f7572600505489c06459d`; archive `b005_original/034.bin`; locator ADAC Technische Daten / Herstellerangabe — smart #5 BRABUS
- **Consequences:** approval -> B002 candidate is not added. Existing ID stays. Dated price evidence remains under review. Rejection -> A duplicate BRABUS configuration remains open; no production change happens. Risk: Existing canonical DE 60,900 and AT 59,600/64,000 lack accepted dated official evidence; current official DE 61,900 differs.
- **Digests:** original_row_digest `76f3b682433f68f97ae749f2745a7c6503b60ecf8bd1ca124d2857f2e4cbb83c`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### ID-SMART-PROPLUS-DISTINCT — READY_FOR_OWNER_DECISION — IDENTITY_MAPPING
- **Vehicle:** smart #5 Pro+ (MY 2026, DE/AT) — `smart.5.pro-plus.rwd.bev`
- **What the owner is approving:** Owner approves only the identity mapping/resolution described in proposed_changes for the exact canonical configuration. Owner does not approve production admission.
- **Change:** `duplicate_conclusion`: B002 Pro+ candidate; admission duplicate rule flags collision with smart.5.pro.rwd.my2026.bev because "+" is stripped in key() -> confirm distinct configuration; keep smart.5.pro-plus.rwd.bev; do not merge with Pro; scope `IDENTITY_MAPPING_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** ADAC autokatalog smart #5 Pro+ (page 339568); sha256 `791ba0b5a4648c63ca00442d131ac52ec7446f525c1ccc7371f580fafcf9237e`; archive `b005_original/030.bin`; locator ADAC Technische Daten / Herstellerangabe — smart #5 Pro+
- **Consequences:** approval -> Pro+ stays a separate configuration; Pro remains mapped to existing my2026 row. No collision merge happens. Rejection -> A false duplicate merge would lose the Pro+ trim; keep pending until owner decides. Risk: Admission duplicate check still treats "Pro+" as "Pro" until a separate rule fix; this PR cannot change admission code.
- **Digests:** original_row_digest `147561574c3d51b7a01a3de19abdddce27bfbd51f3c263bfc330e7156ae6b5df`; proposed_final_row_digest `ae1eba41917c12b536b2c42f24e5bb8e06357d4b932f610bf6254ad5b2388f36`.

### B — XPENG G9L (6)

#### ID-G9L-QUARANTINE — READY_FOR_OWNER_DECISION — QUARANTINE
- **Vehicle:** XPeng G9L Standard (MY 2026, AT/DE) — `xpeng.g9l.standard.rwd.my2026.bev`
- **What the owner is approving:** Owner approves only the quarantine of the conflated identity while preserving the original ID. Owner does not accept any unsupported technical value or approve production admission.
- **Change:** `identity_status`: RESOLVED_CONFIGURATION in reference HEAD with quarantine notice 716; conflates RWD and AWD specifications -> preserve xpeng.g9l.standard.rwd.my2026.bev as quarantined; no automatic migration; do not delete or reassign the ID; scope `QUARANTINE_DECISION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S005 — XPENG G9L Technische Daten & Preisliste (AT) PDF; sha256 `18624cfe41f1241b12745763e51245bd2ae60242e0874142806b2e8ae38ea2c7`; archive `b005_supplemental/005.bin`; locator Technische Daten & Preisliste_XPENG G9L — table columns Performance Ultra 6-seat / Long Range Ultra 7-seat / Performance Ultra 7-seat
- **Consequences:** approval -> Original ID stays visible as quarantined. No calculation/admission uses it. The three official variant IDs remain the only mapping targets. Rejection -> The conflated row stays in the active identity set and keeps wrong RWD/AWD technical values. Risk: Row still holds AT 86,600 (obs 1152), DE 79,600 (obs 1306), WLTP 22.5 and range 553 until separate decisions are applied.
- **Digests:** original_row_digest `06d4b7f90d05b1506bf0c15387fcd4960689da8a4f50eb12717e19425776e41d`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### ID-G9L-OBS-1151 — READY_FOR_OWNER_DECISION — PRICE_ACCEPTANCE
- **Vehicle:** XPeng G9L RWD Long Range Ultra (7-seater) (MY 2026, AT) — `xpeng.g9l.2026-launch.rwd-long-range-ultra-7-seater.my2026.bev`; existing canonical `xpeng.g9l.2026-launch.rwd-long-range-ultra-7-seater.my2026.bev`
- **What the owner is approving:** Owner approves only the acceptance of the cited AT price amount at owner-review level for the exact variant as described in proposed_changes. Owner does not approve production admission; full row readiness (identity, generation, AT own weight, effective date contract, register review) remains required.
- **Change:** `market_observations.AT.price_value`: 75600 -> 74600 EUR; scope `AT_PRICE_ACCEPTANCE_AT_OWNER_REVIEW_LEVEL_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S005 — XPENG G9L Technische Daten & Preisliste (AT) PDF; sha256 `18624cfe41f1241b12745763e51245bd2ae60242e0874142806b2e8ae38ea2c7`; archive `b005_supplemental/005.bin`; locator Technische Daten & Preisliste_XPENG G9L — table columns Performance Ultra 6-seat / Long Range Ultra 7-seat / Performance Ultra 7-seat
- **Consequences:** approval -> AT offer for this variant becomes EUR 74,600 with official PDF source; AT effective date still needs documentation before admission. Rejection -> AT observation remains EUR 75,600 from a German-source construction and conflicts with the official AT PDF. Risk: Official PDF price has no documented effective date; admission requires ISO price_date and complete row evidence, including AT own weight.
- **Digests:** original_row_digest `d5e30c6fa3449352f652ef577531efb2237fedd8e9afd27b07621f54754cff0c`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### ID-G9L-OBS-1152 — READY_FOR_OWNER_DECISION — PRICE_CLASSIFICATION
- **Vehicle:** XPeng G9L Standard (MY 2026, AT) — `xpeng.g9l.standard.rwd.my2026.bev`
- **What the owner is approving:** Owner approves only the stated price classification or rejection described in proposed_changes; owner does not approve the amount as a current price or for production price admission.
- **Change:** `market_observations.AT.price_value`: 86600 -> None; scope `PRICE_CLASSIFICATION_ONLY_NOT_CURRENT_PRICE_ACCEPTANCE_OR_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S005 — XPENG G9L Technische Daten & Preisliste (AT) PDF; sha256 `18624cfe41f1241b12745763e51245bd2ae60242e0874142806b2e8ae38ea2c7`; archive `b005_supplemental/005.bin`; locator Technische Daten & Preisliste_XPENG G9L — table columns Performance Ultra 6-seat / Long Range Ultra 7-seat / Performance Ultra 7-seat
- **Consequences:** approval -> Unsupported AT 86,600 is not used; original ID remains quarantined; no variant receives this price. Rejection -> An unsupported Standard row keeps a phantom AT offer in the reference database. Risk: DE observation 1306 (EUR 79,600) also sits on the conflated row; it matches the Performance Ultra 7-seat AWD price and needs a separate mapping decision.
- **Depends on:** ID-G9L-QUARANTINE
- **Digests:** original_row_digest `06d4b7f90d05b1506bf0c15387fcd4960689da8a4f50eb12717e19425776e41d`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### ID-G9L-OBS-1153 — DUPLICATE_OBSERVATION — DUPLICATE_MAPPING
- **Vehicle:** XPeng G9L Long Range 2WD 7-seat Ultra (MY None, AT) — `xpeng.g9l.long-range-2wd-7-seat-ultra.rwd.bev`; existing canonical `xpeng.g9l.2026-launch.rwd-long-range-ultra-7-seater.my2026.bev`
- **What the owner is approving:** Owner approves only the duplicate mapping/resolution described in proposed_changes. No ID is deleted or reassigned and no production configuration is approved.
- **Change:** `market_observations.AT.price_value`: 75600 -> None; scope `DUPLICATE_MAPPING_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S005 — XPENG G9L Technische Daten & Preisliste (AT) PDF; sha256 `18624cfe41f1241b12745763e51245bd2ae60242e0874142806b2e8ae38ea2c7`; archive `b005_supplemental/005.bin`; locator Technische Daten & Preisliste_XPENG G9L — table columns Performance Ultra 6-seat / Long Range Ultra 7-seat / Performance Ultra 7-seat
- **Consequences:** approval -> Duplicate AT 75,600 candidate and duplicate row are retired or linked; one canonical variant holds the official price. Rejection -> Two AT prices (75,600 and 74,600) remain for the same variant across duplicate rows. Risk: Duplicate row also carries DE 79,600 (obs 1307, NEXUS-301) which may belong to another variant; separate review needed.
- **Digests:** original_row_digest `08b5efffc8c242f1c257244df4bb9f141f80358ef89b2d12b59cdfcab1ffda0b`; proposed_final_row_digest null (CONTAINS_NON_APPLICABLE_OR_RESOLVED_DECISION).

#### ID-G9L-NOTICE-702 — DUPLICATE_OBSERVATION — DUPLICATE_MAPPING
- **Vehicle:** XPeng G9L Long Range 2WD 7-seat Ultra (MY None, AT/DE) — `xpeng.g9l.long-range-2wd-7-seat-ultra.rwd.bev`; existing canonical `xpeng.g9l.2026-launch.rwd-long-range-ultra-7-seater.my2026.bev`
- **What the owner is approving:** Owner approves only the duplicate mapping/resolution described in proposed_changes. No ID is deleted or reassigned and no production configuration is approved.
- **Change:** `quarantine_notice.702`: Notice 702 on rwd-long-range-ultra row: "duplicate of xpeng.g9l.long-range-2wd-7-seat-ultra.rwd.bev (same variant)" -> resolve duplicate in favor of existing official variant xpeng.g9l.2026-launch.rwd-long-range-ultra-7-seater.my2026.bev; retire duplicate row only after owner approval; scope `DUPLICATE_MAPPING_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S005 — XPENG G9L Technische Daten & Preisliste (AT) PDF; sha256 `18624cfe41f1241b12745763e51245bd2ae60242e0874142806b2e8ae38ea2c7`; archive `b005_supplemental/005.bin`; locator Technische Daten & Preisliste_XPENG G9L — table columns Performance Ultra 6-seat / Long Range Ultra 7-seat / Performance Ultra 7-seat
- **Consequences:** approval -> Duplicate row and notice 702 are closed by an explicit mapping; no automatic data migration occurs. Rejection -> Notice 702 stays open and two rows remain for the same variant. Risk: Duplicate row carries DE 79,600 and an indicative AT price; both need cleanup after mapping.
- **Digests:** original_row_digest `08b5efffc8c242f1c257244df4bb9f141f80358ef89b2d12b59cdfcab1ffda0b`; proposed_final_row_digest null (CONTAINS_NON_APPLICABLE_OR_RESOLVED_DECISION).

#### ID-G9L-PRICE-74600-VS-75600 — READY_FOR_OWNER_DECISION — PRICE_ACCEPTANCE
- **Vehicle:** XPeng G9L RWD Long Range Ultra (7-seater) (MY 2026, AT) — `xpeng.g9l.2026-launch.rwd-long-range-ultra-7-seater.my2026.bev`; existing canonical `xpeng.g9l.2026-launch.rwd-long-range-ultra-7-seater.my2026.bev`
- **What the owner is approving:** Owner approves only the acceptance of the cited AT price amount at owner-review level for the exact variant as described in proposed_changes. Owner does not approve production admission; full row readiness (identity, generation, AT own weight, effective date contract, register review) remains required.
- **Change:** `market_observations.AT.price_value`: 75600 -> 74600 EUR; scope `AT_PRICE_ACCEPTANCE_AT_OWNER_REVIEW_LEVEL_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S005 — XPENG G9L Technische Daten & Preisliste (AT) PDF; sha256 `18624cfe41f1241b12745763e51245bd2ae60242e0874142806b2e8ae38ea2c7`; archive `b005_supplemental/005.bin`; locator Technische Daten & Preisliste_XPENG G9L — table columns Performance Ultra 6-seat / Long Range Ultra 7-seat / Performance Ultra 7-seat
- **Consequences:** approval -> Single official AT price observation for Long Range Ultra 7-seat RWD is EUR 74,600; admission still needs documented effective date and complete evidence. Rejection -> Conflicting AT prices 75,600 and 74,600 remain and the unsupported value may be used for AT. Risk: Official AT PDF does not state an effective date; EUR 74,600 cannot silently become an approved dated offer.
- **Digests:** original_row_digest `d5e30c6fa3449352f652ef577531efb2237fedd8e9afd27b07621f54754cff0c`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

### C — XPENG Austrian offers (4)

#### PR-XPENG-AT-1302 — READY_FOR_OWNER_DECISION — SOURCE_ATTRIBUTION
- **Vehicle:** XPeng G6 AWD Performance (MY 2026, AT) — `xpeng.g6.oct-2026-facelift.awd-performance.my2026.bev`; existing canonical `xpeng.g6.oct-2026-facelift.awd-performance.my2026.bev`
- **What the owner is approving:** Owner approves only the source/trim attribution correction described in proposed_changes; owner does not approve a price change, current price acceptance or production admission.
- **Change:** `market_observations.AT.source_id`: observation 1302 AT EUR 51600 cites German source NEXUS-301:g6-de-2026-10 for AT -> re-attribute AT offer to official AT source TERMINUS-B005-S003; value remains EUR 51600; scope `SOURCE_ATTRIBUTION_ONLY_NOT_PRICE_OR_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S003 — XPENG Österreich configurator (G9); sha256 `2e8170309b544a188783992be31bd45e250d41a2fc98ab7e1449263822603283`; archive `b005_supplemental/003.bin`; locator Official XPENG Österreich configurator; observed price text "AWD Performance EUR 51.600"; observation id 1302
- **Consequences:** approval -> AT offer source becomes the official AT configurator; the exact value is supported. Admission still requires a complete row (AT own weight, generation, ISO price date, full assertions). Rejection -> AT offer keeps a German source and remains quarantined; value is not usable for AT admission. Risk: The official AT price is proven, but the row is not admission-ready: AT own weight, generation, effective-date ISO format and other admission conditions remain open.
- **Digests:** original_row_digest `c5555a73b8e1950b86197016427290d5b1432061bcd90f45aec7161f6a37cfc2`; proposed_final_row_digest `84ab8d9754601f877a8e1dc66d776bb9b02231f811a4ce993c84c6ad19b67e00`.

#### PR-XPENG-AT-1303 — READY_FOR_OWNER_DECISION — SOURCE_ATTRIBUTION
- **Vehicle:** XPeng G6 Long Range (MY 2026, AT) — `xpeng.g6.oct-2026-facelift.rwd-long-range.my2026.bev`; existing canonical `xpeng.g6.oct-2026-facelift.rwd-long-range.my2026.bev`
- **What the owner is approving:** Owner approves only the source/trim attribution correction described in proposed_changes; owner does not approve a price change, current price acceptance or production admission.
- **Change:** `market_observations.AT.source_id`: observation 1303 AT EUR 47600 cites German source NEXUS-301:g6-de-2026-10 for AT -> re-attribute AT offer to official AT source TERMINUS-B005-S003; value remains EUR 47600; scope `SOURCE_ATTRIBUTION_ONLY_NOT_PRICE_OR_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S003 — XPENG Österreich configurator (G9); sha256 `2e8170309b544a188783992be31bd45e250d41a2fc98ab7e1449263822603283`; archive `b005_supplemental/003.bin`; locator Official XPENG Österreich configurator; observed price text "RWD Long Range EUR 47.600"; observation id 1303
- **Consequences:** approval -> AT offer source becomes the official AT configurator; the exact value is supported. Admission still requires a complete row (AT own weight, generation, ISO price date, full assertions). Rejection -> AT offer keeps a German source and remains quarantined; value is not usable for AT admission. Risk: The official AT price is proven, but the row is not admission-ready: AT own weight, generation, effective-date ISO format and other admission conditions remain open.
- **Digests:** original_row_digest `b1c3e9e5c986a3dc44bfea12fea6e9c1b1d3bd0e12325eceedf3fae4a1688624`; proposed_final_row_digest `1f845f280c6edb9c08088ef5564f509bb8c29b8c0f17e3d97b7ab7ee599504c4`.

#### PR-XPENG-AT-1304 — READY_FOR_OWNER_DECISION — SOURCE_ATTRIBUTION
- **Vehicle:** XPeng G9 AWD Performance (MY 2026, AT) — `xpeng.g9.oct-2026-facelift.awd-performance.my2026.bev`; existing canonical `xpeng.g9.oct-2026-facelift.awd-performance.my2026.bev`
- **What the owner is approving:** Owner approves only the source/trim attribution correction described in proposed_changes; owner does not approve a price change, current price acceptance or production admission.
- **Change:** `market_observations.AT.source_id`: observation 1304 AT EUR 72600 cites German source NEXUS-301:g9-de-2026-10 for AT -> re-attribute AT offer to official AT source TERMINUS-B005-S004; value remains EUR 72600; scope `SOURCE_ATTRIBUTION_ONLY_NOT_PRICE_OR_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S004 — XPENG Österreich configurator (G9); sha256 `970c31f16c1c03bc1e459bb5ca3e95306a6a0f05007ba623a4bfeb01c0644a4d`; archive `b005_supplemental/004.bin`; locator Official XPENG Österreich configurator; observed price text "AWD Performance EUR 72.600"; observation id 1304
- **Consequences:** approval -> AT offer source becomes the official AT configurator; the exact value is supported. Admission still requires a complete row (AT own weight, generation, ISO price date, full assertions). Rejection -> AT offer keeps a German source and remains quarantined; value is not usable for AT admission. Risk: The official AT price is proven, but the row is not admission-ready: AT own weight, generation, effective-date ISO format and other admission conditions remain open.
- **Digests:** original_row_digest `730879e308d5fe089bf8a6b8b7621b1cc03db1165aa1e30ac0c64875f3808037`; proposed_final_row_digest `a579efafa33405324226f09f165623f3e73217368b7524313bb261ce025efbfa`.

#### PR-XPENG-AT-1305 — READY_FOR_OWNER_DECISION — SOURCE_ATTRIBUTION
- **Vehicle:** XPeng G9 Long Range (MY 2026, AT) — `xpeng.g9.oct-2026-facelift.rwd-long-range.my2026.bev`; existing canonical `xpeng.g9.oct-2026-facelift.rwd-long-range.my2026.bev`
- **What the owner is approving:** Owner approves only the source/trim attribution correction described in proposed_changes; owner does not approve a price change, current price acceptance or production admission.
- **Change:** `market_observations.AT.source_id`: observation 1305 AT EUR 63600 cites German source NEXUS-301:g9-de-2026-10 for AT -> re-attribute AT offer to official AT source TERMINUS-B005-S004; value remains EUR 63600; scope `SOURCE_ATTRIBUTION_ONLY_NOT_PRICE_OR_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S004 — XPENG Österreich configurator (G9); sha256 `970c31f16c1c03bc1e459bb5ca3e95306a6a0f05007ba623a4bfeb01c0644a4d`; archive `b005_supplemental/004.bin`; locator Official XPENG Österreich configurator; observed price text "RWD Long Range EUR 63.600"; observation id 1305
- **Consequences:** approval -> AT offer source becomes the official AT configurator; the exact value is supported. Admission still requires a complete row (AT own weight, generation, ISO price date, full assertions). Rejection -> AT offer keeps a German source and remains quarantined; value is not usable for AT admission. Risk: The official AT price is proven, but the row is not admission-ready: AT own weight, generation, effective-date ISO format and other admission conditions remain open.
- **Digests:** original_row_digest `d8f3517e18de75a7a061cef6fe228d614b3c4e3a7b903aca440e3866f4b8b7d7`; proposed_final_row_digest `361cb2ca5fe289c770e655fa15bf22d0c6830897a6e4b31ed64ac97c9d17c2b5`.

### D — Renault WLTP (2)

#### TECH-RENAULT-WLTP-ADVANCE — READY_FOR_OWNER_DECISION — TECHNICAL_VALUE_CORRECTION
- **Vehicle:** Renault R4 E-Tech 52 kWh Advance (MY 2026, DE) — `renault.r4-e-tech.52-kwh.advance.bev`; existing canonical `renault.r4-e-tech.52-kwh.advance.bev`
- **What the owner is approving:** Owner approves only the technical value correction described in proposed_changes. Owner does not approve production admission.
- **Change:** `specs.wltp_consumption_kwh_100km`: 14.8 -> 14.9 kWh/100km; scope `TECHNICAL_VALUE_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** ADAC autokatalog Renault 4 E-Tech 52 kWh Advance (page 348051); sha256 `75c8ed50b99734f6951f7544521aee14c88d9b38719a792c7187cbaaf2cfb3ec`; archive `b005_original/018.bin`; locator ADAC Technische Daten — Verbrauch kombiniert (WLTP), exact variant page; wheel size 195/60 R18
- **Consequences:** approval -> Field becomes 14.9 kWh/100km and the WLTP assertion is replaced with the exact-variant value; row admission still needs generation, AT own weight and other fields. Rejection -> Inventory keeps 14.8 kWh/100km, which differs from the current ADAC exact-variant page. Risk: ADAC page retrieved 2026-12-17 has no effective date; other sources report different cycle/publication values; equipment (canvas roof and mass/CwA) explains the variant difference, so no averaging is valid.
- **Depends on:** ID-RESOLVE-RENAULT-R4-E-TECH-52-KWH-ADVANCE-BEV
- **Digests:** original_row_digest `ca774454256ab8d5d8450078c70df599179e78b3c38f1f9d05d6ef57817273eb`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### TECH-RENAULT-WLTP-ICONIC — READY_FOR_OWNER_DECISION — TECHNICAL_VALUE_CORRECTION
- **Vehicle:** Renault R4 E-Tech 52 kWh Iconic plein sud (MY 2026, DE) — `renault.r4-e-tech.52-kwh.iconic-plein-sud.bev`; existing canonical `renault.r4-e-tech.52-kwh.iconic-plein-sud.bev`
- **What the owner is approving:** Owner approves only the technical value correction described in proposed_changes. Owner does not approve production admission.
- **Change:** `specs.wltp_consumption_kwh_100km`: 14.9 -> 15.6 kWh/100km; scope `TECHNICAL_VALUE_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** ADAC autokatalog Renault 4 E-Tech 52 kWh Iconic plein sud (page 350728); sha256 `7d66e3bf13bf7f7288cede0385eb33b9dedfbcd827bb466491590372a946b60a`; archive `b005_original/019.bin`; locator ADAC Technische Daten — Verbrauch kombiniert (WLTP), exact variant page; wheel size 195/60 R18
- **Consequences:** approval -> Field becomes 15.6 kWh/100km and the WLTP assertion is replaced with the exact-variant value; row admission still needs generation, AT own weight and other fields. Rejection -> Inventory keeps 14.9 kWh/100km, which differs from the current ADAC exact-variant page. Risk: ADAC page retrieved 2026-12-17 has no effective date; other sources report different cycle/publication values; equipment (canvas roof and mass/CwA) explains the variant difference, so no averaging is valid.
- **Depends on:** ID-RESOLVE-RENAULT-R4-E-TECH-52-KWH-ICONIC-PLEIN-SUD-BEV
- **Digests:** original_row_digest `9709060ffa26925aaf65577d8dc19498027d32908f254e78a72801df89fc037e`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

### E — Smart price attribution (6)

#### PRICE-SMART-AT-44600-PRO — RESEARCH_ONLY — PRICE_CLASSIFICATION
- **Vehicle:** smart #5 Pro (MY 2026, AT) — `smart.5.pro.rwd.my2026.bev`; existing canonical `smart.5.pro.rwd.my2026.bev`
- **What the owner is approving:** Owner approves only the stated price classification or rejection described in proposed_changes; owner does not approve the amount as a current price or for production price admission.
- **Change:** `market_observations.AT.price_value`: 44600 -> 44600 EUR; scope `PRICE_CLASSIFICATION_ONLY_NOT_CURRENT_PRICE_ACCEPTANCE_OR_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S010 — smart #5 price evidence (authorized Austrian dealer Pappas (not OEM/importer price list)); sha256 `e1ec982bef2e5f31340e959097c50573c24b7d93d705833027723a03591d5c00`; archive `b005_supplemental/010.bin`; locator Authorized dealer page pappas.at — smart #5 Pro card; Stand 07/2026
- **Consequences:** approval -> Only research-only status is approved; production admission remains blocked until an official OEM/importer AT gross list price is preserved. Rejection -> Dealer candidate is not recorded; the official AT Pro price gap remains open. Risk: Pappas is an authorized dealer, not OEM/importer. Date precision is month only (Stand 07/2026).
- **Conflicts with:** PRICE-SMART-AT-41790-PROMO, PRICE-SMART-AT-49000-HISTORICAL, PRICE-SMART-AT-49600-MISASSIGNED (same price field; resolve jointly)
- **Digests:** original_row_digest `b3e270db9a813131a6894ff5a9668bcaa48a99a441092215eb55a05d0739a020`; proposed_final_row_digest null (CONTAINS_NON_APPLICABLE_OR_RESOLVED_DECISION).

#### PRICE-SMART-AT-49600-MISASSIGNED — READY_FOR_OWNER_DECISION — SOURCE_ATTRIBUTION
- **Vehicle:** smart #5 Pro (MY 2026, AT) — `smart.5.pro.rwd.my2026.bev`; existing canonical `smart.5.pro-plus.rwd.bev`
- **What the owner is approving:** Owner approves only the source/trim attribution correction described in proposed_changes; owner does not approve a price change, current price acceptance or production admission.
- **Change:** `market_observations.AT.price_value`: 49600 -> 49600 EUR; scope `SOURCE_ATTRIBUTION_ONLY_NOT_PRICE_OR_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S010 — smart #5 price evidence (authorized Austrian dealer Pappas (not OEM/importer price list)); sha256 `e1ec982bef2e5f31340e959097c50573c24b7d93d705833027723a03591d5c00`; archive `b005_supplemental/010.bin`; locator Authorized dealer page pappas.at — smart #5 Pro+ card; Stand 07/2026
- **Consequences:** approval -> Pro AT row no longer carries a Pro+ price; Pro+ research record holds EUR 49,600 dealer candidate; no production approval. Rejection -> A Pro+ price remains wrongly attached to Pro, keeping the Pro price conflict alive. Risk: Dealer source and month-only date; Pro+ official AT OEM price still missing.
- **Conflicts with:** PRICE-SMART-AT-41790-PROMO, PRICE-SMART-AT-44600-PRO, PRICE-SMART-AT-49000-HISTORICAL (same price field; resolve jointly)
- **Digests:** original_row_digest `b3e270db9a813131a6894ff5a9668bcaa48a99a441092215eb55a05d0739a020`; proposed_final_row_digest null (CONTAINS_NON_APPLICABLE_OR_RESOLVED_DECISION).

#### PRICE-SMART-AT-41790-PROMO — READY_FOR_OWNER_DECISION — PRICE_CLASSIFICATION
- **Vehicle:** smart #5 Pro (MY 2026, AT) — `smart.5.pro.rwd.my2026.bev`; existing canonical `smart.5.pro.rwd.my2026.bev`
- **What the owner is approving:** Owner approves only the stated price classification or rejection described in proposed_changes; owner does not approve the amount as a current price or for production price admission.
- **Change:** `market_observations.AT.price_value`: 41790 -> None; scope `PRICE_CLASSIFICATION_ONLY_NOT_CURRENT_PRICE_ACCEPTANCE_OR_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S013 — smart #5 price evidence (official smart Österreich financing-and-leasing/cashbuy page (Storyblok embedded text)); sha256 `5cc9b22e9baf92a15155196fd1a7deca3e7e346c1fa408771637d7cf3c40195b`; archive `b005_supplemental/013.bin`; locator smart.at financing-and-leasing/cashbuy page — embedded Storyblok marketing card
- **Consequences:** approval -> No list price is recorded; a promotional card no longer looks like an official gross list price. Rejection -> A financing "Ab" price remains represented as an AT list price for Pro. Risk: Page text is only "Ab 41.790 €" in an embedded Storyblok marketing card; trim and effective date cannot be established.
- **Conflicts with:** PRICE-SMART-AT-44600-PRO, PRICE-SMART-AT-49000-HISTORICAL, PRICE-SMART-AT-49600-MISASSIGNED (same price field; resolve jointly)
- **Digests:** original_row_digest `b3e270db9a813131a6894ff5a9668bcaa48a99a441092215eb55a05d0739a020`; proposed_final_row_digest null (CONTAINS_NON_APPLICABLE_OR_RESOLVED_DECISION).

#### PRICE-SMART-DE-51400-PROPLUS — READY_FOR_OWNER_DECISION — SOURCE_ATTRIBUTION
- **Vehicle:** smart #5 Pro (MY 2026, DE) — `smart.5.pro.rwd.my2026.bev`; existing canonical `smart.5.pro.rwd.my2026.bev`
- **What the owner is approving:** Owner approves only the source/trim attribution correction described in proposed_changes; owner does not approve a price change, current price acceptance or production admission.
- **Change:** `market_observations.DE.price_value`: 51400 -> 51400 EUR; scope `SOURCE_ATTRIBUTION_ONLY_NOT_PRICE_OR_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B002-S106 — smart #5 price evidence (official smart Deutschland Line Overview (Stand 12.08.2026)); sha256 `aa1b70e37837686563eecdb63513571b1ffa5eb3595a9245534ea2c9900760c5`; archive `b005_original/106.bin`; locator Official smart Deutschland Line Overview PDF — Stand 12.08.2026
- **Consequences:** approval -> Pro DE row no longer carries a Pro+ price; Pro+ DE reference is correct; AT remains untouched. Rejection -> Pro DE row keeps the Pro+ price, and the SMART_5_PRO_DE_PRICE_CONFLICT hold cannot be cleared. Risk: No current official DE Pro price in hand; ended 45,900 cannot substitute for current.
- **Conflicts with:** PRICE-SMART-DE-45900-HISTORICAL (same price field; resolve jointly)
- **Digests:** original_row_digest `b3e270db9a813131a6894ff5a9668bcaa48a99a441092215eb55a05d0739a020`; proposed_final_row_digest null (CONTAINS_NON_APPLICABLE_OR_RESOLVED_DECISION).

#### PRICE-SMART-DE-45900-HISTORICAL — READY_FOR_OWNER_DECISION — PRICE_CLASSIFICATION
- **Vehicle:** smart #5 Pro (MY 2026, DE) — `smart.5.pro.rwd.my2026.bev`; existing canonical `smart.5.pro.rwd.my2026.bev`
- **What the owner is approving:** Owner approves only the stated price classification or rejection described in proposed_changes; owner does not approve the amount as a current price or for production price admission.
- **Change:** `market_observations.DE.price_value`: 45900 -> None; scope `PRICE_CLASSIFICATION_ONLY_NOT_CURRENT_PRICE_ACCEPTANCE_OR_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B002-S028 — smart #5 price evidence (ADAC ended model window 04/25-08/26 and smart DE launch press release 28.04.2025); sha256 `efca39a1ad6291d78dbb9dd0b4df07e8ee55ec71d2080f8544ffa2dab019340f`; archive `b005_original/028.bin`; locator ADAC smart #5 Pro page 339567 — stock window 04/25-08/26; smart DE launch release 28.04.2025
- **Consequences:** approval -> Historical offer is excluded from active admission; Pro DE current price remains unresolved. Rejection -> Ended 45,900 may be mistakenly used as current price. Risk: Effective end is month only; same amount recurs in AT historical 49,000 context with EcoLift; no current official Pro price.
- **Depends on:** ID-SMART-PRO-MAP
- **Conflicts with:** PRICE-SMART-DE-51400-PROPLUS (same price field; resolve jointly)
- **Digests:** original_row_digest `b3e270db9a813131a6894ff5a9668bcaa48a99a441092215eb55a05d0739a020`; proposed_final_row_digest null (CONTAINS_NON_APPLICABLE_OR_RESOLVED_DECISION).

#### PRICE-SMART-AT-49000-HISTORICAL — READY_FOR_OWNER_DECISION — PRICE_CLASSIFICATION
- **Vehicle:** smart #5 Pro (MY 2026, AT) — `smart.5.pro.rwd.my2026.bev`; existing canonical `smart.5.pro.rwd.my2026.bev`
- **What the owner is approving:** Owner approves only the stated price classification or rejection described in proposed_changes; owner does not approve the amount as a current price or for production price admission.
- **Change:** `market_observations.AT.price_value`: 49000 -> None; scope `PRICE_CLASSIFICATION_ONLY_NOT_CURRENT_PRICE_ACCEPTANCE_OR_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S014 — smart #5 price evidence (official smart Newsroom AT launch release); sha256 `45368129a933fa6264d47d36bb53006124c595e22afe23fddf10a5223f373351`; archive `b005_supplemental/014.bin`; locator Official smart Newsroom AT launch release 08.05.2025
- **Consequences:** approval -> Historical launch offer stays out of active admission. Rejection -> May 2025 launch price could be used as current AT price. Risk: Launch context included an EcoLift bonus; current official OEM AT Pro gross list remains source-blocked.
- **Conflicts with:** PRICE-SMART-AT-41790-PROMO, PRICE-SMART-AT-44600-PRO, PRICE-SMART-AT-49600-MISASSIGNED (same price field; resolve jointly)
- **Digests:** original_row_digest `b3e270db9a813131a6894ff5a9668bcaa48a99a441092215eb55a05d0739a020`; proposed_final_row_digest null (CONTAINS_NON_APPLICABLE_OR_RESOLVED_DECISION).

### F — Generation proposals (37)

#### GEN-ZEEKR-7X-LONG-RANGE-RWD-BEV — READY_FOR_OWNER_DECISION — GENERATION_MAPPING
- **Vehicle:** Zeekr 7X Long Range (MY 2026, DE/AT) — `zeekr.7x.long-range.rwd.bev`
- **What the owner is approving:** Owner approves only the generation field designation "gen1-2026" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> gen1-2026; scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S025 — generation proposal evidence; sha256 `acdeaca1e63a80dba2f16b9047d25c0dfa958661f53ee6f5b28d3a103624100d`; archive `b005_supplemental/025.bin`; locator B005 generation_mapping_proposals.json — source evidence for proposed generation
- **Consequences:** approval -> Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Generation numeral/label is a taxonomy proposal; not proven by a primary registration document in this pass.
- **Depends on:** ID-RESOLVE-ZEEKR-7X-LONG-RANGE-RWD-BEV
- **Digests:** original_row_digest `314922bf252ddca3802873c293af73b8266a26fd23975542e5236c9a51477fce`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### GEN-ZEEKR-7X-CORE-RWD-BEV — READY_FOR_OWNER_DECISION — GENERATION_MAPPING
- **Vehicle:** Zeekr 7X Core (MY 2026, DE/AT) — `zeekr.7x.core.rwd.bev`
- **What the owner is approving:** Owner approves only the generation field designation "gen1-2026" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> gen1-2026; scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S025 — generation proposal evidence; sha256 `acdeaca1e63a80dba2f16b9047d25c0dfa958661f53ee6f5b28d3a103624100d`; archive `b005_supplemental/025.bin`; locator B005 generation_mapping_proposals.json — source evidence for proposed generation
- **Consequences:** approval -> Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Generation numeral/label is a taxonomy proposal; not proven by a primary registration document in this pass.
- **Depends on:** ID-RESOLVE-ZEEKR-7X-CORE-RWD-BEV
- **Digests:** original_row_digest `1e1b52e29db97444d7086c73dd9ffda5a9f1137a1f2733701f2e0c9f550b4aca`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### GEN-ZEEKR-7X-PRIVILEGE-AWD-BEV — READY_FOR_OWNER_DECISION — GENERATION_MAPPING
- **Vehicle:** Zeekr 7X Privilege AWD (MY 2026, DE/AT) — `zeekr.7x.privilege.awd.bev`
- **What the owner is approving:** Owner approves only the generation field designation "gen1-2026" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> gen1-2026; scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S025 — generation proposal evidence; sha256 `acdeaca1e63a80dba2f16b9047d25c0dfa958661f53ee6f5b28d3a103624100d`; archive `b005_supplemental/025.bin`; locator B005 generation_mapping_proposals.json — source evidence for proposed generation
- **Consequences:** approval -> Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Generation numeral/label is a taxonomy proposal; not proven by a primary registration document in this pass.
- **Depends on:** ID-RESOLVE-ZEEKR-7X-PRIVILEGE-AWD-BEV
- **Digests:** original_row_digest `dd2f4bcfdaf7e92d208144c33c33df49d53b9952666d5e385e4db492463a2126`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### GEN-LUCID-GRAVITY-GRAND-TOURING-AWD-BEV — MISSING_EVIDENCE — GENERATION_MAPPING
- **Vehicle:** Lucid Gravity Grand Touring AWD (MY 2026, DE/AT) — `lucid.gravity.grand-touring.awd.bev`
- **What the owner is approving:** Owner approves only the generation field designation "gen1-2026" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> gen1-2026; scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Generation evidence:** source TERMINUS-B005-S036 — Lucid de-de Gravity page; sha256 `e71605cb4580a11befa54bfcf2c3ca049a86ab903bab70a9bdcd1f3857d65eb2`; locator Official Lucid de-de model page: Germany/Switzerland market only; no Austria offer | Only archived source is the Lucid de-de market page (Germany/Switzerland only; no AT offer). It does not state a generation designation; no repository taxonomy row exists for Lucid Gravity. The ADAC technical page URL in the row is not archived with bytes.; taxonomy None at `ebf2c8d6816c3390d023ecf83f9a93df4bfc0183`; derivation: No Lucid generation row in repository taxonomy; no archived source states a generation designation. Primary generation evidence missing.
- **Consequences:** approval -> Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Generation proposal gen1-2026 is not supported by a primary source or exact repository taxonomy. Primary generation evidence is missing.
- **Depends on:** ID-RESOLVE-LUCID-GRAVITY-GRAND-TOURING-AWD-BEV
- **Digests:** original_row_digest `0fecb791f02e8b160cdcef9d97d1ff2ebb9d44060f9e1ea44281c5bfe56e24e7`; proposed_final_row_digest null (CONTAINS_NON_APPLICABLE_OR_RESOLVED_DECISION).

#### GEN-VOLVO-ES90-SINGLE-MOTOR-EXTENDED-RANGE-PLUS-RWD-BEV — CONDITIONAL_DECISION — GENERATION_MAPPING
- **Vehicle:** Volvo ES90 Single Motor Extended Range Plus (MY 2026, DE/AT) — `volvo.es90.single-motor-extended-range.plus.rwd.bev`
- **What the owner is approving:** Owner approves only the generation field designation "gen1-2026" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> gen1-2026; scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S028 — generation proposal evidence; sha256 `617a4b907c0f9093aabfbf92fe0413420a903ed75cdd92af866b04006eed0e84`; archive `b005_supplemental/028.bin`; locator B005 generation_mapping_proposals.json — source evidence for proposed generation
- **Consequences:** approval -> Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Identity is unresolved; proposal is conditional.
- **Digests:** original_row_digest `b7f6be35c64603644ba11cbf14c6e2ed2fa6cd00e632e373af249eb3647bbd37`; proposed_final_row_digest `0e056fb9c51dc7a63f3bf2db12ffe7bebe819b0bb89400423adfb5f672d8a952`.

#### GEN-VOLVO-ES90-SINGLE-MOTOR-EXTENDED-RANGE-ULTRA-RWD-BEV — CONDITIONAL_DECISION — GENERATION_MAPPING
- **Vehicle:** Volvo ES90 Single Motor Extended Range Ultra (MY 2026, DE/AT) — `volvo.es90.single-motor-extended-range.ultra.rwd.bev`
- **What the owner is approving:** Owner approves only the generation field designation "gen1-2026" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> gen1-2026; scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S028 — generation proposal evidence; sha256 `617a4b907c0f9093aabfbf92fe0413420a903ed75cdd92af866b04006eed0e84`; archive `b005_supplemental/028.bin`; locator B005 generation_mapping_proposals.json — source evidence for proposed generation
- **Consequences:** approval -> Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Identity is unresolved; proposal is conditional.
- **Digests:** original_row_digest `95d76db8e499e3cfbc171e727ecd542bc9198bda37d8ba1633db231712dd2233`; proposed_final_row_digest `2247de72fbe909710855ff8b31a6f9349f4b7da297dd3bbe5a9dc28ffb606a21`.

#### GEN-VOLVO-ES90-TWIN-MOTOR-PERFORMANCE-PLUS-AWD-BEV — CONDITIONAL_DECISION — GENERATION_MAPPING
- **Vehicle:** Volvo ES90 Twin Motor Performance Plus AWD (MY 2026, DE/AT) — `volvo.es90.twin-motor-performance.plus.awd.bev`
- **What the owner is approving:** Owner approves only the generation field designation "gen1-2026" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> gen1-2026; scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S028 — generation proposal evidence; sha256 `617a4b907c0f9093aabfbf92fe0413420a903ed75cdd92af866b04006eed0e84`; archive `b005_supplemental/028.bin`; locator B005 generation_mapping_proposals.json — source evidence for proposed generation
- **Consequences:** approval -> Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Identity is unresolved; proposal is conditional.
- **Digests:** original_row_digest `dd7c4b96987e676dc6a17814da4066ae521e185f2462117678236397c374e474`; proposed_final_row_digest `c3cb59da428a6b11b917eea315a600af0b4e4f96096b915028621569401f28e8`.

#### GEN-VOLVO-ES90-TWIN-MOTOR-ULTRA-AWD-BEV — CONDITIONAL_DECISION — GENERATION_MAPPING
- **Vehicle:** Volvo ES90 Twin Motor Ultra AWD (MY 2026, DE/AT) — `volvo.es90.twin-motor.ultra.awd.bev`
- **What the owner is approving:** Owner approves only the generation field designation "gen1-2026" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> gen1-2026; scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S028 — generation proposal evidence; sha256 `617a4b907c0f9093aabfbf92fe0413420a903ed75cdd92af866b04006eed0e84`; archive `b005_supplemental/028.bin`; locator B005 generation_mapping_proposals.json — source evidence for proposed generation
- **Consequences:** approval -> Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Identity is unresolved; proposal is conditional.
- **Digests:** original_row_digest `7caeaf9a666e233342629dfb903e1dcc27837e498340abc1f05f90d31aeaa17d`; proposed_final_row_digest `2816d690a5f9b75dbc1782c642dcc205578375009edb70c1d5f881a9286dcff2`.

#### GEN-VOLKSWAGEN-ID-POLO-37-KWH-LIFE-FWD-BEV — READY_FOR_OWNER_DECISION — GENERATION_MAPPING
- **Vehicle:** Volkswagen ID. Polo 37 kWh Life (MY 2026, DE/AT) — `volkswagen.id-polo.37-kwh.life.fwd.bev`
- **What the owner is approving:** Owner approves only the generation field designation "gen1-2026" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> gen1-2026; scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Generation evidence:** source TERMINUS-B002-S009 — Volkswagen AT ID. Polo price list — 37 kWh Life 99 kW; sha256 `04c01e17dc5319c05b3a74f55f0396368689e6672247300137ddc5fd617bcaaf`; locator Preisliste — ID. Polo Life 99 kW - 37 kWh | Taxonomy: data/inventory/consolidated_vehicle_inventory.json rows volkswagen.id-polo.gen1-2026.gti.fwd.my2026.bev, volkswagen.id-polo.gen1-2026.trend-37-kwh.fwd.my2026.bev at commit ebf2c8d6816c3390d023ecf83f9a93df4bfc0183 use generation gen1-2026 for MY2026 ID. Polo.; taxonomy gen1-2026 at `ebf2c8d6816c3390d023ecf83f9a93df4bfc0183`; derivation: Exact same make/model (Volkswagen ID. Polo, MY2026) resolved rows in the B009 snapshot already use generation "gen1-2026". Reuse of an existing inventory taxonomy value; no new naming convention.
- **Consequences:** approval -> Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Generation numeral follows the existing repository taxonomy for ID. Polo MY2026 (gen1-2026); owner must confirm the taxonomy reuse. Not a manufacturer-stated generation designation.
- **Depends on:** ID-RESOLVE-VOLKSWAGEN-ID-POLO-37-KWH-LIFE-FWD-BEV
- **Digests:** original_row_digest `4659019345c643abf63da699b6cf9034faf91a0a2bf9132aac6debb673f78bfd`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### GEN-VOLKSWAGEN-ID-POLO-52-KWH-LIFE-FWD-BEV — READY_FOR_OWNER_DECISION — GENERATION_MAPPING
- **Vehicle:** Volkswagen ID. Polo 52 kWh Life (MY 2026, DE/AT) — `volkswagen.id-polo.52-kwh.life.fwd.bev`
- **What the owner is approving:** Owner approves only the generation field designation "gen1-2026" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> gen1-2026; scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Generation evidence:** source TERMINUS-B002-S009 — Volkswagen AT ID. Polo price list — 52 kWh Life 155 kW; sha256 `04c01e17dc5319c05b3a74f55f0396368689e6672247300137ddc5fd617bcaaf`; locator Preisliste — ID. Polo Life 155 kW - 52 kWh | Taxonomy: data/inventory/consolidated_vehicle_inventory.json rows volkswagen.id-polo.gen1-2026.gti.fwd.my2026.bev, volkswagen.id-polo.gen1-2026.trend-37-kwh.fwd.my2026.bev at commit ebf2c8d6816c3390d023ecf83f9a93df4bfc0183 use generation gen1-2026 for MY2026 ID. Polo.; taxonomy gen1-2026 at `ebf2c8d6816c3390d023ecf83f9a93df4bfc0183`; derivation: Exact same make/model (Volkswagen ID. Polo, MY2026) resolved rows in the B009 snapshot already use generation "gen1-2026". Reuse of an existing inventory taxonomy value; no new naming convention.
- **Consequences:** approval -> Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Generation numeral follows the existing repository taxonomy for ID. Polo MY2026 (gen1-2026); owner must confirm the taxonomy reuse. Not a manufacturer-stated generation designation.
- **Depends on:** ID-RESOLVE-VOLKSWAGEN-ID-POLO-52-KWH-LIFE-FWD-BEV
- **Digests:** original_row_digest `f3ec22f36f979c5babdbe88e2a61913502acc063e279588cda2c5404042c15b3`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### GEN-VOLKSWAGEN-ID-POLO-52-KWH-STYLE-FWD-BEV — READY_FOR_OWNER_DECISION — GENERATION_MAPPING
- **Vehicle:** Volkswagen ID. Polo 52 kWh Style (MY 2026, DE/AT) — `volkswagen.id-polo.52-kwh.style.fwd.bev`
- **What the owner is approving:** Owner approves only the generation field designation "gen1-2026" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> gen1-2026; scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Generation evidence:** source TERMINUS-B002-S009 — Volkswagen AT ID. Polo price list — 52 kWh Style 155 kW; sha256 `04c01e17dc5319c05b3a74f55f0396368689e6672247300137ddc5fd617bcaaf`; locator Preisliste — ID. Polo Style 155 kW - 52 kWh | Taxonomy: data/inventory/consolidated_vehicle_inventory.json rows volkswagen.id-polo.gen1-2026.gti.fwd.my2026.bev, volkswagen.id-polo.gen1-2026.trend-37-kwh.fwd.my2026.bev at commit ebf2c8d6816c3390d023ecf83f9a93df4bfc0183 use generation gen1-2026 for MY2026 ID. Polo.; taxonomy gen1-2026 at `ebf2c8d6816c3390d023ecf83f9a93df4bfc0183`; derivation: Exact same make/model (Volkswagen ID. Polo, MY2026) resolved rows in the B009 snapshot already use generation "gen1-2026". Reuse of an existing inventory taxonomy value; no new naming convention.
- **Consequences:** approval -> Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Generation numeral follows the existing repository taxonomy for ID. Polo MY2026 (gen1-2026); owner must confirm the taxonomy reuse. Not a manufacturer-stated generation designation.
- **Depends on:** ID-RESOLVE-VOLKSWAGEN-ID-POLO-52-KWH-STYLE-FWD-BEV
- **Digests:** original_row_digest `23bd31e105d368432f42003a9587b7787027eddcf4152c40e30174b0a1f3db21`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### GEN-FIAT-GRANDE-PANDA-ELECTRIC-52-8-KWH-POP-BEV — CONDITIONAL_DECISION — GENERATION_MAPPING
- **Vehicle:** Fiat Grande Panda Electric 52.8 kWh Pop (MY 2026, DE/AT) — `fiat.grande-panda-electric.52-8-kwh.pop.bev`
- **What the owner is approving:** Owner approves only the generation field designation "gen1-2026" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> gen1-2026; scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S040 — generation proposal evidence; sha256 `973a2c57cd9375879c854651d6fd17660c7c63a3733e88a103e32d1ed750b492`; archive `b005_supplemental/040.bin`; locator B005 generation_mapping_proposals.json — source evidence for proposed generation
- **Consequences:** approval -> Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Identity is unresolved; proposal is conditional.
- **Digests:** original_row_digest `9f7482c4f74103955f0802528c0f0a805dcd049921f2711d918b93f568987ed4`; proposed_final_row_digest `ffdfb864361ffe5b3aa82169808ef5e9d8856f83f34369c414ea91ad23f3676b`.

#### GEN-RENAULT-R4-E-TECH-52-KWH-ADVANCE-BEV — READY_FOR_OWNER_DECISION — GENERATION_MAPPING
- **Vehicle:** Renault R4 E-Tech 52 kWh Advance (MY 2026, DE/AT) — `renault.r4-e-tech.52-kwh.advance.bev`
- **What the owner is approving:** Owner approves only the generation field designation "I (E-Tech elektrisch, seit 2025)" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> I (E-Tech elektrisch, seit 2025); scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Generation evidence:** source ADAC autokatalog Renault 4 E-Tech 52 kWh Advance (page 348051); sha256 `75c8ed50b99734f6951f7544521aee14c88d9b38719a792c7187cbaaf2cfb3ec`; locator ADAC Technische Daten — Verbrauch kombiniert (WLTP), exact variant page; wheel size 195/60 R18 | Taxonomy: data/inventory/consolidated_vehicle_inventory.json rows renault.r4.i-e-tech-elektrisch-seit-2025.evolution-e-tech-elektrisch-120-urban-range.fwd.bev, renault.r4.i-e-tech-elektrisch-seit-2025.techno-e-tech-elektrisch-150-comfort-range.fwd.bev at commit ebf2c8d6816c3390d023ecf83f9a93df4bfc0183 use generation "I (E-Tech elektrisch, seit 2025)".; taxonomy I (E-Tech elektrisch, seit 2025) at `ebf2c8d6816c3390d023ecf83f9a93df4bfc0183`; derivation: Exact same make/model (Renault 4 E-Tech, MY2026) rows in the B009 snapshot already use the exact generation string "I (E-Tech elektrisch, seit 2025)". Reuse of an existing inventory taxonomy value.
- **Consequences:** approval -> Generation field may be set to "I (E-Tech elektrisch, seit 2025)" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Generation string is the existing inventory taxonomy value for Renault 4 E-Tech; owner must confirm the taxonomy reuse. Not a manufacturer-stated generation designation.
- **Depends on:** ID-RESOLVE-RENAULT-R4-E-TECH-52-KWH-ADVANCE-BEV
- **Digests:** original_row_digest `ca774454256ab8d5d8450078c70df599179e78b3c38f1f9d05d6ef57817273eb`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### GEN-RENAULT-R4-E-TECH-52-KWH-ICONIC-PLEIN-SUD-BEV — READY_FOR_OWNER_DECISION — GENERATION_MAPPING
- **Vehicle:** Renault R4 E-Tech 52 kWh Iconic plein sud (MY 2026, DE/AT) — `renault.r4-e-tech.52-kwh.iconic-plein-sud.bev`
- **What the owner is approving:** Owner approves only the generation field designation "I (E-Tech elektrisch, seit 2025)" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> I (E-Tech elektrisch, seit 2025); scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Generation evidence:** source ADAC autokatalog Renault 4 E-Tech 52 kWh Iconic plein sud (page 350728); sha256 `7d66e3bf13bf7f7288cede0385eb33b9dedfbcd827bb466491590372a946b60a`; locator ADAC Technische Daten — Verbrauch kombiniert (WLTP), exact variant page; wheel size 195/60 R18 | Taxonomy: data/inventory/consolidated_vehicle_inventory.json rows renault.r4.i-e-tech-elektrisch-seit-2025.evolution-e-tech-elektrisch-120-urban-range.fwd.bev, renault.r4.i-e-tech-elektrisch-seit-2025.techno-e-tech-elektrisch-150-comfort-range.fwd.bev at commit ebf2c8d6816c3390d023ecf83f9a93df4bfc0183 use generation "I (E-Tech elektrisch, seit 2025)".; taxonomy I (E-Tech elektrisch, seit 2025) at `ebf2c8d6816c3390d023ecf83f9a93df4bfc0183`; derivation: Exact same make/model (Renault 4 E-Tech, MY2026) rows in the B009 snapshot already use the exact generation string "I (E-Tech elektrisch, seit 2025)". Reuse of an existing inventory taxonomy value.
- **Consequences:** approval -> Generation field may be set to "I (E-Tech elektrisch, seit 2025)" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Generation string is the existing inventory taxonomy value for Renault 4 E-Tech; owner must confirm the taxonomy reuse. Not a manufacturer-stated generation designation.
- **Depends on:** ID-RESOLVE-RENAULT-R4-E-TECH-52-KWH-ICONIC-PLEIN-SUD-BEV
- **Digests:** original_row_digest `9709060ffa26925aaf65577d8dc19498027d32908f254e78a72801df89fc037e`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### GEN-NISSAN-MICRA-40-KWH-ENGAGE-FWD-BEV — CONDITIONAL_DECISION — GENERATION_MAPPING
- **Vehicle:** Nissan Micra 40 kWh Engage (MY 2026, DE/AT) — `nissan.micra.40-kwh.engage.fwd.bev`
- **What the owner is approving:** Owner approves only the generation field designation "gen1-2026" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> gen1-2026; scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Generation evidence:** source TERMINUS-B002-S100 — Nissan AT Micra price list; sha256 `22ce6c60b9b8fe96ef1946e8a245c35b522c8188c3dfc07357f0ce3a3de06962`; locator Seite 2 — VERSIONEN, ENGAGE 40 kWh 122 PS (90 kW) | Existing repository rows do not provide a Micra generation taxonomy value; only the generic genN-YYYY convention (e.g. Nissan Leaf gen3-2026) exists. Archived AT price list identifies the variant but states no generation designation.; taxonomy None at `ebf2c8d6816c3390d023ecf83f9a93df4bfc0183`; derivation: No exact Micra generation row in repository taxonomy. Proposal gen1-2026 follows only the generic genN-YYYY convention; conditional on owner accepting convention.
- **Consequences:** approval -> Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Generation proposal gen1-2026 is not supported by a primary source or exact repository taxonomy. Owner may still adopt the repository convention explicitly.
- **Depends on:** ID-RESOLVE-NISSAN-MICRA-40-KWH-ENGAGE-FWD-BEV
- **Digests:** original_row_digest `e2f2029166eb074cc56e2e7879ce81bbe1141f296d07ed84f9ee2df93a115df0`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### GEN-NISSAN-MICRA-40-KWH-ADVANCE-FWD-BEV — CONDITIONAL_DECISION — GENERATION_MAPPING
- **Vehicle:** Nissan Micra 40 kWh Advance (MY 2026, DE/AT) — `nissan.micra.40-kwh.advance.fwd.bev`
- **What the owner is approving:** Owner approves only the generation field designation "gen1-2026" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> gen1-2026; scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Generation evidence:** source TERMINUS-B002-S100 — Nissan AT Micra price list; sha256 `22ce6c60b9b8fe96ef1946e8a245c35b522c8188c3dfc07357f0ce3a3de06962`; locator Seite 2 — VERSIONEN, ADVANCE 40 kWh 122 PS (90 kW) | Existing repository rows do not provide a Micra generation taxonomy value; only the generic genN-YYYY convention (e.g. Nissan Leaf gen3-2026) exists. Archived AT price list identifies the variant but states no generation designation.; taxonomy None at `ebf2c8d6816c3390d023ecf83f9a93df4bfc0183`; derivation: No exact Micra generation row in repository taxonomy. Proposal gen1-2026 follows only the generic genN-YYYY convention; conditional on owner accepting convention.
- **Consequences:** approval -> Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Generation proposal gen1-2026 is not supported by a primary source or exact repository taxonomy. Owner may still adopt the repository convention explicitly.
- **Depends on:** ID-RESOLVE-NISSAN-MICRA-40-KWH-ADVANCE-FWD-BEV
- **Digests:** original_row_digest `a298cc8c627077ab525c816bb0c16383777ac452124f55c35f5b6583fb00b42e`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### GEN-NISSAN-MICRA-52-KWH-EVOLVE-FWD-BEV — CONDITIONAL_DECISION — GENERATION_MAPPING
- **Vehicle:** Nissan Micra 52 kWh Evolve (MY 2026, DE/AT) — `nissan.micra.52-kwh.evolve.fwd.bev`
- **What the owner is approving:** Owner approves only the generation field designation "gen1-2026" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> gen1-2026; scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Generation evidence:** source TERMINUS-B002-S100 — Nissan AT Micra price list; sha256 `22ce6c60b9b8fe96ef1946e8a245c35b522c8188c3dfc07357f0ce3a3de06962`; locator Seite 2 — VERSIONEN, EVOLVE 52 kWh 150 PS (110 kW) | Existing repository rows do not provide a Micra generation taxonomy value; only the generic genN-YYYY convention (e.g. Nissan Leaf gen3-2026) exists. Archived AT price list identifies the variant but states no generation designation.; taxonomy None at `ebf2c8d6816c3390d023ecf83f9a93df4bfc0183`; derivation: No exact Micra generation row in repository taxonomy. Proposal gen1-2026 follows only the generic genN-YYYY convention; conditional on owner accepting convention.
- **Consequences:** approval -> Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Generation proposal gen1-2026 is not supported by a primary source or exact repository taxonomy. Owner may still adopt the repository convention explicitly.
- **Depends on:** ID-RESOLVE-NISSAN-MICRA-52-KWH-EVOLVE-FWD-BEV
- **Digests:** original_row_digest `76554855407942c511f6e1c0608c13de4484015076c5de8b7e70d2fb8b567d99`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### GEN-SUZUKI-E-VITARA-49-KWH-CLUB-FWD-BEV — CONDITIONAL_DECISION — GENERATION_MAPPING
- **Vehicle:** Suzuki e Vitara 49 kWh Club (MY 2026, DE/AT) — `suzuki.e-vitara.49-kwh.club.fwd.bev`
- **What the owner is approving:** Owner approves only the generation field designation "Vitara II Facelift (ab 07/2024) & e Vitara (ab 01/2026)" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> Vitara II Facelift (ab 07/2024) & e Vitara (ab 01/2026); scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** None; sha256 `None`; archive `None`; locator None
- **Consequences:** approval -> Generation field may be set to "Vitara II Facelift (ab 07/2024) & e Vitara (ab 01/2026)" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Identity is unresolved; proposal is conditional.
- **Digests:** original_row_digest `fe59ec3c4eeef823cc56d5e2229b80d7358bc50ff2ce09d506840f483d1fa8fe`; proposed_final_row_digest `db3dc4acd49f714f7e7da08f758325b16197afcc856c211503f6d96acaa6d9f4`.

#### GEN-SUZUKI-E-VITARA-61-KWH-COMFORT-PLUS-FWD-BEV — CONDITIONAL_DECISION — GENERATION_MAPPING
- **Vehicle:** Suzuki e Vitara 61 kWh Comfort+ (MY 2026, DE/AT) — `suzuki.e-vitara.61-kwh.comfort-plus.fwd.bev`
- **What the owner is approving:** Owner approves only the generation field designation "Vitara II Facelift (ab 07/2024) & e Vitara (ab 01/2026)" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> Vitara II Facelift (ab 07/2024) & e Vitara (ab 01/2026); scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** None; sha256 `None`; archive `None`; locator None
- **Consequences:** approval -> Generation field may be set to "Vitara II Facelift (ab 07/2024) & e Vitara (ab 01/2026)" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Identity is unresolved; proposal is conditional.
- **Digests:** original_row_digest `0e1bd944a28c18a7fbe59638d5affabdb7a1732c38efda5e5acf7637ebf3d3c6`; proposed_final_row_digest `c7309c748067c1ae18bdce33c3a08156d69dfedc34755ecdb1e07a14f34947e2`.

#### GEN-SUZUKI-E-VITARA-61-KWH-COMFORT-ALLGRIP-E-AWD-BEV — CONDITIONAL_DECISION — GENERATION_MAPPING
- **Vehicle:** Suzuki e Vitara 61 kWh Comfort ALLGRIP-e (MY 2026, DE/AT) — `suzuki.e-vitara.61-kwh.comfort-allgrip-e.awd.bev`
- **What the owner is approving:** Owner approves only the generation field designation "Vitara II Facelift (ab 07/2024) & e Vitara (ab 01/2026)" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> Vitara II Facelift (ab 07/2024) & e Vitara (ab 01/2026); scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** None; sha256 `None`; archive `None`; locator None
- **Consequences:** approval -> Generation field may be set to "Vitara II Facelift (ab 07/2024) & e Vitara (ab 01/2026)" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Identity is unresolved; proposal is conditional.
- **Digests:** original_row_digest `133e75bf0f0091c86af4702cccb7c5a7db2ddaaf91c5102eec9208ab5ca0adbe`; proposed_final_row_digest `43a243a7bd347611ac964a82794b14c76c328e85f7d3e842d53be3a1781a6a43`.

#### GEN-SMART-5-PRO-RWD-BEV — CONDITIONAL_DECISION — GENERATION_MAPPING
- **Vehicle:** smart #5 Pro (MY 2026, DE/AT) — `smart.5.pro.rwd.bev`
- **What the owner is approving:** Owner approves only the generation field designation "gen1-2026" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> gen1-2026; scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Generation evidence:** source ADAC autokatalog smart #5 Pro (page 339567); sha256 `efca39a1ad6291d78dbb9dd0b4df07e8ee55ec71d2080f8544ffa2dab019340f`; locator ADAC Technische Daten / Herstellerangabe — smart #5 Pro; full identity and price block | No smart row in the repository has a generation value. Archived ADAC/identity evidence identifies the exact variant but states no generation designation. Proposal gen1-2026 is convention-only.; taxonomy None at `ebf2c8d6816c3390d023ecf83f9a93df4bfc0183`; derivation: No smart generation values exist in repository taxonomy. Proposal gen1-2026 follows only the generic genN-YYYY convention; conditional on owner accepting convention.
- **Consequences:** approval -> Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Generation proposal gen1-2026 is not supported by a primary source or exact repository taxonomy. Owner may still adopt the repository convention explicitly.
- **Depends on:** ID-SMART-PRO-MAP
- **Digests:** original_row_digest `b10ba2c17279b639b8abfc92a52e17c7d0b9cb00aa144e1161063e76b29693b1`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### GEN-SMART-5-PRO-PLUS-RWD-BEV — CONDITIONAL_DECISION — GENERATION_MAPPING
- **Vehicle:** smart #5 Pro+ (MY 2026, DE/AT) — `smart.5.pro-plus.rwd.bev`
- **What the owner is approving:** Owner approves only the generation field designation "gen1-2026" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> gen1-2026; scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Generation evidence:** source ADAC autokatalog smart #5 Pro+ (page 339568); sha256 `791ba0b5a4648c63ca00442d131ac52ec7446f525c1ccc7371f580fafcf9237e`; locator ADAC Technische Daten / Herstellerangabe — smart #5 Pro+ | No smart row in the repository has a generation value. Archived ADAC/identity evidence identifies the exact variant but states no generation designation. Proposal gen1-2026 is convention-only.; taxonomy None at `ebf2c8d6816c3390d023ecf83f9a93df4bfc0183`; derivation: No smart generation values exist in repository taxonomy. Proposal gen1-2026 follows only the generic genN-YYYY convention; conditional on owner accepting convention.
- **Consequences:** approval -> Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Generation proposal gen1-2026 is not supported by a primary source or exact repository taxonomy. Owner may still adopt the repository convention explicitly.
- **Depends on:** ID-SMART-PROPLUS-DISTINCT
- **Digests:** original_row_digest `147561574c3d51b7a01a3de19abdddce27bfbd51f3c263bfc330e7156ae6b5df`; proposed_final_row_digest `ae1eba41917c12b536b2c42f24e5bb8e06357d4b932f610bf6254ad5b2388f36`.

#### GEN-SMART-5-PRO-PLUS-BLACK-COLLECTION-RWD-BEV — CONDITIONAL_DECISION — GENERATION_MAPPING
- **Vehicle:** smart #5 Pro+ Black Collection (MY 2026, DE/AT) — `smart.5.pro-plus-black-collection.rwd.bev`
- **What the owner is approving:** Owner approves only the generation field designation "gen1-2026" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> gen1-2026; scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Generation evidence:** source B002 identity resolution register evidence — smart.5.pro-plus-black-collection.rwd.bev; sha256 `f6db18c8e4e1a1dca47a34869bcb1e20ec096794ea45fd058512d56fe5b08918`; locator B002 identity_resolution_register.json — supporting evidence | No smart row in the repository has a generation value. Archived ADAC/identity evidence identifies the exact variant but states no generation designation. Proposal gen1-2026 is convention-only.; taxonomy None at `ebf2c8d6816c3390d023ecf83f9a93df4bfc0183`; derivation: No smart generation values exist in repository taxonomy. Proposal gen1-2026 follows only the generic genN-YYYY convention; conditional on owner accepting convention.
- **Consequences:** approval -> Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Generation proposal gen1-2026 is not supported by a primary source or exact repository taxonomy. Owner may still adopt the repository convention explicitly.
- **Depends on:** ID-RESOLVE-SMART-5-PRO-PLUS-BLACK-COLLECTION-RWD-BEV
- **Digests:** original_row_digest `da7365da9b5f873953ed0acfc80c7297a0a3b182db24bfe36ddec407e1e5ce9a`; proposed_final_row_digest `f0814625a59d61bfa814624042a014c4bdf8c84d5832e33c2bfd6ab97a2a04d5`.

#### GEN-SMART-5-PREMIUM-RWD-BEV — CONDITIONAL_DECISION — GENERATION_MAPPING
- **Vehicle:** smart #5 Premium (MY 2026, DE/AT) — `smart.5.premium.rwd.bev`
- **What the owner is approving:** Owner approves only the generation field designation "gen1-2026" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> gen1-2026; scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Generation evidence:** source ADAC autokatalog smart #5 Premium (page 339569); sha256 `d4d1f2a6352b4381103a735ad0d71d43095f6d075309ba74ce0d649ee7c9dffc`; locator ADAC Technische Daten / Herstellerangabe — smart #5 Premium | No smart row in the repository has a generation value. Archived ADAC/identity evidence identifies the exact variant but states no generation designation. Proposal gen1-2026 is convention-only.; taxonomy None at `ebf2c8d6816c3390d023ecf83f9a93df4bfc0183`; derivation: No smart generation values exist in repository taxonomy. Proposal gen1-2026 follows only the generic genN-YYYY convention; conditional on owner accepting convention.
- **Consequences:** approval -> Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Generation proposal gen1-2026 is not supported by a primary source or exact repository taxonomy. Owner may still adopt the repository convention explicitly.
- **Depends on:** ID-SMART-PREMIUM-MAP
- **Digests:** original_row_digest `bd89116ac8bd019777caaf0b3dda421a87bfdc9ad04f183f10881eb3dbecd8d6`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### GEN-SMART-5-PREMIUM-AWD-AWD-BEV — CONDITIONAL_DECISION — GENERATION_MAPPING
- **Vehicle:** smart #5 Premium AWD (MY 2026, DE/AT) — `smart.5.premium-awd.awd.bev`
- **What the owner is approving:** Owner approves only the generation field designation "gen1-2026" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> gen1-2026; scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Generation evidence:** source B002 identity resolution register evidence — smart.5.premium-awd.awd.bev; sha256 `74e03a62ee44eec03066b5dd360df43cf08cda7c74de7e4bd030d161f455015b`; locator B002 identity_resolution_register.json — supporting evidence | No smart row in the repository has a generation value. Archived ADAC/identity evidence identifies the exact variant but states no generation designation. Proposal gen1-2026 is convention-only.; taxonomy None at `ebf2c8d6816c3390d023ecf83f9a93df4bfc0183`; derivation: No smart generation values exist in repository taxonomy. Proposal gen1-2026 follows only the generic genN-YYYY convention; conditional on owner accepting convention.
- **Consequences:** approval -> Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Generation proposal gen1-2026 is not supported by a primary source or exact repository taxonomy. Owner may still adopt the repository convention explicitly.
- **Depends on:** ID-RESOLVE-SMART-5-PREMIUM-AWD-AWD-BEV
- **Digests:** original_row_digest `40e972ca6e69e111577e23e74a7db0459868c719108285974803be7b398b7803`; proposed_final_row_digest `6d15707f78c9b934e8825797fa1a8d36be963a96d37d2486394e5e950ec2d3e9`.

#### GEN-SMART-5-BRABUS-AWD-BEV — CONDITIONAL_DECISION — GENERATION_MAPPING
- **Vehicle:** smart #5 Brabus AWD (MY 2026, DE/AT) — `smart.5.brabus.awd.bev`
- **What the owner is approving:** Owner approves only the generation field designation "gen1-2026" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> gen1-2026; scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Generation evidence:** source ADAC autokatalog smart #5 BRABUS (page 339897); sha256 `4d2ad3db1c71036221511dece12dfc050fb77bc83e7f7572600505489c06459d`; locator ADAC Technische Daten / Herstellerangabe — smart #5 BRABUS | No smart row in the repository has a generation value. Archived ADAC/identity evidence identifies the exact variant but states no generation designation. Proposal gen1-2026 is convention-only.; taxonomy None at `ebf2c8d6816c3390d023ecf83f9a93df4bfc0183`; derivation: No smart generation values exist in repository taxonomy. Proposal gen1-2026 follows only the generic genN-YYYY convention; conditional on owner accepting convention.
- **Consequences:** approval -> Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Generation proposal gen1-2026 is not supported by a primary source or exact repository taxonomy. Owner may still adopt the repository convention explicitly.
- **Depends on:** ID-SMART-BRABUS-MAP
- **Digests:** original_row_digest `76f3b682433f68f97ae749f2745a7c6503b60ecf8bd1ca124d2857f2e4cbb83c`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### GEN-MAZDA-6E-258-TAKUMI-RWD-BEV — CONDITIONAL_DECISION — GENERATION_MAPPING
- **Vehicle:** Mazda 6e 258 Takumi (MY 2026, DE/AT) — `mazda.6e.258-takumi.rwd.bev`
- **What the owner is approving:** Owner approves only the generation field designation "gen1-2026" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> gen1-2026; scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S047 — generation proposal evidence; sha256 `b7b5388be7f783788d924d57c3e11a63f61142f933a914eaaacff4b16fd9190e`; archive `b005_supplemental/047.bin`; locator B005 generation_mapping_proposals.json — source evidence for proposed generation
- **Consequences:** approval -> Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Identity is unresolved; proposal is conditional.
- **Digests:** original_row_digest `39b0123e9db497f57e32b7dc498a58d9cefce8b7cba3b4babc9940dfb124d5f9`; proposed_final_row_digest `8ee78a65962ccbcdf832cf36dc37c071835d1c579c6efb649afc1128c6b6bddc`.

#### GEN-MAZDA-6E-245-LONG-RANGE-TAKUMI-PLUS-RWD-BEV — CONDITIONAL_DECISION — GENERATION_MAPPING
- **Vehicle:** Mazda 6e 245 Long Range Takumi Plus (MY 2026, DE/AT) — `mazda.6e.245-long-range-takumi-plus.rwd.bev`
- **What the owner is approving:** Owner approves only the generation field designation "gen1-2026" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> gen1-2026; scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S047 — generation proposal evidence; sha256 `b7b5388be7f783788d924d57c3e11a63f61142f933a914eaaacff4b16fd9190e`; archive `b005_supplemental/047.bin`; locator B005 generation_mapping_proposals.json — source evidence for proposed generation
- **Consequences:** approval -> Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Identity is unresolved; proposal is conditional.
- **Digests:** original_row_digest `ed40945d4c9324b6ebdaa11dba6d6718b6df0de74c97f962797f872e49892ae4`; proposed_final_row_digest `82f407423be1fb1eb11599ed97f2fde12df03cda2684d88ade80ada708a2cf03`.

#### GEN-MAZDA-6E-258-HOMURA-PLUS-RWD-BEV — CONDITIONAL_DECISION — GENERATION_MAPPING
- **Vehicle:** Mazda 6e 258 Homura Plus (MY 2026, DE/AT) — `mazda.6e.258-homura-plus.rwd.bev`
- **What the owner is approving:** Owner approves only the generation field designation "gen1-2026" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> gen1-2026; scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S047 — generation proposal evidence; sha256 `b7b5388be7f783788d924d57c3e11a63f61142f933a914eaaacff4b16fd9190e`; archive `b005_supplemental/047.bin`; locator B005 generation_mapping_proposals.json — source evidence for proposed generation
- **Consequences:** approval -> Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Identity is unresolved; proposal is conditional.
- **Digests:** original_row_digest `e1b02284916d44849ba26254d9cd2506da55dcae26ebd65b203e949b23f1ac27`; proposed_final_row_digest `352bc4c84b83fb8a6588f2b83c2c52c1e5b920b43be648bdba5407df2a59a0ce`.

#### GEN-TOYOTA-URBAN-CRUISER-61-KWH-TEAMPLAYER-FWD-BEV — CONDITIONAL_DECISION — GENERATION_MAPPING
- **Vehicle:** Toyota Urban Cruiser 61 kWh Teamplayer (MY 2026, DE/AT) — `toyota.urban-cruiser.61-kwh.teamplayer.fwd.bev`
- **What the owner is approving:** Owner approves only the generation field designation "gen1-2026" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> gen1-2026; scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Generation evidence:** source TERMINUS-B002-S039 — Toyota AT Urban Cruiser price list; sha256 `7b9cf8fbc81a68b58c3478eb0c393e80b8d29243f4b4b42b43dccd4f36ba92e9`; locator Seite 2 — URBAN CRUISER TEAMPLAYER 61 FWD 128/174; Listenpreis Brutto in € | No exact Urban Cruiser generation taxonomy row exists in the repository. Archived AT price list identifies the variant but states no generation designation. gen1-2026 is convention-only.; taxonomy None at `ebf2c8d6816c3390d023ecf83f9a93df4bfc0183`; derivation: No exact Urban Cruiser generation row in repository taxonomy. gen1-2026 is convention-only; conditional on owner accepting convention.
- **Consequences:** approval -> Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Generation proposal gen1-2026 is not supported by a primary source or exact repository taxonomy. Owner may still adopt the repository convention explicitly.
- **Depends on:** ID-RESOLVE-TOYOTA-URBAN-CRUISER-61-KWH-TEAMPLAYER-FWD-BEV
- **Digests:** original_row_digest `585a8f051d51b5338a87b3772efdfef68ec81388a544da027acd0f77a7bf5ecf`; proposed_final_row_digest null (CONTAINS_NON_APPLICABLE_OR_RESOLVED_DECISION).

#### GEN-HYUNDAI-INSTER-42-KWH-TREND-FWD-BEV — READY_FOR_OWNER_DECISION — GENERATION_MAPPING
- **Vehicle:** Hyundai Inster 42 kWh Trend (MY 2026, DE/AT) — `hyundai.inster.42-kwh.trend.fwd.bev`
- **What the owner is approving:** Owner approves only the generation field designation "gen1-2026" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> gen1-2026; scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S017 — generation proposal evidence; sha256 `2141b441a7014fdf1b953f907d5de2a9c5768b950dd3c33523c5ae9e1313c7b8`; archive `b005_supplemental/017.bin`; locator B005 generation_mapping_proposals.json — source evidence for proposed generation
- **Consequences:** approval -> Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Generation numeral/label is a taxonomy proposal; not proven by a primary registration document in this pass.
- **Depends on:** ID-RESOLVE-HYUNDAI-INSTER-42-KWH-TREND-FWD-BEV
- **Digests:** original_row_digest `8c8f41701951f6ee79da83693feb0d370a97d9c1e63816651be2e8dcb7c80572`; proposed_final_row_digest null (CONTAINS_NON_APPLICABLE_OR_RESOLVED_DECISION).

#### GEN-HYUNDAI-INSTER-49-KWH-TREND-FWD-BEV — READY_FOR_OWNER_DECISION — GENERATION_MAPPING
- **Vehicle:** Hyundai Inster 49 kWh Trend (MY 2026, DE/AT) — `hyundai.inster.49-kwh.trend.fwd.bev`
- **What the owner is approving:** Owner approves only the generation field designation "gen1-2026" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> gen1-2026; scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S017 — generation proposal evidence; sha256 `2141b441a7014fdf1b953f907d5de2a9c5768b950dd3c33523c5ae9e1313c7b8`; archive `b005_supplemental/017.bin`; locator B005 generation_mapping_proposals.json — source evidence for proposed generation
- **Consequences:** approval -> Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Generation numeral/label is a taxonomy proposal; not proven by a primary registration document in this pass.
- **Depends on:** ID-RESOLVE-HYUNDAI-INSTER-49-KWH-TREND-FWD-BEV
- **Digests:** original_row_digest `1ea32c880e407bd6fef8a7850d33b0864e87075d879d9af74771f14488e8aa91`; proposed_final_row_digest null (CONTAINS_NON_APPLICABLE_OR_RESOLVED_DECISION).

#### GEN-HYUNDAI-INSTER-49-KWH-CROSS-FWD-BEV — READY_FOR_OWNER_DECISION — GENERATION_MAPPING
- **Vehicle:** Hyundai Inster 49 kWh Cross (MY 2026, DE/AT) — `hyundai.inster.49-kwh.cross.fwd.bev`
- **What the owner is approving:** Owner approves only the generation field designation "gen1-2026" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> gen1-2026; scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S017 — generation proposal evidence; sha256 `2141b441a7014fdf1b953f907d5de2a9c5768b950dd3c33523c5ae9e1313c7b8`; archive `b005_supplemental/017.bin`; locator B005 generation_mapping_proposals.json — source evidence for proposed generation
- **Consequences:** approval -> Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Generation numeral/label is a taxonomy proposal; not proven by a primary registration document in this pass.
- **Depends on:** ID-RESOLVE-HYUNDAI-INSTER-49-KWH-CROSS-FWD-BEV
- **Digests:** original_row_digest `716e55b2b52e01ffebf71da8782d2b9e3d05abbbe9e2ffe75702750d0752b3e6`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### GEN-HYUNDAI-INSTER-49-KWH-LOUNGE-FWD-BEV — READY_FOR_OWNER_DECISION — GENERATION_MAPPING
- **Vehicle:** Hyundai Inster 49 kWh Lounge (MY 2026, DE/AT) — `hyundai.inster.49-kwh.lounge.fwd.bev`
- **What the owner is approving:** Owner approves only the generation field designation "gen1-2026" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> gen1-2026; scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S017 — generation proposal evidence; sha256 `2141b441a7014fdf1b953f907d5de2a9c5768b950dd3c33523c5ae9e1313c7b8`; archive `b005_supplemental/017.bin`; locator B005 generation_mapping_proposals.json — source evidence for proposed generation
- **Consequences:** approval -> Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Generation numeral/label is a taxonomy proposal; not proven by a primary registration document in this pass.
- **Depends on:** ID-RESOLVE-HYUNDAI-INSTER-49-KWH-LOUNGE-FWD-BEV
- **Digests:** original_row_digest `0a84cfe847ac78e27b5e8d793c6d07df9bb038c4db7e47054d3f990ba4f329a1`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### GEN-HYUNDAI-INSTER-49-KWH-PRIME-FWD-BEV — READY_FOR_OWNER_DECISION — GENERATION_MAPPING
- **Vehicle:** Hyundai Inster 49 kWh Prime (MY 2026, DE/AT) — `hyundai.inster.49-kwh.prime.fwd.bev`
- **What the owner is approving:** Owner approves only the generation field designation "gen1-2026" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> gen1-2026; scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S017 — generation proposal evidence; sha256 `2141b441a7014fdf1b953f907d5de2a9c5768b950dd3c33523c5ae9e1313c7b8`; archive `b005_supplemental/017.bin`; locator B005 generation_mapping_proposals.json — source evidence for proposed generation
- **Consequences:** approval -> Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Generation numeral/label is a taxonomy proposal; not proven by a primary registration document in this pass.
- **Depends on:** ID-RESOLVE-HYUNDAI-INSTER-49-KWH-PRIME-FWD-BEV
- **Digests:** original_row_digest `f1673c34d9b8df4d073f44a1beb3323a0721ae757019a27620a562ee24dfbd44`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### GEN-OPEL-FRONTERA-ELECTRIC-GS-FWD-BEV — CONDITIONAL_DECISION — GENERATION_MAPPING
- **Vehicle:** Opel Frontera Electric GS (MY 2026, DE/AT) — `opel.frontera-electric.gs.fwd.bev`
- **What the owner is approving:** Owner approves only the generation field designation "gen1-2026" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> gen1-2026; scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** None; sha256 `None`; archive `None`; locator None
- **Consequences:** approval -> Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Identity is unresolved; proposal is conditional.
- **Digests:** original_row_digest `9080c20d840896777a64b0538fc751eebe0155b9fb38d70caccd17be6c42bd23`; proposed_final_row_digest null (CONTAINS_NON_APPLICABLE_OR_RESOLVED_DECISION).

#### GEN-BMW-IX3-50-M-SPORTPAKET-XDRIVE-AWD-BEV — CONDITIONAL_DECISION — GENERATION_MAPPING
- **Vehicle:** BMW iX3 50 M Sportpaket xDrive (MY 2026, DE/AT) — `bmw.ix3.50-m-sportpaket.xdrive.awd.bev`
- **What the owner is approving:** Owner approves only the generation field designation "gen1-2026" for this exact variant as described in proposed_changes. Owner does not approve production admission.
- **Change:** `generation`: None -> gen1-2026; scope `GENERATION_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** None; sha256 `None`; archive `None`; locator None
- **Consequences:** approval -> Generation field may be set to "gen1-2026" in a later approved change; admission still needs all other fields. Rejection -> Generation stays null and row remains held; no museum of the proposal occurs automatically. Risk: Identity is unresolved; proposal is conditional.
- **Digests:** original_row_digest `5fbea0787e4c1ac21a943a2e112ecda71a9d84bd5676fb7f8e69c8f4a277357b`; proposed_final_row_digest `143655cf34d5ddf309a9efa070f0373efdd8316b45c4bf11bfe3fe151e2c3a52`.

### G — Austrian prices (15)

#### PRICE-AT-VW-37-LIFE-29990 — READY_FOR_OWNER_DECISION — PRICE_CLASSIFICATION
- **Vehicle:** Volkswagen ID. Polo 37 kWh Life (MY 2026, AT) — `volkswagen.id-polo.37-kwh.life.fwd.bev`; existing canonical `volkswagen.id-polo.37-kwh.life.fwd.bev`
- **What the owner is approving:** Owner approves only the stated price classification or rejection described in proposed_changes; owner does not approve the amount as a current price or for production price admission.
- **Change:** `market_observations.AT.price_value`: None -> 29990 EUR; scope `PRICE_CLASSIFICATION_ONLY_NOT_CURRENT_PRICE_ACCEPTANCE_OR_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B002-S009 — Volkswagen AT ID. Polo price list — 37 kWh Life 99 kW; sha256 `04c01e17dc5319c05b3a74f55f0396368689e6672247300137ddc5fd617bcaaf`; archive `b005_original/009.bin`; locator Preisliste — ID. Polo Life 99 kW - 37 kWh
- **Consequences:** approval -> Official AT price is accepted at research level; effective date remains null and admission stays blocked until a date policy/evidence is supplied. Rejection -> Variant keeps no accepted AT price. Risk: Source page has no effective date; no documented date may silently become approved.
- **Depends on:** ID-RESOLVE-VOLKSWAGEN-ID-POLO-37-KWH-LIFE-FWD-BEV
- **Digests:** original_row_digest `4659019345c643abf63da699b6cf9034faf91a0a2bf9132aac6debb673f78bfd`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### PRICE-AT-VW-52-LIFE-33790 — READY_FOR_OWNER_DECISION — PRICE_CLASSIFICATION
- **Vehicle:** Volkswagen ID. Polo 52 kWh Life (MY 2026, AT) — `volkswagen.id-polo.52-kwh.life.fwd.bev`; existing canonical `volkswagen.id-polo.52-kwh.life.fwd.bev`
- **What the owner is approving:** Owner approves only the stated price classification or rejection described in proposed_changes; owner does not approve the amount as a current price or for production price admission.
- **Change:** `market_observations.AT.price_value`: None -> 33790 EUR; scope `PRICE_CLASSIFICATION_ONLY_NOT_CURRENT_PRICE_ACCEPTANCE_OR_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B002-S009 — Volkswagen AT ID. Polo price list — 52 kWh Life 155 kW; sha256 `04c01e17dc5319c05b3a74f55f0396368689e6672247300137ddc5fd617bcaaf`; archive `b005_original/009.bin`; locator Preisliste — ID. Polo Life 155 kW - 52 kWh
- **Consequences:** approval -> Official AT price is accepted at research level; effective date remains null and admission stays blocked until a date policy/evidence is supplied. Rejection -> Variant keeps no accepted AT price. Risk: Source page has no effective date; no documented date may silently become approved.
- **Depends on:** ID-RESOLVE-VOLKSWAGEN-ID-POLO-52-KWH-LIFE-FWD-BEV
- **Digests:** original_row_digest `f3ec22f36f979c5babdbe88e2a61913502acc063e279588cda2c5404042c15b3`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### PRICE-AT-VW-52-STYLE-37490 — READY_FOR_OWNER_DECISION — PRICE_CLASSIFICATION
- **Vehicle:** Volkswagen ID. Polo 52 kWh Style (MY 2026, AT) — `volkswagen.id-polo.52-kwh.style.fwd.bev`; existing canonical `volkswagen.id-polo.52-kwh.style.fwd.bev`
- **What the owner is approving:** Owner approves only the stated price classification or rejection described in proposed_changes; owner does not approve the amount as a current price or for production price admission.
- **Change:** `market_observations.AT.price_value`: None -> 37490 EUR; scope `PRICE_CLASSIFICATION_ONLY_NOT_CURRENT_PRICE_ACCEPTANCE_OR_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B002-S009 — Volkswagen AT ID. Polo price list — 52 kWh Style 155 kW; sha256 `04c01e17dc5319c05b3a74f55f0396368689e6672247300137ddc5fd617bcaaf`; archive `b005_original/009.bin`; locator Preisliste — ID. Polo Style 155 kW - 52 kWh
- **Consequences:** approval -> Official AT price is accepted at research level; effective date remains null and admission stays blocked until a date policy/evidence is supplied. Rejection -> Variant keeps no accepted AT price. Risk: Source page has no effective date; no documented date may silently become approved.
- **Depends on:** ID-RESOLVE-VOLKSWAGEN-ID-POLO-52-KWH-STYLE-FWD-BEV
- **Digests:** original_row_digest `23bd31e105d368432f42003a9587b7787027eddcf4152c40e30174b0a1f3db21`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### PRICE-AT-RENAULT-ICONIC-38590 — READY_FOR_OWNER_DECISION — PRICE_ACCEPTANCE
- **Vehicle:** Renault R4 E-Tech 52 kWh Iconic plein sud (MY 2026, AT) — `renault.r4-e-tech.52-kwh.iconic-plein-sud.bev`; existing canonical `renault.r4-e-tech.52-kwh.iconic-plein-sud.bev`
- **What the owner is approving:** Owner approves only the acceptance of the cited AT price amount at owner-review level for the exact variant as described in proposed_changes. Owner does not approve production admission; full row readiness (identity, generation, AT own weight, effective date contract, register review) remains required.
- **Change:** `market_observations.AT.price_value`: 38360 -> 38590 EUR; scope `AT_PRICE_ACCEPTANCE_AT_OWNER_REVIEW_LEVEL_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B002-S051 — Renault AT R4 E-Tech price list; sha256 `8afb0ed6b9c58f84f57886488c8c7e05763b5cc41a36765a78eec4f9697f2d1a`; archive `b005_original/051.bin`; locator Seite 2 — Preise, Iconic „plein sud®“ 150 PS comfort range; Bruttopreis
- **Consequences:** approval -> Official AT price becomes EUR 38,590 with day-dated list evidence. Rejection -> Wrong recovery candidate 38,360 remains. Risk: Price list includes EUR 350 net delivery fee note; VAT treatment documented.
- **Depends on:** ID-RESOLVE-RENAULT-R4-E-TECH-52-KWH-ICONIC-PLEIN-SUD-BEV
- **Digests:** original_row_digest `9709060ffa26925aaf65577d8dc19498027d32908f254e78a72801df89fc037e`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### PRICE-AT-NISSAN-ENGAGE-27990 — READY_FOR_OWNER_DECISION — PRICE_ACCEPTANCE
- **Vehicle:** Nissan Micra 40 kWh Engage (MY 2026, AT) — `nissan.micra.40-kwh.engage.fwd.bev`; existing canonical `nissan.micra.40-kwh.engage.fwd.bev`
- **What the owner is approving:** Owner approves only the acceptance of the cited AT price amount at owner-review level for the exact variant as described in proposed_changes. Owner does not approve production admission; full row readiness (identity, generation, AT own weight, effective date contract, register review) remains required.
- **Change:** `market_observations.AT.price_value`: None -> 27990 EUR; scope `AT_PRICE_ACCEPTANCE_AT_OWNER_REVIEW_LEVEL_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B002-S100 — Nissan AT Micra price list; sha256 `22ce6c60b9b8fe96ef1946e8a245c35b522c8188c3dfc07357f0ce3a3de06962`; archive `b005_original/100.bin`; locator Seite 2 — VERSIONEN, ENGAGE 40 kWh 122 PS (90 kW)
- **Consequences:** approval -> Official AT price with day-precision validity is accepted at research level; row still needs other admission fields. Rejection -> No accepted AT price for the variant. Risk: Identity row still held in research; 52 kWh Advance EUR 33,390 explicitly excluded.
- **Depends on:** ID-RESOLVE-NISSAN-MICRA-40-KWH-ENGAGE-FWD-BEV
- **Digests:** original_row_digest `e2f2029166eb074cc56e2e7879ce81bbe1141f296d07ed84f9ee2df93a115df0`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### PRICE-AT-NISSAN-ADVANCE-30590 — READY_FOR_OWNER_DECISION — PRICE_ACCEPTANCE
- **Vehicle:** Nissan Micra 40 kWh Advance (MY 2026, AT) — `nissan.micra.40-kwh.advance.fwd.bev`; existing canonical `nissan.micra.40-kwh.advance.fwd.bev`
- **What the owner is approving:** Owner approves only the acceptance of the cited AT price amount at owner-review level for the exact variant as described in proposed_changes. Owner does not approve production admission; full row readiness (identity, generation, AT own weight, effective date contract, register review) remains required.
- **Change:** `market_observations.AT.price_value`: None -> 30590 EUR; scope `AT_PRICE_ACCEPTANCE_AT_OWNER_REVIEW_LEVEL_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B002-S100 — Nissan AT Micra price list; sha256 `22ce6c60b9b8fe96ef1946e8a245c35b522c8188c3dfc07357f0ce3a3de06962`; archive `b005_original/100.bin`; locator Seite 2 — VERSIONEN, ADVANCE 40 kWh 122 PS (90 kW)
- **Consequences:** approval -> Official AT price with day-precision validity is accepted at research level; row still needs other admission fields. Rejection -> No accepted AT price for the variant. Risk: Identity row still held in research; 52 kWh Advance EUR 33,390 explicitly excluded.
- **Depends on:** ID-RESOLVE-NISSAN-MICRA-40-KWH-ADVANCE-FWD-BEV
- **Digests:** original_row_digest `a298cc8c627077ab525c816bb0c16383777ac452124f55c35f5b6583fb00b42e`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### PRICE-AT-NISSAN-EVOLVE-34990 — READY_FOR_OWNER_DECISION — PRICE_ACCEPTANCE
- **Vehicle:** Nissan Micra 52 kWh Evolve (MY 2026, AT) — `nissan.micra.52-kwh.evolve.fwd.bev`; existing canonical `nissan.micra.52-kwh.evolve.fwd.bev`
- **What the owner is approving:** Owner approves only the acceptance of the cited AT price amount at owner-review level for the exact variant as described in proposed_changes. Owner does not approve production admission; full row readiness (identity, generation, AT own weight, effective date contract, register review) remains required.
- **Change:** `market_observations.AT.price_value`: None -> 34990 EUR; scope `AT_PRICE_ACCEPTANCE_AT_OWNER_REVIEW_LEVEL_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B002-S100 — Nissan AT Micra price list; sha256 `22ce6c60b9b8fe96ef1946e8a245c35b522c8188c3dfc07357f0ce3a3de06962`; archive `b005_original/100.bin`; locator Seite 2 — VERSIONEN, EVOLVE 52 kWh 150 PS (110 kW)
- **Consequences:** approval -> Official AT price with day-precision validity is accepted at research level; row still needs other admission fields. Rejection -> No accepted AT price for the variant. Risk: Identity row still held in research; 52 kWh Advance EUR 33,390 explicitly excluded.
- **Depends on:** ID-RESOLVE-NISSAN-MICRA-52-KWH-EVOLVE-FWD-BEV
- **Digests:** original_row_digest `76554855407942c511f6e1c0608c13de4484015076c5de8b7e70d2fb8b567d99`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### PRICE-AT-TOYOTA-38990 — ALREADY_RESOLVED — PRICE_CLASSIFICATION
- **Vehicle:** Toyota Urban Cruiser 61 kWh Teamplayer (MY 2026, AT) — `toyota.urban-cruiser.61-kwh.teamplayer.fwd.bev`; existing canonical `toyota.urban-cruiser.61-kwh.teamplayer.fwd.bev`
- **What the owner is approving:** Owner approves only the stated price classification or rejection described in proposed_changes; owner does not approve the amount as a current price or for production price admission.
- **Change:** `market_observations.AT.price_value`: None -> 38990 EUR; scope `PRICE_CLASSIFICATION_ONLY_NOT_CURRENT_PRICE_ACCEPTANCE_OR_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B002-S039 — Toyota AT Urban Cruiser price list; sha256 `7b9cf8fbc81a68b58c3478eb0c393e80b8d29243f4b4b42b43dccd4f36ba92e9`; archive `b005_original/039.bin`; locator Seite 2 — URBAN CRUISER TEAMPLAYER 61 FWD 128/174; Listenpreis Brutto in €
- **Consequences:** approval -> Deduplicated observation stays single; month-only precision is explicit. Rejection -> Duplicate counting or undocumented date remains. Risk: Month precision only (Stand Juli 2026); cannot become a day-dated approved offer silently.
- **Depends on:** ID-RESOLVE-TOYOTA-URBAN-CRUISER-61-KWH-TEAMPLAYER-FWD-BEV
- **Digests:** original_row_digest `585a8f051d51b5338a87b3772efdfef68ec81388a544da027acd0f77a7bf5ecf`; proposed_final_row_digest null (CONTAINS_NON_APPLICABLE_OR_RESOLVED_DECISION).

#### PRICE-AT-ZEEKR-LR-57990 — READY_FOR_OWNER_DECISION — PRICE_ACCEPTANCE
- **Vehicle:** Zeekr 7X Long Range (MY 2026, AT) — `zeekr.7x.long-range.rwd.bev`; existing canonical `zeekr.7x.long-range.rwd.bev`
- **What the owner is approving:** Owner approves only the acceptance of the cited AT price amount at owner-review level for the exact variant as described in proposed_changes. Owner does not approve production admission; full row readiness (identity, generation, AT own weight, effective date contract, register review) remains required.
- **Change:** `market_observations.AT.price_value`: None -> 57990 EUR; scope `AT_PRICE_ACCEPTANCE_AT_OWNER_REVIEW_LEVEL_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S025 — Zeekr Austria 7X price list PDF; sha256 `acdeaca1e63a80dba2f16b9047d25c0dfa958661f53ee6f5b28d3a103624100d`; archive `b005_supplemental/025.bin`; locator Preisliste Zeekr 7X, Stand 30.11.2026 / Dezember 2026 — trim Long Range; gross incl. 20% USt.
- **Consequences:** approval -> Official AT price with documented Stand date is accepted at research level; row still needs AT own weight and generation approval. Rejection -> No accepted AT price for the trim. Risk: Stand date may be a publication date, not a legal price validity start; owner should confirm interpretation.
- **Depends on:** ID-RESOLVE-ZEEKR-7X-LONG-RANGE-RWD-BEV
- **Digests:** original_row_digest `314922bf252ddca3802873c293af73b8266a26fd23975542e5236c9a51477fce`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### PRICE-AT-ZEEKR-CORE-54990 — READY_FOR_OWNER_DECISION — PRICE_ACCEPTANCE
- **Vehicle:** Zeekr 7X Core (MY 2026, AT) — `zeekr.7x.core.rwd.bev`; existing canonical `zeekr.7x.core.rwd.bev`
- **What the owner is approving:** Owner approves only the acceptance of the cited AT price amount at owner-review level for the exact variant as described in proposed_changes. Owner does not approve production admission; full row readiness (identity, generation, AT own weight, effective date contract, register review) remains required.
- **Change:** `market_observations.AT.price_value`: None -> 54990 EUR; scope `AT_PRICE_ACCEPTANCE_AT_OWNER_REVIEW_LEVEL_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S025 — Zeekr Austria 7X price list PDF; sha256 `acdeaca1e63a80dba2f16b9047d25c0dfa958661f53ee6f5b28d3a103624100d`; archive `b005_supplemental/025.bin`; locator Preisliste Zeekr 7X, Stand 30.11.2026 / Dezember 2026 — trim Core; gross incl. 20% USt.
- **Consequences:** approval -> Official AT price with documented Stand date is accepted at research level; row still needs AT own weight and generation approval. Rejection -> No accepted AT price for the trim. Risk: Stand date may be a publication date, not a legal price validity start; owner should confirm interpretation.
- **Depends on:** ID-RESOLVE-ZEEKR-7X-CORE-RWD-BEV
- **Digests:** original_row_digest `1e1b52e29db97444d7086c73dd9ffda5a9f1137a1f2733701f2e0c9f550b4aca`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### PRICE-AT-ZEEKR-PRIVILEGE-64990 — READY_FOR_OWNER_DECISION — PRICE_ACCEPTANCE
- **Vehicle:** Zeekr 7X Privilege AWD (MY 2026, AT) — `zeekr.7x.privilege.awd.bev`; existing canonical `zeekr.7x.privilege.awd.bev`
- **What the owner is approving:** Owner approves only the acceptance of the cited AT price amount at owner-review level for the exact variant as described in proposed_changes. Owner does not approve production admission; full row readiness (identity, generation, AT own weight, effective date contract, register review) remains required.
- **Change:** `market_observations.AT.price_value`: None -> 64990 EUR; scope `AT_PRICE_ACCEPTANCE_AT_OWNER_REVIEW_LEVEL_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S025 — Zeekr Austria 7X price list PDF; sha256 `acdeaca1e63a80dba2f16b9047d25c0dfa958661f53ee6f5b28d3a103624100d`; archive `b005_supplemental/025.bin`; locator Preisliste Zeekr 7X, Stand 30.11.2026 / Dezember 2026 — trim Privilege AWD; gross incl. 20% USt.
- **Consequences:** approval -> Official AT price with documented Stand date is accepted at research level; row still needs AT own weight and generation approval. Rejection -> No accepted AT price for the trim. Risk: Stand date may be a publication date, not a legal price validity start; owner should confirm interpretation.
- **Depends on:** ID-RESOLVE-ZEEKR-7X-PRIVILEGE-AWD-BEV
- **Digests:** original_row_digest `dd2f4bcfdaf7e92d208144c33c33df49d53b9952666d5e385e4db492463a2126`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### PRICE-AT-HYUNDAI-CROSS-33590 — READY_FOR_OWNER_DECISION — PRICE_CLASSIFICATION
- **Vehicle:** Hyundai Inster 49 kWh Cross (MY 2026, AT) — `hyundai.inster.49-kwh.cross.fwd.bev`; existing canonical `hyundai.inster.49-kwh.cross.fwd.bev`
- **What the owner is approving:** Owner approves only the stated price classification or rejection described in proposed_changes; owner does not approve the amount as a current price or for production price admission.
- **Change:** `market_observations.AT.price_value`: 33990 -> 33590 EUR; scope `PRICE_CLASSIFICATION_ONLY_NOT_CURRENT_PRICE_ACCEPTANCE_OR_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S017 — Hyundai Austria Inster Preisliste Juli 2026; sha256 `2141b441a7014fdf1b953f907d5de2a9c5768b950dd3c33523c5ae9e1313c7b8`; archive `b005_supplemental/017.bin`; locator Preisliste Juli 2026 — CROSS LINE 49 kWh 84,5/115 kW; gross incl. NoVA, MwSt and transport
- **Consequences:** approval -> Official AT price EUR 33,590 replaces dealer research-only 33,990; month precision is explicit. Rejection -> Dealer-domain 33,990 remains the only price candidate for Cross. Risk: Effective date month only; dealer 33,990 from January 2026 was already research-only.
- **Depends on:** ID-RESOLVE-HYUNDAI-INSTER-49-KWH-CROSS-FWD-BEV
- **Digests:** original_row_digest `716e55b2b52e01ffebf71da8782d2b9e3d05abbbe9e2ffe75702750d0752b3e6`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### PRICE-AT-HYUNDAI-TREND42-29390 — RESEARCH_ONLY — PRICE_CLASSIFICATION
- **Vehicle:** Hyundai Inster 42 kWh Trend (MY 2026, AT) — `hyundai.inster.42-kwh.trend.fwd.bev`; existing canonical `hyundai.inster.42-kwh.trend.fwd.bev`
- **What the owner is approving:** Owner approves only the stated price classification or rejection described in proposed_changes; owner does not approve the amount as a current price or for production price admission.
- **Change:** `market_observations.AT.price_value`: None -> 29390 EUR; scope `PRICE_CLASSIFICATION_ONLY_NOT_CURRENT_PRICE_ACCEPTANCE_OR_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** B002 AT price register — dealer lietz.hyundai.at Inster Preisblatt Jänner 2026; sha256 `fb8f73eb7e2b98ccd48157fb60785abd5c8fdeb17bf87b8380e5c61000508b0a`; archive `b005_original/041.bin`; locator Seite 1 — Preisliste Jänner 2026, TREND LINE 42 kWh 115 PS (85 kW)
- **Consequences:** approval -> No production approval; dealer candidate stays research-only. Rejection -> Dealer price may look like approved list price. Risk: Dealer source (not OEM/importer), trim line mapping unconfirmed, month-only date, and evidence of non-offer in AT.
- **Depends on:** ID-RESOLVE-HYUNDAI-INSTER-42-KWH-TREND-FWD-BEV
- **Digests:** original_row_digest `8c8f41701951f6ee79da83693feb0d370a97d9c1e63816651be2e8dcb7c80572`; proposed_final_row_digest null (CONTAINS_NON_APPLICABLE_OR_RESOLVED_DECISION).

#### PRICE-AT-HYUNDAI-TREND49-31390 — RESEARCH_ONLY — PRICE_CLASSIFICATION
- **Vehicle:** Hyundai Inster 49 kWh Trend (MY 2026, AT) — `hyundai.inster.49-kwh.trend.fwd.bev`; existing canonical `hyundai.inster.49-kwh.trend.fwd.bev`
- **What the owner is approving:** Owner approves only the stated price classification or rejection described in proposed_changes; owner does not approve the amount as a current price or for production price admission.
- **Change:** `market_observations.AT.price_value`: None -> 31390 EUR; scope `PRICE_CLASSIFICATION_ONLY_NOT_CURRENT_PRICE_ACCEPTANCE_OR_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** B002 AT price register — dealer lietz.hyundai.at Inster Preisblatt Jänner 2026; sha256 `fb8f73eb7e2b98ccd48157fb60785abd5c8fdeb17bf87b8380e5c61000508b0a`; archive `b005_original/041.bin`; locator Seite 1 — Preisliste Jänner 2026, TREND LINE 49 kWh 115 PS (85 kW)
- **Consequences:** approval -> No production approval; dealer candidate stays research-only. Rejection -> Dealer price may look like approved list price. Risk: Dealer source (not OEM/importer), trim line mapping unconfirmed, month-only date, and evidence of non-offer in AT.
- **Depends on:** ID-RESOLVE-HYUNDAI-INSTER-49-KWH-TREND-FWD-BEV
- **Digests:** original_row_digest `1ea32c880e407bd6fef8a7850d33b0864e87075d879d9af74771f14488e8aa91`; proposed_final_row_digest null (CONTAINS_NON_APPLICABLE_OR_RESOLVED_DECISION).

#### PRICE-AT-OPEL-34610 — MISSING_EVIDENCE — EXTERNAL_ACQUISITION
- **Vehicle:** Opel Frontera Electric GS (MY 2026, AT) — `opel.frontera-electric.gs.fwd.bev`; existing canonical `opel.frontera-electric.gs.fwd.bev`
- **What the owner is approving:** Owner approves only an external evidence acquisition requirement; no value or admission is approved.
- **Change:** `market_observations.AT.price_value`: None -> None; scope `EXTERNAL_EVIDENCE_ACQUISITION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S020/S034/S035/S043/S045 — Opel AT sources (HTTP 403/404; no bytes); sha256 `None`; archive `None`; locator Official Opel AT datasheet/offer pages returned HTTP 403; Denzel PDF returned 404; search snippets not accepted
- **Consequences:** approval -> No price approved; gap remains recorded. Rejection -> Unverified candidate remains unresolved. Risk: Official pages blocked (403) and Denzel PDF 404; trim naming/identity unresolved.
- **Digests:** original_row_digest `9080c20d840896777a64b0538fc751eebe0155b9fb38d70caccd17be6c42bd23`; proposed_final_row_digest null (CONTAINS_NON_APPLICABLE_OR_RESOLVED_DECISION).

### H — Market non-availability (6)

#### MKT-NOT-OFFERED-LUCID-GRAVITY — READY_FOR_OWNER_DECISION — MARKET_APPLICABILITY
- **Vehicle:** Lucid Gravity Grand Touring AWD (MY 2026, AT) — `lucid.gravity.grand-touring.awd.bev`; existing canonical `lucid.gravity.grand-touring.awd.bev`
- **What the owner is approving:** Owner approves only the market applicability scope (AT not offered; DE not automatically admitted) described in proposed_changes.
- **Change:** `applicable_markets.AT`: DE-only research identity; DE price 119300.0; B002 AT price candidate/gap exists -> AT NOT_OFFERED; exclude AT from applicable_markets pending owner approval; do not automatically admit in DE; scope `MARKET_SCOPE_DECISION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S036 — Lucid de-de Gravity page; sha256 `e71605cb4580a11befa54bfcf2c3ca049a86ab903bab70a9bdcd1f3857d65eb2`; archive `b005_supplemental/036.bin`; locator Official Lucid de-de model page: Germany/Switzerland market only; no Austria offer
- **Consequences:** approval -> AT is removed from proposed applicable markets; the row stays out of admission until all DE requirements and an independent review pass. Rejection -> AT remains an open missing-price gap for a configuration that is not offered in Austria. Risk: Owner may require an importer non-availability statement for a formal scope record; DE admission is not granted by this decision.
- **Depends on:** ID-RESOLVE-LUCID-GRAVITY-GRAND-TOURING-AWD-BEV
- **Digests:** original_row_digest `0fecb791f02e8b160cdcef9d97d1ff2ebb9d44060f9e1ea44281c5bfe56e24e7`; proposed_final_row_digest null (CONTAINS_NON_APPLICABLE_OR_RESOLVED_DECISION).

#### MKT-NOT-OFFERED-RENAULT-ADVANCE — READY_FOR_OWNER_DECISION — MARKET_APPLICABILITY
- **Vehicle:** Renault R4 E-Tech 52 kWh Advance (MY 2026, AT) — `renault.r4-e-tech.52-kwh.advance.bev`; existing canonical `renault.r4-e-tech.52-kwh.advance.bev`
- **What the owner is approving:** Owner approves only the market applicability scope (AT not offered; DE not automatically admitted) described in proposed_changes.
- **Change:** `applicable_markets.AT`: DE-only research identity; DE price 31880.0; B002 AT price candidate/gap exists -> AT NOT_OFFERED; exclude AT from applicable_markets pending owner approval; do not automatically admit in DE; scope `MARKET_SCOPE_DECISION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B002-S051 — Renault AT R4 E-Tech price list; sha256 `8afb0ed6b9c58f84f57886488c8c7e05763b5cc41a36765a78eec4f9697f2d1a`; archive `b005_original/051.bin`; locator Official Renault AT R4 E-Tech price list — model lineup Evolution/Techno/Iconic; Advance not listed
- **Consequences:** approval -> AT is removed from proposed applicable markets; the row stays out of admission until all DE requirements and an independent review pass. Rejection -> AT remains an open missing-price gap for a configuration that is not offered in Austria. Risk: Owner may require an importer non-availability statement for a formal scope record; DE admission is not granted by this decision.
- **Depends on:** ID-RESOLVE-RENAULT-R4-E-TECH-52-KWH-ADVANCE-BEV
- **Digests:** original_row_digest `ca774454256ab8d5d8450078c70df599179e78b3c38f1f9d05d6ef57817273eb`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### MKT-NOT-OFFERED-HYUNDAI-42-TREND — READY_FOR_OWNER_DECISION — MARKET_APPLICABILITY
- **Vehicle:** Hyundai Inster 42 kWh Trend (MY 2026, AT) — `hyundai.inster.42-kwh.trend.fwd.bev`; existing canonical `hyundai.inster.42-kwh.trend.fwd.bev`
- **What the owner is approving:** Owner approves only the market applicability scope (AT not offered; DE not automatically admitted) described in proposed_changes.
- **Change:** `applicable_markets.AT`: DE-only research identity; DE price 26650.0; B002 AT price candidate/gap exists -> AT NOT_OFFERED; exclude AT from applicable_markets pending owner approval; do not automatically admit in DE; scope `MARKET_SCOPE_DECISION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S017 — Hyundai Austria Inster Preisliste Juli 2026; sha256 `2141b441a7014fdf1b953f907d5de2a9c5768b950dd3c33523c5ae9e1313c7b8`; archive `b005_supplemental/017.bin`; locator Preisliste Juli 2026 and hyundai.at/inster/preise — lineup Smart Line / Comfort Line / Cross Line only
- **Consequences:** approval -> AT is removed from proposed applicable markets; the row stays out of admission until all DE requirements and an independent review pass. Rejection -> AT remains an open missing-price gap for a configuration that is not offered in Austria. Risk: Owner may require an importer non-availability statement for a formal scope record; DE admission is not granted by this decision.
- **Depends on:** ID-RESOLVE-HYUNDAI-INSTER-42-KWH-TREND-FWD-BEV
- **Digests:** original_row_digest `8c8f41701951f6ee79da83693feb0d370a97d9c1e63816651be2e8dcb7c80572`; proposed_final_row_digest null (CONTAINS_NON_APPLICABLE_OR_RESOLVED_DECISION).

#### MKT-NOT-OFFERED-HYUNDAI-49-TREND — READY_FOR_OWNER_DECISION — MARKET_APPLICABILITY
- **Vehicle:** Hyundai Inster 49 kWh Trend (MY 2026, AT) — `hyundai.inster.49-kwh.trend.fwd.bev`; existing canonical `hyundai.inster.49-kwh.trend.fwd.bev`
- **What the owner is approving:** Owner approves only the market applicability scope (AT not offered; DE not automatically admitted) described in proposed_changes.
- **Change:** `applicable_markets.AT`: DE-only research identity; DE price 28150.0; B002 AT price candidate/gap exists -> AT NOT_OFFERED; exclude AT from applicable_markets pending owner approval; do not automatically admit in DE; scope `MARKET_SCOPE_DECISION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S017 — Hyundai Austria Inster Preisliste Juli 2026; sha256 `2141b441a7014fdf1b953f907d5de2a9c5768b950dd3c33523c5ae9e1313c7b8`; archive `b005_supplemental/017.bin`; locator Preisliste Juli 2026 and hyundai.at/inster/preise — lineup Smart Line / Comfort Line / Cross Line only
- **Consequences:** approval -> AT is removed from proposed applicable markets; the row stays out of admission until all DE requirements and an independent review pass. Rejection -> AT remains an open missing-price gap for a configuration that is not offered in Austria. Risk: Owner may require an importer non-availability statement for a formal scope record; DE admission is not granted by this decision.
- **Depends on:** ID-RESOLVE-HYUNDAI-INSTER-49-KWH-TREND-FWD-BEV
- **Digests:** original_row_digest `1ea32c880e407bd6fef8a7850d33b0864e87075d879d9af74771f14488e8aa91`; proposed_final_row_digest null (CONTAINS_NON_APPLICABLE_OR_RESOLVED_DECISION).

#### MKT-NOT-OFFERED-HYUNDAI-49-LOUNGE — READY_FOR_OWNER_DECISION — MARKET_APPLICABILITY
- **Vehicle:** Hyundai Inster 49 kWh Lounge (MY 2026, AT) — `hyundai.inster.49-kwh.lounge.fwd.bev`; existing canonical `hyundai.inster.49-kwh.lounge.fwd.bev`
- **What the owner is approving:** Owner approves only the market applicability scope (AT not offered; DE not automatically admitted) described in proposed_changes.
- **Change:** `applicable_markets.AT`: DE-only research identity; DE price 29850.0; B002 AT price candidate/gap exists -> AT NOT_OFFERED; exclude AT from applicable_markets pending owner approval; do not automatically admit in DE; scope `MARKET_SCOPE_DECISION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S017 — Hyundai Austria Inster Preisliste Juli 2026; sha256 `2141b441a7014fdf1b953f907d5de2a9c5768b950dd3c33523c5ae9e1313c7b8`; archive `b005_supplemental/017.bin`; locator Preisliste Juli 2026 and hyundai.at/inster/preise — lineup Smart Line / Comfort Line / Cross Line only
- **Consequences:** approval -> AT is removed from proposed applicable markets; the row stays out of admission until all DE requirements and an independent review pass. Rejection -> AT remains an open missing-price gap for a configuration that is not offered in Austria. Risk: Owner may require an importer non-availability statement for a formal scope record; DE admission is not granted by this decision.
- **Depends on:** ID-RESOLVE-HYUNDAI-INSTER-49-KWH-LOUNGE-FWD-BEV
- **Digests:** original_row_digest `0a84cfe847ac78e27b5e8d793c6d07df9bb038c4db7e47054d3f990ba4f329a1`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### MKT-NOT-OFFERED-HYUNDAI-49-PRIME — READY_FOR_OWNER_DECISION — MARKET_APPLICABILITY
- **Vehicle:** Hyundai Inster 49 kWh Prime (MY 2026, AT) — `hyundai.inster.49-kwh.prime.fwd.bev`; existing canonical `hyundai.inster.49-kwh.prime.fwd.bev`
- **What the owner is approving:** Owner approves only the market applicability scope (AT not offered; DE not automatically admitted) described in proposed_changes.
- **Change:** `applicable_markets.AT`: DE-only research identity; DE price 30850.0; B002 AT price candidate/gap exists -> AT NOT_OFFERED; exclude AT from applicable_markets pending owner approval; do not automatically admit in DE; scope `MARKET_SCOPE_DECISION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S017 — Hyundai Austria Inster Preisliste Juli 2026; sha256 `2141b441a7014fdf1b953f907d5de2a9c5768b950dd3c33523c5ae9e1313c7b8`; archive `b005_supplemental/017.bin`; locator Preisliste Juli 2026 and hyundai.at/inster/preise — lineup Smart Line / Comfort Line / Cross Line only
- **Consequences:** approval -> AT is removed from proposed applicable markets; the row stays out of admission until all DE requirements and an independent review pass. Rejection -> AT remains an open missing-price gap for a configuration that is not offered in Austria. Risk: Owner may require an importer non-availability statement for a formal scope record; DE admission is not granted by this decision.
- **Depends on:** ID-RESOLVE-HYUNDAI-INSTER-49-KWH-PRIME-FWD-BEV
- **Digests:** original_row_digest `f1673c34d9b8df4d073f44a1beb3323a0721ae757019a27620a562ee24dfbd44`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

### I — Identity resolutions (20)

#### ID-RESOLVE-HYUNDAI-INSTER-42-KWH-TREND-FWD-BEV — READY_FOR_OWNER_DECISION — IDENTITY_MAPPING
- **Vehicle:** Hyundai Inster 42 kWh Trend (MY 2026, DE) — `hyundai.inster.42-kwh.trend.fwd.bev`
- **What the owner is approving:** Owner approves only the identity mapping/resolution described in proposed_changes for the exact canonical configuration. Owner does not approve production admission.
- **Change:** `identity_status`: UNRESOLVED_OBSERVATION -> RESOLVED_RESEARCH_LEVEL; scope `IDENTITY_MAPPING_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S017 — B005 identity review evidence; sha256 `2141b441a7014fdf1b953f907d5de2a9c5768b950dd3c33523c5ae9e1313c7b8`; archive `b005_supplemental/017.bin`; locator B005 identity_review_b005.json — evidence for identity resolution of hyundai.inster.42-kwh.trend.fwd.bev
- **Consequences:** approval -> Identity status may later be set to resolved in an owner-approved change if the full row passes admission. Rejection -> Identity stays unresolved and the row remains held in research. Risk: Identity resolved for DE market; AT is not offered; DE admission is not automatic.
- **Digests:** original_row_digest `8c8f41701951f6ee79da83693feb0d370a97d9c1e63816651be2e8dcb7c80572`; proposed_final_row_digest null (CONTAINS_NON_APPLICABLE_OR_RESOLVED_DECISION).

#### ID-RESOLVE-HYUNDAI-INSTER-49-KWH-CROSS-FWD-BEV — READY_FOR_OWNER_DECISION — IDENTITY_MAPPING
- **Vehicle:** Hyundai Inster 49 kWh Cross (MY 2026, DE/AT) — `hyundai.inster.49-kwh.cross.fwd.bev`
- **What the owner is approving:** Owner approves only the identity mapping/resolution described in proposed_changes for the exact canonical configuration. Owner does not approve production admission.
- **Change:** `identity_status`: UNRESOLVED_OBSERVATION -> RESOLVED_RESEARCH_LEVEL; scope `IDENTITY_MAPPING_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S017 — B005 identity review evidence; sha256 `2141b441a7014fdf1b953f907d5de2a9c5768b950dd3c33523c5ae9e1313c7b8`; archive `b005_supplemental/017.bin`; locator B005 identity_review_b005.json — evidence for identity resolution of hyundai.inster.49-kwh.cross.fwd.bev
- **Consequences:** approval -> Identity status may later be set to resolved in an owner-approved change if the full row passes admission. Rejection -> Identity stays unresolved and the row remains held in research. Risk: Human approval pending; generation, AT own weight and AT price/effective-date evidence remain open.
- **Digests:** original_row_digest `716e55b2b52e01ffebf71da8782d2b9e3d05abbbe9e2ffe75702750d0752b3e6`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### ID-RESOLVE-HYUNDAI-INSTER-49-KWH-LOUNGE-FWD-BEV — READY_FOR_OWNER_DECISION — IDENTITY_MAPPING
- **Vehicle:** Hyundai Inster 49 kWh Lounge (MY 2026, DE) — `hyundai.inster.49-kwh.lounge.fwd.bev`
- **What the owner is approving:** Owner approves only the identity mapping/resolution described in proposed_changes for the exact canonical configuration. Owner does not approve production admission.
- **Change:** `identity_status`: UNRESOLVED_OBSERVATION -> RESOLVED_RESEARCH_LEVEL; scope `IDENTITY_MAPPING_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S017 — B005 identity review evidence; sha256 `2141b441a7014fdf1b953f907d5de2a9c5768b950dd3c33523c5ae9e1313c7b8`; archive `b005_supplemental/017.bin`; locator B005 identity_review_b005.json — evidence for identity resolution of hyundai.inster.49-kwh.lounge.fwd.bev
- **Consequences:** approval -> Identity status may later be set to resolved in an owner-approved change if the full row passes admission. Rejection -> Identity stays unresolved and the row remains held in research. Risk: Identity resolved for DE market; AT is not offered; DE admission is not automatic.
- **Digests:** original_row_digest `0a84cfe847ac78e27b5e8d793c6d07df9bb038c4db7e47054d3f990ba4f329a1`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### ID-RESOLVE-HYUNDAI-INSTER-49-KWH-PRIME-FWD-BEV — READY_FOR_OWNER_DECISION — IDENTITY_MAPPING
- **Vehicle:** Hyundai Inster 49 kWh Prime (MY 2026, DE) — `hyundai.inster.49-kwh.prime.fwd.bev`
- **What the owner is approving:** Owner approves only the identity mapping/resolution described in proposed_changes for the exact canonical configuration. Owner does not approve production admission.
- **Change:** `identity_status`: UNRESOLVED_OBSERVATION -> RESOLVED_RESEARCH_LEVEL; scope `IDENTITY_MAPPING_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S017 — B005 identity review evidence; sha256 `2141b441a7014fdf1b953f907d5de2a9c5768b950dd3c33523c5ae9e1313c7b8`; archive `b005_supplemental/017.bin`; locator B005 identity_review_b005.json — evidence for identity resolution of hyundai.inster.49-kwh.prime.fwd.bev
- **Consequences:** approval -> Identity status may later be set to resolved in an owner-approved change if the full row passes admission. Rejection -> Identity stays unresolved and the row remains held in research. Risk: Identity resolved for DE market; AT is not offered; DE admission is not automatic.
- **Digests:** original_row_digest `f1673c34d9b8df4d073f44a1beb3323a0721ae757019a27620a562ee24dfbd44`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### ID-RESOLVE-HYUNDAI-INSTER-49-KWH-TREND-FWD-BEV — READY_FOR_OWNER_DECISION — IDENTITY_MAPPING
- **Vehicle:** Hyundai Inster 49 kWh Trend (MY 2026, DE) — `hyundai.inster.49-kwh.trend.fwd.bev`
- **What the owner is approving:** Owner approves only the identity mapping/resolution described in proposed_changes for the exact canonical configuration. Owner does not approve production admission.
- **Change:** `identity_status`: UNRESOLVED_OBSERVATION -> RESOLVED_RESEARCH_LEVEL; scope `IDENTITY_MAPPING_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S017 — B005 identity review evidence; sha256 `2141b441a7014fdf1b953f907d5de2a9c5768b950dd3c33523c5ae9e1313c7b8`; archive `b005_supplemental/017.bin`; locator B005 identity_review_b005.json — evidence for identity resolution of hyundai.inster.49-kwh.trend.fwd.bev
- **Consequences:** approval -> Identity status may later be set to resolved in an owner-approved change if the full row passes admission. Rejection -> Identity stays unresolved and the row remains held in research. Risk: Identity resolved for DE market; AT is not offered; DE admission is not automatic.
- **Digests:** original_row_digest `1ea32c880e407bd6fef8a7850d33b0864e87075d879d9af74771f14488e8aa91`; proposed_final_row_digest null (CONTAINS_NON_APPLICABLE_OR_RESOLVED_DECISION).

#### ID-RESOLVE-LUCID-GRAVITY-GRAND-TOURING-AWD-BEV — READY_FOR_OWNER_DECISION — IDENTITY_MAPPING
- **Vehicle:** Lucid Gravity Grand Touring AWD (MY 2026, DE) — `lucid.gravity.grand-touring.awd.bev`
- **What the owner is approving:** Owner approves only the identity mapping/resolution described in proposed_changes for the exact canonical configuration. Owner does not approve production admission.
- **Change:** `identity_status`: UNRESOLVED_OBSERVATION -> RESOLVED_RESEARCH_LEVEL; scope `IDENTITY_MAPPING_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S036 — B005 identity review evidence; sha256 `e71605cb4580a11befa54bfcf2c3ca049a86ab903bab70a9bdcd1f3857d65eb2`; archive `b005_supplemental/036.bin`; locator B005 identity_review_b005.json — evidence for identity resolution of lucid.gravity.grand-touring.awd.bev
- **Consequences:** approval -> Identity status may later be set to resolved in an owner-approved change if the full row passes admission. Rejection -> Identity stays unresolved and the row remains held in research. Risk: Identity resolved for DE market; AT is not offered; DE admission is not automatic.
- **Digests:** original_row_digest `0fecb791f02e8b160cdcef9d97d1ff2ebb9d44060f9e1ea44281c5bfe56e24e7`; proposed_final_row_digest null (CONTAINS_NON_APPLICABLE_OR_RESOLVED_DECISION).

#### ID-RESOLVE-NISSAN-MICRA-40-KWH-ADVANCE-FWD-BEV — READY_FOR_OWNER_DECISION — IDENTITY_MAPPING
- **Vehicle:** Nissan Micra 40 kWh Advance (MY 2026, DE/AT) — `nissan.micra.40-kwh.advance.fwd.bev`
- **What the owner is approving:** Owner approves only the identity mapping/resolution described in proposed_changes for the exact canonical configuration. Owner does not approve production admission.
- **Change:** `identity_status`: UNRESOLVED_OBSERVATION -> RESOLVED_RESEARCH_LEVEL; scope `IDENTITY_MAPPING_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** Official AT price evidence — nissan.micra.40-kwh.advance.fwd.bev; sha256 `22ce6c60b9b8fe96ef1946e8a245c35b522c8188c3dfc07357f0ce3a3de06962`; archive `b005_original/100.bin`; locator Seite 2 — VERSIONEN, ADVANCE 40 kWh 122 PS (90 kW)
- **Consequences:** approval -> Identity status may later be set to resolved in an owner-approved change if the full row passes admission. Rejection -> Identity stays unresolved and the row remains held in research. Risk: Human approval pending; generation, AT own weight and AT price/effective-date evidence remain open.
- **Digests:** original_row_digest `a298cc8c627077ab525c816bb0c16383777ac452124f55c35f5b6583fb00b42e`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### ID-RESOLVE-NISSAN-MICRA-40-KWH-ENGAGE-FWD-BEV — READY_FOR_OWNER_DECISION — IDENTITY_MAPPING
- **Vehicle:** Nissan Micra 40 kWh Engage (MY 2026, DE/AT) — `nissan.micra.40-kwh.engage.fwd.bev`
- **What the owner is approving:** Owner approves only the identity mapping/resolution described in proposed_changes for the exact canonical configuration. Owner does not approve production admission.
- **Change:** `identity_status`: UNRESOLVED_OBSERVATION -> RESOLVED_RESEARCH_LEVEL; scope `IDENTITY_MAPPING_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** Official AT price evidence — nissan.micra.40-kwh.engage.fwd.bev; sha256 `22ce6c60b9b8fe96ef1946e8a245c35b522c8188c3dfc07357f0ce3a3de06962`; archive `b005_original/100.bin`; locator Seite 2 — VERSIONEN, ENGAGE 40 kWh 122 PS (90 kW)
- **Consequences:** approval -> Identity status may later be set to resolved in an owner-approved change if the full row passes admission. Rejection -> Identity stays unresolved and the row remains held in research. Risk: Human approval pending; generation, AT own weight and AT price/effective-date evidence remain open.
- **Digests:** original_row_digest `e2f2029166eb074cc56e2e7879ce81bbe1141f296d07ed84f9ee2df93a115df0`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### ID-RESOLVE-NISSAN-MICRA-52-KWH-EVOLVE-FWD-BEV — READY_FOR_OWNER_DECISION — IDENTITY_MAPPING
- **Vehicle:** Nissan Micra 52 kWh Evolve (MY 2026, DE/AT) — `nissan.micra.52-kwh.evolve.fwd.bev`
- **What the owner is approving:** Owner approves only the identity mapping/resolution described in proposed_changes for the exact canonical configuration. Owner does not approve production admission.
- **Change:** `identity_status`: UNRESOLVED_OBSERVATION -> RESOLVED_RESEARCH_LEVEL; scope `IDENTITY_MAPPING_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** Official AT price evidence — nissan.micra.52-kwh.evolve.fwd.bev; sha256 `22ce6c60b9b8fe96ef1946e8a245c35b522c8188c3dfc07357f0ce3a3de06962`; archive `b005_original/100.bin`; locator Seite 2 — VERSIONEN, EVOLVE 52 kWh 150 PS (110 kW)
- **Consequences:** approval -> Identity status may later be set to resolved in an owner-approved change if the full row passes admission. Rejection -> Identity stays unresolved and the row remains held in research. Risk: Human approval pending; generation, AT own weight and AT price/effective-date evidence remain open.
- **Digests:** original_row_digest `76554855407942c511f6e1c0608c13de4484015076c5de8b7e70d2fb8b567d99`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### ID-RESOLVE-RENAULT-R4-E-TECH-52-KWH-ADVANCE-BEV — READY_FOR_OWNER_DECISION — IDENTITY_MAPPING
- **Vehicle:** Renault R4 E-Tech 52 kWh Advance (MY 2026, DE) — `renault.r4-e-tech.52-kwh.advance.bev`
- **What the owner is approving:** Owner approves only the identity mapping/resolution described in proposed_changes for the exact canonical configuration. Owner does not approve production admission.
- **Change:** `identity_status`: UNRESOLVED_OBSERVATION -> RESOLVED_RESEARCH_LEVEL; scope `IDENTITY_MAPPING_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** B002 identity resolution register evidence — renault.r4-e-tech.52-kwh.advance.bev; sha256 `75c8ed50b99734f6951f7544521aee14c88d9b38719a792c7187cbaaf2cfb3ec`; archive `b005_original/018.bin`; locator B002 identity_resolution_register.json — supporting evidence
- **Consequences:** approval -> Identity status may later be set to resolved in an owner-approved change if the full row passes admission. Rejection -> Identity stays unresolved and the row remains held in research. Risk: Identity resolved for DE market; AT is not offered; DE admission is not automatic.
- **Digests:** original_row_digest `ca774454256ab8d5d8450078c70df599179e78b3c38f1f9d05d6ef57817273eb`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### ID-RESOLVE-RENAULT-R4-E-TECH-52-KWH-ICONIC-PLEIN-SUD-BEV — READY_FOR_OWNER_DECISION — IDENTITY_MAPPING
- **Vehicle:** Renault R4 E-Tech 52 kWh Iconic plein sud (MY 2026, DE/AT) — `renault.r4-e-tech.52-kwh.iconic-plein-sud.bev`
- **What the owner is approving:** Owner approves only the identity mapping/resolution described in proposed_changes for the exact canonical configuration. Owner does not approve production admission.
- **Change:** `identity_status`: UNRESOLVED_OBSERVATION -> RESOLVED_RESEARCH_LEVEL; scope `IDENTITY_MAPPING_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** B002 identity resolution register evidence — renault.r4-e-tech.52-kwh.iconic-plein-sud.bev; sha256 `7d66e3bf13bf7f7288cede0385eb33b9dedfbcd827bb466491590372a946b60a`; archive `b005_original/019.bin`; locator B002 identity_resolution_register.json — supporting evidence
- **Consequences:** approval -> Identity status may later be set to resolved in an owner-approved change if the full row passes admission. Rejection -> Identity stays unresolved and the row remains held in research. Risk: Human approval pending; generation, AT own weight and AT price/effective-date evidence remain open.
- **Digests:** original_row_digest `9709060ffa26925aaf65577d8dc19498027d32908f254e78a72801df89fc037e`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### ID-RESOLVE-SMART-5-PREMIUM-AWD-AWD-BEV — READY_FOR_OWNER_DECISION — IDENTITY_MAPPING
- **Vehicle:** smart #5 Premium AWD (MY 2026, DE/AT) — `smart.5.premium-awd.awd.bev`
- **What the owner is approving:** Owner approves only the identity mapping/resolution described in proposed_changes for the exact canonical configuration. Owner does not approve production admission.
- **Change:** `identity_status`: UNRESOLVED_OBSERVATION -> RESOLVED_RESEARCH_LEVEL; scope `IDENTITY_MAPPING_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** B002 identity resolution register evidence — smart.5.premium-awd.awd.bev; sha256 `74e03a62ee44eec03066b5dd360df43cf08cda7c74de7e4bd030d161f455015b`; archive `b005_original/033.bin`; locator B002 identity_resolution_register.json — supporting evidence
- **Consequences:** approval -> Identity status may later be set to resolved in an owner-approved change if the full row passes admission. Rejection -> Identity stays unresolved and the row remains held in research. Risk: Human approval pending; generation, AT own weight and AT price/effective-date evidence remain open.
- **Digests:** original_row_digest `40e972ca6e69e111577e23e74a7db0459868c719108285974803be7b398b7803`; proposed_final_row_digest `6d15707f78c9b934e8825797fa1a8d36be963a96d37d2486394e5e950ec2d3e9`.

#### ID-RESOLVE-SMART-5-PRO-PLUS-BLACK-COLLECTION-RWD-BEV — READY_FOR_OWNER_DECISION — IDENTITY_MAPPING
- **Vehicle:** smart #5 Pro+ Black Collection (MY 2026, DE/AT) — `smart.5.pro-plus-black-collection.rwd.bev`
- **What the owner is approving:** Owner approves only the identity mapping/resolution described in proposed_changes for the exact canonical configuration. Owner does not approve production admission.
- **Change:** `identity_status`: UNRESOLVED_OBSERVATION -> RESOLVED_RESEARCH_LEVEL; scope `IDENTITY_MAPPING_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** B002 identity resolution register evidence — smart.5.pro-plus-black-collection.rwd.bev; sha256 `f6db18c8e4e1a1dca47a34869bcb1e20ec096794ea45fd058512d56fe5b08918`; archive `b005_original/031.bin`; locator B002 identity_resolution_register.json — supporting evidence
- **Consequences:** approval -> Identity status may later be set to resolved in an owner-approved change if the full row passes admission. Rejection -> Identity stays unresolved and the row remains held in research. Risk: Human approval pending; generation, AT own weight and AT price/effective-date evidence remain open.
- **Digests:** original_row_digest `da7365da9b5f873953ed0acfc80c7297a0a3b182db24bfe36ddec407e1e5ce9a`; proposed_final_row_digest `f0814625a59d61bfa814624042a014c4bdf8c84d5832e33c2bfd6ab97a2a04d5`.

#### ID-RESOLVE-TOYOTA-URBAN-CRUISER-61-KWH-TEAMPLAYER-FWD-BEV — READY_FOR_OWNER_DECISION — IDENTITY_MAPPING
- **Vehicle:** Toyota Urban Cruiser 61 kWh Teamplayer (MY 2026, DE/AT) — `toyota.urban-cruiser.61-kwh.teamplayer.fwd.bev`
- **What the owner is approving:** Owner approves only the identity mapping/resolution described in proposed_changes for the exact canonical configuration. Owner does not approve production admission.
- **Change:** `identity_status`: UNRESOLVED_OBSERVATION -> RESOLVED_RESEARCH_LEVEL; scope `IDENTITY_MAPPING_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B002-S039 — B005 identity review evidence; sha256 `7b9cf8fbc81a68b58c3478eb0c393e80b8d29243f4b4b42b43dccd4f36ba92e9`; archive `b005_original/039.bin`; locator B005 identity_review_b005.json — evidence for identity resolution of toyota.urban-cruiser.61-kwh.teamplayer.fwd.bev
- **Consequences:** approval -> Identity status may later be set to resolved in an owner-approved change if the full row passes admission. Rejection -> Identity stays unresolved and the row remains held in research. Risk: Human approval pending; generation, AT own weight and AT price/effective-date evidence remain open.
- **Digests:** original_row_digest `585a8f051d51b5338a87b3772efdfef68ec81388a544da027acd0f77a7bf5ecf`; proposed_final_row_digest null (CONTAINS_NON_APPLICABLE_OR_RESOLVED_DECISION).

#### ID-RESOLVE-VOLKSWAGEN-ID-POLO-37-KWH-LIFE-FWD-BEV — READY_FOR_OWNER_DECISION — IDENTITY_MAPPING
- **Vehicle:** Volkswagen ID. Polo 37 kWh Life (MY 2026, DE/AT) — `volkswagen.id-polo.37-kwh.life.fwd.bev`
- **What the owner is approving:** Owner approves only the identity mapping/resolution described in proposed_changes for the exact canonical configuration. Owner does not approve production admission.
- **Change:** `identity_status`: UNRESOLVED_OBSERVATION -> RESOLVED_RESEARCH_LEVEL; scope `IDENTITY_MAPPING_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** B002 identity resolution register evidence — volkswagen.id-polo.37-kwh.life.fwd.bev; sha256 `1f8b91974265e795c4ad70731b78329735b7c5dea8010bfc79f16d30e61d61ac`; archive `b005_original/011.bin`; locator B002 identity_resolution_register.json — supporting evidence
- **Consequences:** approval -> Identity status may later be set to resolved in an owner-approved change if the full row passes admission. Rejection -> Identity stays unresolved and the row remains held in research. Risk: Human approval pending; generation, AT own weight and AT price/effective-date evidence remain open.
- **Digests:** original_row_digest `4659019345c643abf63da699b6cf9034faf91a0a2bf9132aac6debb673f78bfd`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### ID-RESOLVE-VOLKSWAGEN-ID-POLO-52-KWH-LIFE-FWD-BEV — READY_FOR_OWNER_DECISION — IDENTITY_MAPPING
- **Vehicle:** Volkswagen ID. Polo 52 kWh Life (MY 2026, DE/AT) — `volkswagen.id-polo.52-kwh.life.fwd.bev`
- **What the owner is approving:** Owner approves only the identity mapping/resolution described in proposed_changes for the exact canonical configuration. Owner does not approve production admission.
- **Change:** `identity_status`: UNRESOLVED_OBSERVATION -> RESOLVED_RESEARCH_LEVEL; scope `IDENTITY_MAPPING_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** B002 identity resolution register evidence — volkswagen.id-polo.52-kwh.life.fwd.bev; sha256 `518fad6c9797c90393944f93e579a87bc1a1e15f1898fea976acd8b203c009b8`; archive `b005_original/012.bin`; locator B002 identity_resolution_register.json — supporting evidence
- **Consequences:** approval -> Identity status may later be set to resolved in an owner-approved change if the full row passes admission. Rejection -> Identity stays unresolved and the row remains held in research. Risk: Human approval pending; generation, AT own weight and AT price/effective-date evidence remain open.
- **Digests:** original_row_digest `f3ec22f36f979c5babdbe88e2a61913502acc063e279588cda2c5404042c15b3`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### ID-RESOLVE-VOLKSWAGEN-ID-POLO-52-KWH-STYLE-FWD-BEV — READY_FOR_OWNER_DECISION — IDENTITY_MAPPING
- **Vehicle:** Volkswagen ID. Polo 52 kWh Style (MY 2026, DE/AT) — `volkswagen.id-polo.52-kwh.style.fwd.bev`
- **What the owner is approving:** Owner approves only the identity mapping/resolution described in proposed_changes for the exact canonical configuration. Owner does not approve production admission.
- **Change:** `identity_status`: UNRESOLVED_OBSERVATION -> RESOLVED_RESEARCH_LEVEL; scope `IDENTITY_MAPPING_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** B002 identity resolution register evidence — volkswagen.id-polo.52-kwh.style.fwd.bev; sha256 `5164357f9df668e2c15780438ed2b9ed85f379a20fbf026281397287397eb866`; archive `b005_original/014.bin`; locator B002 identity_resolution_register.json — supporting evidence
- **Consequences:** approval -> Identity status may later be set to resolved in an owner-approved change if the full row passes admission. Rejection -> Identity stays unresolved and the row remains held in research. Risk: Human approval pending; generation, AT own weight and AT price/effective-date evidence remain open.
- **Digests:** original_row_digest `23bd31e105d368432f42003a9587b7787027eddcf4152c40e30174b0a1f3db21`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### ID-RESOLVE-ZEEKR-7X-CORE-RWD-BEV — READY_FOR_OWNER_DECISION — IDENTITY_MAPPING
- **Vehicle:** Zeekr 7X Core (MY 2026, DE/AT) — `zeekr.7x.core.rwd.bev`
- **What the owner is approving:** Owner approves only the identity mapping/resolution described in proposed_changes for the exact canonical configuration. Owner does not approve production admission.
- **Change:** `identity_status`: UNRESOLVED_OBSERVATION -> RESOLVED_RESEARCH_LEVEL; scope `IDENTITY_MAPPING_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S025 — B005 identity review evidence; sha256 `acdeaca1e63a80dba2f16b9047d25c0dfa958661f53ee6f5b28d3a103624100d`; archive `b005_supplemental/025.bin`; locator B005 identity_review_b005.json — evidence for identity resolution of zeekr.7x.core.rwd.bev
- **Consequences:** approval -> Identity status may later be set to resolved in an owner-approved change if the full row passes admission. Rejection -> Identity stays unresolved and the row remains held in research. Risk: Human approval pending; generation, AT own weight and AT price/effective-date evidence remain open.
- **Digests:** original_row_digest `1e1b52e29db97444d7086c73dd9ffda5a9f1137a1f2733701f2e0c9f550b4aca`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### ID-RESOLVE-ZEEKR-7X-LONG-RANGE-RWD-BEV — READY_FOR_OWNER_DECISION — IDENTITY_MAPPING
- **Vehicle:** Zeekr 7X Long Range (MY 2026, DE/AT) — `zeekr.7x.long-range.rwd.bev`
- **What the owner is approving:** Owner approves only the identity mapping/resolution described in proposed_changes for the exact canonical configuration. Owner does not approve production admission.
- **Change:** `identity_status`: UNRESOLVED_OBSERVATION -> RESOLVED_RESEARCH_LEVEL; scope `IDENTITY_MAPPING_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S025 — B005 identity review evidence; sha256 `acdeaca1e63a80dba2f16b9047d25c0dfa958661f53ee6f5b28d3a103624100d`; archive `b005_supplemental/025.bin`; locator B005 identity_review_b005.json — evidence for identity resolution of zeekr.7x.long-range.rwd.bev
- **Consequences:** approval -> Identity status may later be set to resolved in an owner-approved change if the full row passes admission. Rejection -> Identity stays unresolved and the row remains held in research. Risk: Human approval pending; generation, AT own weight and AT price/effective-date evidence remain open.
- **Digests:** original_row_digest `314922bf252ddca3802873c293af73b8266a26fd23975542e5236c9a51477fce`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### ID-RESOLVE-ZEEKR-7X-PRIVILEGE-AWD-BEV — READY_FOR_OWNER_DECISION — IDENTITY_MAPPING
- **Vehicle:** Zeekr 7X Privilege AWD (MY 2026, DE/AT) — `zeekr.7x.privilege.awd.bev`
- **What the owner is approving:** Owner approves only the identity mapping/resolution described in proposed_changes for the exact canonical configuration. Owner does not approve production admission.
- **Change:** `identity_status`: UNRESOLVED_OBSERVATION -> RESOLVED_RESEARCH_LEVEL; scope `IDENTITY_MAPPING_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S025 — B005 identity review evidence; sha256 `acdeaca1e63a80dba2f16b9047d25c0dfa958661f53ee6f5b28d3a103624100d`; archive `b005_supplemental/025.bin`; locator B005 identity_review_b005.json — evidence for identity resolution of zeekr.7x.privilege.awd.bev
- **Consequences:** approval -> Identity status may later be set to resolved in an owner-approved change if the full row passes admission. Rejection -> Identity stays unresolved and the row remains held in research. Risk: Human approval pending; generation, AT own weight and AT price/effective-date evidence remain open.
- **Digests:** original_row_digest `dd2f4bcfdaf7e92d208144c33c33df49d53b9952666d5e385e4db492463a2126`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

### J — Technical cells (12)

#### TECH-TESLA-STANDARD-RWD-AT_OWN_WEIGHT_KG — MISSING_EVIDENCE — EXTERNAL_ACQUISITION
- **Vehicle:** Tesla Model 3 (Highland) Standard RWD (MY 2026, AT/DE) — `tesla.model-3.highland.standard-rwd.bev`; existing canonical `tesla.model-3.highland.standard-rwd.bev`
- **What the owner is approving:** Owner approves only an external evidence acquisition requirement; no value or admission is approved.
- **Change:** `specs.at_own_weight_kg`: 1772 -> 1772 kg; scope `EXTERNAL_EVIDENCE_ACQUISITION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** B001 technical_discrepancies.json candidate (unverified; Tesla official pages HTTP 403); sha256 `None`; archive `None`; locator B001 technical_discrepancies.json — candidate only; official Tesla AT/DE pages returned HTTP 403
- **Consequences:** approval -> No value approved; cell remains quarantined/unsupported. Rejection -> Candidate remains unverified and blocked. Risk: Official Tesla AT/DE pages returned HTTP 403 on every attempt; no official CoC/registration document available; third-party/snippet values are not accepted.
- **Digests:** original_row_digest `f4ee034c5be9b49d4fb1c54a35cbada8f4ef9e702d83f3149555f56225c56283`; proposed_final_row_digest null (CONTAINS_NON_APPLICABLE_OR_RESOLVED_DECISION).

#### TECH-TESLA-STANDARD-RWD-GROSS_VEHICLE_WEIGHT_KG — MISSING_EVIDENCE — EXTERNAL_ACQUISITION
- **Vehicle:** Tesla Model 3 (Highland) Standard RWD (MY 2026, AT/DE) — `tesla.model-3.highland.standard-rwd.bev`; existing canonical `tesla.model-3.highland.standard-rwd.bev`
- **What the owner is approving:** Owner approves only an external evidence acquisition requirement; no value or admission is approved.
- **Change:** `specs.gross_vehicle_weight_kg`: 2199 -> 2199 kg; scope `EXTERNAL_EVIDENCE_ACQUISITION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** B001 technical_discrepancies.json candidate (unverified; Tesla official pages HTTP 403); sha256 `None`; archive `None`; locator B001 technical_discrepancies.json — candidate only; official Tesla AT/DE pages returned HTTP 403
- **Consequences:** approval -> No value approved; cell remains quarantined/unsupported. Rejection -> Candidate remains unverified and blocked. Risk: Official Tesla AT/DE pages returned HTTP 403 on every attempt; no official CoC/registration document available; third-party/snippet values are not accepted.
- **Digests:** original_row_digest `f4ee034c5be9b49d4fb1c54a35cbada8f4ef9e702d83f3149555f56225c56283`; proposed_final_row_digest null (CONTAINS_NON_APPLICABLE_OR_RESOLVED_DECISION).

#### TECH-TESLA-LONG-RANGE-RWD-WLTP_CONSUMPTION_KWH_100KM — MISSING_EVIDENCE — EXTERNAL_ACQUISITION
- **Vehicle:** Tesla Model 3 (Highland) Long Range RWD (MY 2026, AT/DE) — `tesla.model-3.highland.long-range-rwd.bev`; existing canonical `tesla.model-3.highland.long-range-rwd.bev`
- **What the owner is approving:** Owner approves only an external evidence acquisition requirement; no value or admission is approved.
- **Change:** `specs.wltp_consumption_kwh_100km`: 13.6 -> 13.6 kWh/100km; scope `EXTERNAL_EVIDENCE_ACQUISITION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** B001 technical_discrepancies.json candidate (unverified; Tesla official pages HTTP 403); sha256 `None`; archive `None`; locator B001 technical_discrepancies.json — candidate only; official Tesla AT/DE pages returned HTTP 403
- **Consequences:** approval -> No value approved; cell remains quarantined/unsupported. Rejection -> Candidate remains unverified and blocked. Risk: Official Tesla AT/DE pages returned HTTP 403 on every attempt; no official CoC/registration document available; third-party/snippet values are not accepted.
- **Digests:** original_row_digest `16f3b6f388b4a75b72bdd9ae7222721bc7891ec6324567feafad0fb24d509548`; proposed_final_row_digest null (CONTAINS_NON_APPLICABLE_OR_RESOLVED_DECISION).

#### TECH-TESLA-LONG-RANGE-RWD-AT_OWN_WEIGHT_KG — MISSING_EVIDENCE — EXTERNAL_ACQUISITION
- **Vehicle:** Tesla Model 3 (Highland) Long Range RWD (MY 2026, AT/DE) — `tesla.model-3.highland.long-range-rwd.bev`; existing canonical `tesla.model-3.highland.long-range-rwd.bev`
- **What the owner is approving:** Owner approves only an external evidence acquisition requirement; no value or admission is approved.
- **Change:** `specs.at_own_weight_kg`: 1747 -> 1747 kg; scope `EXTERNAL_EVIDENCE_ACQUISITION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** B001 technical_discrepancies.json candidate (unverified; Tesla official pages HTTP 403); sha256 `None`; archive `None`; locator B001 technical_discrepancies.json — candidate only; official Tesla AT/DE pages returned HTTP 403
- **Consequences:** approval -> No value approved; cell remains quarantined/unsupported. Rejection -> Candidate remains unverified and blocked. Risk: Official Tesla AT/DE pages returned HTTP 403 on every attempt; no official CoC/registration document available; third-party/snippet values are not accepted.
- **Digests:** original_row_digest `16f3b6f388b4a75b72bdd9ae7222721bc7891ec6324567feafad0fb24d509548`; proposed_final_row_digest null (CONTAINS_NON_APPLICABLE_OR_RESOLVED_DECISION).

#### TECH-TESLA-LONG-RANGE-RWD-GROSS_VEHICLE_WEIGHT_KG — MISSING_EVIDENCE — EXTERNAL_ACQUISITION
- **Vehicle:** Tesla Model 3 (Highland) Long Range RWD (MY 2026, AT/DE) — `tesla.model-3.highland.long-range-rwd.bev`; existing canonical `tesla.model-3.highland.long-range-rwd.bev`
- **What the owner is approving:** Owner approves only an external evidence acquisition requirement; no value or admission is approved.
- **Change:** `specs.gross_vehicle_weight_kg`: 2149 -> 2149 kg; scope `EXTERNAL_EVIDENCE_ACQUISITION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** B001 technical_discrepancies.json candidate (unverified; Tesla official pages HTTP 403); sha256 `None`; archive `None`; locator B001 technical_discrepancies.json — candidate only; official Tesla AT/DE pages returned HTTP 403
- **Consequences:** approval -> No value approved; cell remains quarantined/unsupported. Rejection -> Candidate remains unverified and blocked. Risk: Official Tesla AT/DE pages returned HTTP 403 on every attempt; no official CoC/registration document available; third-party/snippet values are not accepted.
- **Digests:** original_row_digest `16f3b6f388b4a75b72bdd9ae7222721bc7891ec6324567feafad0fb24d509548`; proposed_final_row_digest null (CONTAINS_NON_APPLICABLE_OR_RESOLVED_DECISION).

#### TECH-TESLA-PERFORMANCE-WLTP_CONSUMPTION_KWH_100KM — MISSING_EVIDENCE — EXTERNAL_ACQUISITION
- **Vehicle:** Tesla Model 3 (Highland) Performance (MY 2026, AT/DE) — `tesla.model-3.highland.performance.bev`; existing canonical `tesla.model-3.highland.performance.bev`
- **What the owner is approving:** Owner approves only an external evidence acquisition requirement; no value or admission is approved.
- **Change:** `specs.wltp_consumption_kwh_100km`: 16.5 -> 16.5 kWh/100km; scope `EXTERNAL_EVIDENCE_ACQUISITION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** B001 technical_discrepancies.json candidate (unverified; Tesla official pages HTTP 403); sha256 `None`; archive `None`; locator B001 technical_discrepancies.json — candidate only; official Tesla AT/DE pages returned HTTP 403
- **Consequences:** approval -> No value approved; cell remains quarantined/unsupported. Rejection -> Candidate remains unverified and blocked. Risk: Official Tesla AT/DE pages returned HTTP 403 on every attempt; no official CoC/registration document available; third-party/snippet values are not accepted.
- **Digests:** original_row_digest `f9d1ac8726e44a3b02ae790a273624affa1357b995c2c8aff608d7bb1d007aa1`; proposed_final_row_digest null (CONTAINS_NON_APPLICABLE_OR_RESOLVED_DECISION).

#### TECH-TESLA-PERFORMANCE-AT_OWN_WEIGHT_KG — MISSING_EVIDENCE — EXTERNAL_ACQUISITION
- **Vehicle:** Tesla Model 3 (Highland) Performance (MY 2026, AT/DE) — `tesla.model-3.highland.performance.bev`; existing canonical `tesla.model-3.highland.performance.bev`
- **What the owner is approving:** Owner approves only an external evidence acquisition requirement; no value or admission is approved.
- **Change:** `specs.at_own_weight_kg`: 1860 -> 1860 kg; scope `EXTERNAL_EVIDENCE_ACQUISITION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** B001 technical_discrepancies.json candidate (unverified; Tesla official pages HTTP 403); sha256 `None`; archive `None`; locator B001 technical_discrepancies.json — candidate only; official Tesla AT/DE pages returned HTTP 403
- **Consequences:** approval -> No value approved; cell remains quarantined/unsupported. Rejection -> Candidate remains unverified and blocked. Risk: Official Tesla AT/DE pages returned HTTP 403 on every attempt; no official CoC/registration document available; third-party/snippet values are not accepted.
- **Digests:** original_row_digest `f9d1ac8726e44a3b02ae790a273624affa1357b995c2c8aff608d7bb1d007aa1`; proposed_final_row_digest null (CONTAINS_NON_APPLICABLE_OR_RESOLVED_DECISION).

#### TECH-TESLA-PERFORMANCE-GROSS_VEHICLE_WEIGHT_KG — MISSING_EVIDENCE — EXTERNAL_ACQUISITION
- **Vehicle:** Tesla Model 3 (Highland) Performance (MY 2026, AT/DE) — `tesla.model-3.highland.performance.bev`; existing canonical `tesla.model-3.highland.performance.bev`
- **What the owner is approving:** Owner approves only an external evidence acquisition requirement; no value or admission is approved.
- **Change:** `specs.gross_vehicle_weight_kg`: 2232 -> 2232 kg; scope `EXTERNAL_EVIDENCE_ACQUISITION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** B001 technical_discrepancies.json candidate (unverified; Tesla official pages HTTP 403); sha256 `None`; archive `None`; locator B001 technical_discrepancies.json — candidate only; official Tesla AT/DE pages returned HTTP 403
- **Consequences:** approval -> No value approved; cell remains quarantined/unsupported. Rejection -> Candidate remains unverified and blocked. Risk: Official Tesla AT/DE pages returned HTTP 403 on every attempt; no official CoC/registration document available; third-party/snippet values are not accepted.
- **Digests:** original_row_digest `f9d1ac8726e44a3b02ae790a273624affa1357b995c2c8aff608d7bb1d007aa1`; proposed_final_row_digest null (CONTAINS_NON_APPLICABLE_OR_RESOLVED_DECISION).

#### TECH-G9L-CONTINUOUS-POWER — READY_FOR_OWNER_DECISION — TECHNICAL_VALUE_CORRECTION
- **Vehicle:** XPeng G9L Standard (MY 2026, AT/DE) — `xpeng.g9l.standard.rwd.my2026.bev`; existing canonical `xpeng.g9l.2026-launch.rwd-long-range-ultra-7-seater.my2026.bev`
- **What the owner is approving:** Owner approves only the technical value correction described in proposed_changes. Owner does not approve production admission.
- **Change:** `specs.electric_continuous_power_kw`: 160 -> Variant split required: Long Range Ultra RWD 110 kW (Rear 110); Performance Ultra AWD 160 kW (Front 50 + Rear 110). Candidate 160 kW is not valid for the RWD Standard row.; scope `TECHNICAL_VALUE_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S005 — XPENG G9L Technische Daten & Preisliste (AT) PDF; sha256 `18624cfe41f1241b12745763e51245bd2ae60242e0874142806b2e8ae38ea2c7`; archive `b005_supplemental/005.bin`; locator Technische Daten & Preisliste_XPENG G9L — table columns Performance Ultra 6-seat / Long Range Ultra 7-seat / Performance Ultra 7-seat; field electric_continuous_power_kw
- **Consequences:** approval -> Variant-specific values apply only after the identity split and owner approval; original Standard row stays quarantined. Rejection -> Conflated row keeps ambiguous/wrong technical value. Risk: AWD variants receive 160 kW continuous; RWD Long Range receives 110 kW. Original Standard ID remains quarantined.
- **Depends on:** ID-G9L-QUARANTINE
- **Digests:** original_row_digest `06d4b7f90d05b1506bf0c15387fcd4960689da8a4f50eb12717e19425776e41d`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### TECH-G9L-WLTP-CONSUMPTION — READY_FOR_OWNER_DECISION — TECHNICAL_VALUE_CORRECTION
- **Vehicle:** XPeng G9L Standard (MY 2026, AT/DE) — `xpeng.g9l.standard.rwd.my2026.bev`; existing canonical `xpeng.g9l.2026-launch.rwd-long-range-ultra-7-seater.my2026.bev`
- **What the owner is approving:** Owner approves only the technical value correction described in proposed_changes. Owner does not approve production admission.
- **Change:** `specs.wltp_consumption_kwh_100km`: 21.1 -> Variant split required: Long Range Ultra RWD 21.1 kWh/100km; Performance Ultra AWD 22.5 kWh/100km. SQLite 22.5 matches AWD; JSON 21.1 matches RWD.; scope `TECHNICAL_VALUE_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S005 — XPENG G9L Technische Daten & Preisliste (AT) PDF; sha256 `18624cfe41f1241b12745763e51245bd2ae60242e0874142806b2e8ae38ea2c7`; archive `b005_supplemental/005.bin`; locator Technische Daten & Preisliste_XPENG G9L — table columns Performance Ultra 6-seat / Long Range Ultra 7-seat / Performance Ultra 7-seat; field wltp_consumption_kwh_100km
- **Consequences:** approval -> Variant-specific values apply only after the identity split and owner approval; original Standard row stays quarantined. Rejection -> Conflated row keeps ambiguous/wrong technical value. Risk: Correct WLTP value and provenance per official AT PDF; no single value on the conflated row.
- **Depends on:** ID-G9L-QUARANTINE
- **Digests:** original_row_digest `06d4b7f90d05b1506bf0c15387fcd4960689da8a4f50eb12717e19425776e41d`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### TECH-G9L-AT-OWN-WEIGHT — CONDITIONAL_DECISION — TECHNICAL_VALUE_CORRECTION
- **Vehicle:** XPeng G9L Standard (MY 2026, AT/DE) — `xpeng.g9l.standard.rwd.my2026.bev`
- **What the owner is approving:** Owner approves only the technical value correction described in proposed_changes. Owner does not approve production admission.
- **Change:** `specs.at_own_weight_kg`: 2725 -> Variant-specific OEM Leergewicht only: RWD 2700 kg without AHK / 2725 kg with AHK; 6-seat AWD 2760/2785; 7-seat AWD 2800/2825. Candidate 2725 applies only to RWD with AHK. This is an OEM Leergewicht field, not Austrian statutory Eigengewicht; keep AT own weight unresolved.; scope `TECHNICAL_VALUE_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S005 — XPENG G9L Technische Daten & Preisliste (AT) PDF; sha256 `18624cfe41f1241b12745763e51245bd2ae60242e0874142806b2e8ae38ea2c7`; archive `b005_supplemental/005.bin`; locator Technische Daten & Preisliste_XPENG G9L — table columns Performance Ultra 6-seat / Long Range Ultra 7-seat / Performance Ultra 7-seat; field at_own_weight_kg
- **Consequences:** approval -> Variant-specific values apply only after the identity split and owner approval; original Standard row stays quarantined. Rejection -> Conflated row keeps ambiguous/wrong technical value. Risk: AT own weight remains missing; admission stays blocked for AT. Need official Austrian CoC/registration Eigengewicht.
- **Depends on:** ID-G9L-QUARANTINE
- **Digests:** original_row_digest `06d4b7f90d05b1506bf0c15387fcd4960689da8a4f50eb12717e19425776e41d`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

#### TECH-G9L-GVW — READY_FOR_OWNER_DECISION — TECHNICAL_VALUE_CORRECTION
- **Vehicle:** XPeng G9L Standard (MY 2026, AT/DE) — `xpeng.g9l.standard.rwd.my2026.bev`; existing canonical `xpeng.g9l.2026-launch.rwd-long-range-ultra-7-seater.my2026.bev`
- **What the owner is approving:** Owner approves only the technical value correction described in proposed_changes. Owner does not approve production admission.
- **Change:** `specs.gross_vehicle_weight_kg`: 3400 -> Variant split: RWD Long Range 3300 kg; AWD Performance 6-seat 3360 kg; AWD Performance 7-seat 3400 kg. Candidate 3400 exact only for 7-seat AWD Performance Ultra.; scope `TECHNICAL_VALUE_CORRECTION_ONLY_NOT_PRODUCTION_ADMISSION`; approval status **PENDING**; production admission eligible **false**.
- **Evidence:** TERMINUS-B005-S005 — XPENG G9L Technische Daten & Preisliste (AT) PDF; sha256 `18624cfe41f1241b12745763e51245bd2ae60242e0874142806b2e8ae38ea2c7`; archive `b005_supplemental/005.bin`; locator Technische Daten & Preisliste_XPENG G9L — table columns Performance Ultra 6-seat / Long Range Ultra 7-seat / Performance Ultra 7-seat; field gross_vehicle_weight_kg
- **Consequences:** approval -> Variant-specific values apply only after the identity split and owner approval; original Standard row stays quarantined. Rejection -> Conflated row keeps ambiguous/wrong technical value. Risk: Correct GVW per variant; no universal 3400 on the conflated row.
- **Depends on:** ID-G9L-QUARANTINE
- **Digests:** original_row_digest `06d4b7f90d05b1506bf0c15387fcd4960689da8a4f50eb12717e19425776e41d`; proposed_final_row_digest null (DECISION_REQUIRES_MULTI_FIELD_OR_NESTED_ROW_APPLICATION_PLAN).

## 9. Non-actionable items

- Non-actionable or already-resolved decisions: **16** (ALREADY_RESOLVED=1, DUPLICATE_OBSERVATION=2, MISSING_EVIDENCE=10, RESEARCH_ONLY=3).
- Gap records reconciled: **75** (AT_OWN_WEIGHT_UNAVAILABLE=37, AT_PRICE_UNRESOLVED=17, TESLA_TECHNICAL_SOURCE_BLOCKED=8, UNRESOLVED_IDENTITY=13); unavailable source documents: **26**.
- Production admission ready: **0**. See `non_actionable_items.json`.

## 10. Published artifacts

- `data/research/terminus_b012/OWNER-DECISIONS-VALIDATED.md`
- `data/research/terminus_b012/owner_decisions_validated.json`
- `data/research/terminus_b012/decision_dependencies.json`
- `data/research/terminus_b012/source_completeness_audit.json`
- `data/research/terminus_b012/digest_reconciliation.json`
- `data/research/terminus_b012/market_eligibility_decisions.json`
- `data/research/terminus_b012/external_acquisition_reconciliation.json`
- `data/research/terminus_b012/non_actionable_items.json`
- `data/research/terminus_b012/SHA256SUMS`

---

## B012-R1 CORRECTIVE REVALIDATION UPDATE

- Corrective database reference: `2509e0d1a3cfb4868ae269d6069b2120a7ff02b4` (tree `8cd5d54c782688be2a23df39d327ec7e0e1fdd9e`), published on `fix/rosetta-europe-ii-terminus-b001`. Prior B011 reference: `d5fb8d31e25927d8f5f24462c081439fb3fc4e1e`.
- Configurations rechecked: **48** — unchanged **44**, changed **4**.
- Stale decisions found: **14** — repaired/reclassified: **14**. Remaining stale digests: **0**.
- Decision status counts after R1 (no automatic approvals): READY **72**, CONDITIONAL **24**, MISSING_EVIDENCE **10**, RESEARCH_ONLY **3**, DUPLICATE_OBSERVATION **2**, ALREADY_RESOLVED **1**; production admission ready **0**.
- Difference categories: unsupported statutory values cleared in 4 rows (13 fields: 8 Tesla cells + 5 XPENG G9L fields); TERMINUS-B011-STATUTORY-BOUNDARY quarantine notice added to 4 rows; identifier schema corrections in these 48 rows: 0; market applicability row changes: 0; technical specification corrections: 4 rows (2 spec assertions and 4 provenance entries removed).

### Changed rows and recalculated digests

| Configuration | Baseline digest (B012/B009–B011) | Corrective digest | What changed |
|---|---|---|---|
| `tesla.model-3.highland.long-range-rwd.bev` | `16f3b6f388b4a75b72bdd9ae7222721bc7891ec6324567feafad0fb24d509548` | `19c57407dec9c5963f8dd73776467dfa9c1b798bf89e0f7600d6b97bc967cc53` | `specs.at_own_weight_kg` → null, `specs.gross_vehicle_weight_kg` → null, `specs.wltp_consumption_kwh_100km` → null; quarantine notice `TERMINUS-B011-STATUTORY-BOUNDARY` appended |
| `tesla.model-3.highland.performance.bev` | `f9d1ac8726e44a3b02ae790a273624affa1357b995c2c8aff608d7bb1d007aa1` | `c59b814064c1c79777ae456949b57821812375c096952d91e01a241cdaa91e8b` | `specs.at_own_weight_kg` → null, `specs.gross_vehicle_weight_kg` → null, `specs.wltp_consumption_kwh_100km` → null; quarantine notice `TERMINUS-B011-STATUTORY-BOUNDARY` appended |
| `tesla.model-3.highland.standard-rwd.bev` | `f4ee034c5be9b49d4fb1c54a35cbada8f4ef9e702d83f3149555f56225c56283` | `9b5d5d12681c5eb9498449c31e0d428fe800b4b68e3827a2c00091ac8d53eb7a` | `specs.at_own_weight_kg` → null, `specs.gross_vehicle_weight_kg` → null; quarantine notice `TERMINUS-B011-STATUTORY-BOUNDARY` appended |
| `xpeng.g9l.standard.rwd.my2026.bev` | `06d4b7f90d05b1506bf0c15387fcd4960689da8a4f50eb12717e19425776e41d` | `274089b4fc19a7d2ff01f455ab8fed2d30aadd616d2688ae258ba94432803027` | `specs.at_own_weight_kg` → null, `specs.electric_continuous_power_kw` → null, `specs.gross_vehicle_weight_kg` → null, `specs.wltp_consumption_kwh_100km` → null, `specs.wltp_range_km` → null; quarantine notice `TERMINUS-B011-STATUTORY-BOUNDARY` appended; 2 spec assertion(s) dropped |

### Reclassified stale decisions (14; no automatic approval)

| Decision | Purpose | Status before → after | Reclassification | Corrective current value / effect |
|---|---|---|---|---|
| `ID-G9L-QUARANTINE` | QUARANTINE | READY_FOR_OWNER_DECISION → READY_FOR_OWNER_DECISION | RECLASSIFIED_READY_QUARANTINE_PRESERVATION_CONFIRMED | QUARANTINED in corrective reference HEAD with quarantine notices TERMINUS-B005-S005 and TERMINUS-B011-STATUTORY-BOUNDARY… |
| `ID-G9L-OBS-1152` | PRICE_CLASSIFICATION | READY_FOR_OWNER_DECISION → READY_FOR_OWNER_DECISION | RECLASSIFIED_READY_PRICE_CLASSIFICATION_OBSERVATION_UNCHANGED | 86600.0 |
| `TECH-TESLA-STANDARD-RWD-AT_OWN_WEIGHT_KG` | EXTERNAL_ACQUISITION | MISSING_EVIDENCE → MISSING_EVIDENCE | RECLASSIFIED_MISSING_EVIDENCE_CONFIRMED_CORRECTIVE_VALUES_CLEARED | null |
| `TECH-TESLA-STANDARD-RWD-GROSS_VEHICLE_WEIGHT_KG` | EXTERNAL_ACQUISITION | MISSING_EVIDENCE → MISSING_EVIDENCE | RECLASSIFIED_MISSING_EVIDENCE_CONFIRMED_CORRECTIVE_VALUES_CLEARED | null |
| `TECH-TESLA-LONG-RANGE-RWD-WLTP_CONSUMPTION_KWH_100KM` | EXTERNAL_ACQUISITION | MISSING_EVIDENCE → MISSING_EVIDENCE | RECLASSIFIED_MISSING_EVIDENCE_CONFIRMED_CORRECTIVE_VALUES_CLEARED | null |
| `TECH-TESLA-LONG-RANGE-RWD-AT_OWN_WEIGHT_KG` | EXTERNAL_ACQUISITION | MISSING_EVIDENCE → MISSING_EVIDENCE | RECLASSIFIED_MISSING_EVIDENCE_CONFIRMED_CORRECTIVE_VALUES_CLEARED | null |
| `TECH-TESLA-LONG-RANGE-RWD-GROSS_VEHICLE_WEIGHT_KG` | EXTERNAL_ACQUISITION | MISSING_EVIDENCE → MISSING_EVIDENCE | RECLASSIFIED_MISSING_EVIDENCE_CONFIRMED_CORRECTIVE_VALUES_CLEARED | null |
| `TECH-TESLA-PERFORMANCE-WLTP_CONSUMPTION_KWH_100KM` | EXTERNAL_ACQUISITION | MISSING_EVIDENCE → MISSING_EVIDENCE | RECLASSIFIED_MISSING_EVIDENCE_CONFIRMED_CORRECTIVE_VALUES_CLEARED | null |
| `TECH-TESLA-PERFORMANCE-AT_OWN_WEIGHT_KG` | EXTERNAL_ACQUISITION | MISSING_EVIDENCE → MISSING_EVIDENCE | RECLASSIFIED_MISSING_EVIDENCE_CONFIRMED_CORRECTIVE_VALUES_CLEARED | null |
| `TECH-TESLA-PERFORMANCE-GROSS_VEHICLE_WEIGHT_KG` | EXTERNAL_ACQUISITION | MISSING_EVIDENCE → MISSING_EVIDENCE | RECLASSIFIED_MISSING_EVIDENCE_CONFIRMED_CORRECTIVE_VALUES_CLEARED | null |
| `TECH-G9L-CONTINUOUS-POWER` | TECHNICAL_VALUE_CORRECTION | READY_FOR_OWNER_DECISION → READY_FOR_OWNER_DECISION | RECLASSIFIED_READY_TECHNICAL_VALUE_CORRECTION_ON_NULLED_ROW | null |
| `TECH-G9L-WLTP-CONSUMPTION` | TECHNICAL_VALUE_CORRECTION | READY_FOR_OWNER_DECISION → READY_FOR_OWNER_DECISION | RECLASSIFIED_READY_TECHNICAL_VALUE_CORRECTION_ON_NULLED_ROW | null |
| `TECH-G9L-AT-OWN-WEIGHT` | TECHNICAL_VALUE_CORRECTION | CONDITIONAL_DECISION → CONDITIONAL_DECISION | RECLASSIFIED_CONDITIONAL_OEM_LEERGEICHT_ONLY_ON_NULLED_ROW | null |
| `TECH-G9L-GVW` | TECHNICAL_VALUE_CORRECTION | READY_FOR_OWNER_DECISION → READY_FOR_OWNER_DECISION | RECLASSIFIED_READY_TECHNICAL_VALUE_CORRECTION_ON_NULLED_ROW | null |

- Tesla 8 decisions remain MISSING_EVIDENCE / EXTERNAL_ACQUISITION; their old unsupported candidate values were cleared by the corrective reference. Owner approval of quarantine/external acquisition is still PENDING; no value is accepted.
- XPeng G9L decisions: `ID-G9L-QUARANTINE` remains READY (quarantine/preserve ID only); `ID-G9L-OBS-1152` remains READY (price classification; AT observation 86,600 still present); three technical split/GVW decisions remain READY on the now-nulled row; `TECH-G9L-AT-OWN-WEIGHT` remains CONDITIONAL (OEM Leergewicht only, not statutory Eigengewicht). No variant was split or migrated.
- Draft reconciliation R1: 8 FreeBUF drafts vs 19 OpenCode drafts; 9 duplicate OpenCode drafts (7 exact + 2 smart families against 1 combined FreeBUF smart draft); 9 confirmed and 10 conditional unique request groups. Private consolidated index is outside Git at `C:/Users/Architekt/Documents/GitHub/Projects/_b002_cache/archive/private/TERMINUS-B012-R1-CONSOLIDATED-ACQUISITION-INDEX.md` (SHA-256 `9d80294e4da8bd122ed505399c9935e2bde5a8da82c383e4d68e342f9fd29f15`); no private correspondence was published.
