INFO: Could not find files for the given pattern(s).
# ROADWORTHY II — Batch 3 adversarial audit (QWEN-MAX, prompt-only, no tools)

**Scope limit:** verdicts below are against the data as stated in this prompt; file-level claims (sha256 values, field_provenance entries, adapter logs) are treated as asserted, not re-verified.

## Q1 — Model Y derived price via OeAMTC AT list price: **CONFIRMED**
39990 / 1.2 = 33325.00 exact; AT 20% MwSt correct. An independent club publication printing the AT-market brutto price is an acceptable documented basis at approximate tier when the OEM publishes no netto — provided provenance records DERIVED + approximate + the non-disclosure rationale, and the source sha256 is non-null. Variant-identity check passes internally: the same OeAMTC test documents 114 kW Dauerleistung and 1.906/510, matching ADAC at6613, so price and technicals describe one variant. Residual caution (not a block): confirm the OeAMTC "Preis:" line is the list price, not a test-car-with-options price; if the article distinguishes Testwagenpreis, the citation must point at the list-price line.

## Q2 — Model Y battery 60,0 usable (ADAC), gross null: **CONFIRMED**
ADAC Motorvarianten "(n)" column is a documented usable-capacity source; Tesla non-disclosure is stated; gross left null rather than inferred — exactly the batch-2 Scenic rule applied correctly. Condition: the 60000 Wh must be fielded as usable, and any efficiency/range cross-check must use usable, not an assumed gross.

## Q3 — Model Y own_weight 1906 (OeAMTC primary) with ADAC 1981 conflict preserved: **CONFIRMED**
AT-market base weight as primary for an AT record is jurisdictionally correct; CONFLICT_PRESERVED with equipment-difference explanation is the right handling. Both sources independently sum to 2416 (1906+510; 1981+435), so max_permissible is robust to the conflict. Payload consistency holds on the primary pairing: 2416 − 1906 = 510. Ensure no cross-source mixing (1906 with 435) anywhere in the record, and that the AT motor-tax weight input uses 1906, not 1981.

## Q4 — ID.3 B010 starting price as basis for named trim: **CONFIRMED**
48490 / 1.2 = 40408.333… → 40408.33, rounding disclosed via approximate. The B010 row matches the named configuration on all three axes (Style / 170 kW / 79 kWh), and `is_starting_price=true`, `is_exact_price=false` correctly disclose that options are excluded. Protocol-compliant at approximate tier; it is not an exact-price claim and must never be promoted as one.

## Q5 — Unit / plausibility / provenance scan: **CONFIRMED, no block on the stated data**
- Conversions all correct: 13,1→131; 16,4→164; 14,3→143; 18,0→180 Wh/km; 60,0/79,0/84,0 kWh→Wh; /1.2 VAT both.
- Sums correct: 2416 (both sources), 2430 (single source, flagged approximate — correct).
- #153 honored both: 114 vs 220 kW; 70 vs 170 kW, continuous/peak separated, ID.3 continuous from the exact tested configuration's Fahrzeugschein.
- Warranty plausibility passes the sharp checks: Model Y battery 8y/**160000**/70% is the RWD term (192000 would be LR/Performance — not used, correct); vehicle 4y/80000 matches Tesla basic terms; ID.3 vehicle 2y with km **null not inferred** — batch-2 rule applied.
- ID.3 WLTP 143 vs B010 14,4–18,7: 0,1 below the AT row's lower bound; keeping the exact-tested-config ADAC value with the divergence preserved is acceptable, but the divergence note must live in field_provenance, not only a handover.
- Motor-tax: STATUTORY annotation present; monthly equivalents 44.23 (Model Y) / 30.73 (ID.3) are plausible for the AT EV scheme given 114/70 kW continuous; exact statutory-bracket recomputation is not possible from this prompt — accepted on the annotation + documented inputs, not independently recomputed.
- **Conditional check (R5 lesson), not a finding on stated data:** no range_m.wltp was supplied for either vehicle. If the records carry one, it must be consistent with usable capacity (Model Y ≈ 60 kWh / 131 Wh/km ≈ 458 km implied; ID.3 ≈ 79 / 143 ≈ 552 km implied) or carry independent field-level provenance — an OEM marketing range above these implied values without provenance is block-worthy, as in R5.
- Precondition inherited from batch 2: every new source artifact (OeAMTC test, ADAC at6613, at6679, B010 row) must have non-null sha256. Asserted applied; not re-verified here.

## Q6 — Promotion risk beyond CONDITIONAL: **CONFIRMED ceiling, no promotion path**
- Model Y: DERIVED price, conflict-preserved own_weight, single-source usable battery with gross null, five approximate fields → CONDITIONAL is the ceiling.
- ID.3: starting-price basis (`is_exact_price=false`), single-source GVW sum, WLTP divergence vs the AT price row, five approximate fields → CONDITIONAL ceiling.
- Neither may advance without an exact OEM netto/exact-config price and a resolved (or single-source-consistent) weight; the adapter's approximate-field lists match the disclosed weaknesses, so no silent promotion vector is visible. Whatever license gate applies to verifiable status (per the R5 precedent) must also be present in `blocking_verifiable_status` for both records.

**Verdict: both records ACCEPTED at CONDITIONAL; no block-worthy defect found in the prompt-stated data.** Two carry-forward conditions: range-field consistency if range_m.wltp exists (Q5), and confirmation that the OeAMTC price line is list price, not test-car price (Q1).
