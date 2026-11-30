# Work order CA-ATTAX-EVIDENCE-20261130-D — retrieval register

**Owner GO:** controlled read-only retrieval, maximum 2 content pages, `ris.bka.gv.at` only; robots rules unchanged; no guessed IDs.

**Pages used:** 1 of 2. No other host, provider, paid call, credential, form or crawl.

## Page

- URL: `https://www.ris.bka.gv.at/NormDokument.wxe?Abfrage=Bundesnormen&Gesetzesnummer=10004698&FassungVom=2026-08-01&Artikel=&Paragraf=6&Anlage=&Uebergangsrecht=`
- Derivation: the `Gesetzesnummer=10004698` / `Paragraf=6` NormDokument link was present on the previously retrieved RIS § 6 page; only `FassungVom` was changed to the owner-specified date.
- Retrieved: `2026-11-30T16:39:02.9991198Z` → `2026-11-30T16:39:03.1722840Z`
- Saved HTML SHA-256: `20dfdcfa44231894a8d2faf5231f819c6de1324ad8058fa0fb55d0faa43b5517`
- RIS metadata on page: Inkrafttretensdatum `30.07.2026`; abbreviated `NoVAG 1991`; § 6 Abs. 2 and Abs. 7 present.

## Extracted § text committed

| File | Section | SHA-256 |
| --- | --- | --- |
| `docs/evidence/at-tax-pack/owner-supplied/CA-ATTAX-D/NOVAG-1991-P6-2026-08-01.txt` | NoVAG 1991 § 6, FassungVom=2026-08-01 | `688222c9eca3a748f5824e542a0c08f2e516abbf7687ad140eff775290859d2e` |

Licence: Austrian law text is an official work without copyright under § 7 UrhG; no BMF HTML committed.

## Comparison against committed NOR40269623 text

- **§ 6 Abs. 7:** byte-identical after whitespace normalisation (`Absatz 7` segment SHA-256 `3309da31b7c9f0c0e814641a69eae50bc7a040c631285ad2e9e4e65f38445e96` in both).
- **§ 6 Abs. 2:** substantive values **unchanged** — deduction `112 g` (×2), cap `50 %` (×2), malus threshold `200 g/km`, malus `EUR 50/g` (×4), fixed deduction `EUR 350` (×2), no-credit sentence (×2). The raw segment length/hash differs because the 2026-08-01 page carries duplicated screen-reader text; no parameter value changed.
- **Result:** no change to § 6 Abs. 2 or Abs. 7 against NOR40269623.

## Fail-closed

The retrieved page remains the consolidated § 6 text with base values 112 / 50 % / 200 / 50; it does not itself print a 2026 parameter row. The arithmetic reconciliation in the source map is `[REASONED_ONLY]` from the committed Abs. 2 and Abs. 7 text and is not a new official value.

No pack, TCO, guard, validator, catalog, freshness, host-manifest or Hive change; no promotion, merge or main push.
