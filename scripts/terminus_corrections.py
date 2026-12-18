"""Deterministic TERMINUS (B015) builder corrections.

Loads data/inventory/terminus_builder_corrections.json (versioned correction
rules encoding manual wave corrections that were previously applied only to
the generated JSON) and applies them to the builder's in-memory config list.
Applied after native enrichments + ROSETTA identifier linking, before
completeness scoring, summary counts and admission preflight. Never reads
the committed inventory JSON or SQLite output as an input.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORRECTIONS_PATH = ROOT / "data" / "inventory" / "terminus_builder_corrections.json"


def load_corrections(path: Path = CORRECTIONS_PATH) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def apply_terminus_corrections(configs: list[dict], corrections: dict | None = None) -> tuple[list[dict], dict]:
    """Apply add/remove/patch rules in file order. Returns (configs, stats)."""
    doc = corrections if corrections is not None else load_corrections()
    by_id = {c["config_id"]: c for c in configs}
    stats = {"add_config": 0, "remove_config": 0, "patch_config": 0, "missing_targets": []}
    for rule in doc.get("rules") or []:
        kind = rule.get("kind")
        cid = rule.get("config_id")
        if kind == "add_config":
            if cid in by_id:
                by_id[cid].update(copy.deepcopy(rule.get("config") or {}))
            else:
                by_id[cid] = copy.deepcopy(rule.get("config") or {})
            stats["add_config"] += 1
        elif kind == "remove_config":
            if by_id.pop(cid, None) is not None:
                stats["remove_config"] += 1
            else:
                stats["missing_targets"].append(cid)
        elif kind == "patch_config":
            cfg = by_id.get(cid)
            if cfg is None:
                stats["missing_targets"].append(cid)
                continue
            for key, value in (rule.get("set") or {}).items():
                cfg[key] = copy.deepcopy(value)
            for key in rule.get("unset") or []:
                cfg.pop(key, None)
            stats["patch_config"] += 1
        else:
            raise ValueError(f"Unknown correction rule kind: {kind!r} ({rule.get('rule_id')})")
    return list(by_id.values()), stats
