"""Offline integrity checks for product-facing country and generation metadata."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def _load(relative: str) -> dict:
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def test_country_config_never_invents_statutory_rates():
    config = _load("data/country_ownership_config.json")
    assert config["activation"] == "FORBIDDEN"
    assert set(config["countries"]) == {"AT", "DE", "CH"}
    for country in ("DE", "CH"):
        item = config["countries"][country]
        assert item["status"] == "UNPROVISIONED"
        assert item["statutory_rates"] == "UNKNOWN"
        assert item["publication_allowed"] is False
        assert item["source_config"] is None
    assert config["countries"]["AT"]["source_config"] == "country-packs/AT/defaults.yaml"
    assert config["countries"]["AT"]["publication_allowed"] is False


def test_generation_profiles_are_evidence_gated():
    profiles = _load("data/generation_profiles.json")
    assert profiles["status"] == "UNPROVISIONED"
    assert profiles["profiles"] == {}
    for field in (
        "known_reliability_issues", "maintenance_intervals",
        "common_repair_categories", "ownership_considerations",
    ):
        assert field in profiles["allowed_fields"]
