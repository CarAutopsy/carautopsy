# OPERATION ROADWORTHY — Chore 5: Operating Cost Inputs Classification (Austria)

- Method: classification of existing in-repo evidence ONLY (reuse before retrieval); grounded in `docs/operations/AT_TAX_PACK_GAP_REGISTER_2026-12-05.{md,json}` (G-01…G-25), `country-packs/AT/{taxes,defaults,inspections}.yaml`, `docs/evidence/at-tax-pack/retained-2026-12-05/`, engine run `docs/roadworthy/engine_runs/scenario_r5_techno150_5y15000.json`.
- Classes per mission: ACCEPTED_EVIDENCE / RESEARCH_ONLY / STATUTORY_DRAFT / USER_ASSUMPTION / UNKNOWN.
- Rule honored: no estimate is disguised as verified fact; assumptions enter only via supported engine interfaces and stay labeled.

| Cost input | Class | Value basis | Evidence |
|---|---|---|---|
| Manufacturer list price (net, excl. VAT) | ACCEPTED_EVIDENCE (record-scoped, `verified` tier) | 27,241.67 € netto / 32,690 € brutto, NoVA 0%, price_date 2026-11-04 | AT-R5-PL via b003 [10] + evidence artifact ROADWORTHY-R5-AT-001; UPE non-binding limitation recorded |
| NoVA | STATUTORY_DRAFT (pack draft) | 0 € for BEV (exemption) | country-packs/AT/taxes.yaml `nova.exemptions: [bev, fcev]`; BMF bmf-nova-steuersatz.html; engine line `nova 0.00 STATUTORY` |
| Motor-related insurance tax (motorbezogene Versicherungssteuer) | STATUTORY_DRAFT (pack draft) | 1,168.20 € over 5 y (BEV: power path 78 kW − 45 kW deduction + weight path 1,524 kg − 900 kg) | taxes.yaml bev_m1 tiers; BMF retained page (−900 kg, min 200 kg, tiers confirmed); engine line `motor_tax 1,168.20 STATUTORY` |
| § 57a inspection SCHEDULE | STATUTORY (sourced) | statutory intervals from RIS | inspections.yaml `at-kfg-57a` (RIS); engine emits inspection_due_dates |
| § 57a inspection COSTS | UNSOURCED_DEFAULT → class UNKNOWN (owner-accepted) | 60.30 / 94.00 / 157.32 €; re-inspection 15 € owner-accepted 2026-12-04 | gap register G-11–G-14 |
| Electricity tariff (grid supply, home) | USER_ASSUMPTION (mission) + UNSOURCED_DEFAULT (pack) | mission assumption 0.25 €/kWh has NO supported engine interface; pack default 0.35 €/kWh governs engine output (class UNSOURCED_DEFAULT); E-Control retained pages document 22–28 ct/kWh band | gap register G-01/G-10; engine line `energy 4,541.25 UNSOURCED_DEFAULT` (uses real-world 17.3 kWh/100 km × 0.35 €/kWh) |
| Sensitivity of the €0.25/kWh mission assumption | DOCUMENTED SENSITIVITY (not engine output) | 75,000 km × 0.173 kWh/km × (0.35 − 0.25) €/kWh = **−1,297.50 €** vs pack default | arithmetic shown explicitly; requires supported scenario interface + owner sign-off before any engine use |
| Workplace charging | UNKNOWN | no accepted evidence; engine/energy E1 offline contract exists, no observations | docs/product/ENERGY_PROVIDER_OFFLINE_CONTRACT.md |
| Public AC / DC charging | UNKNOWN | no accepted tariff evidence (E1 licences open) | same |
| Comprehensive + liability insurance premium | UNKNOWN (proxy UNSOURCED_DEFAULT) | pack `insurance_proxy.bev_annual_eur: 900` is an unsourced proxy; engine line `insurance 4,500.00 UNSOURCED_DEFAULT` | gap register G-06 |
| Scheduled maintenance | UNKNOWN (proxy UNSOURCED_DEFAULT) | pack `maintenance.bev_annual_eur: 150`; engine line `maintenance 750.00 UNSOURCED_DEFAULT` | gap register G-04 |
| Tyres + replacement intervals | UNKNOWN (proxy UNSOURCED_DEFAULT) | pack 30,000 km / 800 €; engine line `tyres 2,000.00 UNSOURCED_DEFAULT` | gap register G-02/G-03 |
| Residual value / depreciation | UNKNOWN | engine has NO depreciation line (TCO = statutory + operating); finance module takes `resale_cents` as an explicit scenario input; OD-B owner decision pending | D01/D02 register item 8; finance demo used 40% resale as a LABELED scenario assumption |
| Financing / leasing offers | SYNTHETIC (by design) | zero real offers exist (S028); finance engine outputs `ILLUSTRATIVE — NOT A BINDING QUOTATION`; demo inputs (down payment, 5.99% rate, 60 mo, lease rental) are LABELED scenario assumptions | engine/finance; S028; `docs/roadworthy/engine_runs/finance_*.json` |
| Vehicle mass (own weight) | RESEARCH_ONLY → APPROXIMATE (analytical candidate) | 1,524 kg = documented range lower bound + ADAC corroboration; KDV 1967 §1k equivalence open | cross-source-reconciliation-design.md guard; evidence artifact |
| Vehicle mass (max permissible) | ACCEPTED_EVIDENCE (record-scoped `verified`) | 1,920 kg GVW (AT price list; ADAC 1,524+396 cross-check) | AT-R5-PL |
| Continuous motor power (30 min) | ACCEPTED_EVIDENCE (record-scoped `verified`) | 78 kW Dauerleistung (AT price list) + ADAC "nach Fahrzeugschein 78 kW" | AT-R5-PL + ADAC at6481; retraction #153 honored |
| Real-world consumption | RESEARCH_ONLY → APPROXIMATE | 17.3 kWh/100 km ADAC Ecotest (incl. charging losses, single test vehicle) | ADAC-AT6481 |
| WLTP consumption | ACCEPTED_EVIDENCE (record-scoped `verified`) | 14.2 kWh/100 km combined | AT-R5-PL |

## Register of missing inputs blocking publication-grade output

1. Electricity tariff methodology (G-01) — E-Control observed value + owner sign-off; supported scenario interface for tariff override.
2. Insurance premium statistics (G-06/G-07) — club/market data outside the four allowed authorities → owner decision.
3. Maintenance/tyre AT statistics (G-02–G-05, G-11–G-13) — owner decisions.
4. Residual value basis (OD-B) — engine-lane product decision.
5. Real offers for financing/leasing (S028) — market data acquisition.
6. KDV 1967 §1k Eigengewicht equivalence — statutory determination for VERIFIED status of mass fields.
7. ICE/HEV net-price NoVA basis owner ruling #135/#138 — blocks ICE lanes only, not BEVs.
