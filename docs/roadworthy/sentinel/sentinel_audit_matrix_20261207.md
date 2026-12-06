# OPERATION SENTINEL — field-level audit matrix (2026-12-07)

Independent recomputation from country-packs/AT (tariff 0.35 EUR/kWh, defaults {'maintenance': 150.0, 'insurance': 900.0, 'tyres': 400.0, 'inspection': 0.0}).

## renault.5.etech.52kwh-150
| field | current | source | line | source value | transformation | verdict |
|---|---|---|---|---|---|---|
| performance.electric_motor_peak_power_w | 110000 | ADAC | 582 | maximale Leistung 110 kW (150 PS) Warnbeginn bei leerer Batterie 15–45 % (SoC wählbar) | 110 kW x 1.35962 = 150 PS (printed 150) | **CONFIRMED** |
| performance.electric_motor_continuous_power_w | 78000 | ADAC | 583 | Dauerleistung nach Fahrzeugschein 78 kW Leistungsreduzierung ja | 78 kW -> 78000 W | **CONFIRMED** |
| performance.drive | fwd | ADAC | 362 | zeigt sich mal wieder, dass bei E-Autos der Heck- dem Frontantrieb um die Hochachse, beim Zurücklenken muss ma | -> fwd | **CONFIRMED** |
| energy.battery_usable_wh | 52000 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| energy.battery_gross_wh | 55200 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| energy.consumption_wh_km.wltp_combined | 142 | ADAC | 551 | Verbrauch pro 100 km lt. Hersteller (WLTP) 14,8 kWh E 15,2 kWh E | 1400.0 Wh/km | **DISCREPANCY** |
| energy.consumption_wh_km.real_world | 173 | ADAC | 585 | Ecotest Verbrauch/Reichweite 17,3 kWh/100km / 345 km | 1700.0 Wh/km (incl. charging losses) | **DISCREPANCY** |
| dimensions.own_weight_kg | 1524 | ADAC | 639 | Leergewicht/Zuladung 1.524/396 kg | 1524 kg (test car Leergewicht) | **CONFIRMED** |
| dimensions.max_permissible_mass_kg | 1920 | AT-doc/atlas GVW | - | documented sum 1524+396=1920 | GVW from AT document; ADAC sum cross-check | **CONFIRMED** |
| emissions.co2_wltp_gpkm | 0 | ADAC | - | CO2 [g/km] lt. Hersteller (WLTP) 0 0 | 0 g/km BEV convention | **CONFIRMED** |
| offers.0.purchase_price_excl_vat_eur | 27241.67 | AT-PL | - | None | netto x 1.2 = 32690.0 vs brutto 32690.0 | **CONFIRMED** |
| offers.0.list_price_minor | 3269000 | AT-PL | - | None | brutto minor units | **CONFIRMED** |
| warranty.battery_years/battery_km | [8, 160000] | ADAC | 589 | Garantie/garantierte Kapazität 8 Jahre bzw. 160.000 km/70 % Position der Ladeklappe Fahrerseite Kotflügel | Noney/Nonekm | **DISCREPANCY** |
| warranty.vehicle_years/vehicle_km | [None, None] | ADAC | - | Garantie/garantierte Kapazität 8 Jahre bzw. 160.000 km/70 % Position der Ladeklappe Fahrerseite Kotflügel | battery guarantee only — vehicle terms NOT in the cited source | **CONFIRMED** |
| engine.motor_tax_5y | None | INDEPENDENT-RECOMPUTE | - | progressive taxes.yaml bev_m1: 31.35 EUR/month x 60 | continuous 78.0 kW (ded 45.0, min 10.0), GVW 1920 kg (ded 900.0, min 200.0) | **DISCREPANCY** |
| engine.tco_total_5y | None | INDEPENDENT-RECOMPUTE | - | energy 173x75000x0.35=4.54; fixed 1450.0; +tax None -> 1454.54 | operating-cost sum | **DISCREPANCY** |
| engine.finance_cash | MISSING | ENGINE | - | None | scenario payload x acquisition mode | **DISCREPANCY** |
| engine.finance_loan | MISSING | ENGINE | - | None | scenario payload x acquisition mode | **DISCREPANCY** |
| engine.finance_lease | MISSING | ENGINE | - | None | scenario payload x acquisition mode | **DISCREPANCY** |
| adapter.accepted | True | ADAPTER | - | [] | mandatory-input gate | **CONFIRMED** |

## renault.scenic.etech.220-long-range-iconic
| field | current | source | line | source value | transformation | verdict |
|---|---|---|---|---|---|---|
| performance.electric_motor_peak_power_w | 160000 | ADAC | 584 | Maximale Leistung 160 kW (218 PS) Typ 2 / dreiphasig, 230 V, Serie Begrenzbare Ladeleistung AC/DC n.b./n.b. | 160 kW x 1.35962 = 218 PS (printed 218) | **CONFIRMED** |
| performance.electric_motor_continuous_power_w | 55000 | ADAC | 585 | Dauerleistung laut 55 kW Schuko / einphasig, 230 V, Option Ladeklappe verriegelt n.b. | 55 kW -> 55000 W | **CONFIRMED** |
| performance.drive | fwd | ADAC | 660 | Kraftübertragung Vorderrad | -> fwd | **CONFIRMED** |
| energy.battery_usable_wh | 89000 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| energy.battery_gross_wh | None | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| energy.consumption_wh_km.wltp_combined | 176 | ADAC | 664 | Verbrauch pro 100 km (WLTP) 17,6 kWh | 1700.0 Wh/km | **DISCREPANCY** |
| energy.consumption_wh_km.real_world | 206 | ADAC | 705 | Autotest-Verbrauch 20,7 kWh/100 km Bedienung 2,5 | 2000.0 Wh/km (incl. charging losses) | **DISCREPANCY** |
| dimensions.own_weight_kg | 1927 | ADAC | 672 | Leergewicht/Zuladung 1.927/514 kg | 1927 kg (test car Leergewicht) | **CONFIRMED** |
| dimensions.max_permissible_mass_kg | 2340 | AT-doc/atlas GVW | - | documented sum 1927+514=2441 | GVW from AT document; ADAC sum cross-check | **CONFIRMED** |
| emissions.co2_wltp_gpkm | 0 | ADAC | - | CO2 [g/km] lt. Hersteller | 0 g/km BEV convention | **CONFIRMED** |
| offers.0.purchase_price_excl_vat_eur | 42075.0 | AT-PL | - | None | netto x 1.2 = 50490.0 vs brutto 50490.0 | **CONFIRMED** |
| offers.0.list_price_minor | 5049000 | AT-PL | - | None | brutto minor units | **CONFIRMED** |
| warranty.* | [8, None] | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| engine.motor_tax_5y | None | INDEPENDENT-RECOMPUTE | - | progressive taxes.yaml bev_m1: 41.80 EUR/month x 60 | continuous 55.0 kW (ded 45.0, min 10.0), GVW 2340 kg (ded 900.0, min 200.0) | **DISCREPANCY** |
| engine.tco_total_5y | None | INDEPENDENT-RECOMPUTE | - | energy 206x75000x0.35=5.41; fixed 1450.0; +tax None -> 1455.41 | operating-cost sum | **DISCREPANCY** |
| engine.finance_cash | MISSING | ENGINE | - | None | scenario payload x acquisition mode | **DISCREPANCY** |
| engine.finance_loan | MISSING | ENGINE | - | None | scenario payload x acquisition mode | **DISCREPANCY** |
| engine.finance_lease | MISSING | ENGINE | - | None | scenario payload x acquisition mode | **DISCREPANCY** |
| adapter.accepted | True | ADAPTER | - | [] | mandatory-input gate | **CONFIRMED** |

