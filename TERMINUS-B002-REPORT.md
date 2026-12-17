# TERMINUS B002 — ROSETTA EUROPE II FINAL EVIDENCE RECOVERY

- Operation: TERMINUS B002 — ROSETTA EUROPE II Final Evidence Recovery
- Agent: Freebuff (FreeBUF)
- Date: 2026-12-17
- Repository: https://github.com/CarAutopsy/carautopsy
- Parent PR: https://github.com/CarAutopsy/carautopsy/pull/540
- Source branch: `fix/rosetta-europe-ii-b002-readiness`
- Source HEAD verified: `35d3e252ddc57033d534d6c09377afc8dd7fbf08`
- Expected base HEAD verified: `e479088ff1944713a21b36f6efb7baa2f57b6968`
- Main HEAD used for admission replay: `2595b9a1d5943ec7c194ea7401a2fc610f6eb6d7`
- Research branch: `research/rosetta-europe-ii-terminus-b002`
- Production SQLite modified: **No**
- Admission rules modified: **No**
- Readiness logic modified: **No**
- Human review register: **empty** (no assertion marked human-reviewed)
- Verdict: Evidence pack completed and published; 0 B002 configurations eligible for admission review without further human/identity/dated-price/AT-own-weight work.

## 1. Reproduced audit numbers

All 37 B002 rows exist on the working branch and are absent from main (`2595b9a...`). Replaying `scripts/ledger_admission.py --base 2595b9a...` reproduces:

- 37 additions refused admission.
- 34 identity or evidence holds.
- 3 potential duplicate candidates:
  - `smart.5.pro.rwd.bev` → possible duplicate of `smart.5.pro.rwd.my2026.bev`
  - `smart.5.pro-plus.rwd.bev` → possible duplicate of `smart.5.pro.rwd.my2026.bev` (false positive: `+` is stripped by the duplicate key)
  - `smart.5.premium.rwd.bev` → possible duplicate of `smart.5.premium.rwd.my2026.bev`
- 37 unsupported Austrian own-weight values cleared (current ledger `specs.at_own_weight_kg = null` for all 37).
- 8 provisional Austrian price candidates.
- 37 German prices numerically matching recovery/ADAC values.
- 35 WLTP values matching; 2 Renault WLTP corrections proposed.

Queue: 37 configurations × 2 markets = 74 rows in `b002_research_queue.json`. Every one of the 37 rows has `generation = null`; all currently carry `identity_status = UNRESOLVED_OBSERVATION` and evidence flags. These are additional admission blockers independent of price/weight.

## 2. Task A — Named identity conflicts

### Renault 4 E-Tech (2 configurations)

| Canonical ID | Trim | Battery | Power | MY | Market | Previous WLTP | Proposed WLTP | Source |
|---|---|---|---|---|---|---|---|---|
| `renault.r4-e-tech.52-kwh.advance.bev` | Advance | 52 kWh usable | 110 kW peak / 78 kW 30-min | 2026 | DE | 14.8 | **14.9** | ADAC idx 018 |
| `renault.r4-e-tech.52-kwh.iconic-plein-sud.bev` | Iconic „plein sud®“ | 52 kWh usable | 110 kW peak / 78 kW 30-min | 2026 | DE | 14.9 | **15.6** | ADAC idx 019 |

- Both ADAC current exact-variant pages give a **single** WLTP combined value (15.1 kWh table value for 52 kWh on Renault AT PDF is a different, non-variant table value; see below).
- Wheel size on both current ADAC pages: 195/60 R18.
- Trim/equipment explains the difference: Iconic „plein sud®“ adds the electric canvas roof; EU mass 1537 kg vs 1510 kg and CwA 0.778 vs 0.762 (Renault AT price list page 11).
- Cross-source discrepancy recorded, **not averaged**: Renault DE price list 14.04.2026 weighted combined 15.7 (range 15.9) for Iconic plein sud; Renault AT price list Datenstand 16.10.2026 15.1 kWh/100 km; Renault global press 07.10.2026 14.4 standard / 14.9 plein sud; ADAC current 14.9 / 15.6. Proposed values use current ADAC exact-variant pages; human review should confirm accepted source hierarchy.
- Identity status: RESOLVED for variant/trim/battery/power/market; ledger `generation` remains null.

### smart #5 (6 configurations)

