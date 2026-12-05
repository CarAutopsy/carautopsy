"""Offline monthly energy expenditure model and canonical report outputs.

Everything a report shows is produced here. The renderer (``report.py``) must
only format the canonical payload and never recompute it.

Rounding: component amounts are rounded to cents (ROUND_HALF_UP) per month;
a month total is the sum of its rounded components and the annual total is the
sum of the rounded monthly totals, so every table reconciles exactly.
"""
from __future__ import annotations

import hashlib
import json
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Mapping, Optional, Sequence

from .observation import Observation, ObservationError, SCHEMA_VERSION, to_decimal
from .tariff import Tariff, select_tariff, validate_tariff_set
from datetime import date
import calendar

CENT = Decimal("0.01")
ZERO = Decimal(0)
ONE = Decimal(1)
MONTHS = tuple(range(1, 13))
SEASONS = {"WINTER": (12, 1, 2), "SPRING": (3, 4, 5), "SUMMER": (6, 7, 8), "AUTUMN": (9, 10, 11)}
COMPONENTS = ("grid_energy", "solar_opportunity_cost", "fixed", "subscription", "session", "demand", "idle")
SENSITIVITY_STEPS = (Decimal("-0.20"), Decimal("-0.10"), Decimal(0), Decimal("0.10"), Decimal("0.20"))


KWH = Decimal("0.001")


def kq(x: Decimal) -> str:
    """Canonical kWh text: 3 decimals, ROUND_HALF_UP."""
    return str(x.quantize(KWH, rounding=ROUND_HALF_UP))


def q(x: Decimal) -> Decimal:
    return x.quantize(CENT, rounding=ROUND_HALF_UP)


def _dec12(values: Any, field: str, *, allow_negative=False) -> list:
    if not isinstance(values, Sequence) or isinstance(values, (str, bytes)) or len(values) != 12:
        raise ObservationError("PROFILE_LENGTH", f"{field} needs exactly 12 monthly values")
    out = [to_decimal(v, field) for v in values]
    if not allow_negative and any(v < 0 for v in out):
        raise ObservationError("NEGATIVE_DEMAND", f"{field} contains a negative value")
    return out


def validate_distribution(dist: Mapping[str, Any]) -> dict:
    if not dist:
        raise ObservationError("DISTRIBUTION_EMPTY", "no charging locations")
    out = {k: to_decimal(v, f"distribution.{k}") for k, v in dist.items()}
    if any(v < 0 for v in out.values()):
        raise ObservationError("DISTRIBUTION_NEGATIVE", "negative charging share")
    if sum(out.values()) != ONE:
        raise ObservationError("DISTRIBUTION_SUM", f"shares sum to {sum(out.values())}, must be exactly 1")
    return out


def mains_energy(vehicle_kwh: Sequence[Decimal], basis: str, loss_factor: Optional[Decimal]) -> list:
    """Return energy drawn at the mains. Losses are applied exactly once."""
    if basis == "MAINS":
        if loss_factor not in (None,):
            raise ObservationError("DOUBLE_CHARGING_LOSS", "MAINS-inclusive consumption must not carry a loss factor")
        return list(vehicle_kwh)
    if basis == "BATTERY":
        if loss_factor is None:
            raise ObservationError("LOSS_FACTOR_REQUIRED", "BATTERY basis needs an explicit charging loss factor")
        lf = to_decimal(loss_factor, "charging_loss_factor")
        if not (ZERO <= lf < Decimal("0.5")):
            raise ObservationError("LOSS_FACTOR_INVALID", f"{lf}")
        return [v * (ONE + lf) for v in vehicle_kwh]
    raise ObservationError("CONSUMPTION_BASIS_INVALID", f"{basis!r}")


