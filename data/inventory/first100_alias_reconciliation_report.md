# FIRST100 Family Alias Reconciliation Report (`OC-ALIAS-RECON`)

- **Generated At**: `2026-12-07`
- **Track**: `OC-ALIAS-RECON` (OpenCode)
- **Target Families Evaluated**: **12**
- **Resolved via Verified Alias (`RESOLVED_VIA_ALIAS`)**: **12** families (**17** concrete configurations)
- **Unpopulated (`UNPOPULATED_KEEP_GAP`)**: **0** families
- **Inventory Family Gaps Before / After Alias Reconciliation**: **31** -> **31**

## 1. Per-Family Alias Reconciliation Matrix

| Canonical Family | Ledger Make -> Canonical Make | Naive Slug -> Canonical Model Slug | Status | Matched Configs | Reconciled `config_id`s |
|---|---|---|---|---:|---|
| **BYD Seal U / Seal U DM-i** | `BYD` -> `BYD` (`byd`) | `seal-u-seal-u-dm-i` -> `seal-u-dm-i` | `RESOLVED_VIA_ALIAS` | 2 | `byd.seal-u-dm-i-boost-comfort-design-awd.standard.phev`, `byd.seal-u-dm-i.standard.phev` |
| **BYD Shark** | `BYD` -> `BYD` (`byd`) | `shark` -> `shark-dmo` | `RESOLVED_VIA_ALIAS` | 1 | `byd.shark-dmo.standard.phev` |
| **Ford Puma** | `Ford` -> `Ford` (`ford`) | `puma` -> `puma-gen-e-bx726` | `RESOLVED_VIA_ALIAS` | 1 | `ford.puma-gen-e-bx726.standard.fwd.bev` |
| **Ford Tourneo Courier / E-Tourneo Courier** | `Ford` -> `Ford` (`ford`) | `tourneo-courier-e-tourneo-courier` -> `e-tourneo-courier-v769-m1-passenger` | `RESOLVED_VIA_ALIAS` | 1 | `ford.e-tourneo-courier-v769-m1-passenger.standard.fwd.bev` |
| **JAECOO 8** | `JAECOO` -> `JAECOO` (`jaecoo`) | `8` -> `8-plug-in-hybrid-shs-awd` | `RESOLVED_VIA_ALIAS` | 1 | `jaecoo.8.phev.awd.phev` |
| **MG HS** | `MG` -> `MG` (`mg`) | `hs` -> `hs-phev-comfort-luxury` | `RESOLVED_VIA_ALIAS` | 1 | `mg.hs-phev-comfort-luxury.standard.phev` |
| **MG ZS** | `MG` -> `MG` (`mg`) | `zs` -> `zs-hybrid-select-comfort-luxury` | `RESOLVED_VIA_ALIAS` | 1 | `mg.zs-hybrid-select-comfort-luxury.standard.hev` |
| **MG4 EV** | `MG4` -> `MG` (`mg`) | `ev` -> `mg4-ev-urban` | `RESOLVED_VIA_ALIAS` | 3 | `mg.mg4-ev-urban.comfort-long-range.unknown`, `mg.mg4-ev-urban.comfort-standard-range.unknown`, `mg.mg4-ev-urban.luxury-design-edition.bev` |
| **MGS5 EV** | `MGS5` -> `MG` (`mg`) | `ev` -> `mgs5-ev` | `RESOLVED_VIA_ALIAS` | 3 | `mg.mgs5-ev.comfort-long-range.bev`, `mg.mgs5-ev.comfort-standard-range.bev`, `mg.mgs5-ev.luxury-long-range.bev` |
| **OMODA 5** | `OMODA` -> `OMODA` (`omoda`) | `5` -> `5-hybrid-shs` | `RESOLVED_VIA_ALIAS` | 1 | `omoda.5-hybrid-shs-comfort-premium.standard.hev` |
| **OMODA 7** | `OMODA` -> `OMODA` (`omoda`) | `7` -> `7-plug-in-hybrid-shs` | `RESOLVED_VIA_ALIAS` | 1 | `omoda.7.phev-4x2.fwd.phev` |
| **OMODA 9** | `OMODA` -> `OMODA` (`omoda`) | `9` -> `9-plug-in-hybrid-shs-awd` | `RESOLVED_VIA_ALIAS` | 1 | `omoda.9.phev.awd.phev` |

## 2. Reconciled Configuration Evidence Details