| B002 canonical ID | Identity | Trim | Battery | Peak / cont. kW | Drivetrain | MY | Resolution |
|---|---|---|---|---|---|---|---|
| `smart.5.pro.rwd.bev` | #5 (HY11) | Pro | 76 gross / 74.4 usable LFP | 250 / 78 | RWD | 2026 | **CONFIRMED_DUPLICATE** of existing `smart.5.pro.rwd.my2026.bev` (HSN 2320/AAG). Preserve existing ID. |
| `smart.5.pro-plus.rwd.bev` | #5 (HY11) | Pro+ | 100 / 94 NCM | 267 / 85 | RWD | 2026 | **CONFIRMED_DISTINCT** (HSN 2320/AAH; 800 V). Not duplicate of Pro. |
| `smart.5.pro-plus-black-collection.rwd.bev` | #5 (HY11) | Pro+ Black Collection | 100 / 94 NCM | 267 / 85 | RWD | 2026 | **CONFIRMED_DISTINCT** trim (start 08/26; DE EUR 52,000). |
| `smart.5.premium.rwd.bev` | #5 (HY11) | Premium | 100 / 94 NCM | 267 / 85 | RWD | 2026 | **CONFIRMED_DUPLICATE** of existing `smart.5.premium.rwd.my2026.bev` (HSN 2320/AAH). Preserve existing ID. |
| `smart.5.premium-awd.awd.bev` | #5 (HY11) | Premium AWD | 100 / 94 NCM | 432 / 122 | AWD | 2026 | **CONFIRMED_DISTINCT** (HSN 2320/AAE; EU/Leergewicht 2345 kg; DE EUR 58,400). |
| `smart.5.brabus.awd.bev` | #5 (HY11) | BRABUS | 100 / 94 NCM | 475 / 140 | AWD | 2026 | **CONFIRMED_DUPLICATE** (semantic addendum) of existing `smart.5.brabus.awd.my2026.bev` (HSN 2320/AAF). Preserve existing ID. |

Key smart findings:

- **MY2026 Pro hold remains.** Existing `smart.5.pro.rwd.my2026.bev` carries `SMART_5_PRO_DE_PRICE_CONFLICT`. Official DE launch 28.04.2025 = EUR 45,900; ADAC current page shows EUR 45,900 with availability window 04/25–08/26 (ended). Existing canonical DE EUR 51,400 matches current Pro+ price and conflicts with MY2026 Pro evidence. Do not substitute the ended EUR 45,900 as a current price; keep hold.
- Official smart DE Line Overview (Stand 12.08.2026, idx 106): Pro+ EUR 51,400; Pro+ Black Collection EUR 52,000; Premium EUR 55,900; Premium AWD EUR 58,400; BRABUS EUR 61,900.
- Official smart DE launch (28.04.2025, idx 105): Pro EUR 45,900; Pro+ EUR 50,900; Premium/Pulse EUR 55,400; Summit EUR 56,900; BRABUS EUR 60,900.
- Official smart AT launch (08.05.2025, idx 103/104): Pro EUR 49,000; Pro+ EUR 54,000; Premium/Pulse EUR 58,500; Summit EUR 60,000; BRABUS EUR 64,000.
- smart AT specifications page (idx 029) currently lists Pro+/Pro+ Black Collection/Premium/Premium AWD/BRABUS only with `Leergewicht (kg)` 2260/2260/2260/2345/2378; **no Pro**. AT prices for MY2026/MY2027 remain dated-evidence blockers.
- Existing canonical prices for Premium (DE 55,400; AT 54,100) and BRABUS (DE 60,900; AT 59,600) conflict with current official/ADAC values; holds remain.

### Volkswagen ID. Polo Life (3 configurations)

| Canonical ID | Trim | Battery | Peak | AT price | Resolution |
|---|---|---|---|---|---|
| `volkswagen.id-polo.37-kwh.life.fwd.bev` | Life | 37 kWh net (38.5 gross) | **99 kW** | EUR 29,990 | **RESOLVED exact 99 kW variant**. Official AT list also has Life 85 kW - 37 kWh at EUR 27,990; excluded. VW AT news 16.07.2026 confirms 37 kWh is orderable (85 and 99 kW) — commercially offered, not only announced. |
| `volkswagen.id-polo.52-kwh.life.fwd.bev` | Life | 52 kWh net | 155 kW | EUR 33,790 | RESOLVED; distinct from Style 155 kW - 52 kWh (EUR 37,490). |
| `volkswagen.id-polo.52-kwh.style.fwd.bev` | Style | 52 kWh net | 155 kW | EUR 37,490 | RESOLVED. |

Do not merge Life/Style variants differing in power/battery/equipment line. VW AT price page has no effective date → preserved null.

## 3. Task B — Duplicate candidates

See `duplicate_candidate_register.json`.

