"""Compatibility adapter for the retired legacy TCOEngine API."""
import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from tco_engine import ENGINE_VERSION, calculate_tco, load_country_config  # noqa: E402

from engine.countries import get_adapter  # noqa: E402
from engine.registration import is_instance_record


def _load_variant_by_id_or_alias(variants_dir: Path, variant_id: str) -> dict:
    """Load a catalog variant by canonical ``variant_id`` or backward-compatible alias."""
    direct = variants_dir / f"{variant_id}.json"
    if direct.is_file():
        with direct.open(encoding="utf-8") as f:
            return json.load(f)
    matches: list[dict] = []
    for path in sorted(variants_dir.glob("*.json")):
        with path.open(encoding="utf-8") as f:
            record = json.load(f)
        if not isinstance(record, dict):
            continue
        if record.get("variant_id") == variant_id or variant_id in (record.get("aliases") or ()):
            matches.append(record)
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise ValueError(f"Ambiguous variant identifier or alias: {variant_id}")
    raise FileNotFoundError(str(direct))


class TCOEngine:
    """Preserve the old call signature while delegating to the shared engine."""

    def __init__(self, repo_root: Path):
        self.repo_root = Path(repo_root)

    def calculate(
        self, variant_id: str, country: str, annual_km: int, years: int, *, scenario_registration_date=None
    ) -> dict:
        adapter = get_adapter(country)  # refuses unsupported countries
        if annual_km <= 0 or years <= 0:
            raise ValueError("annual_km and years must be positive")
        taxes, defaults, inspections = load_country_config(self.repo_root, adapter.code)
        defaults = dict(defaults)
        defaults["annual_km_default"] = annual_km
        defaults["horizon_years_default"] = years
        variant = _load_variant_by_id_or_alias(self.repo_root / "catalog" / "variants", variant_id)
        if not is_instance_record(variant):
            # Same contract as the service: a model-level date is never an input.
            variant = {key: value for key, value in variant.items() if key != "registration"}
        # Draft packs are rejected by default; no legacy zero-tax fallback.
        result = calculate_tco(
            variant,
            taxes,
            defaults,
            inspections,
            country=adapter.code,
            scenario_registration_date=scenario_registration_date,
        )
        result["engine_version"] = ENGINE_VERSION
        result["outputs"] = {
            "nova_eur": result["nova_eur"],
            "monthly_motor_tax_eur": result["motor_tax_monthly_eur"],
            "total_operating_cost_eur": result["total_5y_eur"],
            "monthly_tco_eur": result["monthly_eur"],
        }
        return result
