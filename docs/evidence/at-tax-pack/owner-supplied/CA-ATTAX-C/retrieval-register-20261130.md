# Work order CA-ATTAX-EVIDENCE-20261130-C — controlled retrieval register

**Owner GO:** recorded 2026-11-30. Maximum 6 content pages on `ris.bka.gv.at` and `www.bmf.gv.at` only. Robots.txt respected; no `/GeltendeFassung/` or `/showdata/` path used; no crawling, logins or forms. Each RIS URL was taken from a BMF page or a previously retrieved RIS page; no Gesetzesnummer was guessed.

**Pages used:** 4 of 6 content pages. No provider/paid call, credential access, host-manifest change, Hive activation, pack/TCO/guard/validator/catalog/freshness edit, promotion, merge or main push.

## Page inventory

1. `https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/motorbezogene-versicherungsteuer/steuersatz-motorbezogene-vers.html` — retrieved `2026-11-30T16:18:30.4120674Z` → `16:18:32.1315943Z` — saved HTML SHA-256 `7863f1a72395754e08131c89048d46c19975df33b3d5da08600a2bf7d77f5d80`. **Fail closed:** the raw page contains no `ris.bka.gv.at` link, so VersStG 1953 § 6 could not be retrieved without guessing a Gesetzesnummer and is not claimed.
2. `https://www.ris.bka.gv.at/NormDokument.wxe?Abfrage=Bundesnormen&Gesetzesnummer=10004698&FassungVom=2025-12-24&Artikel=&Paragraf=6&Anlage=&Uebergangsrecht=` — retrieved `2026-11-30T16:18:32.1531553Z` → `16:18:32.2951323Z` — saved HTML SHA-256 `d7c931c734f89652ed0ad69f9702c688733d4e94b5bb06f82f8cebe92a86e699`. URL derived from the § 6 NormDokument link present on the previously retrieved RIS page.
3. `https://www.ris.bka.gv.at/NormDokument.wxe?Abfrage=Bundesnormen&Gesetzesnummer=10004698&FassungVom=2026-01-01&Artikel=&Paragraf=6&Anlage=&Uebergangsrecht=` — retrieved `2026-11-30T16:18:32.2967965Z` → `16:18:32.4059453Z` — saved HTML SHA-256 `c59048dc510a583f7a445883edb7821669c2401eb1496ed7189a1892064243e9`. Same derivation.
4. `https://www.ris.bka.gv.at/eli/bgbl/1991/695/P6/NOR40269623` — retrieved `2026-11-30T16:18:56.1436009Z` → `16:18:56.3291683Z` — saved HTML SHA-256 `9a7b6b50f04af0da0852fee16cc91bf2e8256cfb5c75592599350ced44f1f8c7`. ELI link taken from the previously retrieved RIS § 6 page; RIS states Inkrafttretensdatum `01.07.2025`, Außerkrafttretensdatum `29.07.2026`, last updated `30.07.2026`.

The two `FassungVom` pages (2 and 3) and the ELI page (4) all show the same § 6 Abs. 2 values: `112 g` deduction, divisor `5`, `50 %` cap, `200 g/km` malus threshold, `EUR 50/g`, `EUR 350` deduction, and “Die Berechnung kann zu keiner Steuergutschrift führen.” No explicit year-by-year 2026 parameter table appears in § 6 Abs. 2; § 6 Abs. 7 states annual adjustment mechanics (`-5`, `-15`, `-3`; cap `+10` percentage points) but no explicit 2026 value is inferred.

## License / terms

Austrian law text is an official work without copyright under § 7 UrhG. RIS pages state © Bundeskanzleramt der Republik Österreich and provide ELI identifiers. The BMF page states no separate licence/terms in retrieved content.

## Committed extracted § text files (plain text only; no BMF HTML)

| Path | Section | SHA-256 |
| --- | --- | --- |
| `docs/evidence/at-tax-pack/owner-supplied/CA-ATTAX-C/NOVAG-1991-P6-ELI-NOR40269623.txt` | NoVAG 1991 § 6 (ELI NOR40269623, valid 01.07.2025–29.07.2026) | `76cf3416c8fbc63cd1fee4b30071e5410a61477369664b6ba7f7c3fd9ccc1282` |
| `docs/evidence/at-tax-pack/owner-supplied/CA-ATTAX-B/NOVAG-1991-P1.txt` | NoVAG 1991 § 1 (Fassung 01.07.2021–23.12.2025) | `252626224c5b9438b80cf36ddc66f5f3643752950419edd262593e93a45db05c` |
| `docs/evidence/at-tax-pack/owner-supplied/CA-ATTAX-B/NOVAG-1991-P6.txt` | NoVAG 1991 § 6 (Fassung 01.07.2021–30.06.2025) | `3439e07223dd6db63c0da6bda1acf8ebb7e2787cb5cfd3fc331039869bea03e6` |
| `docs/evidence/at-tax-pack/owner-supplied/CA-ATTAX-B/KFG-1967-P57a.txt` | KFG 1967 § 57a (valid 30.07.2026–18.05.2027) | `31fcd58a30baf14537ed4a37752d280a2ee3d36c3cfc780fbcdb142d91c50236` |

## E01 / E02a parameter reconciliation (RIS § 6 Abs. 2 vs BMF NoVA rate page)

| Parameter | BMF rate page (2026 M1) | RIS § 6 Abs. 2 retrieved | Disposition |
| --- | --- | --- | --- |
| `co2_deduction_gkm` | 91 g | 112 g | **MISMATCH** — fail closed, no inference |
| `divisor` | 5 | 5 | match |
| `max_percentage` | 80 % | 50 % | **MISMATCH** — fail closed |
| `malus_threshold_gkm` | 155 g/km | 200 g/km | **MISMATCH** — fail closed |
| `malus_eur_per_gkm` | 80 EUR | 50 EUR | **MISMATCH** — fail closed |
| `fixed_deduction_eur` | 350 EUR | 350 EUR | match |
| `rounding` | commercial half-up | “auf volle Prozentsätze auf- bzw. abzurunden” | match in substance |
| `min_percentage` | 0 (no credit) | “keine Steuergutschrift” | match in substance |
| effective date | 2026-01-01 → 2026-12-31 | Fassung valid 01.07.2025–29.07.2026; no 2026 row | **MISMATCH / not explicit** |

E01 and E02a therefore remain `RETRIEVED_PARTIAL`; no value is promoted and no item is `VERIFIED`.

## E05 / E06 / E22

- VersStG 1953 § 6 was **not** retrieved: the authorized BMF page provides no RIS link, and guessing a Gesetzesnummer is prohibited. All three retrieved § 6 URLs concern NoVAG, not VersStG. E05/E06 remain `RETRIEVED_PARTIAL`; no IEC/ICE 2028–2029 wording from VersStG was obtained, so E22 remains `BLOCKED_BY_SCOPE`.
- KFG § 57a text retrieved in work order B has Inkrafttretensdatum 30.07.2026 and Außerkrafttretensdatum 18.05.2027; a later amendment therefore exists. This is added as an open question relevant to the approved 5-year TCO horizon.