## kia.ev3.standard-range-air
| field | current | source | line | source value | transformation | verdict |
|---|---|---|---|---|---|---|
| performance.electric_motor_peak_power_w | 150000 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| performance.electric_motor_continuous_power_w | 50000 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| performance.drive | fwd | ADAC | 46 | e-Motor Long Range 195/265 81,4 AWD - Allradantrieb 0 0% bis zu 572 € 49.040,- | -> awd | **DISCREPANCY** |
| energy.battery_usable_wh | 58300 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| energy.battery_gross_wh | None | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| energy.consumption_wh_km.wltp_combined | 149 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| energy.consumption_wh_km.real_world | 171 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| dimensions.own_weight_kg | 1754 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| emissions.co2_wltp_gpkm | 0 | ADAC | - | None | 0 g/km BEV convention | **CONFIRMED** |
| offers.0.purchase_price_excl_vat_eur | 31241.67 | AT-PL | - | None | netto x 1.2 = 37490.0 vs brutto 37490.0 | **CONFIRMED** |
| offers.0.list_price_minor | 3749000 | AT-PL | - | None | brutto minor units | **CONFIRMED** |
| warranty.* | [7, 7] | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| engine.motor_tax_5y | None | INDEPENDENT-RECOMPUTE | - | progressive taxes.yaml bev_m1: 38.65 EUR/month x 60 | continuous 50.0 kW (ded 45.0, min 10.0), GVW 2270 kg (ded 900.0, min 200.0) | **DISCREPANCY** |
| engine.tco_total_5y | None | INDEPENDENT-RECOMPUTE | - | energy 171x75000x0.35=4.49; fixed 1450.0; +tax None -> 1454.49 | operating-cost sum | **DISCREPANCY** |
| engine.finance_cash | MISSING | ENGINE | - | None | scenario payload x acquisition mode | **DISCREPANCY** |
| engine.finance_loan | MISSING | ENGINE | - | None | scenario payload x acquisition mode | **DISCREPANCY** |
| engine.finance_lease | MISSING | ENGINE | - | None | scenario payload x acquisition mode | **DISCREPANCY** |
| adapter.accepted | True | ADAPTER | - | [] | mandatory-input gate | **CONFIRMED** |

## tesla.model-y.hinterradantrieb.rwd
| field | current | source | line | source value | transformation | verdict |
|---|---|---|---|---|---|---|
| performance.electric_motor_peak_power_w | 220000 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| performance.electric_motor_continuous_power_w | 114000 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| performance.drive | rwd | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| energy.battery_usable_wh | 60000 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| energy.battery_gross_wh | None | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| energy.consumption_wh_km.wltp_combined | 131 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| energy.consumption_wh_km.real_world | 164 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| dimensions.own_weight_kg | 1906 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| emissions.co2_wltp_gpkm | 0 | ADAC | - | None | 0 g/km BEV convention | **CONFIRMED** |
| offers.0.purchase_price_excl_vat_eur | 33325.0 | AT-PL | - | None | netto x 1.2 = 39990.0 vs brutto 39990.0 | **CONFIRMED** |
| offers.0.list_price_minor | 3999000 | AT-PL | - | None | brutto minor units | **CONFIRMED** |
| warranty.* | [8, 4] | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| engine.motor_tax_5y | None | INDEPENDENT-RECOMPUTE | - | progressive taxes.yaml bev_m1: 64.27 EUR/month x 60 | continuous 114.0 kW (ded 45.0, min 10.0), GVW 2416 kg (ded 900.0, min 200.0) | **DISCREPANCY** |
| engine.tco_total_5y | None | INDEPENDENT-RECOMPUTE | - | energy 164x75000x0.35=4.3; fixed 1450.0; +tax None -> 1454.3 | operating-cost sum | **DISCREPANCY** |
| engine.finance_cash | MISSING | ENGINE | - | None | scenario payload x acquisition mode | **DISCREPANCY** |
| engine.finance_loan | MISSING | ENGINE | - | None | scenario payload x acquisition mode | **DISCREPANCY** |
| engine.finance_lease | MISSING | ENGINE | - | None | scenario payload x acquisition mode | **DISCREPANCY** |
| adapter.accepted | True | ADAPTER | - | [] | mandatory-input gate | **CONFIRMED** |

## volkswagen.id3.neo.79-style
| field | current | source | line | source value | transformation | verdict |
|---|---|---|---|---|---|---|
| performance.electric_motor_peak_power_w | 170000 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| performance.electric_motor_continuous_power_w | 70000 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| performance.drive | rwd | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| energy.battery_usable_wh | 79000 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| energy.battery_gross_wh | 84000 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| energy.consumption_wh_km.wltp_combined | 143 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| energy.consumption_wh_km.real_world | 180 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| dimensions.own_weight_kg | 1966 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| emissions.co2_wltp_gpkm | 0 | ADAC | - | None | 0 g/km BEV convention | **CONFIRMED** |
| offers.0.purchase_price_excl_vat_eur | 40408.33 | AT-PL | - | None | netto x 1.2 = 48490.0 vs brutto 48490.0 | **CONFIRMED** |
| offers.0.list_price_minor | 4849000 | AT-PL | - | None | brutto minor units | **CONFIRMED** |
| warranty.* | [8, 2] | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| engine.motor_tax_5y | None | INDEPENDENT-RECOMPUTE | - | progressive taxes.yaml bev_m1: 49.60 EUR/month x 60 | continuous 70.0 kW (ded 45.0, min 10.0), GVW 2430 kg (ded 900.0, min 200.0) | **DISCREPANCY** |
| engine.tco_total_5y | None | INDEPENDENT-RECOMPUTE | - | energy 180x75000x0.35=4.72; fixed 1450.0; +tax None -> 1454.72 | operating-cost sum | **DISCREPANCY** |
| engine.finance_cash | MISSING | ENGINE | - | None | scenario payload x acquisition mode | **DISCREPANCY** |
| engine.finance_loan | MISSING | ENGINE | - | None | scenario payload x acquisition mode | **DISCREPANCY** |
| engine.finance_lease | MISSING | ENGINE | - | None | scenario payload x acquisition mode | **DISCREPANCY** |
| adapter.accepted | True | ADAPTER | - | [] | mandatory-input gate | **CONFIRMED** |

