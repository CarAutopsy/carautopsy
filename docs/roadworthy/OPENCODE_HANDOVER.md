# OPERATION ROADWORTHY — Chore 7: OpenCode Handover (interface & data contracts)

- Audience: the OpenCode agent lane implementing website display. **This document grants no permission to edit `apps/web` or `apps/api`** — coordinate file ownership per operation rules before any change.
- Source of truth: branch `feat/roadworthy-vehicle-readiness` (head at PR creation; see consolidated receipt for exact SHA), based on PR #305 `feat/launchpad-local-first`.

## 1. Canonical variant IDs ready for display (CONDITIONAL class)

| variant_id | Vehicle | Evidence class | Calculation status |
|---|---|---|---|
| `renault.5.etech.52kwh-150` | Renault 5 E-Tech elektrisch 150 Comfort Range Techno (AT, order code E3 A1 N 6) | CONDITIONAL_SCENARIO_CANDIDATE (approximate: own_weight, real_world consumption, first_registration_date) | **RAN** — trial receipt + bridge `/scenario` + `/report` |

- Catalogue record: `catalog/variants/renault.5.etech.52kwh-150.json` (was a make-only stub; enriched in this PR, `status: proposed`).
- Evidence artifact: `data/research/roadworthy/renault5_e_tech_at_evidence_20261206.json` (per-field provenance, source URLs/dates/SHA-256).
- Engine receipt: `docs/trials/ROADWORTHY_R5_TECHNO150_20261206.{md,json}`; bridge outputs under `docs/roadworthy/engine_runs/`.
- Nine further families are selected and scoped (see `docs/roadworthy/RECONCILIATION_REGISTER.md` §4 as amended): Kia EV3, Tesla Model Y, Tesla Model 3 (D-02 quarantine must be resolved first), VW ID.3, VW ID.4, Škoda Enyaq, Škoda Elroq, Renault Scenic, VW ID.7. Records land in subsequent commits of this PR as they pass the same gates.

## 2. Engine invocation contract (bridge, `apps/api/engine_service.py`)

- Service: `python3 apps/api/engine_service.py --host 127.0.0.1 --port 8001` on `architekt-vm-01` (Python 3.12 venv with pyyaml; stdlib HTTP; read-only over catalogue/packs). The owner's instance on port 8000 remains untouched; ROADWORTHY ran a second instance on **8001**.
- `GET /health` → `{"engine_version": "0.5.0", "country_pack_status": "draft", "status": "ok"}`
- `GET /coverage` → `accepted_count`, `accepted_ids[]` (now 1: renault.5.etech.52kwh-150), `catalog_variant_count: 120`, per-record rejection detail. **Pin displayed readiness badges to this, never to local arithmetic.**
- `GET /vehicles/{variant_id}` → record + adapter verdict (`accepted`, `missing_mandatory_inputs`, `approximate_fields`, `owner_decision_fields`, provenance).
- `POST /scenario` body: `{"variant_id": "...", "country": "AT", "annual_km": 15000, "years": 5, "scenario_registration_date": "2026-12-06"}` → adapter verdict + full `tco` result (per-component `cost_provenance`, `contains_unsourced`, `inspection_due_dates`). 422-style error carries the precise `missing_mandatory_inputs`.
- `POST /report` (same body) → `{report, html, mode, mode_reasons}`; `report` validates against `schemas/report-result.schema.json` (canonical bytes + content hash semantics); `html` is the PRESSROOM render. **Render JSON verbatim; never compute derived figures client-side.**
- `POST /finance` body (explicit scenario inputs; outputs are labeled SYNTHETIC/ILLUSTRATIVE): cash `{type:"cash", cash_price_cents, resale_cents, horizon_months, operating_cents}`; loan adds `down_payment_cents, nominal_rate_bp, term_months`; lease adds `down_payment_cents, monthly_rental_cents, term_months, km_allowance, km_driven, excess_km_charge_per_km_cents, refundable_deposit_cents`. Money is integer cents + EUR.

## 3. Result schema and display rules (binding)

- Report modes are fail-closed: with the AT pack in draft and PR #280 unmerged, the ceiling for real vehicles is **CONDITIONAL_SCENARIO**; VERIFIED_ANALYSIS is structurally unreachable — no UI may promise it.
- Labels present in every engine response: `ILLUSTRATIVE — NOT A BINDING QUOTATION`, `NOT_FOR_PUBLICATION` (finance/scenario), `TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION` (trial receipts). Display them.
- Provenance display: per-field `origin`/`provenance_class`/`evidence_status`; approximate fields (own_weight_kg, real-world consumption, first_registration_date) must render their `limitation` text.
- Money: integer cents → locale formatting only; `rounding_source` semantics per PRESSROOM contract.

## 4. Engine and pack versions

- Engine 0.5.0 (`scripts/tco_engine.py`), AT tax pack `AT@1.2.0-draft` (`country-packs/AT/manifest.yaml`), defaults 1.0.0 (`horizon_years_default: 5`, `annual_km_default: 15000`), contract `tco-contract.json` freshness window 7 d / 5 min.
- Adapter: `scripts/tco_adapter.py` FIELD_MAP 19 entries (with the `offers[0]` list-shape repair from this PR).

## 5. Evidence classifications and remaining limitations

- Classification register: `docs/roadworthy/COST_INPUTS_CLASSIFICATION.md` (Chore 5) — statutory components (NoVA, motor tax, §57a schedule) vs UNSOURCED_DEFAULT pack defaults (maintenance/insurance/tyres/inspection costs, electricity tariff) vs UNKNOWN (public charging, residual value) vs USER_ASSUMPTION (mission €0.25/kWh home tariff — **no supported engine interface yet**; documented sensitivity −1,297.50 € vs pack default over the 5y scenario).
- Reconciliation and selection rationale: `docs/roadworthy/RECONCILIATION_REGISTER.md` (Chores 1–2, Qwen-Max cross-check receipts).
- Known limitations for display: draft pack; approximate masses (KDV §1k open); single-vehicle real-world consumption measurement; non-binding UPE price; no real financing offers (S028).

## 6. Explicitly out of OpenCode's scope in this operation

- `apps/web/*`, `apps/api/*` edits; publication gate; `tco_publication.py`; country pack values; DNS/hosting. The PR is draft; owner merge is the acceptance act.
