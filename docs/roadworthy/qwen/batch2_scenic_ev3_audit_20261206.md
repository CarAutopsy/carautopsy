INFO: Could not find files for the given pattern(s).
# ROADWORTHY II batch 2 — adversarial audit (QWEN-MAX, prompt-only, read-only)

## Q1 — Scenic GVW conflict handling: **CONFIRMED, with one required disclosure**
AT-doc primary (2340 kg) + CONFLICT_PRESERVED (ADAC 1927+514=2441) is the correct protocol for a ~101 kg divergence that cannot be resolved from available documents. Two conditions:
- The conflict note must record the **implied payload inconsistency** (2340−1927=413 kg vs ADAC 514 kg), not just the GVW delta — otherwise a downstream consumer can silently pair AT GVW with ADAC own_weight.
- Note the direction anomaly: the older MY24 87 kWh test car sums **heavier** (2441) than the newer 89 kWh generation's AT GVW (2340). "Measurement basis/generation" is plausible but unproven; keep it as hypothesis text, not explanation-of-record. Acceptable at CONDITIONAL with `statutory_use_permitted=false` on the weight pairing.

## Q2 — Scenic real-world generation deviation: **CONFIRMED**
ADAC Ecotest 20.6 kWh/100 km (incl. losses) on MY24 87 kWh, applied to MY26/27 89 kWh with `real_world` flagged approximate and the deviation documented, is sufficient for a CONDITIONAL real-world estimate. Same model/motor; ratio 206/176 ≈ 1.17 is plausible. Heavier 89 kWh pack biases the estimate slightly low — covered by the approximate flag, no correction required.

## Q3 — EV3 derived price: **CONFIRMED**
37490 / 1.2 = 31241.666… → 31241.67 ✓ (AT 20% MwSt, NoVA 0 for BEV). Kia prints no netto; derived tier + approximate flag + documented brutto source is exactly the approximate-price-protocol path. Honest labeling confirmed as described. Verify before merge that the brutto source carries a **non-null sha256** (the R5 candidate shipped `sha256=null` under a "hash-verified" claim — do not repeat).

## Q4 — EV3 50 kW continuous: **CONFIRMED**
Stronger than the question implies: ADAC at6480 prints the 50 kW Fahrzeugschein value **for the 58.3 kWh configuration itself**, so no cross-variant extrapolation is actually needed; the identical-motor argument is only corroboration. Since Austrian motor-related tax keys off Dauerleistung laut Fahrzeugschein, this is the statutorily relevant value. Limitation text is adequate if it states (a) Kia publishes no 30-min rating, (b) source is Fahrzeugschein via ADAC, not an OEM 30-min spec. #153 peak-vs-continuous separation honored (50 kW vs 150 kW).

## Q5 — Unit/plausibility/provenance sweep
**All unit conversions check out:** 42075×1.2=50490 ✓; 17.6/20.6/14.9/17.1 → 176/206/149/171 Wh/km ✓; 55/160/50/150 kW → W ✓; 89/58.3 kWh → 89000/58300 Wh ✓. EV3 mass triangle 1754+516=2270 exact vs Kia GVW ✓ — strongest consistency in the batch. Real-world/WLTP ratios 1.17 and 1.15 plausible.

**Motor-tax internal consistency ✓:** Δ(1548.60−1237.20)/5 = 62.28 €/y = Δweight 173 kg × 0.36 €/kg/y — matches a progressive weight-based EV formula exactly; both continuous ratings sit below the kW threshold, consistent with a weight-only delta. No arithmetic defect.

**One labeling defect to fix (not acceptance-blocking, but fix before merge):**
- Scenic `motor_tax 1548.60 STATUTORY` is computed from `own_weight 1927 kg`, which is **approximate and from the MY24 generation**. The formula is statutory; the input is not verified. Either annotate the receipt ("statutory formula, approximate weight input — scenario amount") or re-derive from registration data. As written, STATUTORY overstates the evidentiary status of the amount. EV3 has the same structure but its weight is exact-config and cross-checks to GVW, so exposure is limited to the approximate flag itself.

**Verify-before-merge (unproven from prompt, per R5 precedent):**
- Non-null sha256 on all primary sources (AT lists, ADAC at6440/at6480, Kia tech data).
- Warranty scope: Scenic 8y/160k/70% is a **battery** warranty (Renault vehicle warranty is 2y) — must be fielded as battery terms, not vehicle terms. EV3 7y/150k is Kia's vehicle warranty; confirm the 70% SOH threshold is actually sourced for the battery rather than copied from the Scenic pattern.
- Scenic battery: 89000 Wh is fielded as **usable** per AT doc with gross undocumented — ensure no `gross` field was inferred; usable-based implied WLTP range ≈ 506 km (89000/176), which is below marketed figures — fine as long as no `range_m` field is asserted without provenance (the exact R5 blocking defect).

**No block-worthy defect confirmed from the prompt data.** Both records are acceptable at CONDITIONAL with the motor-tax annotation added and the three verification items closed.

## Q6 — Promotion risk: **CONFIRMED (none observed)**
Receipts are stamped CONDITIONAL_SCENARIO, adapter acceptance carries explicit approximate-field lists, coverage 3/122 is stated, and no verified/promoted status is claimed. Only watch-item: the STATUTORY token on motor_tax must not be readable as statutory-use clearance for the approximate weight input (see Q5).

**Verdict: both draft-PR records acceptable at CONDITIONAL; fix the STATUTORY-input annotation and close the sha256/warranty-scope/battery-field checks before merge.**
