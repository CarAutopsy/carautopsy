# Cross-Reconciliation Register (JANUS × SENTINEL) — CROSS-01..CROSS-12

Integration HEAD: `11ee8fdc91aa153703ba54528b44be9e66f1b0fa`

| ID | Finding | Classification | Evidence / location |
|---|---|---|---|
| CROSS-01 | Austrian NoVA 2026 M1 regime (91 g/km deduction, divisor 5, max 80%, malus €80/g above 155, €350 deduction) | ALREADY_IMPLEMENTED | `country-packs/AT/taxes.yaml` nova.annual_rules.2026; `engine/countries/at.py` nova |
| CROSS-02 | German BEV exemption (eligible registration through 2030-12-31, 10-year duration, expiry ≤ 2035-12-31) | ALREADY_IMPLEMENTED | `country-packs/DE/taxes.yaml` kraftstg.electric_exemption |
| CROSS-03 | Austrian zero-emission company-car benefit (2027: 0.375% max €180/mo; from 2028: 0.625% max €300/mo) | REGULATORY_VERIFICATION_REQUIRED | Not implemented; research marks as unsourced/unverified. Source: ris.bka.gv.at/eli/bgbl/II/2026/272. Do not implement without verified applicability. |
| CROSS-04 | Austrian motor-related insurance tax payment-frequency surcharges | REGULATORY_VERIFICATION_REQUIRED | Historical payment-frequency surcharges apply only to pre-2020-09 registrations; post-2020-09 registrations are not subject to them. Current implementation does not apply them universally. Applicability must be verified by registration date before any change. Continuous rated power + Eigengewicht requirements preserved for BEV. Source: BMF motorbezogene Versicherungssteuer. |
| CROSS-05 | Provenance adversarial (unauthorized supersession, transitive retraction, cyclic deps, caller-controlled labels, forged auth) | TEST_MISSING | Governance in `engine/field_provenance.py`; targeted regression tests to be added (none found for cyclic deps / forged hash). |
| CROSS-06 | Financial usability (electricity without battery capacity, operating without price, customer price, financing/leasing, partial results, energy-only) | TEST_MISSING | Engine fails closed on missing components (no zero substitution). Partial-cost presentation guard to be verified in PRESSROOM. |
| CROSS-07 | Scenario identity & reproducibility binding all calculation inputs | REPAIR_REQUIRED | `engine_service._calculate_scenario` returns no stable scenario identity; scenario_id currently None. Whitespace/key-order canonicalization needed (reuse catalogue revision approach). RFC 8785 not claimed. |
| CROSS-08 | Catalogue revision content-sensitivity | ALREADY_IMPLEMENTED | `apps/api/engine_service.py` `_load_catalogue`; tests `tests/test_catalogue_revision.py` (3 passed). |
| CROSS-09 | Canonical identity resolution (Tesla unresolved) | REPAIR_REQUIRED | `scripts/canonical_config_resolution.py`; `data/inventory/tesla_identity_mapping_matrix.json` (34 records, 0 matches). Blocker: drivetrain null in catalogue, model-year coverage gaps. |
| CROSS-10 | Runtime configuration (hardcoded engine URL) | ALREADY_IMPLEMENTED | `apps/web/src/lib/engine.ts` uses explicit `CARAUTOPSY_ENGINE_URL`; fail-closed. |
| CROSS-11 | Renault 5 adapter provenance (offers.0.country/currency) | ALREADY_IMPLEMENTED | `scripts/tco_adapter.py` (offer-inherent metadata auto-verified); `tests/test_roadworthy_readiness.py` (8 passed). |
| CROSS-12 | ROADWORTHY 100 recovery & reproduction | ALREADY_IMPLEMENTED | `scripts/audit_roadworthy_100.py`, `data/inventory/roadworthy_100_audit.json` (75 configs, 79 pairs, 75 accepted, 71 unique, 62 public, 13 mixed, 4 blocked). |

Owner-only merges remain binding. No architectural rewrite performed.
