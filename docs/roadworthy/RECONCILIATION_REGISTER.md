# OPERATION ROADWORTHY — Chore 1: Research Reconciliation Register

- Operation: ROADWORTHY (P0 product readiness)
- Dispatcher: Cline (agent); Qwen-Max (`qwen4-max` via Qwen Code CLI 0.29.5, subscription) engaged for independent cross-reference (bounded packages; see §7)
- Baseline worktree: `fg-agent/wt-roadworthy` @ `413831a8d6244409aa164e976894ce212deb772f` (PR #305 `feat/launchpad-local-first` head)
- Baseline engine state: bridge `/coverage` → `accepted_count: 0 / 120`, engine 0.5.0, AT@1.2.0-draft

## 1. Where the collected information resides (inventory)

| Corpus | Location | Contents | Volume |
|---|---|---|---|
| MOTOR ATLAS (Mistral) | `data/research/motor_atlas_mistral_b001..b015_20261203/04.json` (+ A11 mappings v1–v4, review corrections r1–r4, collision reports, b013 source captures) | AT/DE/NL trim-level observations: identity, powertrain (peak + 30-min continuous where documented), masses, WLTP, pricing (incl. documented netto), provenance w/ per-field source_ids | 542 records (AT 288, DE 251, NL 3) |
| FIRST100 ledgers | `data/research/first100/first100_family_ledger_2026120{4,5}*.json` (v1–v3) + intake digest 209–219 + backlog triage + NEXUS intake register/closeout (`data/research/intake/`) | Family-level research: 144 families researched / 152 distinct observed / 0 verified / 0 TCO-ready (fail-closed), dedup totals, retraction #153 | ledger v3 346 KB; register 163 items (30 NEW_USEFUL / 69 NEEDS_OWNER / 57 OUT_OF_SCOPE / 6 ALREADY_DIGESTED / 1 DUPLICATE) |
| Accepted catalogue | `catalog/variants/*.json` (120) + `catalog/makes/*.yaml` (4) | EEA-derived Skoda records (Fabia 19, Octavia 64, Rapid 4, Superb 18), Nissan Leaf ×9, single records: Kia EV3, Renault 5 (stub), Tesla Model 3 (quarantined D-02), Tesla Model Y (stub), VW Tiguan TDI, Fiat ×1 | 120 records, **0 pass `adapt_record`** |
| GRAND LEDGER | branch `research/grand-ledger-274`: `scripts/grand_ledger.py`, `docs/research/grand-ledger.md`, `catalog/candidates/owner-approved-approximate-2026-11-22/` (VW Golf/Tiguan/T-Roc/ID.3 + XPeng G6/G9/P7/L03/X9 + manifest) | Deterministic research projection + owner-approved approximate price candidates | branch-local |
| FOUNDRY lane | FareGraph/platform (VM worktree `wt-gemini-foundry-math-lab`: "foundry: math lab and top-5 dossiers"); grand-ledger doc: "The FOUNDRY lane continues to hold its original receipts and dispositions" | Historical receipts/dispositions lane | referenced, not blocking |
| AT tax-pack evidence | `docs/evidence/at-tax-pack/retained-2026-12-05/` + `docs/operations/AT_TAX_PACK_GAP_REGISTER_2026-12-05.{md,json}` | BMF NoVA/motor-tax, E-Control tariffs, Statistik Austria, RIS §57a copies + 25-item gap register (G-01…G-25) | 8 retained files |
| Trials | `data/trials/pilot_set_v2_20261205.json`, `docs/trials/TCO_TRIAL_20261205*.md`, ÖAMTC ignition receipt | 6 Mercedes AT trims REFUSED by engine 0.5.0/0.5.1; 8 ÖAMTC SOURCE_BENCHMARK rows reproduce cent-exact | — |
| NEXUS payloads | locators `inbox/{provider}/2026-12-04/NX-*.md` with payload SHA-256 — **bytes NOT committed in any nexus branch/main** (READMEs only); content survived via digests into `intake_digest_209_219` + `NEXUS_BACKLOG_CLOSEOUT` | Original research payloads | digest-transferred |

## 2. Why research has not reached the canonical catalogue (root causes, evidence-based)

1. **Fail-closed mandatory fields are absent corpus-wide.** `adapt_record` requires (all powertrains): variant_id, powertrain, vehicle_class, first_registration_date, own_weight_kg, max_permissible_mass_kg, co2_wltp_gpkm, AT-net purchase price; BEV: 30-min continuous power + real-world Wh/km. Atlas full-mandatory intersection across all 542 records: **0 records** (§3).
2. **AT Eigengewicht guard.** `cross-source-reconciliation-design.md` L30: foreign MRO/unladen weights (EEA/RDW/ADEME/ASTRA/VCA/MOTOR_ATLAS) must NEVER populate `at_eigengewicht_kg` (`FOREIGN_MASS_CANNOT_SUBSTITUTE_AT_EIGENGEWICHT`). Gap register G-15/G-16: masses come from type-approval/COC/registration documents — 120/120 records blocked.
3. **Retraction #153.** Three Skoda records (Enyaq 85X AWD, Elroq 85X AWD, Elroq RS AWD) had `electric_motor_continuous_power_w = 77000` RETRACTED — peak power had been promoted as continuous power. Field recovery must distinguish Dauerleistung (30-min) from Spitzenleistung.
4. **UNVERIFIED by design.** All atlas records carry `status: UNVERIFIED` + `RESEARCH_ONLY` rights (OEM price lists: "Aktivierung im Katalog verboten" per license terms); A11 acceptance is a shape check, not authentication; reconciled values are `ANALYTICAL_CANDIDATE_UNVERIFIED` with `statutory_use_permitted: false`.
5. **Quarantine.** `tesla.model-3.highland.rwd-60` is quarantined (D-02: 1000× battery unit defect; ev-database.org reference-only values cannot substitute primary evidence).
6. **Price policy.** Prices must be dated, market-isolated, VAT-basis-explicit; derivation forbidden except the documented owner-approved-approximate tier (approximate-price-protocol v1: verified/derived/approximate/approximate_cross_market/range/unavailable).
7. **Owner ruling #135/#138** (ICE/HEV net-price NoVA basis) remains open — blocks ICE lanes, NOT BEV lanes.

## 3. Distinguishing counts (duplicates counted once)

| Class | Count | Basis |
|---|---|---|
| Raw research records | 542 atlas + 163 NEXUS register items + 144 ledger families | sum of source records |
| Unique vehicle families (research) | 152 distinct (144 researched, 8 unattempted) | ledger v3 `counts` |
| Unique configurations (research, BEV-relevant) | 108 BEV atlas records; 45 AT-market BEV records | group-by make/model/market |
| Accepted catalogue records | 120 | catalog/variants |
| Calculation-ready variants | **0** | adapter acceptance 0/120 (bridge + static replication) |
| BEV records with documented AT netto price | 28 atlas (`price_note` "Netto …") | atlas pricing blocks |
| BEV records with documented 30-min continuous power | 46 | atlas power fields |
| Full-mandatory intersection (single record) | 0 | composition required |

## 4. Candidate evidence matrix (10 proposed families)

| Family | Atlas | FIRST100 | NEXUS | Catalogue | Assessment |
|---|---|---|---|---|---|
| Tesla Model Y | 0 | rank 6, researched, 12 src | S021/S022 benchmark lanes | stub + media photoset | compose from ledger/benchmarks + new evidence |
| Tesla Model 3 | 0 | rank 23, researched, 5 src | — | full skeleton, **quarantined D-02** | needs primary evidence |
| VW ID.3 | 3 AT (B010: no 30-min, no masses, starting prices) | researched, 2 src | — | none | **owner-approved-approximate candidate exists** |
| VW ID.4 | 0 | researched, 2 src | issue 162 | none | weak |
| Škoda Enyaq | 4 DE + 4 DE Coupe | researched, 7 src; dup #144/#145 once | — | none | DE-market atlas; retraction #153 history |
| Škoda Elroq | 4 DE | researched, 15 src; ÖAMTC lane S021→S022 | — | none | strong research; DE-market |
| Kia EV3 | 0 | researched, 10 src; ÖAMTC lane | — | real record (official Kia AT source, thin fields) | strong; needs field closure |
| Hyundai Inster | 0 | **NOT IN LEDGER** | none | none | **weakest — replacement candidate** |
| Renault 5 E-Tech | 4 AT (B003 official AT price list 04.11.2026: netto+NoVA 0%+Dauerleistung 78 kW+GVW 1920) | researched, 4 src | issues 136/152/154 (digest) | stub | **STRONGEST — pilot vehicle** |
| BYD Dolphin | 0 | unattempted, 3 src | #195 notes | none | weak |

Substitutions per mission rule (initial): Hyundai Inster → VW Golf; BYD Dolphin → VW ID.7 — REVISED after Qwen-Max cross-check (see §8): Golf rejected because it is ICE (would import the open #135/#138 net-price ruling into a BEV pilot); final substitution for Inster is **Renault Scenic** (4 AT atlas records, same official Renault AT source batch B003 as the pilot: documented 30-min continuous power 55 kW, GVW 2340–2345 kg, WLTP 17.3–17.6 kWh/100 km, exact brutto + documented netto prices).

## 5. Composition sources for mandatory fields (BEV)

| Field | Sanctioned sources |
|---|---|
| own_weight_kg (AT Eigengewicht, KDV 1967 §1k) | NOT from foreign MRO (guard). Documented manufacturer AT data + type-approval-derived club datasheets (ADAC/ÖAMTC) as **approximate, analytical-candidate** values; statutory equivalence left open → CONDITIONAL only |
| max_permissible_mass_kg | manufacturer AT documents (GVW); cross-check Zuladung + Leergewicht |
| continuous power 30-min | manufacturer docs (Renault 5: 78 kW Dauerleistung; ADAC "nach Fahrzeugschein") — NEVER peak (retraction #153) |
| real-world consumption | ÖAMTC/ADAC measured tests (Ecotest), benchmark lanes in intake payloads |
| CO₂ | 0 for BEV (accepted-record convention, eea-2887803: `co2_wltp_gpkm: 0.0`) |
| first_registration_date | model-year Jan-1 convention per accepted EEA records (approximate) |
| vehicle_class M1 | documented transform (pilot_set_v2 inputs: passenger→M1) |
| price excl. VAT | documented netto (Renault 5: 27.241,67 € netto / 32.690,– brutto / NoVA 0%, price_date 2026-11-04) → **verified tier** |

## 6. Register conclusion

Research → catalogue conversion is **not** blocked by missing research but by (a) the fail-closed mandatory-field contract, (b) the AT Eigengewicht statutory guard, (c) UNVERIFIED/RESEARCH_ONLY evidence classes, (d) the absence of a composed-record pathway in `catalog/variants`. Sanctioned bridge: compose per-configuration candidate records with per-field provenance (verified where documented, approximate where club-measured/range-derived), run through staging conventions + `tco_trial` on the VM, present as draft-PR catalogue-update proposals with explicit evidence classes and acceptance dependencies. CONDITIONAL_SCENARIO is the honest ceiling; VERIFIED stays structurally unreachable (#280 unmerged, pack draft).

## 7. Qwen-Max engagement receipts (Chore 1)

- Live capability proof: `qwen -m qwen4-max -p "Reply with exactly: OK"` → `OK`.
- `chore1_crossref_prompt.txt` agentic dispatches (3×) died silently mid-run (~2–3 min in, no stderr; usage records show sessions with tool calls then no completion record). Long unattended agentic runs are unreliable in this CLI environment — documented as an operational finding.
- Adjusted engagement pattern (mission-compliant): dispatcher extracts evidence (PowerShell/VM), Qwen-Max receives **bounded tool-free analysis/verification packages**; per-package receipts recorded in §7 addenda.

## 8. Qwen-Max package receipts (Chores 2 + 8) — verbatim outputs archived at `fg-agent/roadworthy-qwen-*.txt`

- **Selection cross-check (tool-free):** substitutions CONFIRMED with the ICE caveat that drove the Golf→Scenic revision; ten-family readiness ranking delivered (1 Renault 5 → 10 VW ID.4 with per-family blocking fields).
- **Chore 8 audit pt1 (technical values):** all seven checks CONFIRMED (unit conversions exact; no peak-as-continuous; 52/55.2 kWh pairing plausible; 32,690/1.2 = 27,241.67 VAT arithmetic; 1,924→payload 396 kg consistent; BEV CO₂=0; adapter ACCEPT with approximate triple). One FLAG adopted: **WLTP range tension** (430 km vs 52,000/142 = 366 km battery-to-wheel; ~410 km published) → recorded as `range_note` limitation in the record; publication-blocked until resolved.
- **Chore 8 audit pt2 (governance):** owner-directive use of RESEARCH_ONLY data judged acceptable for a draft-PR proposal, but the **data-rights gate was missing from blockers → ADDED** to `blocking_verifiable_status` (finding Q5). Caveat A (PDF-vs-atlas provenance chain) answered: the committed b003 atlas record is the documented transcription of AT-R5-PL with retrieval metadata. Caveat B (WLTP trim-qualification) → limitation text added.
- **Engine-run receipts (Qwen-Max consumption):** each bounded package completed in ~30–90 s; long agentic crawls remain unreliable (documented above).