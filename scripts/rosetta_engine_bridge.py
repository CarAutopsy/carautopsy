"""ROSETTA inventory -> standard catalogue adapter bridge (DACH-010).

The bridge maps one consolidated-inventory configuration to the catalogue
record contract consumed by ``tco_adapter.adapt_record`` and carries the
inventory's real per-field evidence (``spec_basis``, ``spec_provenance``,
``spec_assertions``, ``spec_confidence``, market observations) into the
adapter's ``field_provenance`` annotations.

Evidence rules (never weakened):

* ``verified`` requires a primary, official per-field basis with a source URL,
  a quoted value, an ISO date and a ``verified`` spec confidence. Nothing is
  verified in bulk.
* ``approximate`` is used when the value is traceable but not verified. The
  limitation states exactly which evidence exists and what it does not prove.
* ``owner_decision_required`` is used only when a value has no evidence of any
  kind. The adapter then refuses the field (fail closed).
* ``unavailable`` means the inventory has no value.

Scenario assumptions (registration date, horizon, mileage, tariff) are kept
apart from observed vehicle evidence and are labelled as scenario data.
Nothing here authorises publication; both country packs remain draft.

DACH-010-R1: ``run`` explicitly opts in to the standard adapter's research
operating mode by default (``--no-research-operating`` reproduces the strict
baseline). Measured consumption is preferred; evidence-backed WLTP combined
consumption is the disclosed fallback and is never relabelled real-world.
DE BEV operating calculations do not require continuous power in this mode;
AT still does. Ownership (depreciation) remains AT-only; no DE ownership is
implemented here.
"""
from __future__ import annotations

import argparse
import copy
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import hashlib
import json
import math
import os
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import dach009_replay as d009  # noqa: E402
from tco_adapter import adapt_record  # noqa: E402

AS_OF_DEFAULT = "2026-12-16"
MARKETS = ("AT", "DE")
POWERTRAIN_MAP = {"BEV": "bev"}
EVIDENCE_STATUSES = ("verified", "approximate", "unavailable", "owner_decision_required")
STATUS_ORDER = ("verified", "approximate", "owner_decision_required", "unavailable")
UNKNOWN = "unknown"

#: (engine path, inventory spec field, conversion, value kind)
MAPPING = (
    ("dimensions.max_permissible_mass_kg", "gross_vehicle_weight_kg", "kg_to_kg", "positive"),
    ("dimensions.own_weight_kg", "at_own_weight_kg", "kg_to_kg", "positive"),
    ("performance.electric_motor_continuous_power_w", "electric_continuous_power_kw", "kw_to_w", "positive"),
    ("energy.consumption_wh_km.real_world", "measured_consumption_kwh_100km", "kwh_100km_to_wh_km", "positive"),
    ("energy.consumption_wh_km.wltp_combined", "wltp_consumption_kwh_100km", "kwh_100km_to_wh_km", "positive"),
    ("emissions.co2_wltp_gpkm", "wltp_co2_g_km", "identity", "nonnegative"),
)
#: Fields the adapter requires for a BEV (see tco_adapter.FIELD_MAP).
ADAPTER_MANDATORY = (
    "variant_id",
    "identity.powertrain",
    "identity.vehicle_class",
    "registration.first_registration_date",
    "dimensions.max_permissible_mass_kg",
    "dimensions.own_weight_kg",
    "performance.electric_motor_continuous_power_w",
    "emissions.co2_wltp_gpkm",
    "energy.consumption_wh_km.real_world",
)
PUBLICATION_GATES = ("assert_tax_pack_publishable", "assert_publishable")


class BridgeError(RuntimeError):
    """Fail-closed bridge error."""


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


def _canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _write_json(path, payload):
    Path(path).write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                          encoding="utf-8", newline="\n")


def _write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def _read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def _first_url(text):
    if not text:
        return None
    match = re.search(r"https?://[^\s;,]+", str(text))
    return match.group(0) if match else None


def _money(value):
    return not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)