## renault.megane.etech.220-long-range-techno
| field | current | source | line | source value | transformation | verdict |
|---|---|---|---|---|---|---|
| performance.electric_motor_peak_power_w | 160000 | ADAC | 515 | maximale Leistung 160 kW (218 PS) Warnbeginn bei leerer Batterie 7% Batt gelb; 4% in rot, Batt gelb, RRW "---" | 160 kW x 1.35962 = 218 PS (printed 218) | **CONFIRMED** |
| performance.electric_motor_continuous_power_w | 55000 | ADAC | 516 | Dauerleistung nach Fahrzeugschein 55 kW Leistungsreduzierung n.b. | 55 kW -> 55000 W | **CONFIRMED** |
| performance.drive | fwd | ADAC | 36 | Frontantrieb äußerst agil unterwegs. Und die nahezu volle Ausstattung ist beim hier getes- | -> fwd | **CONFIRMED** |
| energy.battery_usable_wh | 60000 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| energy.battery_gross_wh | 62700 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| energy.consumption_wh_km.wltp_combined | 157 | ADAC | 568 | Verbrauch pro 100 km (WLTP) 16,1 kWh Einparkhilfe vorn/hinten Serie | 1600.0 Wh/km | **DISCREPANCY** |
| energy.consumption_wh_km.real_world | 192 | ADAC | 518 | Ecotest Verbrauch/Reichweite 19,2 kWh/100km/367 km | 1900.0 Wh/km (incl. charging losses) | **DISCREPANCY** |
| dimensions.own_weight_kg | 1783 | ADAC | 575 | Leergewicht/Zuladung 1.783/375 kg SICHERHEIT | 1783 kg (test car Leergewicht) | **CONFIRMED** |
| dimensions.max_permissible_mass_kg | 2265 | AT-doc/atlas GVW | - | documented sum 1783+375=2158 | GVW from AT document; ADAC sum cross-check | **CONFIRMED** |
| emissions.co2_wltp_gpkm | 0 | ADAC | - | CO2 [g/km] lt. Hersteller (NEFZ/WLTP) 0/0 0/0 | 0 g/km BEV convention | **CONFIRMED** |
| offers.0.purchase_price_excl_vat_eur | 32075.0 | AT-PL | - | https://cdn.group.renault.com/ren/at/renaultat/downloadcenter/megane-e-tech/Megane-E-Tech_Preisliste.pdf | netto x 1.2 = 38490.0 vs brutto 38490.0 | **CONFIRMED** |
| offers.0.list_price_minor | 3849000 | AT-PL | - | https://cdn.group.renault.com/ren/at/renaultat/downloadcenter/megane-e-tech/Megane-E-Tech_Preisliste.pdf | brutto minor units | **CONFIRMED** |
| warranty.battery_years/battery_km | [8, 160000] | ADAC | 522 | Garantie/garantierte Kapazität 8 Jahre, 160.000 km, 70% Position der Ladeklappe vorn rechts | 8y/160000km | **CONFIRMED** |
| warranty.vehicle_years/vehicle_km | [None, None] | ADAC | - | Garantie/garantierte Kapazität 8 Jahre, 160.000 km, 70% Position der Ladeklappe vorn rechts | battery guarantee only — vehicle terms NOT in the cited source | **CONFIRMED** |
| engine.motor_tax_5y | 1.0 | INDEPENDENT-RECOMPUTE | - | progressive taxes.yaml bev_m1: 38.42 EUR/month x 60 | continuous 55.0 kW (ded 45.0, min 10.0), GVW 2265 kg (ded 900.0, min 200.0) | **DISCREPANCY** |
| engine.tco_total_5y | 13.0 | INDEPENDENT-RECOMPUTE | - | energy 192x75000x0.35=5.04; fixed 1450.0; +tax 1.0 -> 1456.04 | operating-cost sum | **DISCREPANCY** |
| engine.finance_cash | present | ENGINE | - | finance_cash_renault.megane.etech.220-long-range-techno.json | scenario payload x acquisition mode | **CONFIRMED** |
| engine.finance_loan | present | ENGINE | - | finance_loan_renault.megane.etech.220-long-range-techno.json | scenario payload x acquisition mode | **CONFIRMED** |
| engine.finance_lease | present | ENGINE | - | finance_lease_renault.megane.etech.220-long-range-techno.json | scenario payload x acquisition mode | **CONFIRMED** |
| adapter.accepted | True | ADAPTER | - | [] | mandatory-input gate | **CONFIRMED** |

## renault.r4.etech.150-techno
| field | current | source | line | source value | transformation | verdict |
|---|---|---|---|---|---|---|
| performance.electric_motor_peak_power_w | 110000 | ADAC | 714 | maximale Leistung 110 kW (150 PS) Warnbeginn bei leerer Batterie 15 % | 110 kW x 1.35962 = 150 PS (printed 150) | **CONFIRMED** |
| performance.electric_motor_continuous_power_w | 78000 | ADAC | 716 | Dauerleistung nach Fahrzeugschein 78 kW | 78 kW -> 78000 W | **CONFIRMED** |
| performance.drive | fwd | ADAC | 485 | Franzose kräftig um die Hochachse, sodass man beim Zurück- dem Frontantrieb vorzuziehen ist. | -> fwd | **CONFIRMED** |
| energy.battery_usable_wh | 52000 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| energy.battery_gross_wh | 55200 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| energy.consumption_wh_km.wltp_combined | 151 | ADAC | 683 | Verbrauch pro 100 km lt. Hersteller (WLTP) 14,2 kWh E 15,1 kWh E | 1400.0 Wh/km | **DISCREPANCY** |
| energy.consumption_wh_km.real_world | 170 | ADAC | 720 | Ecotest Verbrauch/Reichweite 17,0 kWh/100 km / 349 km | 1700.0 Wh/km (incl. charging losses) | **DISCREPANCY** |
| dimensions.own_weight_kg | 1537 | ADAC | 785 | Leergewicht/Zuladung 1.537/443 kg SICHERHEIT | 1537 kg (test car Leergewicht) | **CONFIRMED** |
| dimensions.max_permissible_mass_kg | 1980 | AT-doc/atlas GVW | - | documented sum 1537+443=1980 | GVW from AT document; ADAC sum cross-check | **CONFIRMED** |
| emissions.co2_wltp_gpkm | 0 | ADAC | - | CO2 [g/km] lt. Hersteller (WLTP) 0 0 | 0 g/km BEV convention | **CONFIRMED** |
| offers.0.purchase_price_excl_vat_eur | 28991.67 | AT-PL | - | https://cdn.group.renault.com/ren/at/renaultat/downloadcenter/renault-4/renault4-e-tech-electric-preisliste.pd | netto x 1.2 = 34790.0 vs brutto 34790.0 | **CONFIRMED** |
| offers.0.list_price_minor | 3479000 | AT-PL | - | https://cdn.group.renault.com/ren/at/renaultat/downloadcenter/renault-4/renault4-e-tech-electric-preisliste.pd | brutto minor units | **CONFIRMED** |
| warranty.battery_years/battery_km | [8, 160000] | ADAC | 728 | Garantie/garantierte Kapazität 8 Jahre, 160.00 km, 70 % | 8y/16000km | **DISCREPANCY** |
| warranty.vehicle_years/vehicle_km | [None, None] | ADAC | - | Garantie/garantierte Kapazität 8 Jahre, 160.00 km, 70 % | battery guarantee only — vehicle terms NOT in the cited source | **CONFIRMED** |
| engine.motor_tax_5y | 1.0 | INDEPENDENT-RECOMPUTE | - | progressive taxes.yaml bev_m1: 33.15 EUR/month x 60 | continuous 78.0 kW (ded 45.0, min 10.0), GVW 1980 kg (ded 900.0, min 200.0) | **DISCREPANCY** |
| engine.tco_total_5y | 12.0 | INDEPENDENT-RECOMPUTE | - | energy 170x75000x0.35=4.46; fixed 1450.0; +tax 1.0 -> 1455.46 | operating-cost sum | **DISCREPANCY** |
| engine.finance_cash | present | ENGINE | - | finance_cash_renault.r4.etech.150-techno.json | scenario payload x acquisition mode | **CONFIRMED** |
| engine.finance_loan | present | ENGINE | - | finance_loan_renault.r4.etech.150-techno.json | scenario payload x acquisition mode | **CONFIRMED** |
| engine.finance_lease | present | ENGINE | - | finance_lease_renault.r4.etech.150-techno.json | scenario payload x acquisition mode | **CONFIRMED** |
| adapter.accepted | True | ADAPTER | - | [] | mandatory-input gate | **CONFIRMED** |

