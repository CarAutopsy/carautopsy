# ROSETTA Europe III · Coverage and evidence register

17 December 2026 · Research only · No catalogue or financial changes

## Scope

Compared the [EV Database European overview](https://ev-database.org/) with 1,353 configurations on [Europe II](https://github.com/CarAutopsy/carautopsy/commit/e21069fb5474ecd1c93c76bf3b47f755412e0c2d) at inventory blob `917a2ae97079622fd0e07d57dd19bc7aba74a286`. The inventory includes multiple powertrains. The unit on the benchmark side is a listing. Two Tesla Model 3 RWD Highland listings carry the same title with different order periods. Both remain in the denominator. The overview includes vans and markets outside Austria and Germany.

The 1,572 headings split into 677 orderable, five upcoming and 890 discontinued. Among 66 makes with an orderable listing, 49 have some inventory presence. Any powertrain counts for make presence. The previous all-period filter comparison covered 80 makes, including inactive ones.

## Current listings

| Review queue | Count | Interpretation |
| --- | ---: | --- |
| absent_make | 89 | 17 normalized makes absent across the inventory |
| review_family | 241 | Make exists, family key has no candidate. Inspect alternate names, body styles and scope. |
| review_powertrain | 23 | Family exists with no explicit electric label among BEV, Elektrizitaet and Strom. Inspect unknowns and hybrids. |
| qualifier_conflict | 38 | Every explicit electric candidate conflicts with a supplied model year or drive designation. |
| review_variant | 286 | At least one candidate survives. Unknown qualifications remain unresolved. |

[Coverage by family](coverage.json) groups these queues into 229 current make and family combinations. Family keys deliberately group some trims and can separate aliases. No queue confirms an exact vehicle match. In particular, verify gross versus usable battery, model period, body, seats, drive, trim, market and provenance before creating or merging an identity. The comparison only reads the consolidated inventory. Other research files may hold additional evidence.

## Source recovery

[Observations](observations.json) separates 76 German ADAC records from 13 Austrian manufacturer price observations. Each URL identifies the source for that observation's fields. The German sample spans 13 makes including 11 of the 17 absent makes. Trim counts and benchmark listings have different granularity. Do not subtract these observations from the backlog.

- German values use ADAC Grundpreis, combined WLTP, peak system kW, Nennleistung, EU mass, gross vehicle weight, drive, HSN/TSN and capacity as labelled. Eight records provide net capacity only. Model start uses MM/YY and does not establish a price effective date. Numeric ADAC identifiers deduplicate alternate URLs. HSN/TSN alone cannot distinguish Uncharted Platinum and Platinum Plus or all battery options.
- Austrian Subaru MY2026 price sheets supply list prices. Promotional columns are excluded. AT Kodama, Hikari and Nozomi need equipment reconciliation with DE trims. Lexus entries are starting prices. Recheck the identical displayed Austrian Cayenne SUV and Coupé prices independently before any use.
- Require fresh source capture, usage rights, exact trim and effective period checks before acceptance. Keep Austrian own weight null until supported separately. No AT/DE joins, new configuration IDs or readiness flags are issued here.
- Outstanding absent makes without a German record in this batch are Bentley, Ferrari, Land Rover, LEPAS, Lynk & Co and VinFast. Verify actual AT/DE sale status separately. Review Volkswagen passenger vans, Volvo EX and Hyundai IONIQ alongside the absent makes.

## Repeat the comparison

Use an authorized local NDJSON export with one object per listing. Each object needs a unique string id, make, model without make prefix including qualifiers, and status of current, future or past. Preserve duplicate titles under distinct IDs. Map orderable since to current, orderable from to future and discontinued to past. A synthetic input example follows.

```json
{"id":"demo-1","make":"Example","model":"Estate AWD (MY25-27)","status":"current"}
```

```sh
node scripts/europe_iii_coverage.mjs data/inventory/consolidated_vehicle_inventory.json benchmark.ndjson > coverage.local.json
node scripts/europe_iii_coverage.mjs data/inventory/consolidated_vehicle_inventory.json benchmark.ndjson --detail > candidates.local.json
node --test tests/europe_iii_coverage.test.mjs
```

This snapshot used source heading line positions as temporary IDs. They are unsuitable for cross-date joins. The repository retains aggregates and independently sourced observations. The raw third-party catalogue stays outside the repository. Reproducing the exact counts requires the same source snapshot. The offline tests check classification, aggregate consistency and observation boundaries. They do not authenticate the source documents or approve prices.
