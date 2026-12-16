# DACH-010-R1 execution receipt

Standard-adapter research operating replay, research only. No production
database was touched, no engine was repinned, #420 and #433 were not modified,
nothing was merged or deployed, and nothing was published. Both country
packs are draft, so every result is non-publishable and no publication gate
was called. DE ownership was not implemented.

- Ledger / PR #432 base: `93f02831a12b0a61c34d83d093906ac92fa6ac3a`
- Engine / PR #420 (read-only, separate checkout): `b42d8d9347782f9b9f4b104bedde8bb36444d1e7`
- Reference date: `2026-12-16`
- Output directory: `data/research/price_atlas/dach010_r1/` (the committed
  `dach010/` baseline artifacts are preserved unchanged).

## Commands

```text
python scripts/rosetta_engine_bridge.py \
  --ledger-root . \
  --engine-root <ENGINE_ROOT> \
  --as-of 2026-12-16 \
  --expect-engine-head b42d8d9347782f9b9f4b104bedde8bb36444d1e7 \
  --out-dir data/research/price_atlas/dach010_r1

# strict baseline reproduction (12 accepted):
python scripts/rosetta_engine_bridge.py ... --no-research-operating

CARAUTOPSY_ENGINE_ROOT=<ENGINE_ROOT> python -m pytest \
  tests/test_tco_adapter.py tests/test_rosetta_engine_bridge.py \
  tests/test_dach010_r1_adapter.py tests/test_dach009_replay.py \
  tests/test_rosetta_policy.py tests/test_price_atlas.py -q

# engine worktree (pinned tree, unmodified):
python -m pytest tests/test_tco_engine.py tests/test_calibration.py -q
```

## Mission A — adapter research operating mode

`scripts/tco_adapter.py::adapt_record(record, country=None, *,
research_operating=False)` (plus `generate(..., research_operating=False)`
and the CLI flag `--research-operating`). Default strict behaviour and
existing callers are unchanged; the mode is explicit opt-in only.

- Measured real-world BEV consumption is preferred when present and
  evidence-backed (`consumption_basis="measured_real_world"`).
- Where measured consumption is absent, positive finite evidence-backed
  (`verified`/`approximate`) WLTP combined consumption may be the basis
  (`consumption_basis="wltp_combined_fallback"`,
  `consumption_evidence_quality` disclosed). WLTP stays in
  `energy.consumption_wh_km.wltp_combined`; `real_world` is never populated
  from WLTP. A WLTP value without evidence does not fall back.
- Present-but-invalid consumption always fails closed (bool, NaN, infinity,
  zero, negative, non-numeric now rejected by a finiteness check in
  `_valid_value`); an invalid measured value is never masked by WLTP.
- Both consumption fields missing/unevidenced: rejected.
- AT BEV: continuous power still required (the AT engine path reads it for
  motor tax, with own weight and permissible mass). DE BEV research
  operating: continuous power not required (the DE engine path taxes on
  permissible mass only); DE maximum permissible mass is still required.
  Strict mode requires continuous power for every BEV, as before.
- Unsupported explicit markets (anything but AT/DE) fail closed in both
  modes; `country=None` keeps the historical unscoped strict behaviour.
- No fabricated values, no synthetic provenance, no engine changes
  (`scripts/tco_engine.py`, `engine/countries/at.py`, `de.py` untouched;
  calculations ran in the pinned b42d8d9 tree).

Bridge: `rosetta_engine_bridge.adapt_case(..., research_operating=False)`
preserves existing strict callers; `run(...)`/`main` opt in explicitly
(`--research-operating` by default, `--no-research-operating` for strict).

## Mission B — provenance discrepancy reconciled

Baseline defect: all 148 committed `dach010/adapter_results.jsonl` records
carry `adapter_owner_decision=["provenance.confidence"]`, yet the DACH-010
receipt claimed "no pair has an owner-decision field". Cause:
`provenance.confidence` is mapped as an optional field in `FIELD_MAP` with
no per-field annotation in the bridged record, so `_field_provenance`
classifies it `owner_decision_required`; the adapter drops it from the
engine input and lists it, but because the field is optional it never
blocked acceptance. The receipt conflated that with required evidence.

Fix (genuine unresolved evidence is not erased): the adapter now reports
the split alongside the legacy key, whose semantics are unchanged:

- `owner_decision_fields` — legacy, every `owner_decision_required` field;
- `blocking_owner_decision_fields` — required-and-applicable fields only;
- `non_blocking_owner_decision_fields` /
  `optional_metadata_diagnostics` — optional fields dropped from the
  engine input but reported (e.g. `provenance.confidence`).

Reconciled counts for this run (adapter_results, census, summary, receipt):
blocking 0 records / 0 field instances; optional-metadata 148 records,
`provenance.confidence` ×148 (AT 92, DE 56); legacy-all 148. The diagnostic
remains visible as a non-blocking gap in
`remaining_evidence_gaps.jsonl` (148 rows).

## Mission C — replay of the complete population

Exactly the original 148 market pairs (612 input pairs, 124 unique
`ca_id`, 24 shared AT+DE, AT 92 / DE 56) were replayed through the standard
adapter and the real pinned engine. No minimal-input fallback, no manual
financial calculations, no dropped candidates, no hardcoded counts (the
strict count 12 is recomputed with the same adapter in every run).