| Canonical Family | `config_id` | Make | Model | Variant | Powertrain | Completeness | AT Price (EUR) | Identifiers | Provenance |
|---|---|---|---|---|---|---:|---|---:|---|
| BYD Seal U / Seal U DM-i | `byd.seal-u-dm-i-boost-comfort-design-awd.standard.phev` | BYD | Seal U DM-i (Boost / Comfort / Design AWD) | Standard | PHEV | 20 | 29990.00 | 0 | `195:G12-HYB-04` |
| BYD Seal U / Seal U DM-i | `byd.seal-u-dm-i.standard.phev` | BYD | Seal U DM-i | Standard | PHEV | 20 | 37500.00 | 0 | `193:G10-BYD-010` |
| BYD Shark | `byd.shark-dmo.standard.phev` | BYD | Shark (DMO) | Standard | PHEV | 20 | 59940.00 | 0 | `193:G10-BYD-013` |
| Ford Puma | `ford.puma-gen-e-bx726.standard.fwd.bev` | Ford | Puma Gen-E (BX726) | Standard | BEV | 60 | 25790.00 | 0 | `219:G24-FRD-003`, `220:G24-FRD-003` |
| Ford Tourneo Courier / E-Tourneo Courier | `ford.e-tourneo-courier-v769-m1-passenger.standard.fwd.bev` | Ford | E-Tourneo Courier (V769, M1 Passenger) | Standard | BEV | 35 | — | 0 | `219:G24-FRD-006`, `220:G24-FRD-006` |
| JAECOO 8 | `jaecoo.8.phev.awd.phev` | JAECOO | 8 | PHEV | PHEV | 10 | — | 0 | `NEXUS-299:RED_DRAGON_CH_TG_1JC201` |
| MG HS | `mg.hs-phev-comfort-luxury.standard.phev` | MG | HS PHEV (Comfort / Luxury) | Standard | PHEV | 70 | 31990.00 | 0 | `195:G12-HYB-03`, `R-INT-010:a9d9208:mg-europe-b001:DRAGON_MG_HS_PHEV` |
| MG ZS | `mg.zs-hybrid-select-comfort-luxury.standard.hev` | MG | ZS Hybrid+ (Select / Comfort / Luxury) | Standard | HEV | 70 | 19990.00 | 0 | `195:G12-HYB-02` |
| MG4 EV | `mg.mg4-ev-urban.comfort-long-range.unknown` | MG | MG4 EV Urban | Comfort Long Range | — | 80 | — | 0 | `195:NX-195-3`, `R-INT-010:a9d9208:mg-europe-b001:DRAGON_MG_MG4URBAN_LONG` |
| MG4 EV | `mg.mg4-ev-urban.comfort-standard-range.unknown` | MG | MG4 EV Urban | Comfort Standard Range | — | 90 | 19990.00 | 0 | `195:NX-195-2`, `R-INT-010:a9d9208:mg-europe-b001:DRAGON_MG_MG4URBAN_STD` |
| MG4 EV | `mg.mg4-ev-urban.luxury-design-edition.bev` | MG | MG4 EV Urban | Luxury / Design Edition | BEV | 90 | — | 0 | `195:NX-195-4`, `R-INT-010:a9d9208:mg-europe-b001:DRAGON_MG_MG4URBAN_LUX` |
| MGS5 EV | `mg.mgs5-ev.comfort-long-range.bev` | MG | MGS5 EV | Comfort Long Range | BEV | 65 | — | 0 | `195:NX-195-6`, `R-INT-010:a9d9208:mg-europe-b001:DRAGON_MG_MGS5EV_CORE` |
| MGS5 EV | `mg.mgs5-ev.comfort-standard-range.bev` | MG | MGS5 EV | Comfort Standard Range | BEV | 75 | 28990.00 | 0 | `195:NX-195-5`, `R-INT-010:a9d9208:mg-europe-b001:DRAGON_MG_MGS5EV_CORE` |
| MGS5 EV | `mg.mgs5-ev.luxury-long-range.bev` | MG | MGS5 EV | Luxury Long Range | BEV | 65 | — | 0 | `195:NX-195-7`, `R-INT-010:a9d9208:mg-europe-b001:DRAGON_MG_MGS5EV_CORE` |
| OMODA 5 | `omoda.5-hybrid-shs-comfort-premium.standard.hev` | OMODA | 5 Hybrid SHS (Comfort / Premium) | Standard | HEV | 35 | — | 0 | `195:G12-HYB-07` |
| OMODA 7 | `omoda.7.phev-4x2.fwd.phev` | OMODA | 7 | PHEV 4x2 | PHEV | 10 | — | 0 | `NEXUS-299:RED_DRAGON_CH_TG_1OG102` |
| OMODA 9 | `omoda.9.phev.awd.phev` | OMODA | 9 | PHEV | PHEV | 10 | — | 0 | `NEXUS-299:RED_DRAGON_CH_TG_1OG101`, `NEXUS-299:RED_DRAGON_CH_TG_AXB782`, `NEXUS-299:RED_DRAGON_CH_TG_AXB789` |

