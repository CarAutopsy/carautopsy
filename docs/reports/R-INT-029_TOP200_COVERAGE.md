# R-INT-029 Top-200 Coverage (research batches 6-7)

Pilot mode (R-INT-025/026 rules): best available value; uncertainty is a label, not a block.
Research answers are never `verified`: class primary from an official domain lands as confidence
`secondary`, everything else as `secondary-low`, range midpoints / computed GVW as `derived`; every
applied field is flagged `needs_research`. Verified values are never touched; a filled non-verified
value is replaced only by a strictly better source. EU running-order weights (incl. driver) go to
`at_own_weight_kg` minus 75 kg; DIN/Eigengewicht as is. ICE displacement goes to the
`engine_displacement_cm3` assertion, CO2 to `wltp_co2_g_km` (PHEV weighted ->
`wltp_co2_weighted_g_km`) and fuel consumption to `wltp_consumption_l_100km` / `_kwh_100km` - the
existing AT/DE tax-engine fields. F04: no electric power on pure-ICE rows.

Input: `R9_BATCH_6.json` + `R9_BATCH_7.json` (141 trims across 40 top-200 families, ranks 135-183)
and `TOP200_DE_AT_CH.json` -> committed digest `data/inventory/rosetta_r_int_029_digest.json`.
Ledger: **1670 -> 1795 configurations** (+125); 16 trims matched existing hardware and filled it
(122 fill values in the digest = 86 spec fills + 11 displacement assertions + 17 price observations
applied, plus 7 skipped as not-a-better-source and 1 skipped on a verified value).

## Identity matching

Each trim is matched to an existing config by make, model family, powertrain, power,
battery/displacement and drivetrain (fuel-aware, powertrain-authoritative BEV/PHEV detection,
explicit-drivetrain hard check, name-power fallback for empty shells). Beyond R-INT-028 this adds:
KBA family aliases ("MG RX6" = MG HS), empty-shell matching (a research trim fills a shell instead
of adding a second row), and name kW/PS-token matching where sources print conflicting power
(106 vs 107 kW Jeep Compass e-Hybrid; PS-only Jeep Compass 1.6 PHEV). No second row was created for
hardware that already exists: the MG HS PHEV, both Q7 diesels, the T03 shell, both 5008 hybrids,
both Junior Ibrida rows, three Symbioz, two Rafale and both Compass e-Hybrid rows were filled, not
duplicated.

## Families covered (rank | family | trims | matched/filled | added)

| rank | make | family | trims | matched | added |
|---:|---|---|---:|---:|---:|
| 135 | MG | RX6 (= HS) | 3 | 1 | 2 |
| 136 | Audi | Q7 | 4 | 2 | 2 |
| 137 | Toyota | RAV4 | 4 | 0 | 4 |
| 139 | Mercedes-Benz | Citan / EQT | 9 | 0 | 9 |
| 141 | Leapmotor | T03 | 1 | 1 | 0 |
| 142 | Toyota | bZ4X | 3 | 0 | 3 |
| 143 | Peugeot | 5008 | 2 | 2 | 0 |
| 144 | BMW | iX | 4 | 0 | 4 |
| 145 | Mazda | 2 | 2 | 0 | 2 |
| 147 | Fiat | Panda (Grande Panda) | 1 | 1 | 0 |
| 148 | Ford | Capri (EV) | 3 | 0 | 3 |
| 149 | Alfa Romeo | Junior | 2 | 2 | 0 |
| 150 | Citroen | Jumpy/SpaceTourer | 6 | 0 | 6 |
| 151 | Volvo | 60 Series (S60/V60) | 3 | 0 | 3 |
| 152 | Renault | Symbioz | 3 | 3 | 0 |
| 153 | Renault | Kangoo | 6 | 0 | 6 |
| 154 | Renault | Rafale | 2 | 2 | 0 |
| 156 | Toyota | Proace / Proace City | 9 | 0 | 9 |
| 157 | Land Rover | Defender | 8 | 0 | 8 |
| 159 | Mercedes-Benz | S-Class | 7 | 0 | 7 |
| 161 | Polestar | 4 | 2 | 0 | 2 |
| 162 | Kia | Stonic | 2 | 0 | 2 |
| 163 | Hyundai | Bayon | 1 | 0 | 1 |
| 164 | Volkswagen | Crafter | 3 | 0 | 3 |
| 165 | Jeep | Compass | 2 | 2 | 0 |
| 166 | Peugeot | 408 / E-408 | 3 | 0 | 3 |
| 167 | BMW | X7 | 3 | 0 | 3 |
| 168 | Hyundai | Santa Fe | 3 | 0 | 3 |
| 170 | Land Rover | Range Rover Sport | 7 | 0 | 7 |
| 171 | BMW | Z4 | 3 | 0 | 3 |
| 172 | Mazda | CX-80 | 2 | 0 | 2 |
| 173 | BMW | X6 | 5 | 0 | 5 |
| 174 | Citroen | Berlingo | 5 | 0 | 5 |
| 175 | BMW | X4 | 6 | 0 | 6 |
| 176 | Porsche | Taycan | 5 | 0 | 5 |
| 177 | Nissan | Townstar | 2 | 0 | 2 |
| 178 | Renault | Espace | 1 | 0 | 1 |
| 180 | Renault | Arkana | 1 | 0 | 1 |
| 181 | Mitsubishi | Outlander | 1 | 0 | 1 |
| 183 | Suzuki | S-Cross | 2 | 0 | 2 |