## citroen.c3.etank.113-standard-you
| field | current | source | line | source value | transformation | verdict |
|---|---|---|---|---|---|---|
| performance.electric_motor_peak_power_w | 83000 | ADAC | 648 | maximale Leistung 83 kW(113 PS) Warnbeginn bei leerer Batterie 24 % SoC | 83 kW x 1.35962 = 113 PS (printed 113) | **CONFIRMED** |
| performance.electric_motor_continuous_power_w | 53000 | ADAC | 649 | Dauerleistung nach Fahrzeugschein 53 kW Leistungsreduzierung ja | 53 kW -> 53000 W | **CONFIRMED** |
| performance.drive | fwd | ADAC | 566 | Kraftübertragung Frontantrieb Abbiege-/Kurvenlicht - | -> fwd | **CONFIRMED** |
| energy.battery_usable_wh | 43800 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| energy.battery_gross_wh | 44000 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| energy.consumption_wh_km.wltp_combined | 168 | ADAC | 533 | Verbrauch pro 100 km lt. Hersteller (WLTP) 16,7 kWh E 16,8 kWh E | 1600.0 Wh/km | **DISCREPANCY** |
| energy.consumption_wh_km.real_world | 199 | ADAC | 651 | Ecotest Verbrauch/Reichweite 19,9 kWh/100km/255 km | 1900.0 Wh/km (incl. charging losses) | **DISCREPANCY** |
| dimensions.own_weight_kg | 1491 | ADAC | 576 | Leergewicht/Zuladung 1.491/419 kg SICHERHEIT | 1491 kg (test car Leergewicht) | **CONFIRMED** |
| dimensions.max_permissible_mass_kg | 1910 | AT-doc/atlas GVW | - | documented sum 1491+419=1910 | GVW from AT document; ADAC sum cross-check | **CONFIRMED** |
| emissions.co2_wltp_gpkm | 0 | ADAC | - | CO2 [g/km] lt. Hersteller (WLTP) 0 0 | 0 g/km BEV convention | **CONFIRMED** |
| offers.0.purchase_price_excl_vat_eur | 21466.67 | AT-PL | - | https://www.citroen.at/content/dam/citroen/austria/downloads/preislisten/08-26/E-C3_und_C3_Produktblatt_2026_0 | netto x 1.2 = 25760.0 vs brutto 25760.0 | **CONFIRMED** |
| offers.0.list_price_minor | 2576000 | AT-PL | - | https://www.citroen.at/content/dam/citroen/austria/downloads/preislisten/08-26/E-C3_und_C3_Produktblatt_2026_0 | brutto minor units | **CONFIRMED** |
| warranty.battery_years/battery_km | [8, 106000] | ADAC | 659 | Garantie/garantierte Kapazität 8 Jahre, 106.000 km/70 % SoC | 8y/106000km | **CONFIRMED** |
| warranty.vehicle_years/vehicle_km | [None, None] | ADAC | - | Garantie/garantierte Kapazität 8 Jahre, 106.000 km/70 % SoC | battery guarantee only — vehicle terms NOT in the cited source | **CONFIRMED** |
| engine.motor_tax_5y | 76380.0 | INDEPENDENT-RECOMPUTE | - | progressive taxes.yaml bev_m1: 25.30 EUR/month x 60 | continuous 53.0 kW (ded 45.0, min 10.0), GVW 1910 kg (ded 900.0, min 200.0) | **DISCREPANCY** |
| engine.tco_total_5y | 13.0 | INDEPENDENT-RECOMPUTE | - | energy 199x75000x0.35=5.22; fixed 1450.0; +tax 76380.0 -> 77835.22 | operating-cost sum | **DISCREPANCY** |
| engine.finance_cash | present | ENGINE | - | finance_cash_citroen.c3.etank.113-standard-you.json | scenario payload x acquisition mode | **CONFIRMED** |
| engine.finance_loan | present | ENGINE | - | finance_loan_citroen.c3.etank.113-standard-you.json | scenario payload x acquisition mode | **CONFIRMED** |
| engine.finance_lease | present | ENGINE | - | finance_lease_citroen.c3.etank.113-standard-you.json | scenario payload x acquisition mode | **CONFIRMED** |
| adapter.accepted | True | ADAPTER | - | [] | mandatory-input gate | **CONFIRMED** |

