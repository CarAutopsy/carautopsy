# A29 — GOLD Six-Vehicle Per-Market Readiness Matrix (`AT` & `DE`)

**Work Order:** `CarAutopsy/carautopsy#212` | **Evaluated:** `2026-12-03` | **Gate `VERIFIED_RETRIEVAL_AVAILABLE`:** `False`
**GOLD Manifest Binding (#243):** `PENDING_PR_243_MERGE` (`expected_sha256=b10be17f31e9...`) | **AT Tax Pack:** `1.2.0-draft` (`draft`) | **DE Tax Pack:** `draft`

| Variant ID | Mkt | Snapshot Claim (Tech/Price/Tax) | Dynamic Verified (Tech/Price/Tax) | Stale | Publication | Primary Blockers |
|---|---|---|---|---|---|---|
| `kia.ev3.my27.air-long-range-fwd` | `AT` | `PARTIAL/READY/BLOCKED` | `UNVERIFIED_SNAPSHOT_ONLY/UNVERIFIED_SNAPSHOT_ONLY/BLOCKED` | `fresh` | `BLOCKED` | AT dimensions.own_weight_kg (KDV 1967 § 1k CoC actual mass / Zulassungsschein Feld G) |
| `kia.ev3.my27.air-long-range-fwd` | `DE` | `READY/READY/READY` | `UNVERIFIED_SNAPSHOT_ONLY/UNVERIFIED_SNAPSHOT_ONLY/BLOCKED_TAX_PACK_DRAFT` | `fresh` | `BLOCKED` | Owner publication promotion / PR merge gate (#232, VERIFIED_RETRIEVAL_AVAILABLE=False) |
| `vw.tiguan.2026.tdi-150` | `AT` | `READY/PARTIAL/READY` | `UNVERIFIED_SNAPSHOT_ONLY/UNVERIFIED_SNAPSHOT_ONLY/BLOCKED_TAX_PACK_DRAFT` | `fresh` | `BLOCKED` | Optional raw pre-NoVA net invoice (derived EUR 33,800 base labelled UNSOURCED_DEFAULT (no live source)); Owner publication promotion gate (#233) |
| `vw.tiguan.2027.tdi-150.de-trend` | `DE` | `PARTIAL/READY/READY` | `UNVERIFIED_SNAPSHOT_ONLY/UNVERIFIED_SNAPSHOT_ONLY/BLOCKED_TAX_PACK_DRAFT` | `fresh` | `BLOCKED` | DE CT1B4Z F.1 max_permissible_mass_kg isolated UNKNOWN (not needed for DE Diesel KraftStG); Owner publication promotion gate |
| `renault.5.etech.52kwh-150` | `AT` | `PARTIAL/READY/BLOCKED` | `UNVERIFIED_SNAPSHOT_ONLY/UNVERIFIED_SNAPSHOT_ONLY/BLOCKED` | `fresh` | `BLOCKED` | AT dimensions.own_weight_kg (KDV 1967 § 1k CoC / Zulassungsschein Feld G) |
| `renault.5.etech.52kwh-150` | `DE` | `READY/READY/READY` | `UNVERIFIED_SNAPSHOT_ONLY/UNVERIFIED_SNAPSHOT_ONLY/BLOCKED_TAX_PACK_DRAFT` | `fresh` | `BLOCKED` | Owner promotion of RDW 1,920 kg GVW + publication gate |
| `fiat.500e.hatch.42kwh` | `AT` | `PARTIAL/BLOCKED/BLOCKED` | `UNVERIFIED_SNAPSHOT_ONLY/BLOCKED/BLOCKED` | `fresh` | `BLOCKED` | Dated AT Fiat pricelist (fiat.at HTTP 403); AT dimensions.own_weight_kg |
| `fiat.500e.hatch.42kwh` | `DE` | `READY/BLOCKED/READY` | `UNVERIFIED_SNAPSHOT_ONLY/BLOCKED/BLOCKED_TAX_PACK_DRAFT` | `fresh` | `BLOCKED` | Dated DE Fiat pricelist (fiat.de HTTP 403) |
| `tesla.model-3.highland.rwd-60` | `AT` | `BLOCKED/BLOCKED/BLOCKED` | `BLOCKED/BLOCKED/BLOCKED` | `fresh` | `BLOCKED` | energy.battery_usable_wh (#229 quarantine); Dated AT Tesla price (tesla.com HTTP 403); AT dimensions.own_weight_kg |
| `tesla.model-3.highland.rwd-60` | `DE` | `BLOCKED/BLOCKED/BLOCKED` | `BLOCKED/BLOCKED/BLOCKED` | `fresh` | `BLOCKED` | energy.battery_usable_wh (#229 quarantine); Dated DE Tesla price (tesla.com HTTP 403) |
| `tesla.model-y.juniper.rwd-60` | `AT` | `BLOCKED/BLOCKED/BLOCKED` | `BLOCKED/BLOCKED/BLOCKED` | `fresh` | `BLOCKED` | energy.battery_usable_wh; Dated AT Tesla price (tesla.com HTTP 403); AT dimensions.own_weight_kg |
| `tesla.model-y.juniper.rwd-60` | `DE` | `BLOCKED/BLOCKED/BLOCKED` | `BLOCKED/BLOCKED/BLOCKED` | `fresh` | `BLOCKED` | energy.battery_usable_wh; Dated DE Tesla price (tesla.com HTTP 403) |
