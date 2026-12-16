"""DACH-012 live ledger service: real adapter + real Python engine, loopback only.

Serves the vendored DACH-010-R1 ledger snapshot (see
``apps/api/live_ledger/snapshot/PROVENANCE.json``) through the standard
adapter (research operating mode) and this tree's TCO engine, with the
DACH-011 ownership extension. Client-supplied technical specifications,
market provenance and totals are never trusted: every calculation is
resolved server-side by (market, config_id, ca_id) against the snapshot,
re-adapted, and freshly calculated by the Python engine in a subprocess
rooted at this tree (the DACH-009/010/011 isolation pattern).

Local owner research mode only: binds loopback, ``publishable`` is always
false, responses are sanitised (no filesystem paths, evidence URLs or
internal artifacts), and draft packs are used with ``allow_draft`` in the
engine runner exactly as the research bridges do.
"""
from __future__ import annotations

import argparse
import copy
from datetime import date
import json
import math
import re
import subprocess
import sys
import threading
from decimal import Decimal, ROUND_HALF_UP
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
for _p in (ROOT, SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import rosetta_engine_bridge as bridge  # noqa: E402
from engine.valuation import depreciation as dep  # noqa: E402
from tco_engine import ENGINE_VERSION  # noqa: E402

SNAPSHOT_DEFAULT = ROOT / "apps" / "api" / "live_ledger" / "snapshot"
AS_OF_DEFAULT = "2026-12-16"
LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}
ALLOWED_ORIGINS = {
    "http://127.0.0.1:3199", "http://localhost:3199",
    "http://127.0.0.1:3000", "http://localhost:3000",
}
MAX_REQUEST_BYTES = 64_000
MAX_EUR = 10_000_000_000_000
DEFAULTS = {"annual_km": 15000, "years": 5, "electricity_tariff_eur_kwh": 0.30,
            "ownership_start": AS_OF_DEFAULT}
CALCULATE_FIELDS = {
    "config_id", "ca_id", "market", "mode", "annual_km", "years",
    "ownership_start", "electricity_tariff_eur_kwh",
    "customer_acquisition_price_eur", "customer_resale_value_eur",
    "residual_scenario_pct",
}
FIELD_LABELS = {
    "energy.consumption_wh_km": "Energy consumption",
    "energy.consumption_wh_km.real_world": "Measured consumption",
    "energy.consumption_wh_km.wltp_combined": "WLTP consumption",
    "performance.electric_motor_continuous_power_w": "Continuous electric power",
    "dimensions.max_permissible_mass_kg": "Maximum permissible mass",
    "dimensions.own_weight_kg": "Own weight",
    "emissions.co2_wltp_gpkm": "WLTP CO2",
    "registration.first_registration_date": "First registration date",
    "identity.vehicle_class": "Vehicle class",
    "identity.powertrain": "Powertrain",
    "offers.0.purchase_price_excl_vat_eur": "VAT-exclusive price",
}


