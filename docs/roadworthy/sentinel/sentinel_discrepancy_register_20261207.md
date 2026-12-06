# SENTINEL discrepancy register (2026-12-07)

## renault.5.etech.52kwh-150
- energy.battery_usable_wh: UNKNOWN_UNDOCUMENTED (current=52000, source=None)
- energy.battery_gross_wh: UNKNOWN_UNDOCUMENTED (current=55200, source=None)
- energy.consumption_wh_km.wltp_combined: DISCREPANCY (current=142, source=Verbrauch pro 100 km lt. Hersteller (WLTP) 14,8 kWh E 15,2 kWh E)
- energy.consumption_wh_km.real_world: DISCREPANCY (current=173, source=Ecotest Verbrauch/Reichweite 17,3 kWh/100km / 345 km)
- warranty.battery_years/battery_km: DISCREPANCY (current=[8, 160000], source=Garantie/garantierte Kapazität 8 Jahre bzw. 160.000 km/70 % Position der Ladeklappe Fahrerseite Kotflügel)
- engine.motor_tax_5y: DISCREPANCY (current=None, source=progressive taxes.yaml bev_m1: 31.35 EUR/month x 60)
- engine.tco_total_5y: DISCREPANCY (current=None, source=energy 173x75000x0.35=4.54; fixed 1450.0; +tax None -> 1454.54)
- engine.finance_cash: DISCREPANCY (current=MISSING, source=None)
- engine.finance_loan: DISCREPANCY (current=MISSING, source=None)
- engine.finance_lease: DISCREPANCY (current=MISSING, source=None)

## renault.scenic.etech.220-long-range-iconic
- energy.battery_usable_wh: UNKNOWN_UNDOCUMENTED (current=89000, source=None)
- energy.battery_gross_wh: UNKNOWN_UNDOCUMENTED (current=None, source=None)
- energy.consumption_wh_km.wltp_combined: DISCREPANCY (current=176, source=Verbrauch pro 100 km (WLTP) 17,6 kWh)
- energy.consumption_wh_km.real_world: DISCREPANCY (current=206, source=Autotest-Verbrauch 20,7 kWh/100 km Bedienung 2,5)
- warranty.*: UNKNOWN_UNDOCUMENTED (current=[8, None], source=None)
- engine.motor_tax_5y: DISCREPANCY (current=None, source=progressive taxes.yaml bev_m1: 41.80 EUR/month x 60)
- engine.tco_total_5y: DISCREPANCY (current=None, source=energy 206x75000x0.35=5.41; fixed 1450.0; +tax None -> 1455.41)
- engine.finance_cash: DISCREPANCY (current=MISSING, source=None)
- engine.finance_loan: DISCREPANCY (current=MISSING, source=None)
- engine.finance_lease: DISCREPANCY (current=MISSING, source=None)

## kia.ev3.standard-range-air
- performance.electric_motor_peak_power_w: UNKNOWN_UNDOCUMENTED (current=150000, source=None)
- performance.electric_motor_continuous_power_w: UNKNOWN_UNDOCUMENTED (current=50000, source=None)
- performance.drive: DISCREPANCY (current=fwd, source=e-Motor Long Range 195/265 81,4 AWD - Allradantrieb 0 0% bis zu 572 € 49.040,-)
- energy.battery_usable_wh: UNKNOWN_UNDOCUMENTED (current=58300, source=None)
- energy.battery_gross_wh: UNKNOWN_UNDOCUMENTED (current=None, source=None)
- energy.consumption_wh_km.wltp_combined: UNKNOWN_UNDOCUMENTED (current=149, source=None)
- energy.consumption_wh_km.real_world: UNKNOWN_UNDOCUMENTED (current=171, source=None)
- dimensions.own_weight_kg: UNKNOWN_UNDOCUMENTED (current=1754, source=None)
- warranty.*: UNKNOWN_UNDOCUMENTED (current=[7, 7], source=None)
- engine.motor_tax_5y: DISCREPANCY (current=None, source=progressive taxes.yaml bev_m1: 38.65 EUR/month x 60)
- engine.tco_total_5y: DISCREPANCY (current=None, source=energy 171x75000x0.35=4.49; fixed 1450.0; +tax None -> 1454.49)
- engine.finance_cash: DISCREPANCY (current=MISSING, source=None)
- engine.finance_loan: DISCREPANCY (current=MISSING, source=None)
- engine.finance_lease: DISCREPANCY (current=MISSING, source=None)

