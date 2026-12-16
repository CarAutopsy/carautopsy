"""Shared TCO engine core; country-specific statute lives in ``engine/countries``.

The core owns the horizon loop and the country-neutral cost lines. One-off and
recurring vehicle taxes, pack loading and publication preconditions come from
the country adapter (default: Austria). ``nova`` and ``motor_monthly`` remain
importable from here for existing callers.
"""
from datetime import date, datetime, timezone
import json
import math
import re
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from engine import provenance as prov  # noqa: E402
from engine.countries import _statutory, get_adapter  # noqa: E402
from engine.countries._statutory import anniversary  # noqa: E402
from engine.countries.at import motor_monthly, nova, select_at_offer  # noqa: E402,F401  (tax functions re-exported)

DEFAULT_COUNTRY = "AT"

_ENGINE_CONTRACT_PATH = Path(__file__).resolve().parents[1] / "tco-contract.json"
_ENGINE_CONTRACT = json.loads(_ENGINE_CONTRACT_PATH.read_text(encoding="utf-8"))
ENGINE_VERSION = _ENGINE_CONTRACT.get("engine_version")
if not isinstance(ENGINE_VERSION, str) or not ENGINE_VERSION.strip():
    raise ValueError("TCO engine contract is missing a valid engine_version")


def publication_metadata(taxes, country=DEFAULT_COUNTRY):
    """Return the engine and tax-pack identity embedded in every published artifact."""
    version = taxes.get("version") if isinstance(taxes, dict) else None
    status = taxes.get("status") if isinstance(taxes, dict) else None
    if not isinstance(version, str) or not version.strip():
        raise ValueError("Cannot publish TCO metadata without a country-pack version")
    if status not in {"draft", "verified"}:
        raise ValueError("Cannot publish TCO metadata without a recognized country-pack status")
    return {
        "engine_version": ENGINE_VERSION,
        "country_pack": get_adapter(country).pack_label(version),
        "country_pack_status": status,
    }



def _json_values_equal(left, right):
    """Compare decoded JSON values without Python's bool/int equality coercion."""
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(
            _json_values_equal(left[key], right[key]) for key in left
        )
    if isinstance(left, list):
        return len(left) == len(right) and all(
            _json_values_equal(a, b) for a, b in zip(left, right)
        )
    return left == right


def publication_artifact_is_current(existing, candidate, now=None):
    """Return True only when the stored artifact is identical and still fresh."""
    if not isinstance(existing, dict) or not isinstance(candidate, dict):
        return False
    if not _json_values_equal(existing.get("results"), candidate.get("results")):
        return False
    if not _json_values_equal(existing.get("summary"), candidate.get("summary")):
        return False

    old_envelope = existing.get("envelope")
    new_envelope = candidate.get("envelope")
    if not isinstance(old_envelope, dict) or not isinstance(new_envelope, dict):
        return False
    stable_old = {key: value for key, value in old_envelope.items() if key != "generated_utc"}
    stable_new = {key: value for key, value in new_envelope.items() if key != "generated_utc"}
    if not _json_values_equal(stable_old, stable_new):
        return False

    generated = old_envelope.get("generated_utc")
    if (
        not isinstance(generated, str)
        or re.fullmatch(
            r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:[0-5]\d)",
            generated,
        ) is None
    ):
        return False
    try:
        generated_at = datetime.fromisoformat(generated.replace("Z", "+00:00"))
    except ValueError:
        return False
    if generated_at.tzinfo is None or generated_at.utcoffset() is None:
        return False

    max_age_days = _ENGINE_CONTRACT.get("max_artifact_age_days")
    future_skew_minutes = _ENGINE_CONTRACT.get("max_future_skew_minutes")
    if (
        isinstance(max_age_days, bool) or not isinstance(max_age_days, (int, float))
        or not math.isfinite(max_age_days) or max_age_days <= 0
        or isinstance(future_skew_minutes, bool) or not isinstance(future_skew_minutes, (int, float))
        or not math.isfinite(future_skew_minutes) or future_skew_minutes < 0
    ):
        return False

    current_time = now or datetime.now(timezone.utc)
    if current_time.tzinfo is None or current_time.utcoffset() is None:
        raise ValueError("Artifact freshness comparison requires a timezone-aware clock")
    age_seconds = (current_time - generated_at).total_seconds()
    return (
        age_seconds <= max_age_days * 86400
        and age_seconds >= -future_skew_minutes * 60
    )