class ApiError(RuntimeError):
    def __init__(self, status: int, code: str, message: str, field: str | None = None,
                 extra: dict[str, Any] | None = None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.field = field
        self.extra = extra or {}


def _sanitize(text: Any) -> str:
    out = str(text)
    for path in (str(ROOT), str(SNAPSHOT_DEFAULT)):
        out = out.replace(path, "<local-path>")
    out = re.sub(r"[A-Za-z]:\\[^\s\"']+", "<local-path>", out)
    out = re.sub(r"(https?://|www\.)[^\s\"']+", "<source>", out)
    return out


def _field_label(path: str) -> str:
    if path in FIELD_LABELS:
        return FIELD_LABELS[path]
    tail = path.replace(":", ".").split(".")[-1].replace("_", " ").strip()
    return tail[:1].upper() + tail[1:] if tail else path


def _cents(value: Any) -> int:
    return int((Decimal(str(value)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _is_number(value: Any) -> bool:
    return not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)


def _validate_payload(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ApiError(400, "INVALID_BODY", "request body must be a JSON object")
    unknown = sorted(set(raw) - CALCULATE_FIELDS)
    if unknown:
        raise ApiError(400, "UNKNOWN_FIELD",
                       f"unknown field(s): {', '.join(unknown)}; send only identity, "
                       "scenario and customer price/resale inputs — technical "
                       "specifications are resolved server-side from the ledger",
                       field=unknown[0])
    for name in ("config_id", "ca_id", "market", "mode"):
        if not isinstance(raw.get(name), str) or not raw[name].strip():
            raise ApiError(400, "MISSING_FIELD", f"{name} is required", field=name)
    market = raw["market"].strip().upper()
    if market not in ("AT", "DE"):
        raise ApiError(400, "UNSUPPORTED_MARKET",
                       "market must be AT or DE", field="market")
    mode = raw["mode"].strip().lower()
    if mode not in ("operating", "ownership"):
        raise ApiError(400, "INVALID_MODE",
                       "mode must be 'operating' or 'ownership'", field="mode")

    def number(name, default=None, lo_exclusive=None, hi=None):
        if name not in raw:
            return default
        value = raw[name]
        if not _is_number(value):
            raise ApiError(400, "INVALID_NUMERIC",
                           f"{name} must be a finite JSON number (not a boolean, "
                           "string, NaN or infinity)", field=name)
        value = float(value)
        if lo_exclusive is not None and not value > lo_exclusive:
            raise ApiError(400, "INVALID_NUMERIC",
                           f"{name} must be greater than {lo_exclusive}", field=name)
        if hi is not None and value > hi:
            raise ApiError(400, "INVALID_NUMERIC",
                           f"{name} must not exceed {hi}", field=name)
        return value

    annual_km = number("annual_km", DEFAULTS["annual_km"], 0, 1_000_000)
    tariff = number("electricity_tariff_eur_kwh", DEFAULTS["electricity_tariff_eur_kwh"], 0, 100)
    if "years" in raw:
        years = raw["years"]
        if isinstance(years, bool) or not isinstance(years, int):
            raise ApiError(400, "INVALID_NUMERIC",
                           "years must be a whole number", field="years")
        if years < 1 or years > 50:
            raise ApiError(400, "INVALID_NUMERIC",
                           "years must be between 1 and 50", field="years")
    else:
        years = DEFAULTS["years"]
    start_raw = raw.get("ownership_start", DEFAULTS["ownership_start"])
    if not isinstance(start_raw, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", start_raw or ""):
        raise ApiError(400, "INVALID_DATE",
                       "ownership_start must be an ISO date (YYYY-MM-DD)", field="ownership_start")
    try:
        start_date = date.fromisoformat(start_raw)
    except ValueError:
        raise ApiError(400, "INVALID_DATE",
                       "ownership_start is not a valid calendar date",
                       field="ownership_start") from None
    if start_date.year < 1950 or start_date.year > 2100:
        raise ApiError(400, "INVALID_DATE",
                       "ownership_start year must be between 1950 and 2100",
                       field="ownership_start")
    customer_acq = number("customer_acquisition_price_eur", None, 0, MAX_EUR)
    # customer_resale may legitimately be 0 (full depreciation): inclusive bound.
    customer_resale = number("customer_resale_value_eur", None, None, MAX_EUR)
    if customer_resale is not None and customer_resale < 0:
        raise ApiError(400, "INVALID_NUMERIC",
                       "customer_resale_value_eur must not be negative",
                       field="customer_resale_value_eur")
    pct = None
    if "residual_scenario_pct" in raw:
        pct_raw = raw["residual_scenario_pct"]
        if isinstance(pct_raw, bool) or not isinstance(pct_raw, int) \
                or pct_raw not in (30, 40, 50):
            raise ApiError(400, "INVALID_SCENARIO",
                           "residual_scenario_pct must be one of 30, 40 or 50",
                           field="residual_scenario_pct")
        pct = pct_raw
    if customer_resale is not None and pct is not None:
        raise ApiError(400, "CONFLICTING_RESALE_INPUTS",
                       "send either customer_resale_value_eur or "
                       "residual_scenario_pct, not both",
                       field="customer_resale_value_eur")
    return {
        "config_id": raw["config_id"].strip(), "ca_id": raw["ca_id"].strip(),
        "market": market, "mode": mode, "annual_km": annual_km, "years": years,
        "ownership_start": start_raw, "electricity_tariff_eur_kwh": tariff,
        "customer_acquisition_price_eur": customer_acq,
        "customer_resale_value_eur": customer_resale,
        "residual_scenario_pct": pct,
    }


class LiveLedger:
    def __init__(self, snapshot_root=SNAPSHOT_DEFAULT, engine_root=ROOT, as_of=AS_OF_DEFAULT):
        self.snapshot_root = Path(snapshot_root).resolve()
        self.engine_root = Path(engine_root).resolve()
        self.as_of = as_of
        manifest_path = self.snapshot_root / "PROVENANCE.json"
        self.ledger_head = "unknown"
        if manifest_path.is_file():
            self.ledger_head = json.loads(manifest_path.read_text(encoding="utf-8")).get(
                "ledger_head", "unknown")
        try:
            self.engine_head = subprocess.run(
                ["git", "-C", str(self.engine_root), "rev-parse", "HEAD"],
                capture_output=True, text=True, timeout=10).stdout.strip() or "unknown"
        except (OSError, subprocess.SubprocessError):
            self.engine_head = "unknown"
        self._lock = threading.Lock()
        self._operating_cache: dict[tuple, dict[str, Any]] = {}

        data, selected, checks = bridge.load_population(self.snapshot_root, as_of)
        self.selection_checks = checks
        self._data = data
        self._selected = {bridge.key_of(r): r for r in selected}
        pricing = {(r.get("config_id"), r.get("market")): r for r in data["pricing"]}
        readiness = {(r.get("config_id"), r.get("market")): r for r in data["readiness"]}
        census_pairs = [p for p in (data["census"].get("pairs") or [])
                        if p.get("section") == "new"
                        and p.get("target_market") in ("AT", "DE")]
        self._adapted: dict[str, Any] = {}
        for key, row in self._selected.items():
            config = data["configurations"].get(row["config_id"])
            if config is None:
                raise RuntimeError(f"snapshot missing config for selected pair {key}")
            self._adapted[key] = bridge.adapt_case(config, row, as_of,
                                                    research_operating=True)

        self.pairs: list[dict[str, Any]] = []
        self._internal: dict[str, dict[str, Any]] = {}
        for pair in census_pairs:
            market = pair["target_market"]
            config_id = pair["config_id"]
            ca_id = pair["ca_id"]
            key = f"{market}|{config_id}|{ca_id}"
            config = data["configurations"].get(config_id)
            if config is None:
                raise RuntimeError(f"snapshot missing config {config_id}")
            price_row = pricing.get((config_id, market))
            ready_row = readiness.get((config_id, market))
            if price_row is None or ready_row is None:
                raise RuntimeError(f"snapshot missing pricing/readiness for {key}")
            selected_row = self._selected.get(key)
            operating = selected_row is not None
            historical = price_row.get("price_origin") == "historical_price"
            if not operating:
                availability = "not_available"
            elif market == "AT":
                availability = ("available_existing" if price_row.get("source_market") == "AT"
                                else "customer_acquisition_price_required")
            elif historical:
                availability = "customer_acquisition_and_resale_required"
            else:
                availability = "customer_resale_value_required"
            specs = config.get("specs") or {}
            battery, battery_basis = None, None
            for spec_key, basis in (("battery_usable_kwh", "usable"),
                                    ("battery_gross_kwh", "gross"),
                                    ("battery_unspecified_kwh", "unspecified")):
                val = specs.get(spec_key)
                if isinstance(val, (int, float)) and not isinstance(val, bool) and val > 0:
                    battery, battery_basis = float(val), basis
                    break
            if battery is None and isinstance(pair.get("battery_capacity_kwh"), (int, float)):
                battery, battery_basis = float(pair["battery_capacity_kwh"]), "census"
            missing_labels = []
            for field_path in ready_row.get("missing_fields") or []:
                label = _field_label(str(field_path))
                if label not in missing_labels:
                    missing_labels.append(label)
            report = (self._adapted.get(key) or {}).get("report") or {}
            record = {
                "key": key, "market": market, "config_id": config_id, "ca_id": ca_id,
                "make": config.get("make") or pair.get("manufacturer"),
                "model": config.get("model") or pair.get("model"),
                "variant": config.get("variant") or pair.get("commercial_version"),
                "commercial_version": pair.get("commercial_version"),
                "powertrain": config.get("powertrain") or pair.get("powertrain"),
                "drivetrain": config.get("drivetrain") or pair.get("drivetrain"),
                "battery_kwh": battery, "battery_basis": battery_basis,
                "price_eur": price_row.get("price_eur"),
                "price_date": price_row.get("source_date"),
                "price_date_precision": bridge.d009.validate_source_date(
                    price_row.get("source_date"))[1],
                "price_origin": price_row.get("price_origin"),
                "source_market": price_row.get("source_market"),
                "historical": bool(historical),
                "cohort": (selected_row or {}).get("cohort"),
                "operating_available": operating,
                "ownership_availability": availability,
                "consumption_basis": report.get("consumption_basis") if operating else None,
                "consumption_evidence_quality": report.get(
                    "consumption_evidence_quality") if operating else None,
                "missing_fields": missing_labels,
                "publishable": False,
            }
            self.pairs.append(record)
            self._internal[key] = {
                "selected_row": selected_row, "price_row": price_row,
                "ready_row": ready_row, "config": config,
            }
        self.pairs.sort(key=lambda r: (str(r["make"] or "").lower(), str(r["model"] or "").lower(),
                                       str(r["variant"] or ""), r["config_id"], r["market"]))
        self._by_key = {r["key"]: r for r in self.pairs}
        self.counts = {
            "pairs": len(self.pairs),
            "AT": sum(1 for r in self.pairs if r["market"] == "AT"),
            "DE": sum(1 for r in self.pairs if r["market"] == "DE"),
            "unique_ca_ids": len({r["ca_id"] for r in self.pairs}),
            "unique_config_ids": len({r["config_id"] for r in self.pairs}),
            "operating_candidates": sum(1 for r in self.pairs if r["operating_available"]),
            "operating_AT": sum(1 for r in self.pairs
                                if r["operating_available"] and r["market"] == "AT"),
            "operating_DE": sum(1 for r in self.pairs
                                if r["operating_available"] and r["market"] == "DE"),
        }

    # -- queries ------------------------------------------------------------
    def list_pairs(self, filters: dict[str, Any]) -> dict[str, Any]:
        def num_filter(name):
            raw = filters.get(name)
            if raw in (None, ""):
                return None
            try:
                value = float(raw)
            except (TypeError, ValueError):
                raise ApiError(400, "INVALID_FILTER", f"{name} must be numeric",
                               field=name) from None
            if not math.isfinite(value):
                raise ApiError(400, "INVALID_FILTER", f"{name} must be finite", field=name)
            return value

        market = (filters.get("market") or "").strip().upper()
        if market and market not in ("AT", "DE"):
            raise ApiError(400, "UNSUPPORTED_MARKET", "market must be AT or DE", field="market")
        make = (filters.get("make") or "").strip().lower()
        model = (filters.get("model") or "").strip().lower()
        variant = (filters.get("variant") or "").strip().lower()
        q = (filters.get("q") or "").strip().lower()
        drivetrain = (filters.get("drivetrain") or "").strip().lower()
        availability = (filters.get("availability") or "").strip().lower()
        price_class = (filters.get("price_class") or "").strip().lower()
        battery_min = num_filter("battery_min")
        price_min = num_filter("price_min")
        price_max = num_filter("price_max")

        def availability_match(r):
            if not availability or availability == "all":
                return True
            if availability == "operating":
                return r["operating_available"]
            if availability == "ownership":
                return r["ownership_availability"] == "available_existing"
            if availability == "customer_price":
                return r["ownership_availability"] in (
                    "customer_acquisition_price_required",
                    "customer_acquisition_and_resale_required")
            if availability == "customer_resale":
                return r["ownership_availability"] in (
                    "customer_resale_value_required",
                    "customer_acquisition_and_resale_required")
            if availability == "historical":
                return r["historical"]
            if availability == "research_only":
                return not r["operating_available"]
            if availability == "missing_info":
                return bool(r["missing_fields"]) and not r["operating_available"]
            raise ApiError(400, "INVALID_FILTER", f"unknown availability filter: {availability}",
                           field="availability")

        out = []
        for r in self.pairs:
            if market and r["market"] != market:
                continue
            if make and str(r["make"] or "").lower() != make:
                continue
            if model and model not in str(r["model"] or "").lower():
                continue
            if variant and variant not in str(r["variant"] or "").lower() \
                    and variant not in str(r["commercial_version"] or "").lower():
                continue
            if drivetrain and str(r["drivetrain"] or "").lower() != drivetrain:
                continue
            if q and q not in " ".join(str(r.get(f) or "") for f in
                                       ("make", "model", "variant", "commercial_version",
                                        "config_id", "ca_id")).lower():
                continue
            if battery_min is not None and not (r["battery_kwh"] is not None
                                                and r["battery_kwh"] >= battery_min):
                continue
            if price_min is not None and not (isinstance(r["price_eur"], (int, float))
                                              and r["price_eur"] >= price_min):
                continue
            if price_max is not None and not (isinstance(r["price_eur"], (int, float))
                                              and r["price_eur"] <= price_max):
                continue
            if price_class == "historical" and not r["historical"]:
                continue
            if price_class == "new" and r["historical"]:
                continue
            if price_class not in ("", "new", "historical"):
                raise ApiError(400, "INVALID_FILTER", "price_class must be new or historical",
                               field="price_class")
            if not availability_match(r):
                continue
            out.append(copy.deepcopy(r))
        return {
            "pairs": out,
            "counts": {
                "pairs": len(out),
                "groups_unique_ca_ids": len({r["ca_id"] for r in out}),
                "AT": sum(1 for r in out if r["market"] == "AT"),
                "DE": sum(1 for r in out if r["market"] == "DE"),
                "operating": sum(1 for r in out if r["operating_available"]),
                "total_pairs": self.counts["pairs"],
                "total_AT": self.counts["AT"], "total_DE": self.counts["DE"],
                "total_unique_ca_ids": self.counts["unique_ca_ids"],
            },
            "publishable": False,
            "facets": {
                "makes": sorted({str(r["make"]) for r in self.pairs if r["make"]}),
                "drivetrains": sorted({str(r["drivetrain"]) for r in self.pairs if r["drivetrain"]}),
            },
        }

    # -- calculation ---------------------------------------------------------
    def _operating_result(self, key: str, req: dict[str, Any]) -> dict[str, Any]:
        cache_key = (key, req["years"], req["annual_km"],
                     req["electricity_tariff_eur_kwh"], req["ownership_start"])
        with self._lock:
            cached = self._operating_cache.get(cache_key)
        if cached is not None:
            return copy.deepcopy(cached)
        adapted = self._adapted.get(key)
        if adapted is None or not adapted["report"]["accepted"]:
            raise ApiError(409, "CALCULATION_NOT_AVAILABLE",
                           "adapter did not accept this pair for a research operating "
                           "calculation", extra={"key": key})
        case = bridge.engine_case(adapted)
        scenario = {
            "years": req["years"], "annual_km": req["annual_km"],
            "electricity_tariff_eur_kwh": req["electricity_tariff_eur_kwh"],
            "ownership_start": req["ownership_start"],
        }
        data = bridge.run_engine_cases(self.engine_root, [case], scenario=scenario)
        receipt = (data.get("receipts") or [{}])[0]
        if receipt.get("status") != "OK" or not receipt.get("result"):
            raise ApiError(422, "ENGINE_REJECTED",
                           _sanitize(receipt.get("reason") or "engine calculation failed"))
        result = receipt["result"]
        with self._lock:
            self._operating_cache[cache_key] = copy.deepcopy(result)
        return result

    def _operating_summary(self, result: dict[str, Any]) -> dict[str, Any]:
        return {
            "total_eur": result.get("total_5y_eur"),
            "monthly_eur": result.get("monthly_eur"),
            "per_km_eur": result.get("operating_eur_per_km"),
            "components_eur": {
                "one_off_tax": result.get("nova_eur"),
                "motor_tax": result.get("motor_tax_horizon_eur"),
                "electricity": result.get("energy_5y_eur"),
                "maintenance": result.get("maintenance_5y_eur"),
                "insurance": result.get("insurance_5y_eur"),
                "tyres": result.get("tyres_5y_eur"),
                "inspection": result.get("inspection_5y_eur"),
            },
            "country_pack": result.get("country_pack"),
            "currency": result.get("currency"),
            "inputs": result.get("inputs"),
        }

    def calculate(self, raw: Any) -> tuple[int, dict[str, Any]]:
        req = _validate_payload(raw)
        key = f"{req['market']}|{req['config_id']}|{req['ca_id']}"
        pair = self._by_key.get(key)
        if pair is None:
            same_config = [r for r in self.pairs
                           if r["config_id"] == req["config_id"] and r["market"] == req["market"]]
            code = "IDENTITY_MISMATCH" if same_config else "IDENTITY_NOT_FOUND"
            raise ApiError(404, code,
                           "no assessed ledger pair matches this market + config_id + "
                           "ca_id; use the canonical identity from the ledger browser",
                           field="config_id", extra={"key": key})
        internal = self._internal[key]
        price_row = internal["price_row"]
        if not pair["operating_available"]:
            raise ApiError(
                409, "CALCULATION_NOT_AVAILABLE",
                "this assessed pair is not in the DACH-010-R1 operating candidate "
                "set (148); it is shown for research only and must not be treated "
                "as calculable",
                extra={"key": key, "missing_fields": pair["missing_fields"]})
        result = self._operating_result(key, req)
        operating = self._operating_summary(result)
        report = self._adapted[key]["report"]
        price_disclosure = {
            "ledger_price_eur": price_row.get("price_eur"),
            "source_market": price_row.get("source_market"),
            "price_origin": price_row.get("price_origin"),
            "price_date": price_row.get("source_date"),
            "price_date_precision": pair["price_date_precision"],
            "official_local_price": bool(price_row.get("official_local_price")),
            "indicative_only": bool(price_row.get("indicative_only")),
        }
        envelope = {
            "key": key, "pair": copy.deepcopy(pair), "mode": req["mode"],
            "operating": operating, "price_disclosure": price_disclosure,
            "consumption": {
                "basis": report.get("consumption_basis"),
                "evidence_quality": report.get("consumption_evidence_quality"),
            },
            "assumptions": {
                "annual_km": req["annual_km"], "years": req["years"],
                "ownership_start": req["ownership_start"],
                "electricity_tariff_eur_kwh": req["electricity_tariff_eur_kwh"],
                "customer_acquisition_price_eur": req["customer_acquisition_price_eur"],
                "customer_resale_value_eur": req["customer_resale_value_eur"],
                "residual_scenario_pct": req["residual_scenario_pct"],
            },
            "engine": {"version": ENGINE_VERSION, "head": self.engine_head,
                       "ledger_head": self.ledger_head},
            "publishable": False,
            "scope": ("operating costs only" if req["mode"] == "operating"
                      else "operating costs plus depreciation from the explicit "
                           "acquisition/resale basis stated in ownership"),
            "limitations": [
                "draft country pack; research only, not a publication",
                "electricity tariff and annual mileage are scenario inputs",
            ],
        }
        if req["mode"] == "operating":
            return 200, {"status": "OK", **envelope}

        # ---- ownership ----
        def blocked(code, reason):
            return 200, {"status": "BLOCKED", "code": code, "reason": reason, **envelope}

        market = req["market"]
        customer_acq = req["customer_acquisition_price_eur"]
        if market == "AT":
            if price_row.get("source_market") == "AT":
                acq, acq_basis, attested, cust_provided = (
                    float(price_row["price_eur"]), "ledger_at_market_price", "AT", False)
            elif customer_acq is None:
                return blocked(
                    "CUSTOMER_ACQUISITION_PRICE_REQUIRED",
                    "the ledger price for this AT pair is a foreign reference, not AT "
                    "acquisition evidence; enter an explicit Austrian customer "
                    "acquisition price to calculate ownership")
            else:
                acq, acq_basis, attested, cust_provided = (
                    customer_acq, "customer_acquisition_price", "AT", True)
        else:  # DE
            if pair["historical"]:
                if customer_acq is None:
                    return blocked(
                        "CUSTOMER_ACQUISITION_PRICE_REQUIRED",
                        "historical German prices are not current acquisition prices; "
                        "enter an explicit customer acquisition price for a current "
                        "ownership calculation")
                acq, acq_basis, attested, cust_provided = (
                    customer_acq, "customer_acquisition_price", "DE", True)
            else:
                acq, acq_basis, attested, cust_provided = (
                    float(price_row["price_eur"]), "ledger_german_current_price", "DE", False)

        hypothetical = False
        resale_basis = None
        resale = None
        if req["customer_resale_value_eur"] is not None:
            resale = req["customer_resale_value_eur"]
            resale_basis = "customer_resale_value"
        elif req["residual_scenario_pct"] is not None:
            pct = req["residual_scenario_pct"]
            resale = _cents(Decimal(str(acq)) * Decimal(pct) / Decimal(100)) / 100
            resale_basis = f"hypothetical_scenario_{pct}pct_of_acquisition"
            hypothetical = True
        elif market == "DE":
            return blocked(
                "RESIDUAL_VALUE_REQUIRED",
                "DE ownership requires an explicit resale value: enter a customer "
                "resale value or choose a labelled 30/40/50% hypothetical scenario; "
                "no verified German depreciation curve is available")
        else:
            resale_basis = "default_curve_assumption_at"
        if resale is not None and _cents(resale) > _cents(acq):
            raise ApiError(400, "INVALID_RESALE_VALUE",
                           "resale value must not exceed the acquisition price",
                           field="customer_resale_value_eur")
        try:
            owned = dep.ownership_cost(
                result, years=req["years"], acquisition_price_eur=acq,
                acquisition_includes_one_off_taxes=True, resale_value_eur=resale,
                hypothetical_scenario=hypothetical, acquisition_market=attested,
                acquisition_customer_provided=cust_provided)
        except dep.DepreciationError as exc:
            message = str(exc)
            if "RESIDUAL_VALUE_REQUIRED" in message:
                return blocked("RESIDUAL_VALUE_REQUIRED", _sanitize(message))
            raise ApiError(422, "OWNERSHIP_REJECTED", _sanitize(message)) from exc
        dep_info = owned.get("depreciation") or {}
        total_km = req["years"] * req["annual_km"]
        ownership = {
            "acquisition_eur": dep_info.get("acquisition_price_eur"),
            "acquisition_basis": acq_basis,
            "resale_eur": dep_info.get("residual_value_eur"),
            "resale_basis": resale_basis,
            "residual_pct": dep_info.get("residual_pct"),
            "depreciation_eur": dep_info.get("depreciation_eur"),
            "depreciation_method": dep_info.get("method"),
            "depreciation_label": dep_info.get("label"),
            "running_costs_eur": owned.get("running_costs_eur"),
            "one_off_tax_eur": result.get("nova_eur"),
            "one_off_included_in_acquisition": True,
            "ownership_total_eur": owned.get("total_ownership_cost_eur"),
            "monthly_ownership_eur": owned.get("monthly_ownership_cost_eur"),
            "per_km_ownership_eur": (_cents(owned["total_ownership_cost_eur"]) / 100 / total_km
                                     if total_km else None),
            "hypothetical_scenario": hypothetical,
            "ownership_country": owned.get("ownership_country"),
        }
        return 200, {"status": "OK", **envelope, "ownership": ownership}

    def health(self) -> dict[str, Any]:
        return {
            "status": "ok", "mode": "local_research_only", "publishable": False,
            "counts": self.counts, "ledger_head": self.ledger_head,
            "engine_version": ENGINE_VERSION, "engine_head": self.engine_head,
            "as_of": self.as_of,
        }


def _json_body(handler: BaseHTTPRequestHandler) -> Any:
    length_header = handler.headers.get("Content-Length", "0")
    try:
        length = int(length_header)
    except ValueError:
        raise ApiError(400, "INVALID_BODY", "invalid Content-Length") from None
    if length < 0 or length > MAX_REQUEST_BYTES:
        raise ApiError(400, "INVALID_BODY", "request body too large")
    raw = handler.rfile.read(length) if length else b"{}"

    def _bad_constant(value):
        raise ApiError(400, "INVALID_NUMERIC",
                       f"non-finite numeric literal {value} is not accepted")

    try:
        return json.loads(raw.decode("utf-8"), parse_constant=_bad_constant)
    except ApiError:
        raise
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ApiError(400, "INVALID_BODY", f"invalid JSON body: {exc}") from exc


LEDGER: LiveLedger | None = None


class Handler(BaseHTTPRequestHandler):
    server_version = "DACH012LiveLedger/1.0"

    def log_message(self, fmt, *args):  # keep console clean, no paths beyond route
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def _send(self, status: int, payload: Any) -> None:
        body = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        origin = self.headers.get("Origin")
        if origin in ALLOWED_ORIGINS:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _send_error(self, exc: ApiError) -> None:
        payload = {"error": {"code": exc.code, "message": _sanitize(exc.message),
                             "field": exc.field, **{k: _sanitize(v) if isinstance(v, str) else v
                                                    for k, v in exc.extra.items()}},
                   "publishable": False}
        self._send(exc.status, payload)

    def do_OPTIONS(self):  # noqa: N802
        self._send(204, {})

    def do_GET(self):  # noqa: N802
        parsed = urlparse(self.path)
        try:
            if LEDGER is None:
                raise ApiError(503, "SERVICE_STARTING", "ledger index is not ready")
            if parsed.path in ("/health", "/api/ledger/health"):
                self._send(200, LEDGER.health())
            elif parsed.path == "/api/ledger/pairs":
                filters = {k: v[0] for k, v in parse_qs(parsed.query).items()}
                self._send(200, LEDGER.list_pairs(filters))
            elif parsed.path.startswith("/api/"):
                raise ApiError(404, "NOT_FOUND", "unknown API route")
            else:
                raise ApiError(404, "NOT_FOUND", "unknown route; the ledger page is served by the web app")
        except ApiError as exc:
            self._send_error(exc)

    def do_POST(self):  # noqa: N802
        parsed = urlparse(self.path)
        try:
            if LEDGER is None:
                raise ApiError(503, "SERVICE_STARTING", "ledger index is not ready")
            if parsed.path != "/api/ledger/calculate":
                raise ApiError(404, "NOT_FOUND", "unknown API route")
            status, payload = LEDGER.calculate(_json_body(self))
            self._send(status, payload)
        except ApiError as exc:
            self._send_error(exc)
        except Exception as exc:  # fail closed, sanitised
            self._send_error(ApiError(500, "INTERNAL_ERROR", _sanitize(exc)))


def main(argv=None) -> int:
    global LEDGER
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=3212)
    parser.add_argument("--ledger-root", type=Path, default=SNAPSHOT_DEFAULT,
                        help="vendored ledger snapshot root (default: apps/api/live_ledger/snapshot)")
    parser.add_argument("--engine-root", type=Path, default=ROOT)
    parser.add_argument("--as-of", default=AS_OF_DEFAULT)
    args = parser.parse_args(argv)
    if args.host not in LOOPBACK_HOSTS:
        print("DACH012_API_REFUSED: live ledger service binds loopback only "
              "(use 127.0.0.1)", file=sys.stderr)
        return 2
    LEDGER = LiveLedger(args.ledger_root, args.engine_root, args.as_of)
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    server.daemon_threads = True
    print(f"DACH012 live ledger API: http://127.0.0.1:{args.port}/health "
          f"pairs={LEDGER.counts['pairs']} operating={LEDGER.counts['operating_candidates']}",
          flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
