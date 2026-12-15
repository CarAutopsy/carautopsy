# Configuration-Level TCO Readiness Matrix (R-INT-009)

Total configurations evaluated: **1763**
- **By segment:** `{'European commercial': 1569, 'Historical research': 183, 'Non-European research': 11}`
- **By readiness tier:** `{'NON_EU_OR_HISTORICAL_RESEARCH': 194, 'PARTIAL_MISSING_STATUTORY_FIELDS': 1137, 'TCO_READY_AT': 100, 'TCO_READY_AT_AND_DE': 77, 'TCO_READY_DE': 255}`
- **TCO-ready configurations by powertrain:** `{'BEV': 277, 'HEV': 26, 'ICE': 2, 'ICE Diesel': 39, 'ICE Petrol': 88}`

## Sample Ready & Blocked Configurations

| Config ID | Segment | Tier | AT Ready | DE Ready | Missing AT | Missing DE |
|---|---|---|---|---|---|---|
| `kia.ev3.sv.air-standard-range.suv.my2027.bev` | European commercial | `TCO_READY_AT_AND_DE` | True | True | — | — |
| `renault.r5.techno-150-ps-comfort-range.fwd.my2026.bev` | European commercial | `TCO_READY_AT_AND_DE` | True | True | — | — |
| `renault.scenic.i.iconic-220-long-range.suv.my2026.bev` | European commercial | `TCO_READY_AT` | True | False | — | de_eur_price |
| `skoda.elroq.60.bev` | European commercial | `TCO_READY_AT_AND_DE` | True | True | — | — |
| `skoda.elroq.85.bev` | European commercial | `TCO_READY_AT_AND_DE` | True | True | — | — |
| `tesla.model-3.highland.standard-rwd.bev` | European commercial | `TCO_READY_AT_AND_DE` | True | True | — | — |
| `tesla.model-y.juniper.standard-rwd.bev` | European commercial | `TCO_READY_AT_AND_DE` | True | True | — | — |
| `volkswagen.id-3.neo-e3.style-79-kwh.hatchback.my2026.bev` | European commercial | `TCO_READY_AT` | True | False | — | de_eur_price |
| `xpeng.g6.oct-2026-facelift.rwd-long-range.bev` | European commercial | `TCO_READY_DE` | False | True | electric_continuous_power_kw | — |
| `xpeng.p7-plus.oct-2026.rwd-long-range.bev` | European commercial | `TCO_READY_DE` | False | True | electric_continuous_power_kw | — |
| `audi.a1.sportback-25-tfsi-95-5-gang-my26.fwd.my2026.ice-petrol` | European commercial | `TCO_READY_DE` | False | True | purchase_price_excl_vat_eur | — |
| `audi.a1.sportback-25-tfsi-95-s-tronic-my26.fwd.my2026.ice-petrol` | European commercial | `TCO_READY_DE` | False | True | purchase_price_excl_vat_eur | — |
| `audi.a1.sportback-30-tfsi-116-6-gang-my26.fwd.my2026.ice-petrol` | European commercial | `TCO_READY_DE` | False | True | purchase_price_excl_vat_eur | — |
| `audi.a1.sportback-30-tfsi-116-s-tronic-my26.fwd.my2026.ice-petrol` | European commercial | `TCO_READY_DE` | False | True | purchase_price_excl_vat_eur | — |
| `audi.a1.sportback-35-tfsi-150-s-tronic-my26.fwd.my2026.ice-petrol` | European commercial | `TCO_READY_DE` | False | True | purchase_price_excl_vat_eur | — |
| `audi.a1.sportback-40-tfsi-207-s-tronic-my26.fwd.my2026.ice-petrol` | European commercial | `TCO_READY_DE` | False | True | purchase_price_excl_vat_eur | — |
| `audi.a3-sportback.benzin-110-kw-150-ps-schaltgetriebe.fwd.ice-petrol` | European commercial | `TCO_READY_DE` | False | True | at_eur_price | — |
| `audi.a6-avant.benzin-mild-hybrid-270-kw-367-ps-automatik-quattro.awd.ice-petrol` | European commercial | `TCO_READY_DE` | False | True | purchase_price_excl_vat_eur | — |
| `audi.a6-avant.diesel-mild-hybrid-150-kw-204-ps-automatik-quattro.awd.ice-diesel` | European commercial | `TCO_READY_DE` | False | True | purchase_price_excl_vat_eur | — |
| `audi.a6-avant.diesel-mild-hybrid-220-kw-299-ps-automatik-quattro.awd.ice-diesel` | European commercial | `TCO_READY_DE` | False | True | purchase_price_excl_vat_eur | — |
| `audi.q2.30-tdi-85-kw-116-ps-6-gang-schaltgetriebe-fwd-my2025.my2025.ice-diesel` | European commercial | `TCO_READY_DE` | False | True | purchase_price_excl_vat_eur | — |
| `audi.q2.30-tfsi-85-kw-116-ps-6-gang-schaltgetriebe-fwd-my2025.my2025.ice-petrol` | European commercial | `TCO_READY_DE` | False | True | purchase_price_excl_vat_eur | — |
| `audi.q2.35-tdi-110-kw-150-ps-s-tronic-7-gang-fwd-my2025.my2025.ice-diesel` | European commercial | `TCO_READY_DE` | False | True | purchase_price_excl_vat_eur | — |
| `audi.q2.35-tdi-quattro-110-kw-150-ps-s-tronic-7-gang-awd-my2025.my2025.ice-diesel` | European commercial | `TCO_READY_DE` | False | True | purchase_price_excl_vat_eur | — |
| `audi.q2.35-tfsi-110-kw-150-ps-6-gang-schaltgetriebe-fwd-my2025.my2025.ice-petrol` | European commercial | `TCO_READY_DE` | False | True | purchase_price_excl_vat_eur | — |
| `audi.q2.35-tfsi-110-kw-150-ps-s-tronic-7-gang-fwd-my2025.my2025.ice-petrol` | European commercial | `TCO_READY_DE` | False | True | purchase_price_excl_vat_eur | — |
| `audi.q2.40-tfsi-quattro-140-kw-190-ps-s-tronic-7-gang-awd-my2025.my2025.ice-petrol` | European commercial | `TCO_READY_DE` | False | True | purchase_price_excl_vat_eur | — |
| `audi.q2.s-tfsi-quattro-221-kw-300-ps-s-tronic-7-gang-awd-my2025.my2025.ice-petrol` | European commercial | `TCO_READY_DE` | False | True | purchase_price_excl_vat_eur | — |
| `audi.q7.diesel-mild-hybrid-180-kw-245-ps-automatik-quattro.awd.ice-diesel` | European commercial | `TCO_READY_DE` | False | True | purchase_price_excl_vat_eur | — |
| `audi.q7.diesel-mild-hybrid-220-kw-299-ps-automatik-quattro.awd.ice-diesel` | European commercial | `TCO_READY_DE` | False | True | purchase_price_excl_vat_eur | — |
| `bmw.1er.120-125-kw-170-ps-7-gang-steptronic.ice-petrol` | European commercial | `TCO_READY_DE` | False | True | purchase_price_excl_vat_eur | — |
| `bmw.4-series.420i-coup-g22-lci-135-kw-184-ps-at-antriebstyp-benzin-ohne-48v-label.rwd.my2025.ice-petrol` | European commercial | `TCO_READY_DE` | False | True | at_eur_price | — |
| `bmw.5-series.520i-153-kw-208-ps-8-gang-steptronic.ice-petrol` | European commercial | `TCO_READY_DE` | False | True | purchase_price_excl_vat_eur | — |
| `bmw.i4.edrive35-gran-coup-210-kw-286-ps.rwd.my2026.bev` | European commercial | `TCO_READY_AT` | True | False | — | de_eur_price |
| `bmw.i4.edrive40-gran-coup-250-kw-340-ps.rwd.my2026.bev` | European commercial | `TCO_READY_AT` | True | False | — | de_eur_price |
| `bmw.i4.m60-xdrive-gran-coup-442-kw-601-ps-nachfolger-des-m50.awd.my2026.bev` | European commercial | `TCO_READY_AT` | True | False | — | de_eur_price |
| `bmw.i4.xdrive40-gran-coup-295-kw-401-ps-blockzuordnung-aus-leistung-antrieb.awd.my2026.bev` | European commercial | `TCO_READY_AT` | True | False | — | de_eur_price |
| `bmw.i5.edrive40-250-kw-340-ps-at.bev` | European commercial | `TCO_READY_AT` | True | False | — | de_eur_price |
| `bmw.i5.m60-xdrive-442-kw-601-ps-at.awd.bev` | European commercial | `TCO_READY_AT` | True | False | — | de_eur_price |
| `bmw.i5.xdrive40-290-kw-394-ps-at.awd.bev` | European commercial | `TCO_READY_AT` | True | False | — | de_eur_price |