## tesla.model-y.hinterradantrieb.rwd
- performance.electric_motor_peak_power_w: UNKNOWN_UNDOCUMENTED (current=220000, source=None)
- performance.electric_motor_continuous_power_w: UNKNOWN_UNDOCUMENTED (current=114000, source=None)
- performance.drive: UNKNOWN_UNDOCUMENTED (current=rwd, source=None)
- energy.battery_usable_wh: UNKNOWN_UNDOCUMENTED (current=60000, source=None)
- energy.battery_gross_wh: UNKNOWN_UNDOCUMENTED (current=None, source=None)
- energy.consumption_wh_km.wltp_combined: UNKNOWN_UNDOCUMENTED (current=131, source=None)
- energy.consumption_wh_km.real_world: UNKNOWN_UNDOCUMENTED (current=164, source=None)
- dimensions.own_weight_kg: UNKNOWN_UNDOCUMENTED (current=1906, source=None)
- warranty.*: UNKNOWN_UNDOCUMENTED (current=[8, 4], source=None)
- engine.motor_tax_5y: DISCREPANCY (current=None, source=progressive taxes.yaml bev_m1: 64.27 EUR/month x 60)
- engine.tco_total_5y: DISCREPANCY (current=None, source=energy 164x75000x0.35=4.3; fixed 1450.0; +tax None -> 1454.3)
- engine.finance_cash: DISCREPANCY (current=MISSING, source=None)
- engine.finance_loan: DISCREPANCY (current=MISSING, source=None)
- engine.finance_lease: DISCREPANCY (current=MISSING, source=None)

## volkswagen.id3.neo.79-style
- performance.electric_motor_peak_power_w: UNKNOWN_UNDOCUMENTED (current=170000, source=None)
- performance.electric_motor_continuous_power_w: UNKNOWN_UNDOCUMENTED (current=70000, source=None)
- performance.drive: UNKNOWN_UNDOCUMENTED (current=rwd, source=None)
- energy.battery_usable_wh: UNKNOWN_UNDOCUMENTED (current=79000, source=None)
- energy.battery_gross_wh: UNKNOWN_UNDOCUMENTED (current=84000, source=None)
- energy.consumption_wh_km.wltp_combined: UNKNOWN_UNDOCUMENTED (current=143, source=None)
- energy.consumption_wh_km.real_world: UNKNOWN_UNDOCUMENTED (current=180, source=None)
- dimensions.own_weight_kg: UNKNOWN_UNDOCUMENTED (current=1966, source=None)
- warranty.*: UNKNOWN_UNDOCUMENTED (current=[8, 2], source=None)
- engine.motor_tax_5y: DISCREPANCY (current=None, source=progressive taxes.yaml bev_m1: 49.60 EUR/month x 60)
- engine.tco_total_5y: DISCREPANCY (current=None, source=energy 180x75000x0.35=4.72; fixed 1450.0; +tax None -> 1454.72)
- engine.finance_cash: DISCREPANCY (current=MISSING, source=None)
- engine.finance_loan: DISCREPANCY (current=MISSING, source=None)
- engine.finance_lease: DISCREPANCY (current=MISSING, source=None)

## renault.megane.etech.220-long-range-techno
- energy.battery_usable_wh: UNKNOWN_UNDOCUMENTED (current=60000, source=None)
- energy.battery_gross_wh: UNKNOWN_UNDOCUMENTED (current=62700, source=None)
- energy.consumption_wh_km.wltp_combined: DISCREPANCY (current=157, source=Verbrauch pro 100 km (WLTP) 16,1 kWh Einparkhilfe vorn/hinten Serie)
- energy.consumption_wh_km.real_world: DISCREPANCY (current=192, source=Ecotest Verbrauch/Reichweite 19,2 kWh/100km/367 km)
- engine.motor_tax_5y: DISCREPANCY (current=1.0, source=progressive taxes.yaml bev_m1: 38.42 EUR/month x 60)
- engine.tco_total_5y: DISCREPANCY (current=13.0, source=energy 192x75000x0.35=5.04; fixed 1450.0; +tax 1.0 -> 1456.04)