## fiat.grande-panda.electro.la-prima
| field | current | source | line | source value | transformation | verdict |
|---|---|---|---|---|---|---|
| performance.electric_motor_peak_power_w | 83000 | ADAC | 521 | maximale Leistung 83 kW(113 PS) Warnbeginn bei leerer Batterie 24 % SoC | 83 kW x 1.35962 = 113 PS (printed 113) | **CONFIRMED** |
| performance.electric_motor_continuous_power_w | 53000 | ADAC | 522 | Dauerleistung nach Fahrzeugschein 53 kW Leistungsreduzierung ja | 53 kW -> 53000 W | **CONFIRMED** |
| performance.drive | fwd | ADAC | 578 | Kraftübertragung Frontantrieb Abbiege-/Kurvenlicht - | -> fwd | **CONFIRMED** |
| energy.battery_usable_wh | 43800 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| energy.battery_gross_wh | 44000 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| energy.consumption_wh_km.wltp_combined | 168 | ADAC | 489 | Verbrauch pro 100 km lt. Hersteller (WLTP) 16,8 kWh E 16,8 kWh E | 1600.0 Wh/km | **DISCREPANCY** |
| energy.consumption_wh_km.real_world | 198 | ADAC | 524 | Ecotest Verbrauch/Reichweite 19,8 kWh/100km/253 km | 1900.0 Wh/km (incl. charging losses) | **DISCREPANCY** |
| dimensions.own_weight_kg | 1554 | ADAC | 589 | Leergewicht/Zuladung 1.554/431 kg SICHERHEIT | 1554 kg (test car Leergewicht) | **CONFIRMED** |
| dimensions.max_permissible_mass_kg | 1985 | AT-doc/atlas GVW | - | documented sum 1554+431=1985 | GVW from AT document; ADAC sum cross-check | **CONFIRMED** |
| emissions.co2_wltp_gpkm | 0 | ADAC | - | CO2 [g/km] lt. Hersteller (WLTP) 0 0 | 0 g/km BEV convention | **CONFIRMED** |
| offers.0.purchase_price_excl_vat_eur | 23666.67 | AT-PL | - | https://www.vogl-auto.at/app/uploads/2026/01/fiat-grande-panda-preisliste-at-nova-2026-vogl-auto.pdf | netto x 1.2 = 28400.0 vs brutto 28400.0 | **CONFIRMED** |
| offers.0.list_price_minor | 2840000 | AT-PL | - | https://www.vogl-auto.at/app/uploads/2026/01/fiat-grande-panda-preisliste-at-nova-2026-vogl-auto.pdf | brutto minor units | **CONFIRMED** |
| warranty.battery_years/battery_km | [8, 160000] | ADAC | 532 | Garantie/garantierte Kapazität 8 Jahre, 160.000 km/70 % | 8y/160000km | **CONFIRMED** |
| warranty.vehicle_years/vehicle_km | [None, None] | ADAC | - | Garantie/garantierte Kapazität 8 Jahre, 160.000 km/70 % | battery guarantee only — vehicle terms NOT in the cited source | **CONFIRMED** |
| engine.motor_tax_5y | 87720.0 | INDEPENDENT-RECOMPUTE | - | progressive taxes.yaml bev_m1: 27.55 EUR/month x 60 | continuous 53.0 kW (ded 45.0, min 10.0), GVW 1985 kg (ded 900.0, min 200.0) | **DISCREPANCY** |
| engine.tco_total_5y | 13.0 | INDEPENDENT-RECOMPUTE | - | energy 198x75000x0.35=5.2; fixed 1450.0; +tax 87720.0 -> 89175.2 | operating-cost sum | **DISCREPANCY** |
| engine.finance_cash | present | ENGINE | - | finance_cash_fiat.grande-panda.electro.la-prima.json | scenario payload x acquisition mode | **CONFIRMED** |
| engine.finance_loan | present | ENGINE | - | finance_loan_fiat.grande-panda.electro.la-prima.json | scenario payload x acquisition mode | **CONFIRMED** |
| engine.finance_lease | present | ENGINE | - | finance_lease_fiat.grande-panda.electro.la-prima.json | scenario payload x acquisition mode | **CONFIRMED** |
| adapter.accepted | True | ADAPTER | - | [] | mandatory-input gate | **CONFIRMED** |

## peugeot.208.etank.156-gt-exclusive
| field | current | source | line | source value | transformation | verdict |
|---|---|---|---|---|---|---|
| performance.electric_motor_peak_power_w | 115000 | ADAC | 536 | maximale Leistung 115 kW (156 PS) Warnbeginn bei leerer Batterie 12% "Batterieladestand niedrig", 10% Akusti- | 115 kW x 1.35962 = 156 PS (printed 156) | **CONFIRMED** |
| performance.electric_motor_continuous_power_w | 62000 | ADAC | 537 | Dauerleistung nach Fahrzeugschein 62 kW sches Signal + Batterie gelb, 2% "Batterieladezustand kritisch: Leistu | 62 kW -> 62000 W | **CONFIRMED** |
| performance.drive | fwd | ADAC | 584 | Kraftübertragung Frontantrieb Abbiege-/Kurvenlicht - | -> fwd | **CONFIRMED** |
| energy.battery_usable_wh | 51000 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| energy.battery_gross_wh | 54000 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| energy.consumption_wh_km.wltp_combined | 145 | ADAC | 506 | Verbrauch pro 100 km lt. Hersteller (WLTP) 16,1 kWh E 14,5 kWh E | 1600.0 Wh/km | **DISCREPANCY** |
| energy.consumption_wh_km.real_world | 160 | ADAC | 540 | Ecotest Verbrauch/Reichweite 16,0 kWh/100km / 362 km | 1600.0 Wh/km (incl. charging losses) | **DISCREPANCY** |
| dimensions.own_weight_kg | 1530 | ADAC | 595 | Leergewicht/Zuladung 1.530/380 kg SICHERHEIT | 1530 kg (test car Leergewicht) | **CONFIRMED** |
| dimensions.max_permissible_mass_kg | 1910 | AT-doc/atlas GVW | - | documented sum 1530+380=1910 | GVW from AT document; ADAC sum cross-check | **CONFIRMED** |
| emissions.co2_wltp_gpkm | 0 | ADAC | - | CO2 [g/km] lt. Hersteller (WLTP) 0 0 | 0 g/km BEV convention | **CONFIRMED** |
| offers.0.purchase_price_excl_vat_eur | 32600.0 | AT-PL | - | https://www.peugeot.at/content/dam/peugeot/austria/downloads/preisliste/Preisliste_208.pdf | netto x 1.2 = 39120.0 vs brutto 39120.0 | **CONFIRMED** |
| offers.0.list_price_minor | 3912000 | AT-PL | - | https://www.peugeot.at/content/dam/peugeot/austria/downloads/preisliste/Preisliste_208.pdf | brutto minor units | **CONFIRMED** |
| warranty.battery_years/battery_km | [8, 160000] | ADAC | 544 | Garantie/garantierte Kapazität 8 Jahre, 160.000 km, 70 % Position der Ladeklappe Fahrerseitehinten | 8y/160000km | **CONFIRMED** |
| warranty.vehicle_years/vehicle_km | [None, None] | ADAC | - | Garantie/garantierte Kapazität 8 Jahre, 160.000 km, 70 % Position der Ladeklappe Fahrerseitehinten | battery guarantee only — vehicle terms NOT in the cited source | **CONFIRMED** |
| engine.motor_tax_5y | 93900.0 | INDEPENDENT-RECOMPUTE | - | progressive taxes.yaml bev_m1: 27.05 EUR/month x 60 | continuous 62.0 kW (ded 45.0, min 10.0), GVW 1910 kg (ded 900.0, min 200.0) | **DISCREPANCY** |
| engine.tco_total_5y | 12.0 | INDEPENDENT-RECOMPUTE | - | energy 160x75000x0.35=4.2; fixed 1450.0; +tax 93900.0 -> 95354.2 | operating-cost sum | **DISCREPANCY** |
| engine.finance_cash | present | ENGINE | - | finance_cash_peugeot.208.etank.156-gt-exclusive.json | scenario payload x acquisition mode | **CONFIRMED** |
| engine.finance_loan | present | ENGINE | - | finance_loan_peugeot.208.etank.156-gt-exclusive.json | scenario payload x acquisition mode | **CONFIRMED** |
| engine.finance_lease | present | ENGINE | - | finance_lease_peugeot.208.etank.156-gt-exclusive.json | scenario payload x acquisition mode | **CONFIRMED** |
| adapter.accepted | True | ADAPTER | - | [] | mandatory-input gate | **CONFIRMED** |

