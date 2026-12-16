# ROSETTA North America · B001

Research subsidiary of #387, tracked in #435. Sibling of Gulf #427. Use Node 20+ from research/north_america.

    node --test intake.test.mjs
    node intake.mjs
    node intake.mjs /path/to/combined.jsonl 2025 > /tmp/na-review.json

The no-input command lists every jurisdiction with zero evidence. Output is a review queue. Never redirect onto the input. No production writes, pricing conversion, published offers, tax calculations or new canonical IDs. No ranked observations shipped. Tests use fictional data only.

## B002 · first freeze the national cohort

Collect two independent sources covering calendar 2025, the last complete year at launch. Prefer new BEV registrations by family, otherwise documented unit sales. Use one comparable national series per country with consistent reporting periods. Review geographic coverage, completeness and model aliases before use. Exclude PHEVs, range extenders, fuel cells, fleet-only commercial models, used sales and ambiguous combined nameplates. Keep Tesla Model 3 and Model Y distinct. Never split the same family by year, drive or battery to pad rankings.

One shared maximum of 100 distinct BEV families. Sort within each country by units descending then slug. Alternate US rank 1, CA rank 1, US rank 2, CA rank 2 and so on. Skip repeat families, retain both national positions. No summing incompatible metrics. This is a balanced selection, not a combined-volume ranking. No regional reranking or extra families. Input ranks are provisional until both national series are audited. Incomplete lists must be labelled partial. Record exact source coverage in the review receipt.

## B003 · work jurisdiction by jurisdiction

Begin US-CA (California) and CA-ON (Ontario), then US-TX, CA-QC, US-FL, CA-BC and the remaining codes printed by intake. US includes 50 states plus DC. Canada includes 10 provinces and 3 territories. Use local manufacturer order guides or configurators. Reuse an official national sheet only where applicability is demonstrated. Absence of evidence stays unknown. No inference across borders. Keep source scope, local availability, exact trim, drive, battery, model year and date separately. Require explicit evidence for discontinuation and imports. Preserve earlier files and resolve conflicting observations manually.

For later financial work keep freight, destination, tax jurisdiction, registration, annual EV fee, incentive eligibility and home/public electricity separate. County, city, utility and postal code overrides may apply. Never default missing charges to zero. Preserve USD versus CAD and EPA versus NRCan test cycles. Store original units, gross versus usable battery and rated versus peak power distinctly. Review identity before linking ROSETTA or FINGERPRINT. No European or Gulf records changed.

## JSONL contract

Common fields on every line: kind, market (US or CA), family (reviewed lowercase make-model slug), powertrain (BEV), url (HTTPS), retrieved (YYYY-MM-DD), sha256 (lowercase digest of retained evidence bytes), locator (page/table/row or exact section). No header. Check hashes against archived bytes manually. The intake validates shape only and cannot establish publisher authority or identity.

- rank adds year (integer), units (positive integer), metric (sales or registrations).
- offer adds region (country-prefixed code), trim (include drive and battery), model_year, status (OFFICIAL_NEW, IMPORT_ONLY, DISCONTINUED or UNCONFIRMED), currency, effective (YYYY-MM or YYYY-MM-DD), msrp (null or exact two-decimal string). Positive MSRP requires OFFICIAL_NEW and basis BASE_BEFORE_TAX_AND_INCENTIVES. Keep promotions separate. Missing effective date stays in the unresolved worklist, never invent a day.

Review one combined JSONL input per batch. Duplicate keys, conflicting prices and out-of-cohort offers stop the run. Coverage measures presence of evidence, not availability. Report family count, overlap, assessed trims, unknowns, rejected rows and evidence gaps. Keep ranking sources distinct from regional leads.

Regional leads: [California Energy Commission](https://www.energy.ca.gov/files/zev-and-infrastructure-stats-data) and [Statistics Canada](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=2010002501). Check model-level granularity and BEV-only filters before use. Neither lead establishes both national rankings.