- Adapter accepted: strict 12 (AT 9, DE 3) -> research **148 (AT 92, DE 56)**;
  rejected after: 0. (Legacy DACH-009 adapter flag: 0, minimal-input replay.)
- Operating calculations: **148 OK (AT 92, DE 56)**, 0 errors, 0 not-run.
- Consumption basis: measured real-world **12** (AT 9, DE 3), WLTP combined
  fallback **136** (AT 83, DE 53); evidence quality `approximate` ×148.
  `consumption_method` is recorded on every adapter/comparison row.
- Ownership (unchanged AT-only logic): AT OK 82, AT blocked 10 (foreign
  reference, no AT acquisition price), DE blocked 56 (DE ownership not
  implemented by design).
- Financial comparison vs DACH-009 (148 comparable rows): every component
  (NoVA, motor tax, electricity/energy, maintenance, insurance, tyres,
  inspection), total, monthly and per-km deltas are **0 cents / 0.0 EUR**;
  0 discrepancies over EUR 0.01, so no investigation rows were required.
- Market isolation: 0 market leaks, 0 country-pack mismatches;
  publishable: false on every row.

## Remaining evidence gaps

`remaining_evidence_gaps.jsonl` (306 rows, all non-blocking in research
mode): measured consumption still unavailable for the 136 WLTP-fallback
rows (fallback disclosed, measured evidence still to obtain); DE
continuous power unavailable for 22 rows (not required for DE operating
calculations; required for AT/strict); `provenance.confidence`
optional-metadata diagnostic for 148 rows (see Mission B). Rejections by
field after research replay: **none** (`top_field_blockers: []`).

## Tests (Mission D)

New `tests/test_dach010_r1_adapter.py` proves: strict default unchanged;
measured precedence; WLTP fallback; WLTP never becomes measured; both
missing rejected; bool/NaN/infinity/zero/negative/non-numeric fail (incl.
invalid measured not masked by WLTP); AT continuous-power failure; DE
continuous-power pass (adapter and pinned engine); DE/AT missing maximum
mass failure; unsupported markets fail closed; optional metadata reported
accurately vs blocking evidence; rejected records never reach the engine;
publication disabled; AT/DE offer isolation; all 148 keys reconcile
(strict/research/DACH-009/DACH-010 baselines, 124 unique `ca_id`);
two independent runs byte-identical.

Results:

- Adapter + bridge + replay + policy + price-atlas suites on the ledger
  worktree (with `CARAUTOPSY_ENGINE_ROOT` set to the pinned tree):
  **201 passed, 1 skipped, 1 failed**. The failure is pre-existing at the
  base SHA and unrelated (verified on a clean `93f02831` checkout):
  `test_price_atlas.py::test_dry_run_and_no_db_are_read_only_for_inventory_csv_and_sqlite`
  rewrites its copied inventory with LF endings on Windows
  (`c5cc11cc…` → `e4755144…`). The skip is pre-existing (original PDF
  unavailable for `byd-seal-at-2026-09-30`). No test was weakened.
- `tests/test_country_adapters.py`, `test_tco_known_answer.py`,
  `test_tco_precision.py`: 55 passed.
- `tests/test_roadworthy_readiness.py::test_adapter_accepts_renault_5_record`
  also fails identically on the clean base checkout (pre-existing;
  expects `owner_decision_fields == []` for offers country/currency).
- Pinned engine tree (`b42d8d9`, unmodified): `test_tco_engine.py` +
  `test_calibration.py`: **44 passed**.

## Determinism and hashes

The bridge was run twice into separate empty directories; all five
generated artifacts and `SHA256SUMS` are byte-identical between runs.
The DACH-009 baseline input hash in `summary.json` is now LF-normalised
(it equals the committed blob hash `b7ab36e8…` on LF and CRLF checkouts).

```text
9757989cf3b421f977f34fb0b44df4dc7b859fde785b024fbb0caf6ab6661d65  adapter_results.jsonl
558c3cd6d1612cd128cc82aecdfab0f215dc62f0dc8536f773a545c0179752d9  field_rejection_census.json
e0a85894909a738da5653d79fced021f9753549affe0fb2272c6ed6ea55082f5  financial_comparison.jsonl
810880f701f5d1deee8a5d9f2ccaddbd25af8561820dbbf3dd331a7d37e5f45b  remaining_evidence_gaps.jsonl
524d27f7516adc1531f2a30099759ab2af35f8bacf36b2a1a750a908ec186c95  summary.json
```

Protected data (inventory, catalog, databases, country packs, engine,
DACH-009/DACH-010 baseline artifacts) is unchanged; the diff is limited to
`scripts/tco_adapter.py`, `scripts/rosetta_engine_bridge.py`, tests, and
the new `dach010_r1/` artifacts.

## Remaining blockers (outside this mission)

Measured real-world consumption for 136 configs; DE continuous power for
22 configs (needed only for AT/strict reuse); per-field source evidence
for optional `provenance.confidence` metadata; AT acquisition prices for
10 foreign-reference rows; DE ownership implementation (explicitly out of
scope); draft country packs (publication remains disabled).