- Candidates: 3.
- Confirmed duplicates: 2 (`smart.5.pro.rwd.bev`, `smart.5.premium.rwd.bev`).
- Confirmed distinct: 1 (`smart.5.pro-plus.rwd.bev`).
- Insufficient evidence: 0.
- Recommendation: keep existing canonical IDs; map duplicates to existing IDs; do not delete/reassign IDs. Addendum: `smart.5.brabus.awd.bev` is a semantic duplicate of `smart.5.brabus.awd.my2026.bev`; not emitted by current duplicate key because variant strings differ.
- Admission-rule note: current duplicate key strips `+` (`Pro+` → `pro`), causing the false positive. Rules were not changed in this research PR; OpenCode owns admission-rule changes.

## 4. Task C — Austrian own-weight evidence

See `at_own_weight_evidence_register.json`.

- Targets: 37. Verified: **0**. Unavailable: **37**. All remain `null`.
- No retrieved official Austrian source exposes a value explicitly labelled and defined as Austrian statutory `Eigengewicht` matching the admission contract.
- Observed labels rejected: `Leergewicht / inkl. Fahrer 75kg` (Renault), `Leergewicht betriebsbereit inkl. Fahrer (75kg)` (Nissan), `Leergewicht` (smart, Toyota), `Tatsächliche Masse` (VW), `Leergewicht fahrfertig` (Suzuki; footnote defines Eigengewicht per CoC minus 75 kg but lists no explicit per-config Eigengewicht value).
- Official pages/PDFs for Volvo, Fiat, Opel returned HTTP 403; BMW timed out; Mazda configurator returned JavaScript shell without data; Hyundai dealer PDF has no weight table; Zeekr/Lucid have no AT source in recovery (`AT_UNKNOWN`); smart Pro is absent from current smart AT specs.
- Forbidden conversion `AT own weight = EU mass − 75 kg` was **not** performed.

## 5. Task D — Eight provisional Austrian prices

See `at_price_evidence_register.json` and `research_receipt.json`.

| Canonical ID | Previous | Proposed | Effective date | VAT treatment | Status |
|---|---|---|---|---|---|
| `volkswagen.id-polo.37-kwh.life.fwd.bev` | 29,990 | **29,990** | null | inkl. NoVA, 20% MwSt., Frachtkosten | VERIFIED |
| `volkswagen.id-polo.52-kwh.life.fwd.bev` | 33,790 | **33,790** | null | inkl. NoVA, 20% MwSt., Frachtkosten | VERIFIED |
| `volkswagen.id-polo.52-kwh.style.fwd.bev` | 37,490 | **37,490** | null | inkl. NoVA, 20% MwSt., Frachtkosten | VERIFIED |
| `nissan.micra.40-kwh.engage.fwd.bev` | 27,990 | **27,990** | 2026-08-05 | inkl. NoVA und inkl. MwSt. | VERIFIED |
| `nissan.micra.40-kwh.advance.fwd.bev` | 30,590 | **30,590** | 2026-08-05 | inkl. NoVA und inkl. MwSt. | VERIFIED |
| `nissan.micra.52-kwh.evolve.fwd.bev` | 34,990 | **34,990** | 2026-08-05 | inkl. NoVA und inkl. MwSt. | VERIFIED |
| `renault.r4-e-tech.52-kwh.iconic-plein-sud.bev` | 38,360 | **38,590** | 2026-10-16 | Bruttopreis; unverbindl. empf. Verkaufspreis zzgl. EUR 350 netto Auslieferungspauschale | VERIFIED (corrected) |
| `opel.frontera-electric.gs.fwd.bev` | 34,610 | **null** | null | unknown | **BLOCKED** (HTTP 403 on opel.at datasheet + price list PDF) |

- AT_PRICE_TARGETS: 8; VERIFIED: 7; UNRESOLVED: 1 (Opel Frontera GS).
- Nissan PDF states „Gültig ab 05. August 2026“; Renault AT PDF states Datenstand 16.10.2026; VW AT price page has no effective date (null). No leasing/financing/trade-in/discount/converted German prices/estimates used.
- Additional existing gap: Toyota Urban Cruiser TEAMPLAYER 61 kWh FWD gross EUR **38,990** verified from official Toyota AT PDF (Stand Juli 2026; month-only date → effective_date null).
- Additional Hyundai Inster dealer PDF (lietz.hyundai.at, Preisliste Jänner 2026) gives Trend Line 42 EUR 27,390; Trend Line 49 EUR 29,390; Cross Line 49 EUR 33,990 — classified **RESEARCH_ONLY** (dealer domain, trim-line mapping, no day-level date). Not verified.

## 6. Task E — German recovery evidence