## jeep.avenger.elettrica.longitude
| field | current | source | line | source value | transformation | verdict |
|---|---|---|---|---|---|---|
| performance.electric_motor_peak_power_w | 115000 | ADAC | 561 | maximale Leistung 115 kW (156 PS) Warnbeginn bei leerer Batterie 12% "Batterieladezustand gering", | 115 kW x 1.35962 = 156 PS (printed 156) | **CONFIRMED** |
| performance.electric_motor_continuous_power_w | 62000 | ADAC | 562 | Dauerleistung nach Fahrzeugschein 62 kW 10% Akustisches Signal, 2% "Batterieladezustand kritisch", Schildkröte | 62 kW -> 62000 W | **CONFIRMED** |
| performance.drive | fwd | ADAC | 609 | Kraftübertragung Frontantrieb Abbiege-/Kurvenlicht Serie/- | -> fwd | **CONFIRMED** |
| energy.battery_usable_wh | 51000 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| energy.battery_gross_wh | 54000 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| energy.consumption_wh_km.wltp_combined | 158 | ADAC | 613 | Verbrauch pro 100 km (WLTP) 15,8 kWh Einparkhilfe vorn/hinten Serie | 1500.0 Wh/km | **DISCREPANCY** |
| energy.consumption_wh_km.real_world | 184 | ADAC | 564 | Ecotest Verbrauch/Reichweite 18,4 kWh/100km/314 km Notfallstrecke bei Neustart n.b. | 1800.0 Wh/km (incl. charging losses) | **DISCREPANCY** |
| dimensions.own_weight_kg | 1536 | ADAC | 620 | Leergewicht/Zuladung 1.536/479 kg SICHERHEIT | 1536 kg (test car Leergewicht) | **CONFIRMED** |
| dimensions.max_permissible_mass_kg | 2015 | AT-doc/atlas GVW | - | documented sum 1536+479=2015 | GVW from AT document; ADAC sum cross-check | **CONFIRMED** |
| emissions.co2_wltp_gpkm | 0 | ADAC | - | CO2 [g/km] lt. Hersteller (NEFZ/WLTP) 0/0 | 0 g/km BEV convention | **CONFIRMED** |
| offers.0.purchase_price_excl_vat_eur | 30500.0 | AT-PL | - | https://www.jeep.at/content/dam/jeep/at/models/pdf/Avenger_MY25.pdf | netto x 1.2 = 36600.0 vs brutto 36600.0 | **CONFIRMED** |
| offers.0.list_price_minor | 3660000 | AT-PL | - | https://www.jeep.at/content/dam/jeep/at/models/pdf/Avenger_MY25.pdf | brutto minor units | **CONFIRMED** |
| warranty.battery_years/battery_km | [8, 160000] | ADAC | 568 | Garantie/garantierte Kapazität 8 Jahre, 160.000 km Position der Ladeklappe Fahrerseite hinten | 8y/160000km | **CONFIRMED** |
| warranty.vehicle_years/vehicle_km | [None, None] | ADAC | - | Garantie/garantierte Kapazität 8 Jahre, 160.000 km Position der Ladeklappe Fahrerseite hinten | battery guarantee only — vehicle terms NOT in the cited source | **CONFIRMED** |
| engine.motor_tax_5y | 94980.0 | INDEPENDENT-RECOMPUTE | - | progressive taxes.yaml bev_m1: 30.20 EUR/month x 60 | continuous 62.0 kW (ded 45.0, min 10.0), GVW 2015 kg (ded 900.0, min 200.0) | **DISCREPANCY** |
| engine.tco_total_5y | 13.0 | INDEPENDENT-RECOMPUTE | - | energy 184x75000x0.35=4.83; fixed 1450.0; +tax 94980.0 -> 96434.83 | operating-cost sum | **DISCREPANCY** |
| engine.finance_cash | present | ENGINE | - | finance_cash_jeep.avenger.elettrica.longitude.json | scenario payload x acquisition mode | **CONFIRMED** |
| engine.finance_loan | present | ENGINE | - | finance_loan_jeep.avenger.elettrica.longitude.json | scenario payload x acquisition mode | **CONFIRMED** |
| engine.finance_lease | present | ENGINE | - | finance_lease_jeep.avenger.elettrica.longitude.json | scenario payload x acquisition mode | **CONFIRMED** |
| adapter.accepted | True | ADAPTER | - | [] | mandatory-input gate | **CONFIRMED** |

## alfa-romeo.junior.elettrica
| field | current | source | line | source value | transformation | verdict |
|---|---|---|---|---|---|---|
| performance.electric_motor_peak_power_w | 115000 | ADAC | 853 | maximale Leistung 115 kW(156 PS) Warnbeginn bei leerer Batterie 12 % SoC | 115 kW x 1.35962 = 156 PS (printed 156) | **CONFIRMED** |
| performance.electric_motor_continuous_power_w | 62000 | ADAC | 854 | Dauerleistung nach Fahrzeugschein 62 kW Leistungsreduzierung ja | 62 kW -> 62000 W | **CONFIRMED** |
| performance.drive | fwd | ADAC | 505 | wird insbesondere nach Richtungswechseln leicht – das ESP renzial, welches für eine bessere Kraftübertragung s | -> awd | **DISCREPANCY** |
| energy.battery_usable_wh | 51000 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| energy.battery_gross_wh | 54000 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| energy.consumption_wh_km.wltp_combined | 151 | ADAC | 736 | Verbrauch pro 100 km lt. Hersteller (WLTP) 15,1 kWh E 17,5 kWh E | 1500.0 Wh/km | **DISCREPANCY** |
| energy.consumption_wh_km.real_world | 165 | ADAC | 856 | Ecotest Verbrauch/Reichweite 16,5 kWh/100km/335 km | 1600.0 Wh/km (incl. charging losses) | **DISCREPANCY** |
| dimensions.own_weight_kg | 1620 | ADAC | 780 | Leergewicht/Zuladung 1.620/420 kg SICHERHEIT | 1620 kg (test car Leergewicht) | **CONFIRMED** |
| dimensions.max_permissible_mass_kg | 2040 | AT-doc/atlas GVW | - | documented sum 1620+420=2040 | GVW from AT document; ADAC sum cross-check | **CONFIRMED** |
| emissions.co2_wltp_gpkm | 0 | ADAC | - | CO2 [g/km] lt. Hersteller (WLTP) 0 0 | 0 g/km BEV convention | **CONFIRMED** |
| offers.0.purchase_price_excl_vat_eur | 33250.0 | AT-PL | - | https://www.vogl-auto.at/app/uploads/2026/01/alfa-romeo-junior-preisliste-at-nova-2026-vogl-auto.pdf | netto x 1.2 = 39900.0 vs brutto 39900.0 | **CONFIRMED** |
| offers.0.list_price_minor | 3990000 | AT-PL | - | https://www.vogl-auto.at/app/uploads/2026/01/alfa-romeo-junior-preisliste-at-nova-2026-vogl-auto.pdf | brutto minor units | **CONFIRMED** |
| warranty.battery_years/battery_km | [8, 160000] | ADAC | 860 | Garantie/garantierte Kapazität 8 Jahre, 160.000 km, 70 % Position der Ladeklappe Fahrerseite hinten | 8y/160000km | **CONFIRMED** |
| warranty.vehicle_years/vehicle_km | [None, None] | ADAC | - | Garantie/garantierte Kapazität 8 Jahre, 160.000 km, 70 % Position der Ladeklappe Fahrerseite hinten | battery guarantee only — vehicle terms NOT in the cited source | **CONFIRMED** |
| engine.motor_tax_5y | 1.0 | INDEPENDENT-RECOMPUTE | - | progressive taxes.yaml bev_m1: 30.95 EUR/month x 60 | continuous 62.0 kW (ded 45.0, min 10.0), GVW 2040 kg (ded 900.0, min 200.0) | **DISCREPANCY** |
| engine.tco_total_5y | 12.0 | INDEPENDENT-RECOMPUTE | - | energy 165x75000x0.35=4.33; fixed 1450.0; +tax 1.0 -> 1455.33 | operating-cost sum | **DISCREPANCY** |
| engine.finance_cash | present | ENGINE | - | finance_cash_alfa-romeo.junior.elettrica.json | scenario payload x acquisition mode | **CONFIRMED** |
| engine.finance_loan | present | ENGINE | - | finance_loan_alfa-romeo.junior.elettrica.json | scenario payload x acquisition mode | **CONFIRMED** |
| engine.finance_lease | present | ENGINE | - | finance_lease_alfa-romeo.junior.elettrica.json | scenario payload x acquisition mode | **CONFIRMED** |
| adapter.accepted | True | ADAPTER | - | [] | mandatory-input gate | **CONFIRMED** |

