# Autobahn Gold II — Remaining Vehicles Evidence Dossiers & Owner-Supplied Document Requests (Milestone 2)

- **Work Order:** `CarAutopsy/carautopsy#212`
- **Register:** [gold-ii-evidence-register.json](./gold-ii-evidence-register.json)
- **Governance:** Zero unverified catalog promotions, zero authenticated access, zero bypass of HTTP `403` access controls, strict AT/DE market isolation. `VERIFIED_RETRIEVAL_AVAILABLE` stays `False`.

## 1. `renault.5.etech.52kwh-150`
- **Captured Authoritative Sources:**
  - AT: `https://www.renault.at/elektrofahrzeuge/r5-e-tech-electric/technische-daten.html` (`HTTP=200`, `UTC=2026-12-03T15:23:43Z`, `SHA256=9cd327a607b1dcf36fdcfbd46cf1c45201bc1fd40c68edecb9bfe4d1eb3ccfef`)
  - DE: `https://www.renault.de/elektromodelle/r5-e-tech-elektrisch-my26/technische-daten.html` (`HTTP=200`, `UTC=2026-12-03T15:23:44Z`, `SHA256=b072c79b92380f6687bbbf7d0fee17c291f01a04f6b0951457581a307c0d30ff`)
- **Primary Facts & Classifications:**
  - `identity.tvv`: `P01RBEA1CEAAG50400` (`PRIMARY_VERIFIED`, Renault DE MY26)
  - `performance.power_w`: `110000` (`PRIMARY_VERIFIED` peak)
  - `performance.electric_motor_continuous_power_w`: `null` (`UNKNOWN` — peak `110 kW` MUST NOT be substituted; requires UNECE R85 `P.2` from CoC / ASTRA TARGA after `#219` merges)
  - `dimensions.max_permissible_mass_kg`: `1865` (`PRIMARY_VERIFIED`)
  - `dimensions.mass_in_running_order_kg`: `1447` (DE Iconic, 75 kg driver) / `1456` (AT) (`PRIMARY_VERIFIED`); `dimensions.own_weight_kg`: `null` (`UNKNOWN` pending AT CoC `Eigengewicht`)
  - `energy.consumption_wh_km.wltp_combined`: `142` Wh/km (AT) / `144` Wh/km (DE, `417 km` WLTP range) (`PRIMARY_VERIFIED`)
  - `offers`: AT `Techno 150 PS comfort range` from `€32,690` / `Iconic Five` `€34,890` (`€29,075.00` excl. 20% VAT); DE `Evolution 150` from `€29,490` / `Iconic Five` `€32,990` (`€27,722.69` excl. 19% VAT) (`PRIMARY_VERIFIED`, strictly AT↔DE isolated)
- **Owner-Supplied Documents Needed:** Renault 5 E-Tech 52 kWh (`TVV P01RBEA1CEAAG50400`) CoC / AT Zulassungsschein Part I (field `P.2` 30-min UNECE R85 continuous power and field `G` AT statutory `Eigengewicht`).

## 2. `fiat.500e.hatch.42kwh`
- **Access Control Receipt:** Public automated requests to `fiat.at`, `fiat.de`, `media.stellantis.com/at-de/fiat`, and `media.stellantis.com/de-de/fiat` returned `HTTP 403 Forbidden`. Per governance policy, access restrictions were respected with zero bypass.
- **Classifications:** All missing statutory specs and dated AT/DE prices remain `UNKNOWN` (`at_tco_ready = false`, `de_tco_ready = false`).
- **Owner-Supplied Documents Needed:**
  1. Fiat 500e 42 kWh CoC / Typenschein / AT Zulassungsschein Part I (`P.2` continuous power, `G` AT statutory `Eigengewicht`, `F.1` GVW, WLTP `Wh/km`).
  2. Dated Fiat AT official Pricelist PDF.
  3. Dated Fiat DE official Pricelist PDF (or post-`#219`/`#220` ASTRA TARGA / ADEME local corroboration).

## 3. `tesla.model-3.highland.rwd-60`
- **Defect & Access Receipt:** `60,000,000 Wh` unit defect and `ev-database.org` `reference-only` values are quarantined under `#229` (`D-02`, zero guessed replacements). Automated `tesla.com` requests returned `HTTP 403 Forbidden` (respected with zero bypass).
- **Classifications:** Battery, 30-min `electric_motor_continuous_power_w`, AT `own_weight_kg` / `max_permissible_mass_kg`, WLTP `Wh/km`, and current AT/DE prices remain `UNKNOWN` (`quarantined`).
- **Owner-Supplied Documents Needed:**
  1. Tesla Model 3 Highland RWD 60 kWh CoC / AT Zulassungsschein Part I (exact battery `Wh`, `P.2` continuous power, `G` AT statutory `Eigengewicht`, `F.1` GVW, WLTP `Wh/km`).
  2. Dated Tesla Austria Configurator / Order-Agreement Price PDF.
  3. Dated Tesla Germany Configurator / Order-Agreement Price PDF.

## 4. `tesla.model-y.juniper.rwd-60`
- **Access Control Receipt:** Automated `tesla.com` requests returned `HTTP 403 Forbidden` (respected with zero bypass).
- **Classifications:** All missing model/statutory specs and AT/DE prices remain `UNKNOWN`.
- **Owner-Supplied Documents Needed:**
  1. Tesla Model Y Juniper RWD 60 kWh CoC / AT Zulassungsschein Part I (exact battery `Wh`, `P.2` continuous power, `G` AT statutory `Eigengewicht`, `F.1` GVW, WLTP `Wh/km`).
  2. Dated Tesla Austria Configurator / Order-Agreement Price PDF.
  3. Dated Tesla Germany Configurator / Order-Agreement Price PDF.

## 5. Additional Gaps on `kia.ev3.my27.air-long-range-fwd` & `vw.tiguan.2026.tdi-150`
- **`kia.ev3.my27.air-long-range-fwd`** (`#232`, distinct from MY2025 baseline `kia.ev3.my25.long-range-fwd`): AT CoC / Zulassungsschein Part I field `G` (`Eigengewicht`; brochure `Leergewicht` `1,810–2,030 kg` is not substituted) + dated Kia DE EV3 MY27 Air 81.4 kWh Pricelist PDF.
- **`vw.tiguan.2026.tdi-150` / `vw.tiguan.2027.tdi-150.de-trend`** (`#233`): Optional AT CoC `Eigengewicht` / Euro 6e sub-class and DE `CT1B4Z` `F.1` GVW; both AT ICE TCO and DE `KraftStG` tax already evaluate with primary-evidenced power, CO2, and displacement.
