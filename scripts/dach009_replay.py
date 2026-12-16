"""DACH-009 replay: execute the 148 ledger cases through the pinned TCO engine.

Research only. The replay reads the $432 ledger artifacts (census, DACH-007
readiness/pricing, inventory), re-derives the eligible market pairs with the
existing owner-policy fields, diffs them against the independent candidates
package, and runs every case through the $420 TCO engine in a separate
interpreter process rooted at the pinned engine tree.

The script never writes to the inventory, ROSETTA, the country packs or the
engine. Outputs are sanitized research artifacts under
``data/research/price_atlas/dach009``.
"""
from __future__ import annotations

import argparse
import copy
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_AS_OF = "2026-12-16"

MARKETS = ("AT", "DE")
COHORTS = ("STRICT", "MONTH", "bdp_foreign_reference", "historical_price")
COMPONENT_FIELDS = (
    ("nova", "nova_eur"),
    ("motor_tax_horizon", "motor_tax_horizon_eur"),
    ("energy", "energy_5y_eur"),
    ("maintenance", "maintenance_5y_eur"),
    ("insurance", "insurance_5y_eur"),
    ("tyres", "tyres_5y_eur"),
    ("inspection", "inspection_5y_eur"),
)
SCENARIO = {
    "years": 5,
    "annual_km": 15000,
    "electricity_tariff_eur_kwh": 0.30,
    "ownership_start": DEFAULT_AS_OF,
}
#: Market-specific technical requirement (same logic as rosetta_policy.py).
MARKET_REQUIRED = {
    "AT": (
        "performance.electric_motor_continuous_power_w",
        "dimensions.own_weight_kg",
        "dimensions.max_permissible_mass_kg",
        "energy",
    ),
    "DE": (
        "dimensions.max_permissible_mass_kg",
        "energy",
    ),
}
#: Inventory -> engine mapping. (engine path, inventory path, conversion, note).
#: Every conversion is a documented unit conversion; nothing is substituted.
FIELD_MAP = (
    ("dimensions.max_permissible_mass_kg", "specs.gross_vehicle_weight_kg",
     "kg_to_kg", "permissible gross mass; never curb weight"),
    ("dimensions.own_weight_kg", "specs.at_own_weight_kg",
     "kg_to_kg", "AT running-order own weight"),
    ("performance.electric_motor_continuous_power_w", "specs.electric_continuous_power_kw",
     "kw_to_w", "continuous power; peak power is never substituted"),
    ("energy.consumption_wh_km.real_world", "specs.measured_consumption_kwh_100km",
     "kwh_100km_to_wh_km", "measured consumption only"),
    ("energy.consumption_wh_km.wltp_combined", "specs.wltp_consumption_kwh_100km",
     "kwh_100km_to_wh_km", "WLTP combined, labelled as WLTP"),
    ("emissions.co2_wltp_gpkm", "specs.wltp_co2_g_km",
     "nonnegative", "optional; the BEV engine path does not read it"),
)
POWERTRAIN_MAP = {"BEV": "bev"}
ENERGY_PATHS = ("energy.consumption_wh_km.real_world", "energy.consumption_wh_km.wltp_combined")


class ReplayError(RuntimeError):
    """Fail-closed replay error; nothing is promoted."""


# --------------------------------------------------------------------------- helpers

def _get(mapping, dotted):
    current = mapping
    for part in dotted.split("."):
        if isinstance(current, dict):
            current = current.get(part)
        elif isinstance(current, list) and part.isdigit() and int(part) < len(current):
            current = current[int(part)]
        else:
            return None
    return current


def _set(target, dotted, value):
    parts = dotted.split(".")
    current = target
    for index, part in enumerate(parts):
        last = index == len(parts) - 1
        if last:
            current[part] = value
            return
        nxt = parts[index + 1]
        default = [] if nxt.isdigit() else {}
        if not isinstance(current.get(part), type(default)):
            current[part] = default
        current = current[part]


def _sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path):
    return _sha256_bytes(Path(path).read_bytes())


def _lf_bytes(data):
    return data.replace(b"\r\n", b"\n")


