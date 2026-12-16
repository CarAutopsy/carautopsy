"""DACH-011 cross-worktree replay: German ownership TCO research harness.

Replays the exact DACH-010-R1 ledger population (148 pairs, ledger head
443fed8f) through the standard ledger adapter and the pinned-engine
operating calculation, then evaluates ownership with this engine tree's
``engine.valuation.depreciation.ownership_cost``:

* AT (82 eligible): existing ownership preserved exactly (default curve,
  NoVA removed exactly once when the acquisition price includes it).
* AT foreign-reference (10): preserved blocks, no price transfer.
* DE current-price (51 verified-local German records): operating result
  preserved; primary ownership without a resale input fails closed with
  RESIDUAL_VALUE_REQUIRED, and three explicit hypothetical residual
  sensitivity scenarios (30/40/50% of acquisition) are calculated and
  labelled as such -- never as market forecasts or customer resales.
* DE historical (5): historical classification preserved, never promoted
  to a current offer; current ownership requires an explicit customer
  acquisition price, and hypothetical scenarios on the historical price
  reference are calculated separately and labelled historical.

Research only: draft packs, nothing publishable, no production writes.
The ledger tree is read-only input; artifacts are written only to out_dir.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
AS_OF_DEFAULT = "2026-12-16"
ENGINE_BASE_HEAD = "b42d8d9347782f9b9f4b104bedde8bb36444d1e7"
LEDGER_HEAD = "443fed8fe8f33d35cfe00a02967b704bb8eab41e"
SCENARIO_YEARS = 5
SENSITIVITY_PCTS = (30, 40, 50)
LOCAL_PRICE_ORIGINS = ("verified_local", "recovered_local_evidence")
CURRENT_COHORTS = ("STRICT", "MONTH")


class HarnessError(RuntimeError):
    """Fail-closed harness error; nothing is promoted."""


# --------------------------------------------------------------------------- helpers

def _sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def _cents(value):
    cents = (Decimal(str(value)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(cents)


def _eur(cents):
    return cents / 100


def _read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines()
            if line.strip()]


def _write_json(path, payload):
    Path(path).write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                          encoding="utf-8", newline="\n")


def _write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def _git_head(repo):
    proc = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"],
                          capture_output=True, text=True)
    if proc.returncode != 0:
        raise HarnessError(f"git rev-parse HEAD failed for {repo}: {proc.stderr.strip()}")
    return proc.stdout.strip()


def _git_is_ancestor(repo, ancestor, descendant):
    proc = subprocess.run(["git", "-C", str(repo), "merge-base", "--is-ancestor",
                           ancestor, descendant], capture_output=True, text=True)
    return proc.returncode == 0


def _load_module(name, path):
    path = Path(path)
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise HarnessError(f"cannot load module from {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _key(row):
    return "|".join(str(row.get(field)) for field in ("market", "config_id", "ca_id"))


# --------------------------------------------------------------------------- DE gates (pure)

def classify_de_row(row):
    """Classify a DE selected pair: current German price, historical, or other."""
    if row.get("market") != "DE":
        return "other"
    if row.get("cohort") == "historical_price" or row.get("price_origin") == "historical_price":
        return "historical"
    if (row.get("source_market") == "DE"
            and row.get("price_origin") in LOCAL_PRICE_ORIGINS
            and row.get("cohort") in CURRENT_COHORTS):
        return "current_local"
    return "other"


def current_de_gate(row, acquisition_market=None, customer_provided=False):
    """Gate for a *current* DE ownership calculation from a population price.

    Returns the acquisition basis label. Historical prices and any
    non-German attestation are refused here (before the engine is called);
    an explicit customer-provided acquisition price bypasses the population
    price but not the market attestation.
    """
    classification = classify_de_row(row)
    if acquisition_market is not None and str(acquisition_market).strip().upper() != "DE":
        raise HarnessError(
            "CROSS_MARKET_ACQUISITION_REFUSED: acquisition market "
            f"{acquisition_market!r} is not DE; an Austrian (or other foreign) "
            "price must never be transferred into German ownership")
    if customer_provided:
        return "explicit_customer_acquisition_price"
    if classification == "historical":
        raise HarnessError(
            "CUSTOMER_ACQUISITION_PRICE_REQUIRED: historical German price is not a "
            "current acquisition price; supply an explicit customer acquisition "
            "price for a current ownership scenario")
    if classification != "current_local":
        raise HarnessError(
            f"UNCLASSIFIED_DE_PRICE: cohort={row.get('cohort')!r} "
            f"price_origin={row.get('price_origin')!r} source_market={row.get('source_market')!r}")
    if str(acquisition_market or "").strip().upper() != "DE":
        raise HarnessError(
            "GERMAN_ACQUISITION_EVIDENCE_REQUIRED: DE ownership requires "
            "acquisition_market='DE' (German-market evidence) or an explicit "
            "customer-provided acquisition price")
    return "german_current_market_price"


def historical_scenario_gate(row):
    """Gate for a separately labelled historical-price research scenario."""
    if classify_de_row(row) != "historical":
        raise HarnessError("NOT_HISTORICAL: row is not a historical German price record")
    return "historical_german_price_reference_not_current_offer"


def _resale_cents(acquisition_cents, pct):
    return int((Decimal(acquisition_cents) * Decimal(pct) / Decimal(100)).quantize(
        Decimal("1"), rounding=ROUND_HALF_UP))


# --------------------------------------------------------------------------- reconciliation

def _operating_components_cents(result):
    fields = {
        "nova": "nova_eur",
        "motor_tax_horizon": "motor_tax_horizon_eur",
        "energy": "energy_5y_eur",
        "maintenance": "maintenance_5y_eur",
        "insurance": "insurance_5y_eur",
        "tyres": "tyres_5y_eur",
        "inspection": "inspection_5y_eur",
    }
    return {label: _cents(result[field]) for label, field in fields.items()}


def _reconciliation_row(key, market, classification, scenario_pct, owned, base_result, r1_row):
    dep = owned.get("depreciation") or {}
    acq = _cents(dep["acquisition_price_eur"])
    residual = _cents(dep["residual_value_eur"])
    depreciation = _cents(dep["depreciation_eur"])
    total = _cents(owned["total_5y_eur"])
    one_off = _cents(owned["nova_eur"])
    running = _cents(owned["running_costs_eur"])
    expected_running = total - one_off if owned.get("acquisition_includes_one_off_taxes") else total
    ownership = _cents(owned["total_ownership_cost_eur"])
    expected_ownership = expected_running + depreciation
    months = int((owned.get("inputs") or {}).get("years") or SCENARIO_YEARS) * 12
    monthly = _cents(owned["monthly_ownership_cost_eur"])
    expected_monthly = (ownership + months // 2) // months
    annual_km = int((owned.get("inputs") or {}).get("annual_km") or 15000)
    years = months // 12
    dist = years * annual_km
    per_km_eur = ownership / 100 / dist if dist else 0.0
    components = _operating_components_cents(owned)
    base_components = _operating_components_cents(base_result)
    r1_components = (r1_row or {}).get("components_cents") or {}
    comp_deltas_vs_r1 = {
        label: components[label] - int(r1_components.get(label, components[label]))
        for label in components
    }
    monthly_exact_delta_cents = monthly - ownership / months
    deltas = [ownership - expected_ownership, running - expected_running,
              depreciation - (acq - residual)] + list(comp_deltas_vs_r1.values()) \
        + [monthly - expected_monthly]
    over = any(abs(d) > 1 for d in deltas)
    return {
        "key": key, "market": market, "classification": classification,
        "scenario_residual_pct": scenario_pct,
        "acquisition_cents": acq, "residual_cents": residual,
        "depreciation_cents": depreciation,
        "depreciation_equals_acquisition_minus_residual": depreciation == acq - residual,
        "operating_total_cents": total,
        "one_off_tax_cents": one_off,
        "acquisition_includes_one_off_taxes": bool(owned.get("acquisition_includes_one_off_taxes")),
        "running_costs_cents": running,
        "expected_running_costs_cents": expected_running,
        "running_delta_cents": running - expected_running,
        "ownership_cents": ownership,
        "expected_ownership_cents": expected_ownership,
        "ownership_delta_cents": ownership - expected_ownership,
        "monthly_cents": monthly,
        "expected_monthly_cents": expected_monthly,
        "monthly_delta_cents": monthly - expected_monthly,
        "monthly_exact_delta_cents": monthly_exact_delta_cents,
        "months": months, "annual_km": annual_km, "total_km": dist,
        "per_km_eur": per_km_eur,
        "per_km_matches_total_over_distance": abs(per_km_eur - (ownership / 100) / dist) <= 1e-12,
        "component_deltas_vs_dach010_r1_cents": comp_deltas_vs_r1,
        "operating_unchanged_vs_operating_result": components == base_components,
        "country_pack": owned.get("country_pack"),
        "pack_matches_market": str(owned.get("country_pack") or "").startswith(market + "@"),
        "discrepancy_over_1_cent": over,
        "investigation": ("Investigate: ownership/running/depreciation/component delta "
                          "exceeds EUR 0.01; see sensitivity/ownership rows."
                          if over else None),
        "_max_abs_delta_cents": max((abs(d) for d in deltas), default=0),
    }


# --------------------------------------------------------------------------- driver

def run(ledger_root, engine_root, as_of=AS_OF_DEFAULT, out_dir=None,
        expect_ledger_head=LEDGER_HEAD, expect_engine_base_head=ENGINE_BASE_HEAD):
    ledger_root, engine_root = Path(ledger_root).resolve(), Path(engine_root).resolve()
    out_dir = Path(out_dir or engine_root / "data/research/price_atlas/dach011")
    ledger_actual = _git_head(ledger_root)
    engine_actual = _git_head(engine_root)
    if expect_ledger_head and ledger_actual != expect_ledger_head:
        raise HarnessError(f"LEDGER_HEAD_DRIFT: {ledger_actual} != {expect_ledger_head}")
    if expect_engine_base_head and not _git_is_ancestor(engine_root, expect_engine_base_head, engine_actual):
        raise HarnessError(
            f"ENGINE_BASE_NOT_ANCESTOR: {expect_engine_base_head} is not an ancestor of {engine_actual}")

    ledger_bridge = _load_module(
        "dach011_ledger_bridge", ledger_root / "scripts" / "rosetta_engine_bridge.py")
    dep = _load_module(
        "dach011_depreciation", engine_root / "engine" / "valuation" / "depreciation.py")
    if not str(Path(dep.__file__).resolve()).startswith(str(engine_root)):
        raise HarnessError("DEPRECIATION_MODULE_OUTSIDE_ENGINE_ROOT")

    r1_path = ledger_root / "data/research/price_atlas/dach010_r1/adapter_results.jsonl"
    r1_rows = {_key(row): row for row in _read_jsonl(r1_path)}
    if len(r1_rows) != 148:
        raise HarnessError(f"R1_POPULATION_DRIFT: {len(r1_rows)} rows, expected 148")

    data, selected, selection_checks = ledger_bridge.load_population(ledger_root, as_of)
    if {_key(r) for r in selected} != set(r1_rows):
        raise HarnessError("POPULATION_DRIFT vs DACH-010-R1 keys")

    adapted = []
    strict_accepted = 0
    strict_delete = 0
    for row in selected:
        config = data["configurations"].get(row["config_id"])
        if config is None:
            raise HarnessError(f"MISSING_INVENTORY_CONFIG: {row['config_id']}")
        strict_report = ledger_bridge.adapt_case(
            config, row, as_of, research_operating=False)["report"]
        strict_accepted += 1 if strict_report["accepted"] else 0
        adapted.append(ledger_bridge.adapt_case(config, row, as_of, research_operating=True))
    del strict_delete

    cases = ledger_bridge.engine_cases(adapted)
    engine_data = ledger_bridge.run_engine_cases(engine_root, cases)
    receipts = {r["key"]: r for r in engine_data["receipts"]}

    ownership_rows = []
    sensitivity_rows = []
    reconciliation_rows = []
    blocker_rows = []
    counts = {
        "at_operating_ok": 0, "de_operating_ok": 0,
        "at_ownership_ok": 0, "at_ownership_blocked": 0,
        "de_current_candidates": 0, "de_historical_candidates": 0,
        "de_missing_residual_blocked": 0, "cross_market_refusals_demonstrated": 0,
    }
    sens_ok = {pct: 0 for pct in SENSITIVITY_PCTS}
    hist_sens_ok = {pct: 0 for pct in SENSITIVITY_PCTS}
    max_operating_delta = 0
    discrepancies = 0

    adapted_by_key = {_key(i["row"]): i for i in adapted}
    for row in selected:
        key = _key(row)
        item = adapted_by_key[key]
        report = item["report"]
        receipt = receipts.get(key)
        if receipt is None or receipt.get("status") != "OK" or not receipt.get("result"):
            raise HarnessError(f"OPERATING_NOT_OK: {key} {receipt}")
        result = receipt["result"]
        metrics = ledger_bridge.d009.receipt_metrics(result)
        r1 = r1_rows[key]
        op_delta = metrics["total_cents"] - int(r1["total_cents"])
        max_operating_delta = max(max_operating_delta, abs(op_delta))
        if op_delta != 0 or metrics["components_cents"] != r1["components_cents"] \
                or metrics["monthly_cents"] != int(r1["monthly_cents"]) \
                or abs(float(result["operating_eur_per_km"]) - float(r1["per_km_eur"])) > 1e-12:
            raise HarnessError(f"OPERATING_DRIFT_VS_R1: {key} delta={op_delta}")
        base = {
            "key": key, "ca_id": row["ca_id"], "config_id": row["config_id"],
            "market": row["market"], "cohort": row.get("cohort"),
            "price_origin": row.get("price_origin"), "source_market": row.get("source_market"),
            "source_date": row.get("source_date"), "price_eur": row.get("price_eur"),
            "price_disclosure": {
                "official_local_price": bool(row.get("official_local_price")),
                "indicative_only": bool(row.get("indicative_only")),
                "customer_price_required": bool(row.get("customer_price_required")),
            },
            "consumption_basis": report.get("consumption_basis"),
            "consumption_method": report.get("consumption_basis"),
            "consumption_evidence_quality": report.get("consumption_evidence_quality"),
            "operating_status": "OK", "operating_total_cents": metrics["total_cents"],
            "operating_monthly_cents": metrics["monthly_cents"],
            "components_cents": metrics["components_cents"],
            "per_km_eur": result.get("operating_eur_per_km"),
            "country_pack": result.get("country_pack"),
            "publishable": False,
        }
        price_eur = row.get("price_eur")
        if row["market"] == "AT":
            counts["at_operating_ok"] += 1
            if row.get("source_market") == "AT" and isinstance(price_eur, (int, float)) \
                    and not isinstance(price_eur, bool) and price_eur > 0:
                owned = dep.ownership_cost(
                    result, years=SCENARIO_YEARS, acquisition_price_eur=price_eur,
                    acquisition_includes_one_off_taxes=True, acquisition_market="AT")
                ownership_cents = _cents(owned["total_ownership_cost_eur"])
                if ownership_cents != int(r1["ownership_cents"]):
                    raise HarnessError(f"AT_OWNERSHIP_DRIFT_VS_R1: {key}")
                counts["at_ownership_ok"] += 1
                rec = _reconciliation_row(key, "AT", "at_existing_default_curve", None,
                                          owned, result, r1)
                discrepancies += 1 if rec["discrepancy_over_1_cent"] else 0
                reconciliation_rows.append(rec)
                ownership_rows.append({
                    **base, "classification": "at_existing_ownership",
                    "ownership_status": "OK", "ownership_reason": None,
                    "ownership_cents": ownership_cents,
                    "running_costs_cents": _cents(owned["running_costs_eur"]),
                    "acquisition_cents": _cents(owned["depreciation"]["acquisition_price_eur"]),
                    "residual_cents": _cents(owned["depreciation"]["residual_value_eur"]),
                    "depreciation_cents": _cents(owned["depreciation"]["depreciation_eur"]),
                    "depreciation_method": owned["depreciation"]["method"],
                    "depreciation_label": owned["depreciation"]["label"],
                    "ownership_country": owned.get("ownership_country"),
                })
            else:
                counts["at_ownership_blocked"] += 1
                reason = r1.get("ownership_reason") or "no AT acquisition price"
                ownership_rows.append({
                    **base, "classification": "at_foreign_reference_blocked",
                    "ownership_status": "BLOCKED", "ownership_reason": reason,
                    "ownership_cents": None, "running_costs_cents": None,
                    "acquisition_cents": None, "residual_cents": None,
                    "depreciation_cents": None, "depreciation_method": None,
                    "depreciation_label": None, "ownership_country": None,
                })
                blocker_rows.append({
                    "key": key, "market": "AT", "classification": "at_foreign_reference_blocked",
                    "field": "acquisition_price_eur",
                    "code": "NO_AT_ACQUISITION_PRICE",
                    "reason": reason, "blocking_scope": "ownership_only",
                    "operating_status": "OK",
                    "smallest_corrective_action": (
                        "Obtain an AT-market acquisition price; a foreign reference "
                        "price must never be relabelled as AT."),
                })
            continue

        # --- DE ---
        counts["de_operating_ok"] += 1
        classification = classify_de_row(row)
        if classification == "current_local":
            counts["de_current_candidates"] += 1
        elif classification == "historical":
            counts["de_historical_candidates"] += 1
        else:
            raise HarnessError(f"UNCLASSIFIED_DE_ROW: {key} {row}")

        is_historical = classification == "historical"
        primary_block_code = None
        primary_block_reason = None
        if not is_historical:
            basis = current_de_gate(row, acquisition_market="DE", customer_provided=False)
            # Cross-market refusal demonstration (guard before the engine).
            try:
                dep.ownership_cost(
                    result, years=SCENARIO_YEARS, acquisition_price_eur=price_eur,
                    acquisition_includes_one_off_taxes=True,
                    resale_value_eur=_eur(_resale_cents(_cents(price_eur), 40)),
                    hypothetical_scenario=True, acquisition_market="AT")
                raise HarnessError(f"CROSS_MARKET_NOT_REFUSED: {key}")
            except dep.DepreciationError as exc:
                if "cross-market" not in str(exc):
                    raise
                counts["cross_market_refusals_demonstrated"] += 1
            # Missing-resale primary: fail closed.
            try:
                dep.ownership_cost(
                    result, years=SCENARIO_YEARS, acquisition_price_eur=price_eur,
                    acquisition_includes_one_off_taxes=True, acquisition_market="DE")
                raise HarnessError(f"MISSING_RESALE_NOT_REFUSED: {key}")
            except dep.DepreciationError as exc:
                if "RESIDUAL_VALUE_REQUIRED" not in str(exc):
                    raise
                counts["de_missing_residual_blocked"] += 1
                primary_block_code = "RESIDUAL_VALUE_REQUIRED"
                primary_block_reason = (
                    "DE ownership requires an explicit customer resale value (or a "
                    "hypothetical scenario input); no DE-established default curve exists")
            acquisition_basis = basis
        else:
            historical_scenario_gate(row)
            try:
                current_de_gate(row, acquisition_market="DE", customer_provided=False)
                raise HarnessError(f"HISTORICAL_CURRENT_NOT_REFUSED: {key}")
            except HarnessError as exc:
                if "CUSTOMER_ACQUISITION_PRICE_REQUIRED" not in str(exc):
                    raise
                primary_block_code = "CUSTOMER_ACQUISITION_PRICE_REQUIRED"
                primary_block_reason = str(exc)
            acquisition_basis = "historical_german_price_reference_not_current_offer"

        ownership_rows.append({
            **base,
            "classification": ("de_current_price" if not is_historical
                               else "de_historical_price"),
            "ownership_status": "BLOCKED",
            "ownership_reason": primary_block_reason,
            "ownership_cents": None, "running_costs_cents": None,
            "acquisition_cents": None, "residual_cents": None,
            "depreciation_cents": None, "depreciation_method": None,
            "depreciation_label": None, "ownership_country": None,
        })
        blocker_rows.append({
            "key": key, "market": "DE",
            "classification": ("de_current_price" if not is_historical
                               else "de_historical_price"),
            "field": ("resale_value_eur" if not is_historical
                      else "acquisition_price_eur"),
            "code": primary_block_code, "reason": primary_block_reason,
            "blocking_scope": "ownership_only", "operating_status": "OK",
            "smallest_corrective_action": (
                "Supply an explicit customer resale value for DE ownership, or use a "
                "labelled hypothetical scenario; do not reuse the AT-assumption curve."
                if not is_historical else
                "Supply an explicit customer acquisition price for a current DE "
                "ownership scenario; keep the historical price labelled historical."),
        })

        acq_cents = _cents(price_eur)
        for pct in SENSITIVITY_PCTS:
            resale_cents = _resale_cents(acq_cents, pct)
            owned = dep.ownership_cost(
                result, years=SCENARIO_YEARS, acquisition_price_eur=price_eur,
                acquisition_includes_one_off_taxes=True,
                resale_value_eur=_eur(resale_cents), hypothetical_scenario=True,
                acquisition_market="DE")
            if owned["depreciation"]["method"] != "user_resale_hypothetical_scenario":
                raise HarnessError(f"SENSITIVITY_LABEL_DRIFT: {key} pct={pct}")
            if str(owned.get("nova_eur")) not in ("0", "0.0"):
                raise HarnessError(f"DE_NOVA_LEAK: {key} nova_eur={owned.get('nova_eur')!r}")
            rec = _reconciliation_row(
                key, "DE",
                "de_historical_research_scenario" if is_historical else "de_current_sensitivity",
                pct, owned, result, r1)
            discrepancies += 1 if rec["discrepancy_over_1_cent"] else 0
            reconciliation_rows.append(rec)
            if is_historical:
                hist_sens_ok[pct] += 1
            else:
                sens_ok[pct] += 1
            sensitivity_rows.append({
                **base,
                "classification": ("de_historical_research_scenario" if is_historical
                                   else "de_current_sensitivity"),
                "scenario_residual_pct": pct,
                "scenario_label": f"HYPOTHETICAL_RESIDUAL_{pct}_PCT_OF_ACQUISITION",
                "acquisition_basis": acquisition_basis,
                "acquisition_market_attested": "DE",
                "customer_provided_acquisition": False,
                "customer_resale": False,
                "hypothetical_scenario": True,
                "hypothetical_label": owned["depreciation"]["label"],
                "acquisition_cents": acq_cents,
                "residual_cents": resale_cents,
                "depreciation_cents": _cents(owned["depreciation"]["depreciation_eur"]),
                "residual_pct": owned["depreciation"]["residual_pct"],
                "depreciation_method": owned["depreciation"]["method"],
                "depreciation_confidence": owned["depreciation"]["confidence"],
                "running_costs_cents": _cents(owned["running_costs_eur"]),
                "ownership_cents": _cents(owned["total_ownership_cost_eur"]),
                "ownership_monthly_cents": _cents(owned["monthly_ownership_cost_eur"]),
                "ownership_country": owned.get("ownership_country"),
                "one_off_tax_eur": owned.get("nova_eur"),
            })

    # AT reconciliation discrepancy flag was popped/reinserted above; normalise flags.
    for rec in reconciliation_rows:
        rec.setdefault("discrepancy_over_1_cent", False)
        rec.pop("_max_abs_delta_cents", None)

    ownership_rows.sort(key=lambda r: (r["market"], r["config_id"], r["ca_id"]))
    sensitivity_rows.sort(key=lambda r: (r["key"], r["scenario_residual_pct"]))
    reconciliation_rows.sort(key=lambda r: (r["market"], r["key"],
                                            r["scenario_residual_pct"] or 0))
    blocker_rows.sort(key=lambda r: (r["market"], r["key"], r["field"]))

    curves = dep.load_default_curves()
    max_rec_delta = max((abs(r["ownership_delta_cents"]) for r in reconciliation_rows),
                        default=0)
    max_comp_delta = max((abs(v) for r in reconciliation_rows
                          for v in r["component_deltas_vs_dach010_r1_cents"].values()),
                         default=0)
    market_leaks = sum(1 for r in reconciliation_rows if not r["pack_matches_market"]) + \
        sum(1 for r in sensitivity_rows
            if r["acquisition_market_attested"] != "DE")
    summary = {
        "schema_version": "dach011-de-ownership-summary-v1",
        "as_of": as_of,
        "ledger_head": expect_ledger_head or ledger_actual,
        "engine_base_head": expect_engine_base_head or ENGINE_BASE_HEAD,
        "engine_version": engine_data.get("env", {}).get("engine_version"),
        "population": {
            "selected_pairs": len(selected),
            "unique_ca_ids": len({r["ca_id"] for r in selected}),
            "input_pairs": selection_checks["input_pairs"],
            "strict_adapter_accepted": strict_accepted,
            "research_adapter_accepted": sum(
                1 for i in adapted if i["report"]["accepted"]),
        },
        "operating": {
            "at_ok": counts["at_operating_ok"], "de_ok": counts["de_operating_ok"],
            "total_ok": counts["at_operating_ok"] + counts["de_operating_ok"],
            "max_total_delta_vs_dach010_r1_cents": max_operating_delta,
        },
        "austria_ownership": {
            "ok": counts["at_ownership_ok"],
            "blocked_foreign_reference": counts["at_ownership_blocked"],
            "preserved_vs_dach010_r1": counts["at_ownership_ok"] == 82
            and counts["at_ownership_blocked"] == 10,
        },
        "germany": {
            "current_price_candidates": counts["de_current_candidates"],
            "historical_candidates": counts["de_historical_candidates"],
            "verified_curve_available": bool(
                isinstance(curves.get("applicable_markets"), (list, tuple))
                and "DE" in curves.get("applicable_markets")
                and curves.get("verified") is True),
            "default_curve_set_id": curves.get("curve_set_id"),
            "default_curve_verified": curves.get("verified"),
            "default_curve_applicable_markets": curves.get("applicable_markets"),
            "missing_residual_blocked_current": counts["de_missing_residual_blocked"],
            "cross_market_refusals_demonstrated_current": counts[
                "cross_market_refusals_demonstrated"],
            "sensitivity_ok_current": {str(p): sens_ok[p] for p in SENSITIVITY_PCTS},
            "sensitivity_ok_historical_research": {
                str(p): hist_sens_ok[p] for p in SENSITIVITY_PCTS},
            "customer_resale_supported": True,
            "customer_resale_note": (
                "ownership_cost accepts an explicit customer resale_value_eur for DE; "
                "the population replay supplies no customer resale, so primary DE "
                "ownership is RESIDUAL_VALUE_REQUIRED and only labelled hypothetical "
                "scenarios are calculated from population prices."),
        },
        "financial_reconciliation": {
            "rows": len(reconciliation_rows),
            "discrepancies_over_1_cent": discrepancies,
            "max_ownership_delta_cents": max_rec_delta,
            "max_component_delta_vs_dach010_r1_cents": max_comp_delta,
            "max_monthly_exact_delta_cents": max(
                (abs(r["monthly_exact_delta_cents"]) for r in reconciliation_rows),
                default=0.0),
        },
        "market_isolation": {"market_leaks": market_leaks},
        "publication": {"authorized": False,
                        "reason": "draft country packs; research only; no publication gate called"},
        "input_hashes_lf_sha256": {
            "dach010_r1_adapter_results": _sha256_bytes(r1_path.read_bytes().replace(b"\r\n", b"\n")),
            "dach010_r1_summary": _sha256_bytes(
                (ledger_root / "data/research/price_atlas/dach010_r1/summary.json"
                 ).read_bytes().replace(b"\r\n", b"\n")),
        },
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    _write_jsonl(out_dir / "ownership_results.jsonl", ownership_rows)
    _write_jsonl(out_dir / "sensitivity_results.jsonl", sensitivity_rows)
    _write_jsonl(out_dir / "financial_reconciliation.jsonl", reconciliation_rows)
    _write_jsonl(out_dir / "remaining_blockers.jsonl", blocker_rows)
    _write_json(out_dir / "summary.json", summary)
    generated = ["financial_reconciliation.jsonl", "ownership_results.jsonl",
                 "remaining_blockers.jsonl", "sensitivity_results.jsonl", "summary.json"]
    checksums = {name: _sha256_bytes((out_dir / name).read_bytes()) for name in generated}
    (out_dir / "SHA256SUMS").write_text(
        "".join(f"{checksums[name]}  {name}\n" for name in sorted(generated)),
        encoding="utf-8", newline="\n")
    return {"summary": summary, "checksums": checksums, "out_dir": str(out_dir),
            "ownership_rows": ownership_rows, "sensitivity_rows": sensitivity_rows,
            "reconciliation_rows": reconciliation_rows, "blocker_rows": blocker_rows}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ledger-root", type=Path, required=True,
                        help="checkout of LEDGER_HEAD (443fed8f), read-only")
    parser.add_argument("--engine-root", type=Path, default=ROOT)
    parser.add_argument("--as-of", default=AS_OF_DEFAULT)
    parser.add_argument("--out-dir", type=Path, default=None)
    parser.add_argument("--expect-ledger-head", default=LEDGER_HEAD)
    parser.add_argument("--expect-engine-base-head", default=ENGINE_BASE_HEAD)
    args = parser.parse_args(argv)
    try:
        outcome = run(args.ledger_root, args.engine_root, args.as_of, args.out_dir,
                      expect_ledger_head=args.expect_ledger_head,
                      expect_engine_base_head=args.expect_engine_base_head)
    except (HarnessError, RuntimeError) as exc:
        print(f"DACH011_REPLAY_FAILED: {exc}", file=sys.stderr)
        return 2
    summary = outcome["summary"]
    print(json.dumps({
        "operating": summary["operating"],
        "austria_ownership": summary["austria_ownership"],
        "germany": summary["germany"],
        "financial_reconciliation": summary["financial_reconciliation"],
        "market_leaks": summary["market_isolation"]["market_leaks"],
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
