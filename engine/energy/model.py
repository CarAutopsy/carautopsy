"""Offline monthly energy expenditure model and canonical report outputs.

Everything a report shows is produced here. The renderer (``report.py``) must
only format the canonical payload and never recompute it.

Rounding: component amounts are rounded to cents (ROUND_HALF_UP) per month;
a month total is the sum of its rounded components and the annual total is the
sum of the rounded monthly totals, so every money table reconciles exactly.
kWh figures (monthly, seasonal, strategy) are summed unrounded and rounded once
to 0.001 kWh, so a displayed row may differ from mains = grid + solar by 0.001.
"""
from __future__ import annotations

import hashlib
import json
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Mapping, Optional, Sequence

from .observation import Observation, ObservationError, SCHEMA_VERSION, to_decimal
from .tariff import FEE_KINDS, Tariff, select_tariff, validate_tariff_set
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
BE_PRICE = Decimal("0.000001")  # break-even precision; reproduces fuel cost within rounding tolerance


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
    if a is not b or not (a.valid_from <= first and last <= a.valid_to):
        # a single tariff must cover the whole month (catches mid-month changes even when tariff_id is reused)
        raise ObservationError("TARIFF_CHANGE_IN_MONTH", f"{year}-{month:02d}: {a.tariff_id} does not cover the whole month")
    return a


REQUIRED_SCENARIO_FIELDS = ("year", "country", "currency", "distribution", "monthly_vehicle_kwh", "consumption_basis",
                            "premises_demand_kwh", "pv_generation_kwh", "vehicle_availability_kwh",
                            "charger_capacity_kwh", "pv_export_opportunity_price", "location_tariffs")
BILLING_QUANTITY = {"SESSION": ("sessions_per_month", "session"), "DEMAND_PER_KW_MONTH": ("demand_kw", "demand"),
                    "IDLE_PER_MINUTE": ("idle_minutes_per_month", "idle")}


def validate_scenario(sc: Mapping[str, Any]) -> None:
    """Typed rejection of missing scenario fields (never a raw KeyError)."""
    for f in REQUIRED_SCENARIO_FIELDS:
        if sc.get(f) is None or sc.get(f) == "":
            raise ObservationError("SCENARIO_FIELD_MISSING", f"scenario.{f} is required")