def _month_tariff(tariffs, year, month, country, region, scope) -> Tariff:
    first, last = date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])
    a = select_tariff(tariffs, day=first, country=country, region=region, product_scope=scope)
    b = select_tariff(tariffs, day=last, country=country, region=region, product_scope=scope)
    if a.tariff_id != b.tariff_id:
        raise ObservationError("TARIFF_CHANGE_IN_MONTH", f"{year}-{month:02d}: {a.tariff_id} -> {b.tariff_id}")
    return a


def _exact(sc: Mapping[str, Any], tariffs: Sequence[Tariff], price_scale: Decimal = ONE) -> dict:
    """Exact (unrounded) per-month components and kWh. ``price_scale`` scales retail energy prices only."""
    year, country, region = sc["year"], sc["country"], sc.get("region")
    dist = validate_distribution(sc["distribution"])
    veh = _dec12(sc["monthly_vehicle_kwh"], "monthly_vehicle_kwh")
    need = mains_energy(veh, sc["consumption_basis"], sc.get("charging_loss_factor"))
    prem = _dec12(sc["premises_demand_kwh"], "premises_demand_kwh")
    pv = _dec12(sc["pv_generation_kwh"], "pv_generation_kwh")
    avail = _dec12(sc["vehicle_availability_kwh"], "vehicle_availability_kwh")
    cap = _dec12(sc["charger_capacity_kwh"], "charger_capacity_kwh")
    export_price = to_decimal(sc["pv_export_opportunity_price"], "pv_export_opportunity_price")
    if export_price < 0:
        raise ObservationError("NEGATIVE_PRICE", "pv_export_opportunity_price")
    claimed = sc.get("claimed_solar_kwh")
    claimed = _dec12(claimed, "claimed_solar_kwh") if claimed is not None else None
    loc_tariff = sc["location_tariffs"]  # location -> tariff_id
    sessions = sc.get("sessions_per_month", {})
    demand_kw = sc.get("demand_kw", {})
    idle_min = sc.get("idle_minutes_per_month", {})
    home = sc.get("solar_location", "HOME")
    validate_tariff_set(list(tariffs))
    if sc.get("currency") and any(t.currency != sc["currency"] for t in tariffs):
        raise ObservationError("CURRENCY_MISMATCH", "tariff currency differs from scenario currency")

    months = []
    for i, m in enumerate(MONTHS):
        comp = {c: ZERO for c in COMPONENTS}
        kwh = {"total_mains": need[i], "solar": ZERO, "grid": ZERO}
        seen_fees = set()
        for loc, share in dist.items():
            if share == 0:
                continue
            scope = loc_tariff.get(loc)
            if scope is None or not any(t.product_scope == scope for t in tariffs):
                raise ObservationError("TARIFF_BINDING_MISSING", f"location {loc!r} has no tariff scope")
            t = _month_tariff(tariffs, year, m, country, region, scope)
            loc_kwh = need[i] * share
            solar = ZERO
            if loc == home:
                headroom = max(pv[i] - prem[i], ZERO)  # PV is not EV energy: premises load first
                solar = min(loc_kwh, headroom, avail[i], cap[i])
                if claimed is not None and claimed[i] > solar:
                    raise ObservationError("SOLAR_OVER_ALLOCATION", f"month {m}: claimed {claimed[i]} > bound {solar}")
                if claimed is not None:
                    solar = claimed[i]
            grid = loc_kwh - solar
            comp["grid_energy"] += grid * t.energy_price * price_scale
            comp["solar_opportunity_cost"] += solar * export_price
            kwh["solar"] += solar
            kwh["grid"] += grid
            for f in t.fees:
                if f.kind in ("FIXED_MONTHLY", "SUBSCRIPTION_MONTHLY"):
                    if (t.tariff_id, f.fee_id) in seen_fees:
                        continue  # shared fee allocated once per tariff
                    seen_fees.add((t.tariff_id, f.fee_id))
                    comp["fixed" if f.kind == "FIXED_MONTHLY" else "subscription"] += f.amount
                elif f.kind == "SESSION":
                    comp["session"] += f.amount * to_decimal(sessions.get(loc, 0), "sessions")
                elif f.kind == "DEMAND_PER_KW_MONTH":
                    comp["demand"] += f.amount * to_decimal(demand_kw.get(loc, 0), "demand_kw")
                elif f.kind == "IDLE_PER_MINUTE":
                    comp["idle"] += f.amount * to_decimal(idle_min.get(loc, 0), "idle_minutes")
        months.append({"month": m, "kwh": kwh, "components": comp})
    return {"months": months}


