# DE tax pack: retained statute evidence (retrieval 2026-12-03)

**Owner GO:** "Germany adapter next" (2026-12-03), following the DE-0 evidence-only stage proposed on CarAutopsy #211. Host: `www.gesetze-im-internet.de` (official federal law portal, Bundesministerium der Justiz / juris). Official works: no copyright under § 5 UrhG.

**Robots check:** `https://www.gesetze-im-internet.de/robots.txt` fetched 2026-12-03T11:10:51Z: `User-agent: *` / `Disallow:` (nothing disallowed). SHA-256 `e5c4b84484ee4216e9373be99380320c25dd94805f99f0a805846f087636553f`.

**Page budget:** 8 pages planned, 7 used (6 content URLs plus one GebOSt index probe). No crawling, logins, forms or follow-on links. A 2-second pause between requests.

## Page inventory

| File | URL | Retrieved (UTC) | HTTP | SHA-256 of raw HTML | Bytes |
|---|---|---|---|---|---|
| `KraftStG-P3d.html` | https://www.gesetze-im-internet.de/kraftstg/__3d.html | 2026-12-03T11:10:58Z | 200 | `09947c15b17e583e6f98a43478b5b42038dbf356b418f6a090a58d1a546cbc0f` | 5526 |
| `KraftStG-P8.html` | https://www.gesetze-im-internet.de/kraftstg/__8.html | 2026-12-03T11:11:00Z | 200 | `18138201f48f0c26dede6d978cd813eae0c079b60eeed1ece5ab2673d329d87e` | 5989 |
| `KraftStG-P9.html` | https://www.gesetze-im-internet.de/kraftstg/__9.html | 2026-12-03T11:11:03Z | 200 | `16b88f49b11ae13da2dae9fe0d8f0f4e0c0b9a83afb730291ea391405fd5497c` | 37598 |
| `KraftStG-P11.html` | https://www.gesetze-im-internet.de/kraftstg/__11.html | 2026-12-03T11:11:06Z | 200 | `5017134b15e1e31806850a9e1c659dbf0d6bbf6e20d1a798bced6971ac82ef7e` | 7075 |
| `StVZO-AnlageVIII.html` | https://www.gesetze-im-internet.de/stvzo_2012/anlage_viii.html | 2026-12-03T11:11:08Z | 200 | `bc3ce250957927647ebc92b7c2a10bcf392262fcc50d60844f78838ece348daf` | 67603 |
| `KraftStG-P10b.html` | https://www.gesetze-im-internet.de/kraftstg/__10b.html | 2026-12-03T16:30:59Z | 200 | `b54d72faae7d7b73ba0f791ca9d58e6e9991dc0f51ca97fe25948aee2690f586` | 4932 |
| `KraftStG-P18.html` | https://www.gesetze-im-internet.de/kraftstg/__18.html | 2026-12-03T16:30:59Z | 200 | `69534e3f1e1daa76791e491b317e5a7c734ee57d544889e99e39120f7aeabe37` | 10634 |
| `GebOSt-Anlage.html` | https://www.gesetze-im-internet.de/gebost/anlage.html | 2026-12-03T11:11:11Z | 404 | `9448f8a1159c9b14e3e1b9d8eab1a6ddf88d26e1f888a34cef430c756e4e6e1e` | 236 |
| `GebOSt-index.html` | https://www.gesetze-im-internet.de/gebost/index.html | 2026-12-03T11:11:19Z | 404 | `9448f8a1159c9b14e3e1b9d8eab1a6ddf88d26e1f888a34cef430c756e4e6e1e` | 236 |

**MISSING:** the GebOSt annex (registration fees) returned HTTP 404 at `/gebost/anlage.html` and `/gebost/index.html`. Registration fees therefore stay UNKNOWN; they are fees, not taxes, and vary by authority. The absence of a one-off tax in KraftStG is recorded, not proven: the DE pack marks `one_off.status: UNVERIFIED` and the adapter labels the €0 line UNSOURCED_DEFAULT.

