"""Thin stdlib HTTP bridge between the CarAutopsy web app and the Python engine.

This service runs on the private Ubuntu runner VM. It never mutates the
catalogue, country packs or publication artifacts; it only reads them and
returns structured engine results. The Next.js application calls it through
CARAUTOPSY_ENGINE_URL.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import os
import json
import math
import re
import subprocess
import sys
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from tco_adapter import adapt_record  # noqa: E402
from tco_engine import calculate_tco, load_country_config, publication_metadata  # noqa: E402
from engine.report import modes as report_modes  # noqa: E402
from engine.report.assemble import finalize, vehicle_from_tco  # noqa: E402
from engine.report.render_html import render_html  # noqa: E402
from engine.report import validate as report_validate  # noqa: E402
from engine.finance import cash_purchase, lease, loan, vehicle_from_finance  # noqa: E402
from engine.market_offer import eligible_offer_index, market_orderability, offer_evidence  # noqa: E402
from engine import registration  # noqa: E402
from engine.comparison import compare as compare_scenarios  # noqa: E402
from engine.assumptions import apply_assumptions, display_costs, resale_from_percent  # noqa: E402
from engine.temporal import year_applicability, year_group, year_groups  # noqa: E402

VARIANT_DIR = ROOT / "catalog" / "variants"
ALLOWED_ORIGINS = {"http://localhost:3000", "http://127.0.0.1:3000"}
MAX_REQUEST_BYTES = 1_000_000
COUNTRY_DEFAULT = "AT"
SUPPORTED_COUNTRIES = {"AT", "DE"}
MAX_ANNUAL_KM = 1_000_000
MAX_YEARS = 50
MIN_YEARS = 1
MIN_ANNUAL_KM = 1

_CATALOG_LOCK = threading.Lock()


def _load_catalogue() -> tuple[list[dict[str, Any]], str, list[str]]:
    records: list[dict[str, Any]] = []
    seen: set[str] = set()
    errors: list[str] = []
    for path in sorted(VARIANT_DIR.glob("*.json")):
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"{path.name}: {exc}")
            continue
        if not isinstance(record, dict) or not isinstance(record.get("variant_id"), str):
            errors.append(f"{path.name}: missing or invalid variant_id")
            continue
        variant_id = record["variant_id"]
        if variant_id in seen:
            errors.append(f"duplicate variant_id: {variant_id}")
            continue
        seen.add(variant_id)
        records.append(record)
    # Content-sensitive revision: canonicalise every accepted record (sorted
    # keys, compact separators, stable record order) so that any change to
    # prices, weights, power, energy, identity or provenance invalidates the
    # revision, while whitespace or JSON key ordering alone does not.
    canonical = json.dumps(
        sorted(records, key=lambda r: r.get("variant_id", "")),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    revision = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]
    return records, revision, errors


_accepted_variants, _accepted_revision, _load_errors = _load_catalogue()
VARIANTS: list[dict[str, Any]] = list(_accepted_variants)
CATALOG_REVISION: str = _accepted_revision


def reload_catalogue() -> dict[str, Any]:
    global VARIANTS, CATALOG_REVISION, _accepted_variants, _accepted_revision, _load_errors
    with _CATALOG_LOCK:
        records, revision, errors = _load_catalogue()
        if errors:
            return {"status": "rejected", "errors": errors, "revision": CATALOG_REVISION, "count": len(VARIANTS)}
        _accepted_variants = records
        _accepted_revision = revision
        VARIANTS = list(records)
        CATALOG_REVISION = revision
        _load_errors = []
        return {"status": "accepted", "revision": revision, "count": len(records)}

# Resolve the latest FIRST100 ledger through its own supersession metadata.
RESEARCH_COVERAGE: dict[str, Any] = {}
RESEARCH_LEDGER_PATH: Path | None = None
ledger_files = list((ROOT / "data/research/first100").glob("first100_family_ledger_*.json"))
ledgers: list[tuple[Path, dict[str, Any]]] = []
for candidate in ledger_files:
    try:
        ledgers.append((candidate, json.loads(candidate.read_text(encoding="utf-8"))))
    except (OSError, json.JSONDecodeError):
        continue
superseded_ids = {str(item[1].get("supersedes", {}).get("ledger_id")) for item in ledgers if isinstance(item[1].get("supersedes"), dict)}
latest = None
for path, data in ledgers:
    if str(data.get("ledger_id")) not in superseded_ids:
        latest = (path, data)
        break
if latest is None and ledgers:
    latest = ledgers[-1]
if latest is not None:
    RESEARCH_LEDGER_PATH = latest[0]
    RESEARCH_COVERAGE = latest[1].get("counts", {}) if isinstance(latest[1], dict) else {}

ENGINE_COMMIT = subprocess.check_output(
    ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, stderr=subprocess.DEVNULL
).strip()
ENGINE_VERSION = json.loads((ROOT / "tco-contract.json").read_text(encoding="utf-8"))["engine_version"]

_COUNTRY_CACHE: dict[str, tuple[Any, Any, Any]] = {}


def country_config(country: str | None) -> tuple[Any, Any, Any]:
    code = (country or COUNTRY_DEFAULT).upper()
    if code not in SUPPORTED_COUNTRIES:
        raise ValueError(f"unsupported country code: {code}")
    if code not in _COUNTRY_CACHE:
        _COUNTRY_CACHE[code] = load_country_config(ROOT, code)
    return _COUNTRY_CACHE[code]


_INTERNAL_REF = re.compile(r"^\s*(?:atlas|catalog|candidate|curated|eurotax):", re.IGNORECASE)


def _public_refs(value: Any) -> Any:
    """Drop internal provenance references from anything sent to a client."""
    if isinstance(value, dict):
        return {key: _public_refs(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_public_refs(item) for item in value
                if not (isinstance(item, str) and _INTERNAL_REF.match(item))]
    if isinstance(value, str) and _INTERNAL_REF.match(value):
        return None
    return value


def _json(handler: BaseHTTPRequestHandler, status: int, payload: Any) -> None:
    body = json.dumps(_public_refs(payload), ensure_ascii=False, sort_keys=True).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    origin = handler.headers.get("Origin")
    if origin in ALLOWED_ORIGINS:
        handler.send_header("Access-Control-Allow-Origin", origin)
    handler.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
    handler.send_header("Access-Control-Allow-Headers", "Content-Type")
    handler.end_headers()
    handler.wfile.write(body)


def _read_body(handler: BaseHTTPRequestHandler) -> dict[str, Any]:
    length = int(handler.headers.get("Content-Length", "0"))
    if length < 0 or length > MAX_REQUEST_BYTES:
        raise ValueError("request body too large")
    if length <= 0:
        return {}
    raw = handler.rfile.read(length)
    try:
        parsed = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid JSON body: {exc}") from exc
    if not isinstance(parsed, dict):
        raise ValueError("request body must be a JSON object")
    return parsed


def _variant_by_id(variant_id: str) -> dict[str, Any] | None:
    for record in VARIANTS:
        if record.get("variant_id") == variant_id:
            return record
    return None


def _adapted(record: dict[str, Any], country: str | None = None) -> dict[str, Any]:
    return adapt_record(record, country)


def _customer_record(record: dict[str, Any]) -> dict[str, Any]:
    projected = copy.deepcopy(record)
    projected.pop("field_provenance", None)
    extensions = projected.get("extensions")
    if isinstance(extensions, dict):
        quarantine = extensions.pop("quarantine", None)
        projected["restricted"] = bool(quarantine)
    provenance = projected.get("provenance")
    if isinstance(provenance, dict):
        provenance.pop("sources", None)
    return projected


def _vehicle_summary(record: dict[str, Any], country: str | None = None) -> dict[str, Any]:
    """Exact vehicle summary consumed by the recovered single-car handoff (PR #340).

    Identity fields are never inferred from a different record or market; the
    market-specific offer list and adaptation status are reported as-is.
    """
    identity = record.get("identity") or {}
    adapted = _adapted(record, country)
    price = record.get("price") if isinstance(record.get("price"), dict) else {}
    offers = record.get("offers") if isinstance(record.get("offers"), list) else []
    return {
        "variant_id": record.get("variant_id"),
        "make": identity.get("make"),
        "model": identity.get("model"),
        "variant_name": identity.get("variant_name") or identity.get("variant"),
        "generation": identity.get("generation"),
        "model_year_from": identity.get("model_year_from"),
        "model_year_to": identity.get("model_year_to"),
        "powertrain": identity.get("powertrain"),
        "vehicle_class": identity.get("vehicle_class"),
        "body_style": identity.get("body_style"),
        "price_tier": price.get("price_tier") or record.get("price_tier"),
        "offers": offers,
        "accepted": adapted["accepted"],
        "missing_mandatory_inputs": adapted["missing_mandatory_inputs"],
        "approximate_fields": adapted["approximate_fields"],
        "unavailable_fields": adapted["unavailable_fields"],
        "owner_decision_fields": adapted["owner_decision_fields"],
        "validation_failures": adapted["validation_failures"],
        "quarantined": bool((record.get("extensions") or {}).get("quarantine")),
    }


def _search_variants(query: str, make: str, model: str, year: str, powertrain: str, body_style: str = "") -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for record in VARIANTS:
        identity = record.get("identity") or {}
        if make and str(identity.get("make") or "").lower() != make.lower():
            continue
        if model and str(identity.get("model") or "").lower() != model.lower():
            continue
        if powertrain and str(identity.get("powertrain") or "").lower() != powertrain.lower():
            continue
        if body_style and str(identity.get("body_style") or "").lower() != body_style.lower():
            continue
        applicability = group = None
        if year:
            try:
                target = int(year)
            except ValueError:
                continue
            group = year_group(identity, target)
            if group == "excluded":
                continue
            applicability = None if group in ("unknown", "model_year") else year_applicability(identity, target)
        if query:
            haystack = " ".join(str(identity.get(k) or "") for k in
                                ("make", "model", "variant_name", "generation")).lower()
            if query.lower() not in haystack and query.lower() not in str(record.get("variant_id") or "").lower():
                continue
        adapted = _adapted(record)
        price = record.get("price") if isinstance(record.get("price"), dict) else {}
        offers = record.get("offers") if isinstance(record.get("offers"), list) else []
        out.append({
            "variant_id": record.get("variant_id"),
            "make": identity.get("make"),
            "model": identity.get("model"),
            "variant_name": identity.get("variant_name") or identity.get("variant"),
            "generation": identity.get("generation"),
            "model_year_from": identity.get("model_year_from"),
            "model_year_to": identity.get("model_year_to"),
            "year_applicability": applicability,
            "year_group": group,
            "year_groups": year_groups(identity),
            "orderability": market_orderability(record),
            "powertrain": identity.get("powertrain"),
            "vehicle_class": identity.get("vehicle_class"),
            "body_style": identity.get("body_style"),
            "price_tier": price.get("price_tier") or record.get("price_tier"),
            "offers": offers,
            "accepted": adapted["accepted"],
            "missing_mandatory_inputs": adapted["missing_mandatory_inputs"],
            "approximate_fields": adapted["approximate_fields"],
            "unavailable_fields": adapted["unavailable_fields"],
            "owner_decision_fields": adapted["owner_decision_fields"],
            "validation_failures": adapted["validation_failures"],
            "quarantined": bool((record.get("extensions") or {}).get("quarantine")),
        })
    out.sort(key=lambda item: (item.get("year_group") == "possible", not item.get("accepted", False),
                               str(item.get("variant_id") or "")))
    return out


def _year_projection(payload: dict[str, Any]) -> dict[str, Any]:
    """Year groups for picker records the catalogue does not hold (ledger rows)."""
    records = payload.get("records")
    if not isinstance(records, list) or len(records) > 20000:
        raise ValueError("records must be a list")
    return {"projection": {str(item.get("id")): year_groups(item) for item in records if isinstance(item, dict)}}


def _vehicle_page(items: list[dict[str, Any]], limit: int, offset: int, unknown_offset: int = 0) -> dict[str, Any]:
    """Page year matches and year-unknown records separately; they never mix."""
    matched = [item for item in items if item.get("year_group") != "unknown"]
    unknown = [item for item in items if item.get("year_group") == "unknown"]
    return {
        "items": matched[offset:offset + limit], "total": len(matched), "offset": offset, "limit": limit,
        "match_total": sum(1 for item in matched if item.get("year_group") == "match"),
        "model_year_total": sum(1 for item in matched if item.get("year_group") == "model_year"),
        "possible_total": sum(1 for item in matched if item.get("year_group") == "possible"),
        "year_unknown": {"items": unknown[unknown_offset:unknown_offset + limit], "total": len(unknown),
                         "offset": unknown_offset, "limit": limit},
    }


def _coverage() -> dict[str, Any]:
    adapted = [_adapted(r) for r in VARIANTS]
    accepted = [a for a in adapted if a["accepted"]]
    rejected = [a for a in adapted if not a["accepted"]]
    taxes, _, _ = country_config(COUNTRY_DEFAULT)
    return {
        "catalog_variant_count": len(VARIANTS),
        "accepted_count": len(accepted),
        "rejected_count": len(rejected),
        "accepted_ids": [a["variant_id"] for a in accepted],
        "rejected": [
            {
                "variant_id": a["variant_id"],
                "missing_mandatory_inputs": a["missing_mandatory_inputs"],
                "validation_failures": a["validation_failures"],
                "approximate_fields": a["approximate_fields"],
                "unavailable_fields": a["unavailable_fields"],
                "owner_decision_fields": a["owner_decision_fields"],
            }
            for a in rejected
        ],
        "engine_version": ENGINE_VERSION,
        "engine_commit": ENGINE_COMMIT,
        "catalog_revision": CATALOG_REVISION,
        "country_pack": publication_metadata(taxes, COUNTRY_DEFAULT)["country_pack"],
        "country_pack_status": taxes.get("status"),
        "research_coverage": {
            "families_researched": RESEARCH_COVERAGE.get("families_researched"),
            "families_verified": RESEARCH_COVERAGE.get("families_verified"),
            "families_tco_ready": RESEARCH_COVERAGE.get("families_tco_ready"),
            "distinct_families_observed": RESEARCH_COVERAGE.get("distinct_families_observed"),
            "roster_size": RESEARCH_COVERAGE.get("roster_size"),
            "note": "FIRST100 ledger; no family is verified or TCO-ready until mandatory fields are accepted.",
        },
    }


def _validate_scenario_bounds(payload: dict[str, Any]) -> None:
    annual_km = payload.get("annual_km")
    if annual_km is not None:
        if isinstance(annual_km, bool):
            raise ValueError("annual_km must be a whole number")
        if isinstance(annual_km, float) and not annual_km.is_integer():
            raise ValueError("annual_km must be a whole number")
        if isinstance(annual_km, str):
            try:
                parsed = float(annual_km)
            except ValueError as exc:
                raise ValueError("annual_km must be a whole number") from exc
            if not parsed.is_integer():
                raise ValueError("annual_km must be a whole number")
        try:
            value = int(annual_km)
        except (TypeError, ValueError) as exc:
            raise ValueError("annual_km must be a whole number") from exc
        if value < MIN_ANNUAL_KM or value > MAX_ANNUAL_KM:
            raise ValueError(f"annual_km must be between {MIN_ANNUAL_KM} and {MAX_ANNUAL_KM}")
    years = payload.get("years")
    if years is not None:
        if isinstance(years, bool):
            raise ValueError("years must be a whole number")
        if isinstance(years, float) and not years.is_integer():
            raise ValueError("years must be a whole number")
        if isinstance(years, str):
            try:
                parsed = float(years)
            except ValueError as exc:
                raise ValueError("years must be a whole number") from exc
            if not parsed.is_integer():
                raise ValueError("years must be a whole number")
        try:
            value = int(years)
        except (TypeError, ValueError) as exc:
            raise ValueError("years must be a whole number") from exc
        if value < MIN_YEARS or value > MAX_YEARS:
            raise ValueError(f"years must be between {MIN_YEARS} and {MAX_YEARS}")
    ownership_start = payload.get("ownership_start")
    if ownership_start is not None and ownership_start != "":
        try:
            from datetime import date

            date.fromisoformat(str(ownership_start)[:10])
        except ValueError as exc:
            raise ValueError("ownership_start must be an ISO date") from exc


def _bind_registration(record: dict[str, Any], tco_input: dict[str, Any], payload: dict[str, Any]):
    """Return ``(tco_input, context, scenario_date)`` under the one date contract."""
    context = registration.resolve(record, payload)
    # resolve() already enforced hypothetical mode for an observed vehicle.
    if context["basis"] != "customer_assumption":
        return tco_input, context, None
    bound = {key: value for key, value in tco_input.items() if key != "registration"}
    return bound, context, context["first_registration_date"]


def _calculate_scenario(payload: dict[str, Any]) -> dict[str, Any]:
    payload = apply_assumptions(payload)
    _validate_scenario_bounds(payload)
    country = str(payload.get("country") or COUNTRY_DEFAULT).upper()
    taxes, defaults0, inspections = country_config(country)
    variant_id = payload.get("variant_id")
    if not isinstance(variant_id, str) or not variant_id.strip():
        raise ValueError("variant_id is required")
    record = _variant_by_id(variant_id)
    if record is None:
        raise ValueError(f"unknown variant_id: {variant_id}")
    adapted = _adapted(record, country)
    if not adapted["accepted"]:
        raise ValueError("vehicle is not calculation-ready: " + ", ".join(adapted["missing_mandatory_inputs"]))
    tco_input = adapted["tco_input"]
    defaults = copy.deepcopy(defaults0)
    if payload.get("annual_km") is not None:
        defaults["annual_km_default"] = int(payload["annual_km"])
    if payload.get("years") is not None:
        defaults["horizon_years_default"] = int(payload["years"])
    if payload.get("electricity_tariff") is not None:
        defaults.setdefault("electricity", {})["default_tariff_eur_kwh"] = float(payload["electricity_tariff"])
    if payload.get("phev_electric_share") is not None:
        defaults["phev_electric_share"] = float(payload["phev_electric_share"])
    tco_input, context, scenario_registration_date = _bind_registration(record, tco_input, payload)
    ownership_start = context["ownership_start"]
    result = calculate_tco(
        tco_input,
        taxes,
        defaults,
        inspections,
        allow_draft=True,
        country=country,
        ownership_start=ownership_start,
        scenario_registration_date=scenario_registration_date,
    )
    scenario_identity = {
        "canonical_vehicle": {"variant_id": variant_id, "market": country},
        "catalogue_revision": CATALOG_REVISION,
        "engine_version": ENGINE_VERSION,
        "engine_commit": ENGINE_COMMIT,
        "country": country,
        "country_pack_status": taxes.get("status"),
        "registration_context": context,
        "ownership_start": ownership_start,
        "years": int(defaults.get("horizon_years_default") or 0),
        "annual_km": int(defaults.get("annual_km_default") or 0),
        "electricity_tariff": defaults.get("electricity", {}).get("default_tariff_eur_kwh"),
        "phev_electric_share": defaults.get("phev_electric_share"),
        "purchase_price": (tco_input.get("offers") or [{}])[0].get("purchase_price_excl_vat_eur") if isinstance(tco_input, dict) else None,
        "list_price_minor": (tco_input.get("offers") or [{}])[0].get("list_price_minor") if isinstance(tco_input, dict) else None,
        "currency": (tco_input.get("offers") or [{}])[0].get("currency") if isinstance(tco_input, dict) else None,
        "defaults": defaults,
        "adapted_provenance": sorted({p.get("source_url") for p in (adapted.get("provenance") or []) if isinstance(p, dict) and p.get("source_url")}),
    }
    import hashlib as _hl
    from scripts.tco_publication import canonical_bytes as _cb
    scenario_id = "SCN-" + _hl.sha256(_cb(scenario_identity)).hexdigest()[:16]
    return {
        "scenario_id": scenario_id,
        "variant_id": result.get("variant_id"),
        "adapter": {
            "accepted": adapted["accepted"],
            "mapped_fields": adapted["mapped_fields"],
            "approximate_fields": adapted["approximate_fields"],
            "provenance": adapted["provenance"],
        },
        "tco": result,
        "display": display_costs(result.get("total_5y_eur"), None, payload.get("annual_km") or 15000,
                                 payload.get("years") or 5),
        "offer_evidence": offer_evidence(record, country),
        "engine_version": ENGINE_VERSION,
        "country_pack": result.get("country_pack"),
        "country_pack_status": taxes.get("status"),
    }


def _finance(payload: dict[str, Any]) -> dict[str, Any]:
    payload = apply_assumptions(payload)
    kind = str(payload.get("type") or "cash").lower()
    horizon = 48 if payload.get("horizon_months") is None else int(payload["horizon_months"])
    discount = int(payload.get("discount_rate_bp") or 0)
    if "tco_horizon_months" in payload and int(payload["tco_horizon_months"]) != horizon:
        raise ValueError("finance horizon conflicts with the TCO scenario")
    variant_id = payload.get("variant_id")
    record = _variant_by_id(variant_id) if variant_id else None
    if variant_id is not None and record is None:
        raise ValueError(f"unknown variant_id: {variant_id}")
    if payload.get("tco_vehicle_id") is not None and variant_id is not None:
        if str(payload["tco_vehicle_id"]) != str(variant_id):
            raise ValueError("finance vehicle identity conflicts with the TCO scenario")
    # Bind operating costs to the independently calculated TCO result when a variant is present.
    computed_operating_cents = None
    if record is not None:
        try:
            country = str(payload.get("country") or COUNTRY_DEFAULT).upper()
            taxes, defaults0, inspections = country_config(country)
            annual_km = int(payload.get("annual_km") or defaults0.get("annual_km_default") or 15000)
            # The operating total must cover exactly the finance horizon: the
            # horizon (not the country default) decides the length of the TCO
            # scenario (PR #321 re-audit finding 4). An explicit ``years`` must
            # agree with it.
            if payload.get("years") is not None:
                years = int(payload["years"])
                if years * 12 != horizon:
                    raise ValueError("finance horizon conflicts with the TCO scenario")
            else:
                if horizon % 12 != 0:
                    raise ValueError("finance horizon must be a whole number of years to bind TCO operating costs")
                years = horizon // 12
            defaults = copy.deepcopy(defaults0)
            defaults["annual_km_default"] = annual_km
            defaults["horizon_years_default"] = years
            if payload.get("electricity_tariff") is not None:
                defaults.setdefault("electricity", {})["default_tariff_eur_kwh"] = float(payload["electricity_tariff"])
            if payload.get("phev_electric_share") is not None:
                defaults["phev_electric_share"] = float(payload["phev_electric_share"])
            adapted = _adapted(record, country)
            if not adapted["accepted"]:
                raise ValueError("vehicle is not calculation-ready")
            tco_input, context, scenario_registration_date = _bind_registration(record, adapted["tco_input"], payload)
            ownership_start = context["ownership_start"]
            tco_result = calculate_tco(tco_input, taxes, defaults, inspections, allow_draft=True, country=country, ownership_start=ownership_start, scenario_registration_date=scenario_registration_date)
            if tco_result.get("total_5y_eur") is None:
                raise ValueError("required operating costs are missing")
            computed_operating_cents = int(round(float(tco_result["total_5y_eur"]) * 100))
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError(f"could not calculate operating costs: {exc}") from exc
    if computed_operating_cents is not None:
        if payload.get("operating_cents") is not None and int(payload["operating_cents"]) != computed_operating_cents:
            raise ValueError("finance operating costs conflict with the TCO scenario")
        payload = dict(payload, operating_cents=computed_operating_cents)
    elif payload.get("operating_cents") is None:
        raise ValueError("operating_cents is required")
    # Derive the acquisition price from the variant offer instead of trusting
    # caller input. Gross (VAT-inclusive list) and net (VAT-exclusive) prices
    # are validated separately, according to the selected acquisition basis
    # (PR #321 re-audit finding 3): the net price is required only for a net
    # basis, and the price driving the selected basis must be positive,
    # finite and well-formed.
    if record is not None:
        offers = record.get("offers") if isinstance(record.get("offers"), list) else []
        requested_country = str(payload.get("country") or COUNTRY_DEFAULT).upper()
        offer_index = eligible_offer_index(record, requested_country)
        if offer_index is None:
            raise ValueError(f"no offer for requested country {requested_country}")
        offer = offers[offer_index]
        basis = str(payload.get("acquisition_basis") or "gross").lower()
        if basis in ("net", "net_vat_eligible", "business_vat_eligible"):
            raw_net = offer.get("purchase_price_excl_vat_eur")
            if raw_net is None:
                raise ValueError(f"net acquisition price is required for acquisition basis {basis!r}")
            if isinstance(raw_net, bool) or not isinstance(raw_net, (int, float, str)):
                raise ValueError("net acquisition price must be a number of euros (VAT-exclusive)")
            try:
                net_val = float(raw_net)
            except (TypeError, ValueError) as exc:
                raise ValueError("net acquisition price must be a number of euros (VAT-exclusive)") from exc
            if not math.isfinite(net_val) or net_val <= 0:
                raise ValueError("net acquisition price must be positive and finite")
            # Sub-cent precision is not a well-formed euro price: refuse it
            # instead of silently rounding (PR #321 approval observation 3).
            # The tolerance absorbs float representation error only.
            net_cents = net_val * 100
            if abs(net_cents - round(net_cents)) > 1e-6:
                raise ValueError("net acquisition price must be a whole number of cents (VAT-exclusive)")
            payload = dict(payload, cash_price_cents=int(round(net_cents)))
        elif basis == "gross":
            gross_cents = offer.get("list_price_minor")
            if gross_cents is None:
                raise ValueError("gross list price is required for private acquisition")
            if isinstance(gross_cents, bool) or not isinstance(gross_cents, (int, float, str)):
                raise ValueError("gross list price must be a whole number of minor units (VAT-inclusive)")
            try:
                gross_val = float(gross_cents)
            except (TypeError, ValueError) as exc:
                raise ValueError("gross list price must be a whole number of minor units (VAT-inclusive)") from exc
            if not math.isfinite(gross_val) or gross_val <= 0 or gross_val != int(gross_val):
                raise ValueError("gross list price must be positive whole minor units (VAT-inclusive)")
            payload = dict(payload, cash_price_cents=int(gross_val))
        else:
            raise ValueError(f"unsupported acquisition basis: {basis!r}")
    if payload.get("tco_operating_cents") is not None and payload.get("operating_cents") is not None:
        if int(payload["tco_operating_cents"]) != int(payload.get("operating_cents")):
            raise ValueError("finance operating costs conflict with the TCO scenario")
    identity = payload.get("identity") or {"make": "Scenario", "model": "Scenario", "variant_name": None, "variant_id": None}
    if record is not None:
        identity = {
            "make": (record.get("identity") or {}).get("make"),
            "model": (record.get("identity") or {}).get("model"),
            "variant_name": (record.get("identity") or {}).get("variant_name") or (record.get("identity") or {}).get("variant"),
            "variant_id": record.get("variant_id"),
        }
    if payload.get("cash_price_cents") is None:
        raise ValueError("cash_price_cents is required")
    if payload.get("residual_pct") is not None:
        payload = dict(payload, resale_cents=resale_from_percent(int(payload["cash_price_cents"]), payload["residual_pct"]))
    if kind == "cash":
        result = cash_purchase(
            cash_price_cents=int(payload["cash_price_cents"]),
            resale_cents=int(payload["resale_cents"]),
            horizon_months=horizon,
            fees_cents=int(payload.get("fees_cents") or 0),
            discount_rate_bp=discount,
            operating_cents=int(payload.get("operating_cents")),
        )
    elif kind == "loan":
        result = loan(
            cash_price_cents=int(payload["cash_price_cents"]),
            down_payment_cents=int(payload["down_payment_cents"]),
            nominal_rate_bp=int(payload["nominal_rate_bp"]),
            term_months=int(payload["term_months"]),
            resale_cents=int(payload["resale_cents"]),
            upfront_fees_cents=int(payload.get("upfront_fees_cents") or 0),
            horizon_months=horizon,
            discount_rate_bp=discount,
            operating_cents=int(payload.get("operating_cents")),
        )
    elif kind == "lease":
        result = lease(
            down_payment_cents=int(payload["down_payment_cents"]),
            monthly_rental_cents=int(payload["monthly_rental_cents"]),
            term_months=int(payload["term_months"]),
            nonrefundable_fees_cents=int(payload.get("nonrefundable_fees_cents") or 0),
            refundable_deposit_cents=int(payload.get("refundable_deposit_cents") or 0),
            km_allowance=int(payload["km_allowance"]),
            km_driven=int(payload["km_driven"]),
            excess_km_charge_per_km_cents=int(payload["excess_km_charge_per_km_cents"]),
            wear_charge_cents=int(payload.get("wear_charge_cents") or 0),
            horizon_months=horizon,
            discount_rate_bp=discount,
            operating_cents=int(payload.get("operating_cents")),
        )
    else:
        raise ValueError(f"unknown finance type: {kind}")
    operating = payload.get("operating_cents")
    years = int(payload.get("years") or max(1, horizon // 12))
    display = display_costs(None if operating is None else int(operating) / 100, result,
                            payload.get("annual_km") or int(payload.get("horizon_km") or 15000 * years) // years, years)
    vehicle = vehicle_from_finance(result, vehicle_id=str(payload.get("vehicle_id") or kind), identity=identity, mode="SYNTHETIC_SCENARIO", horizon_km=int(payload.get("horizon_km") or 15000 * horizon // 12))
    evidence = None
    if payload.get("variant_id"):
        evidence = offer_evidence(_variant_by_id(payload["variant_id"]),
                                  str(payload.get("country") or COUNTRY_DEFAULT).upper())
    return {"finance": {**result, "display": display}, "vehicle": vehicle, "engine_version": ENGINE_VERSION, "offer_evidence": evidence}


def _estimate_bev(payload: dict[str, Any]) -> dict[str, Any]:
    """Explicit synthetic M1 BEV scenario, separate from accepted catalogue calculations.

    Recovered from PR #345 (24d127b1d1d86d279e6cb857074ee564fe81bb1c) and
    adapted to the surviving engine on this lane. No catalogue record is
    altered or promoted: every input is a user assumption.
    """
    from datetime import date

    _validate_scenario_bounds(payload)
    country = str(payload.get("country", "")).upper()
    if country not in SUPPORTED_COUNTRIES:
        raise ValueError("Select AT or DE")

    def positive(name: str, upper: float) -> float:
        value = payload.get(name)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 < value <= upper:
            raise ValueError(f"{name} must be positive and within the supported scenario range")
        return value

    price = positive("gross_price_eur", 1000000)
    weight = positive("own_weight_kg", 3500)
    mass = positive("maximum_mass_kg", 3500)
    power = positive("continuous_power_kw", 1000)
    consumption = positive("consumption_kwh_100km", 100)
    if weight > mass:
        raise ValueError("Own weight must not exceed maximum permissible mass")
    context = registration.decide({}, str(payload.get("registration_date", "")), payload.get("ownership_start"),
                                  basis="customer_assumption")
    reg = date.fromisoformat(context["first_registration_date"])
    ownership_date = date.fromisoformat(context["ownership_start"])
    if not isinstance(payload.get("identity"), dict):
        raise ValueError("Scenario vehicle identity required")
    identity = payload["identity"]
    offer = {"country": country, "currency": "EUR", "list_price_minor": round(price * 100),
             "purchase_price_excl_vat_eur": round(price / (1.2 if country == "AT" else 1.19), 2)}
    v = {"variant_id": None, "identity": {**identity, "powertrain": "bev", "vehicle_class": "M1"},
         "dimensions": {"own_weight_kg": weight, "max_permissible_mass_kg": mass},
         "performance": {"electric_motor_continuous_power_w": power * 1000},
         "energy": {"consumption_wh_km": {"wltp_combined": consumption * 10}},
         "emissions": {"co2_wltp_gpkm": 0}, "offers": [offer],
         "provenance": {"confidence": "USER_ASSUMPTION"}}
    taxes, defaults0, inspections = country_config(country)
    defaults = copy.deepcopy(defaults0)
    years = int(payload["years"])
    km = int(payload["annual_km"])
    defaults["annual_km_default"] = km
    defaults["horizon_years_default"] = years
    if payload.get("electricity_tariff") is not None:
        tariff = payload["electricity_tariff"]
        if isinstance(tariff, bool) or not isinstance(tariff, (float, int)) or not math.isfinite(tariff) or not 0 <= tariff <= 10:
            raise ValueError("Electricity tariff must be between 0 and 10 EUR/kWh")
        defaults.setdefault("electricity", {})["default_tariff_eur_kwh"] = float(tariff)
    tco = calculate_tco(v, taxes, defaults, inspections, allow_draft=True, country=country,
                        ownership_start=ownership_date.isoformat(),
                        scenario_registration_date=reg.isoformat())
    finance = dict(payload.get("finance") or {})
    for field in ("variant_id", "tco_vehicle_id", "tco_operating_cents", "tco_horizon_months"):
        finance.pop(field, None)
    basis = finance.get("acquisition_basis", "gross")
    if basis not in ("gross", "net"):
        raise ValueError("Unsupported acquisition basis")
    finance.update(identity=identity, country=country, horizon_months=years * 12, horizon_km=km * years, annual_km=km, years=years,
                   operating_cents=round(tco["total_5y_eur"] * 100),
                   cash_price_cents=offer["list_price_minor"] if basis == "gross" else round(offer["purchase_price_excl_vat_eur"] * 100))
    result = _finance(finance)
    return {"tco": tco, "finance": result["finance"], "country_pack": tco["country_pack"],
            "country_pack_status": taxes.get("status"), "estimate": True,
            "assumptions": {k: payload[k] for k in ("gross_price_eur", "own_weight_kg", "maximum_mass_kg",
                            "continuous_power_kw", "consumption_kwh_100km", "registration_date")},
            "engine_version": ENGINE_VERSION}


def _report(payload: dict[str, Any]) -> dict[str, Any]:
    _validate_scenario_bounds(payload)
    country = str(payload.get("country") or COUNTRY_DEFAULT).upper()
    taxes, defaults0, inspections = country_config(country)
    variant_ids = payload.get("variant_ids")
    if not isinstance(variant_ids, list):
        variant_ids = [payload.get("variant_id")] if payload.get("variant_id") is not None else []
    variant_ids = [str(value).strip() for value in variant_ids if str(value).strip()]
    if not variant_ids:
        raise ValueError("variant_id is required")
    records = []
    adapted_records = []
    tco_results = []
    annual_km = int(payload.get("annual_km") or defaults0.get("annual_km_default") or 15000)
    years = int(payload.get("years") or defaults0.get("horizon_years_default") or 5)
    horizon_km = annual_km * years
    defaults = copy.deepcopy(defaults0)
    defaults["annual_km_default"] = annual_km
    defaults["horizon_years_default"] = years
    if payload.get("electricity_tariff") is not None:
        defaults.setdefault("electricity", {})["default_tariff_eur_kwh"] = float(payload["electricity_tariff"])
    if payload.get("phev_electric_share") is not None:
        defaults["phev_electric_share"] = float(payload["phev_electric_share"])
    ownership_start = payload.get("ownership_start")
    scenario_registration_date = payload.get("scenario_registration_date")
    contexts = []
    for variant_id in variant_ids:
        record = _variant_by_id(variant_id)
        if record is None:
            raise ValueError(f"unknown variant_id: {variant_id}")
        adapted = _adapted(record, country)
        if not adapted["accepted"]:
            raise ValueError("vehicle is not calculation-ready: " + ", ".join(adapted["missing_mandatory_inputs"]))
        records.append(record)
        adapted_records.append(adapted)
        tco_input, context, bound_date = _bind_registration(record, adapted["tco_input"], payload)
        contexts.append(context)
        tco_result = calculate_tco(
            tco_input,
            taxes,
            defaults,
            inspections,
            allow_draft=True,
            country=country,
            ownership_start=context["ownership_start"],
            scenario_registration_date=bound_date,
        )
        tco_results.append(tco_result)
    raw_inputs = payload.get("inputs")
    if isinstance(raw_inputs, list):
        inputs = []
        for item in raw_inputs:
            if not isinstance(item, dict):
                continue
            clean = dict(item)
            clean["provenance_class"] = "USER_ASSUMPTION"
            clean["evidence_status"] = "NOT_APPLICABLE"
            clean["origin"] = clean.get("origin") or "user"
            inputs.append(clean)
    else:
        inputs = [
            {
                "name": "annual_km",
                "kind": "quantity",
                "value": annual_km,
                "value_status": "present",
                "unit": "km",
                "required": True,
                "origin": "user",
                "provenance_class": "USER_ASSUMPTION",
                "evidence_ref": None,
                "evidence_status": "NOT_APPLICABLE",
            },
            {
                "name": "horizon_months",
                "kind": "quantity",
                "value": years * 12,
                "value_status": "present",
                "unit": "months",
                "required": True,
                "origin": "user",
                "provenance_class": "USER_ASSUMPTION",
                "evidence_ref": None,
                "evidence_status": "NOT_APPLICABLE",
            },
        ]
    generated_at = payload.get("generated_at")
    if not isinstance(generated_at, str) or not generated_at.strip():
        generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    gates = {
        "field_provenance_gate": "ABSENT",
        "country_pack_status": taxes.get("status"),
        "engine_readiness": "NOT_RUN",
    }
    report = {
        "generated_at": generated_at,
        "mode": None,
        "mode_reasons": [],
        "verdict": {"status": "NOT_RUN", "reason": "website scenario", "expected_cents": None, "actual_cents": None},
        "audience": payload.get("audience") or "personal",
        "engine": {"commit": ENGINE_COMMIT, "version": ENGINE_VERSION},
        "currency": "EUR",
        "geography": {"country": country, "region_code": payload.get("region_code")},
        "horizon": {"months": years * 12, "km": horizon_km},
        "gates": gates,
        "inputs": inputs,
        "country_pack_digest": None,
        "source_snapshots": [],
        "vehicles": [],
        "limitations": [],
        "missing_inputs": [],
        "evidence": [],
        "labels": [report_validate.ILLUSTRATIVE_LABEL, "NOT_FOR_PUBLICATION"],
    }
    mode, reasons = report_modes.classify(report, ROOT)
    report["mode"] = mode
    report["mode_reasons"] = reasons
    finance = payload.get("finance")
    if mode != report_validate.BLOCKED:
        report_vehicles = []
        for tco_result in tco_results:
            if isinstance(finance, dict) and finance.get("type"):
                finance_payload = dict(finance)
                # Bind the finance recalculation to the report's scenario
                # parameters (PR #321 re-audit finding 4): the TCO operating
                # total below was computed with the report-level country,
                # mileage, horizon, tariff, dates and PHEV share, so the
                # finance payload must carry the same values. Values the
                # nested payload pins itself are kept; anything that then
                # conflicts fails closed in _finance.
                for key, value in (
                    ("country", country),
                    ("annual_km", annual_km),
                    ("years", years),
                    ("electricity_tariff", payload.get("electricity_tariff")),
                    ("phev_electric_share", payload.get("phev_electric_share")),
                    ("ownership_start", ownership_start),
                    ("scenario_registration_date", scenario_registration_date),
                    ("registration_context", payload.get("registration_context")),
                ):
                    if finance_payload.get(key) is None and value is not None:
                        finance_payload[key] = value
                if "horizon_months" not in finance_payload:
                    finance_payload["horizon_months"] = years * 12
                if "operating_cents" not in finance_payload:
                    if tco_result.get("total_5y_eur") is None:
                        raise ValueError("required operating costs are missing")
                    finance_payload["operating_cents"] = int(round(float(tco_result["total_5y_eur"]) * 100))
                finance_payload["tco_horizon_months"] = years * 12
                finance_payload["tco_operating_cents"] = finance_payload["operating_cents"]
                finance_payload["tco_vehicle_id"] = tco_result.get("variant_id")
                if "identity" not in finance_payload:
                    finance_payload["identity"] = {
                        "make": tco_result.get("make"),
                        "model": tco_result.get("model"),
                        "variant_name": tco_result.get("variant_name"),
                        "variant_id": tco_result.get("variant_id"),
                    }
                if finance_payload.get("vehicle_id") is None:
                    finance_payload["vehicle_id"] = tco_result.get("variant_id")
                if finance_payload.get("variant_id") is None:
                    finance_payload["variant_id"] = tco_result.get("variant_id")
                fresult = _finance(finance_payload)
                vehicle = fresult["vehicle"]
                vehicle["mode"] = mode
                report_vehicles.append(vehicle)
            else:
                vehicle = vehicle_from_tco(
                    tco_result,
                    vehicle_id=str(tco_result.get("variant_id") or "scenario"),
                    mode=mode,
                    horizon_km=horizon_km,
                )
                # Without a finance payload nothing models the acquisition,
                # financing or resale, so there is no economic cost here: the
                # engine's operating+tax subtotal stays in
                # ``engine_total_cents`` and ``totals`` stay null (the
                # assembler's contract). Labelling the subtotal as
                # ``totals.economic_cost_cents`` would misstate it as a total
                # economic cost (PR #321 re-audit finding 2).
                report_vehicles.append(vehicle)
        report["vehicles"] = report_vehicles
    _first_vid = variant_ids[0] if variant_ids else None
    _first_record = _variant_by_id(_first_vid) if _first_vid else None
    _first_adapted = _adapted(_first_record, country) if _first_record is not None else {}
    _first_tco = _first_adapted.get("tco_input") if isinstance(_first_adapted, dict) else None
    report_scenario_identity = {
        "canonical_vehicle": {"variant_id": _first_vid, "market": country},
        "catalogue_revision": CATALOG_REVISION,
        "engine_version": ENGINE_VERSION,
        "engine_commit": ENGINE_COMMIT,
        "country": country,
        "country_pack_status": taxes.get("status"),
        "registration_context": contexts[0],
        "ownership_start": contexts[0]["ownership_start"],
        "years": years,
        "annual_km": annual_km,
        "electricity_tariff": defaults.get("electricity", {}).get("default_tariff_eur_kwh"),
        "phev_electric_share": defaults.get("phev_electric_share"),
        "purchase_price": (_first_tco.get("offers") or [{}])[0].get("purchase_price_excl_vat_eur") if isinstance(_first_tco, dict) else None,
        "list_price_minor": (_first_tco.get("offers") or [{}])[0].get("list_price_minor") if isinstance(_first_tco, dict) else None,
        "currency": (_first_tco.get("offers") or [{}])[0].get("currency") if isinstance(_first_tco, dict) else None,
        "defaults": defaults,
        "adapted_provenance": sorted({p.get("source_url") for p in (_first_adapted.get("provenance") or []) if isinstance(p, dict) and p.get("source_url")}),
    }
    # Further vehicles and finance terms are added only when present, so a
    # single-vehicle report without finance keeps the /scenario identity.
    if len(variant_ids) > 1:
        report_scenario_identity["additional_vehicles"] = [
            {
                "variant_id": vid,
                "registration": adapted["tco_input"].get("registration"),
                "offer": (adapted["tco_input"].get("offers") or [{}])[0],
                "adapted_provenance": sorted({p.get("source_url") for p in (adapted.get("provenance") or []) if isinstance(p, dict) and p.get("source_url")}),
            }
            for vid, adapted in zip(variant_ids[1:], adapted_records[1:])
        ]
    if isinstance(finance, dict) and finance.get("type"):
        # Restating a value the report already binds is not a different input.
        bound = {"country": country, "annual_km": annual_km, "years": years, "horizon_months": years * 12,
                 "electricity_tariff": payload.get("electricity_tariff"),
                 "phev_electric_share": payload.get("phev_electric_share"),
                 "ownership_start": ownership_start, "scenario_registration_date": scenario_registration_date}
        terms = {k: v for k, v in finance.items() if v is not None and not (k in bound and v == bound[k])}
        terms["type"] = str(terms["type"]).lower()
        report_scenario_identity["finance"] = terms
    import hashlib as _hl
    from scripts.tco_publication import canonical_bytes as _cb
    report_scenario_id = "SCN-" + _hl.sha256(_cb(report_scenario_identity)).hexdigest()[:16]
    # Offer evidence is report content: it is inside the hash and every rendering.
    evidence = [{"variant_id": item.get("variant_id"), **offer_evidence(item, country)} for item in records]
    report["limitations"] = list(report.get("limitations") or []) + [
        f"{item['variant_id']}: {item['limitation']} Offer validity: {item['validity']}. "
        f"Price observed: {item['price_observed_on'] or 'not recorded'}."
        for item in evidence if item["indicative"]]
    report = finalize(report)
    html = render_html(report)
    return {"scenario_id": report_scenario_id, "report": report, "html": html, "mode": mode,
            "mode_reasons": reasons, "offer_evidence": evidence}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_OPTIONS(self) -> None:  # noqa: N802
        origin = self.headers.get("Origin")
        if origin not in ALLOWED_ORIGINS:
            self.send_response(403)
            self.end_headers()
            return
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", origin)
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        try:
            if parsed.path == "/health":
                taxes, _, _ = country_config(COUNTRY_DEFAULT)
                _json(self, 200, {"status": "ok", "engine_version": ENGINE_VERSION, "engine_commit": ENGINE_COMMIT, "catalog_revision": CATALOG_REVISION, "country_pack_status": taxes.get("status")})
            elif parsed.path == "/coverage":
                _json(self, 200, _coverage())
            elif parsed.path == "/defaults":
                qs = parse_qs(parsed.query)
                country = str(qs.get("country", [COUNTRY_DEFAULT])[0] or COUNTRY_DEFAULT).upper()
                if country not in SUPPORTED_COUNTRIES:
                    raise ValueError("Select AT or DE")
                taxes, defaults, _ = country_config(country)
                _json(self, 200, {
                    "country": country,
                    "annual_km_default": defaults.get("annual_km_default"),
                    "horizon_years_default": defaults.get("horizon_years_default"),
                    "electricity_tariff_eur_kwh": (defaults.get("electricity") or {}).get("default_tariff_eur_kwh"),
                    "country_pack_status": taxes.get("status"),
                    "engine_version": ENGINE_VERSION,
                })
            elif parsed.path == "/facets":
                qs = parse_qs(parsed.query)
                make_filter = qs.get("make", [""])[0].strip().lower()
                candidates = VARIANTS
                if make_filter:
                    candidates = [r for r in VARIANTS if str((r.get("identity") or {}).get("make") or "").lower() == make_filter]
                makes = sorted({str((r.get("identity") or {}).get("make")) for r in VARIANTS if (r.get("identity") or {}).get("make")})
                models = sorted({str((r.get("identity") or {}).get("model")) for r in candidates if (r.get("identity") or {}).get("model")})
                body_styles = sorted({str((r.get("identity") or {}).get("body_style")) for r in candidates if (r.get("identity") or {}).get("body_style")})
                powertrains = sorted({str((r.get("identity") or {}).get("powertrain")) for r in candidates if (r.get("identity") or {}).get("powertrain")})
                _json(self, 200, {"makes": makes, "models": models, "body_styles": body_styles, "powertrains": powertrains})
            elif parsed.path == "/vehicles":
                qs = parse_qs(parsed.query)
                year = qs.get("year", [""])[0]
                if year and not (len(year) == 4 and year.isdecimal()):
                    _json(self, 400, {"error": "year must be a four-digit number"})
                    return
                items = _search_variants(
                    qs.get("q", [""])[0],
                    qs.get("make", [""])[0],
                    qs.get("model", [""])[0],
                    year,
                    qs.get("powertrain", [""])[0],
                    qs.get("body_style", [""])[0],
                )
                limit = max(1, min(int(qs.get("limit", ["50"])[0]), 100))
                offset = max(0, int(qs.get("offset", ["0"])[0]))
                unknown_offset = max(0, int(qs.get("unknown_offset", ["0"])[0]))
                _json(self, 200, _vehicle_page(items, limit, offset, unknown_offset))
            elif parsed.path.startswith("/vehicles/"):
                variant_id = parsed.path[len("/vehicles/"):]
                record = _variant_by_id(variant_id)
                if record is None:
                    _json(self, 404, {"error": "not found"})
                    return
                qs = parse_qs(parsed.query)
                country = str(qs.get("country", [COUNTRY_DEFAULT])[0] or COUNTRY_DEFAULT).upper()
                if country not in SUPPORTED_COUNTRIES:
                    raise ValueError("Select AT or DE")
                adapted = _adapted(record, country)
                _json(self, 200, {
                    "record": _customer_record(record),
                    "adapter": adapted,
                    "summary": _vehicle_summary(record, country),
                })
            else:
                _json(self, 404, {"error": "not found"})
        except Exception as exc:
            _json(self, 500, {"error": f"{type(exc).__name__}: {exc}"})

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        try:
            payload = _read_body(self)
            if parsed.path == "/scenario":
                _json(self, 200, _calculate_scenario(payload))
            elif parsed.path == "/compare-scenarios":
                if set(payload) - {"ids", "annual_km", "tariff_eur_kwh", "revision"}:
                    _json(self, 400, {"error": "only scenario ids and assumptions are accepted"})
                    return
                _json(self, 200, compare_scenarios(payload.get("ids"), payload.get("annual_km"), payload.get("tariff_eur_kwh"),
                                              expected_revision=payload.get("revision")))
            elif parsed.path == "/year-projection":
                _json(self, 200, _year_projection(payload))
            elif parsed.path == "/estimate-bev":
                # Loopback-only synthetic M1 BEV scenario. All inputs remain
                # USER_ASSUMPTION; no catalogue record is read, altered or
                # promoted. Recovered from PR #349's Phase 5a contract.
                _json(self, 200, _estimate_bev(payload))
            elif parsed.path == "/report":
                _json(self, 200, _report(payload))
            elif parsed.path == "/finance":
                _json(self, 200, _finance(payload))
            elif parsed.path == "/reload":
                expected = os.environ.get("CARAUTOPSY_RELOAD_TOKEN")
                supplied = self.headers.get("X-CarAutopsy-Reload-Token")
                if not expected or supplied != expected:
                    _json(self, 403, {"error": "reload requires authorized local administration"})
                    return
                _json(self, 200, reload_catalogue())
            else:
                _json(self, 404, {"error": "not found"})
        except ValueError as exc:
            _json(self, 422, {"error": str(exc)})
        except Exception as exc:
            _json(self, 500, {"error": f"{type(exc).__name__}: {exc}"})

    def log_message(self, fmt: str, *args: Any) -> None:
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"CarAutopsy engine service listening on http://{args.host}:{args.port}", flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()


if __name__ == "__main__":
    main()