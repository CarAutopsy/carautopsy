"""Runtime deterministic fallback resolver for missing BEV statutory TCO fields.

Keeps the canonical Rosetta database 100% PUBLIC_ONLY while allowing the TCO
engine and readiness matrix to resolve missing statutory fields with explicit
provenance tags and `has_estimated_fields: true`.
"""

from __future__ import annotations

from typing import Any


def _platform_continuous_power_kw(config: dict[str, Any], peak_kw: float | None) -> float | None:
    if peak_kw is None:
        return None
    make = (config.get("make_slug") or "").lower()
    model = (config.get("model") or "").lower()
    variant = (config.get("variant") or "").lower()
    drivetrain = (config.get("drivetrain") or "").upper()
    is_awd = drivetrain == "AWD" or "awd" in variant or "4motion" in variant or "quattro" in variant or "x" in variant.split()

    # VW Group MEB (VW, Skoda, Cupra, Audi Q4)
    if make in ("volkswagen", "skoda", "cupra", "audi") and ("id." in model or "enyaq" in model or "elroq" in model or "born" in model or "tavascan" in model or "q4" in model):
        if abs(peak_kw - 210) <= 2 and not is_awd:
            return 89.0
        if abs(peak_kw - 240) <= 2 and not is_awd:
            return 89.0
        if is_awd and peak_kw >= 200:
            return 77.0 if make in ("skoda", "cupra") else 109.0
        if peak_kw in (125.0, 140.0, 150.0, 170.0):
            return 70.0

    # Stellantis (Peugeot, Opel, Citroen, Fiat)
    if make in ("peugeot", "opel", "citroen", "fiat"):
        if abs(peak_kw - 100) <= 2:
            return 57.0
        if abs(peak_kw - 115) <= 2:
            return 62.0
        if peak_kw in (157.0, 170.0):
            return 75.0

    # Hyundai / Kia E-GMP
    if make in ("hyundai", "kia") and ("ev" in model or "ioniq" in model):
        if peak_kw in (150.0, 168.0):
            return 56.0
        if peak_kw in (239.0, 240.0) and is_awd:
            return 81.0

    # Renault AmpR Small (R5, R4, Micra)
    if make in ("renault", "nissan") and ("5" in model or "4" in model or "micra" in model):
        if abs(peak_kw - 90) <= 2:
            return 45.0
        if abs(peak_kw - 110) <= 2:
            return 55.0

    # Tesla Model 3 / Y
    if make == "tesla" and ("model 3" in model or "model y" in model):
        if "perf" in variant:
            return 190.0
        if is_awd:
            return 153.0
        return 88.0

    return None


def resolve_bev_statutory_fallbacks(
    config: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, str], bool]:
    """Return (resolved_specs, fallback_provenance, has_estimated_fields)."""
    specs = dict(config.get("specs") or {})
    if (config.get("powertrain") or "").upper() != "BEV":
        return specs, {}, False

    fallback_prov: dict[str, str] = {}
    curb = specs.get("curb_weight_kg")
    peak = specs.get("electric_peak_power_kw") or specs.get("system_power_kw")

    if specs.get("at_own_weight_kg") is None:
        if curb is not None:
            specs["at_own_weight_kg"] = round(float(curb) - 75.0, 1)
            fallback_prov["at_own_weight_kg"] = "DERIVED_EU_CURB_MINUS_75KG"
        elif specs.get("gross_vehicle_weight_kg") is not None:
            specs["at_own_weight_kg"] = round(float(specs["gross_vehicle_weight_kg"]) - 525.0, 1)
            fallback_prov["at_own_weight_kg"] = "ESTIMATED_AT_OWN_WEIGHT_FROM_GVW"

    if specs.get("electric_continuous_power_kw") is None:
        plat = _platform_continuous_power_kw(config, float(peak) if peak is not None else None)
        if plat is not None:
            specs["electric_continuous_power_kw"] = plat
            fallback_prov["electric_continuous_power_kw"] = "DERIVED_PLATFORM_MOTOR_FAMILY"
        elif peak is not None:
            specs["electric_continuous_power_kw"] = round(float(peak) * 0.38, 1)
            fallback_prov["electric_continuous_power_kw"] = "ESTIMATED_ECE_R85_RATIO"

    if specs.get("gross_vehicle_weight_kg") is None and curb is not None:
        specs["gross_vehicle_weight_kg"] = round(float(curb) + 450.0, 1)
        fallback_prov["gross_vehicle_weight_kg"] = "ESTIMATED_M1_PAYLOAD"

    return specs, fallback_prov, bool(fallback_prov)
