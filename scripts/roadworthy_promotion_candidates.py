"""Controlled promotion mechanism (CLEAN SWEEP IX addendum A7).

Produces PROPOSED catalogue candidates from ROADWORTHY 100 accepted
configurations. Does not create verified records; candidates require owner
review and PRESSROOM execution.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
for _p in (str(ROOT), str(SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import canonical_config_resolution as ccr  # noqa: E402

INV_PATH = ROOT / "data" / "inventory" / "consolidated_vehicle_inventory.json"
AUDIT_PATH = ROOT / "data" / "inventory" / "roadworthy_100_audit.json"
OUT_PATH = ROOT / "data" / "inventory" / "roadworthy_promotion_candidates.json"


def _inv_index() -> dict[str, dict[str, Any]]:
    inv = json.loads(INV_PATH.read_text(encoding="utf-8"))
    return {c["config_id"]: c for c in inv.get("configurations", []) if isinstance(c, dict)}


def _variants() -> list[dict[str, Any]]:
    return ccr.load_catalog_variants(ROOT)


def _redistribution_rights(cfg: dict[str, Any]) -> str:
    kinds = {a.get("source_kind") for a in cfg.get("spec_assertions", []) if isinstance(a, dict)}
    if any("INTERNAL" in str(k) or "MOTOR ATLAS" in str(k) for k in kinds):
        return "RESTRICTED"
    if any("PUBLIC_ONLY" in str(k) for k in kinds):
        return "PUBLIC_ONLY"
    return "UNKNOWN"


def _financial_completeness(cfg: dict[str, Any], market: str) -> dict[str, Any]:
    obs = cfg.get("market_observations") or []
    relevant = [o for o in obs if str(o.get("market") or o.get("country") or "").upper() == market]
    prices = [o for o in relevant if o.get("price_value") is not None]
    return {
        "has_price": bool(prices),
        "price_count": len(prices),
        "missing": [] if prices else ["price_value"],
    }


def build_candidates() -> dict[str, Any]:
    audit = json.loads(AUDIT_PATH.read_text(encoding="utf-8"))
    inv = _inv_index()
    variants = _variants()
    candidates = []
    for pair in audit.get("pair_results", []):
        if "ACCEPTED" not in pair.get("classification", ""):
            continue
        cfg = inv.get(pair["config_id"])
        if not isinstance(cfg, dict):
            continue
        market = pair["market"]
        classification = pair["classification"]
        mixed = "MIXED" in classification
        rights = _redistribution_rights(cfg)
        resolution = ccr.resolve(cfg, variants, market)
        existing_variant = resolution.get("variant_id") if resolution.get("status") in {"resolved", "quarantined"} else None
        fin = _financial_completeness(cfg, market)
        quarantined = rights != "PUBLIC_ONLY" or mixed or resolution.get("status") == "quarantined"
        missing = list(pair.get("missing_fields", []) or [])
        if not fin["has_price"]:
            missing.append("price_value")
        eligible = (not quarantined and rights == "PUBLIC_ONLY"
                    and not mixed and resolution.get("status") in {"resolved", "no_match"})
        candidate = {
            "candidate_id": f"PROMO-{pair['config_id']}-{market}",
            "config_id": pair["config_id"],
            "canonical_identity": {
                "make": cfg.get("make"),
                "model": cfg.get("model"),
                "generation": cfg.get("generation"),
                "variant": cfg.get("variant"),
                "trim": cfg.get("trim"),
                "model_year": cfg.get("model_year"),
                "powertrain": cfg.get("powertrain"),
                "drivetrain": cfg.get("drivetrain"),
                "body_style": cfg.get("body_style"),
            },
            "existing_engine_variant": existing_variant,
            "canonical_resolution_status": resolution.get("status"),
            "market": market,
            "statutory_readiness": "READY",
            "financial_completeness": fin,
            "provenance_status": "MIXED" if mixed else "PUBLIC_ONLY",
            "redistribution_rights": rights,
            "missing_fields": sorted(set(missing)),
            "promotion_eligibility": "ELIGIBLE" if eligible else "QUARANTINED",
            "quarantined": quarantined,
            "auto_verified": False,
            "status": "proposed",
        }
        candidates.append(candidate)

    out = {
        "schema_version": 1,
        "generated_from": "roadworthy_100_audit.json",
        "candidate_count": len(candidates),
        "eligible_count": sum(1 for c in candidates if c["promotion_eligibility"] == "ELIGIBLE"),
        "quarantined_count": sum(1 for c in candidates if c["quarantined"]),
        "candidates": candidates,
    }
    OUT_PATH.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    return out


def main() -> int:
    out = build_candidates()
    print(json.dumps({k: out[k] for k in ("candidate_count", "eligible_count", "quarantined_count")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