## Configs added / filled per make

| Make | configs added | existing configs filled |
|---|---:|---:|
| Audi | 2 | 2 |
| BMW | 21 | 0 |
| Citroen | 11 | 0 |
| Fiat | 0 | 1 |
| Ford | 3 | 0 |
| Hyundai | 4 | 0 |
| Jeep | 0 | 2 |
| Kia | 2 | 0 |
| Alfa Romeo | 0 | 2 |
| Land Rover | 15 | 0 |
| Leapmotor | 0 | 1 |
| Mazda | 4 | 0 |
| Mercedes-Benz | 16 | 0 |
| MG | 2 | 1 |
| Mitsubishi | 1 | 0 |
| Nissan | 2 | 0 |
| Peugeot | 3 | 2 |
| Polestar | 2 | 0 |
| Porsche | 5 | 0 |
| Renault | 8 | 5 |
| Suzuki | 2 | 0 |
| Toyota | 16 | 0 |
| Volkswagen | 3 | 0 |
| Volvo | 3 | 0 |
| **total** | **125** | **16** |

New makes in the ledger: **Land Rover** (15 Defender / Range Rover Sport configs) and **Polestar**
(2 Polestar 4 configs); `scripts/shadow_pack.py` MAKES and `scripts/shadow_census.py` PRIORITY were
extended accordingly (selector ranks 32/33). Toyota RAV4/bZ4X/Proace, BMW iX/Z4/X4/X6/X7, Mercedes
Citan/EQT and S-Class, Porsche Taycan, Citroen Jumpy/SpaceTourer/Berlingo, Volvo S60/V60, VW
Crafter, Kia Stonic, Hyundai Bayon/Santa Fe, Ford Capri, Mazda 2/CX-80, Renault Espace/Arkana/Kangoo
(ICE), Mitsubishi Outlander, Nissan Townstar and Suzuki S-Cross entered as new families.

## Weights

Of the 120 trims with a printed own weight, 87 carried an EU running-order / EG-Leergewicht /
Tatsaechliche Masse / inkl. Fahrer label (-> `at_own_weight_kg` minus 75 kg) and 33 carried no
EU/driver annotation (stored as is). Examples: Audi Q7 3.0 TDI 2455 kg EU -> 2380; Toyota RAV4
2.5 PHEV 1920 kg EU -> 1845; BMW Z4 sDrive20i 1435 kg (no label) -> 1435; Polestar 4 2230 kg (no
label) -> 2230.

## Still-missing fields (trims of batches 6-7 supplying the field, of 141)

| field | trims with value | note |
|---|---:|---|
| powertrain | 141 | complete |
| peak_power_kw | 140 | Jeep Compass 1.6 PHEV prints PS only (matched by name token) |
| drivetrain | 139 | Peugeot 408 FWD not printed (omitted, not guessed) |
| gearbox | 136 | |
| wltp_consumption | 133 | |
| wltp_co2_g_km | 124 | |
| own_weight_kg | 120 | 21 trims without any weight (incl. all BMW X4 run-outs) |
| displacement_ccm | 104 | mostly PHEV/HEV system pages |
| gross_vehicle_weight_kg | 95 | |
| price_de_eur | 92 | |
| battery_usable_kwh | 62 | BEV/PHEV mostly covered; ICE/MHEV mostly n/a |
| wltp_range_km | 46 | BEV/PHEV only |
| price_at_eur | 36 | |
| electric_continuous_power_kw | 21 | 30-min rating printed only by Polestar/BMW iX/Taycan |
| model_year | 16 | |
| price_ch_chf | **0** | batches 6-7 record no CH price - none stored, none fabricated |

CH note: the CH storage path (`market_observations` market "CH", currency CHF, data only - the app
has no CH market) is unchanged and proven by the ledger: the R-INT-028 CH price observation
(Opel Astra Hybrid 145, 35710 CHF) survives this ingest intact, and every R-INT-029 price
observation is AT/DE EUR. `tests/test_r_int_029.py` asserts both.

## Safety

- No `config_id` lost vs `98b52d8b` (0); JSON and SQLite agree; Tesla baseline intact (26).
- No `verified` value changed (0); verified-field count unchanged (311).
- Per-field filled counts never lower (spec fields, assertions and price observations).
- `data/autobahn/top200_de_at_ch.json` extended in place (all 200 families already stored by
  R-INT-028; nothing recreated, sources kept).
