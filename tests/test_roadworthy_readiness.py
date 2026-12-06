"""OPERATION ROADWORTHY regression tests: Renault 5 E-Tech 150 Comfort Range (AT).

Pins the first calculation-ready catalogue record and the evidence-integrity
rules it must keep honoring (fail-closed adapter acceptance, continuous-vs-peak
separation, approximate-field honesty). Pure stdlib; no network, no writes.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from tco_adapter import adapt_record  # noqa: E402

RECORD_PATH = ROOT / "catalog" / "variants" / "renault.5.etech.52kwh-150.json"
EVIDENCE_PATH = ROOT / "data" / "research" / "roadworthy" / "renault5_e_tech_at_evidence_20261206.json"
CAPTURE_PATH = ROOT / "data" / "research" / "captures" / "roadworthy_adac_at6481_renault5_extract.txt"


def _record() -> dict:
    return json.loads(RECORD_PATH.read_text(encoding="utf-8"))


def test_record_exists_and_is_valid_json() -> None:
    rec = _record()
    assert rec["variant_id"] == "renault.5.etech.52kwh-150"


def test_adapter_accepts_renault_5_record() -> None:
    verdict = adapt_record(_record())
    assert verdict["accepted"] is True, verdict["missing_mandatory_inputs"]
    assert verdict["missing_mandatory_inputs"] == []
    assert verdict["validation_failures"] == []
    # approximate fields must stay honest (never silently verified)
    assert set(verdict["approximate_fields"]) == {
        "dimensions.own_weight_kg",
        "energy.consumption_wh_km.real_world",
        "registration.first_registration_date",
    }
    assert verdict["owner_decision_fields"] == []
    assert verdict["tco_input"] is not None


def test_engine_input_values_are_correctly_converted() -> None:
    verdict = adapt_record(_record())
    tco_input = verdict["tco_input"]
    perf = tco_input["performance"]
    # 30-min continuous power: 78 kW -> 78000 W (peak 110 kW must stay separate)
    assert perf["electric_motor_continuous_power_w"] == 78000
    energy = tco_input["energy"]["consumption_wh_km"]
    # 14.2 kWh/100 km -> 142 Wh/km (NOT 14200: unit-conversion regression pin)
    assert energy["wltp_combined"] == 142
    # 17.3 kWh/100 km -> 173 Wh/km
    assert energy["real_world"] == 173
    assert tco_input["dimensions"]["own_weight_kg"] == 1524
    assert tco_input["dimensions"]["max_permissible_mass_kg"] == 1920
    assert tco_input["emissions"]["co2_wltp_gpkm"] == 0
    offer = tco_input["offers"][0]
    assert offer["purchase_price_excl_vat_eur"] == 27241.67


def test_no_peak_power_promoted_as_continuous() -> None:
    rec = _record()
    perf = rec["performance"]
    assert perf["electric_motor_continuous_power_w"] == 78000
    assert perf["electric_motor_peak_power_w"] == 110000
    # retraction #153 regression: continuous must be strictly below peak
    assert perf["electric_motor_continuous_power_w"] < perf["electric_motor_peak_power_w"]


def test_field_provenance_covers_all_mandatory_paths() -> None:
    rec = _record()
    mandatory = {
        "variant_id",
        "identity.powertrain",
        "identity.vehicle_class",
        "registration.first_registration_date",
        "dimensions.max_permissible_mass_kg",
        "dimensions.own_weight_kg",
        "performance.electric_motor_continuous_power_w",
        "emissions.co2_wltp_gpkm",
        "energy.consumption_wh_km.real_world",
        "offers.0.purchase_price_excl_vat_eur",
    }
    fp = rec.get("field_provenance") or {}
    missing = mandatory - set(fp)
    assert not missing, f"missing field_provenance for {sorted(missing)}"
    # approximate fields must carry an explicit limitation (no silent estimates)
    for path in ("dimensions.own_weight_kg", "energy.consumption_wh_km.real_world"):
        assert (fp[path].get("limitation") or "").strip(), path


def test_record_is_not_marked_publication_ready() -> None:
    rec = _record()
    ext = rec.get("extensions", {}).get("roadworthy", {})
    assert ext.get("publication_ready") is False
    assert ext.get("acceptance_class") == "CONDITIONAL_SCENARIO_CANDIDATE"
    assert rec.get("status") == "proposed"


def test_evidence_artifact_and_capture_present() -> None:
    evidence = json.loads(EVIDENCE_PATH.read_text(encoding="utf-8"))
    assert evidence["evidence_id"] == "ROADWORTHY-R5-AT-001"
    sources = {s["source_id"] for s in evidence["primary_sources"]}
    assert {"AT-R5-PL", "ADAC-AT6481"} <= sources
    adac = next(s for s in evidence["primary_sources"] if s["source_id"] == "ADAC-AT6481")
    assert adac["sha256_of_pdf"] == "c613c68dda02acc2f14192271c5638cd042635581aa02d77dc845c336a4f5603"
    assert CAPTURE_PATH.exists() and CAPTURE_PATH.stat().st_size > 10000


def test_trial_resolver_accepts_flat_dotted_evidence_keys() -> None:
    import tco_trial

    doc = {
        "fields": {
            "identity.vehicle_class": {"value": "M1"},
            "dimensions.own_weight_kg": {"value": 1524},
        }
    }
    assert tco_trial.resolve_json_path(doc, "fields.identity.vehicle_class.value") == "M1"
    assert tco_trial.resolve_json_path(doc, "fields.dimensions.own_weight_kg.value") == 1524
    # absent keys still resolve to None (absence is evidence)
    assert tco_trial.resolve_json_path(doc, "fields.dimensions.missing_field.value") is None