def _exact(sc: Mapping[str, Any], tariffs: Sequence[Tariff], price_scale: Decimal = ONE) -> dict:
    """Exact (unrounded) per-month components and kWh. ``price_scale`` scales retail energy prices only."""
    validate_scenario(sc)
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
    # location -> tariff product_scope (not a tariff_id; the applied tariff_id is resolved per month)
    loc_tariff = sc["location_tariffs"]
    sessions = sc.get("sessions_per_month", {})
    demand_kw = sc.get("demand_kw", {})
    idle_min = sc.get("idle_minutes_per_month", {})
    home = sc.get("solar_location", "HOME")
    validate_tariff_set(list(tariffs))
    if home not in loc_tariff:
        raise ObservationError("SOLAR_LOCATION_UNKNOWN", f"solar_location {home!r} is not a bound charging location")
    for t in tariffs:
        if t.energy_price < 0:
            raise ObservationError("NEGATIVE_PRICE", f"{t.tariff_id} energy_price {t.energy_price}")
        for f in t.fees:
            if f.kind not in FEE_KINDS:
                raise ObservationError("FEE_KIND_INVALID", f"{f.fee_id}: {f.kind!r}")
            if f.currency != t.currency or f.currency != sc["currency"]:
                raise ObservationError("CURRENCY_MISMATCH", f"fee {f.fee_id} is {f.currency}, tariff {t.tariff_id} {t.currency}")
            if f.amount < 0:
                raise ObservationError("NEGATIVE_FEE", f.fee_id)
    if claimed is not None and dist.get(home, ZERO) == 0 and any(c > 0 for c in claimed):
        raise ObservationError("SOLAR_OVER_ALLOCATION", f"solar claimed but solar location {home!r} has no charging share")
    if any(t.currency != sc["currency"] for t in tariffs):
        raise ObservationError("CURRENCY_MISMATCH", "tariff currency differs from scenario currency")

    months = []
    fee_sig = {}  # fee_id -> (kind, amount, currency): one id means one fee across all tariffs and all months
    for i, m in enumerate(MONTHS):
        comp = {c: ZERO for c in COMPONENTS}
        kwh = {"total_mains": need[i], "solar": ZERO, "grid": ZERO}
        charged = set()  # fixed/subscription fee_ids already charged this month (shared fee charged once)
        applied = {}  # location -> tariff_id applied this month
        for loc, share in dist.items():
            if share == 0:
                continue
            scope = loc_tariff.get(loc)
            if scope is None or not any(t.product_scope == scope for t in tariffs):
                raise ObservationError("TARIFF_BINDING_MISSING", f"location {loc!r} has no tariff scope")
            t = _month_tariff(tariffs, year, m, country, region, scope)
            applied[loc] = t.tariff_id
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
                sig = (f.kind, f.amount, f.currency)
                if fee_sig.setdefault(f.fee_id, sig) != sig:
                    raise ObservationError("FEE_ID_CONFLICT", f"fee {f.fee_id}: {fee_sig[f.fee_id]} vs {sig}")
                if f.kind in ("FIXED_MONTHLY", "SUBSCRIPTION_MONTHLY"):
                    if f.fee_id in charged:
                        continue  # shared fee allocated once
                    charged.add(f.fee_id)
                    comp["fixed" if f.kind == "FIXED_MONTHLY" else "subscription"] += f.amount
                else:
                    field, c = BILLING_QUANTITY[f.kind]
                    qty = {"session": sessions, "demand": demand_kw, "idle": idle_min}[c].get(loc)
                    if qty is None:
                        raise ObservationError("BILLING_QUANTITY_MISSING", f"{field}.{loc} needed for fee {f.fee_id}")
                    qty = to_decimal(qty, field)
                    if qty < 0:
                        raise ObservationError("NEGATIVE_DEMAND", f"{field}.{loc}")
                    comp[c] += f.amount * qty
        months.append({"month": m, "kwh": kwh, "components": comp, "applied_tariffs": dict(sorted(applied.items()))})
    return {"months": months}


def monthly_expenditure(sc, tariffs, observations, price_scale: Decimal = ONE) -> dict:
    """Public entry point: tariffs must trace to the supplied observations (same gate as build_canonical)."""
    check_sources(sc, tariffs, observations)
    return _monthly(sc, tariffs, price_scale)


