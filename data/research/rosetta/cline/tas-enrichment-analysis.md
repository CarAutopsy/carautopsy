# TAS technical-specification enrichment analysis (R-CL-002)

Question from the work order: which fields of the already-staged ASTRA TAS data can enrich the
existing vehicle inventory **without conflating Swiss and Austrian statutory values**?

Sources inspected (no new downloads):
- `TAS_Personenwagen.xlsb` (staged 2026-12-07, sha256 `675bbc14…`) — 170 columns, sheet `Personenwagen`.
- `govServices_TypeApproval_Schema.json` (official JSON schema, 2026-08-03).
- The official 4300-Datensaetze directory index (sizes only).

## 1. Fields available in the staged Personenwagen extract

| TAS field | Meaning (schema title) | Enrichment potential | Conflation guard |
|---|---|---|---|
| `maximumNetPower` (+ `engineSpeedMaximumNetPower`) | Leistung (maximum net power) | Engine/motor power for performance enrichment | ECE **maximum net power** as recorded by ASTRA. NOT the Austrian statutory power input and NOT necessarily the EEA 30-minute continuous power for EVs. Map only to a provenance-tagged `extensions.astra_tas.maximum_net_power_kw`, never into `performance.power_w` directly. |
| `maximumContinuousRatedPower` | Dauerleistung (continuous rated power) | Closest Swiss analogue to continuous power for BEVs | Only where non-empty; same `extensions.astra_tas` block; do not equate with EEA `ep (KW)` semantics. |
| `chMassOfTheVehicleInRunningOrderMinimum/Maximum` | Leermasse (mass in running order) | Curb-weight range | **Swiss Leermasse ≠ Austrian Eigengewicht** (different statutory definitions/rounding). Store under `extensions.astra_ch_weights` exactly as `scripts/astra_targa_adapter.py` already does, with `austrian_statutory_equivalence_verified: false`. Never write into `dimensions.own_weight_kg` or `dimensions.curb_mass_kg`. |
| `technicallyPermissibleMaximumLadenMassMinimum/Maximum` | Technisch zulässige Gesamtmasse | Max permissible mass | Austrian `max_permissible_mass_kg` is a statutory TCO input; keep the Swiss value in extensions only. |
| `chTechnicallyPermMassFrontAxle*`, `…RearAxle*`, `chTechnicallyPermMassRoof` | Axle loads, roof load | Detailed spec enrichment | Extensions only. |
| Tow-mass family (`chTechPermTowMass*`, `techPermMaxMassCombinTrail*`, `chTowFactor*`) | Braked/unbraked/turntable/semi-trailer tow masses, coupling load, tow factor | Tow-capacity spec (customer-visible, not statutory) | Extensions; not TCO inputs. |
| `chVehicleBodyFormCode`, seating/door counts, dimension fields | Body form, seating, dimensions | Spec enrichment | Technical data, not statutory; safe as provenance-tagged specs. |
| `driveType` (V/H/A), `chFuelType` (B/D/E/C/F/…), `chWorkingPrinciple`, `offVehicleChargingIndex` | Drive, fuel, working principle, externally-chargeable flag | Powertrain confirmation; the flag distinguishes BEV vs PHEV | Frozen observations already map B/D/E conservatively; other codes stay raw. |
| `gearboxEmissions1..4.chGearboxType` | Gearbox type per emission bundle | Transmission spec | Extensions. |
| `exhaustEmissionTreatmentType` | Abgasreinigung | Emission-tech spec | Extensions. |
| `chRemarks`, `chRemarksAddendum1..5`, `identificationRemarks` | Free-text remarks | Evidence context only | Do not parse into structured specs without evidence rules. |

## 2. Fields referenced but NOT in the Personenwagen extract

The schema's `Emissions` object defines consumption and emission **values** — `scConsumption`
(Super consumption), `tC_Consumption` (total consumption), `primaryEmissionCo/Thc/Nmhc/Nox/
ThcAndNox/Particulates/NrOfParticles`, `soundEmissionLevelCode`, plus the corresponding
approval numbers (`approvalNumberFuelConsumption`, `approvalNumberSoundEmission`,
`soundEmissionTestProcedureId`, …). The flattened Personenwagen workbook carries only the
approval-**number references** (`consumptionRegNr`, `soundRegNr`, `exhaustRegNr`,
`smokeRegNr`, `brakeRegNr`) — not the values.

The values live in the separate official extract **`TAS_Emission.csv` (88 MB)** and the
per-approval JSON files. **Not downloaded** — the work order forbids additional large
downloads without owner authorization. If the owner approves, `TAS_Emission.csv` (or the
4100-json-Files subset for priority makes) unlocks:
- fuel/energy consumption values (Swiss measured cycle — label carefully, not WLTP),
- CO2/NOx/PM emission values,
- sound-emission levels and test methods.

**No electric-motor or battery-capacity fields exist in the TAS Personenwagen schema.** For
BEVs, `maximumNetPower` / `maximumContinuousRatedPower` are the only power figures; battery
capacity must continue to come from the existing evidence lanes (EEA/motor atlas/OEM), not
from TAS.

## 3. Recommended integration shape (owner-gated; this document changes no code)

1. Extend the existing `extensions.astra_ch_weights` pattern of
   `scripts/astra_targa_adapter.py` with an `extensions.astra_tas` block carrying:
   `maximum_net_power_kw`, `maximum_continuous_rated_power_kw`,
   `mass_in_running_order_kg_min/max`, `technically_permissible_maximum_laden_mass_kg_min/max`,
   `drive_type_swiss`, `fuel_code_swiss`, `off_vehicle_charging_index` — each with a
   `source_ref` pointing at the pinned TAS release and row locator.
2. Every field keeps `austrian_statutory_equivalence_verified: false`; nothing flows into
   statutory TCO inputs (NoVA, motor tax, own-weight-dependent rules) without a separate
   owner-approved equivalence review.
3. Identity linkage stays many-to-many via the identifier observation contract
   (`candidate_config_ids` + `identity_match_status`), never a direct code→config join.

## 4. Priority makes check

Enrichment coverage is uniform across the release (the same 170 columns exist for every row),
so Tesla (190), Škoda (4,101) and VW (13,696) observations all carry the same enrichment
potential; empty cells remain `UNKNOWN` and are never zero-filled.