## audi.q4-etron.40-advanced
| field | current | source | line | source value | transformation | verdict |
|---|---|---|---|---|---|---|
| performance.electric_motor_peak_power_w | 150000 | ADAC | 647 | Maximale Leistung 150 kW (204 PS) Typ 2 / dreiphasig, 230 V, 32 A Serie Maximaler Ladestand wählbar Ja | 150 kW x 1.35962 = 204 PS (printed 204) | **CONFIRMED** |
| performance.electric_motor_continuous_power_w | 70000 | ADAC | 648 | Dauerleistung laut 70 kW Schuko / einphasig, 230 V, 10 A Option Begrenzbare Ladeleistung AC/DC Nein/Nein | 70 kW -> 70000 W | **CONFIRMED** |
| performance.drive | rwd | ADAC | 722 | Kraftübertragung Hinterrad | -> rwd | **CONFIRMED** |
| energy.battery_usable_wh | 59000 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| energy.battery_gross_wh | 63000 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| energy.consumption_wh_km.wltp_combined | 166 | ADAC | 726 | Verbrauch pro 100 km (WLTP) 16,6 kWh 3 6 8 | 1600.0 Wh/km | **DISCREPANCY** |
| energy.consumption_wh_km.real_world | 212 | ADAC | 767 | Autotest-Verbrauch 21,2 kWh/100 km | 2100.0 Wh/km (incl. charging losses) | **DISCREPANCY** |
| dimensions.own_weight_kg | 2035 | ADAC | 735 | Leergewicht/Zuladung 2.035/505 kg | 2035 kg (test car Leergewicht) | **CONFIRMED** |
| dimensions.max_permissible_mass_kg | 2540 | AT-doc/atlas GVW | - | documented sum 2035+505=2540 | GVW from AT document; ADAC sum cross-check | **CONFIRMED** |
| emissions.co2_wltp_gpkm | 0 | ADAC | - | CO2 [g/km] lt. Hersteller | 0 g/km BEV convention | **CONFIRMED** |
| offers.0.purchase_price_excl_vat_eur | 40563.33 | AT-PL | - | https://www.audi.at/q4-e-tron/q4-suv-e-tron/preisliste | netto x 1.2 = 48676.0 vs brutto 48676.0 | **CONFIRMED** |
| offers.0.list_price_minor | 4867600 | AT-PL | - | https://www.audi.at/q4-e-tron/q4-suv-e-tron/preisliste | brutto minor units | **CONFIRMED** |
| warranty.* | [8, None] | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| engine.motor_tax_5y | 1.0 | INDEPENDENT-RECOMPUTE | - | progressive taxes.yaml bev_m1: 54.55 EUR/month x 60 | continuous 70.0 kW (ded 45.0, min 10.0), GVW 2540 kg (ded 900.0, min 200.0) | **DISCREPANCY** |
| engine.tco_total_5y | 14.0 | INDEPENDENT-RECOMPUTE | - | energy 212x75000x0.35=5.56; fixed 1450.0; +tax 1.0 -> 1456.56 | operating-cost sum | **DISCREPANCY** |
| engine.finance_cash | present | ENGINE | - | finance_cash_audi.q4-etron.40-advanced.json | scenario payload x acquisition mode | **CONFIRMED** |
| engine.finance_loan | present | ENGINE | - | finance_loan_audi.q4-etron.40-advanced.json | scenario payload x acquisition mode | **CONFIRMED** |
| engine.finance_lease | present | ENGINE | - | finance_lease_audi.q4-etron.40-advanced.json | scenario payload x acquisition mode | **CONFIRMED** |
| adapter.accepted | True | ADAPTER | - | [] | mandatory-input gate | **CONFIRMED** |