def monthly_expenditure(sc, tariffs, price_scale: Decimal = ONE) -> dict:
    ex = _exact(sc, tariffs, price_scale)
    rows, annual = [], {c: ZERO for c in COMPONENTS}
    annual_total = ZERO
    for r in ex["months"]:
        comp = {c: q(v) for c, v in r["components"].items()}
        total = sum(comp.values(), ZERO)
        rows.append({
            "month": r["month"],
            "mains_kwh": kq(r["kwh"]["total_mains"]), "solar_kwh": kq(r["kwh"]["solar"]),
            # displayed grid = displayed mains - displayed solar so each row reconciles exactly
            "grid_kwh": str(Decimal(kq(r["kwh"]["total_mains"])) - Decimal(kq(r["kwh"]["solar"]))),
            "components": {c: str(v) for c, v in comp.items()}, "total": str(total),
            "_total": total, "_comp": comp,
        })
        for c, v in comp.items():
            annual[c] += v
        annual_total += total
    return {"rows": rows, "annual_components": annual, "annual_total": annual_total, "exact": ex}


def _public_rows(rows):
    return [{k: v for k, v in r.items() if not k.startswith("_")} for r in rows]


def _seasonal(rows) -> dict:
    out = {}
    for name, ms in SEASONS.items():
        sel = [r for r in rows if r["month"] in ms]
        out[name] = {
            "months": list(ms),
            "mains_kwh": kq(sum((Decimal(r["mains_kwh"]) for r in sel), ZERO)),
            "grid_kwh": kq(sum((Decimal(r["grid_kwh"]) for r in sel), ZERO)),
            "solar_kwh": kq(sum((Decimal(r["solar_kwh"]) for r in sel), ZERO)),
            "cost": str(sum((r["_total"] for r in sel), ZERO)),
        }
    return out


def fuel_annual_cost(cmp: Mapping[str, Any], price_scale: Decimal = ONE) -> Decimal:
    if not cmp.get("currency"):
        raise ObservationError("CURRENCY_MISSING", "fuel comparator needs an explicit currency")
    km = to_decimal(cmp["annual_km"], "annual_km")
    l100 = to_decimal(cmp["fuel_l_per_100km"], "fuel_l_per_100km")
    price = to_decimal(cmp["fuel_price_per_litre"], "fuel_price_per_litre")
    if km < 0 or l100 < 0 or price < 0:
        raise ObservationError("NEGATIVE_DEMAND", "fuel comparator")
    return q(km / Decimal(100) * l100 * price * price_scale)


def check_sources(sc: Mapping[str, Any], tariffs: Sequence[Tariff], observations: Sequence[Observation]) -> None:
    """Every tariff must trace to a supplied retail-capable observation bound to the scenario's geography/currency."""
    index = {f"{o.dataset_id}@{o.artifact_sha256}": o for o in observations}
    for o in observations:
        if o.currency != sc["currency"]:
            raise ObservationError("CURRENCY_MISMATCH", f"observation {o.dataset_id} is {o.currency}, scenario {sc['currency']}")
        if o.country != sc["country"] or (o.region is not None and o.region != sc.get("region")):
            raise ObservationError("GEOGRAPHY_MISMATCH", f"observation {o.dataset_id} bound to {o.country}/{o.region}")
    for t in tariffs:
        if not t.observation_ids:
            raise ObservationError("TARIFF_SOURCE_MISSING", f"{t.tariff_id} has no source observation")
        for oid in t.observation_ids:
            o = index.get(oid)
            if o is None:
                raise ObservationError("TARIFF_SOURCE_MISSING", f"{t.tariff_id}: {oid} not among supplied observations")
            if o.price_layer in ("WHOLESALE", "STATISTICAL_AVERAGE"):
                raise ObservationError("WHOLESALE_AS_RETAIL", f"{t.tariff_id} derives from {o.price_layer} {o.dataset_id}")
            if o.value != t.energy_price or o.tax_basis != t.tax_basis or o.currency != t.currency:
                raise ObservationError("TARIFF_SOURCE_MISMATCH", f"{t.tariff_id} differs from {oid}")