- 37/37 DE `Grundpreis` values verified numerically against retrieved ADAC exact-variant pages with matching make/model/trim/drivetrain/model-year fingerprint and SHA-256. DE_PRICE_CORRECTIONS: **0**.
- 35/37 WLTP values match current ADAC pages; **2 corrections**:
  - `renault.r4-e-tech.52-kwh.advance.bev`: 14.8 → **14.9** kWh/100 km.
  - `renault.r4-e-tech.52-kwh.iconic-plein-sud.bev`: 14.9 → **15.6** kWh/100 km.
- Numeric agreement alone is not admission acceptance: ADAC pages document no price effective date, so the existing `2026-12` price_date remains unsupported; ledger offers still lack `source_kind`/`source_market`/`value_status`; spec assertions lack archived hash/retrieval metadata; generation is null; identity holds remain. All 37 remain held pending human review.

## 7. Task F — Remaining Europe II gaps and blockers

Current queue `tco_near_ready_queue.json` has 40 entries (AT 38, DE 2): 1 one-field-away (`alpine.a290-gt-gt-performance-gts.standard.fwd.bev`), 39 two-field-away (incl. quarantined `forthing...` and `dongfeng.box...` DE missing `de_eur_price`, `consumption_kwh_100km`).

- **Alpine A290** (`alpine.a290-gt-gt-performance-gts.standard.fwd.bev`): identity unresolved/ambiguous (generic family row, trim/year/power null); official DE versions are distinct GT EUR 37,000 / GT Collection EUR 38,700 / GT Performance EUR 40,200 / GTS EUR 43,400. No generic Standard price assigned; BLOCKED.
- **Dongfeng Box** DE: ADAC search snippet only; WLTP not available (`k.A.`); not accepted as verified source bytes; BLOCKED.
- **Suzuki e-Vitara**: AT lines clear/shine/flash/ALLGRIP-e shine/flash do not map to DE trims Club/Comfort+/Comfort ALLGRIP-e; identity/price BLOCKED.
- **Toyota Urban Cruiser**: additional AT price verified (above); remaining dated-price/generation/identity holds.
- **Hyundai Inster**: 5 AT rows; dealer PDF covers only Trend 42/49 and Cross 49 as RESEARCH_ONLY; Lounge/Prime absent; no weight table.
- **Opel Frontera**: AT datasheet and price list 403; price unresolved.
- **Notice-affected 202 configurations**: not researched; OpenCode owns notice semantics.

Exact blockers (170 entries: 37 AT own weight, 30 AT missing/unresolved price, 37 generation, 37 DE price effective date, 26 identity status, 3 VW AT price date) are in `remaining_research_blockers.json`, each with canonical ID, model, trim, market, missing field, attempted URLs/hashes and reason.

## 8. Sources and acceptance

- 71 source URLs attempted; **65** returned HTTP 200 and were SHA-256 hashed from actual retrieved bytes; 5 returned HTTP 403 (Volvo AT, Fiat AT, 2× Opel AT, 1 extra) and 1 timed out (BMW AT). See `source_manifest.json`.
- All accepted assertions have URL, SHA-256, retrieval timestamp, title, page/section, exact German field label, exact value, unit, market, configuration identity, effective date only where documented (otherwise null).
- No search snippet was classified as verified; no hash was fabricated; no human review was marked.

## 9. Artifacts and OpenCode handoff

Artifacts in this PR (hashes in `data/research/terminus_b002/SHA256SUMS`):

- `TERMINUS-B002-REPORT.md`
- `data/research/terminus_b002/b002_research_queue.json`
- `data/research/terminus_b002/evidence_delta.json`
- `data/research/terminus_b002/identity_resolution_register.json`
- `data/research/terminus_b002/duplicate_candidate_register.json`
- `data/research/terminus_b002/at_own_weight_evidence_register.json`
- `data/research/terminus_b002/at_price_evidence_register.json`
- `data/research/terminus_b002/remaining_research_blockers.json`
- `data/research/terminus_b002/source_manifest.json`
- `data/research/terminus_b002/research_receipt.json`
- `data/research/terminus_b002/SHA256SUMS`

OpenCode integration instructions:

1. Treat `evidence_delta.json` as a proposed delta only; do not merge it directly into production SQLite or readiness logic.
2. Apply the 2 Renault WLTP corrections and 7 AT price values (plus Toyota AT price) only under existing admission evidence classification and human review; keep all research-only/blocked values out of verified fields.
3. Map duplicate candidates to existing canonical IDs (preserve existing IDs) as recommended; do not delete/reassign IDs.
4. Keep `smart.5.pro.rwd.my2026.bev` hold `SMART_5_PRO_DE_PRICE_CONFLICT`.
5. Keep all 37 AT own weights null; do not derive EU mass − 75 kg.
6. Keep human review register empty until owner review; exact published HEAD is sent in the PR handoff comment and final execution receipt.