def load_country_config(root, country=DEFAULT_COUNTRY):
    """Return ``(taxes, defaults, inspections)`` for a country pack, validated."""
    return tuple(get_adapter(country).load(root))


def validate_config(d, i, country=DEFAULT_COUNTRY):
    get_adapter(country).validate_config(d, i)


FUEL_CONSUMPTION_DEFAULT = {"ice_diesel": 6.5, "ice_petrol": 6.0, "hev": 4.5, "phev": 5.0}


def _is_finite_number(value):
    return _statutory.is_finite_number(value)


def assert_tax_pack_publishable(taxes, country=DEFAULT_COUNTRY):
    """Require explicit statutory verification before any production publication."""
    get_adapter(country).assert_publishable(taxes)


def _parse_ownership_start(value):
    if isinstance(value, datetime):
        raise ValueError(f"Cannot calculate TCO: ownership_start must be a date, not a datetime ({value!r})")
    if value is None or isinstance(value, date):
        return value
    parsed = _statutory.parse_iso_date(value)
    if parsed is not None:
        return parsed
    raise ValueError(f"Cannot calculate TCO: invalid ownership_start {value!r}")


def _with_scenario_registration_date(v, scenario_registration_date):
    """Apply an explicit scenario date in memory only when no evidenced date exists.

    Returns ``(effective_vehicle, observed_date_iso, scenario_date_iso)`` so callers
    can distinguish observed registration records from hypothetical scenario dates.
    """
    existing = (v.get("registration") or {}).get("first_registration_date") if isinstance(v, dict) else None
    if existing is not None:
        parsed_observed = _statutory.parse_iso_date(existing)
        return v, (parsed_observed.isoformat() if parsed_observed else None), None
    if scenario_registration_date is None:
        return v, None, None
    parsed_scenario = _statutory.parse_iso_date(scenario_registration_date)
    if parsed_scenario is None:
        raise ValueError("Cannot calculate TCO: invalid scenario_registration_date")
    iso_date = parsed_scenario.isoformat()
    registration = dict(v.get("registration") or {})
    registration["first_registration_date"] = iso_date
    return {**v, "registration": registration}, None, iso_date


def _power_watts(vehicle, powertrain):
    perf = vehicle.get("performance") if isinstance(vehicle, dict) else None
    if not isinstance(perf, dict):
        return None
    if perf.get("power_w") is not None:
        return perf.get("power_w")
    if powertrain == "bev":
        return perf.get("electric_motor_continuous_power_w")
    return perf.get("combustion_engine_power_w")


