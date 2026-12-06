# SOVEREIGN P0 — utilization matrix (deterministic scan, no research performed)

## MOTOR_ATLAS
- location: data/research/motor_atlas_mistral_b001..b015_20261203/04.json (+A11 mappings, review corrections)
- observations: 542
- at_bev: 61
- at_bev_priced: 38
- acceptance: UNVERIFIED by design; A11 shape-check only; RESEARCH_ONLY rights
- restrictions: OEM price lists forbid catalog activation; approximates are ANALYTICAL_CANDIDATE_UNVERIFIED, statutory_use_permitted=false
- engine_utilization: adapter gate via tco_adapter; the 15 accepted records draw identity/price/mass/WLTP/continuous from b003/b004/b005/b007/b013/b014 rows

## FIRST100
- location: data/research/first100/first100_family_ledger_20261205_v3.json
- observations: 152
- acceptance: fail-closed: 0 verified, 0 TCO-ready per ledger v3
- restrictions: RESEARCH_ONLY; retraction #153 peak-vs-continuous discipline applies
- engine_utilization: none direct; family-level only (no per-config fields)

## NEXUS_TRANSFERS
- location: data/research/intake/NEXUS_INTAKE_REGISTER_20261205.json (+closeout); payload bytes in fg-agent/nexus (datasets/, processed/)
- observations: 3
- acceptance: digest-transferred; payload bytes not committed in the engine repo
- restrictions: authorized transfers only; digest provenance
- engine_utilization: none direct

## ACCEPTED_CATALOGUE
- location: catalog/variants/*.json
- observations: 134
- accepted: 15
- acceptance: CONDITIONAL_SCENARIO (SENTINEL HOLD: publication blocked)
- restrictions: NOT_FOR_PUBLICATION; KDV 1k guard; AT pack VERIFIED gate G-01..G-25; DATA-RIGHTS clearance
- engine_utilization: bridge :8001 /coverage=15; scenario/finance/report consumed by trials + PRESSROOM

## COUNTRY_PACK_AT
- location: country-packs/AT/{taxes,defaults,incentives,inspections,sources}.yaml
- observations: 6
- acceptance: taxes 1.2.0-draft; defaults carry documented UNSOURCED_DEFAULT lines
- restrictions: BEV VERIFIED gate open; tariff/maintenance/insurance/tyres are UNSOURCED_DEFAULT (0.35 EUR/kWh etc.)
- engine_utilization: motor tax + operating-cost defaults consumed by every trial receipt

## AUDIT_RECEIPTS
- location: docs/roadworthy/qwen/*.md + docs/roadworthy/sentinel/* (field matrix, 125-entry register)
- observations: 6
- acceptance: batch-B 3/5 CONFIRMED + 2 CORRECTED (lifted); batch-C receipts re-derived; SENTINEL first-run artifacts preserved; HOLD stands
- restrictions: advisory; Qwen is reviewer, not authorizer
- engine_utilization: audit-driven fixes applied; matrix pending extractor cleanup

## TRIALS
- location: docs/trials/ROADWORTHY_*.md
- observations: 15
- acceptance: TRIAL/RESEARCH_UNVERIFIED/NOT_FOR_PUBLICATION
- restrictions: labels bind
- engine_utilization: engine receipts per variant

## Consumable without additional research
- at_tax_formula: bev_m1 progressive power/weight tiers (taxes.yaml) — consumed by all receipts
- at_prices_netto: documented netto rows for the 15 accepted variants (b003/b004/b005/b007/b013/b014) — consumed
- adac_datasheets: 14 sha256-verified captures covering the 15 accepted configurations — consumed
- audit_recomputations: SENTINEL motor-tax/TCO re-derivation machinery — consumed
- first100_ledgers: family-level triage only — NOT consumable per-config without re-fielding (research required)
- nexus_payloads: digests only — NOT consumable as primary evidence

## Unused accepted data
- atlas b003 Tier-1 siblings (R5/R4/Megane/Scenic trims) with documented netto+Dauerleistung — expansion suspended
- atlas b013/b014 priced rows beyond the accepted set (Q6, i5, i7, e-tron GT) — priced, continuous-power evidence absent
- EEA catalogue records (120) — 0 adapter-accepted; Eigengewicht guard
- 8 OeAMTC SOURCE_BENCHMARK rows (cent-exact ignition receipt) — pack calibration lane, not vehicle records

## DATA_GAP requests (assigned to separate research personnel)
- DG-alfa-romeo.junior.elettrica [alfa-romeo.junior.elettrica]: KDV 1967 Par.1k Eigengewicht equivalence (own_weight approximate)
- DG-audi.q4-etron.40-advanced [audi.q4-etron.40-advanced]: KDV 1967 Par.1k Eigengewicht equivalence (own_weight approximate)
- DG-bmw.ix1.xdrive30 [bmw.ix1.xdrive30]: KDV 1967 Par.1k Eigengewicht equivalence (own_weight approximate)
- DG-citroen.c3.etank.113-standard-you [citroen.c3.etank.113-standard-you]: KDV 1967 Par.1k Eigengewicht equivalence (own_weight approximate)
- DG-fiat.grande-panda.electro.la-prima [fiat.grande-panda.electro.la-prima]: KDV 1967 Par.1k Eigengewicht equivalence (own_weight approximate)
- DG-jeep.avenger.elettrica.longitude [jeep.avenger.elettrica.longitude]: KDV 1967 Par.1k Eigengewicht equivalence (own_weight approximate)
- DG-kia.ev3.standard-range-air [kia.ev3.standard-range-air]: KDV 1967 Par.1k Eigengewicht equivalence (own_weight approximate)
- DG-peugeot.2008.etank.156-style [peugeot.2008.etank.156-style]: KDV 1967 Par.1k Eigengewicht equivalence (own_weight approximate)
- DG-peugeot.208.etank.156-gt-exclusive [peugeot.208.etank.156-gt-exclusive]: KDV 1967 Par.1k Eigengewicht equivalence (own_weight approximate)
- DG-renault.5.etech.52kwh-150 [renault.5.etech.52kwh-150]: KDV 1967 Par.1k Eigengewicht equivalence (own_weight approximate)
- DG-renault.megane.etech.220-long-range-techno [renault.megane.etech.220-long-range-techno]: KDV 1967 Par.1k Eigengewicht equivalence (own_weight approximate)
- DG-renault.r4.etech.150-techno [renault.r4.etech.150-techno]: KDV 1967 Par.1k Eigengewicht equivalence (own_weight approximate)
- DG-renault.scenic.etech.220-long-range-iconic [renault.scenic.etech.220-long-range-iconic]: KDV 1967 Par.1k Eigengewicht equivalence (own_weight approximate)
- DG-tesla.model-y.hinterradantrieb.rwd [tesla.model-y.hinterradantrieb.rwd]: KDV 1967 Par.1k Eigengewicht equivalence (own_weight approximate)
- DG-volkswagen.id3.neo.79-style [volkswagen.id3.neo.79-style]: KDV 1967 Par.1k Eigengewicht equivalence (own_weight approximate)
- DG-scenic-battery [renault.scenic.etech.220-long-range-iconic]: usable battery capacity unresolved (datasheet gross 87,0/-; record 89,000 usable)
- DG-g01-g25 [*]: AT pack VERIFIED gate G-01..G-25 (#280 unmerged)
- DG-finance-audit [*]: finance-correctness recomputation (loan/lease math) missing from SENTINEL
- DG-timestamps [*]: split retrieved_at vs generated_utc across evidence artifacts