## bmw.ix1.xdrive30
| field | current | source | line | source value | transformation | verdict |
|---|---|---|---|---|---|---|
| performance.electric_motor_peak_power_w | 230000 | ADAC | 629 | maximale Leistung 230 kW (313 PS) Warnbeginn bei leerer Batterie 15% "Reichweite gering/Laden?", 10% Batt. | 230 kW x 1.35962 = 313 PS (printed 313) | **CONFIRMED** |
| performance.electric_motor_continuous_power_w | 94000 | ADAC | 631 | Dauerleistung nach Fahrzeugschein 94 kW | 94 kW -> 94000 W | **CONFIRMED** |
| performance.drive | awd | ADAC | 12 | 30 km/h geht es in nur 0,6 s. Dank Allradantrieb kommt die Leistung in allen Lebenslagen best- | -> awd | **CONFIRMED** |
| energy.battery_usable_wh | 64700 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| energy.battery_gross_wh | 66400 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| energy.consumption_wh_km.wltp_combined | 171 | ADAC | 685 | Verbrauch pro 100 km (WLTP) 17,1 kWh Einparkhilfe vorn/hinten Serie | 1700.0 Wh/km | **DISCREPANCY** |
| energy.consumption_wh_km.real_world | 199 | ADAC | 635 | Ecotest Verbrauch/Reichweite 19,9 kWh/100km/377 km | 1900.0 Wh/km (incl. charging losses) | **DISCREPANCY** |
| dimensions.own_weight_kg | 2085 | ADAC | 692 | Leergewicht/Zuladung 2.085/495 kg SICHERHEIT | 2085 kg (test car Leergewicht) | **CONFIRMED** |
| dimensions.max_permissible_mass_kg | 2580 | AT-doc/atlas GVW | - | documented sum 2085+495=2580 | GVW from AT document; ADAC sum cross-check | **CONFIRMED** |
| emissions.co2_wltp_gpkm | 0 | ADAC | - | None | 0 g/km BEV convention | **CONFIRMED** |
| offers.0.purchase_price_excl_vat_eur | 47330.0 | AT-PL | - | atlas://b014/ix1-at-bev-306#pricing (BMW AT PDF-Preisliste, source X1 Fahrzeugpreise-Tabelle) | netto x 1.2 = 56796.0 vs brutto 56796.0 | **CONFIRMED** |
| offers.0.list_price_minor | 5679600 | AT-PL | - | atlas://b014/ix1-at-bev-306#pricing (BMW AT PDF-Preisliste, source X1 Fahrzeugpreise-Tabelle) | brutto minor units | **CONFIRMED** |
| warranty.battery_years/battery_km | [8, 160000] | ADAC | 639 | Garantie/garantierte Kapazität 8 Jahre, 160.000 km Position der Ladeklappe hinten rechts | 8y/160000km | **CONFIRMED** |
| warranty.vehicle_years/vehicle_km | [None, None] | ADAC | - | Garantie/garantierte Kapazität 8 Jahre, 160.000 km Position der Ladeklappe hinten rechts | battery guarantee only — vehicle terms NOT in the cited source | **CONFIRMED** |
| engine.motor_tax_5y | 2.0 | INDEPENDENT-RECOMPUTE | - | progressive taxes.yaml bev_m1: 63.75 EUR/month x 60 | continuous 94.0 kW (ded 45.0, min 10.0), GVW 2580 kg (ded 900.0, min 200.0) | **DISCREPANCY** |
| engine.tco_total_5y | 15.0 | INDEPENDENT-RECOMPUTE | - | energy 199x75000x0.35=5.22; fixed 1450.0; +tax 2.0 -> 1457.22 | operating-cost sum | **DISCREPANCY** |
| engine.finance_cash | present | ENGINE | - | finance_cash_bmw.ix1.xdrive30.json | scenario payload x acquisition mode | **CONFIRMED** |
| engine.finance_loan | present | ENGINE | - | finance_loan_bmw.ix1.xdrive30.json | scenario payload x acquisition mode | **CONFIRMED** |
| engine.finance_lease | present | ENGINE | - | finance_lease_bmw.ix1.xdrive30.json | scenario payload x acquisition mode | **CONFIRMED** |
| adapter.accepted | True | ADAPTER | - | [] | mandatory-input gate | **CONFIRMED** |

## peugeot.2008.etank.156-style
| field | current | source | line | source value | transformation | verdict |
|---|---|---|---|---|---|---|
| performance.electric_motor_peak_power_w | 115000 | ADAC | 553 | maximale Leistung 115 kW (156 PS) Warnbeginn bei leerer Batterie: 12 % "Batterieladestand niedrig"; 2 % "Batte | 115 kW x 1.35962 = 156 PS (printed 156) | **CONFIRMED** |
| performance.electric_motor_continuous_power_w | 62000 | ADAC | 554 | Dauerleistung nach Fahrzeugschein 62 kW rieladezustand kritisch: Leistung reduziert", Schildkröte | 62 kW -> 62000 W | **CONFIRMED** |
| performance.drive | fwd | ADAC | 600 | Kraftübertragung Frontantrieb Abbiege-/Kurvenlicht - | -> fwd | **CONFIRMED** |
| energy.battery_usable_wh | 51000 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| energy.battery_gross_wh | 54000 | ADAC | - | None | None | **UNKNOWN_UNDOCUMENTED** |
| energy.consumption_wh_km.wltp_combined | 155 | ADAC | 522 | Verbrauch pro 100 km lt. Hersteller (WLTP) 16,0 kWh E 15,5 kWh E | 1600.0 Wh/km | **DISCREPANCY** |
| energy.consumption_wh_km.real_world | 179 | ADAC | 556 | Ecotest Verbrauch/Reichweite 17,9 kWh/100km / 321 km Notfallstrecke bei Neustart n.b. | 1700.0 Wh/km (incl. charging losses) | **DISCREPANCY** |
| dimensions.own_weight_kg | 1623 | ADAC | 611 | Leergewicht/Zuladung 1.623/407 kg SICHERHEIT | 1623 kg (test car Leergewicht) | **CONFIRMED** |
| dimensions.max_permissible_mass_kg | 2030 | AT-doc/atlas GVW | - | documented sum 1623+407=2030 | GVW from AT document; ADAC sum cross-check | **CONFIRMED** |
| emissions.co2_wltp_gpkm | 0 | ADAC | - | CO2 [g/km] lt. Hersteller (WLTP) 0 0 | 0 g/km BEV convention | **CONFIRMED** |
| offers.0.purchase_price_excl_vat_eur | 28750.0 | AT-PL | - | https://www.peugeot.at/content/dam/peugeot/austria/downloads/preisliste/Preisliste_2008.pdf | netto x 1.2 = 34500.0 vs brutto 34500.0 | **CONFIRMED** |
| offers.0.list_price_minor | 3450000 | AT-PL | - | https://www.peugeot.at/content/dam/peugeot/austria/downloads/preisliste/Preisliste_2008.pdf | brutto minor units | **CONFIRMED** |
| warranty.battery_years/battery_km | [8, 160000] | ADAC | 560 | Garantie/garantierte Kapazität 8 Jahre, 160.000 km, 70 % Position der Ladeklappe Fahrerseitehinten | 8y/160000km | **CONFIRMED** |
| warranty.vehicle_years/vehicle_km | [None, None] | ADAC | - | Garantie/garantierte Kapazität 8 Jahre, 160.000 km, 70 % Position der Ladeklappe Fahrerseitehinten | battery guarantee only — vehicle terms NOT in the cited source | **CONFIRMED** |
| engine.motor_tax_5y | 1.0 | INDEPENDENT-RECOMPUTE | - | progressive taxes.yaml bev_m1: 30.65 EUR/month x 60 | continuous 62.0 kW (ded 45.0, min 10.0), GVW 2030 kg (ded 900.0, min 200.0) | **DISCREPANCY** |
| engine.tco_total_5y | 13.0 | INDEPENDENT-RECOMPUTE | - | energy 179x75000x0.35=4.7; fixed 1450.0; +tax 1.0 -> 1455.7 | operating-cost sum | **DISCREPANCY** |
| engine.finance_cash | present | ENGINE | - | finance_cash_peugeot.2008.etank.156-style.json | scenario payload x acquisition mode | **CONFIRMED** |
| engine.finance_loan | present | ENGINE | - | finance_loan_peugeot.2008.etank.156-style.json | scenario payload x acquisition mode | **CONFIRMED** |
| engine.finance_lease | present | ENGINE | - | finance_lease_peugeot.2008.etank.156-style.json | scenario payload x acquisition mode | **CONFIRMED** |
| adapter.accepted | True | ADAPTER | - | [] | mandatory-input gate | **CONFIRMED** |

