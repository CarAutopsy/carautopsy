"""Deterministic scenario identity tests (ROADWORTHY IV addendum C, Task 1)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "apps" / "api"))

import engine_service as es  # noqa: E402


def _scenario(payload):
    return es._calculate_scenario(payload)


def test_identical_inputs_produce_identical_ids():
    p = {"variant_id": "renault.5.etech.52kwh-150", "country": "AT", "annual_km": 15000, "years": 5}
    a = _scenario(p)
    b = _scenario(p)
    assert a["scenario_id"] == b["scenario_id"]
    assert a["scenario_id"].startswith("SCN-")


def test_key_ordering_does_not_change_identity():
    p1 = {"variant_id": "renault.5.etech.52kwh-150", "country": "AT", "annual_km": 15000, "years": 5}
    p2 = {"years": 5, "annual_km": 15000, "country": "AT", "variant_id": "renault.5.etech.52kwh-150"}
    assert _scenario(p1)["scenario_id"] == _scenario(p2)["scenario_id"]


def test_changed_input_changes_identity():
    base = {"variant_id": "renault.5.etech.52kwh-150", "country": "AT", "annual_km": 15000, "years": 5}
    changed = dict(base, annual_km=16000)
    assert _scenario(base)["scenario_id"] != _scenario(changed)["scenario_id"]


def test_report_preserves_scenario_id():
    payload = {"variant_ids": ["renault.5.etech.52kwh-150"], "country": "AT", "annual_km": 15000, "years": 5}
    res = es._report(payload)
    assert "scenario_id" in res
    assert res["scenario_id"].startswith("SCN-")