**G6 part 2 retrieval (2026-12-03T16:30Z, #226/#235):** §§ 10b and 18 added above. § 9 was re-fetched in the same run; it was byte-identical (SHA-256 `16b88f49…`), so the existing retained copy stands. The BMF Kfz-Steuer-Rechner (`https://www.bundesfinanzministerium.de/Web/DE/Service/Apps_Rechner/KfzRechner/KfzRechner.html`) returned a bot "Security Check" page. That page was not bypassed and nothing is retained from it, so no calculator cross-check exists.

## Quoted spans used by the adapter

- **KraftStG § 9 Abs. 1 Nr. 2 lit. c** (Pkw from 2021-01-01): „für je 100 Kubikzentimeter Hubraum oder einem Teil davon 2 Euro für Fremdzündungsmotoren und 9,50 Euro für Selbstzündungsmotoren zuzüglich für jedes Gramm Kohlendioxidemission je Kilometer, das 95 Gramm je Kilometer überschreitet", bands „über 95 g/km bis zu 115 g/km 2,00 EUR" … „über 195 g/km 4,00 EUR".
- **KraftStG § 9 Abs. 1 Nr. 3**: „andere Kraftfahrzeuge mit einem verkehrsrechtlich zulässigen Gesamtgewicht bis 3 500 Kilogramm für je 200 Kilogramm Gesamtgewicht oder einen Teil davon von dem Gesamtgewicht bis zu 2 000 kg 11,25 EUR, über 2 000 kg bis zu 3 000 kg 12,02 EUR, über 3 000 kg bis zu 3 500 kg 12,78 EUR".
- **KraftStG § 9 Abs. 2**: „Die Steuer ermäßigt sich um 50 vom Hundert des Betrags, der sich nach Absatz 1 Nr. 3 oder Nr. 4 Buchstabe a ergibt, für Fahrzeuge mit Antrieb ausschließlich durch Elektromotoren …".
- **KraftStG § 8 Nr. 1 lit. b**: Pkw first registered from 2009-07-01 are taxed „nach den Kohlendioxidemissionen und dem Hubraum", „soweit es sich nicht um Fahrzeuge im Sinne des § 9 Absatz 2 handelt"; **§ 8 Nr. 2**: „bei anderen Fahrzeugen … nach dem verkehrsrechtlich zulässigen Gesamtgewicht". *Reading:* an electric Pkw therefore falls under § 9 Abs. 1 Nr. 3. Owner verification required.
- **KraftStG § 3d Abs. 1**: exemption „bei erstmaliger Zulassung des Elektrofahrzeugs in der Zeit vom 18. Mai 2011 bis 31. Dezember 2030 für zehn Jahre ab dem Tag der erstmaligen Zulassung …, längstens jedoch bis zum 31. Dezember 2035".
- **KraftStG § 11 Abs. 5**: „Die zu entrichtende Steuer ist in den Fällen der Absätze 1 bis 4 auf volle Euro nach unten abzurunden." Applied after the § 9 Abs. 2 reduction (the reduction modifies the amount from Abs. 1; the rounding applies to the tax due).
- **StVZO Anlage VIII Nr. 2.1.2.1**: Pkw first HU after 36 months (2.1.2.1.1), further HU every 24 months (2.1.2.1.2). Nr. 2.1.2.2 (PBefG passenger transport) and 2.1.2.3 (ambulances): 12 months; not modelled.

## Open points (not resolved by retained text)

- Rounding of fractional CO₂ g/km: no rule in §§ 9 or 11; the adapter refuses fractional values.
- A started 200 kg unit straddling a tier boundary (only 3,400–3,600 kg vs the 3,500 kg cap): assigned by its lower bound ("über 3 000 kg"). Reading.
- Hybrid Pkw: the vehicle record does not state the engine's ignition type; refused.
- **KraftStG § 9 Abs. 1 Nr. 2 lit. b** (first registration 2009-07-01 to 2020-12-31): displacement as in lit. c, „zuzüglich jeweils 2 Euro für jedes Gramm Kohlendioxidemission je Kilometer“ above „bis zum 31. Dezember 2011 120 g/km“, „ab dem 1. Januar 2012 110 g/km“, „ab dem 1. Januar 2014 95 g/km“. Flat €2/g, no bands. Implemented (G6 part 2).
- **KraftStG § 18 Abs. 5**: for first registration „vor dem 1. September 2018“, lit. b applies with the CO2 value under 93/116/EG or 715/2007 „in der Fassung der Änderung durch die Verordnung (EU) Nr. 459/2012“, i.e. NEDC. *Reading:* from 2018-09-01, lit. b's „in der jeweils geltenden Fassung“ includes 2017/1151 (WLTP). The adapter requires NEDC before 2018-09-01 and WLTP from then on, and never substitutes one for the other.
- **KraftStG § 18 Abs. 11**: Pkw first registered 2009-07-01 to 2010-06-03 may, on the holder's written application, be taxed under old § 3b. Whether that election was made is unknowable from vehicle data, so the adapter refuses this window.
- **KraftStG § 10b**: €30 a year not levied for five years from first registration, for Pkw „mit Fremd- oder Selbstzündungsmotor“ with CO2 „bis zu 95 Gramm je Kilometer“ first registered 2020-06-12 to 2024-12-31. The relief is capped at the annual tax under § 9 Abs. 1 Nr. 2 lit. c and ends „spätestens am 31. Dezember 2025“. Under Abs. 2, CO2 is determined per lit. c Satz 2 (715/2007 and 2017/1151, i.e. WLTP). Implemented in `tax_for_period`. *Reading:* for 2020-06-12 to 2020-12-31 registrations taxed under lit. b, CO2 ≤ 95 g/km leaves only the displacement part under both lit. b (threshold 95 since 2014) and lit. c, so the lit. c cap equals the lit. b annual tax. Hybrids count as Pkw with a Fremd- or Selbstzündungsmotor (reading).
- Registration certificate field V.7 (CO2): preferred over a type-level value when present at `registration.certificate_co2_v7_gpkm` with an explicit `certificate_co2_v7_basis`. The Directive 1999/37/EC annex defining V.7 was not retrievable (EUR-Lex returns an empty 202 to automated clients), so the field name rests on the document only.
- ICE Pkw first registered before 2009-07-01 (§ 8 Nr. 1 lit. a, pollutant class): refused.
- Pro-rata within a year follows § 11 Abs. 4 and 5: per day 1/365 of the unrounded Jahressteuer (1/366 if any day of the span falls in a leap year), end day not counted (§ 9 Abs. 5), payable amount rounded down to whole euros; a full anniversary year is the annual amount floored. Splitting a longer horizon into anniversary-year payments is a modelling convention; seasonal plates (§ 11 Abs. 4 Nr. 3) and Abs. 2 surcharges are not modelled. The § 10b relief is prorated by its own days and subtracted from the same span before the single round-down (owner decision 2026-12-04).
- The pages show no "Stand" line in the extracted body; the HTML is retained for later comparison.
