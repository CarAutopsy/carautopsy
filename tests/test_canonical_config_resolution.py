"""Canonical configuration resolution tests (CLEAN SWEEP IX addendum A3)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from canonical_config_resolution import load_catalog_variants, resolve

INV_PATH = ROOT / "data" / "inventory" / "consolidated_vehicle_inventory.json"


def _cfg(config_id: str) -> dict:
    inv = json.loads(INV_PATH.read_text(encoding="utf-8"))
    return next(c for c in inv["configurations"] if c["config_id"] == config_id)


def _variants() -> list[dict]:
    return load_catalog_variants(ROOT)


def _market_of(variant: dict) -> str:
    offers = variant.get("offers")
    if isinstance(offers, list):
        for o in offers:
            if isinstance(o, dict):
                m = o.get("country") or o.get("market")
                if m:
                    return str(m).upper()
    return "AT"


def test_missing_market_rejected() -> None:
    cfg = _cfg("tesla.model-3.highland.long-range-awd.my2023.bev")
    res = resolve(cfg, _variants(), None)
    assert res["status"] == "missing_market"


def test_tesla_model3_inventory_does_not_false_match_catalog() -> None:
    cfg = _cfg("tesla.model-3.highland.long-range-awd.my2023.bev")
    res = resolve(cfg, _variants(), "DE")
    assert res["status"] in {"no_match", "missing_market"}
    assert res["variant_id"] is None


def test_market_binding_recorded() -> None:
    cfg = _cfg("tesla.model-3.highland.long-range-awd.my2023.bev")
    res_at = resolve(cfg, _variants(), "AT")
    res_de = resolve(cfg, _variants(), "DE")
    assert res_at["market"] == "AT"
    assert res_de["market"] == "DE"


def test_ambiguous_identity_rejected() -> None:
    v = [x for x in _variants() if (x.get("identity") or {}).get("model_year_from") is not None and isinstance(x.get("offers"), list) and x.get("offers")]
    if not v:
        return
    base = v[0]
    dup = json.loads(json.dumps(base))
    dup["variant_id"] = base["variant_id"] + "-dup"
    ident = base.get("identity") or {}
    market = _market_of(base)
    for variant in (base, dup):
        for o in (variant.get("offers") or []):
            if isinstance(o, dict):
                o["country"] = market
                o["market"] = market
    cfg = {
        "make": ident.get("make"),
        "model": ident.get("model"),
        "generation": ident.get("generation"),
        "trim": ident.get("trim"),
        "model_year": ident.get("model_year_from"),
        "powertrain": ident.get("powertrain"),
        "drivetrain": ident.get("drivetrain"),
        "body_style": ident.get("body_style"),
    }
    res = resolve(cfg, [base, dup], market)
    assert res["status"] == "ambiguous"
    assert res["variant_id"] is None
    assert len(res["candidates"]) == 2


def test_quarantined_preserved() -> None:
    v = [x for x in _variants() if (x.get("identity") or {}).get("model_year_from") is not None and isinstance(x.get("offers"), list) and x.get("offers")]
    if not v:
        return
    base = json.loads(json.dumps(v[0]))
    base.setdefault("extensions", {})["quarantine"] = True
    ident = base.get("identity") or {}
    market = _market_of(base)
    offers = base.get("offers")
    if isinstance(offers, list):
        for o in offers:
            if isinstance(o, dict):
                o["country"] = market
                o["market"] = market
    cfg = {
        "make": ident.get("make"),
        "model": ident.get("model"),
        "generation": ident.get("generation"),
        "trim": ident.get("trim"),
        "model_year": ident.get("model_year_from"),
        "powertrain": ident.get("powertrain"),
        "drivetrain": ident.get("drivetrain"),
        "body_style": ident.get("body_style"),
    }
    res = resolve(cfg, [base], market)
    assert res["status"] == "quarantined"
    assert res["variant_id"] == base["variant_id"]
