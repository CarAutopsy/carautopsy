# DACH-008 German Availability Coverage

Deterministic evidence-first German availability census for 220 new BEV configurations.
No production DB changes. No identity/price/spec invention. Unverified availability is not confirmed.

## Summary

- targets_total: 220
- rows_total: 220
- unique_config_ids: 220
- sorted_by_config_id: True
- existing_de_pair_records_count: 223
- overlap_with_existing_de_pair_records: 0
- evidence_index_items: 6
- rows_with_evidence: 6
- rows_unconfirmed: 214

## Class counts

- AT_EXCLUSIVE: 0
- DISCONTINUED: 0
- EQUIVALENT_LOCAL: 0
- IMPORT_ONLY: 0
- OFFICIAL_NEW: 6
- UNCONFIRMED: 214

## First 30 outcomes (sorted by config_id)

| # | config_id | ca_id | status | match_basis | evidence |
|---:|---|---|---|---|---|
| 1 | abarth.500e.cabrio-elettrica-42-2-kwh.bev | ca.3df3be2fffcb | UNCONFIRMED | no_identity_match | No identity-matched DE evidence found in local/recovered sources; no official local offer/equivalence/discontinuation/import/exclusivity evidence for this exact config. |
| 2 | abarth.500e.hatchback-elettrica-42-2-kwh.bev | ca.304fb553210b | UNCONFIRMED | no_identity_match | No identity-matched DE evidence found in local/recovered sources; no official local offer/equivalence/discontinuation/import/exclusivity evidence for this exact config. |
| 3 | abarth.500e.turismo-cabrio-elettrica-42-2-kwh.bev | ca.f32308bbe1ec | UNCONFIRMED | no_identity_match | No identity-matched DE evidence found in local/recovered sources; no official local offer/equivalence/discontinuation/import/exclusivity evidence for this exact config. |
| 4 | abarth.500e.turismo-hatchback-elettrica-42-2-kwh.bev | ca.bdfce65a5c64 | UNCONFIRMED | no_identity_match | No identity-matched DE evidence found in local/recovered sources; no official local offer/equivalence/discontinuation/import/exclusivity evidence for this exact config. |
| 5 | abarth.600e.competizione-elettrica-54-kwh.bev | ca.29aef98114d6 | UNCONFIRMED | no_identity_match | No identity-matched DE evidence found in local/recovered sources; no official local offer/equivalence/discontinuation/import/exclusivity evidence for this exact config. |
| 6 | abarth.600e.turismo-elettrica-54-kwh.bev | ca.fd5bd8f44dfd | UNCONFIRMED | no_identity_match | No identity-matched DE evidence found in local/recovered sources; no official local offer/equivalence/discontinuation/import/exclusivity evidence for this exact config. |
| 7 | alpine.a290-gt-gt-performance-gts.standard.fwd.bev | ca.c4396fb359bf | UNCONFIRMED | no_identity_match | No identity-matched DE evidence found in local/recovered sources; no official local offer/equivalence/discontinuation/import/exclusivity evidence for this exact config. |
| 8 | audi.a6.avant-e-tron-performance.bev | ca.85bc0eed975c | UNCONFIRMED | no_identity_match | No identity-matched DE evidence found in local/recovered sources; no official local offer/equivalence/discontinuation/import/exclusivity evidence for this exact config. |
| 9 | audi.e-tron-gt.elektro-370-kw-503-ps-automatik-quattro.awd.bev | ca.fd90614f7ca1 | UNCONFIRMED | no_identity_match | No identity-matched DE evidence found in local/recovered sources; no official local offer/equivalence/discontinuation/import/exclusivity evidence for this exact config. |
| 10 | audi.q4-e-tron.elektro-150-kw-204-ps-automatik-heckantrieb.rwd.bev | ca.d4a0e93cec73 | UNCONFIRMED | no_identity_match | No identity-matched DE evidence found in local/recovered sources; no official local offer/equivalence/discontinuation/import/exclusivity evidence for this exact config. |
| 11 | audi.q4-e-tron.elektro-210-kw-286-ps-automatik-heckantrieb.rwd.bev | ca.03f8524b243b | UNCONFIRMED | no_identity_match | No identity-matched DE evidence found in local/recovered sources; no official local offer/equivalence/discontinuation/import/exclusivity evidence for this exact config. |
| 12 | audi.q4-e-tron.elektro-220-kw-299-ps-automatik-quattro.awd.bev | ca.864d278b1bea | UNCONFIRMED | no_identity_match | No identity-matched DE evidence found in local/recovered sources; no official local offer/equivalence/discontinuation/import/exclusivity evidence for this exact config. |
| 13 | audi.q4-e-tron.elektro-250-kw-340-ps-automatik-quattro.awd.bev | ca.a9a65ff4d945 | UNCONFIRMED | no_identity_match | No identity-matched DE evidence found in local/recovered sources; no official local offer/equivalence/discontinuation/import/exclusivity evidence for this exact config. |
| 14 | audi.q6-e-tron.elektro-185-kw-252-ps-automatik-heckantrieb.rwd.bev | ca.fb8cc78257c7 | UNCONFIRMED | no_identity_match | No identity-matched DE evidence found in local/recovered sources; no official local offer/equivalence/discontinuation/import/exclusivity evidence for this exact config. |
| 15 | audi.q6-e-tron.elektro-225-kw-306-ps-automatik-heckantrieb.rwd.bev | ca.f17b1084d09b | UNCONFIRMED | no_identity_match | No identity-matched DE evidence found in local/recovered sources; no official local offer/equivalence/discontinuation/import/exclusivity evidence for this exact config. |
| 16 | audi.q6-e-tron.elektro-315-kw-428-ps-automatik-quattro.awd.bev | ca.e1bcf04920c2 | UNCONFIRMED | no_identity_match | No identity-matched DE evidence found in local/recovered sources; no official local offer/equivalence/discontinuation/import/exclusivity evidence for this exact config. |
| 17 | bmw.i4.edrive35-gran-coup-210-kw-286-ps.rwd.my2026.bev | ca.93d433e8bd07 | OFFICIAL_NEW | exact_identity_match:make=BMW,model_tokens=i4,power_ps=286,power_kw=210,battery_kwh~67.1,drivetrain=RWD | https://www.bmw.de/content/dam/bmw/marketDE/bmw_de/preisliste-bmw4er-grancoupe.pdf.coredownload.inline.pdf |
| 18 | bmw.i4.edrive40-gran-coup-250-kw-340-ps.rwd.my2026.bev | ca.3e94b5f80d03 | OFFICIAL_NEW | exact_identity_match:make=BMW,model_tokens=i4,power_ps=340,power_kw=250,battery_kwh~81.3,drivetrain=RWD | https://www.bmw.de/content/dam/bmw/marketDE/bmw_de/preisliste-bmw4er-grancoupe.pdf.coredownload.inline.pdf |
| 19 | bmw.i4.m60-xdrive-gran-coup-442-kw-601-ps-nachfolger-des-m50.awd.my2026.bev | ca.614661d3d44a | OFFICIAL_NEW | exact_identity_match:make=BMW,model_tokens=i4,power_ps=601,power_kw=442,battery_kwh~81.1,drivetrain=AWD | https://www.bmw.de/content/dam/bmw/marketDE/bmw_de/preisliste-bmw4er-grancoupe.pdf.coredownload.inline.pdf |
| 20 | bmw.i4.xdrive40-gran-coup-295-kw-401-ps-blockzuordnung-aus-leistung-antrieb.awd.my2026.bev | ca.60a6a176e605 | OFFICIAL_NEW | exact_identity_match:make=BMW,model_tokens=i4,power_ps=401,power_kw=295,battery_kwh~81.3,drivetrain=AWD | https://www.bmw.de/content/dam/bmw/marketDE/bmw_de/preisliste-bmw4er-grancoupe.pdf.coredownload.inline.pdf |
| 21 | bmw.i5.edrive40-250-kw-340-ps-at.bev | ca.316d8e90103a | UNCONFIRMED | no_identity_match | No identity-matched DE evidence found in local/recovered sources; no official local offer/equivalence/discontinuation/import/exclusivity evidence for this exact config. |
| 22 | bmw.i5.m60-xdrive-442-kw-601-ps-at.awd.bev | ca.a71f652e34a0 | UNCONFIRMED | no_identity_match | No identity-matched DE evidence found in local/recovered sources; no official local offer/equivalence/discontinuation/import/exclusivity evidence for this exact config. |
| 23 | bmw.i5.xdrive40-290-kw-394-ps-at.awd.bev | ca.d02d128e34c3 | UNCONFIRMED | no_identity_match | No identity-matched DE evidence found in local/recovered sources; no official local offer/equivalence/discontinuation/import/exclusivity evidence for this exact config. |
| 24 | bmw.i7.50-xdrive-335-kw-455-ps-at.awd.bev | ca.4bb89dd6c447 | UNCONFIRMED | no_identity_match | No identity-matched DE evidence found in local/recovered sources; no official local offer/equivalence/discontinuation/import/exclusivity evidence for this exact config. |
| 25 | bmw.i7.60-xdrive-400-kw-544-ps-at.awd.bev | ca.8af758822afd | UNCONFIRMED | no_identity_match | No identity-matched DE evidence found in local/recovered sources; no official local offer/equivalence/discontinuation/import/exclusivity evidence for this exact config. |
| 26 | bmw.i7.m70-xdrive-500-kw-680-ps-at.awd.bev | ca.0c7f7fe76d38 | UNCONFIRMED | no_identity_match | No identity-matched DE evidence found in local/recovered sources; no official local offer/equivalence/discontinuation/import/exclusivity evidence for this exact config. |
| 27 | bmw.ix2.edrive20-bev-150-kw-204-ps-65-2-kwh-1-gang-fwd.bev | ca.9f19460ef11d | UNCONFIRMED | no_identity_match | No identity-matched DE evidence found in local/recovered sources; no official local offer/equivalence/discontinuation/import/exclusivity evidence for this exact config. |
| 28 | bmw.ix2.xdrive30-bev-225-kw-306-ps-nenn-230-kw-boost-65-kwh-1-gang-awd.bev | ca.892a3ca2a1a1 | UNCONFIRMED | no_identity_match | No identity-matched DE evidence found in local/recovered sources; no official local offer/equivalence/discontinuation/import/exclusivity evidence for this exact config. |
| 29 | bmw.ix3-40-sdrive-neue-klasse-na5-my2026.standard.rwd.bev | ca.44d78bd37ecf | UNCONFIRMED | no_identity_match | No identity-matched DE evidence found in local/recovered sources; no official local offer/equivalence/discontinuation/import/exclusivity evidence for this exact config. |
| 30 | bmw.ix3-40-xdrive-neue-klasse-na5-order-code-21hr-my2026.standard.awd.bev | ca.1b8cd024bd21 | UNCONFIRMED | no_identity_match | No identity-matched DE evidence found in local/recovered sources; no official local offer/equivalence/discontinuation/import/exclusivity evidence for this exact config. |

## Contract

- Required keys per row: ca_id, config_id, market, status, evidence, match_basis, reason, technical_missing, review_state
- status is one of six approved availability classes (UNASSESSED not used)
- OFFICIAL_NEW requires recovered official source bytes/hash + exact identity match + applicable date/locator evidence

