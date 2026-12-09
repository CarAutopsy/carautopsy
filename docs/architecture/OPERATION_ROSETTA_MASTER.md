# OPERATION ROSETTA MASTER

**Priority:** P0 release blocker | **Status:** OWNER REVIEW / publication HOLD | **Scope:** Tesla Model 3/Y pilot, then FIRST100 AT/DE, then wider Europe. Architecture specification subordinate to #341 (Catalogue Truth); coordinate with #340, no parallel selector or competing data pipeline.

## 1. Decision and business objective

CarAutopsy is a financial application, not a showroom. A customer needs to find the exact car they own or intend to buy, then receive a defensible TCO calculation. A research observation, a technical configuration and a commercially orderable version are different entities. Do not equate catalogue record count with purchasable cars.

Preserve NEXUS, ROSETTA, raw provenance, the existing SQLite ledger and authoritative Python engine. Replace default-active heuristic filtering with deterministic, evidence-backed identity and offer projections. AI is an acquisition, extraction and review assistant, not an authority on vehicle identity. Freeze broad new ingestion until the Tesla pilot and schema acceptance pass; no destruction of historical research.

## 2. Completed first consolidation — Tesla pilot

Baseline: [PR #340 commit 271a1c4](https://github.com/CarAutopsy/carautopsy/commit/271a1c4bbc9ce9a675e1ddb7f88b5cbb9f0030f4), PUBLIC_ONLY inventory blob bfb8b12f40f46919001c73ee0aadda19c48f9dbb. Consolidation committed at [36ea569](https://github.com/CarAutopsy/carautopsy/commit/36ea569e39fb937dfa92a29aa8ce4646c321bdc5).

- [Machine-readable ledger reconciliation](https://github.com/CarAutopsy/carautopsy/blob/36ea569e39fb937dfa92a29aa8ce4646c321bdc5/data/inventory/tesla_commercial_reconciliation_pilot.json)
- [Reproducible generator](https://github.com/CarAutopsy/carautopsy/blob/36ea569e39fb937dfa92a29aa8ce4646c321bdc5/scripts/build_tesla_commercial_pilot.mjs)

| Model | Source records | Current-generation commercial candidate groups | Historical commercial families | Unresolved |
|---|---:|---:|---:|---:|
| Model 3 | 13 | 4 | 3 | 1 |
| Model Y | 11 | 4 | 3 | 0 |
| Total | 24 | 8 | 6 | 1 |

All 24 source IDs accounted for exactly once; 14 groups plus one unresolved observation; zero technical merges, deletions or financial promotions. Group membership and pairwise differing non-null spec fields are recorded. Current-generation group labels are candidate commercial aliases, not proven exact technical equivalence or current market eligibility. The generator's grouping and membership assertions were executed against the retrieved inventory; standalone Node tests, SQLite migration, live selector integration and independent audit have not been executed. The existing ledger remains authoritative for its original research records.

| Generation / model | Commercial families represented in pilot (record count) |
|---|---|
| Model 3 Highland | Base RWD (3), LR RWD (2), LR AWD (2), Performance AWD (2) |
| Model 3 Pre-Highland | Standard Range Plus (1), LR AWD (1), Performance (1) |
| Model 3 generation unknown | Standard Range RWD (1) — unresolved, no forced generation |
| Model Y Juniper | Base RWD (2), LR RWD (2), LR AWD (1), Performance AWD (1) |
| Model Y Pre-Juniper | Standard Range RWD (2), LR AWD (2), Performance (1) |

Examples of why technical deduplication must be evidence-based:
- Model Y Juniper Standard RWD undated vs MY2025: observed ranges 534 vs 525 km, AT own-weight values 1981 vs 1906 kg; the dated record also has 1981 kg curb weight. Different weight semantics or specification versions must be reconciled, not overwritten.
- Model Y Juniper LR RWD undated vs MY2025: WLTP consumption 14.2 vs 14.5 kWh/100 km, range 609 vs 603 km. Undated 114 kW continuous-power assertion cannot be assigned to MY2025 merely because the commercial label matches.
- Model Y Pre-Juniper LR AWD MY2021 vs MY2024: recorded usable battery 79 vs 75 kWh and peak power 338 vs 255 kW. Preserve separate technical candidates.
- Model 3 Highland Base RWD: dated MY2023, undated and MY2026 rows; the undated continuous-power observation (88 kW) cannot automatically complete a dated configuration. The unknown-generation row remains separate.
- Current Model Y base ledger ID links canonical source tesla.model-y.hinterradantrieb.rwd.json; the additional UI RWD label must be traced through actual engine/ledger mapping, not assumed a duplicate. Compare order code, homologation, applicability and source evidence first.

## 3. Manufacturer commercial truth

Tesla AT/DE configurator search snapshots reviewed 2026-12-09 show three product families for each model, with the Premium family split into two drivetrain choices. Expected observed lineup per model per market: base RWD, Premium Long Range RWD, Premium Long Range AWD, Performance AWD. This gives eight commercial families across two models, or sixteen model/version/market observations across AT and DE. Do not hardcode these counts. These are retrieved web snapshots (crawl ages vary), not captured immutable order receipts or proof of model year, MSRP, or identical technical specification. Some delivery estimates extend into 2027. Obtain fresh date-stamped direct OEM receipts before promotion.

| Model | Austria | Germany |
|---|---|---|
| Model 3 | [Official configurator](https://www.tesla.com/de_at/model3/design) | [Official configurator](https://www.tesla.com/de_de/model3/design) |
| Model Y | [Official configurator](https://www.tesla.com/de_at/modely/design) | [Official configurator](https://www.tesla.com/de_de/modely/design) |

Do not treat US offerings, Model Y L, historical trims, finance-linked monthly payments or approximate sources as current DACH list prices. A current commercial offer can exist while the exact technical link is unresolved. Show the version if commercial eligibility is established, but keep calculation blocked until an exact eligible technical configuration and required financial inputs are available.

## 4. Industry reference architecture

| Industry | Reference | What we adopt / limits |
|---|---|---|
| Parts | [TecAlliance Vehicle Identification](https://vehicle-identification.tecalliance.services/documentation/introduction), [VIN service notes](https://vehicle-identification.tecalliance.services/documentation/news) | KType technical IDs and VIN/plate identification; VIN may return multiple candidates; licensed access and coverage must be verified. |
| Tyres/wheels | [Wheel-Size API](https://api.wheel-size.com/v2/openapi/), [data fields](https://developer.wheel-size.com/api-data), [terms](https://developer.wheel-size.com/api-tos) | Model, generation, modification, year and market hierarchy; evaluate licensed catalogue endpoints only; user-initiated lookup restrictions prohibit indiscriminate crawling. |
| German insurance | [GDV type-class lookup](https://www.dieversicherer.de/versicherer/auto/typklassenabfrage) | HSN/TSN and registration-document values; continuous power is distinct from advertised peak power. Do not assume one code uniquely identifies every commercial trim. |
| Austrian valuation/insurance | [Eurotax Austria](https://eurotax.at/) | NatCode plus registration context; investigate licensing, permitted caching, redistribution, costs and sample coverage. |
| European registration evidence | [EEA CO2 passenger cars datasets](https://www.eea.europa.eu/en/datahub/datahubitem-view/fa8b1229-3db6-495d-b18e-9c9b3267c02b), [viewer](https://co2cars.apps.eea.europa.eu/) | Type approval, type/variant/version, registration period, power, mass and consumption fields; 2010–2025 datasets (2025 provisional). Registration is not production or current commercial availability. Verify data terms and fields. |

These interfaces demonstrate established deterministic identity approaches; they do not prove competitors never use AI or crawlers. Run a build-vs-buy assessment: request sample data, AT/DE coverage, pricing, refresh cadence, permitted use/retention/publication and identifier mapping quality. No purchase, credential sharing or restricted ingestion without owner approval. Do not scrape subscription systems or bypass access controls.

## 5. Target data model and migration

Extend existing SQLite schema with additive migrations, not a second master database. Stable internal IDs independent of display names, model years and mutable price. Source assertions are immutable and revisions auditable.

| Entity | Core fields / relationships |
|---|---|
| manufacturers, models | stable IDs, normalized names, aliases; model belongs to manufacturer |
| generations | model_id, generation_id, name/facelift alias, evidence-backed production interval, region scope, precision and status |
| body_styles / generation_bodies | normalized body code and evidence-backed availability |
| commercial_versions | generation_id, body relationship, stable family ID, localized name/alias, trim and drivetrain code; aliases may be market- and time-scoped |
| technical_configurations | stable technical ID, generation/body, motor/engine, drivetrain, battery, homologation identifiers, independently evidenced applicability periods and specification assertions |
| commercial_technical_links | many-to-many commercial version to exact technical IDs, market/time applicability, match status and evidence |
| market_offers | sale market, commercial ID, optional confirmed technical link, order code, offer validity, observation timestamp, availability state, price basis/currency/VAT, evidence and rights |
| vehicle_identifiers | namespace + market + code (preserve leading zeroes), exact/ambiguous/family/partial mapping, effective period, source and rights |
| source_assertions / reconciliation | original source ID, value/unit, semantic type, retrieval date, evidence class, rights, supersession, conflicts, match rationale; retain existing NEXUS/ROSETTA IDs |

Generation and technical applicability need separate intervals. Use explicit precision (day/month/year/unknown), inclusive/exclusive interval conventions, evidence status and open-end flag. Unknown endpoints are not infinite dates. Do not infer a production interval from first/last registration, a model-year label, a price date, or min/max sparse observations. A documented generation span can authorize generation discovery but not a specific battery/mass/power configuration. Support market-specific rollout and overlapping facelifts. Keep distinct: manufacture date, model year, first registration, purchase date, offer validity, publication/retrieval timestamps and scenario registration date.

Tesla pilot: Pre-Highland/Highland and Pre-Juniper/Juniper become generation entities. Existing Model Y 2021/2024 observations and 2023 historical German price do not prove exact 2022/2023 configuration periods. Resolve generation and body through verified production evidence; retrieve exact applicable variants from OEM/homologation/CoC or licensed sources. If no exact applicability exists, allow explicitly labelled research discovery, never calculation. Preserve older Model 3 variants not represented in the current pilot; six historical groups are not a complete historical catalogue.

## 6. Deterministic customer selection contract

New-car mode: select sale market (default registration country, explicit separate import case), as-of date, make/model, eligible commercial offers; expose only confirmed, in-period, rights-allowed offerings. No default ACTIVE_NEW; missing evidence = UNKNOWN. Offer validity is independent of model year. Replace hardcoded "2026 MSRP" with evidence-derived dates; if model year is unknown, do not invent it. Registration country determines tax rules; interface language determines labels; neither implies sale availability.

Used mode: select manufacture year/date or explicit first-registration basis, model and applicable generation/body from verified intervals. If exactly one valid generation/body, auto-select and omit blank options. If multiple genuine matches, ask for version or technical discriminator (battery, drivetrain, order code, build period, national code). National code and VIN lookups may return multiple candidates; require disambiguation. Reference-only options cannot create an engine ID or copy a neighboring year's data.

Commercial labels normalize RWD/FWD/AWD and approved aliases; preserve raw text and localized display. Never merge by display name. Market changes recompute all facets and invalidate stale selections/history; exact ID is preserved to TCO engine. Same market/date/selection must produce same IDs in UI, API and report. Calculability is separate from availability. Used purchase price is a user assumption, not historical MSRP or estimated current value. Unknown statutory or technical inputs remain null; fail closed.

## 7. Engineering phases and agent assignments

1. OpenCode — reproduce committed Tesla pilot, add deterministic generator tests, trace each visible Tesla selector entry to raw ledger/engine IDs and create schema migration proposal with rollback. Use isolated tests; no competing selector.
2. Qwen — gather official AT/DE Model 3/Y current offer receipts and historical production/technical applicability evidence. Report exact source URLs, dates, page/section, model year vs production semantics, order codes/TVV, drivetrain, battery, power type, mass type, availability, price basis, rights. Missing fields explicitly unknown.
3. Gemini — independent cross-reference of sources, especially 2022/2023 Model Y and Highland/Juniper transitions; evaluate EEA/ROSETTA linking and commercial provider samples. No automatic promotions.
4. DeepSeek — independent technical identity, rights, interval and financial-boundary audit, including all 24 Tesla rows. Review exact head and counterexamples; no self-certification.
5. OpenCode — implement additive SQL tables, deterministic backfill and authoritative API projection; wire existing selector and engine handoff only after schema and Tesla evidence acceptance. Keep raw ledger JSON/SQLite regeneration consistent; no hand edits to generated master artifacts.
6. Extend to FIRST100 AT/DE in OEM batches; baseline full ledger census (1,305 records, 51 makes, 859 missing MY, 642 unresolved, 593 without market observations; overlapping categories). Prioritize high-volume families, not expansion for its own sake. Later extend country coverage, with rights gates. Publish separate counts for source observations, technical identities, commercial offers and engine-ready market pairs.
7. ChatGPT/independent reviewer — reconcile coverage and exact-head test evidence. Owner alone authorizes merges and publication.

## 8. Required acceptance tests and deliverables

- Lossless source accounting and stable IDs; regenerate identical output from same input, preserve rights and provenance. All 24 Tesla IDs accounted for; no accidental deletion or promotion.
- Exact commercial set per model/market/as-of date against versioned OEM receipts, including Premium subversions; no foreign-only, expired, unknown-market or unverified listings in new mode.
- 2022 and 2023 Model Y used journeys: correct evidenced generation/body, clear version availability and exact applicability; no neighboring-year financial input. Transition-year overlap disambiguation; year precision and unknown-end handling; historical Model 3 gaps documented.
- Alias grouping without conflating different battery/power/mass or generation; tests for genuine duplicate identity versus ambiguous candidates; exact identifiers with leading zeros and partial codes; no restricted export.
- Registration vs purchase market and locale independence; market change resets invalid selections; singleton options have no blank choice; no stale history handoff.
- Price and tax convergence through Python engine; current commercial listing with missing technical inputs remains non-calculable. No price from leasing payment, no peak/continuous power substitution, no default zero. Engine outage must not promote data.
- Real browser AT and DE Model 3/Y journeys with screenshots, exact offered version arrays, engine request/response and proof of served SHA. Include unit, migration/rollback, integration, Playwright and independent audit results.
- Deliver schema/ERD, deterministic migration/backfill, lossless old-to-new mapping, source receipts, gap list and discrepancy register, coverage metrics, exact head, CI evidence and owner merge packet. No unsupported PASS claims.

## 9. Release gate

Tesla pilot commercial grouping is committed, not fully technically consolidated or live. Do not merge technical candidates absent exact evidence. Do not publish a market catalogue until the official offer evidence, technical link status, rights, regeneration parity and browser/engine tests pass. No merge or deployment without owner GO. This issue is the detailed architecture implementation plan linked to #341 and #340, not a claim that the full catalogue is already repaired.
