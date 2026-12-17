# PART 2 — RIMAC CLASSIFICATION

## 1. Executive Summary

- **Target `config_id`:** `rimac.nevera-nevera-r.nevera-r.bev`
- **Recommended Classification:** **`EU_LIMITED_PRODUCTION`**
- **Audit Verdict:** The existing `NON_EU_OR_HISTORICAL_RESEARCH` classification is **inaccurate** on geographic and temporal grounds: Rimac Automobili is an **EU manufacturer** producing in **Croatia**, the Nevera platform holds global/EU road homologation, and 2026 Nevera R units are actively delivered and road-registered in Germany (e.g., Dörr Group GmbH, Munich). However, it **must not** be classified as `EU_COMMERCIAL`: production is capped at **40 units globally** (20 confirmed by Dec 2026), pricing is bespoke (€2,300,000 base announced without confirmed VAT inclusion; Munich dealer asking €2,397,000 net / €2,852,430 gross inkl. 19% MwSt.), and no official AT/DE OEM price list PDF, certified WLTP consumption, 30-min *Nennleistung*, or GVW is publicly published.[[en.wikipedia](https://en.wikipedia.org/wiki/Rimac_Nevera)][[lus](https://www.lus.so/en/car/2026-rimac-nevera-r-dg0237/)][[torqueauthority](https://torqueauthority.com/stories/rimac-nevera-r/)][[goingelectric](https://www.goingelectric.de/2025/07/10/news/rimac-nevera-r-bricht-24-rekorde-04000-kmh-in-2579-sekunden/)]

## 2. Configuration-Level Evidence Table

| Variant                                             | Production / Status                                          | EU Homologation & Location                                   | Official Price & VAT Basis                                   | Battery & Peak Power                                         | Curb Weight / GVW / 30-Min Power                             | WLTP Consumption / Range                                     |
| --------------------------------------------------- | ------------------------------------------------------------ | ------------------------------------------------------------ | ------------------------------------------------------------ | ------------------------------------------------------------ | ------------------------------------------------------------ | ------------------------------------------------------------ |
| **Rimac Nevera** *(base, 2022–2026)*                | 150 planned; ~71 built before production ended [[en.wikipedia](https://en.wikipedia.org/wiki/Rimac_Nevera)] | Croatia (EU); global/EU road homologated [[en.wikipedia](https://en.wikipedia.org/wiki/Rimac_Nevera)] | €2,000,000 base *(ex-VAT / bespoke)* [[insideevs](https://insideevs.de/news/730463/rimac-nevera-r-rekordsprint-leistung/)] | 120 kWh; 1,408 kW (1,914 PS) [[evspecs](https://www.evspecs.org/price/rimac)] | 2,300 kg curb / 2,550 kg GVW  / `null` 30-min kW             | `null` / 490 km WLTP [[en.wikipedia](https://en.wikipedia.org/wiki/Rimac_Nevera)] |
| **Rimac Nevera R** *(unveiled Aug 2024; 2025–2026)* | 40 planned globally; 20 confirmed by Dec 2026 (incl. 10 Founder's Edition) [[torqueauthority](https://torqueauthority.com/stories/rimac-nevera-r/)] | Croatia (EU); road-registered in DE (Munich) [[lus](https://www.lus.so/en/car/2026-rimac-nevera-r-dg0237/)] | €2,300,000 base *(VAT status unspecified by OEM)*; DE dealer €2,397,000 net / €2,852,430 gross inkl. 19% MwSt. [[lus](https://www.lus.so/en/car/2026-rimac-nevera-r-dg0237/)] | 108 kWh; 1,550 kW (2,107 PS) [[torqueauthority](https://torqueauthority.com/stories/rimac-nevera-r/)][[goingelectric](https://www.goingelectric.de/2025/07/10/news/rimac-nevera-r-bricht-24-rekorde-04000-kmh-in-2579-sekunden/)] | ~2,265 kg curb *(est. ~2,190 kg Eigengewicht unverified)* / `null` GVW / `null` 30-min kW [[en.wikipedia](https://en.wikipedia.org/wiki/Rimac_Nevera)][[torqueauthority](https://torqueauthority.com/stories/rimac-nevera-r/)] | `null` *(dealer quotes 464 km WLTP; press notes uncertified ~400 km)* [[lus](https://www.lus.so/en/car/2026-rimac-nevera-r-dg0237/)][[torqueauthority](https://torqueauthority.com/stories/rimac-nevera-r/)] |

## 3. Source Register

- **S1:** LUSSO / Dörr Group GmbH Munich (`lus.so/en/car/2026-rimac-nevera-r-dg0237/`) — 2026 Rimac Nevera R registered in Germany, €2,397,000 net / €2,852,430 gross inkl. 19% MwSt., 40-unit cap  — **Priority 3 (Dealer)**.[[lus](https://www.lus.so/en/car/2026-rimac-nevera-r-dg0237/)]
- **S2:** InsideEVs Deutschland (`insideevs.de/news/730463/rimac-nevera-r-rekordsprint-leistung/`, `2024-08-17`) & GoingElectric (`goingelectric.de/2025/07/10/news/rimac-nevera-r-bricht-24-rekorde-0-400-0-kmh-in-2579-sekunden/`, `2025-07-10`) — 1,550 kW (2,107 PS), 40 units, €2.3M launch price  — **Priority 3 (Press)**.[[goingelectric](https://www.goingelectric.de/2025/07/10/news/rimac-nevera-r-bricht-24-rekorde-04000-kmh-in-2579-sekunden/)][[insideevs](https://insideevs.de/news/730463/rimac-nevera-r-rekordsprint-leistung/)]
- **S3:** Torque Authority (`torqueauthority.com/stories/rimac-nevera-r/`, `2026-12-14`) & Wikipedia (`en.wikipedia.org/wiki/Rimac_Nevera`) — 108 kWh battery, ~2,265 kg curb weight, 20 confirmed of 40 planned units by Dec 2026  — **Priority 3 (Secondary)**.[[en.wikipedia](https://en.wikipedia.org/wiki/Rimac_Nevera)][[torqueauthority](https://torqueauthority.com/stories/rimac-nevera-r/)]

## 4. Machine-Readable JSON Record

```
[
  {
    "existing_config_id": "rimac.nevera-nevera-r.nevera-r.bev",
    "candidate_key": "rimac.nevera-r.108kwh.awd.eu-limited",
    "manufacturer": "Rimac Automobili",
    "model": "Nevera R",
    "generation": "1. Generation",
    "trim": "Nevera R (40-unit limited series)",
    "model_year": "2025-2026",
    "body_style": "Coupe",
    "powertrain": "BEV",
    "drivetrain": "AWD",
    "market_availability": { "AT": false, "DE": true },
    "observations": [
      {
        "field": "recommended_classification",
        "value": "EU_LIMITED_PRODUCTION",
        "unit": null,
        "source_market": "EU",
        "source_url": "https://www.lus.so/en/car/2026-rimac-nevera-r-dg0237/",
        "document_title": "2026 Rimac Nevera R For Sale | Dörr Group Munich",
        "document_date": "2026",
        "effective_date": "2024-08-17",
        "page": null,
        "evidence_excerpt": "Unveiled August 2024, limited to 40 units globally, base €2,300,000 (VAT unspecified); Munich dealer lists €2,397,000 net / €2,852,430 incl. 19% VAT.",
        "evidence_class": "PRIORITY_3",
        "verification_status": "PENDING_INDEPENDENT_VERIFICATION"
      },
      {
        "field": "peak_power_kw",
        "value": 1550,
        "unit": "kW",
        "source_market": "DE",
        "source_url": "https://www.goingelectric.de/2025/07/10/news/rimac-nevera-r-bricht-24-rekorde-0-400-0-kmh-in-2579-sekunden/",
        "document_title": "Rimac Nevera R bricht 24 Rekorde",
        "document_date": "2025-07-10",
        "effective_date": "2024-08-17",
        "page": null,
        "evidence_excerpt": "Gesamtleistung von 1.550 kW (2.107 PS), Stückzahl von nur 40 Fahrzeugen, startet bei 2,3 Millionen Euro.",
        "evidence_class": "PRIORITY_3",
        "verification_status": "PENDING_INDEPENDENT_VERIFICATION"
      }
    ],
    "identity_conflicts": [
      "Existing config_id 'rimac.nevera-nevera-r.nevera-r.bev' shares a model slug with the 120 kWh / 1,408 kW standard Nevera (production ended ~71 units); Nevera R uses a distinct 108 kWh battery and 1,550 kW quad-motor calibration."
    ],
    "missing_fields": [
      "at_eur_price",
      "de_eur_price",
      "wltp_consumption_kwh_100km",
      "at_own_weight_kg",
      "gross_vehicle_weight_kg",
      "electric_continuous_power_kw",
      "eu_type_approval_coc"
    ],
    "research_notes": [
      "Reclassify from NON_EU_OR_HISTORICAL_RESEARCH to EU_LIMITED_PRODUCTION and exclude from standard AT/DE commercial TCO readiness denominators."
    ]
  }
]
```

## 5. Remaining Unresolved Fields

- `at_eur_price`, `de_eur_price` (official VAT-inclusive OEM list price), `wltp_consumption_kwh_100km`, `at_own_weight_kg`, `gross_vehicle_weight_kg`, `electric_continuous_power_kw`, and EU CoC type-approval number.

## 6. Conflicts & Identity Warnings

- **VAT ambiguity:** Rimac's €2,300,000 announcement did not specify VAT inclusion; third-party sites (e.g., EVspecs) erroneously display €2,300,000 as `inkl. MwSt.`, whereas the live Munich dealer listing proves €2.3M+ is **net ex-VAT** (€2,852,430 gross inkl. 19% MwSt.).[[lus](https://www.lus.so/en/car/2026-rimac-nevera-r-dg0237/)][[evspecs](https://www.evspecs.org/price/rimac)]
- **Nevera vs. Nevera R:** Keep separate (`120 kWh / 1,408 kW` vs. `108 kWh / 1,550 kW`).

## 7. Search Coverage & Limitations

- Searched Rimac press coverage, German/Austrian luxury dealer portals (`lus.so`, `classicdriver.com`), ADAC (no Rimac Autokatalog entry), and EV spec aggregators. No public Rimac CoC or AT/DE OEM price list PDF exists.

Say **"Continue to Part 3"** when you're ready for **PART 3 — CHINESE AND EMERGING MANUFACTURERS**.