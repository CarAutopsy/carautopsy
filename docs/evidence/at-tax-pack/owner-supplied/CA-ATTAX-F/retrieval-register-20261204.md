# CA-ATTAX-F — NoVAG 1991 § 3 and § 5 retention (retrieval register)

Evidence retention only; no pack, engine, catalog or test change. Purpose: retain the statute text behind two open items of the 2026-11-29 verification decision: the `bev`/`fcev` exemption and the VAT/NoVA-exclusive price-base rule.

## Page

- URL: `https://www.ris.bka.gv.at/GeltendeFassung.wxe?Abfrage=Bundesnormen&Gesetzesnummer=10004698` — the NoVAG 1991 (same Gesetzesnummer as the CA-ATTAX-B/C/D registers). `Gesetzesnummer=10004831` is not the NoVAG (RIS: HTTP 404, "nicht mehr oder noch nicht in Kraft").
- Retrieved: `2026-12-04T18:05:03Z` UTC, one read-only request, HTTP 200, 214,572 bytes, "Fassung vom 04.12.2026". No other host, no crawl, no provider, no credential.
- Raw HTML SHA-256 (not committed): `5dc2c60aa933f646cd7ace00c492c5f8535280d1080f71c99538579292e61961`

## Extracted text committed

| File | Section | SHA-256 |
| --- | --- | --- |
| `docs/evidence/at-tax-pack/owner-supplied/CA-ATTAX-F/NOVAG-1991-P3-2026-12-04.txt` | NoVAG 1991 § 3 (Steuerbefreiungen) | `b9af16478a94665894e6dda403db3624528a32d8410e4b2fa96d263873ac4cac` |
| `docs/evidence/at-tax-pack/owner-supplied/CA-ATTAX-F/NOVAG-1991-P5-2026-12-04.txt` | NoVAG 1991 § 5 (Bemessungsgrundlage) | `812555558d1e59b60f463da6ee5b91a817ceb873b39d8374bbefe31f1ace30f0` |

Extraction: HTML tags removed, entities decoded, whitespace collapsed; RIS screen-reader duplicates are kept as on the page, as in CA-ATTAX-B/C/D/E. Licence: official Austrian law text, no copyright under § 7 UrhG.

## What the retained text says

- § 3 Abs. 1 Z 1: "Von der Normverbrauchsabgabe sind befreit ... Vorgänge in Bezug auf Kraftfahrzeuge, die auf Grund ihres Antriebes (insbesondere Elektro oder Wasserstoff) einen CO2-Emissionswert von 0 g/km aufweisen."
- § 5 Abs. 1: for deliveries (§ 1 Z 1 and Z 4 lit. a) and intra-Community acquisitions the tax is assessed on the "Entgelt im Sinne des § 4 UStG 1994" (a net-of-VAT consideration).
- § 5 Abs. 2: in all other cases (§ 1 Z 3, Z 4 lit. b and c) on the "ohne Umsatzsteuerkomponente ermittelten gemeinen Wert".
- § 5 Abs. 3: "Die Normverbrauchsabgabe gehört nicht zur Bemessungsgrundlage."

## Pack row to paragraph map (`country-packs/AT/taxes.yaml`)

| Pack row | Statute | Retained text | Result |
| --- | --- | --- | --- |
| `nova.exemptions: [bev, fcev]` | NoVAG § 3 Abs. 1 Z 1 | CA-ATTAX-F `NOVAG-1991-P3-2026-12-04.txt` | Consistent. The statute tests "CO2-Emissionswert von 0 g/km auf Grund des Antriebes" (electric or hydrogen); the pack uses the powertrain as a proxy for that test. |
| `nova.description`: base excludes VAT | NoVAG § 5 Abs. 1 (Entgelt, § 4 UStG) and Abs. 2 (ohne Umsatzsteuerkomponente) | CA-ATTAX-F `NOVAG-1991-P5-2026-12-04.txt` | Consistent. `engine/countries/at.py` reads `purchase_price_excl_vat_eur`. |
| `nova.description`: base excludes NoVA | NoVAG § 5 Abs. 3 | same | Consistent. |
| `nova.annual_rules` 2025-2029 | NoVAG § 6 Abs. 2 and Abs. 7 | CA-ATTAX-D `NOVAG-1991-P6-2026-08-01.txt` (already retained; test `tests/test_at_statute_reconciliation.py`) | Unchanged by this retention. |
| `nova` applies to M1 | NoVAG § 2 Abs. 1 Z 3 | CA-ATTAX-E `NOVAG-1991-P2-2026-12-04.txt` (on #228/#233, not main) | Unchanged by this retention. |

No pack row is wrong. Notes, not defects: (1) the exemption in the pack is by powertrain label while the statute keys on the CO2 value of 0 g/km; they coincide for BEV and FCEV. (2) § 3 has further exemptions (export, disability, diplomats) that the pack does not model and does not need for the scoped vehicles. (3) Whether the pack's `purchase_price_excl_vat_eur` field equals the statutory Entgelt is a data-provenance question for each catalog offer, not a statute question.

No pack, TCO, guard, validator, catalog, freshness, host-manifest change; no promotion, merge or main push.
