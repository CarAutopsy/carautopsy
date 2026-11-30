"""Integrity checks for offline automotive intelligence inventories and contracts."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def _load(relative: str) -> dict:
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def test_model_priority_inventory_is_evidence_bounded():
    inventory = _load("data/research/model_priority_inventory_20261129.json")
    assert inventory["status"] == "RESEARCH_ONLY"
    assert inventory["activation"] == "FORBIDDEN"
    assert inventory["network_calls"] == 0
    assert inventory["evidence_count"] == 30
    assert len(inventory["entries"]) == 30
    assert [item["rank"] for item in inventory["entries"]] == list(range(1, 31))
    for item in inventory["entries"]:
        assert item["market_applicability"] == {"AT": "EVIDENCED", "DE": "UNKNOWN", "CH": "UNKNOWN"}
        assert item["generation"] == "UNKNOWN"
        assert item["facelift"] == "UNKNOWN"
        assert item["production_period"] == "UNKNOWN"
        assert item["engine_variants"] == "UNKNOWN"
        assert item["verification_status"] == "UNPROVEN"


def test_generation_relationships_do_not_assert_unknown_facts():
    relationships = _load("data/research/model_generation_relationships_20261129.json")
    assert relationships["model_count"] == 30
    assert len(relationships["models"]) == 30
    for item in relationships["models"]:
        assert item["generation"] == "UNKNOWN"
        assert item["facelift"] == "UNKNOWN"
        assert item["production_period"] == "UNKNOWN"
        assert item["engine_variants"] == "UNKNOWN"


def test_source_research_has_no_approved_retrieval():
    approved = json.loads((ROOT / "data-connectors/approved-source-hosts.json").read_text(encoding="utf-8"))
    assert approved["approved_hosts"] == []
    research = _load("data/research/automotive_source_research_20261129.json")
    assert research["activation"] == "FORBIDDEN"
    for candidate in research["candidates"]:
        assert not candidate["status"].startswith("APPROVED")
        for url in candidate["urls"]:
            assert url.startswith("https://")


def test_tax_dossiers_keep_unapproved_packs_inactive():
    dossiers = _load("data/research/taxation_dossiers_20261129.json")["countries"]
    assert dossiers["AT"]["status"] == "UNVERIFIED"
    assert dossiers["AT"]["tax_pack_status"] == "draft"
    assert dossiers["AT"]["publication_allowed"] is False
    for country in ("DE", "CH"):
        assert dossiers[country]["status"] == "UNPROVISIONED"
        assert dossiers[country]["tax_pack_status"] == "ABSENT"
        assert dossiers[country]["rates_source"] == "UNKNOWN"
        assert dossiers[country]["sources"] == []
        assert dossiers[country]["publication_allowed"] is False


def test_recall_contracts_remain_unverified():
    contracts = _load("data/research/recall_reliability_contracts_20261129.json")
    assert contracts["status"] == "UNPROVISIONED"
    assert contracts["activation"] == "FORBIDDEN"
    for field in ("source_id", "source_url", "licence", "retrieval_date", "evidence_grade",
                  "claim_locator", "verification_status"):
        assert field in contracts["required_fields"]
    for source in contracts["sources"]:
        assert source["status"] != "VERIFIED"
        assert source["source_url"] == "UNKNOWN" or source["source_url"].startswith("https://")


def test_first_wave_acquisition_plan_is_owner_gated():
    plan = _load("data/research/first_wave_acquisition_plan_20261129.json")
    assert plan["status"] == "RESEARCH_ONLY"
    assert plan["activation"] == "FORBIDDEN"
    assert plan["network_calls"] == 0
    assert plan["vehicle_count"] == 30
    assert len(plan["items"]) == 30
    for item in plan["items"]:
        assert item["retrieval_authorization"] == "FORBIDDEN_PENDING_OWNER_SOURCE_APPROVAL"
        assert item["price_evidence_status"] == "UNAVAILABLE"
        assert item["licence_requirement"] == "ATTRIBUTION_AND_TERMS_REVIEW_REQUIRED"
        for url in item["official_source_references"]:
            assert url.startswith("https://")
