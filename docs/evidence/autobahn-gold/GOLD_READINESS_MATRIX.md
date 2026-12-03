# A29 — GOLD Six-Vehicle Per-Market Readiness Matrix (`AT` & `DE`)

**Work Order:** `CarAutopsy/carautopsy#212` | **Verification Gate:** `VERIFIED_RETRIEVAL_AVAILABLE=False`

| Variant ID | Market | Technical | Price | Tax | Publication | Primary Blockers |
|---|---|---|---|---|---|---|
| `kia.ev3.my27.air-long-range-fwd` | `AT` | `PARTIAL` | `READY` | `BLOCKED` | `BLOCKED` | AT dimensions.own_weight_kg (KDV 1967 § 1k CoC actual mass / Zulassungsschein Feld G) |
| `kia.ev3.my27.air-long-range-fwd` | `DE` | `READY` | `READY` | `READY` | `BLOCKED` | Owner publication promotion / PR merge gate (#232, VERIFIED_RETRIEVAL_AVAILABLE=False) |
| `vw.tiguan.2026.tdi-150` | `AT` | `READY` | `PARTIAL` | `READY` | `BLOCKED` | Optional raw pre-NoVA net invoice (derived EUR 33,800 base labelled MARKET_ESTIMATE); Owner publication promotion gate (#233) |
| `vw.tiguan.2027.tdi-150.de-trend` | `DE` | `PARTIAL` | `READY` | `READY` | `BLOCKED` | DE CT1B4Z F.1 max_permissible_mass_kg isolated UNKNOWN (not needed for DE Diesel KraftStG); Owner publication promotion gate |
| `renault.5.etech.52kwh-150` | `AT` | `PARTIAL` | `READY` | `BLOCKED` | `BLOCKED` | AT dimensions.own_weight_kg (KDV 1967 § 1k CoC / Zulassungsschein Feld G) |
| `renault.5.etech.52kwh-150` | `DE` | `READY` | `READY` | `READY` | `BLOCKED` | Owner promotion of RDW 1,920 kg GVW + publication gate |
| `fiat.500e.hatch.42kwh` | `AT` | `PARTIAL` | `BLOCKED` | `BLOCKED` | `BLOCKED` | Dated AT Fiat pricelist (fiat.at HTTP 403); AT dimensions.own_weight_kg |
| `fiat.500e.hatch.42kwh` | `DE` | `READY` | `BLOCKED` | `READY` | `BLOCKED` | Dated DE Fiat pricelist (fiat.de HTTP 403) |
| `tesla.model-3.highland.rwd-60` | `AT` | `BLOCKED` | `BLOCKED` | `BLOCKED` | `BLOCKED` | energy.battery_usable_wh (#229 quarantine); Dated AT Tesla price (tesla.com HTTP 403); AT dimensions.own_weight_kg |
| `tesla.model-3.highland.rwd-60` | `DE` | `BLOCKED` | `BLOCKED` | `BLOCKED` | `BLOCKED` | energy.battery_usable_wh (#229 quarantine); Dated DE Tesla price (tesla.com HTTP 403) |
| `tesla.model-y.juniper.rwd-60` | `AT` | `BLOCKED` | `BLOCKED` | `BLOCKED` | `BLOCKED` | energy.battery_usable_wh; Dated AT Tesla price (tesla.com HTTP 403); AT dimensions.own_weight_kg |
| `tesla.model-y.juniper.rwd-60` | `DE` | `BLOCKED` | `BLOCKED` | `BLOCKED` | `BLOCKED` | energy.battery_usable_wh; Dated DE Tesla price (tesla.com HTTP 403) |