def _monthly(sc, tariffs, price_scale: Decimal = ONE) -> dict:
    ex = _exact(sc, tariffs, price_scale)
    rows, annual = [], {c: ZERO for c in COMPONENTS}
    annual_total = ZERO
    for r in ex["months"]:
        comp = {c: q(v) for c, v in r["components"].items()}
        total = sum(comp.values(), ZERO)
        rows.append({
            "month": r["month"],
            "mains_kwh": kq(r["kwh"]["total_mains"]), "solar_kwh": kq(r["kwh"]["solar"]),
            "grid_kwh": kq(r["kwh"]["grid"]), "applied_tariffs": r["applied_tariffs"],
            "components": {c: str(v) for c, v in comp.items()}, "total": str(total),
            "_total": total, "_comp": comp, "_kwh": r["kwh"],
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
            "mains_kwh": kq(sum((r["_kwh"]["total_mains"] for r in sel), ZERO)),
            "grid_kwh": kq(sum((r["_kwh"]["grid"] for r in sel), ZERO)),
            "solar_kwh": kq(sum((r["_kwh"]["solar"] for r in sel), ZERO)),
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
    validate_scenario(sc)
    index = {}
    for o in observations:
        key = f"{o.dataset_id}@{o.artifact_sha256}"
        if key in index:
            raise ObservationError("DUPLICATE_OBSERVATION", key)
        index[key] = o
    for o in observations:
        if o.allowed_purpose != "COMMERCIAL_REPORT":
            raise ObservationError("PURPOSE_NOT_PERMITTED", f"observation {o.dataset_id} allows {o.allowed_purpose} only")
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
            if o.effective_from is None or o.effective_to is None \
                    or not (o.effective_from <= t.valid_from and t.valid_to <= o.effective_to):
                raise ObservationError("TARIFF_OUTSIDE_SOURCE_WINDOW",
                                       f"{t.tariff_id} {t.valid_from}..{t.valid_to} not within {oid} effective "
                                       f"{o.effective_from}..{o.effective_to}")


def build_canonical(sc: Mapping[str, Any], tariffs: Sequence[Tariff], observations: Sequence[Observation],
                    *, strategies: Optional[Mapping[str, Mapping]] = None,
                    fuel: Optional[Mapping[str, Any]] = None, report_id: str = "UNSET") -> dict:
    """Produce the canonical calculation payload consumed (not recalculated) by the report renderer."""
    check_sources(sc, tariffs, observations)
    if fuel is not None and fuel.get("currency") != sc["currency"]:
        raise ObservationError("CURRENCY_MISMATCH", f"fuel comparator {fuel.get('currency')!r} vs scenario {sc['currency']}")
    base = _monthly(sc, tariffs)
    rows = base["rows"]

    # charging strategy comparison
    strat_out = []
    for sid, dist in (strategies or {"BASELINE": sc["distribution"]}).items():
        # every strategy (baseline included) is ranked on the same basis: the physical solar bound.
        # Claimed solar is behavioural data for the headline only, so it is never used for ranking.
        s2 = {k: v for k, v in sc.items() if k != "claimed_solar_kwh"}
        s2["distribution"] = dist
        res = _monthly(s2, tariffs)
        strat_out.append({"strategy_id": sid, "solar_basis": "MODELLED_BOUND",
                          "matches_headline_basis": sc.get("claimed_solar_kwh") is None,
                          "distribution": {k: str(v) for k, v in validate_distribution(dist).items()},
                          "annual_total": str(res["annual_total"]),
                          "annual_grid_kwh": kq(sum((r["kwh"]["grid"] for r in res["exact"]["months"]), ZERO))})
    strat_out.sort(key=lambda s: (Decimal(s["annual_total"]), s["strategy_id"]))
    for rank, s in enumerate(strat_out, 1):
        s["rank"] = rank

    # electricity-price sensitivity (energy price only; fees and solar opportunity cost fixed)
    elec = []
    for step in SENSITIVITY_STEPS:
        res = _monthly(sc, tariffs, ONE + step)
        elec.append({"price_change": str(step), "annual_total": str(res["annual_total"])})

    fuel_sens, breakeven = [], None
    if fuel is not None:
        for step in SENSITIVITY_STEPS:
            fc = fuel_annual_cost(fuel, ONE + step)
            fuel_sens.append({"price_change": str(step), "annual_fuel_cost": str(fc),
                              "annual_difference_fuel_minus_electric": str(fc - base["annual_total"])})
        fuel_cost = fuel_annual_cost(fuel)
        # annual cost is linear in the energy price scale k: A + k*B
        a0 = _monthly_exact_total(sc, tariffs, ZERO)
        b = _monthly_exact_total(sc, tariffs, ONE) - a0
        grid_kwh = sum((r["kwh"]["grid"] for r in base["exact"]["months"]), ZERO)
        if b == 0 or grid_kwh == 0:
            breakeven = {"status": "NOT_APPLICABLE", "reason": "no grid energy cost to scale",
                         "price_per_kwh": None, "scale_factor": None}
        else:
            k = (fuel_cost - a0) / b
            if k < 0:
                breakeven = {"status": "NOT_ACHIEVABLE", "reason": "fees and opportunity costs alone exceed fuel cost",
                             "price_per_kwh": None, "scale_factor": None}
            else:
                breakeven = {"status": "OK", "reason": None,
                             "price_per_kwh": str((k * b / grid_kwh).quantize(BE_PRICE, rounding=ROUND_HALF_UP)),
                             "scale_factor": str(k.quantize(BE_PRICE, rounding=ROUND_HALF_UP)),
                             "definition": "uniform average grid price per kWh at which EV annual energy cost equals fuel annual cost, within rounding tolerance"}
        fuel_block = {"annual_km": str(fuel["annual_km"]), "fuel_l_per_100km": str(fuel["fuel_l_per_100km"]),
                      "fuel_price_per_litre": str(fuel["fuel_price_per_litre"]), "currency": fuel["currency"], "annual_fuel_cost": str(fuel_cost)}
    else:
        fuel_block = None

    # source completeness and evidence status
    src = []
    for o in sorted(observations, key=lambda o: (o.dataset_id, o.artifact_sha256)):
        src.append({"provider_id": o.provider_id, "dataset_id": o.dataset_id, "artifact_sha256": o.artifact_sha256,
                    "price_layer": o.price_layer, "data_kind": o.data_kind, "currency": o.currency,
                    "allowed_purpose": o.allowed_purpose, "tax_basis": o.tax_basis, "license_evidence_id": o.license_evidence_id,
                    "license_valid_until": o.license_valid_until.isoformat() if o.license_valid_until else None,
                    "attribution": o.attribution,
                    "geography": {"country": o.country, "region": o.region, "granularity": o.granularity},
                    "retrieved_utc": o.retrieved_utc.isoformat(),
                    "interval": {"start_utc": o.interval_start_utc.isoformat(), "end_utc": o.interval_end_utc.isoformat()},
                    "effective": {"from": o.effective_from.isoformat() if o.effective_from else None,
                                  "to": o.effective_to.isoformat() if o.effective_to else None},
                    "freshness_max_age_days": o.freshness_max_age_days,
                    "original_unit": o.original_unit, "normalized_unit": o.normalized_unit})
    kinds = {o.data_kind for o in observations}
    missing = []
    if not observations:
        missing.append("NO_OBSERVATIONS")
    if "SYNTHETIC" in kinds:
        missing.append("SYNTHETIC_INPUT")
    if "FORECAST" in kinds:
        missing.append("FORECAST_INPUT")
    for o in observations:
        if o.license_valid_until is None or o.license_valid_until < date(sc["year"], 12, 31):
            missing.append(f"LICENSE_EXPIRES_BEFORE_PERIOD:{o.dataset_id}")
    for t in sorted(tariffs, key=lambda t: t.tariff_id):
        if t.fees:  # fee amounts are contract inputs with no source observation behind them
            missing.append(f"UNTRACED_FEES:{t.tariff_id}")
    if to_decimal(sc["pv_export_opportunity_price"], "pv_export_opportunity_price") > 0:
        missing.append("UNTRACED_EXPORT_PRICE")  # money input with no source observation behind it
    if fuel is not None:
        missing.append("UNTRACED_FUEL_COMPARATOR")  # km, consumption and fuel price are caller inputs
    missing = sorted(set(missing))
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
        "inputs": {"distribution": {k: str(v) for k, v in sorted(validate_distribution(sc["distribution"]).items())},
                   "location_product_scopes": {k: str(v) for k, v in sorted(sc["location_tariffs"].items())},
                   "solar_location": sc.get("solar_location", "HOME"),
                   "headline_solar_basis": "CLAIMED" if sc.get("claimed_solar_kwh") is not None else "MODELLED_BOUND",
                   "strategy_solar_basis": "MODELLED_BOUND"},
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


def _monthly_exact_total(sc, tariffs, price_scale: Decimal) -> Decimal:
    ex = _exact(sc, tariffs, price_scale)
    return sum((sum(r["components"].values(), ZERO) for r in ex["months"]), ZERO)


def canonical_hash(payload: Mapping[str, Any]) -> str:
    body = {k: v for k, v in payload.items() if k != "integrity"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def require_verified(payload: Mapping[str, Any]) -> None:
    if payload["report_status"] != "VERIFIED_ELIGIBLE":
        raise ObservationError("VERIFIED_REPORT_BLOCKED", ";".join(payload["source_completeness"]["missing"]) or payload["report_status"])