## renault.r4.etech.150-techno
- energy.battery_usable_wh: UNKNOWN_UNDOCUMENTED (current=52000, source=None)
- energy.battery_gross_wh: UNKNOWN_UNDOCUMENTED (current=55200, source=None)
- energy.consumption_wh_km.wltp_combined: DISCREPANCY (current=151, source=Verbrauch pro 100 km lt. Hersteller (WLTP) 14,2 kWh E 15,1 kWh E)
- energy.consumption_wh_km.real_world: DISCREPANCY (current=170, source=Ecotest Verbrauch/Reichweite 17,0 kWh/100 km / 349 km)
- warranty.battery_years/battery_km: DISCREPANCY (current=[8, 160000], source=Garantie/garantierte Kapazität 8 Jahre, 160.00 km, 70 %)
- engine.motor_tax_5y: DISCREPANCY (current=1.0, source=progressive taxes.yaml bev_m1: 33.15 EUR/month x 60)
- engine.tco_total_5y: DISCREPANCY (current=12.0, source=energy 170x75000x0.35=4.46; fixed 1450.0; +tax 1.0 -> 1455.46)

## citroen.c3.etank.113-standard-you
- energy.battery_usable_wh: UNKNOWN_UNDOCUMENTED (current=43800, source=None)
- energy.battery_gross_wh: UNKNOWN_UNDOCUMENTED (current=44000, source=None)
- energy.consumption_wh_km.wltp_combined: DISCREPANCY (current=168, source=Verbrauch pro 100 km lt. Hersteller (WLTP) 16,7 kWh E 16,8 kWh E)
- energy.consumption_wh_km.real_world: DISCREPANCY (current=199, source=Ecotest Verbrauch/Reichweite 19,9 kWh/100km/255 km)
- engine.motor_tax_5y: DISCREPANCY (current=76380.0, source=progressive taxes.yaml bev_m1: 25.30 EUR/month x 60)
- engine.tco_total_5y: DISCREPANCY (current=13.0, source=energy 199x75000x0.35=5.22; fixed 1450.0; +tax 76380.0 -> 77835.22)

## fiat.grande-panda.electro.la-prima
- energy.battery_usable_wh: UNKNOWN_UNDOCUMENTED (current=43800, source=None)
- energy.battery_gross_wh: UNKNOWN_UNDOCUMENTED (current=44000, source=None)
- energy.consumption_wh_km.wltp_combined: DISCREPANCY (current=168, source=Verbrauch pro 100 km lt. Hersteller (WLTP) 16,8 kWh E 16,8 kWh E)
- energy.consumption_wh_km.real_world: DISCREPANCY (current=198, source=Ecotest Verbrauch/Reichweite 19,8 kWh/100km/253 km)
- engine.motor_tax_5y: DISCREPANCY (current=87720.0, source=progressive taxes.yaml bev_m1: 27.55 EUR/month x 60)
- engine.tco_total_5y: DISCREPANCY (current=13.0, source=energy 198x75000x0.35=5.2; fixed 1450.0; +tax 87720.0 -> 89175.2)

## peugeot.208.etank.156-gt-exclusive
- energy.battery_usable_wh: UNKNOWN_UNDOCUMENTED (current=51000, source=None)
- energy.battery_gross_wh: UNKNOWN_UNDOCUMENTED (current=54000, source=None)
- energy.consumption_wh_km.wltp_combined: DISCREPANCY (current=145, source=Verbrauch pro 100 km lt. Hersteller (WLTP) 16,1 kWh E 14,5 kWh E)
- energy.consumption_wh_km.real_world: DISCREPANCY (current=160, source=Ecotest Verbrauch/Reichweite 16,0 kWh/100km / 362 km)
- engine.motor_tax_5y: DISCREPANCY (current=93900.0, source=progressive taxes.yaml bev_m1: 27.05 EUR/month x 60)
- engine.tco_total_5y: DISCREPANCY (current=12.0, source=energy 160x75000x0.35=4.2; fixed 1450.0; +tax 93900.0 -> 95354.2)

## jeep.avenger.elettrica.longitude
- energy.battery_usable_wh: UNKNOWN_UNDOCUMENTED (current=51000, source=None)
- energy.battery_gross_wh: UNKNOWN_UNDOCUMENTED (current=54000, source=None)
- energy.consumption_wh_km.wltp_combined: DISCREPANCY (current=158, source=Verbrauch pro 100 km (WLTP) 15,8 kWh Einparkhilfe vorn/hinten Serie)
- energy.consumption_wh_km.real_world: DISCREPANCY (current=184, source=Ecotest Verbrauch/Reichweite 18,4 kWh/100km/314 km Notfallstrecke bei Neustart n.b.)
- engine.motor_tax_5y: DISCREPANCY (current=94980.0, source=progressive taxes.yaml bev_m1: 30.20 EUR/month x 60)
- engine.tco_total_5y: DISCREPANCY (current=13.0, source=energy 184x75000x0.35=4.83; fixed 1450.0; +tax 94980.0 -> 96434.83)

