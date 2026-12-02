# AT tax pack — reconciliation against committed statute text

Date: 2026-12-02. Author: Claude (Opus 5.5). Pack: `AT@1.2.0-draft`. Owner decision D3 (2026-12-02): close the evidence items first.

This worksheet checks the draft pack against official law text that is **already committed** under `docs/evidence/at-tax-pack/owner-supplied/`. No new retrieval was made. The check runs as a test: `tests/test_at_statute_reconciliation.py` parses every statutory number from the committed RIS text, pins the text by the SHA-256 in its retrieval register, and fails if the pack drifts. It does not change the pack, its `status`, any gate or the published artifact. Verification stays the owner's decision.

## Result

| Item | Pack value | Statute | Verdict |
|---|---|---|---|
| **E01** NoVA M1 2026 | CO2 deduction 91, divisor 5, max 80 %, malus threshold 155 g/km, malus EUR 80/g, fixed deduction EUR 350, min 0 %, half-up rounding | NoVAG 1991 § 6 Abs. 2 + Abs. 7 (RIS NOR40279854, as of 2026-08-01) | **Matches the statute's own schedule** |
| **E02a** NoVA M1 2025, 2027–2029 | CO2 deduction 94 / 88 / 85 / 82, other values as for 2026 | same | **Matches** |
| **E09** § 57a intervals and window | `[3, 2, 1, 1, 1]`, grace 4 months | KFG 1967 § 57a Abs. 3 Z 3 lit. a sublit. bb (M1 other than taxis and ambulances) | **Matches.** One defect in a comment only (see below) |
| **E05/E06** BEV motor tax (kW and weight tiers) | see `taxes.yaml` | VersStG 1953 § 6, **not committed** (the CA-ATTAX-B page 7 fetch returned the wrong law and was rejected) | **Open.** Needs one RIS retrieval |
| **E22** ICE motor tax 2028–2029 | no rule after 2027; engine refuses | VersStG 1953 § 6, not committed | **Open.** Same retrieval |

## How the NoVA schedule follows from the text

- **§ 6 Abs. 2** (vehicles under § 2 Abs. 1 Z 3, i.e. M1) sets the starting values:
  - rate = (CO2 − **112**) ÷ **five**, rounded to whole percent, capped at **50 %**
  - plus EUR **50** for each g/km above **200** g/km
  - minus a EUR **350** deduction
  - "kann zu keiner Steuergutschrift führen", so the result is never below zero
- **§ 6 Abs. 7** steps these values: "Beginnend mit 1. Jänner **2022** und letztmalig mit 1. Jänner **2024**", once a year:
  - CO2 deduction −**5**
  - malus threshold −**15**
  - malus amount +**10**
  - cap +**10** points
- From 1 January **2025**, the yearly lowering of the CO2 deduction continues at **3**. The text gives no end date.

| In force from 1 Jan | CO2 deduction | Cap | Malus threshold | Malus EUR/g |
|---|---|---|---|---|
| 2022 | 107 | 60 % | 185 | 60 |
| 2023 | 102 | 70 % | 170 | 70 |
| 2024 | 97 | 80 % | 155 | 80 |
| 2025 | 94 | 80 % | 155 | 80 |
| 2026 | 91 | 80 % | 155 | 80 |
| 2027 | 88 | 80 % | 155 | 80 |
| 2028 | 85 | 80 % | 155 | 80 |
| 2029 | 82 | 80 % | 155 | 80 |

Rows 2025–2029 equal the pack exactly. The test checks every field, and changing one pack value makes it fail.

**Owner decision needed (E01/E02a).** The evidence requests ask for each year's value to be "explicitly stated". The statute states the rule; each year's number follows by arithmetic from that rule. Accepting this derivation, which the test performs mechanically, closes E01/E02a without another source. A BMF page or tax-adviser attestation stays optional.

Not modelled by the engine, and not needed for the two scoped vehicles if registration and delivery fall in the same year: § 6 Abs. 7 lets a car keep the previous year's values when an irrevocable written purchase contract was signed before 1 December and delivery happens before 1 April of the following year.

## § 57a KFG (E09)

- Z 3 lit. a sublit. bb covers "Klasse M1, ausgenommen Taxis, Rettungs- und Krankentransportfahrzeuge". The schedule is "drei Jahre nach der ersten Zulassung, zwei Jahre nach der ersten Begutachtung und ein Jahr nach der zweiten und nach jeder weiteren", which is `[3, 2, 1, 1, 1]` over five years.
- For Z 3 vehicles the inspection window runs from the start of the preceding calendar month to the end of the **fourth** following month, so `grace_period_months: 4` is correct.
- **Comment defect.** `country-packs/AT/inspections.yaml` says the inspection can be done "up to 4 months before". The statute allows only from the start of the preceding month for Z 3 vehicles; the three-months-before rule applies to Z 1/Z 2. No engine value depends on the comment, so this PR leaves the pack untouched.
- The pack names ÖAMTC/ARBÖ as its source. The statute is the primary source and can replace them in `sources`.

## Remaining step for E05/E06/E22 (needs an owner GO)

Retrieve **VersStG 1953 § 6** (motorbezogene Versicherungssteuer) from `ris.bka.gv.at`. That means one or two pages, with the law found through RIS's own search or the BMF page that links it, never a guessed Gesetzesnummer (the earlier fetch used `10004549` and got the wrong law). The same parse-and-derive test is then extended to the BEV tiers (E05/E06) and to the ICE schedule after 2027 (E22).
