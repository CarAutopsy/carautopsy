INFO: Could not find files for the given pattern(s).
Audit from prompt only; no tools used. All arithmetic re-derived below.

## Q1 — CORRECTED: two blocking defects

**V4 (Grande Panda) price pair fails VAT arithmetic.** 19,400 × 1.2 = **23,280 ≠ 28,400**; 28,400 / 1.2 = 23,666.67. Both figures can be "source-printed" yet not be one list-price VAT pair — likely Aktions-/importer-net vs. list-brutto, or different columns/trims. Reconcile the printed column semantics (Vogl Auto sheet) before merge; do not silently pick one.

**V5 (e-208) real_world 160 < WLTP 161.** Ecotest includes charging losses; expected ratio ≈1.1–1.25 (the other four: 1.22 / 1.13 / 1.18 / 1.18). A ratio of 0.994 is physically implausible and is positive evidence the 16.1 WLTP column is misassigned (see Q3). Blocking.

Everything else **CONFIRMED**:
- VAT exact: V1 32,075×1.2=38,490; V2 34,790/1.2=28,991.67; V3 25,760/1.2=21,466.67; V5 32,600×1.2=39,120.
- Motor tax: all five reproduce **exactly** under the statutory EV formula (€1.00/month up to 55 kW + €0.25/kW above; €0.03/kg above 1,100 kg) × 60 months: V1 (1.00+683×0.03)×60=1,289.40; V2 (6.75+437×0.03)×60=1,191.60; V3 763.80; V4 877.20; V5 939.00. STATUTORY annotation is explicit only for V1 in this prompt — confirm it is carried on 2–5 in the records.
- Continuous/peak pairings (55/160, 78/110, 53/83, 53/83, 62/115) and usable/gross battery pairings all plausible; #153 honored. Battery-only warranty fielding per rule.

Non-blocking notes: V3 battery km term 106k vs V4 160k on the same platform/battery — unusual; confirm both are genuinely printed. V3/V4 WLTP 16.8 implies ~261 km vs marketed ~320 km — source-printed twice, accept, but note. V1 implied payload mixes lanes (AT GVW 2,265 − ADAC 1,783 = 482 kg vs ADAC-internal 375 kg) — disclose both, not just the ~107 kg GVW delta.

## Q2 — CONFIRMED: derived GVW acceptable
Documented sum (1,554+431=1,985; 1,530+380=1,910), single source, adapter flags `max_mass` approximate, implied payload disclosed. Conditions: keep approximate tier, `statutory_use_permitted=false`, no exact cross-check claimed. Unlike V2/V3 there is no independent GVW source — do not upgrade to exact without one.

## Q3 — CORRECTED: must re-verify before merge
Column-order assignment is inference, not source attribution — the atlas WLTP being empty removes the only cross-check. The 160<161 inversion (Q1) is affirmative evidence of misassignment, not merely a documented risk. The fix is cheap: read the variant header in the committed at6392 PDF (sha256 recorded) and bind 16.1 (or the correct value) to the 156-PS header explicitly in `field_provenance`. Until then, hold or drop the field; "divergence risk documented" alone does not clear the merge bar.

## Q4 — CONFIRMED: acceptable with documented note
Same powertrain config (110 kW peak / 78 kW continuous double-sourced; 52-kWh column matched), equipment delta documented. Caveat: own_weight 1,537 and the "EXACT" 1,537+443=1,980 sum are **ADAC-internal consistency for the German Iconic test car**, not verification of the AT Techno's masses. The adapter already marks own_weight approximate — that must stay; do not describe the cross-check as variant-exact.

## Q5 — CONFIRMED: no promotion beyond CONDITIONAL
- V4 and V5 are currently **below merge bar** until the price-pair and WLTP-attribution defects are fixed.
- V1–V3 remain CONDITIONAL: approximate own_weight/real_world/first_reg everywhere; V1 additionally carries the preserved ~107 kg GVW conflict, the atlas 67-kWh battery deviation, and open KDV 1k.
- Trial RAN 5y totals are not recomputable from this prompt (finance params absent); ordering is plausible (V5's low energy/tax offsets its price), no internal contradiction detected — **not verified**.

**Summary:** 3 of 5 clean at CONDITIONAL; V4 price reconciliation and V5 WLTP header re-verification are the two fix-before-merge items.