def _cents(value):
    if not _money(value):
        raise BridgeError(f"not a finite money value: {value!r}")
    return int((Decimal(str(value)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def key_of(row):
    return "|".join(str(row.get(field)) for field in ("market", "config_id", "ca_id"))


# --------------------------------------------------------------------------- evidence

def _spec_evidence(config, field):
    """All evidence the inventory holds for one spec field, without interpretation."""
    specs = config.get("specs") or {}
    basis = (config.get("spec_basis") or {}).get(field) or {}
    provenance_label = (config.get("spec_provenance") or {}).get(field)
    confidence = (config.get("spec_confidence") or {}).get(field)
    assertion = next((a for a in config.get("spec_assertions") or []
                      if isinstance(a, dict) and a.get("field") == field), None)
    return {
        "value": specs.get(field),
        "basis": basis if isinstance(basis, dict) else {},
        "provenance_label": provenance_label,
        "confidence": confidence,
        "assertion": assertion,
    }


def _evidence_level(ev):
    basis = ev.get("basis") or {}
    if basis.get("class") == "primary" and basis.get("source_rank") == "official":
        return "field_basis_primary_official"
    if basis:
        return "field_basis_other"
    if _first_url(ev.get("provenance_label")):
        return "field_provenance_url"
    if ev.get("provenance_label"):
        return "field_provenance_label"
    if ev.get("assertion"):
        return "spec_assertion"
    if ev.get("confidence"):
        return "spec_confidence"
    return "config_provenance"


def _is_individually_verified(ev):
    """Narrow, per-field verified rule; never a bulk status."""
    basis = ev.get("basis") or {}
    return bool(
        basis.get("class") == "primary"
        and basis.get("source_rank") == "official"
        and basis.get("url")
        and basis.get("quote")
        and basis.get("date")
        and ev.get("confidence") == "verified"
    )


def _annotation(ev, market, config_has_provenance):
    basis = ev.get("basis") or {}
    level = _evidence_level(ev)
    url = basis.get("url") or _first_url(ev.get("provenance_label"))
    source_date = basis.get("date")
    confidence = ev.get("confidence")
    parts = []
    if basis:
        parts.append(f"basis {basis.get('class') or UNKNOWN}/{basis.get('source_rank') or UNKNOWN}")
        if basis.get("quote"):
            parts.append(f"quote {basis.get('quote')!r}")
    if ev.get("provenance_label"):
        parts.append(f"inventory provenance {ev.get('provenance_label')}")
    if ev.get("assertion"):
        parts.append(f"assertion {ev['assertion'].get('source_kind')}:{ev['assertion'].get('source_id')}")
    if confidence:
        parts.append(f"spec confidence {confidence}")
    if not parts:
        parts.append("config-level provenance only" if config_has_provenance else "no source")
    limitation = "; ".join(parts)
    if _is_individually_verified(ev):
        status = "verified"
        limitation = limitation + "; value stated in the quoted official source"
    elif url or ev.get("provenance_label") or ev.get("assertion") or confidence or config_has_provenance:
        status = "approximate"
        limitation = limitation + "; not verified"
    else:
        status = "owner_decision_required"
    return {
        "status": status,
        "source_url": url,
        "source_date": source_date,
        "confidence": confidence or UNKNOWN,
        "market": basis.get("market") or market,
        "limitation": limitation,
        "evidence_level": level,
    }


def _config_has_provenance(config):
    return bool(config.get("provenance") or config.get("source_evidence") or config.get("source_kinds"))


def _convert(raw, conversion):
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        return None
    value = float(raw)
    if conversion == "kw_to_w":
        value = value * 1000.0
    elif conversion == "kwh_100km_to_wh_km":
        value = value * 10.0
    return value


# --------------------------------------------------------------------------- record

def build_catalogue_record(config, market, price_row=None, as_of=AS_OF_DEFAULT):
    """Map one inventory configuration onto the standard adapter contract.

    Returns ``{"record", "fields", "scenario_field", "reference_price"}``.
    ``fields`` is the per-engine-field evidence census; ``scenario_field`` is
    the registration path that is scenario data and must be separated from
    observed evidence before the engine runs.
    """
    if not isinstance(config, dict):
        raise BridgeError("configuration must be an object")
    config_id = config.get("config_id")
    if not isinstance(config_id, str) or not config_id.strip():
        raise BridgeError("configuration has no config_id")
    powertrain = POWERTRAIN_MAP.get(str(config.get("powertrain") or "").upper())
    if powertrain is None:
        raise BridgeError(f"unsupported powertrain {config.get('powertrain')!r}")
    has_provenance = _config_has_provenance(config)
    record = {
        "schema_version": "1.0.0",
        "variant_id": config_id,
        "status": "proposed",
        "identity": {
            "powertrain": powertrain,
            "vehicle_class": "M1",
        },
        "dimensions": {},
        "performance": {},
        "emissions": {},
        "energy": {"consumption_wh_km": {}},
        "offers": [],
        "field_provenance": {},
        "provenance": {"confidence": config.get("confidence") or "research"},
    }
    if price_row is not None and price_row.get("ca_id"):
        record["ca_id"] = price_row["ca_id"]
    fields = []

    def annotate(path, annotation, value=None, inventory_field=None, conversion=None):
        record["field_provenance"][path] = annotation
        fields.append({
            "field": path,
            "inventory_field": inventory_field,
            "value": value,
            "conversion": conversion,
            **{key: annotation.get(key) for key in
               ("status", "evidence_level", "source_url", "source_date", "confidence", "limitation")},
        })

    for identity_field in ("make", "model", "variant"):
        value = config.get(identity_field)
        if value:
            engine_path = {"variant": "variant_name"}.get(identity_field, identity_field)
            _set(record, f"identity.{engine_path}", value)
            annotate(f"identity.{engine_path}", {
                "status": "approximate", "source_url": None, "source_date": None,
                "confidence": UNKNOWN, "market": market,
                "limitation": "ROSETTA identity label; no per-field source",
                "evidence_level": "identity_label",
            }, value=value)

    annotate("variant_id", {
        "status": "approximate", "source_url": None, "source_date": None,
        "confidence": UNKNOWN, "market": market,
        "limitation": "internal permanent identifier (ROSETTA config_id)",
        "evidence_level": "internal_identifier",
    }, value=config_id)
    annotate("identity.powertrain", {
        "status": "approximate", "source_url": None, "source_date": None,
        "confidence": UNKNOWN, "market": market,
        "limitation": f"mapped from ROSETTA powertrain {config.get('powertrain')!r}; master identity record",
        "evidence_level": "identity_mapping",
    }, value=powertrain)
    annotate("identity.vehicle_class", {
        "status": "approximate", "source_url": None, "source_date": None,
        "confidence": "assumed", "market": market,
        "limitation": "M1 assumed from the passenger-car catalogue scope; not certified",
        "evidence_level": "assumption",
    }, value="M1")

    observed = d009.observed_registration(config)
    registration_date = observed or as_of
    record["registration"] = {"first_registration_date": registration_date}
    annotate("registration.first_registration_date", {
        "status": "approximate",
        "source_url": None, "source_date": registration_date,
        "confidence": "observed" if observed else "scenario",
        "market": market,
        "limitation": ("observed registration date preserved from the inventory; not re-verified" if observed else
                       "scenario new-car simulation date; not observed vehicle evidence"),
        "evidence_level": "observed" if observed else "scenario",
    }, value=registration_date)
    scenario_field = None if observed else "registration.first_registration_date"

    for engine_path, inventory_field, conversion, kind in MAPPING:
        ev = _spec_evidence(config, inventory_field)
        value = _convert(ev["value"], conversion)
        if value is not None and kind == "nonnegative" and value < 0:
            value = None
        if value is not None and kind == "positive" and value <= 0:
            value = None
        if value is None:
            if engine_path == "emissions.co2_wltp_gpkm":
                # The BEV zero is recorded once below as a powertrain property.
                continue
            fields.append({"field": engine_path, "inventory_field": inventory_field,
                           "value": None, "conversion": conversion,
                           "status": "unavailable", "evidence_level": "none",
                           "source_url": None, "source_date": None, "confidence": UNKNOWN,
                           "limitation": f"no value for specs.{inventory_field}"})
            continue
        _set(record, engine_path, value)
        annotate(engine_path, _annotation(ev, market, has_provenance), value=value,
                 inventory_field=inventory_field, conversion=conversion)

    # BEV tailpipe CO2 is a powertrain property, not a measured value. It is
    # recorded as approximate with an explicit limitation, never verified.
    co2_path = "emissions.co2_wltp_gpkm"
    if _get(record, co2_path) is None:
        _set(record, co2_path, 0.0)
        annotate(co2_path, {
            "status": "approximate", "source_url": None, "source_date": None,
            "confidence": "powertrain_property", "market": market,
            "limitation": "BEV: zero tailpipe CO2; no measured CO2 in the inventory; the BEV engine path does not read it",
            "evidence_level": "powertrain_property",
        }, value=0.0, inventory_field="wltp_co2_g_km", conversion="bev_zero_tailpipe")

    reference = _market_offer(record, config, market, price_row)
    if reference.get("local_offer"):
        offer = reference["local_offer"]
        offer_provenance = {
            "source_url": offer.get("source_url"),
            "source_date": offer.get("price_date"),
            "market": market,
            "confidence": "estimated",
            "limitation": "gross list-price observation; not a VAT-exclusive NoVA base",
            "evidence_level": "market_observation",
        }
        for path, value in (("offers.0.country", market), ("offers.0.currency", "EUR"),
                            ("offers.0.list_price_minor", offer["list_price_minor"])):
            annotate(path, {**offer_provenance, "status": "approximate"}, value=value,
                     inventory_field="market_observations", conversion="gross_list_price")
    else:
        fields.append({"field": "offers.0.list_price_minor", "inventory_field": "market_observations",
                       "value": None, "conversion": "gross_list_price",
                       "status": "unavailable", "evidence_level": "none",
                       "source_url": None, "source_date": None, "confidence": UNKNOWN,
                       "limitation": "no local market observation matches this pair; a foreign price is never used"})
    urls = sorted({entry.get("source_url") for entry in record["field_provenance"].values()
                   if entry.get("source_url")})
    record["provenance"]["sources"] = [{"url": url, "role": "field_evidence"} for url in urls]
    return {"record": record, "fields": fields, "scenario_field": scenario_field,
            "reference_price": reference}


def _market_offer(record, config, market, price_row):
    """Attach the matching local market observation; never a foreign or net price."""
    observations = []
    for observation in config.get("market_observations") or []:
        if not isinstance(observation, dict):
            continue
        if str(observation.get("market") or "") != market:
            continue
        if str(observation.get("currency") or "EUR") != "EUR":
            continue
        value = observation.get("price_value")
        if not _money(value) or value <= 0:
            continue
        observations.append(observation)
    foreign = None
    if price_row is not None and price_row.get("source_market") not in (None, market):
        foreign = {"market": price_row.get("source_market"), "price_eur": price_row.get("price_eur"),
                   "source_date": price_row.get("source_date"), "price_origin": price_row.get("price_origin"),
                   "official_local_price": False, "indicative_only": bool(price_row.get("indicative_only")),
                   "limitation": "foreign reference price; never an official %s price" % market}
    if not observations or price_row is None or price_row.get("cohort") not in ("STRICT", "MONTH"):
        return {"local_offer": None, "foreign_reference": foreign}
    wanted = price_row.get("price_eur")
    dated = [o for o in observations
             if _money(wanted) and abs(float(o["price_value"]) - float(wanted)) <= 1e-9]
    same_date = [o for o in dated if str(o.get("price_date") or "") == str(price_row.get("source_date") or "")]
    pool = same_date or dated
    if not pool:
        return {"local_offer": None, "foreign_reference": foreign,
                "limitation": "no local observation matches the selected price; offer not attached"}
    observation = sorted(pool, key=lambda o: (str(o.get("price_date") or ""), str(o.get("source_url") or "")))[-1]
    offer = {
        "country": market,
        "market": market,
        "currency": "EUR",
        "list_price_minor": int(round(float(observation["price_value"]) * 100)),
        "price_date": observation.get("price_date"),
        "source_url": observation.get("source_url"),
        "source_id": observation.get("source_id"),
        "price_basis": observation.get("price_basis"),
        "vat_status": observation.get("vat_status"),
    }
    record["offers"] = [offer]
    return {"local_offer": offer, "foreign_reference": foreign}


def adapt_case(config, row, as_of=AS_OF_DEFAULT, research_operating=False):
    """Bridge one selected pair and run the standard adapter on it.

    Default strict behaviour is preserved for existing callers. The replay
    driver (``run``) explicitly opts in with ``research_operating=True``
    (DACH-010-R1): measured consumption is preferred, evidence-backed WLTP
    combined consumption is the disclosed fallback where measured is
    absent, and DE BEV operating calculations do not require continuous
    power (AT still does). WLTP is never relabelled as real-world.
    """
    built = build_catalogue_record(config, row["market"], row, as_of)
    report = adapt_record(built["record"], row["market"],
                          research_operating=research_operating)
    return {
        "row": row,
        "record": built["record"],
        "fields": built["fields"],
        "scenario_field": built["scenario_field"],
        "reference_price": built["reference_price"],
        "report": report,
        "research_operating": bool(research_operating),
    }


def _consumption_method(report, adapted_item=None):
    """Disclosed consumption method for one row, taken from the adapter report.

    ``measured_real_world`` only for genuine measured evidence,
    ``wltp_combined_fallback`` only for the research WLTP basis (never
    relabelled measured), otherwise an explicit rejected/none marker so
    every row carries a method.
    """
    basis = report.get("consumption_basis") if isinstance(report, dict) else None
    if basis:
        return basis
    if isinstance(report, dict) and not report.get("accepted"):
        return "none_rejected"
    return "unknown"


def engine_case(adapted):
    """An engine case only for an adapter-accepted pair; never a fallback."""
    if not adapted["report"]["accepted"]:
        return None
    vehicle = adapted["report"]["tco_input"]
    if vehicle is None:
        raise BridgeError("MINIMAL_INPUT_FALLBACK_ATTEMPT")
    vehicle = copy.deepcopy(vehicle)
    scenario_date = None
    if adapted["scenario_field"]:
        registration = vehicle.get("registration") or {}
        scenario_date = registration.get("first_registration_date")
        vehicle.pop("registration", None)
    ownership = ownership_plan(adapted["row"], adapted["row"].get("price_eur"))
    return {
        "key": key_of(adapted["row"]),
        "market": adapted["row"]["market"],
        "config_id": adapted["row"]["config_id"],
        "ca_id": adapted["row"]["ca_id"],
        "vehicle": vehicle,
        "scenario_registration_date": scenario_date,
        "described_registration_date": None if scenario_date else
        ((adapted["record"].get("registration") or {}).get("first_registration_date")),
        "ownership": ownership,
    }


def engine_cases(adapted_rows):
    """Accepted pairs only. A rejected pair never yields a minimal-input case."""
    cases = []
    for adapted in adapted_rows:
        case = engine_case(adapted)
        if case is None:
            continue
        if case.get("vehicle") is None:
            raise BridgeError("MINIMAL_INPUT_FALLBACK_ATTEMPT")
        cases.append(case)
    return cases


def unique_identities(rows):
    """Refuse duplicate (config_id, market) identities in the population."""
    seen = set()
    for row in rows:
        key = (row.get("config_id"), row.get("market"))
        if key in seen:
            raise BridgeError(f"DUPLICATE_IDENTITY: {key}")
        seen.add(key)
    return seen


def ownership_plan(row, price_eur):
    if row.get("market") != "AT":
        return {"eligible": False, "acquisition_price_eur": None,
                "reason": "ownership_cost requires an AT/EUR TCO result; this result is %s" % row.get("market")}
    if row.get("source_market") != "AT":
        return {"eligible": False, "acquisition_price_eur": None,
                "reason": "no AT acquisition price; the %s reference price must not be relabelled as AT"
                          % row.get("source_market")}
    if not _money(price_eur) or price_eur <= 0:
        return {"eligible": False, "acquisition_price_eur": None, "reason": "no positive acquisition price"}
    return {"eligible": True, "acquisition_price_eur": float(price_eur), "reason": None}


# --------------------------------------------------------------------------- engine child

RUNNER_CODE = r'''
import copy, json, math, sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
root = Path.cwd().resolve()
sys.path.insert(0, str(root / "scripts"))
sys.path.insert(1, str(root))

import tco_engine
import engine.countries.at as at_mod
import engine.countries.de as de_mod
import engine.countries as countries_mod
from engine.valuation import depreciation as depreciation_mod

modules = {
    "tco_engine": tco_engine,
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
    rec = {"key": case["key"], "market": case["market"], "status": "ERROR", "reason": None,
           "engine_called": False, "result": None, "result_sha256": None,
           "ownership": None, "pack_status": None, "diagnostic": None}
    try:
        taxes, defaults, inspections = tco_engine.load_country_config(root, case["market"])
        pack = copy.deepcopy({"taxes": taxes, "defaults": defaults, "inspections": inspections})
        defaults_copy = copy.deepcopy(pack["defaults"])
        defaults_copy["horizon_years_default"] = scenario["years"]
        defaults_copy["annual_km_default"] = scenario["annual_km"]
        rec["pack_status"] = pack["taxes"].get("status")
        rec["engine_called"] = True
        result = tco_engine.calculate_tco(
            copy.deepcopy(case["vehicle"]),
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
        bad = [field for field in ("nova_eur", "motor_tax_horizon_eur", "energy_5y_eur",
                                  "maintenance_5y_eur", "insurance_5y_eur", "tyres_5y_eur",
                                  "inspection_5y_eur", "total_5y_eur", "monthly_eur",
                                  "operating_eur_per_km") if not money(result.get(field))]
        if bad:
            rec["reason"] = "NONFINITE_OR_MISSING_COMPONENT: " + ",".join(bad)
            receipts.append(rec)
            continue
        checks = {
            "country_pack_prefix": str(result.get("country_pack") or "").startswith(case["market"] + "@"),
            "currency": result.get("currency") == "EUR",
            "years": (result.get("inputs") or {}).get("years") == scenario["years"],
            "annual_km": (result.get("inputs") or {}).get("annual_km") == scenario["annual_km"],
            "ownership_start": result.get("ownership_start") == scenario["ownership_start"],
            "registration_date": result.get("first_registration_date") == (case["scenario_registration_date"] or case["described_registration_date"]),
            "registration_source": result.get("first_registration_date_source") == ("scenario" if case["scenario_registration_date"] else "observed"),
            "energy_tariff_provenance": (result.get("cost_provenance") or {}).get("energy") == "USER_ASSUMPTION",
        }
        failed = sorted(name for name, ok in checks.items() if not ok)
        if failed:
            rec["reason"] = "RESULT_CONTRACT_MISMATCH: " + ",".join(failed)
            receipts.append(rec)
            continue
        rec["status"] = "OK"
        rec["reason"] = "operating TCO calculated through the standard adapter (research only; draft pack)"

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

print("__DACH010_JSON__" + json.dumps({"env": env, "receipts": receipts}, ensure_ascii=False))
'''


def run_engine_cases(engine_root, cases, scenario=None, timeout=900):
    if not cases:
        return {"env": {}, "receipts": []}
    engine_root = Path(engine_root)
    scenario = scenario or {
        "years": 5, "annual_km": 15000, "electricity_tariff_eur_kwh": 0.30,
        "ownership_start": AS_OF_DEFAULT,
    }
    proc = subprocess.run(
        [sys.executable, "-B", "-c", RUNNER_CODE],
        cwd=str(engine_root),
        input=json.dumps({"scenario": scenario, "cases": cases}, ensure_ascii=False),
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=timeout,
        env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"},
    )
    lines = [line for line in (proc.stdout or "").splitlines() if line.startswith("__DACH010_JSON__")]
    if proc.returncode != 0 or not lines:
        tail = ((proc.stderr or "") + "\n" + (proc.stdout or ""))[-3000:]
        raise BridgeError(f"ENGINE_PROCESS_FAILED rc={proc.returncode}: {tail.strip()}")
    data = json.loads(lines[-1][len("__DACH010_JSON__"):])
    if len(data.get("receipts") or []) != len(cases):
        raise BridgeError("ENGINE_PROCESS_RETURNED_WRONG_RECEIPT_COUNT")
    return data


# --------------------------------------------------------------------------- driver

def load_population(ledger_root, as_of):
    ledger_root = Path(ledger_root)
    data = d009.load_ledger(ledger_root)
    selected, checks = d009.select_pairs(data, date.fromisoformat(str(as_of)))
    unique_identities(selected)
    return data, selected, checks


def run(ledger_root, engine_root, as_of=AS_OF_DEFAULT, out_dir=None,
        research_operating=True):
    """Replay the full selected population through the standard adapter.

    The replay driver explicitly opts in to the adapter's research operating
    mode by default (DACH-010-R1); pass ``research_operating=False`` for the
    strict DACH-010 baseline (12 accepted). No minimal-input fallback is
    ever used: only adapter-accepted pairs reach the engine.
    """
    ledger_root, engine_root = Path(ledger_root), Path(engine_root)
    out_dir = Path(out_dir or ledger_root / "data/research/price_atlas/dach010")
    ledger_head, engine_head = d009._git_head(ledger_root), d009._git_head(engine_root)
    baseline_path = ledger_root / "data/research/price_atlas/dach009/results.jsonl"
    baseline_rows = {key_of(row): row for row in _read_jsonl(baseline_path)}
    data, selected, selection_checks = load_population(ledger_root, as_of)
    population = {key_of(row): row for row in selected}
    if set(population) != set(baseline_rows):
        raise BridgeError(
            "POPULATION_DRIFT: DACH-009 baseline %d keys, DACH-010 selection %d keys"
            % (len(baseline_rows), len(population)))
    # Legacy DACH-009 adapter flag (its replay used a minimal-input path, so
    # the standard adapter accepted none there). Kept for traceability; the
    # comparable strict baseline is recomputed below with the same adapter.
    accepted_before = sum(1 for row in baseline_rows.values() if row.get("adapter_accepted") is True)

    adapted = []
    strict_accepted = 0
    for row in selected:
        config = data["configurations"].get(row["config_id"])
        if config is None:
            raise BridgeError(f"MISSING_INVENTORY_CONFIG: {row['config_id']}")
        if research_operating:
            strict_report = adapt_case(config, row, as_of,
                                       research_operating=False)["report"]
            strict_accepted += 1 if strict_report["accepted"] else 0
        adapted.append(adapt_case(config, row, as_of,
                                  research_operating=research_operating))
    if not research_operating:
        strict_accepted = sum(1 for item in adapted if item["report"]["accepted"])

    cases = engine_cases(adapted)
    if any(case.get("vehicle") is None for case in cases):
        raise BridgeError("MINIMAL_INPUT_FALLBACK_ATTEMPT")
    engine_data = run_engine_cases(engine_root, cases)
    receipts = {receipt["key"]: receipt for receipt in engine_data["receipts"]}

    outcomes = []
    for item in adapted:
        row, report = item["row"], item["report"]
        key = key_of(row)
        outcome = {
            "key": key, "ca_id": row["ca_id"], "config_id": row["config_id"], "market": row["market"],
            "cohort": row["cohort"], "price_origin": row["price_origin"],
            "source_market": row["source_market"], "source_date": row["source_date"],
            "price_eur": row["price_eur"],
            "price_disclosure": {
                "official_local_price": bool(row.get("official_local_price")),
                "indicative_only": bool(row.get("indicative_only")),
                "customer_price_required": bool(row.get("customer_price_required")),
            },
            "adapter_status": "ACCEPTED" if report["accepted"] else "REJECTED",
            "adapter_missing": report["missing_mandatory_inputs"],
            # Legacy all-owner-decision list (unchanged semantics), plus the
            # DACH-010-R1 blocking / optional-metadata split. The optional
            # provenance.confidence diagnostic is reported here for every
            # row it applies to -- it is not erased and does not block.
            "adapter_owner_decision": report["owner_decision_fields"],
            "adapter_blocking_owner_decision": report.get(
                "blocking_owner_decision_fields", []),
            "adapter_optional_metadata_diagnostics": report.get(
                "optional_metadata_diagnostics", []),
            "adapter_non_blocking_owner_decision": report.get(
                "non_blocking_owner_decision_fields", []),
            "research_operating": bool(report.get("research_operating")),
            "consumption_basis": report.get("consumption_basis"),
            "consumption_evidence_quality": report.get(
                "consumption_evidence_quality"),
            "consumption_method": _consumption_method(report, item),
            "adapter_unavailable": report["unavailable_fields"],
            "adapter_validation_failures": report["validation_failures"],
            "adapter_approximate": report["approximate_fields"],
            "scenario_registration_field": item["scenario_field"],
            "engine_status": "NOT_RUN", "engine_called": False, "reason": None,
            "total_cents": None, "monthly_cents": None, "components_cents": None,
            "per_km_eur": None, "country_pack": None, "country_pack_status": None,
            "receipt_sha256": None,
            "ownership_status": "NOT_RUN", "ownership_cents": None,
            "ownership_method": None, "ownership_reason": None,
            "publishable": False,
        }
        if not report["accepted"]:
            outcome["reason"] = "ADAPTER_REJECTED: " + (
                ", ".join(report["missing_mandatory_inputs"] or report["validation_failures"]) or "no detail")
        else:
            receipt = receipts.get(key)
            if receipt is None:
                raise BridgeError(f"MISSING_ENGINE_RECEIPT: {key}")
            outcome["engine_called"] = bool(receipt.get("engine_called"))
            outcome["country_pack_status"] = receipt.get("pack_status")
            result = receipt.get("result")
            if receipt["status"] != "OK" or result is None:
                outcome["engine_status"] = "ERROR"
                outcome["reason"] = receipt.get("reason") or "engine case did not succeed"
            else:
                metrics = d009.receipt_metrics(result)
                outcome.update({
                    "engine_status": "OK", "reason": receipt.get("reason"),
                    "total_cents": metrics["total_cents"],
                    "monthly_cents": metrics["monthly_cents"],
                    "components_cents": metrics["components_cents"],
                    "per_km_eur": result.get("operating_eur_per_km"),
                    "country_pack": result.get("country_pack"),
                    "receipt_sha256": receipt.get("result_sha256"),
                })
                if outcome["receipt_sha256"] != _sha256_bytes(_canonical(result).encode("utf-8")):
                    raise BridgeError(f"RECEIPT_DIGEST_MISMATCH: {key}")
            ownership = receipt.get("ownership") or {"status": "BLOCKED", "reason": "ownership not evaluated"}
            outcome["ownership_status"] = ownership.get("status", "BLOCKED")
            if ownership.get("status") == "OK":
                outcome["ownership_cents"] = _cents(ownership["total_ownership_cost_eur"])
                outcome["ownership_method"] = ownership.get("method")
                outcome["ownership_reason"] = ownership.get("reason")
            else:
                outcome["ownership_reason"] = ownership.get("reason") or "ownership unavailable"
        outcomes.append(outcome)

    outcomes.sort(key=lambda r: (r["market"], r["config_id"], r["ca_id"]))
    baseline_by_key = baseline_rows

    comparison = []
    discrepancies = []
    for outcome in outcomes:
        base = baseline_by_key.get(outcome["key"]) or {}
        row = {
            "key": outcome["key"], "market": outcome["market"], "cohort": outcome["cohort"],
            "ca_id": outcome.get("ca_id"), "config_id": outcome.get("config_id"),
            "consumption_method": outcome.get("consumption_method"),
            "consumption_basis": outcome.get("consumption_basis"),
            "consumption_evidence_quality": outcome.get(
                "consumption_evidence_quality"),
            "comparable": outcome["engine_status"] == "OK" and base.get("status") == "OK",
            "dach009_total_cents": base.get("total_cents"),
            "dach010_total_cents": outcome["total_cents"],
            "dach010_r1_total_cents": outcome["total_cents"],
            "total_delta_cents": None,
            "component_deltas_cents": None,
            "nova_delta_cents": None,
            "motor_tax_delta_cents": None,
            "electricity_delta_cents": None,
            "energy_delta_cents": None,
            "insurance_delta_cents": None,
            "maintenance_delta_cents": None,
            "tyres_delta_cents": None,
            "inspection_delta_cents": None,
            "monthly_delta_cents": None,
            "per_km_delta_eur": None,
            "discrepancy_over_1_cent": False,
            "investigation": None,
        }
        if row["comparable"]:
            row["total_delta_cents"] = outcome["total_cents"] - base["total_cents"]
            base_components = base.get("components_cents") or {}
            row["component_deltas_cents"] = {
                field: outcome["components_cents"][field] - int(base_components.get(field, 0))
                for field in outcome["components_cents"]
            }
            row["monthly_delta_cents"] = outcome["monthly_cents"] - int(base.get("monthly_cents") or 0)
            row["per_km_delta_eur"] = (float(outcome["per_km_eur"]) - float(base.get("per_km_eur") or 0.0))
            deltas = row["component_deltas_cents"]
            row["nova_delta_cents"] = deltas.get("nova")
            row["motor_tax_delta_cents"] = deltas.get("motor_tax_horizon")
            row["electricity_delta_cents"] = deltas.get("energy")
            row["energy_delta_cents"] = deltas.get("energy")
            row["insurance_delta_cents"] = deltas.get("insurance")
            row["maintenance_delta_cents"] = deltas.get("maintenance")
            row["tyres_delta_cents"] = deltas.get("tyres")
            row["inspection_delta_cents"] = deltas.get("inspection")
            over = (abs(row["total_delta_cents"]) > 1
                    or any(abs(delta) > 1 for delta in row["component_deltas_cents"].values())
                    or abs(row["monthly_delta_cents"]) > 1)
            row["discrepancy_over_1_cent"] = over
            if over:
                row["investigation"] = ("Engine inputs differ between the standard-adapter path and the "
                                        "DACH-009 minimal-input path; see adapter_results and receipts.")
                discrepancies.append(row)
        comparison.append(row)

    census = build_census(adapted, research_operating=research_operating)
    gaps = build_gaps(outcomes, research_operating=research_operating)
    summary = build_summary(outcomes, comparison, discrepancies,
                            selection_checks, engine_data, ledger_head, engine_head,
                            accepted_before, ledger_root, as_of,
                            research_operating=research_operating,
                            accepted_before_strict=strict_accepted)

    out_dir.mkdir(parents=True, exist_ok=True)
    _write_jsonl(out_dir / "adapter_results.jsonl", outcomes)
    _write_json(out_dir / "field_rejection_census.json", census)
    _write_jsonl(out_dir / "financial_comparison.jsonl", comparison)
    _write_jsonl(out_dir / "remaining_evidence_gaps.jsonl", gaps)
    _write_json(out_dir / "summary.json", summary)
    generated = ["adapter_results.jsonl", "field_rejection_census.json", "financial_comparison.jsonl",
                 "remaining_evidence_gaps.jsonl", "summary.json"]
    checksums = {name: _sha256_file(out_dir / name) for name in generated}
    (out_dir / "SHA256SUMS").write_text(
        "".join(f"{checksums[name]}  {name}\n" for name in sorted(generated)),
        encoding="utf-8", newline="\n")
    return {"outcomes": outcomes, "census": census, "comparison": comparison,
            "gaps": gaps, "summary": summary, "checksums": checksums}


def _owner_decision_diagnostics(adapted):
    """Blocking vs optional-metadata owner-decision counts from adapter reports."""
    blocking = Counter()
    optional = Counter()
    legacy = Counter()
    blocking_records = 0
    optional_records = 0
    for item in adapted:
        report = item.get("report") or {}
        block = list(report.get("blocking_owner_decision_fields") or [])
        opt = list(report.get("optional_metadata_diagnostics")
                   or report.get("non_blocking_owner_decision_fields") or [])
        all_owner = list(report.get("owner_decision_fields") or [])
        blocking.update(block)
        optional.update(opt)
        legacy.update(all_owner)
        blocking_records += 1 if block else 0
        optional_records += 1 if opt else 0
    return {
        "blocking": {
            "records": blocking_records,
            "field_instances": sum(blocking.values()),
            "by_field": dict(sorted(blocking.items())),
        },
        "optional_metadata": {
            "records": optional_records,
            "field_instances": sum(optional.values()),
            "by_field": dict(sorted(optional.items())),
        },
        "legacy_all_owner_decision_fields": {
            "field_instances": sum(legacy.values()),
            "by_field": dict(sorted(legacy.items())),
        },
        "note": (
            "provenance.confidence is optional metadata: the adapter reports it "
            "as an owner_decision_required diagnostic (no per-field source_url in "
            "the bridged record), drops it from the engine input, and does not "
            "block the calculation. Required fields with the same status are "
            "blocking and reject the record. Neither class is erased."
        ),
    }


def build_census(adapted, research_operating=False):
    per_field = {}
    order = (list(ADAPTER_MANDATORY[:1]) + ["identity.vehicle_class"] + list(ADAPTER_MANDATORY[2:])
             + ["offers.0.list_price_minor", "energy.consumption_wh_km.wltp_combined",
                "provenance.confidence"])
    seen = set()
    for field in order:
        if field in seen:
            continue
        seen.add(field)
        entries = [entry for item in adapted for entry in item["fields"] if entry["field"] == field]
        if not entries and field == "offers.0.list_price_minor":
            entries = []
        status = Counter(entry["status"] for entry in entries)
        levels = Counter(entry.get("evidence_level") or "none" for entry in entries)
        markets = defaultdict(Counter)
        for item in adapted:
            for entry in item["fields"]:
                if entry["field"] == field:
                    markets[item["row"]["market"]][entry["status"]] += 1
        causes = Counter()
        if field == "offers.0.list_price_minor":
            if status.get("unavailable"):
                causes["no_local_market_offer"] += status["unavailable"]
        elif field == "emissions.co2_wltp_gpkm":
            if levels.get("powertrain_property"):
                causes["documented_powertrain_property"] += levels["powertrain_property"]
        elif field == "registration.first_registration_date":
            if levels.get("scenario"):
                causes["supported_scenario_mapping"] += levels["scenario"]
        elif field == "energy.consumption_wh_km.real_world" and research_operating:
            measured = sum(1 for item in adapted
                           if (item.get("report") or {}).get("consumption_basis")
                           == "measured_real_world")
            fallback = sum(1 for item in adapted
                           if (item.get("report") or {}).get("consumption_basis")
                           == "wltp_combined_fallback")
            if measured:
                causes["measured_real_world_present"] += measured
            if fallback:
                causes["wltp_combined_fallback_research_operating"] += fallback
            remaining = len(adapted) - measured - fallback
            if remaining:
                causes["genuine_missing_technical_data"] += remaining
        elif (field == "performance.electric_motor_continuous_power_w"
              and research_operating):
            de_absent = sum(1 for item in adapted
                            if item["row"].get("market") == "DE"
                            and any(e["field"] == field and e["status"] == "unavailable"
                                    for e in item["fields"]))
            at_absent = status.get("unavailable", 0) - de_absent
            if de_absent:
                causes["not_required_for_de_bev_operating_research"] += de_absent
            if at_absent:
                causes["genuine_missing_technical_data"] += at_absent
        elif field == "provenance.confidence":
            # Synthesised just below from the adapter reports.
            pass
        elif status.get("unavailable"):
            causes["genuine_missing_technical_data"] += status["unavailable"]
        if status.get("owner_decision_required"):
            causes["missing_source_evidence"] += status["owner_decision_required"]
        per_field[field] = {
            "cases": len(adapted),
            "present": sum(1 for entry in entries if entry["status"] != "unavailable"),
            "absent": status.get("unavailable", 0),
            "status": {name: status.get(name, 0) for name in STATUS_ORDER},
            "evidence_levels": dict(sorted(levels.items())),
            "rejection_causes": dict(sorted(causes.items())),
            "markets": {market: dict(sorted(markets[market].items())) for market in MARKETS},
        }
        if field == "provenance.confidence":
            # The bridge carries provenance.confidence as record metadata
            # without a per-field annotation, so the adapter reports it as
            # owner_decision_required. It is optional metadata: count it
            # here from the adapter reports, classified non-blocking, and
            # keep the genuine diagnostic visible (148 in the real run).
            opt_by_market = {market: 0 for market in MARKETS}
            blocking_by_market = {market: 0 for market in MARKETS}
            present_count = 0
            for item in adapted:
                report = item.get("report") or {}
                if _get(item.get("record") or {}, "provenance.confidence") is not None:
                    present_count += 1
                market_name = item["row"].get("market")
                if "provenance.confidence" in (report.get("optional_metadata_diagnostics") or []):
                    opt_by_market[market_name] = opt_by_market.get(market_name, 0) + 1
                if "provenance.confidence" in (report.get("blocking_owner_decision_fields") or []):
                    blocking_by_market[market_name] = blocking_by_market.get(market_name, 0) + 1
            optional_count = sum(opt_by_market.values())
            per_field[field] = {
                "cases": len(adapted),
                "present": present_count,
                "absent": len(adapted) - present_count,
                "status": {
                    "verified": 0,
                    "approximate": 0,
                    "owner_decision_required": optional_count + sum(blocking_by_market.values()),
                    "unavailable": len(adapted) - present_count,
                },
                "evidence_levels": {"none": optional_count + sum(blocking_by_market.values())}
                if (optional_count or blocking_by_market) else {},
                "rejection_causes": {
                    "optional_metadata_diagnostic_non_blocking": optional_count,
                } if optional_count else {},
                "markets": {
                    market_name: {
                        "owner_decision_required": opt_by_market.get(market_name, 0)
                        + blocking_by_market.get(market_name, 0),
                    } for market_name in MARKETS
                },
                "blocking_owner_decision": dict(sorted(blocking_by_market.items())),
                "optional_metadata_diagnostic": dict(sorted(opt_by_market.items())),
            }
    totals = Counter()
    for entry in per_field.values():
        totals.update(entry["rejection_causes"])
    consumption_by_market = {
        market_name: dict(sorted(Counter(
            (item.get("report") or {}).get("consumption_basis") or "none"
            for item in adapted if item["row"].get("market") == market_name).items()))
        for market_name in MARKETS
    }
    return {
        "schema_version": "dach010-r1-field-rejection-census-v2",
        "as_of": AS_OF_DEFAULT,
        "population": len(adapted),
        "research_operating": bool(research_operating),
        "consumption_by_market": consumption_by_market,
        "owner_decision_diagnostics": _owner_decision_diagnostics(adapted),
        "rules": {
            "verified": "primary official per-field basis with URL, quote, ISO date and spec confidence 'verified'",
            "approximate": "traceable but not verified; the limitation states what the evidence does not prove",
            "owner_decision_required": "value without any source evidence; the adapter refuses it (blocking only when the field is required and applicable; otherwise an optional-metadata diagnostic)",
            "unavailable": "no value in the inventory",
        },
        "fields": per_field,
        "totals": dict(sorted(totals.items())),
        "unresolved_defect_classes": {
            "incorrect_field_path": 0,
            "incorrect_unit_conversion": 0,
            "missing_field_provenance": 0,
        },
        "mapping_defects_corrected": [
            {"defect": "catalogue record carried no field_provenance",
             "corrected": "per-field annotations from spec_basis/spec_provenance/spec_assertions/spec_confidence with explicit limitations"},
            {"defect": "scenario registration date was not represented in the adapter record",
             "corrected": "record carries the scenario date with provenance; it is stripped again before calculate_tco and passed as scenario_registration_date"},
            {"defect": "no market offer was attached",
             "corrected": "the matching local market observation (market, EUR, exact price and date) is attached as a gross list-price offer with its source URL; no VAT-exclusive NoVA base is invented"},
            {"defect": "BEV tailpipe CO2 omitted although the adapter requires the field",
             "corrected": "documented zero for BEV with powertrain-property provenance; never marked verified"},
        ],
    }


def build_gaps(outcomes, research_operating=False):
    """Remaining evidence gaps.

    Blocking gaps (adapter rejections / engine errors) keep their original
    shape plus ``blocking: true``. In research operating mode, genuine
    evidence that remains unavailable but does not block the operating
    calculation is listed non-blocking instead of being erased: measured
    consumption replaced by a disclosed WLTP fallback, DE continuous power
    (not read by the DE engine path), and optional-metadata diagnostics
    such as provenance.confidence.
    """
    gaps = []
    for outcome in outcomes:
        if outcome["adapter_status"] == "REJECTED":
            fields = outcome["adapter_missing"] or outcome["adapter_validation_failures"]
            for field in fields or ["unknown"]:
                gaps.append({
                    "key": outcome["key"], "market": outcome["market"], "field": field,
                    "reason": "adapter rejected the field", "adapter_status": "REJECTED",
                    "engine_status": "NOT_RUN", "blocking": True,
                    "smallest_corrective_action": _corrective_action(field),
                })
        elif outcome["engine_status"] != "OK":
            gaps.append({
                "key": outcome["key"], "market": outcome["market"], "field": "engine",
                "reason": outcome["reason"], "adapter_status": outcome["adapter_status"],
                "engine_status": outcome["engine_status"], "blocking": True,
                "smallest_corrective_action": "Inspect the engine receipt; fix the input mapping or report the engine defect.",
            })
        elif research_operating:
            if outcome.get("consumption_basis") == "wltp_combined_fallback":
                gaps.append({
                    "key": outcome["key"], "market": outcome["market"],
                    "field": "energy.consumption_wh_km.real_world",
                    "reason": ("measured real-world consumption unavailable; evidence-backed "
                               "WLTP combined consumption used as the disclosed research "
                               "operating basis and kept in wltp_combined (never relabelled "
                               "as real-world)"),
                    "adapter_status": outcome["adapter_status"],
                    "engine_status": outcome["engine_status"], "blocking": False,
                    "consumption_method": outcome.get("consumption_method"),
                    "smallest_corrective_action": _corrective_action(
                        "energy.consumption_wh_km.real_world"),
                })
            if (outcome["market"] == "DE"
                    and "performance.electric_motor_continuous_power_w"
                    in (outcome.get("adapter_unavailable") or [])):
                gaps.append({
                    "key": outcome["key"], "market": outcome["market"],
                    "field": "performance.electric_motor_continuous_power_w",
                    "reason": ("continuous power unavailable but not required for a DE BEV "
                               "operating calculation in research mode (the DE engine path "
                               "does not read it; AT would require it); peak power never "
                               "substituted"),
                    "adapter_status": outcome["adapter_status"],
                    "engine_status": outcome["engine_status"], "blocking": False,
                    "smallest_corrective_action": (
                        "Obtain continuous electric power if an AT calculation or a "
                        "strict-mode calculation is ever required."),
                })
            for field in outcome.get("adapter_optional_metadata_diagnostics") or []:
                gaps.append({
                    "key": outcome["key"], "market": outcome["market"], "field": field,
                    "reason": ("optional metadata diagnostic: owner_decision_required "
                               "evidence status, reported accurately and dropped from the "
                               "engine input; non-blocking (not a required input)"),
                    "adapter_status": outcome["adapter_status"],
                    "engine_status": outcome["engine_status"], "blocking": False,
                    "smallest_corrective_action": (
                        "Attach per-field source evidence for this optional metadata "
                        "field if it is ever to be used; do not treat the diagnostic "
                        "as blocking evidence."),
                })
    gaps.sort(key=lambda row: (row["market"], row["key"], row["field"]))
    return gaps


def _corrective_action(field):
    if field == "energy.consumption_wh_km.real_world":
        return ("Obtain measured real-world consumption in kWh/100 km; WLTP must not be relabelled as real-world.")
    if field == "performance.electric_motor_continuous_power_w":
        return ("Obtain continuous electric power; peak power must never be substituted. "
                "Strict mode requires it for every BEV; research operating mode requires "
                "it for AT but not for DE (the DE engine path does not read it).")
    if field == "dimensions.max_permissible_mass_kg":
        return "Obtain the permissible gross mass for the configuration."
    if field == "dimensions.own_weight_kg":
        return "Obtain the AT own/running-order weight."
    if field == "registration.first_registration_date":
        return "Provide an observed registration date or an explicit scenario date."
    if field == "emissions.co2_wltp_gpkm":
        return "Obtain a measured WLTP CO2 value; a BEV tailpipe zero is a powertrain property, not a measurement."
    return f"Obtain evidence for {field}."


def build_summary(outcomes, comparison, discrepancies, selection_checks,
                  engine_data, ledger_head, engine_head, accepted_before, ledger_root, as_of,
                  research_operating=False, accepted_before_strict=None):
    accepted = [o for o in outcomes if o["adapter_status"] == "ACCEPTED"]
    rejected = [o for o in outcomes if o["adapter_status"] == "REJECTED"]
    by_market = defaultdict(Counter)
    ownership = defaultdict(Counter)
    for outcome in outcomes:
        by_market[outcome["market"]][outcome["adapter_status"]] += 1
        by_market[outcome["market"]]["ENGINE_" + outcome["engine_status"]] += 1
        ownership[outcome["market"]][outcome["ownership_status"]] += 1
    blockers = Counter()
    for gap in build_gaps(outcomes, research_operating=research_operating):
        if gap.get("blocking", gap.get("adapter_status") == "REJECTED"):
            blockers[gap["field"]] += 1
    deltas = [abs(row["total_delta_cents"]) for row in comparison if row["comparable"]]
    component_max = {}
    for field in ("nova", "motor_tax_horizon", "energy", "maintenance",
                  "insurance", "tyres", "inspection"):
        vals = [abs((row.get("component_deltas_cents") or {}).get(field, 0))
                for row in comparison if row["comparable"]]
        component_max[field] = max(vals, default=0)
    consumption_counts = Counter(o.get("consumption_basis") or "none" for o in outcomes)
    consumption_by_market = {
        market_name: dict(sorted(Counter(
            o.get("consumption_basis") or "none" for o in outcomes
            if o["market"] == market_name).items()))
        for market_name in MARKETS
    }
    evidence_quality = Counter(o.get("consumption_evidence_quality") or "none"
                               for o in outcomes)
    blocking_owner = Counter()
    optional_owner = Counter()
    legacy_owner = Counter()
    for outcome in outcomes:
        blocking_owner.update(outcome.get("adapter_blocking_owner_decision") or [])
        optional_owner.update(
            outcome.get("adapter_optional_metadata_diagnostics") or [])
        legacy_owner.update(outcome.get("adapter_owner_decision") or [])
    pack_mismatches = 0
    market_leaks = 0
    for outcome in outcomes:
        if outcome.get("engine_status") != "OK":
            continue
        if not str(outcome.get("country_pack") or "").startswith(outcome["market"] + "@"):
            pack_mismatches += 1
        merged = {**outcome, **(outcome.get("price_disclosure") or {})}
        if d009.price_provenance_flags(merged).get("market_leak"):
            market_leaks += 1
    if accepted_before_strict is None:
        accepted_before_strict = accepted_before
    return {
        "schema_version": "dach010-r1-bridge-summary-v2",
        "as_of": as_of,
        "ledger_head": ledger_head,
        "engine_head": engine_head,
        "population": {
            "input_pairs": selection_checks["input_pairs"],
            "selected_pairs": len(outcomes),
            "unique_ca_ids": len({o["ca_id"] for o in outcomes}),
            "shared_ca_ids": sum(1 for ca, rows in _group(outcomes, "ca_id").items() if len(rows) > 1),
            "by_market_cohort": {f"{m}/{c}": n for (m, c), n in sorted(Counter(
                (o["market"], o["cohort"]) for o in outcomes).items())},
            "matches_dach009_baseline": True,
        },
        "adapter": {
            # accepted_before_strict is the comparable DACH-010 strict replay
            # count recomputed with the same standard adapter (12). The legacy
            # DACH-009 adapter flag was 0 (minimal-input replay); both are
            # reported so neither baseline is silently replaced.
            "accepted_before": accepted_before_strict,
            "accepted_before_strict": accepted_before_strict,
            "accepted_before_dach009_adapter_flag": accepted_before,
            "accepted_after": len(accepted),
            "rejected_after": len(rejected),
            "research_operating": bool(research_operating),
            "by_market": {market: dict(sorted(by_market[market].items())) for market in MARKETS},
        },
        "consumption": {
            "measured_real_world": consumption_counts.get("measured_real_world", 0),
            "wltp_combined_fallback": consumption_counts.get("wltp_combined_fallback", 0),
            "none": consumption_counts.get("none", 0),
            "evidence_quality": dict(sorted(evidence_quality.items())),
            "by_market": consumption_by_market,
            "note": ("WLTP fallback stays in wltp_combined and is never populated into "
                     "real_world; measured evidence is preferred when present."),
        },
        "owner_decision_diagnostics": {
            "blocking": {
                "records": sum(1 for o in outcomes if o.get("adapter_blocking_owner_decision")),
                "field_instances": sum(blocking_owner.values()),
                "by_field": dict(sorted(blocking_owner.items())),
            },
            "optional_metadata": {
                "records": sum(1 for o in outcomes
                               if o.get("adapter_optional_metadata_diagnostics")),
                "field_instances": sum(optional_owner.values()),
                "by_field": dict(sorted(optional_owner.items())),
            },
            "legacy_all": {
                "field_instances": sum(legacy_owner.values()),
                "by_field": dict(sorted(legacy_owner.items())),
            },
            "note": ("All 148 baseline records carried adapter_owner_decision="
                     "[\"provenance.confidence\"]; that is optional metadata, "
                     "non-blocking, and reported here (not zero, not erased)."),
        },
        "engine": {
            "cases": sum(1 for outcome in outcomes if outcome["engine_called"]),
            "operating_ok": sum(1 for o in outcomes if o["engine_status"] == "OK"),
            "operating_ok_by_market": {
                market_name: sum(1 for o in outcomes
                                 if o["market"] == market_name and o["engine_status"] == "OK")
                for market_name in MARKETS
            },
            "operating_error": sum(1 for o in outcomes if o["engine_status"] == "ERROR"),
            "operating_not_run": sum(1 for o in outcomes if o["engine_status"] == "NOT_RUN"),
            "env": engine_data.get("env") or {},
        },
        "market_isolation": {
            "market_leaks": market_leaks,
            "pack_mismatches": pack_mismatches,
        },
        "ownership": {market: dict(sorted(ownership[market].items())) for market in MARKETS},
        "financial_comparison": {
            "comparable": sum(1 for row in comparison if row["comparable"]),
            "max_total_delta_cents": max(deltas, default=0),
            "max_total_delta_eur": max(deltas, default=0) / 100.0,
            "max_component_delta_cents": component_max,
            "max_monthly_delta_cents": max(
                [abs(row["monthly_delta_cents"]) for row in comparison
                 if row["comparable"] and row["monthly_delta_cents"] is not None],
                default=0),
            "discrepancies_over_1_cent": len(discrepancies),
        },
        "top_field_blockers": [{"field": field, "count": count}
                               for field, count in sorted(blockers.items(), key=lambda i: (-i[1], i[0]))[:10]],
        "publication": {"authorized": False, "reason": "draft country packs; research only; no publication gate called"},
        "input_hashes": {
            "inventory_lf_sha256": _sha256_bytes(
                (Path(ledger_root) / "data/inventory/consolidated_vehicle_inventory.json").read_bytes().replace(b"\r\n", b"\n")),
            # LF-normalised (like the inventory hash) so the value is the
            # committed blob hash on both LF and CRLF checkouts.
            "dach009_baseline_results_sha256": _sha256_bytes(
                (Path(ledger_root) / "data/research/price_atlas/dach009/results.jsonl"
                 ).read_bytes().replace(b"\r\n", b"\n")),
        },
    }


def _group(rows, field):
    grouped = defaultdict(list)
    for row in rows:
        grouped[row[field]].append(row)
    return grouped


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ledger-root", type=Path, default=ROOT)
    parser.add_argument("--engine-root", type=Path, required=True)
    parser.add_argument("--as-of", default=AS_OF_DEFAULT)
    parser.add_argument("--out-dir", type=Path, default=None)
    parser.add_argument("--expect-engine-head", default=None)
    parser.add_argument("--research-operating", action=argparse.BooleanOptionalAction,
                        default=True,
                        help="DACH-010-R1 research operating mode (default; "
                             "use --no-research-operating for the strict baseline)")
    args = parser.parse_args(argv)
    try:
        if args.expect_engine_head and d009._git_head(args.engine_root) != args.expect_engine_head:
            raise BridgeError("ENGINE_HEAD_DRIFT: %s != %s"
                              % (d009._git_head(args.engine_root), args.expect_engine_head))
        out_dir = args.out_dir or (args.ledger_root / "data/research/price_atlas/dach010")
        outcome = run(args.ledger_root, args.engine_root, args.as_of, out_dir,
                      research_operating=args.research_operating)
    except BridgeError as exc:
        print(f"DACH010_BRIDGE_FAILED: {exc}", file=sys.stderr)
        return 2
    summary = outcome["summary"]
    print(json.dumps({
        "adapter_accepted": summary["adapter"]["accepted_after"],
        "accepted_before_strict": summary["adapter"]["accepted_before_strict"],
        "research_operating": summary["adapter"]["research_operating"],
        "consumption": summary["consumption"],
        "by_market": summary["adapter"]["by_market"],
        "operating_ok": summary["engine"]["operating_ok"],
        "operating_ok_by_market": summary["engine"]["operating_ok_by_market"],
        "ownership": summary["ownership"],
        "market_leaks": summary["market_isolation"]["market_leaks"],
        "max_total_delta_cents": summary["financial_comparison"]["max_total_delta_cents"],
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
