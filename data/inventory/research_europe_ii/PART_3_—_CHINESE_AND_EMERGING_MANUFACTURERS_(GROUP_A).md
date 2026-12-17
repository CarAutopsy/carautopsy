# PART 3 — CHINESE AND EMERGING MANUFACTURERS (GROUP A)

## 1. Executive Summary

- Audited newly launched and materially updated 2025–2026 passenger BEVs from Group A manufacturers in Germany and Austria, prioritizing high-volume, affordable, and newly introduced architectures.
- Verified **12 high-priority `CANDIDATE_PENDING_DEDUP` configurations** across **4 active brands** via ADAC Autokatalog (Priority 2): **BYD Dolphin Surf** (`ab 10/26` 5-seater/Boost updates, €23,490–€31,490), **Leapmotor B10 BEV** (`09/25–ab 12/26`, €29,900–€34,400), **MG MGS5 EV** (`ab 05/25`, €37,990–€45,490) , and **Zeekr 7X** (`01/26–10/26`, €54,990–€64,990).[[adac](https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/byd/dolphin-surf/1generation/353141/)][[adac](https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/leapmotor/b10/1generation/353987/)][[adac](https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/zeekr/7x/1generation/339328/)][[adac](https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/zeekr/7x/1generation/339327/)][[adac](https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/zeekr/7x/1generation/339326/)]
- Explicitly excluded non-BEV variants (e.g., *Leapmotor B10 Hybrid EV* REEV/PHEV at €34,900 ).[[adac](https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/leapmotor/b10/1generation/350844/)]

## 2. Configuration-Level Evidence Table (`CANDIDATE_PENDING_DEDUP`)

| Manufacturer  | Model & Trim                    | Prod Window (DE) | DE Gross List Price (EUR) | WLTP (kWh/100 km) | Peak Power (kW) | Evidence Class                                               |
| ------------- | ------------------------------- | ---------------- | ------------------------- | ----------------- | --------------- | ------------------------------------------------------------ |
| **BYD**       | Dolphin Surf Active (5-Sitzer)  | ab 10/26         | 23,490                    | 15.5              | `null`          | Priority 2 (ADAC)                                            |
| **BYD**       | Dolphin Surf Boost (4-Sitzer)   | ab 10/26         | 27,490                    | 15.6              | `null`          | Priority 2 (ADAC) [[adac](https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/byd/dolphin-surf/1generation/353141/)] |
| **BYD**       | Dolphin Surf Comfort (4-Sitzer) | 06/25 – 10/26    | 31,490                    | 16.0              | `null`          | Priority 2 (ADAC)                                            |
| **Leapmotor** | B10 BEV Pro Life                | 09/25 – 11/26    | 29,900                    | 17.2              | `null`          | Priority 2 (ADAC)                                            |
| **Leapmotor** | B10 BEV ProMax Look             | ab 12/26         | 33,400                    | 17.5              | 160             | Priority 2 (ADAC) [[adac](https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/leapmotor/b10/1generation/353987/)] |
| **Leapmotor** | B10 BEV ProMax Design           | 09/25 – 11/26    | 34,400                    | 17.3              | `null`          | Priority 2 (ADAC)                                            |
| **MG**        | MGS5 EV Standard Range Comfort  | ab 05/25         | 37,990                    | 16.6              | `null`          | Priority 2 (ADAC)                                            |
| **MG**        | MGS5 EV Long Range Comfort      | ab 05/25         | 43,490                    | 15.5              | `null`          | Priority 2 (ADAC)                                            |
| **MG**        | MGS5 EV Long Range Luxury       | ab 05/25         | 45,490                    | 16.0              | `null`          | Priority 2 (ADAC)                                            |
| **Zeekr**     | 7X Core                         | 01/26 – 07/26    | 54,990                    | 17.8              | `null`          | Priority 2 (ADAC) [[adac](https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/zeekr/7x/1generation/339326/)] |
| **Zeekr**     | 7X Long Range                   | 01/26 – 10/26    | 57,990                    | 17.7              | `null`          | Priority 2 (ADAC) [[adac](https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/zeekr/7x/1generation/339328/)] |
| **Zeekr**     | 7X Privilege AWD                | 01/26 – 10/26    | 64,990                    | 19.9              | `null`          | Priority 2 (ADAC) [[adac](https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/zeekr/7x/1generation/339327/)] |

