# PART 1 — FINAL FOUR

## 1. Executive Summary

- **01 — Alpine A290 (`alpine.a290-gt-gt-performance-gts.standard.fwd.bev`):** **Identity split required.** The existing `config_id` merges two distinct powertrains (130 kW / 177–180 PS vs. 160 kW / 218–220 PS, 52 kWh battery) and five active German trims under *Preisliste A290 10.2026* (`alpinecars.de`, published 2026-10-14): **GT (€37,000)**, **GT Collection (€38,700)**, **GT Performance (€40,200)**, **GT Performance Collection (€41,900)**, and **GTS (€43,400)**. Historical ADAC launch prices (`ab 12/24`, €39,000–€46,200) are preserved separately.[[alpinecars](https://www.alpinecars.de/elektromodelle/a290.html)][[alpinecars](https://www.alpinecars.de/elektromodelle/a290/konfigurator.html)][[presse.alpinecars](https://presse.alpinecars.de/alpine-a290-der-hot-hatch-fur-das-elektrozeitalter/?lang=deu)][[adac](https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/alpine/a290/1generation/)]
- **02 — KGM Torres EVX (`kgm.torres-evx.73-4-kwh-fwd.bev`):** **Verified & superseded.** ADAC Autokatalog confirms German gross list prices for the **73.4 kWh FWD** (152 kW, WLTP 18.6 kWh/100 km, production `04/25–05/26`): **Core €41,990**, **Bliss €44,990**, **Lux €48,990**. As of `05/26`, this battery was superseded in Germany by the **80.6 kWh** version (`Bliss ab 05/26`, €44,990, WLTP 19.3 kWh/100 km) .[[adac](https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/kgm/torres-evx/1generation/339634/)]
- **03 — Forthing 5 BEV (`forthing.5er.eu-2026.5-bev-200-kw-75-kwh-lfp.fwd.my2026.bev`):** **AT importer identified, powertrain conflict flagged.** Forthing Österreich is operated by **RB Motors Gruppe** (`forthing-auto.at`), advertising the *5er* at €39,990; however, Austrian dealer inventory shows *Forthing 5* units sold as **REEV (€39,990)**, **1.5T Petrol (Friday)**, or older **150 kW / 85.9 kWh NMC EV**. In Germany, ADAC distinguishes `DFM Forthing 5 BEV (ab 10/26, 200 kW / 75.0 kWh LFP, €40,995, 17.2 kWh/100 km)`  from `DFM Forthing 5 EV (ab 10/25, 150 kW NMC, €39,990, 18.2 kWh/100 km)`. Official AT price and 30-minute continuous power for the 200 kW / 75 kWh LFP BEV remain `null`.[[forthing-auto](https://www.forthing-auto.at/)][[autoscout24](https://www.autoscout24.at/lst/dfm/forthing-5)][[zweispurig](https://www.zweispurig.at/dfsk-dfm-forthing/fahrzeuge/liste/)][[adac](https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/dfm/forthing-5/1generation/345107/)]
- **04 — Dongfeng Box (`dongfeng.box.e3-42-3-kwh-premium-edition.bev`):** **EU type approval verified (`e13\*KS18/858-2018/858\*00040`), official AT/DE price lists absent.** Homologated in Europe as `DONGFENG BOX` (70 kW, 1,430 kg curb weight, Euro NCAP 2025 3 stars). `Dongfeng Box` and `Dongfeng Nammi Box` (E2/E3 42.3 kWh) refer to the same vehicle, whereas `Dongfeng Nano Box` is a different 27.2 kWh / 33 kW model. Official Priority-1 AT/DE list prices and 30-min continuous power remain `null`; Priority-3 dealer listings show €19,950–€22,990 and 15.6–15.7 kWh/100 km.[[oeamtc](https://www.oeamtc.at/tests/crashtest/crashtest-202510/)][[swisscarinfo](https://swisscarinfo.ch/de/fahrzeug/1df102-dongfeng-box)][[automobile](https://www.automobile.at/magazin/681443)][[autoscout24](https://www.autoscout24.at/lst/dongfeng/box)][[md-auto](https://www.md-auto.at/dongfeng-box-dongfeng-box-premium-dongfeng-premium-42-3kwh-sofort-verfuegbar-x__300630.php)][[autoscout24](https://www.autoscout24.de/lst/dongfeng/box/ft_elektro)]

## 2. Configuration-Level Evidence Table

| Config / Trim                                     | Market  | Gross List Price (EUR)  | Effective / Prod Window      | Battery (kWh)    | Peak / 30-Min Power (kW) | WLTP (kWh/100 km)        | Evidence Class                                               |
| ------------------------------------------------- | ------- | ----------------------- | ---------------------------- | ---------------- | ------------------------ | ------------------------ | ------------------------------------------------------------ |
| **Alpine A290 GT**                                | DE      | 37,000 *(hist. 39,000)* | Oct 2026 *(hist. 12/24)*     | 52               | 130 / `null`             | 15.8–15.9                | Priority 1 (`alpinecars.de`) [[alpinecars](https://www.alpinecars.de/elektromodelle/a290.html)][[alpinecars](https://www.alpinecars.de/angebote-fuer-privatkunden/a290-aktuelle-angebote.html)] |
| **Alpine A290 GT Collection**                     | DE      | 38,700                  | Oct 2026                     | 52               | 130 / `null`             | 15.8                     | Priority 1 (`alpinecars.de`) [[alpinecars](https://www.alpinecars.de/elektromodelle/a290/preise-und-versionen.html?gradeCode=ENS_MDL2P1SERIELIM2)][[alpinecars](https://www.alpinecars.de/angebote-fuer-privatkunden/a290-aktuelle-angebote.html)] |
| **Alpine A290 GT Performance**                    | DE      | 40,200 *(hist. 42,200)* | Oct 2026 *(hist. 12/24)*     | 52               | 160 / `null`             | 16.5–16.6                | Priority 1 (`alpinecars.de`) [[alpinecars](https://www.alpinecars.de/elektromodelle/a290/preise-und-versionen.html?gradeCode=ENS_MDL2P1SERIELIM3)][[alpinecars](https://www.alpinecars.de/angebote-fuer-privatkunden/a290-aktuelle-angebote.html)] |
| **Alpine A290 GT Performance Collection**         | DE      | 41,900                  | Oct 2026                     | 52               | 160 / `null`             | 16.5                     | Priority 1 (`alpinecars.de`) [[alpinecars](https://www.alpinecars.de/elektromodelle/a290/preise-und-versionen.html?gradeCode=ENS_MDL2P1SERIESPE1)][[alpinecars](https://www.alpinecars.de/angebote-fuer-privatkunden/a290-aktuelle-angebote.html)] |
| **Alpine A290 GTS**                               | DE      | 43,400 *(hist. 45,000)* | Oct 2026 *(hist. 12/24)*     | 52               | 160 / `null`             | 16.5–16.7                | Priority 1 (`alpinecars.de`) [[alpinecars](https://www.alpinecars.de/elektromodelle/a290/preise-und-versionen.html?gradeCode=ENS_MDL2P1SERIELIM4)][[alpinecars](https://www.alpinecars.de/angebote-fuer-privatkunden/a290-aktuelle-angebote.html)] |
| **Alpine A290 GT Premium** *(hist.)*              | DE      | 42,200                  | ab 12/24                     | 52               | 130 / `null`             | 16.0                     | Priority 2 (ADAC) [[adac](https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/alpine/a290/1generation/)] |
| **Alpine A290 Première Édition** *(disc.)*        | DE      | 46,200                  | 12/24 – 07/26                | 52               | 160 / `null`             | `null`                   | Priority 2 (ADAC) [[adac](https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/alpine/a290/1generation/)] |
| **KGM Torres EVX (73.4 kWh) Core**                | DE      | 41,990                  | 04/25 – 05/26 *(superseded)* | 73.4 gross       | 152 / 66                 | 18.6                     | Priority 2 (ADAC) [[adac](https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/kgm/torres-evx/1generation/339634/)] |
| **KGM Torres EVX (73.4 kWh) Bliss**               | DE      | 44,990                  | 04/25 – 05/26 *(superseded)* | 73.4 gross       | 152 / `null`             | 18.6                     | Priority 2 (ADAC)                                            |
| **KGM Torres EVX (73.4 kWh) Lux**                 | DE      | 48,990                  | 04/25 – 05/26 *(superseded)* | 73.4 gross       | 152 / `null`             | 18.6                     | Priority 2 (ADAC)                                            |
| **KGM Torres EVX (80.6 kWh) Bliss** *(successor)* | DE      | 44,990                  | ab 05/26                     | 80.6 gross       | `null` / `null`          | 19.3                     | Priority 2 (ADAC)                                            |
| **DFM Forthing 5 BEV (200 kW / 75 kWh LFP)**      | DE / AT | DE 40,995 / AT `null`   | ab 10/26                     | 75.0 gross (LFP) | 200 / `null`             | 17.2                     | Priority 2 (ADAC DE)                                         |
| **Dongfeng Box E3 (42.3 kWh Premium)**            | AT / DE | AT `null` / DE `null`   | EU TA 2024-12-13             | 42.3 gross       | 70 / `null`              | `null` *(P3: 15.6–15.7)* | Priority 1 (EU TA) / Priority 3 (dealers) [[md-auto](https://www.md-auto.at/dongfeng-box-dongfeng-box-premium-dongfeng-premium-42-3kwh-sofort-verfuegbar-x__300630.php)][[swisscarinfo](https://swisscarinfo.ch/de/fahrzeug/1df102-dongfeng-box)] |

## 3. Source Register

- **S1:** Alpine Deutschland — *A290 Versionen, Preise und Konfigurationen* (`alpinecars.de/elektromodelle/a290.html`, published `2026-10-14`; *Preisliste A290 10.2026* referenced on `presse.alpinecars.de`)  — **Priority 1**.[[alpinecars](https://www.alpinecars.de/elektromodelle/a290.html)][[presse.alpinecars](https://presse.alpinecars.de/alpine-a290-der-hot-hatch-fur-das-elektrozeitalter/?lang=deu)]
- **S2:** ADAC Autokatalog — *Alpine A290 1. Generation* (`adac.de/.../alpine/a290/1generation/`)  — **Priority 2**.[[adac](https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/alpine/a290/1generation/)]
- **S3:** ADAC Autokatalog — *KGM Torres EVX (73,4 kWh) Core / Bliss / Lux (04/25 – 05/26)* & *(80,6 kWh) Bliss (ab 05/26)*  — **Priority 2**.[[adac](https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/kgm/torres-evx/1generation/339634/)]
- **S4:** ADAC Autokatalog — *DFM Forthing 5 BEV (ab 10/26)* (`353447`) & *DFM Forthing 5 EV (ab 10/25)* (`345107`)  — **Priority 2**.[[adac](https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/dfm/forthing-5/1generation/345107/)]
- **S5:** Forthing Österreich (RB Motors Gruppe) — `forthing-auto.at`  — **Priority 1 (Importer)**.[[forthing-auto](https://www.forthing-auto.at/)]
- **S6:** Swiss/EU Type Approval Registry (`swisscarinfo.ch/de/fahrzeug/1df102-dongfeng-box`, EU TA `e13*KS18/858-2018/858*00040`, `2024-12-13`) & ÖAMTC Euro NCAP 2025 (`oeamtc.at/tests/crashtest/crashtest-202510/`)  — **Priority 1 / Priority 2**.[[oeamtc](https://www.oeamtc.at/tests/crashtest/crashtest-202510/)][[swisscarinfo](https://swisscarinfo.ch/de/fahrzeug/1df102-dongfeng-box)]
- **S7:** AutoScout24 AT/DE & MD-Auto AT (`autoscout24.at`, `autoscout24.de`, `md-auto.at`, `zweispurig.at`)  — **Priority 3 (research leads only)**.[[zweispurig](https://www.zweispurig.at/dfsk-dfm-forthing/fahrzeuge/liste/)][[autoscout24](https://www.autoscout24.at/lst/dongfeng/box)][[md-auto](https://www.md-auto.at/dongfeng-box-dongfeng-box-premium-dongfeng-premium-42-3kwh-sofort-verfuegbar-x__300630.php)][[autoscout24](https://www.autoscout24.de/lst/dongfeng/box/ft_elektro)]

## 4. Machine-Readable JSON Records

```
[
  {
    "existing_config_id": "alpine.a290-gt-gt-performance-gts.standard.fwd.bev",
    "candidate_key": "alpine.a290.gt.130kw.52kwh.fwd.de",
    "manufacturer": "Alpine",
    "model": "A290",
    "generation": "1. Generation (P01)",
    "trim": "GT (also requires separate records for GT Collection, GT Performance, GT Performance Collection, GTS)",
    "model_year": "2026",
    "body_style": "Hatchback",
    "powertrain": "BEV",
    "drivetrain": "FWD",
    "market_availability": { "AT": true, "DE": true },
    "observations": [
      {
        "field": "de_eur_price",
        "value": 37000,
        "unit": "EUR",
        "source_market": "DE",
        "source_url": "https://www.alpinecars.de/elektromodelle/a290.html",
        "document_title": "A290 - Der 100 % elektrische Stadtflitzer - Alpine (Preisliste A290 10.2026)",
        "document_date": "2026-10-14",
        "effective_date": "2026-10",
        "page": null,
        "evidence_excerpt": "Version GT Barkaufpreis ab 37.000 € (GT Collection 38.700 €, GT Performance 40.200 €, GT Performance Collection 41.900 €, GTS 43.400 €)",
        "evidence_class": "PRIORITY_1",
        "verification_status": "PENDING_INDEPENDENT_VERIFICATION"
      },
      {
        "field": "peak_power_kw",
        "value": 130,
        "unit": "kW",
        "source_market": "DE",
        "source_url": "https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/alpine/a290/1generation/",
        "document_title": "Alpine A290 1. Generation: Technische Daten, Preise | ADAC",
        "document_date": null,
        "effective_date": "2024-12",
        "page": null,
        "evidence_excerpt": "Alpine A290 GT (ab 12/24): 130 kW (177 PS); GT Performance / GTS: 160 kW (218 PS)",
        "evidence_class": "PRIORITY_2",
        "verification_status": "PENDING_INDEPENDENT_VERIFICATION"
      },
      {
        "field": "battery_usable_kwh",
        "value": 52,
        "unit": "kWh",
        "source_market": "DE",
        "source_url": "https://www.alpinecars.de/elektromodelle/a290.html",
        "document_title": "A290 - Der 100 % elektrische Stadtflitzer - Alpine",
        "document_date": "2026-10-14",
        "effective_date": "2026-10",
        "page": null,
        "evidence_excerpt": "Alpine A290 GT (52kWH Batterie): Stromverbrauch kombiniert (kWh/100 km): 15,9",
        "evidence_class": "PRIORITY_1",
        "verification_status": "PENDING_INDEPENDENT_VERIFICATION"
      }
    ],
    "identity_conflicts": [
      "Existing config_id combines two distinct motor outputs (130 kW vs 160 kW) and 5 distinct DE trims (€37,000–€43,400). Must be split; do not assign €37,000 to a combined record."
    ],
    "missing_fields": ["direct_pdf_url_preisliste_10_2026", "electric_continuous_power_kw"],
    "research_notes": ["Historical DE launch prices (ab 12/24, ADAC): GT €39,000, GT Premium €42,200, GT Performance €42,200, GTS €45,000, Première Édition €46,200 (12/24–07/26)."]
  },
  {
    "existing_config_id": "kgm.torres-evx.73-4-kwh-fwd.bev",
    "candidate_key": "kgm.torres-evx.73-4kwh.core.fwd.de",
    "manufacturer": "KGM",
    "model": "Torres EVX",
    "generation": "1. Generation (UK)",
    "trim": "Core (also Bliss €44,990, Lux €48,990)",
    "model_year": "2025-2026",
    "body_style": "SUV",
    "powertrain": "BEV",
    "drivetrain": "FWD",
    "market_availability": { "AT": true, "DE": true },
    "observations": [
      {
        "field": "de_eur_price",
        "value": 41990,
        "unit": "EUR",
        "source_market": "DE",
        "source_url": "https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/kgm/torres-evx/1generation/339634/",
        "document_title": "KGM Torres EVX (73,4 kWh) Core (04/25 - 05/26): Technische Daten, Bilder, Preise | ADAC",
        "document_date": null,
        "effective_date": "2025-04",
        "page": null,
        "evidence_excerpt": "KGM Torres EVX (73,4 kWh) Core (04/25 - 05/26) Grundpreis 41.990 €; Verbrauch 18,6 kWh/100 km; Leistung 152 kW (207 PS)",
        "evidence_class": "PRIORITY_2",
        "verification_status": "PENDING_INDEPENDENT_VERIFICATION"
      }
    ],
    "identity_conflicts": [
      "73.4 kWh battery (04/25–05/26) was superseded in DE as of 05/26 by the 80.6 kWh battery (Bliss ab 05/26, €44,990, 19.3 kWh/100 km). Do not merge 73.4 kWh and 80.6 kWh."
    ],
    "missing_fields": ["kgm_deutschland_direct_pdf_url"],
    "research_notes": ["Bliss (73.4 kWh, 04/25–05/26) €44,990; Lux (73.4 kWh, 04/25–05/26) €48,990."]
  },
  {
    "existing_config_id": "forthing.5er.eu-2026.5-bev-200-kw-75-kwh-lfp.fwd.my2026.bev",
    "candidate_key": "forthing.5-bev.200kw.75kwh-lfp.fwd.eu",
    "manufacturer": "DFM / Forthing",
    "model": "Forthing 5 BEV",
    "generation": "1. Generation",
    "trim": "5 BEV (200 kW / 75.0 kWh LFP)",
    "model_year": "2026",
    "body_style": "SUV",
    "powertrain": "BEV",
    "drivetrain": "FWD",
    "market_availability": { "AT": null, "DE": true },
    "observations": [
      {
        "field": "de_eur_price",
        "value": 40995,
        "unit": "EUR",
        "source_market": "DE",
        "source_url": "https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/dfm/forthing-5/1generation/353447/",
        "document_title": "Allgemeine Daten zum DFM Forthing 5 BEV (ab 10/26) | ADAC",
        "document_date": null,
        "effective_date": "2026-10",
        "page": null,
        "evidence_excerpt": "DFM Forthing 5 BEV (ab 10/26): 200 kW / 75 kWh LFP, DE €40,995, WLTP 17.2 kWh/100 km",
        "evidence_class": "PRIORITY_2",
        "verification_status": "PENDING_INDEPENDENT_VERIFICATION"
      }
    ],
    "identity_conflicts": [
      "forthing-auto.at (RB Motors Gruppe) lists '5er Um 39.990.-', but Austrian dealer stock shows Forthing 5 sold as REEV (€39,990), 1.5T Petrol (Friday), or older 150 kW / 85.9 kWh NMC EV. Equivalence of AT €39,990 to the 200 kW / 75 kWh LFP BEV is NOT proven."
    ],
    "missing_fields": ["at_eur_price", "electric_continuous_power_kw", "eu_type_approval_coc"],
    "research_notes": ["Distinct from ADAC's older DFM Forthing 5 EV (ab 10/25, 150 kW NMC, €39,990, 18.2 kWh/100 km)."]
  },
  {
    "existing_config_id": "dongfeng.box.e3-42-3-kwh-premium-edition.bev",
    "candidate_key": "dongfeng.box.e3.42-3kwh.fwd.eu",
    "manufacturer": "Dongfeng",
    "model": "Box (Nammi Box)",
    "generation": "1. Generation",
    "trim": "E3 42.3 kWh Premium Edition",
    "model_year": "2025-2026",
    "body_style": "Hatchback",
    "powertrain": "BEV",
    "drivetrain": "FWD",
    "market_availability": { "AT": true, "DE": true },
    "observations": [
      {
        "field": "eu_type_approval_number",
        "value": "e13*KS18/858-2018/858*00040",
        "unit": null,
        "source_market": "CH/EU",
        "source_url": "https://swisscarinfo.ch/de/fahrzeug/1df102-dongfeng-box",
        "document_title": "Typengenehmigung 1DF102 - DONGFENG BOX Elektrisch 70 kW",
        "document_date": "2024-12-13",
        "effective_date": "2024-12-13",
        "page": null,
        "evidence_excerpt": "DONGFENG BOX, Typengenehmigung 1DF102, EU: e13*KS18/858-2018/858*00040, 70 kW, 1,430 kg Leergewicht",
        "evidence_class": "PRIORITY_1",
        "verification_status": "PENDING_INDEPENDENT_VERIFICATION"
      }
    ],
    "identity_conflicts": [
      "Dongfeng Box = Dongfeng Nammi Box (E2/E3 42.3 kWh, 70 kW). Do NOT confuse with Dongfeng Nano Box (27.2 kWh / 33 kW Dacia Spring sibling)."
    ],
    "missing_fields": ["at_eur_price", "de_eur_price", "wltp_consumption_kwh_100km", "electric_continuous_power_kw"],
    "research_notes": ["Priority-3 dealer leads only: AutoScout24 AT/DE & md-auto.at list new/Tageszulassung E3 42.3 kWh Premium at €19,950–€22,990 and 15.6–15.7 kWh/100 km. No official OEM AT/DE price list PDF found."]
  }
]
```

## 5. Remaining Unresolved Fields

- **Alpine A290:** Direct downloadable PDF URL for *Preisliste A290 10.2026* (referenced on `presse.alpinecars.de` ); 30-minute continuous power (`kW`).[[presse.alpinecars](https://presse.alpinecars.de/alpine-a290-der-hot-hatch-fur-das-elektrozeitalter/?lang=deu)]
- **KGM Torres EVX (73.4 kWh):** Direct archived KGM Deutschland PDF URL (ADAC Autokatalog Priority-2 records verified ).[[adac](https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/kgm/torres-evx/1generation/339634/)]
- **Forthing 5 BEV (200 kW / 75 kWh LFP):** Official Austrian gross list price (`at_eur_price`), confirmation of AT availability for the 75 kWh LFP BEV vs. REEV, and 30-minute continuous power (`kW`).
- **Dongfeng Box E3 (42.3 kWh):** Official Priority-1 AT/DE gross list prices, certified WLTP consumption (Priority-1/2), and 30-minute continuous power (`kW`).

## 6. Conflicts & Identity Warnings

- **Alpine A290:** Combined `config_id` must be split into 5 active trims across 2 motor outputs (130 kW vs. 160 kW).
- **KGM Torres EVX:** `73.4 kWh` (`04/25–05/26`) is superseded by `80.6 kWh` (`ab 05/26`) in Germany; keep both battery variants separate.
- **Forthing 5:** Do not map `forthing-auto.at`'s €39,990 headline price to the 200 kW / 75 kWh LFP BEV without confirming it is not the REEV or 150 kW NMC EV.
- **Dongfeng Box:** Never conflate `Dongfeng Box / Nammi Box` (42.3 kWh, 70 kW) with `Dongfeng Nano Box` (27.2 kWh, 33 kW).

## 7. Search Coverage & Limitations

- Searched `alpinecars.de`, `presse.alpinecars.de`, `adac.de`, `forthing-auto.at`, `oeamtc.at`, `swisscarinfo.ch`, `autoscout24.at`, `autoscout24.de`, and `zweispurig.at`.
- Manufacturer PDF downloads hosted behind JS portals (`alpinecars.de`, `kgm-motors.de`) were not directly crawlable; ADAC Autokatalog and live OEM configurator pages were used instead.

Say **"Continue to Part 2"** when you're ready for **PART 2 — RIMAC CLASSIFICATION**.