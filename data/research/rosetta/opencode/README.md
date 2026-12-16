# Rosetta OpenCode lane (R-OC)

Exclusive directory: `data/research/rosetta/opencode/`

## Primary collection (Mission A)

- `sources.json` - source inventory and access barriers
- `observations/de-hsn-tsn-*.jsonl` - 61,299 distinct DE HSN/TSN pairs from KBA FZ 6.1 (1 Jan 2024)
- `manifest.json` - file hashes, counts, input artifact hash
- `coverage.json` - per-country/system/make coverage
- `README.md` - this file

## AT Natcode

No public bulk Natcode dataset found. Genehmigungsdatenbank (GDB) requires Ermaechtigungsbescheid.
Source metadata recorded in sources.json; 0 observations. Access barrier reported.

## DE HSN/TSN

Source: KBA FZ 6.1 (stock by manufacturer + type, 1 Jan 2024). 61,299 distinct HSN/TSN pairs.
No M1 filter, no model year, no drivetrain in source. All observations status OBSERVED, identity_match_status UNMATCHED.

## Peer verification (Mission B)

Pending Cline CH/EU corpus freeze. Will be delivered in peer-check/.