## 3. Source Register

- **S1:** ADAC Autokatalog — *BYD Dolphin Surf* (`353140`, `353141`, `340317`)  — **Priority 2**.[[adac](https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/byd/dolphin-surf/1generation/353141/)]
- **S2:** ADAC Autokatalog — *Leapmotor B10 BEV* (`341653`, `353987`, `341656`)  — **Priority 2**.[[adac](https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/leapmotor/b10/1generation/353987/)]
- **S3:** ADAC Autokatalog — *MG MGS5 EV* (`340299`, `340300`, `mg-s5` test)  — **Priority 2**.
- **S4:** ADAC Autokatalog — *ZEEKR 7X* (`339326`, `339328`, `339327`)  — **Priority 2**.[[adac](https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/zeekr/7x/1generation/339328/)][[adac](https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/zeekr/7x/1generation/339327/)][[adac](https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/zeekr/7x/1generation/339326/)]

## 4. Machine-Readable JSON Records (Representative High-Priority Set)

```
[
  {
    "existing_config_id": null,
    "candidate_key": "CANDIDATE_PENDING_DEDUP:byd.dolphin-surf.active-5-seater.ab-10-26.de",
    "manufacturer": "BYD",
    "model": "Dolphin Surf",
    "generation": "1. Generation (EQE)",
    "trim": "Active (5-Sitzer)",
    "model_year": "2026",
    "body_style": "Hatchback",
    "powertrain": "BEV",
    "drivetrain": "FWD",
    "market_availability": { "AT": true, "DE": true },
    "observations": [
      {
        "field": "de_eur_price",
        "value": 23490,
        "unit": "EUR",
        "source_market": "DE",
        "source_url": "https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/byd/dolphin-surf/1generation/353140/",
        "document_title": "BYD Dolphin Surf Active (5-Sitzer) (ab 10/26) | ADAC",
        "document_date": null,
        "effective_date": "2026-10",
        "page": null,
        "evidence_excerpt": "Grundpreis 23.490 €; Verbrauch kombiniert (WLTP) 15,5 kWh/100 km",
        "evidence_class": "PRIORITY_2",
        "verification_status": "PENDING_INDEPENDENT_VERIFICATION"
      }
    ],
    "identity_conflicts": ["Oct 2026 update introduces 5-seater Active vs earlier 4-seater Boost/Comfort trims."],
    "missing_fields": ["at_eur_price", "at_own_weight_kg", "electric_continuous_power_kw"],
    "research_notes": ["High-volume entry BEV under €25,000."]
  },
  {
    "existing_config_id": null,
    "candidate_key": "CANDIDATE_PENDING_DEDUP:leapmotor.b10.promax-look.ab-12-26.de",
    "manufacturer": "Leapmotor",
    "model": "B10",
    "generation": "1. Generation",
    "trim": "BEV ProMax Look",
    "model_year": "2026",
    "body_style": "SUV",
    "powertrain": "BEV",
    "drivetrain": "RWD",
    "market_availability": { "AT": null, "DE": true },
    "observations": [
      {
        "field": "de_eur_price",
        "value": 33400,
        "unit": "EUR",
        "source_market": "DE",
        "source_url": "https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/leapmotor/b10/1generation/353987/",
        "document_title": "Leapmotor B10 BEV ProMax Look (ab 12/26) | ADAC",
        "document_date": null,
        "effective_date": "2026-12",
        "page": null,
        "evidence_excerpt": "Grundpreis 33.400 €; 160 kW (218 PS); Verbrauch kombiniert (WLTP) 17,5 kWh/100 km",
        "evidence_class": "PRIORITY_2",
        "verification_status": "PENDING_INDEPENDENT_VERIFICATION"
      }
    ],
    "identity_conflicts": ["Do not confuse with Leapmotor B10 Hybrid EV (REEV/PHEV, €34,900)."],
    "missing_fields": ["at_eur_price", "at_own_weight_kg", "electric_continuous_power_kw"],
    "research_notes": ["Pro Life entry BEV was €29,900 (09/25–11/26)."]
  },
  {
    "existing_config_id": null,
    "candidate_key": "CANDIDATE_PENDING_DEDUP:mg.mgs5-ev.long-range-comfort.ab-05-25.de",
    "manufacturer": "MG",
    "model": "MGS5 EV",
    "generation": "1. Generation",
    "trim": "Long Range Comfort",
    "model_year": "2025-2026",
    "body_style": "SUV",
    "powertrain": "BEV",
    "drivetrain": "RWD",
    "market_availability": { "AT": true, "DE": true },
    "observations": [
      {
        "field": "de_eur_price",
        "value": 43490,
        "unit": "EUR",
        "source_market": "DE",
        "source_url": "https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/mg/mgs5-ev/1generation/340300/",
        "document_title": "MG MGS5 EV Long Range Comfort (ab 05/25) | ADAC",
        "document_date": null,
        "effective_date": "2025-05",
        "page": null,
        "evidence_excerpt": "Grundpreis 43.490 €; Verbrauch kombiniert (WLTP) 15,5 kWh/100 km",
        "evidence_class": "PRIORITY_2",
        "verification_status": "PENDING_INDEPENDENT_VERIFICATION"
      }
    ],
    "identity_conflicts": [],
    "missing_fields": ["at_eur_price", "at_own_weight_kg", "electric_continuous_power_kw"],
    "research_notes": ["Standard Range Comfort €37,990 (16.6 kWh/100 km); Long Range Luxury €45,490 (16.0 kWh/100 km)."]
  },
  {
    "existing_config_id": null,
    "candidate_key": "CANDIDATE_PENDING_DEDUP:zeekr.7x.long-range.01-26.de",
    "manufacturer": "Zeekr",
    "model": "7X",
    "generation": "1. Generation (G00)",
    "trim": "Long Range",
    "model_year": "2026",
    "body_style": "SUV",
    "powertrain": "BEV",
    "drivetrain": "RWD",
    "market_availability": { "AT": null, "DE": true },
    "observations": [
      {
        "field": "de_eur_price",
        "value": 57990,
        "unit": "EUR",
        "source_market": "DE",
        "source_url": "https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/zeekr/7x/1generation/339328/",
        "document_title": "ZEEKR 7X Long Range (01/26 - 10/26) | ADAC",
        "document_date": null,
        "effective_date": "2026-01",
        "page": null,
        "evidence_excerpt": "Grundpreis 57.990 €; Verbrauch kombiniert (WLTP) 17,7 kWh/100 km",
        "evidence_class": "PRIORITY_2",
        "verification_status": "PENDING_INDEPENDENT_VERIFICATION"
      }
    ],
    "identity_conflicts": [],
    "missing_fields": ["at_eur_price", "at_own_weight_kg", "electric_continuous_power_kw"],
    "research_notes": ["Core €54,990 (17.8 kWh/100 km); Privilege AWD €64,990 (19.9 kWh/100 km)."]
  }
]
```

## 5. Remaining Unresolved Fields

- Austrian gross list prices (`at_eur_price`), Austrian *Eigengewicht* (`at_own_weight_kg`), and 30-minute continuous power (`electric_continuous_power_kw`) for all 12 candidates pending dedup against ROSETTA.

## 6. Conflicts & Identity Warnings

- **Leapmotor B10:** Strictly separate `B10 BEV` from `B10 Hybrid EV` (REEV/PHEV).
- **BYD Dolphin Surf:** Track the Oct 2026 `5-Sitzer` Active trim separately from earlier `4-Sitzer` trims.

## 7. Search Coverage & Limitations

- Focused on ADAC Autokatalog Priority-2 DE entries for Group A brands with active 2025–2026 AT/DE commercial launches; emerging brands without published AT/DE OEM/ADAC passenger BEV entries (e.g., Denza, M-Hero, Skywell) are omitted rather than inferred.

Say **"Continue to Part 4"** when you're ready for **PART 4 — UNDERREPRESENTED MANUFACTURERS (GROUP B)**.