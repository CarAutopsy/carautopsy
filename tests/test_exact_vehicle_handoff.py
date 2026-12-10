"""Exact vehicle handoff (PR #340, head 7ced2a8) against the surviving engine
and canonical Phase 5a resolver. No catalogue or publication mutation."""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))
sys.path.insert(0, str(ROOT / "tools" / "rosetta_phase5a"))

import engine_service as es  # noqa: E402
from resolver import (  # noqa: E402
    AcquisitionMode,
    CalculationScope,
    CommercialVisibility,
    ScenarioBinding,
    TechnicalIdentityConfidence,
    VehicleStatus,
    financial_handoff,
)

VARIANT = "tesla.model-y.hinterradantrieb.rwd"
MARKET = "AT"


def _payload(**overrides):
    result = {
        "variant_id": VARIANT,
        "country": MARKET,
        "annual_km": 15000,
        "years": 5,
        "electricity_tariff": 0.30,
        "registration_date": "2027-01-01",
        "ownership_start": "2027-01-01",
    }
    result.update(overrides)
    return result


def test_catalogue_calculation_preserves_exact_identity():
    result = es._calculate_scenario(_payload())
    assert result["variant_id"] == VARIANT
    tco = result["tco"]
    assert tco["variant_id"] == VARIANT
    assert tco["make"] == "Tesla"
    assert tco["model"] == "Model Y"
    assert tco["variant_name"] == "Hinterradantrieb"


def test_report_preserves_the_same_exact_scenario_identity():
    scenario = es._calculate_scenario(_payload())
    report_payload = _payload(variant_ids=[VARIANT])
    report_payload.pop("variant_id")
    report = es._report(report_payload)
    assert report["scenario_id"] == scenario["scenario_id"]
    assert report["report"]["geography"]["country"] == MARKET
    assert report["report"]["content_sha256"]
    again = es._report(report_payload)
    assert again["report"]["content_sha256"] == report["report"]["content_sha256"]


def test_market_or_variant_change_never_reuses_an_identity():
    base = es._calculate_scenario(_payload())
    other_market = es._calculate_scenario(_payload(country="DE"))
    assert other_market["scenario_id"] != base["scenario_id"]
    alternatives = [
        item["variant_id"] for item in es._search_variants("", "", "", "", "", "")
        if item.get("variant_id") and item["variant_id"] != VARIANT
    ]
    assert alternatives, "a second exact catalogue variant must be available"
    other_variant = es._calculate_scenario(_payload(variant_id=alternatives[0]))
    assert other_variant["tco"]["variant_id"] == alternatives[0]
    assert other_variant["scenario_id"] != base["scenario_id"]


def test_canonical_resolver_blocks_a_substituted_identity():
    status = VehicleStatus(
        subject_id="tesla-model-y",
        market=MARKET,
        commercial_visibility=CommercialVisibility.VISIBLE,
        technical_identity_confidence=TechnicalIdentityConfidence.PROVISIONAL,
        acquisition_mode=AcquisitionMode.NEW,
        calculation_scope=CalculationScope.FULL_OWNERSHIP,
        optional_inputs_missing=frozenset(),
        rights_ok=True,
        user_assumptions_available=True,
    )
    binding = ScenarioBinding(
        subject_id="tesla-model-y",
        acquisition_mode=AcquisitionMode.NEW,
        registration_date=date(2027, 1, 1),
        ownership_start=date(2027, 1, 1),
    )
    customer = {
        "subject_id": "tesla-model-y",
        "identity": {"make": "Tesla", "model": "Model Y", "variant_name": "Hinterradantrieb"},
        "country": MARKET,
        "gross_price_eur": 39990,
        "own_weight_kg": 1906,
        "maximum_mass_kg": 2416,
        "continuous_power_kw": 110,
        "consumption_kwh_100km": 14.0,
        "registration_date": "2027-01-01",
        "ownership_start": "2027-01-01",
        "annual_km": 15000,
        "years": 5,
        "electricity_tariff": 0.30,
        "finance": {"type": "cash", "acquisition_basis": "gross", "resale_cents": 1599600, "fees_cents": 0},
    }
    ready = financial_handoff(status, scenario_payload=customer, binding=binding, assumption=True)
    assert ready["status"] == "ready"
    assert ready["engine_result"]["tco"]["model"] == "Model Y"
    assert ready["global_promotion"] is False

    substituted = dict(customer, subject_id="another-vehicle")
    blocked = financial_handoff(status, scenario_payload=substituted, binding=binding, assumption=True)
    assert blocked["status"] == "blocked"
    assert "scenario_subject_mismatch" in blocked["blocked_reasons"]
    assert blocked["ownership_cost_eur"] is None
