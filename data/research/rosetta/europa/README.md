# Rosetta Europa lane (R-EU bulk)

Lane: European bulk vehicle data acquisition via EEA DISCODATA SQL API.

## Source
- EEA DISCODATA SQL API: https://discodata.eea.europa.eu/
- CO2 cars database: https://co2cars.apps.eea.europa.eu/
- Tables: `[CO2Emission].[latest].[co2cars_2024Fv30]` (final 2024), `[CO2Emission].[latest].[co2cars_2025Pv31]` (provisional 2025), plus 2015-2023 final/provisional releases.

## Status (R-CL-005)
- Connectivity test: FAILED (HTTP 503 from discodata.eea.europa.eu and co2cars.apps.eea.europa.eu at verification time). No bounded queries executed.
- Schema inspection: pending connectivity.
- Raw downloads: staged outside Git (owner authorization required before large downloads).

## Constraints
- Preserve conflicting technical configurations; never deduplicate solely by commercial model name.
- Distinguish registration year vs model year, provisional vs final, registration observations vs unique configurations.
- Dataset-specific licensing to be confirmed before publication.
- Coordinate ingestion with Gemini.

## Peer lanes
- R-OC (OpenCode) DE recovery: PR #315 (preserved).
- R-CL CH/EU corpus: PR #314 (preserved).