## alfa-romeo.junior.elettrica
- performance.drive: DISCREPANCY (current=fwd, source=wird insbesondere nach Richtungswechseln leicht – das ESP renzial, welches für eine bessere Kraftübertragung sorgen)
- energy.battery_usable_wh: UNKNOWN_UNDOCUMENTED (current=51000, source=None)
- energy.battery_gross_wh: UNKNOWN_UNDOCUMENTED (current=54000, source=None)
- energy.consumption_wh_km.wltp_combined: DISCREPANCY (current=151, source=Verbrauch pro 100 km lt. Hersteller (WLTP) 15,1 kWh E 17,5 kWh E)
- energy.consumption_wh_km.real_world: DISCREPANCY (current=165, source=Ecotest Verbrauch/Reichweite 16,5 kWh/100km/335 km)
- engine.motor_tax_5y: DISCREPANCY (current=1.0, source=progressive taxes.yaml bev_m1: 30.95 EUR/month x 60)
- engine.tco_total_5y: DISCREPANCY (current=12.0, source=energy 165x75000x0.35=4.33; fixed 1450.0; +tax 1.0 -> 1455.33)

## audi.q4-etron.40-advanced
- energy.battery_usable_wh: UNKNOWN_UNDOCUMENTED (current=59000, source=None)
- energy.battery_gross_wh: UNKNOWN_UNDOCUMENTED (current=63000, source=None)
- energy.consumption_wh_km.wltp_combined: DISCREPANCY (current=166, source=Verbrauch pro 100 km (WLTP) 16,6 kWh 3 6 8)
- energy.consumption_wh_km.real_world: DISCREPANCY (current=212, source=Autotest-Verbrauch 21,2 kWh/100 km)
- warranty.*: UNKNOWN_UNDOCUMENTED (current=[8, None], source=None)
- engine.motor_tax_5y: DISCREPANCY (current=1.0, source=progressive taxes.yaml bev_m1: 54.55 EUR/month x 60)
- engine.tco_total_5y: DISCREPANCY (current=14.0, source=energy 212x75000x0.35=5.56; fixed 1450.0; +tax 1.0 -> 1456.56)

## bmw.ix1.xdrive30
- energy.battery_usable_wh: UNKNOWN_UNDOCUMENTED (current=64700, source=None)
- energy.battery_gross_wh: UNKNOWN_UNDOCUMENTED (current=66400, source=None)
- energy.consumption_wh_km.wltp_combined: DISCREPANCY (current=171, source=Verbrauch pro 100 km (WLTP) 17,1 kWh Einparkhilfe vorn/hinten Serie)
- energy.consumption_wh_km.real_world: DISCREPANCY (current=199, source=Ecotest Verbrauch/Reichweite 19,9 kWh/100km/377 km)
- engine.motor_tax_5y: DISCREPANCY (current=2.0, source=progressive taxes.yaml bev_m1: 63.75 EUR/month x 60)
- engine.tco_total_5y: DISCREPANCY (current=15.0, source=energy 199x75000x0.35=5.22; fixed 1450.0; +tax 2.0 -> 1457.22)

## peugeot.2008.etank.156-style
- energy.battery_usable_wh: UNKNOWN_UNDOCUMENTED (current=51000, source=None)
- energy.battery_gross_wh: UNKNOWN_UNDOCUMENTED (current=54000, source=None)
- energy.consumption_wh_km.wltp_combined: DISCREPANCY (current=155, source=Verbrauch pro 100 km lt. Hersteller (WLTP) 16,0 kWh E 15,5 kWh E)
- energy.consumption_wh_km.real_world: DISCREPANCY (current=179, source=Ecotest Verbrauch/Reichweite 17,9 kWh/100km / 321 km Notfallstrecke bei Neustart n.b.)
- engine.motor_tax_5y: DISCREPANCY (current=1.0, source=progressive taxes.yaml bev_m1: 30.65 EUR/month x 60)
- engine.tco_total_5y: DISCREPANCY (current=13.0, source=energy 179x75000x0.35=4.7; fixed 1450.0; +tax 1.0 -> 1455.7)

