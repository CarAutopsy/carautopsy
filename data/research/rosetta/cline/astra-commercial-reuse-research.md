# ASTRA TAS commercial-reuse conditions — research memo (R-CL-002)

Work order: investigate the exact ASTRA TAS dataset-specific commercial reuse conditions.
Official contact on file: `fahrzeugdaten.analyse@astra.admin.ch`.
**No correspondence has been sent** — the draft below requires owner authorization first.

## 1. Automated public inspection (2026-12-08, all attempts recorded)

| Target | Result |
|---|---|
| `https://opendata.astra.admin.ch/` (portal root) | HTTP 403 to automated inspection (observed 2026-12-07 and 2026-12-08) |
| `https://opendata.astra.admin.ch/nutzungsbedingungen` | HTTP 403 |
| `https://opendata.astra.admin.ch/terms` | HTTP 403 |
| `https://opendata.astra.admin.ch/robots.txt` | HTTP 403 |
| `https://opendata.astra.admin.ch/ivzod/` and sub-directory indexes | HTTP 200 — plain directory listings, no licence text, no metadata sidecars |
| opendata.swiss CKAN (`package_search?q=Typengenehmigung`) | 0 results — the ASTRA IVZ collection is **not registered** in the national opendata.swiss catalog, so no CKAN licence metadata exists there |
| Dataset files themselves (`4300-Datensaetze/*`, `4250-json-Schema/*`) | HTTP 200 — download works normally |

**Conclusion of automated inspection:** the exact dataset-specific reuse conditions cannot be
established from automated public sources. The directory indexes carry no licence statement,
no metadata sidecars, and the portal's human-facing pages (including any terms page) reject
automated requests.

## 2. Framework context (context only — NOT verification)

- The publisher is the Swiss Federal Roads Office (ASTRA/FEDRO), a federal authority.
- Swiss federal open-government-data publication is governed by the Federal OGD ordinance
  (OGD-V, SR 170.512.5); federal practice commonly applies permissive terms with attribution
  (CC BY 4.0 family) via opendata.swiss — but this collection is not registered there, so the
  general practice cannot be assumed for this specific dataset.
- Vehicle type-approval registers in some jurisdictions carry restrictions because approval
  data is supplied by manufacturers; whether the Swiss TAS release carries any such
  dataset-specific condition (e.g. no commercial redistribution, attribution wording,
  no derived-register publication) is precisely what must be confirmed with ASTRA.

Until the confirmation exists, the corpus keeps `rights_status: OGD-CH-ATTRIBUTION-REQUIRED`
and remains **not cleared for customer-facing display** (research-only), exactly as recorded
in `sources.json` and `manifest.json` of the frozen corpus.

## 3. Questions prepared for the official contact

1. Under which exact licence/terms is the IVZ open-data collection
   (`/ivzod/4000-Typengenehmigungen_TAS/`) published? Is CC BY 4.0 (or the EMBAG standard
   terms) applicable, and in which wording?
2. Is **commercial reuse** permitted, in particular operating a commercial vehicle-valuation
   service that displays identifiers and selected technical values derived from the TAS
   Personenwagen extract?
3. Are **derived datasets** (filtered observations, crosswalk tables joining Swiss TG numbers
   with EU type-approval numbers) redistributable, and in which form?
4. What is the required **attribution statement** (exact wording, placement)?
5. Are there dataset-specific conditions beyond the portal terms for the Personenwagen /
   Emission extracts (e.g. no automated bulk re-download, refresh interval expectations)?
6. Is there a preferred registration or notification procedure for commercial data users?

## 4. DRAFT letter — NOT SENT, requires owner authorization

    To: fahrzeugdaten.analyse@astra.admin.ch
    Subject: Nutzungsbedingungen der Open-Data-Datenliste «Typengenehmigungen TAS» (IVZ)

    Sehr geehrte Damen und Herren

    Wir arbeiten an einem Fahrzeug-Datenprojekt und verwenden den öffentlich zugänglichen
    Datensatz «Typengenehmigungen TAS» (Personenwagen-Extract, Verzeichnis
    /ivzod/4000-Typengenehmigungen_TAS/ auf opendata.astra.admin.ch).

    Da die Nutzungsbedingungen auf dem Portal von automatisierten Abfragen nicht abrufbar
    sind, bitten wir Sie um Bestätigung der folgenden Punkte:

    1. Unter welchen Lizenzbedingungen (z. B. CC BY 4.0 bzw. EMBAG-OGD-Bedingungen) wird der
       Datensatz veröffentlicht?
    2. Ist die kommerzielle Nachnutzung — insbesondere die Verwendung von
       Typengenehmigungsnummern und ausgewählten technischen Angaben in einem kommerziellen
       Fahrzeug-Kostenservice — gestattet?
    3. Sind abgeleitete Datensätze (gefilterte Auszüge, Gegenüberstellungen Schweizer
       Typengenehmigungsnummern mit EU-Typgenehmigungsnummern) weitergabefähig?
    4. Welche Quellenangabe (Formulierung und Platzierung) ist erforderlich?
    5. Gibt es datensatzspezifische Bedingungen (z. B. zu automatisiertem Massenbezug oder
       Aktualisierungsintervallen)?

    Wir danken Ihnen für eine kurze Rückmeldung.

    Freundliche Grüsse
    [OWNER NAME / ORGANISATION — to be completed by the owner before any dispatch]

## 5. Recommended owner decision path

1. Owner reviews the draft letter, completes sender details and decides the channel
   (e-mail as drafted, or a human phone call first — often faster for Swiss federal offices).
2. Only after ASTRA's written confirmation: update `sources.json.rights` and re-evaluate the
   `customer_facing_use` flag for the CH corpus.
3. Until then, all frozen CH shards remain research-only with attribution required.