## 3. Root-Cause Diagnosis per Family

- **BYD Seal U / Seal U DM-i** (`RESOLVED_VIA_ALIAS`): Compound ledger family name 'BYD Seal U / Seal U DM-i' slugifies to 'seal-u-seal-u-dm-i', whereas ingested NEXUS #193/#195 records use model slugs 'seal-u-dm-i' and 'seal-u-dm-i-boost-comfort-design-awd'.
- **BYD Shark** (`RESOLVED_VIA_ALIAS`): Ledger family 'BYD Shark' slugifies to 'shark', whereas ingested NEXUS #193 record (193:G10-BYD-013) includes the platform suffix 'Shark (DMO)' -> model_slug 'shark-dmo'.
- **Ford Puma** (`RESOLVED_VIA_ALIAS`): Ledger family 'Ford Puma' slugifies to 'puma', whereas ingested NEXUS #219/#220 records (G24-FRD-003) include generation/chassis code 'Puma Gen-E (BX726)' -> model_slug 'puma-gen-e-bx726'.
- **Ford Tourneo Courier / E-Tourneo Courier** (`RESOLVED_VIA_ALIAS`): Compound ledger family 'Ford Tourneo Courier / E-Tourneo Courier' slugifies to 'tourneo-courier-e-tourneo-courier', whereas ingested NEXUS #219/#220 records (G24-FRD-006) use 'E-Tourneo Courier (V769, M1 Passenger)' -> model_slug 'e-tourneo-courier-v769-m1-passenger'.
- **JAECOO 8** (`RESOLVED_VIA_ALIAS`): Ledger family 'JAECOO 8' slugifies to model_slug '8', whereas MODEL_ALIASES and NEXUS #193/#299 normalize JAECOO 8 to model_slug '8-plug-in-hybrid-shs-awd'.
- **MG HS** (`RESOLVED_VIA_ALIAS`): Ledger family 'MG HS' slugifies to 'hs', whereas ingested NEXUS #195 record (195:G12-HYB-03) embeds powertrain and trim in the model field 'HS PHEV (Comfort / Luxury)' -> model_slug 'hs-phev-comfort-luxury'.
- **MG ZS** (`RESOLVED_VIA_ALIAS`): Ledger family 'MG ZS' slugifies to 'zs', whereas ingested NEXUS #195 record (195:G12-HYB-02) embeds powertrain and trim in the model field 'ZS Hybrid+ (Select / Comfort / Luxury)' -> model_slug 'zs-hybrid-select-comfort-luxury'.
- **MG4 EV** (`RESOLVED_VIA_ALIAS`): Splitting 'MG4 EV' on first whitespace in consolidate_vehicle_inventory.py treated 'MG4' as the make (make_slug='mg4', model_slug='ev'), whereas all MG4 configurations are stored under make='MG' (make_slug='mg') and model_slug='mg4-ev-urban'.
- **MGS5 EV** (`RESOLVED_VIA_ALIAS`): Splitting 'MGS5 EV' on first whitespace in consolidate_vehicle_inventory.py treated 'MGS5' as the make (make_slug='mgs5', model_slug='ev'), whereas all MGS5 EV configurations are stored under make='MG' (make_slug='mg') and model_slug='mgs5-ev'.
- **OMODA 5** (`RESOLVED_VIA_ALIAS`): Ledger family 'OMODA 5' slugifies to model_slug '5', whereas ingested NEXUS #193/#195 records use '5 Hybrid SHS' ('5-hybrid-shs') and '5 Hybrid SHS (Comfort / Premium)' ('5-hybrid-shs-comfort-premium').
- **OMODA 7** (`RESOLVED_VIA_ALIAS`): Ledger family 'OMODA 7' slugifies to model_slug '7', whereas MODEL_ALIASES and NEXUS #193/#299 normalize OMODA 7 to model_slug '7-plug-in-hybrid-shs'.
- **OMODA 9** (`RESOLVED_VIA_ALIAS`): Ledger family 'OMODA 9' slugifies to model_slug '9', whereas MODEL_ALIASES and NEXUS #193/#299 normalize OMODA 9 to model_slug '9-plug-in-hybrid-shs-awd'.
