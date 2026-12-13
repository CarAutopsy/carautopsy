# OPERATION ROSETTA R-INT-018 - Vetted research ingestion

- Inputs: RESEARCH_VETTED_2026-12-12.json (170 rows; 133 ACCEPT, 18 HOLD, 19 REJECT).
- Primary (canonical): 75. Secondary (staged): 58.
- Enrichments: 19. New records: 1. Staged items: 58.
- Configs with ACCEPT rows: 20.

## Skipped rows

- HOLD: 18 (listed in vetting_note; not ingested).
- REJECT: 19 (not ingested).

## Staged / blocked

- byd.atto-2.active.bev: continuous_power_kw (adac) staged, not canonical.
- byd.atto-2.active.bev: curb_weight_kg (adac) staged, not canonical.
- byd.atto-2.active.bev: drivetrain (adac) staged, not canonical.
- byd.atto-2.active.bev: gross_vehicle_weight_kg (adac) staged, not canonical.
- byd.atto-2.active.bev: peak_power_kw (adac) staged, not canonical.
- byd.atto-2.active.bev: wltp_consumption_kwh_100km (adac) staged, not canonical.
- byd.atto-2.active.bev: wltp_range_km (adac) staged, not canonical.
- byd.dolphin-surf.active-30-kwh.bev: battery_usable_kwh (adac) staged, not canonical.
- byd.dolphin-surf.active-30-kwh.bev: continuous_power_kw (adac) staged, not canonical.
- byd.dolphin-surf.active-30-kwh.bev: curb_weight_kg (adac) staged, not canonical.
- byd.dolphin-surf.active-30-kwh.bev: drivetrain (adac) staged, not canonical.
- byd.dolphin-surf.active-30-kwh.bev: gross_vehicle_weight_kg (adac) staged, not canonical.
- byd.dolphin-surf.active-30-kwh.bev: peak_power_kw (adac) staged, not canonical.
- byd.dolphin-surf.active-30-kwh.bev: wltp_consumption_kwh_100km (adac) staged, not canonical.
- byd.dolphin-surf.active-30-kwh.bev: wltp_range_km (adac) staged, not canonical.
- byd.dolphin-surf.boost-comfort-43-2-kwh.bev: curb_weight_kg (adac) staged, not canonical.
- byd.dolphin.eu-2026.comfort-60-4-kwh.fwd.bev: battery_usable_kwh (oeamtc) staged, not canonical.
- byd.dolphin.eu-2026.comfort-60-4-kwh.fwd.bev: drivetrain (oeamtc) staged, not canonical.
- byd.dolphin.eu-2026.comfort-60-4-kwh.fwd.bev: peak_power_kw (oeamtc) staged, not canonical.
- byd.dolphin.eu-2026.comfort-60-4-kwh.fwd.bev: wltp_range_km (oeamtc) staged, not canonical.
- byd.dolphin.eu-2026.design-60-4-kwh.fwd.bev: battery_usable_kwh (adac) staged, not canonical.
- byd.dolphin.eu-2026.design-60-4-kwh.fwd.bev: continuous_power_kw (adac) staged, not canonical.
- byd.dolphin.eu-2026.design-60-4-kwh.fwd.bev: curb_weight_kg (adac) staged, not canonical.
- byd.dolphin.eu-2026.design-60-4-kwh.fwd.bev: drivetrain (adac) staged, not canonical.
- byd.dolphin.eu-2026.design-60-4-kwh.fwd.bev: gross_vehicle_weight_kg (adac) staged, not canonical.
- byd.dolphin.eu-2026.design-60-4-kwh.fwd.bev: peak_power_kw (adac) staged, not canonical.
- byd.dolphin.eu-2026.design-60-4-kwh.fwd.bev: wltp_consumption_kwh_100km (adac) staged, not canonical.
- byd.dolphin.eu-2026.design-60-4-kwh.fwd.bev: wltp_range_km (adac) staged, not canonical.
- byd.seal.eu-2026.comfort-rwd-82-5-kwh-lfp.bev: battery_usable_kwh (adac) staged, not canonical.
- byd.seal.eu-2026.comfort-rwd-82-5-kwh-lfp.bev: curb_weight_kg (adac) staged, not canonical.
- byd.seal.eu-2026.comfort-rwd-82-5-kwh-lfp.bev: drivetrain (adac) staged, not canonical.
- byd.seal.eu-2026.comfort-rwd-82-5-kwh-lfp.bev: gross_vehicle_weight_kg (adac) staged, not canonical.
- byd.seal.eu-2026.design-rwd-230-kw-82-5-kwh-lfp.bev: battery_usable_kwh (oeamtc) staged, not canonical.
- byd.seal.eu-2026.design-rwd-230-kw-82-5-kwh-lfp.bev: curb_weight_kg (adac) staged, not canonical.
- byd.sealion-7.eu-2026.comfort-rwd.bev: battery_usable_kwh (adac) staged, not canonical.
- byd.sealion-7.eu-2026.comfort-rwd.bev: curb_weight_kg (adac) staged, not canonical.
- byd.sealion-7.eu-2026.comfort-rwd.bev: drivetrain (adac) staged, not canonical.
- byd.sealion-7.eu-2026.comfort-rwd.bev: gross_vehicle_weight_kg (adac) staged, not canonical.
- byd.sealion-7.eu-2026.comfort-rwd.bev: peak_power_kw (adac) staged, not canonical.
- byd.sealion-7.eu-2026.excellence-awd.bev: continuous_power_kw (adac) staged, not canonical.
- byd.sealion-7.eu-2026.excellence-awd.bev: drivetrain (adac) staged, not canonical.
- byd.sealion-7.eu-2026.excellence-awd.bev: peak_power_kw (adac) staged, not canonical.
- byd.sealion-7.eu-2026.excellence-awd.bev: wltp_consumption_kwh_100km (adac) staged, not canonical.
- byd.sealion-7.eu-2026.excellence-awd.bev: wltp_range_km (adac) staged, not canonical.
- byd.tang.standard.bev: battery_usable_kwh (oeamtc) staged, not canonical.
- byd.tang.standard.bev: curb_weight_kg (oeamtc) staged, not canonical.
- byd.tang.standard.bev: drivetrain (adac) staged, not canonical.
- byd.tang.standard.bev: gross_vehicle_weight_kg (oeamtc) staged, not canonical.
- byd.tang.standard.bev: peak_power_kw (oeamtc) staged, not canonical.
- byd.tang.standard.bev: wltp_range_km (oeamtc) staged, not canonical.
- jaecoo.5.bev.bev: battery_usable_kwh (adac) staged, not canonical.
- jaecoo.5.bev.bev: curb_weight_kg (adac) staged, not canonical.
- jaecoo.5.bev.bev: drivetrain (adac) staged, not canonical.
- jaecoo.5.bev.bev: gross_vehicle_weight_kg (adac) staged, not canonical.
- jaecoo.5.bev.bev: peak_power_kw (adac) staged, not canonical.
- jaecoo.5.bev.bev: wltp_range_km (adac) staged, not canonical.
- xpeng.p7.original-2023-2024.wing-edition.awd.bev: drivetrain (adac) staged, not canonical.
- xpeng.p7.original-2023-2024.wing-edition.awd.bev: peak_power_kw (adac) staged, not canonical.

