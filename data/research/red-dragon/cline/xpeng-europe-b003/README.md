# DRAGON-XPENG-EUROPE-B003

Final coverage and source recovery for XPENG Europe, building on NEXUS #301 (B002) without duplicating it.

## Mission 1 - B002 repair
- b002-correction-addendum.json: future-dated timestamps replaced by evidence-backed times (GitHub createdAt, git commits, filesystem); KBA raw-vs-dedup reconciliation (1,047,991 raw rows, 0 XPENG at both levels); value corrections from rendered pages (X9 Long Range = NCM/110/106.7/542/11h in BOTH editions; G6 Long Range rated 110/torque 440; G6 AWD DC 451; G9 DC/AC mapping resolved); WLTP basis interpretation documented.
- Original #301 submission untouched.

## Mission 2 - coverage completion
- b003-variant-observations.json: G9L x3 variants (official newsroom, Magna Graz production, orders 2026-10-12, deliveries Dec 2026); G6 pre-facelift x3 (FR explicit chemistry + NO + Apr-2024 pre-order TBA); G9 first-gen x3 (FR explicit chemistry 98/93,1 NMC Long Range; NO; DE Stand 12.2024); SE price lists (G6 Oct-2024, G9 May-2025 incl. lease rates); DE warranty terms.
- market-coverage-matrix.json: model x market matrix with coverage level and production/availability status.

## Mission 3 - TCO-critical evidence
Prices with VAT basis per market, battery gross/net, WLTP consumption + basis question, range, rated/peak power, drivetrain, AC/DC charging, kerb mass, warranty (7y/160k vehicle, 8y/160k battery >=70%, 5y/120k mobility), EREV specifics (from B002 L03).

## Mission 4 - delivery
- duplicate-collision-report.json: 5 B002/B003 collisions + 4 document anomalies.
- gaps.json: 9 remaining gaps with precise reasons.
- Field-level provenance embedded per observation (source id + page/paragraph refs).

All retrieval dates evidence-backed. No fabricated fields. No merges. PUBLIC_ONLY. UNVERIFIED. RESEARCH_ONLY.