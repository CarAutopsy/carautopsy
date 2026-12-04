# EEA fuel type (Ft) and fuel mode (Fm) codes by reporting year

Issue #226 (G7). This file records which year-specific code lists were reviewed
before any reporting year is enabled in `scripts/validate_bulk_source.py`.
Only years in `FUEL_CONTRACT_EVIDENCE` are classified. Years in
`FUEL_CONTRACT_PENDING` have been reviewed but stay `unverified_year`.

Sources: European Commission, "Guidelines on monitoring and reporting CO2
emissions from light-duty vehicles" for Member States, from CIRCABC (Monitoring
of CO2 emissions from cars and vans > Member States). Guest access, retrieved
2026-12-03. Download pattern: `https://circabc.europa.eu/sd/a/<document id>/`.

| Reporting year | Guideline | Section | PDF sha256 | Status |
|---|---|---|---|---|
| 2019 | Version 11, December 2019 | 3.2.19 | `5849a95a0f2057591d239315487e9b16c5e30116db895e512785e72e066a9763` | enabled |
| 2020 | "MS Guidelines 2020(2021)", Version 12, December 2020 | 3.2.20 | `47168bba08496696397b38af3db451ce2d3079f212293368161f61540334c134` | enabled |
| 2021 | "MS Guidelines 2021(2022)", Version 14, January 2022 | 3.2.19 | `80c8b1acb9f51ee9210c0b7c15c1e28ca2bb06e590e341135378b241246a0aa4` | pending |
| 2022 | "MS Guidelines 2022(2023)", Version 15, December 2022 | 3.2.19 | `72d31eb4ab18a8ddf89c28b7771483af25409cd0935990d72315033dde416672` | pending |
| 2023 | "MS Guidelines 2023(2024)", Version 16, November 2023 | 3.2.18 | `8a46362589ca40f46ea9c502b75e403b4b2790b5c38f886c3ea12ceb2960336a` | pending |
| 2024 | "MS Guidelines 2024(2025)", Version 17, November 2024 | 3.2.18 | `afdaf25fcc942ca4ae85a97f123aacd8e47813baee6997a1fcc9bcb9b18c0e1a` | pending |
| 2025 | "MS Guidelines 2025 (reporting year 2026)", Version 18, December 2025 | 3.2.18 | `96d48224b99396fc2d6926a8c62f2e5cfe615e28e08bdbf09dc638f485c58849` | pending |

Before this change, #227 cited Version 11 for reporting year 2020. That was
wrong: Version 11 is the 2019 guideline. The Ft/Fm table is the same in both
versions, so the mapping does not change. Only the citation was corrected.

## Ft/Fm table

The table is identical in the 2019–2023 guidelines:

- **M** (mono-fuel): Petrol, Diesel, LPG, NG, Hydrogen.
- **B** (bi-fuel): LPG for Petrol-LPG, NG-biomethane for Petrol-NG, Hydrogen for Petrol-hydrogen.
- **F** (flex-fuel): E85.
- **E** (electric): Electric.
- **P** (off-vehicle-charging hybrid): a fuel/electric combination (Petrol/Electric, E85/Electric, Diesel/Electric or Hydrogen/Electric). CO2 is the weighted combined value.
- **H** (non-off-vehicle-charging hybrid): the single fuel type from the CoC (Petrol, E85 or Diesel).

What changes in 2024 and 2025 (Versions 17–18):

- Petrol-NG bi-fuel is reported as Ft `NG`, not `NG-biomethane`.
- Fm `E` must not be used for P or H hybrids, or for fuel-cell vehicles (which report M).
- Ec (engine capacity) is left blank for battery-electric and hydrogen vehicles.

Enabling 2024+ therefore needs its own permitted-pairs table, because `NG` would be allowed with `B`.

## Other field changes

The 2021 "change of parameters" note (CIRCABC, PDF sha256
`483800d41879a650e4ca66904c77c8332d952984b8103a0207a311dd6cdf31d2`) changes these fields:

- **Ewltp:** CoC 49.4, the combined value, or the weighted combined value for P.
- **Enedc:** only for vehicles below 50 g/km.
- **Ep:** for a PHEV, the combustion-engine value.
- **Dr** (date of first registration, `YYYY-MM-DD`): new. It is optional in the 2021 XSD and mandatory for registrations from 2022.

`Dr` is the only first-registration date the EEA can provide. Until a
post-2020 year is enabled, every mapped row keeps
`registration.dataset_year_proxy` and never sets `first_registration_date`
(#228, #215).

## Submission schema (cars-detailed.xsd) differs from the guidelines

| Schema | Ft pattern | Fm pattern | sha256 |
|---|---|---|---|
| 2019 | Petrol, LPG, NG, Hydrogen, E85, Diesel, Electric, Petrol/Electric, E85/Electric, Diesel/Electric (no NG-biomethane, no Hydrogen/Electric) | `M`, `B`, `F`, `E` only (no P or H) | `9e05393f73bc79f0677d7078188e2140aaf94985c2ec718c72294de806ef7f8f` |
| 2020 | same as 2019 | any single letter | `1d017c3cc88119e0eae7a9bd1e2b78f6f9344f0759d613fedd83a2db4d31085a` |
| 2021 | same as 2019 | any single letter; adds `Dr` (`xsd:date`, optional) | `b429cc16149f3655cb0626d4d5f37e287771da76d2108717fba5af4117fbcd7c` |

The XSD constrains Member State submissions, not the published EEA dataset.
It does not constrain modes P and H, which the guidelines define. The mapper
therefore keeps the guideline table as the authority for code meaning. A pair
outside that table classifies as `inconsistent` or `unknown`, never as a
powertrain.

## Not reviewed

- **Regulation (EU) 2021/392 and Annex II of the consolidated Regulation (EU) 2019/631:** EUR-Lex returned HTTP 202 with an empty body to automated retrieval. These were not bypassed, so they are not reviewed. The guideline tables above are the Commission's implementing guidance for those annexes.
- **Published EEA final datasets for 2021–2025:** no sample has been committed, so their value spelling (for example the case of `petrol/electric`) is unverified.

## Steps to enable a pending year

1. Commit an EEA dataset sample for that year.
2. Add a year-specific permitted-pairs table if the year differs from 2019–2020 (2024+ does).
3. Map `Dr` to an evidenced `first_registration_date` with its own provenance.
4. Move the year from `FUEL_CONTRACT_PENDING` to `FUEL_CONTRACT_EVIDENCE`.
5. Get owner acceptance.
