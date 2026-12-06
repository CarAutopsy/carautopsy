INFO: Could not find files for the given pattern(s).
# QWEN-MAX audit — ROADWORTHY III batch-B re-verification + batch-C (2026-12-06)

Scope: read-only verification against the committed worktree (HEAD `93f7981`); no code run, no files written. Adapter acceptance taken as reported, not re-executed. Verdicts bind to the committed artifacts, not to the dispatch's quoted numbers.

## PART A

**1) A1 — CONFIRMED, V4 lifted.** `catalog/variants/fiat.grande-panda.electro.la-prima.json:48,51` carries netto 23,666.67 with the full correction note: Elektro row `313.1SE.1.000`, contaminated 19,400 attributed to Hybrid row `325.1SK.1.000`, PDF sha256 `fbcefbd0…` recorded; same in `data/research/roadworthy/fiat.grande-panda.electro.la-prima_evidence_20261206.json:88-91`. 28,400/1.2 = 23,666.67 exact. Receipt unchanged and consistent: `docs/trials/ROADWORTHY_FIAT_GRANDE_PANDA_ELECTRO_LA_PRIMA_20261206.md:33,39` motor_tax 877.20, total 13,418.70; the engine report's own limitation confirms purchase price is not modelled in the engine total. Housekeeping: the `staging/roadworthy` copy is modified-uncommitted (git `M`) — commit or discard before merge; catalog/evidence are committed.

**2) A2 — CONFIRMED, V5/Q3 value block lifted.** `catalog/variants/peugeot.208.etank.156-gt-exclusive.json:29` = 145; evidence `…_evidence_20261206.json:71-73` binds 145 to the 156 header explicitly (136→16,1 | 156→14,5, correction noted); trial spec `source_value: 145`; trial MD line 53 quotes the header excerpt. Ratio 160/145 = 1.103 — plausible. **But** the record's `wltp_combined` field_provenance (lines 177-184) cites the OEM price list as `verified/official`, not the ADAC header — see finding P1 below, which applies to this record too. Housekeeping: the staging e-208 copy still holds stale 161.

## PART B

**3) Q3 — CORRECTED.** Values/units/plausibility are clean, but two findings:

**(a) The dispatch's motor_tax figures are wrong for all five vehicles; the committed receipts are correct.** Actual trial values (`docs/trials/ROADWORTHY_*_20261206.md:33`), each re-derived exactly from the record's own fields under `country-packs/AT/taxes.yaml` `bev_m1` (power: −45 kW, min 10, tiers 0.25/0.35/0.45; weight: −900 kg, min 200, tiers 0.015/0.030/0.045):

| Vehicle | Prompt claims | Committed | Re-derived (kW/kg) |
|---|---|---|---|
| Avenger | 939.00 | **949.80** | (4.25+11.58)×60 ✓ (62/1536) |
| Junior | 1,191.60 | **1,101.00** | (4.25+14.10)×60 ✓ (62/1620) |
| Q4 | 1,289.40 | **1,968.00** | (6.25+26.55)×60 ✓ (70/2035) |
| iX1 | 1,541.40 | **2,502.00** | (13.65+28.05)×60 ✓ (94/2085) |
| e-2008 | 939.00 | **1,106.40** | (4.25+14.19)×60 ✓ (62/1623) |

All five 5y totals reproduce exactly with the correct tax (energy = real_world×75,000 km×0.35 €/kWh, +750+4,500+2,000+94): 13,123.80 / 12,776.25 / 14,877.00 / 15,069.75 / 13,149.15 ✓. The quoted taxes are batch-B values (939.00 = e-208, 1,191.60 = R4, 1,289.40 = batch-B V1) — transcription contamination in the dispatch, not in the artifacts. Correct the handover numbers.

**(b) P1 — blocking provenance-metadata defect (fix before merge).** In all five batch-C records **and both batch-B records**, `energy.consumption_wh_km.wltp_combined` field_provenance cites the OEM price document / `atlas://…#pricing` with status `verified/official`, while the committed evidence attributes every value to ADAC (atlas WLTP empty). Demonstrably wrong for **iX1** (cited atlas prints 15.6 ≠ 171; no conflict note in the record) and **Q4** (`audi.q4-etron.40-advanced.json:177-184` cites a pricing anchor for consumption). Same misattribution on `max_permissible_mass_kg` source_url for Junior/Q4/iX1/e-2008 (limitation text correctly says ADAC-derived; URL points at the price list). Fix: re-point to the ADAC PDFs (sha256 already in `provenance.sources`), downgrade to approximate/medium, carry the conflict/limitation notes into the record — or commit OEM excerpts proving the printed values. Until then these fields may not claim `verified/official`.

Otherwise clean: VAT pairs exact (30,500×1.2=36,600; 39,900/1.2=33,250; 48,676/1.2=40,563.33; 47,330×1.2=56,796; 28,750×1.2=34,500); ratios 1.165/1.093/1.277/1.164/1.155 plausible (Q4 heavy consumer disclosed; Junior 1.093 borderline, no inversion); battery-only warranty honored (vehicle terms null; SoH null unless printed); #153 honored (continuous from Fahrzeugschein lane); KDV 1k open, `statutory_use_permitted=false` disclosed.

**4) Q4 — CORRECTED.** The approach (ADAC tested-config 171 primary, atlas 15.6 preserved) is right, but as committed the conflict lives only in `batchc_params.json`/evidence (`bmw.ix1.xdrive30_evidence_20261206.json:73`); the record itself cites the contradicting atlas as `verified/official` with no conflict note, and the peak 230-vs-225 note is likewise absent from the record. Not acceptable until P1 is fixed for iX1.

**5) Q5 — CONFIRMED.** Derived netto acceptable at CONDITIONAL: approximate tier, `netto_documented=false`, adapter-flagged, arithmetic exact, dated web observation. Caveats to keep disclosed: "ab" is the line-entry lower bound (Advanced trim may exceed it); web source, not a printed list; no upgrade to verified price tier without a printed netto.

**6) Q6 — CONFIRMED, no promotion beyond CONDITIONAL.** Gates: approximate own_weight/real_world/first_reg everywhere; derived max_mass (4/5) and derived price (Q4); RESEARCH_ONLY OEM licenses forbid activation; AT tax pack `status: draft` pending legal sign-off; KDV 1k Eigengewicht open; iX1 preserved conflicts; report-level gates `field_provenance_gate: ABSENT`, `engine_readiness: NOT_RUN`; NOT_FOR_PUBLICATION labels present. VERIFIED remains blocked per owner directive.

Non-blocking: Avenger GVW 2015 is AT-doc-primary with the ADAC Summitplus sum (1536+479) as corroboration — do not describe it as variant-exact verification of the Longitude (batch-B Q4 precedent); test-car weights on lower AT trims (Avenger/Junior/e-2008) stay approximate.

**Summary:** A1/A2 value blocks lifted; batch-C values and receipts clean (dispatch tax figures corrected); one new fix-before-merge item — P1 record-level WLTP/max_mass source attribution across all seven ROADWORTHY-III records, worst at iX1/Q4. CONDITIONAL ceiling intact.