def calculate_tco(
    v,
    t,
    d,
    i,
    allow_draft=False,
    country=DEFAULT_COUNTRY,
    ownership_start=None,
    scenario_registration_date=None,
    electricity_tariff=None,
):
    """Horizon TCO for one vehicle.

    ``ownership_start`` (ISO date or ``date``) defaults to the first-registration
    date, i.e. the new-car case. The ownership period is ``[start, start + years)``.
    """
    adapter = get_adapter(country)
    adapter.validate_market_config(t, d, i)
    if t.get("status") == "draft" and not allow_draft:
        raise ValueError(f"{adapter.name} tax pack is draft; TCO publication is disabled pending legal verification")
    calc_v, observed_iso, scenario_iso = _with_scenario_registration_date(v, scenario_registration_date)
    # Same gate as load(): a direct call may not emit provenance labels for
    # entries the validator would refuse (#222 Codex finding 2).
    adapter.validate_config(d, i)
    if electricity_tariff is not None:
        if isinstance(electricity_tariff, bool):
            raise ValueError('electricity_tariff must be a number, not a boolean')
        try:
            tariff_value = float(electricity_tariff)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError('electricity_tariff must be a number') from exc
        if not math.isfinite(tariff_value):
            raise ValueError('electricity_tariff must be a finite number')
        d = {**d, 'electricity': {**d['electricity'], 'default_tariff_eur_kwh': tariff_value}}
        adapter.validate_config(d, i)
    identity = calc_v.get("identity") or {}
    pt = identity.get("powertrain")
    if not pt:
        return None
    raw_years = d["horizon_years_default"]
    if isinstance(raw_years, bool) or not float(raw_years).is_integer() or raw_years <= 0:
        raise ValueError("Cannot calculate TCO: horizon_years_default must be a whole number of years")
    years, km = int(raw_years), d["annual_km_default"]
    n, list_price_minor = adapter.purchase_costs(calc_v, t)
    monthly_tax = adapter.recurring_tax_monthly(calc_v, t)
    start = _parse_ownership_start(ownership_start) or adapter.first_registration(calc_v)
    period_end = anniversary(start, years)
    period_tax = adapter.recurring_tax_for_period(calc_v, t, start, period_end)
    mt = monthly_tax * 12 * years if period_tax is None else period_tax
    # Continuous insurance coverage disclosure for AT BEV motor tax: the engine
    # has no insurance-interval model, so coverage is assumed continuous over
    # the ownership period and prorated against the VersStG 1953 § 6(5) onset.
    motor_tax_coverage = None
    try:
        if pt == "bev" and country == "AT":
            effective = date.fromisoformat(t["motorbezogene_versicherungssteuer"]["bev_m1"]["effective_from"])
            if start >= effective:
                motor_tax_coverage = {"mode": "full_ownership_period", "covered_from": start.isoformat(),
                                      "covered_to": period_end.isoformat(), "prorated": False,
                                      "continuous_coverage_assumed": True}
            elif period_end <= effective:
                motor_tax_coverage = {"mode": "none", "covered_from": None, "covered_to": None,
                                      "prorated": False, "continuous_coverage_assumed": True}
            else:
                motor_tax_coverage = {"mode": "prorated_from_effective_date",
                                      "covered_from": effective.isoformat(),
                                      "covered_to": period_end.isoformat(), "prorated": True,
                                      "continuous_coverage_assumed": True}
    except (KeyError, TypeError, ValueError):
        motor_tax_coverage = None
    if pt == "bev":
        cons = (calc_v.get("energy") or {}).get("consumption_wh_km") or {}
        raw_consumption = cons.get("real_world") or cons.get("wltp_combined")
        if (isinstance(raw_consumption, bool) or
                not isinstance(raw_consumption, (int, float)) or
                not _is_finite_number(raw_consumption) or raw_consumption <= 0):
            raise ValueError("Cannot calculate TCO: finite positive BEV consumption is required")
        wh = float(raw_consumption)
        energy = wh / 1000 * km * d["electricity"]["default_tariff_eur_kwh"] * years
    elif pt == "phev":
        # PHEV energy model (PR #321 re-audit finding 5): a generic WLTP
        # combined fuel or electricity figure blends charge-depleting and
        # charge-sustaining operation, so it is NOT evidence of the
        # charge-sustaining fuel consumption, and NOT evidence of the
        # electric-mode consumption either. Both mode-specific values must be
        # present explicitly (the catalogue adapter maps them only with
        # per-field provenance); if they are absent the scenario is an
        # unsupported PHEV and the engine fails closed instead of inventing
        # values.
        elec_share = d.get("phev_electric_share")
        if elec_share is None:
            raise ValueError("Cannot calculate TCO: PHEV scenario requires an explicit electric-distance share (phev_electric_share)")
        if (isinstance(elec_share, bool) or not isinstance(elec_share, (int, float))
                or not _is_finite_number(elec_share)):
            raise ValueError("Cannot calculate TCO: phev_electric_share must be numeric")
        share = float(elec_share)
        if not (0.0 < share < 1.0):
            raise ValueError("Cannot calculate TCO: phev_electric_share must be between 0 and 1")
        cons_e = (calc_v.get("energy") or {}).get("consumption_wh_km") or {}
        raw_e = cons_e.get("electric_mode")
        cons_f = ((calc_v.get("extensions") or {}).get("fuel_consumption_l_100km") or {})
        raw_f = cons_f.get("charge_sustaining")
        missing = []
        if (isinstance(raw_e, bool) or not isinstance(raw_e, (int, float)) or
                not _is_finite_number(raw_e) or raw_e <= 0):
            missing.append("electric-mode consumption (energy.consumption_wh_km.electric_mode)")
        if (isinstance(raw_f, bool) or not isinstance(raw_f, (int, float)) or
                not _is_finite_number(raw_f) or raw_f <= 0):
            missing.append("charge-sustaining fuel consumption (extensions.fuel_consumption_l_100km.charge_sustaining)")
        if missing:
            raise ValueError(
                "Cannot calculate TCO: unsupported PHEV scenario; missing explicit "
                + " and ".join(missing)
                + "; generic WLTP combined values are neither charge-sustaining nor electric-mode evidence"
            )
        wh = float(raw_e)
        l100 = float(raw_f)
        electric_km = km * share
        fuel_km = km * (1.0 - share)
        energy = (wh / 1000 * electric_km * d["electricity"]["default_tariff_eur_kwh"] * years +
                  l100 / 100 * fuel_km * d["fuel"]["petrol_eur_l"] * years)
    else:
        cons = ((calc_v.get("extensions") or {}).get("fuel_consumption_l_100km") or {})
        raw_consumption = cons.get("real_world") or cons.get("wltp_combined")
        if (isinstance(raw_consumption, bool) or
                not isinstance(raw_consumption, (int, float)) or
                not math.isfinite(raw_consumption) or raw_consumption <= 0):
            raise ValueError("Cannot calculate TCO: finite positive fuel consumption is required")
        l100 = float(raw_consumption)
        energy = l100 / 100 * km * d["fuel"]["diesel_eur_l" if pt == "ice_diesel" else "petrol_eur_l"] * years
    key = "bev_annual_eur" if pt == "bev" else "ice_annual_eur"
    maint = d["maintenance"][key] * years
    insurance = d["insurance_proxy"][key] * years
    tyre = d["tyres"]
    tyres = km * years / tyre["replacement_interval_km"] * tyre["average_cost_eur"]
    due_dates = adapter.inspection_due_dates(calc_v, i, start, period_end)
    inspection = i["defaults"]["average_cost_eur"] * len(due_dates)
    schedule_path = "rules.intervals_years" if "intervals_years" in i["rules"] else "rules.intervals_months"
    if pt == "bev":
        energy_path = "electricity.default_tariff_eur_kwh"
    elif pt == "phev":
        energy_path = "electricity.default_tariff_eur_kwh"
    elif pt == "ice_diesel":
        energy_path = "fuel.diesel_eur_l"
    else:
        energy_path = "fuel.petrol_eur_l"
    energy_class = prov.class_of(d, energy_path)
    if pt in ('bev', 'phev') and electricity_tariff is not None:
        energy_class = prov.USER_ASSUMPTION
    cost_provenance = {
        **adapter.tax_provenance(t),
        # A PHEV burns both energies, so its energy line inherits the weakest
        # provenance of the electricity tariff and the petrol price (re-audit
        # finding 5: provenance must track petrol as well as electricity).
        "energy": (prov.weakest(energy_class, prov.class_of(d, "fuel.petrol_eur_l"))
                   if pt == "phev" else energy_class),
        "maintenance": prov.class_of(d, f"maintenance.{key}"),
        "insurance": prov.class_of(d, f"insurance_proxy.{key}"),
        "tyres": prov.weakest(prov.class_of(d, "tyres.replacement_interval_km"),
                              prov.class_of(d, "tyres.average_cost_eur")),
        "inspection": prov.weakest(prov.class_of(i, schedule_path),
                                   prov.class_of(i, "defaults.average_cost_eur")),
    }
    total = n + mt + energy + maint + insurance + tyres + inspection
    for label, value in (("nova", n), ("motor_tax", mt), ("energy", energy), ("maintenance", maint),
                         ("insurance", insurance), ("tyres", tyres), ("inspection", inspection), ("total", total)):
        if not math.isfinite(value):
            raise ValueError(f"Cannot calculate TCO: {label} cost is not finite")
    # Only an independently evidenced registration date implies an observed production year.
    production_year = int(observed_iso[:4]) if observed_iso else None
    effective_registration_date = observed_iso or scenario_iso
    date_source = "observed" if observed_iso else ("scenario" if scenario_iso else None)
    fuel_type = {
        "bev": "ELECTRIC", "ice_diesel": "DIESEL", "ice_petrol": "PETROL",
        "hev": "HYBRID", "phev": "PLUG_IN_HYBRID",
    }.get(pt, "UNKNOWN")
    return {
        "variant_id": calc_v.get("variant_id"), "make": identity.get("make"), "model": identity.get("model"),
        "variant_name": identity.get("variant_name"), "powertrain": pt,
        "production_year": production_year,
        "first_registration_date": effective_registration_date or adapter.first_registration(calc_v).isoformat(),
        "first_registration_date_source": date_source,
        "scenario_registration_date": scenario_iso,
        "fuel_type": fuel_type,
        "power_kw": round((_power_watts(calc_v, pt) or 0) / 1000, 1),
        "co2_gkm": calc_v.get("emissions", {}).get("co2_wltp_gpkm"),
        "list_price_eur": round(list_price_minor / 100, 2) if list_price_minor is not None else None,
        "nova_eur": n, "motor_tax_monthly_eur": monthly_tax,
        "motor_tax_horizon_eur": round(mt, 2),
        "energy_5y_eur": round(energy, 2), "maintenance_5y_eur": round(maint, 2),
        "insurance_5y_eur": round(insurance, 2), "tyres_5y_eur": round(tyres, 2),
        "inspection_5y_eur": round(inspection, 2),
        "inspection_count": len(due_dates),
        "inspection_due_dates": [due.isoformat() for due in due_dates],
        "ownership_start": start.isoformat(),
        **{f"inspection_{schedule_path.split('.')[1]}": list(i["rules"][schedule_path.split('.')[1]])},
        "inspection_unit_cost_eur": i["defaults"]["average_cost_eur"],
        "inspection_unit_cost_min_eur": i["defaults"].get("average_cost_min_eur"),
        "inspection_unit_cost_max_eur": i["defaults"].get("average_cost_max_eur"),
        "total_5y_eur": round(total, 2),
        "motor_tax_coverage": motor_tax_coverage,
        "monthly_eur": round(total / (years * 12), 2),
        "operating_eur_per_km": round(total, 2) / (km * years),
        "country_pack": adapter.pack_label(t.get("version", "unknown")),
        "currency": adapter.currency,
        "inputs": {"annual_km": km, "years": years},
        "data_confidence": (calc_v.get("provenance") or {}).get("confidence"),
        "cost_provenance": cost_provenance,
        "contains_unsourced": prov.UNSOURCED_DEFAULT in cost_provenance.values(),
    }