def _canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _cents(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ReplayError(f"not a finite money value: {value!r}")
    return int((Decimal(str(value)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _is_money(value):
    return (not isinstance(value, bool) and isinstance(value, (int, float))
            and math.isfinite(value))


def _read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _read_jsonl(path):
    rows = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def _write_json(path, payload):
    Path(path).write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                          encoding="utf-8", newline="\n")


def _write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def _git(repo, *args):
    proc = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=False)
    if proc.returncode != 0:
        raise ReplayError(f"git {' '.join(args)} failed: {proc.stderr.decode(errors='replace').strip()}")
    return proc.stdout


def _git_head(repo):
    return _git(repo, "rev-parse", "HEAD").decode().strip()


def key_of(row):
    return "|".join(str(row.get(field)) for field in ("market", "config_id", "ca_id"))


def validate_source_date(value):
    """Return (valid, precision) for a price source date (DAY, MONTH or UNKNOWN)."""
    text = str(value or "").strip()
    if not text:
        return False, "UNKNOWN"
    try:
        if len(text) == 10 and text[4] == "-" and text[7] == "-":
            date.fromisoformat(text)
            return True, "DAY"
        if len(text) == 7 and text[4] == "-":
            year, month = int(text[:4]), int(text[5:7])
            if 1 <= month <= 12 and year >= 1:
                return True, "MONTH"
    except (ValueError, TypeError):
        return False, "UNKNOWN"
    return False, "UNKNOWN"


# --------------------------------------------------------------------------- ledger input

def input_hashes(ledger_root, candidates_path=None):
    ledger_root = Path(ledger_root)
    inventory = ledger_root / "data" / "inventory" / "consolidated_vehicle_inventory.json"
    raw = inventory.read_bytes()
    hashes = {
        "inventory_raw_sha256": _sha256_bytes(raw),
        "inventory_lf_sha256": _sha256_bytes(_lf_bytes(raw)),
        "inventory_raw_bytes": len(raw),
        "rosetta9_sha256": _sha256_file(ledger_root / "ROSETTA-9.json"),
        "b001_census_sha256": _sha256_file(ledger_root / "data/research/price_atlas/b001_census.json"),
        "dach_readiness_sha256": _sha256_file(ledger_root / "data/research/price_atlas/dach_readiness.json"),
        "configuration_readiness_sha256": _sha256_file(
            ledger_root / "data/research/price_atlas/dach007/configuration_readiness.jsonl"),
        "pricing_resolution_sha256": _sha256_file(
            ledger_root / "data/research/price_atlas/dach007/pricing_resolution.jsonl"),
    }
    if candidates_path is not None:
        hashes["candidates_sha256"] = _sha256_file(candidates_path)
    return hashes


def verify_inventory_fingerprint(ledger_root, hashes):
    """Canonical fingerprint check: LF-normalized inventory vs ROSETTA-9 declaration."""
    rosetta = _read_json(Path(ledger_root) / "ROSETTA-9.json")
    declared = str(rosetta.get("inventory_sha256") or "")
    actual = hashes["inventory_lf_sha256"]
    if not declared:
        raise ReplayError("ROSETTA-9.json does not declare an inventory_sha256")
    if declared != actual:
        raise ReplayError(
            "INVENTORY_FINGERPRINT_MISMATCH: declared=%s lf_actual=%s raw=%s"
            % (declared, actual, hashes["inventory_raw_sha256"]))
    return {"declared_sha256": declared, "lf_sha256": actual,
            "raw_sha256": hashes["inventory_raw_sha256"], "match": True}


def verify_git_blob_matches_worktree(ledger_root, relative_path):
    """Compare the committed Git blob with the working copy (CRLF-normalized)."""
    ledger_root = Path(ledger_root)
    blob = _git(ledger_root, "cat-file", "blob", f"HEAD:{relative_path}")
    work = (ledger_root / relative_path).read_bytes()
    blob_sha = _sha256_bytes(blob)
    work_sha = _sha256_bytes(_lf_bytes(work))
    if blob_sha != work_sha:
        raise ReplayError(
            f"DATA_DRIFT: {relative_path} git blob {blob_sha} != working copy {work_sha}")
    return {"path": relative_path, "git_blob_sha256": blob_sha,
            "working_copy_lf_sha256": work_sha,
            "working_copy_raw_sha256": _sha256_bytes(work), "match": True}


def _index_unique(rows, label):
    index = {}
    for row in rows:
        key = (str(row.get("config_id")), str(row.get("market")))
        if key in index:
            raise ReplayError(f"DUPLICATE_KEY in {label}: {key}")
        index[key] = row
    return index


def load_ledger(ledger_root):
    ledger_root = Path(ledger_root)
    inventory = _read_json(ledger_root / "data/inventory/consolidated_vehicle_inventory.json")
    return {
        "inventory": inventory,
        "configurations": {str(c.get("config_id")): c for c in inventory.get("configurations") or []},
        "census": _read_json(ledger_root / "data/research/price_atlas/b001_census.json"),
        "readiness": _read_jsonl(ledger_root / "data/research/price_atlas/dach007/configuration_readiness.jsonl"),
        "pricing": _read_jsonl(ledger_root / "data/research/price_atlas/dach007/pricing_resolution.jsonl"),
        "rosetta": _read_json(ledger_root / "ROSETTA-9.json"),
        "dach_readiness": _read_json(ledger_root / "data/research/price_atlas/dach_readiness.json"),
    }


def select_pairs(data, as_of):
    """Re-derive the eligible pairs from the existing DACH-007 policy fields."""
    census_pairs = [p for p in data["census"].get("pairs") or []
                    if p.get("section") == "new" and p.get("target_market") in MARKETS]
    seen = {}
    for pair in census_pairs:
        key = (str(pair.get("config_id")), str(pair.get("target_market")))
        if key in seen:
            raise ReplayError(f"DUPLICATE_CENSUS_KEY: {key}")
        seen[key] = pair
    readiness = _index_unique(data["readiness"], "configuration_readiness")
    pricing = _index_unique(data["pricing"], "pricing_resolution")

    excluded = Counter()
    ca_mismatches = []
    selected = []
    for key in sorted(seen):
        pair = seen[key]
        market = key[1]
        ready = readiness.get(key)
        price = pricing.get(key)
        if ready is None or price is None:
            raise ReplayError(f"MISSING_JOIN_KEY: {key}")
        ca_ids = {"census": pair.get("ca_id"), "readiness": ready.get("ca_id"), "pricing": price.get("ca_id")}
        if len(set(ca_ids.values())) != 1:
            ca_mismatches.append({"key": key, **ca_ids})
            excluded["ca_id_mismatch"] += 1
            continue
        ca_id = ca_ids["census"]
        blocks = list(price.get("blocking_reasons") or []) + list(ready.get("blocking_reasons") or [])
        if ready.get("future_hold"):
            excluded["future_dated_hold"] += 1
            continue
        if not ready.get("technical_ready"):
            excluded["not_technically_eligible"] += 1
            continue
        price_eur = price.get("price_eur")
        if not _is_money(price_eur) or price_eur <= 0:
            excluded["no_positive_price"] += 1
            continue
        if any("identity_ambiguous" in str(b) for b in blocks):
            excluded["identity_ambiguous"] += 1
            continue
        if any("price_source_conflict" in str(b) for b in blocks):
            excluded["price_source_conflict"] += 1
            continue
        origin = price.get("price_origin")
        if ready.get("strict_ready"):
            cohort = "STRICT"
        elif ready.get("month_eligible"):
            cohort = "MONTH"
        elif origin == "bdp_foreign_reference" and price.get("indicative_only"):
            cohort = "bdp_foreign_reference"
        elif origin == "historical_price" and price.get("indicative_only"):
            cohort = "historical_price"
        elif origin == "bdp_foreign_reference":
            excluded["undated_bdp_reference"] += 1
            continue
        else:
            excluded["no_eligible_cohort"] += 1
            continue
        if cohort in ("STRICT", "MONTH") and origin not in ("verified_local", "recovered_local_evidence"):
            raise ReplayError(f"STRICT/MONTH pair {key} has non-local origin {origin!r}")
        selected.append({
            "ca_id": ca_id,
            "config_id": key[0],
            "market": market,
            "cohort": cohort,
            "price_origin": origin,
            "price_eur": price_eur,
            "source_market": price.get("source_market"),
            "source_date": price.get("source_date"),
            "evidence_grade": price.get("evidence_grade"),
            "official_local_price": bool(price.get("official_local_price")),
            "indicative_only": bool(price.get("indicative_only")),
            "customer_price_required": bool(price.get("customer_price_required")),
        })
    selected.sort(key=lambda r: (r["market"], r["config_id"], r["ca_id"]))
    return selected, {
        "input_pairs": len(seen),
        "excluded": dict(sorted(excluded.items())),
        "ca_id_mismatches": ca_mismatches,
    }


def diff_candidates(selected, candidates):
    """Diff keys and price provenance against the independent candidates list."""
    expected = {}
    duplicates = []
    for row in candidates:
        key = (row.get("market"), row.get("config_id"))
        if key in expected:
            duplicates.append(list(key))
        expected[key] = row
    actual = {(row["market"], row["config_id"]): row for row in selected}
    missing = sorted(expected.keys() - actual.keys())
    extra = sorted(actual.keys() - expected.keys())
    fields = ("ca_id", "config_id", "market", "cohort", "price_origin", "source_market",
              "source_date", "price_eur")
    mismatches = []
    for key in sorted(expected.keys() & actual.keys()):
        for field in fields:
            want, got = expected[key].get(field), actual[key].get(field)
            if field == "price_eur":
                equal = (want is None and got is None) or (
                    want is not None and got is not None and abs(float(want) - float(got)) <= 1e-9)
            else:
                equal = want == got
            if not equal:
                mismatches.append({"key": list(key), "field": field, "expected": want, "actual": got})
    return {
        "candidates": len(candidates),
        "duplicate_candidate_keys": duplicates,
        "missing_keys": [list(k) for k in missing],
        "extra_keys": [list(k) for k in extra],
        "provenance_mismatches": mismatches,
        "match": not (duplicates or missing or extra or mismatches),
    }


# --------------------------------------------------------------------------- mapping

def observed_registration(config):
    for path in ("registration.first_registration_date", "first_registration_date"):
        value = _get(config, path)
        if value:
            return str(value)
    for observation in config.get("market_observations") or []:
        for field in ("first_registration_date", "registration_date"):
            if observation.get(field):
                return str(observation[field])
    return None


def build_catalogue_record(config):
    """Documented inventory -> catalogue record mapping (no placeholders)."""
    specs = config.get("specs") or {}
    record = {
        "variant_id": config.get("config_id"),
        "identity": {
            "make": config.get("make"),
            "model": config.get("model"),
            "variant_name": config.get("variant"),
            "powertrain": POWERTRAIN_MAP.get(str(config.get("powertrain") or "").upper()),
            "vehicle_class": "M1",
        },
        "dimensions": {},
        "performance": {},
        "emissions": {},
        "energy": {"consumption_wh_km": {}},
        "provenance": {"confidence": config.get("confidence")},
    }
    mapping = []
    rejected = []
    if record["identity"]["powertrain"] is None:
        rejected.append({"field": "identity.powertrain",
                         "value": config.get("powertrain"),
                         "reason": "unsupported powertrain for this replay"})
    mapping.append({"engine_path": "identity.vehicle_class", "source_path": "scope:passenger_car",
                    "value": "M1", "conversion": "identity",
                    "note": "M1 passenger-car assumption; the engine supports M1 only"})
    for engine_path, source_path, conversion, note in FIELD_MAP:
        raw = _get(config, source_path)
        if raw is None:
            continue
        if isinstance(raw, bool) or not isinstance(raw, (int, float)):
            rejected.append({"field": source_path, "value": raw, "reason": "not numeric"})
            continue
        if conversion == "kw_to_w":
            value = float(raw) * 1000.0
        elif conversion == "kwh_100km_to_wh_km":
            value = float(raw) * 10.0
        else:
            value = float(raw)
        if not math.isfinite(value):
            rejected.append({"field": source_path, "value": raw, "reason": "nonfinite"})
            continue
        if conversion == "nonnegative":
            if value < 0:
                rejected.append({"field": source_path, "value": raw, "reason": "negative"})
                continue
        elif value <= 0:
            rejected.append({"field": source_path, "value": raw, "reason": "not positive"})
            continue
        _set(record, engine_path, value)
        mapping.append({
            "engine_path": engine_path,
            "source_path": source_path,
            "value": value,
            "conversion": conversion,
            "note": note,
            "source_provenance": (config.get("spec_provenance") or {}).get(source_path.split(".")[-1]),
        })
    return record, mapping, rejected


def missing_market_inputs(record, market):
    missing = []
    for path in MARKET_REQUIRED[market]:
        if path == "energy":
            if not any(_get(record, candidate) is not None for candidate in ENERGY_PATHS):
                missing.append("energy.consumption_wh_km")
        elif _get(record, path) is None:
            missing.append(path)
    return missing


def price_provenance_flags(row):
    """Classify a row's price provenance: wrong-market leak or disclosed BDP."""
    market = row.get("market")
    source = row.get("source_market")
    if row.get("price_origin") == "bdp_foreign_reference":
        disclosed = (source != market and bool(row.get("indicative_only"))
                     and not bool(row.get("official_local_price")))
        return {"market_leak": not disclosed, "bdp_disclosed": disclosed}
    return {"market_leak": source != market, "bdp_disclosed": False}


def nonfinite_components(result):
    """Labels of missing or nonfinite engine money outputs (never a success)."""
    bad = [label for label, field in COMPONENT_FIELDS if not _is_money(result.get(field))]
    for field in ("total_5y_eur", "monthly_eur", "operating_eur_per_km"):
        if not _is_money(result.get(field)):
            bad.append(field)
    return bad


def ownership_plan(market, source_market, price_eur):
    if market != "AT":
        return {"eligible": False, "acquisition_price_eur": None,
                "reason": "ownership_cost requires an AT/EUR TCO result; this result is %s" % market}
    if source_market != "AT":
        return {"eligible": False, "acquisition_price_eur": None,
                "reason": "no AT acquisition price; the %s reference price must not be relabelled as AT"
                          % source_market}
    if not _is_money(price_eur) or price_eur <= 0:
        return {"eligible": False, "acquisition_price_eur": None,
                "reason": "no positive acquisition price"}
    return {"eligible": True, "acquisition_price_eur": float(price_eur), "reason": None}


def build_engine_case(config, row, as_of):
    record, mapping, rejected = build_catalogue_record(config)
    observed = observed_registration(config)
    missing = missing_market_inputs(record, row["market"])
    return {
        "key": key_of(row),
        "market": row["market"],
        "config_id": row["config_id"],
        "ca_id": row["ca_id"],
        "catalogue_record": record,
        "minimal_input": record,
        "mapping": mapping,
        "rejected_inputs": rejected,
        "described_registration_date": observed,
        "scenario_registration_date": None if observed else as_of,
        "missing_required": missing,
        "ownership": ownership_plan(row["market"], row.get("source_market"), row.get("price_eur")),
    }


# --------------------------------------------------------------------------- engine child

#: Runs inside a separate interpreter rooted at the engine tree. It imports the
#: pinned engine modules, asserts they resolve inside that tree, and executes
#: every case on deep copies of the country pack.
RUNNER_CODE = r'''
import copy, json, math, sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
root = Path.cwd().resolve()
sys.path.insert(0, str(root / "scripts"))
sys.path.insert(1, str(root))

import tco_engine
import tco_adapter
import engine.countries.at as at_mod
import engine.countries.de as de_mod
import engine.countries as countries_mod
from engine.valuation import depreciation as depreciation_mod

modules = {
    "tco_engine": tco_engine,
    "tco_adapter": tco_adapter,
    "engine.countries": countries_mod,
    "engine.countries.at": at_mod,
    "engine.countries.de": de_mod,
    "engine.valuation.depreciation": depreciation_mod,
}
module_paths = {}
for name, module in modules.items():
    path = Path(module.__file__).resolve()
    if not path.is_relative_to(root):
        raise SystemExit("MODULE_OUTSIDE_ENGINE_ROOT: %s %s" % (name, path))
    module_paths[name] = path.relative_to(root).as_posix()

payload = json.load(sys.stdin)
scenario = payload["scenario"]
env = {"engine_version": tco_engine.ENGINE_VERSION, "module_paths": module_paths}

def money(value):
    return (not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value))

receipts = []
for case in payload["cases"]:
    rec = {
        "key": case["key"], "market": case["market"], "config_id": case["config_id"],
        "ca_id": case["ca_id"], "status": "ERROR", "reason": None, "engine_called": False,
        "adapter": None, "result": None, "result_sha256": None, "ownership": None,
        "pack_status": None, "diagnostic": None,
    }
    try:
        report = tco_adapter.adapt_record(case["catalogue_record"], case["market"])
        rec["adapter"] = {
            "accepted": report["accepted"],
            "missing_mandatory_inputs": report["missing_mandatory_inputs"],
            "validation_failures": report["validation_failures"],
            "owner_decision_fields": report["owner_decision_fields"],
            "unmapped_fields": report["unmapped_fields"],
        }
        vehicle = report["tco_input"] if report["accepted"] else case["minimal_input"]
        if vehicle is None:
            rec["status"] = "BLOCKED"
            rec["reason"] = "ADAPTER_REJECTED_AND_NO_MINIMAL_INPUT"
            receipts.append(rec)
            continue

        taxes, defaults, inspections = tco_engine.load_country_config(root, case["market"])
        pack = copy.deepcopy({"taxes": taxes, "defaults": defaults, "inspections": inspections})
        defaults_copy = copy.deepcopy(pack["defaults"])
        defaults_copy["horizon_years_default"] = scenario["years"]
        defaults_copy["annual_km_default"] = scenario["annual_km"]
        rec["pack_status"] = pack["taxes"].get("status")
        rec["engine_called"] = True
        result = tco_engine.calculate_tco(
            copy.deepcopy(vehicle),
            copy.deepcopy(pack["taxes"]),
            defaults_copy,
            copy.deepcopy(pack["inspections"]),
            allow_draft=True,
            country=case["market"],
            ownership_start=scenario["ownership_start"],
            scenario_registration_date=case["scenario_registration_date"],
            electricity_tariff=scenario["electricity_tariff_eur_kwh"],
        )
        if not isinstance(result, dict):
            rec["reason"] = "ENGINE_RETURNED_NONE"
            receipts.append(rec)
            continue
        rec["result"] = result
        rec["result_sha256"] = __import__("hashlib").sha256(
            json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()

        components = {label: result.get(field) for label, field in
                      (("nova", "nova_eur"), ("motor_tax_horizon", "motor_tax_horizon_eur"),
                       ("energy", "energy_5y_eur"), ("maintenance", "maintenance_5y_eur"),
                       ("insurance", "insurance_5y_eur"), ("tyres", "tyres_5y_eur"),
                       ("inspection", "inspection_5y_eur"))}
        bad = [label for label, value in components.items() if not money(value)]
        if not money(result.get("total_5y_eur")):
            bad.append("total_5y_eur")
        if not money(result.get("monthly_eur")):
            bad.append("monthly_eur")
        if not money(result.get("operating_eur_per_km")):
            bad.append("operating_eur_per_km")
        if bad:
            rec["reason"] = "NONFINITE_OR_MISSING_COMPONENT: " + ",".join(bad)
            receipts.append(rec)
            continue

        pack_label = str(result.get("country_pack") or "")
        registration = result.get("first_registration_date")
        source = result.get("first_registration_date_source")
        checks = {
            "country_pack_prefix": pack_label.startswith(case["market"] + "@"),
            "currency": result.get("currency") == "EUR",
            "years": (result.get("inputs") or {}).get("years") == scenario["years"],
            "annual_km": (result.get("inputs") or {}).get("annual_km") == scenario["annual_km"],
            "ownership_start": result.get("ownership_start") == scenario["ownership_start"],
            "registration_date": registration == (case["scenario_registration_date"] or case["described_registration_date"]),
            "registration_source": source == ("scenario" if case["scenario_registration_date"] else "observed"),
        }
        if case["scenario_registration_date"]:
            checks["energy_tariff_provenance"] = (result.get("cost_provenance") or {}).get("energy") == "USER_ASSUMPTION"
        failed = sorted(name for name, ok in checks.items() if not ok)
        if failed:
            rec["reason"] = "RESULT_CONTRACT_MISMATCH: " + ",".join(failed)
            receipts.append(rec)
            continue
        rec["status"] = "OK"
        rec["reason"] = "operating TCO calculated (research only; draft pack)"

        ownership = case["ownership"]
        if ownership.get("eligible"):
            try:
                owned = depreciation_mod.ownership_cost(
                    result, years=scenario["years"],
                    acquisition_price_eur=ownership["acquisition_price_eur"],
                    acquisition_includes_one_off_taxes=True)
                rec["ownership"] = {
                    "status": "OK",
                    "total_ownership_cost_eur": owned.get("total_ownership_cost_eur"),
                    "monthly_ownership_cost_eur": owned.get("monthly_ownership_cost_eur"),
                    "method": "depreciation_v1:" + str((owned.get("depreciation") or {}).get("method")),
                    "curve": (owned.get("depreciation") or {}).get("curve"),
                    "curve_set_id": (owned.get("depreciation") or {}).get("curve_set_id"),
                    "label": owned.get("ownership_label"),
                    "reason": "resale value comes from the engine default curve: an unverified assumption",
                }
            except Exception as exc:
                rec["ownership"] = {"status": "ERROR", "reason": type(exc).__name__ + ": " + str(exc)}
        else:
            rec["ownership"] = {"status": "BLOCKED", "reason": ownership.get("reason")}
    except Exception as exc:
        rec["status"] = "ERROR"
        rec["reason"] = type(exc).__name__ + ": " + str(exc)
        rec["diagnostic"] = {"exception": type(exc).__name__, "message": str(exc)}
    receipts.append(rec)

print("__DACH009_JSON__" + json.dumps({"env": env, "receipts": receipts}, ensure_ascii=False))
'''


def run_engine_cases(engine_root, cases, scenario=None, timeout=900):
    engine_root = Path(engine_root)
    scenario = dict(SCENARIO if scenario is None else scenario)
    payload = {"scenario": scenario, "cases": cases}
    proc = subprocess.run(
        [sys.executable, "-B", "-c", RUNNER_CODE],
        cwd=str(engine_root),
        input=json.dumps(payload, ensure_ascii=False),
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=timeout,
        env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"},
    )
    lines = [line for line in (proc.stdout or "").splitlines() if line.startswith("__DACH009_JSON__")]
    if proc.returncode != 0 or not lines:
        tail = ((proc.stderr or "") + "\n" + (proc.stdout or ""))[-3000:]
        raise ReplayError(f"ENGINE_PROCESS_FAILED rc={proc.returncode}: {tail.strip()}")
    data = json.loads(lines[-1][len("__DACH009_JSON__"):])
    if not isinstance(data.get("receipts"), list) or len(data["receipts"]) != len(cases):
        raise ReplayError("ENGINE_PROCESS_RETURNED_WRONG_RECEIPT_COUNT")
    return data


# --------------------------------------------------------------------------- reconciliation

def receipt_metrics(result):
    """Decimal reconciliation of one engine result; returns cents and deltas."""
    components = {label: _cents(result[field]) for label, field in COMPONENT_FIELDS}
    total = _cents(result["total_5y_eur"])
    monthly = _cents(result["monthly_eur"])
    component_delta = sum(components.values()) - total
    monthly_delta = Decimal(monthly) - Decimal(total) / Decimal(60)
    per_km_delta = Decimal(str(result["operating_eur_per_km"])) - Decimal(total) / Decimal(100) / Decimal(75000)
    return {
        "components_cents": components,
        "total_cents": total,
        "monthly_cents": monthly,
        "components_delta_cents": component_delta,
        "monthly_delta_cents": float(monthly_delta),
        "per_km_delta_eur": float(per_km_delta),
    }


def scenario_contract(result, market):
    checks = {
        "country_pack_prefix": str(result.get("country_pack") or "").startswith(market + "@"),
        "currency_eur": result.get("currency") == "EUR",
        "years_5": (result.get("inputs") or {}).get("years") == SCENARIO["years"],
        "annual_km_15000": (result.get("inputs") or {}).get("annual_km") == SCENARIO["annual_km"],
        "ownership_start": result.get("ownership_start") == SCENARIO["ownership_start"],
    }
    return checks


# --------------------------------------------------------------------------- main pipeline

def _failure(row, stage, field, reason, action):
    return {"key": key_of(row), "stage": stage, "field": field,
            "reason": reason, "smallest_corrective_action": action}


def _blocked_action(missing):
    field = missing[0] if missing else "unknown"
    if field == "performance.electric_motor_continuous_power_w":
        return "Obtain an AT continuous electric power figure; peak power must never be substituted."
    if field == "dimensions.max_permissible_mass_kg":
        return "Obtain the permissible gross mass for the configuration."
    if field == "dimensions.own_weight_kg":
        return "Obtain the AT own/running-order weight."
    if field.startswith("energy"):
        return "Obtain a measured or WLTP consumption figure in kWh/100 km."
    return "Obtain the documented engine input for the missing field."


def execute(ledger_root, engine_root, as_of, candidates_path=None, out_dir=None):
    as_of_date = date.fromisoformat(str(as_of))
    ledger_root, engine_root = Path(ledger_root), Path(engine_root)
    out_dir = Path(out_dir or DEFAULT_OUT_DIR)
    ledger_head, engine_head = _git_head(ledger_root), _git_head(engine_root)
    hashes = input_hashes(ledger_root, candidates_path)
    fingerprint = verify_inventory_fingerprint(ledger_root, hashes)
    drift_check = verify_git_blob_matches_worktree(
        ledger_root, "data/inventory/consolidated_vehicle_inventory.json")
    data = load_ledger(ledger_root)
    selected, selection_checks = select_pairs(data, as_of_date)

    candidates_path = Path(candidates_path) if candidates_path else None
    candidates_diff = None
    if candidates_path is not None:
        candidates_diff = diff_candidates(selected, _read_jsonl(candidates_path))
        if not candidates_diff["match"]:
            raise ReplayError("CANDIDATES_DIFF: " + _canonical(candidates_diff)[:2000])

    cases, blocked = [], []
    for row in selected:
        config = data["configurations"].get(row["config_id"])
        if config is None:
            raise ReplayError(f"MISSING_INVENTORY_CONFIG: {row['config_id']}")
        case = build_engine_case(config, row, as_of_date.isoformat())
        if case["missing_required"]:
            blocked.append((row, case))
        else:
            cases.append(case)

    engine_data = run_engine_cases(engine_root, cases) if cases else {"env": {}, "receipts": []}
    env = engine_data["env"]
    receipt_by_key = {receipt["key"]: receipt for receipt in engine_data["receipts"]}
    blocked_by_key = {key_of(row): case for row, case in blocked}
    case_by_key = {case["key"]: case for case in cases}

    results, failures, raw_receipts = [], [], []
    component_deltas, monthly_deltas, per_km_deltas = [], [], []
    status_counts = defaultdict(Counter)
    ownership_counts = defaultdict(Counter)
    for row in selected:
        key = key_of(row)
        base = {field: row.get(field) for field in
                ("ca_id", "config_id", "market", "cohort", "price_origin", "source_market",
                 "source_date", "price_eur")}
        result_row = {
            **base,
            "engine_head": engine_head,
            "engine_called": False,
            "currency": "EUR",
            "publishable": False,
            "status": "BLOCKED",
            "reason": "",
            "total_cents": None,
            "monthly_cents": None,
            "components_cents": None,
            "per_km_eur": None,
            "country_pack": None,
            "country_pack_status": None,
            "receipt_sha256": None,
            "adapter_accepted": None,
            "adapter_missing": [],
            "price_disclosure": {
                "official_local_price": row.get("official_local_price"),
                "indicative_only": row.get("indicative_only"),
                "customer_price_required": row.get("customer_price_required"),
            },
            "ownership_status": "BLOCKED",
            "ownership_cents": None,
            "ownership_method": None,
            "ownership_reason": "operating calculation not OK",
            "default_disclosures": {
                "research_only": True,
                "horizon_years": SCENARIO["years"],
                "annual_km": SCENARIO["annual_km"],
                "total_km": SCENARIO["years"] * SCENARIO["annual_km"],
                "electricity_tariff_eur_kwh": SCENARIO["electricity_tariff_eur_kwh"],
                "electricity_tariff_source": "explicit scenario assumption",
                "ownership_start": SCENARIO["ownership_start"],
                "registration_date_source": "scenario new-car simulation" if not
                (data["configurations"].get(row["config_id"]) and
                 observed_registration(data["configurations"][row["config_id"]])) else "observed",
                "vehicle_class": "M1 assumed for passenger-car catalogue entries",
            },
        }
        if key in blocked_by_key:
            case = blocked_by_key[key]
            result_row["reason"] = "MISSING_MARKET_INPUT: " + ", ".join(case["missing_required"])
            failures.append(_failure(row, "mapping", case["missing_required"][0],
                                     result_row["reason"], _blocked_action(case["missing_required"])))
            raw_receipts.append({"key": key, "market": row["market"], "config_id": row["config_id"],
                                 "ca_id": row["ca_id"], "mapping": case["mapping"],
                                 "rejected_inputs": case["rejected_inputs"],
                                 "engine_result": None, "ownership_result": None,
                                 "diagnostic": {"blocked": case["missing_required"]}})
            status_counts[row["market"]]["BLOCKED"] += 1
            ownership_counts[row["market"]]["BLOCKED"] += 1
            results.append(result_row)
            continue

        receipt = receipt_by_key.get(key)
        if receipt is None:
            raise ReplayError(f"MISSING_ENGINE_RECEIPT: {key}")
        result_row["engine_called"] = bool(receipt.get("engine_called"))
        result_row["adapter_accepted"] = (receipt.get("adapter") or {}).get("accepted")
        result_row["adapter_missing"] = (receipt.get("adapter") or {}).get("missing_mandatory_inputs") or []
        result_row["country_pack_status"] = receipt.get("pack_status")
        raw = receipt.get("result")
        raw_receipts.append({
            "key": key, "market": row["market"], "config_id": row["config_id"], "ca_id": row["ca_id"],
            "mapping": case_by_key[key]["mapping"],
            "rejected_inputs": case_by_key[key]["rejected_inputs"],
            "adapter_report": receipt.get("adapter"),
            "engine_result": raw,
            "result_sha256": receipt.get("result_sha256"),
            "ownership_result": receipt.get("ownership"),
            "diagnostic": receipt.get("diagnostic"),
        })
        if receipt["status"] != "OK" or raw is None:
            result_row["status"] = "ERROR" if receipt["status"] == "ERROR" else "BLOCKED"
            result_row["reason"] = receipt.get("reason") or "engine case did not succeed"
            failures.append(_failure(row, "engine", "engine", result_row["reason"],
                                     "Inspect the diagnostic in receipts.jsonl; fix the mapping or the engine defect."))
            status_counts[row["market"]][result_row["status"]] += 1
            ownership_counts[row["market"]]["BLOCKED"] += 1
            results.append(result_row)
            continue

        metrics = receipt_metrics(raw)
        result_row.update({
            "status": "OK",
            "reason": receipt.get("reason") or "operating TCO calculated",
            "total_cents": metrics["total_cents"],
            "monthly_cents": metrics["monthly_cents"],
            "components_cents": metrics["components_cents"],
            "per_km_eur": raw.get("operating_eur_per_km"),
            "country_pack": raw.get("country_pack"),
            "receipt_sha256": receipt.get("result_sha256"),
        })
        if result_row["receipt_sha256"] != _sha256_bytes(_canonical(raw).encode("utf-8")):
            raise ReplayError(f"RECEIPT_DIGEST_MISMATCH: {key}")
        status_counts[row["market"]]["OK"] += 1
        component_deltas.append(metrics["components_delta_cents"])
        monthly_deltas.append(metrics["monthly_delta_cents"])
        per_km_deltas.append(metrics["per_km_delta_eur"])
        if metrics["components_delta_cents"] != 0:
            failures.append(_failure(row, "reconciliation", "components",
                                     f"component sum differs from total by {metrics['components_delta_cents']} cents",
                                     "Inspect the engine rounding of the seven components."))
        ownership = receipt.get("ownership") or {"status": "BLOCKED", "reason": "ownership not evaluated"}
        result_row["ownership_status"] = ownership.get("status", "BLOCKED")
        if ownership.get("status") == "OK":
            result_row["ownership_cents"] = _cents(ownership["total_ownership_cost_eur"])
            result_row["ownership_method"] = ownership.get("method")
            result_row["ownership_reason"] = ownership.get("reason")
            ownership_counts[row["market"]]["OK"] += 1
        else:
            result_row["ownership_reason"] = ownership.get("reason") or "ownership unavailable"
            action = ("Ownership TCO requires an AT/EUR result and an evidenced AT acquisition price; keep operating-only."
                      if row["market"] == "AT" else
                      "Ownership TCO is not supported for DE results; keep operating-only.")
            failures.append(_failure(row, "ownership", "acquisition_price_eur",
                                     result_row["ownership_reason"], action))
            ownership_counts[row["market"]][ownership.get("status", "BLOCKED")] += 1
        results.append(result_row)

    results.sort(key=lambda r: (r["market"], r["config_id"], r["ca_id"]))
    failures.sort(key=lambda r: (r["key"], r["stage"], r["field"]))
    raw_receipts.sort(key=lambda r: r["key"])

    # shared IDs and pack provenance
    by_id = defaultdict(list)
    for row in results:
        by_id[row["ca_id"]].append(row)
    shared = {ca: rows for ca, rows in by_id.items() if len(rows) > 1}
    shared_anomalies, pack_mismatches, market_leaks = [], 0, 0
    shared_provenance = []
    for ca, rows in sorted(shared.items()):
        markets = sorted(r["market"] for r in rows)
        if markets != ["AT", "DE"]:
            shared_anomalies.append({"ca_id": ca, "markets": markets})
        shared_provenance.append({
            "ca_id": ca,
            "markets": {row["market"]: {"config_id": row["config_id"],
                                        "country_pack": row["country_pack"],
                                        "source_market": row["source_market"],
                                        "cohort": row["cohort"]} for row in rows},
        })
        for row in rows:
            if row["status"] != "OK":
                continue
            if not str(row["country_pack"] or "").startswith(row["market"] + "@"):
                pack_mismatches += 1
            flags = price_provenance_flags({
                **row,
                **row["price_disclosure"],
            })
            if flags["market_leak"]:
                market_leaks += 1

    unique_ids = len(by_id)
    summary = {
        "schema_version": "dach009-replay-summary-v1",
        "as_of": as_of_date.isoformat(),
        "ledger_head": ledger_head,
        "engine_head": engine_head,
        "selection": {
            "input_pairs": selection_checks["input_pairs"],
            "selected_pairs": len(selected),
            "unique_ca_ids": unique_ids,
            "shared_ca_ids": len(shared),
            "by_market_cohort": {f"{market}/{cohort}": count for (market, cohort), count in
                                 sorted(Counter((r["market"], r["cohort"]) for r in selected).items())},
            "excluded": selection_checks["excluded"],
            "ca_id_mismatches": selection_checks["ca_id_mismatches"],
        },
        "candidates_diff": candidates_diff,
        "inventory_fingerprint": fingerprint,
        "inventory_git_blob_check": drift_check,
        "input_hashes": hashes,
        "engine_env": env,
        "status": {
            "by_market": {market: dict(sorted(status_counts[market].items())) for market in MARKETS},
            "by_cohort": _cohort_status(results),
            "ownership_by_market": {market: dict(sorted(ownership_counts[market].items())) for market in MARKETS},
        },
        "shared_id_checks": {
            "shared_ids": len(shared),
            "anomalies": shared_anomalies,
            "pack_mismatches": pack_mismatches,
            "market_leaks": market_leaks,
            "provenance": shared_provenance,
        },
        "reconciliation": {
            "rows": len(component_deltas),
            "max_components_delta_cents": max([abs(d) for d in component_deltas], default=0),
            "max_components_delta_eur": max([abs(d) for d in component_deltas], default=0) / 100.0,
            "rows_nonzero_components_delta": sum(1 for d in component_deltas if d != 0),
            "components_tolerance_cents": 4,
            "components_breaches": sum(1 for d in component_deltas if abs(d) > 4),
            "max_monthly_delta_cents": max([abs(d) for d in monthly_deltas], default=0.0),
            "monthly_tolerance_cents": 1,
            "monthly_breaches": sum(1 for d in monthly_deltas if abs(d) > 1),
            "max_per_km_delta_eur": max([abs(d) for d in per_km_deltas], default=0.0),
            "per_km_tolerance_eur": 1e-9,
            "per_km_breaches": sum(1 for d in per_km_deltas if abs(d) > 1e-9),
        },
        "counts": {
            "results": len(results),
            "engine_cases": len(cases),
            "mapping_blocked": len(blocked),
            "adapter_blocked": sum(1 for r in results if r["adapter_accepted"] is False),
            "failures": len(failures),
        },
    }
    top_blockers = Counter(f["reason"] for f in failures
                           if f["stage"] in ("mapping", "engine", "ownership"))
    summary["top_blockers"] = [{"reason": reason, "count": count}
                               for reason, count in sorted(top_blockers.items(),
                                                           key=lambda item: (-item[1], item[0]))[:5]]

    out_dir.mkdir(parents=True, exist_ok=True)
    _write_jsonl(out_dir / "results.jsonl", results)
    _write_jsonl(out_dir / "failures.jsonl", failures)
    _write_jsonl(out_dir / "receipts.jsonl", raw_receipts)
    _write_json(out_dir / "summary.json", summary)
    generated = ["results.jsonl", "failures.jsonl", "receipts.jsonl", "summary.json"]
    _write_sha256sums(out_dir, generated)
    return {"results": results, "failures": failures, "receipts": raw_receipts,
            "summary": summary, "out_dir": str(out_dir)}


def _cohort_status(results):
    table = defaultdict(Counter)
    for row in results:
        table[row["cohort"]][row["status"]] += 1
    return {cohort: dict(sorted(table[cohort].items())) for cohort in COHORTS if table.get(cohort)}


def _write_sha256sums(directory, names):
    lines = [f"{_sha256_file(Path(directory) / name)}  {name}" for name in sorted(names)]
    (Path(directory) / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ledger-root", type=Path, default=ROOT)
    parser.add_argument("--engine-root", type=Path, required=True)
    parser.add_argument("--as-of", default=DEFAULT_AS_OF)
    parser.add_argument("--out-dir", type=Path, default=None)
    parser.add_argument("--candidates", type=Path, default=None,
                        help="independent candidates.jsonl expected set (diff only)")
    parser.add_argument("--expect-engine-head", default=None)
    parser.add_argument("--expect-ledger-head", default=None)
    args = parser.parse_args(argv)
    out_dir = args.out_dir or (args.ledger_root / "data/research/price_atlas/dach009")
    try:
        if args.expect_engine_head and _git_head(args.engine_root) != args.expect_engine_head:
            raise ReplayError("ENGINE_HEAD_DRIFT: %s != %s" % (_git_head(args.engine_root), args.expect_engine_head))
        if args.expect_ledger_head and _git_head(args.ledger_root) != args.expect_ledger_head:
            raise ReplayError("LEDGER_HEAD_DRIFT: %s != %s" % (_git_head(args.ledger_root), args.expect_ledger_head))
        outcome = execute(args.ledger_root, args.engine_root, args.as_of,
                          candidates_path=args.candidates, out_dir=out_dir)
    except ReplayError as exc:
        print(f"DACH009_REPLAY_FAILED: {exc}", file=sys.stderr)
        return 2
    summary = outcome["summary"]
    print(json.dumps({
        "selected": summary["selection"]["selected_pairs"],
        "status": summary["status"]["by_market"],
        "ownership": summary["status"]["ownership_by_market"],
        "max_components_delta_cents": summary["reconciliation"]["max_components_delta_cents"],
        "out_dir": str(out_dir),
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