def build_canonical(sc: Mapping[str, Any], tariffs: Sequence[Tariff], observations: Sequence[Observation],
                    *, strategies: Optional[Mapping[str, Mapping]] = None,
                    fuel: Optional[Mapping[str, Any]] = None, report_id: str = "UNSET") -> dict:
    """Produce the canonical calculation payload consumed (not recalculated) by the report renderer."""
    check_sources(sc, tariffs, observations)
    if fuel is not None and fuel.get("currency") != sc["currency"]:
        raise ObservationError("CURRENCY_MISMATCH", f"fuel comparator {fuel.get('currency')!r} vs scenario {sc['currency']}")
    base = monthly_expenditure(sc, tariffs)
    rows = base["rows"]

    # charging strategy comparison
    strat_out = []
    for sid, dist in (strategies or {"BASELINE": sc["distribution"]}).items():
        s2 = dict(sc, distribution=dist)
        res = monthly_expenditure(s2, tariffs)
        strat_out.append({"strategy_id": sid, "distribution": {k: str(v) for k, v in validate_distribution(dist).items()},
                          "annual_total": str(res["annual_total"]),
                          "annual_grid_kwh": kq(sum((Decimal(r["grid_kwh"]) for r in res["rows"]), ZERO))})
    strat_out.sort(key=lambda s: (Decimal(s["annual_total"]), s["strategy_id"]))
    for rank, s in enumerate(strat_out, 1):
        s["rank"] = rank

    # electricity-price sensitivity (energy price only; fees and solar opportunity cost fixed)
    elec = []
    for step in SENSITIVITY_STEPS:
        res = monthly_expenditure(sc, tariffs, ONE + step)
        elec.append({"price_change": str(step), "annual_total": str(res["annual_total"])})

    fuel_sens, breakeven = [], None
    if fuel is not None:
        for step in SENSITIVITY_STEPS:
            fc = fuel_annual_cost(fuel, ONE + step)
            fuel_sens.append({"price_change": str(step), "annual_fuel_cost": str(fc),
                              "annual_difference_fuel_minus_electric": str(fc - base["annual_total"])})
        fuel_cost = fuel_annual_cost(fuel)
        # annual cost is linear in the energy price scale k: A + k*B
        a0 = monthly_exact_total(sc, tariffs, ZERO)
        b = monthly_exact_total(sc, tariffs, ONE) - a0
        grid_kwh = sum((r["kwh"]["grid"] for r in base["exact"]["months"]), ZERO)
        if b == 0 or grid_kwh == 0:
            breakeven = {"status": "NOT_APPLICABLE", "reason": "no grid energy cost to scale",
                         "price_per_kwh": None, "scale_factor": None}
        else:
            k = (fuel_cost - a0) / b
            if k <= 0:
                breakeven = {"status": "NOT_ACHIEVABLE", "reason": "fees and opportunity costs alone exceed fuel cost",
                             "price_per_kwh": None, "scale_factor": None}
            else:
                breakeven = {"status": "OK", "reason": None,
                             "price_per_kwh": str((k * b / grid_kwh).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)),
                             "scale_factor": str(k.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)),
                             "definition": "uniform average grid price per kWh at which EV annual energy cost equals fuel annual cost"}
        fuel_block = {"annual_km": str(fuel["annual_km"]), "fuel_l_per_100km": str(fuel["fuel_l_per_100km"]),
                      "fuel_price_per_litre": str(fuel["fuel_price_per_litre"]), "currency": fuel["currency"], "annual_fuel_cost": str(fuel_cost)}
    else:
        fuel_block = None

    # source completeness and evidence status
    src = []
    for o in observations:
        src.append({"provider_id": o.provider_id, "dataset_id": o.dataset_id, "artifact_sha256": o.artifact_sha256,
                    "price_layer": o.price_layer, "data_kind": o.data_kind, "currency": o.currency,
                    "allowed_purpose": o.allowed_purpose, "tax_basis": o.tax_basis, "license_evidence_id": o.license_evidence_id,
                    "license_valid_until": o.license_valid_until.isoformat() if o.license_valid_until else None,
                    "attribution": o.attribution, "geography": {"country": o.country, "region": o.region}})
    kinds = {o.data_kind for o in observations}
    missing = []
    if not observations:
        missing.append("NO_OBSERVATIONS")
    if "SYNTHETIC" in kinds:
        missing.append("SYNTHETIC_INPUT")
    if "FORECAST" in kinds:
        missing.append("FORECAST_INPUT")
    for o in observations:
        if o.allowed_purpose != "COMMERCIAL_REPORT":
            missing.append(f"PURPOSE_NOT_COMMERCIAL_REPORT:{o.dataset_id}")
        if o.license_valid_until is None or o.license_valid_until < date(sc["year"], 12, 31):
            missing.append(f"LICENSE_EXPIRES_BEFORE_PERIOD:{o.dataset_id}")
    completeness = {
        "observation_count": len(src), "sources": src, "data_kinds": sorted(kinds),
        "missing": missing, "verified_eligible": not missing,
    }
    status = "VERIFIED_ELIGIBLE" if not missing else "SYNTHETIC_ILLUSTRATIVE"
    if sc.get("verified_requested") and missing:
        status = "BLOCKED_FOR_VERIFIED"

    payload = {
        "schema_version": SCHEMA_VERSION, "report_id": report_id, "report_status": status,
        "currency": sc["currency"], "tax_basis": sorted({t.tax_basis for t in tariffs}),
        "geography": {"country": sc["country"], "region": sc.get("region")}, "year": sc["year"],
        "assumptions": {"consumption_basis": sc["consumption_basis"],
                        "charging_loss_factor": None if sc.get("charging_loss_factor") is None else str(sc["charging_loss_factor"]),
                        "pv_export_opportunity_price": str(sc["pv_export_opportunity_price"]),
                        "rounding": "ROUND_HALF_UP to cent per component per month; annual = sum of rounded months"},
        "monthly_energy_expenditure": _public_rows(rows),
        "annual_energy_expenditure": {"components": {c: str(v) for c, v in base["annual_components"].items()},
                                      "total": str(base["annual_total"])},
        "seasonal_consumption": _seasonal(rows),
        "charging_strategy_comparison": strat_out,
        "fuel_comparator": fuel_block,
        "fuel_price_sensitivity": fuel_sens,
        "electricity_price_sensitivity": elec,
        "break_even_electricity_price": breakeven,
        "source_completeness": completeness,
        "attribution": sorted({o.attribution for o in observations}),
    }
    payload["integrity"] = {"sha256": canonical_hash(payload), "algorithm": "sha256(json sorted keys, integrity excluded)"}
    return payload


def monthly_exact_total(sc, tariffs, price_scale: Decimal) -> Decimal:
    ex = _exact(sc, tariffs, price_scale)
    return sum((sum(r["components"].values(), ZERO) for r in ex["months"]), ZERO)


def canonical_hash(payload: Mapping[str, Any]) -> str:
    body = {k: v for k, v in payload.items() if k != "integrity"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def require_verified(payload: Mapping[str, Any]) -> None:
    if payload["report_status"] != "VERIFIED_ELIGIBLE":
        raise ObservationError("VERIFIED_REPORT_BLOCKED", ";".join(payload["source_completeness"]["missing"]) or payload["report_status"])
