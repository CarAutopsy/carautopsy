"""Deterministic TERMINUS (B015/B018) builder corrections.

Loads data/inventory/terminus_builder_corrections.json (versioned correction
rules encoding manual wave corrections that were previously applied only to
the generated JSON) and applies them to the builder's in-memory config list.
Applied after native enrichments + ROSETTA identifier linking, before
completeness scoring, summary counts and admission preflight. Never reads
the committed inventory JSON or SQLite output as an input.

Guardrails (B018):
- Rules are applied in file order (deterministic ordering).
- Every rule records the prior state it expects (``expect``). A patch whose
  current value neither matches the expected prior state nor the desired
  value raises instead of silently overwriting independently corrected data.
- Re-applying the rule set is idempotent (already-applied fields are no-ops;
  removals of already-absent targets are no-ops).
- Missing patch targets, duplicate additions with different content and
  unexpected existing values fail closed.
- ``patch_assertion`` rules address one ``spec_assertions`` entry by
  ``(config_id, assertion_index)`` and patch individual metadata fields, so
  sibling assertions in the same configuration are never rewritten.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORRECTIONS_PATH = ROOT / "data" / "inventory" / "terminus_builder_corrections.json"

_ABSENT = object()


class CorrectionError(ValueError):
    """A correction rule precondition or target failed (fail closed)."""


def load_corrections(path: Path = CORRECTIONS_PATH) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _expected(expect: dict, key: str):
    field = (expect.get("fields") or {}).get(key)
    if not field:
        return _ABSENT, False
    if field.get("state") == "absent":
        return _ABSENT, True
    return field.get("value"), True


def apply_terminus_corrections(
    configs: list[dict], corrections: dict | None = None, *, verify_preconditions: bool = True
) -> tuple[list[dict], dict]:
    """Apply add/remove/patch rules in file order. Returns (configs, stats)."""
    doc = corrections if corrections is not None else load_corrections()
    by_id = {c["config_id"]: c for c in configs}
    stats = {
        "add_config": 0, "remove_config": 0, "patch_config": 0, "patch_assertion": 0,
        "add_config_already_applied": 0, "remove_config_already_absent": 0,
        "patch_fields_already_applied": 0, "missing_targets": [],
    }
    for rule in doc.get("rules") or []:
        rule_id = rule.get("rule_id")
        kind = rule.get("kind")
        cid = rule.get("config_id")
        expect = rule.get("expect") or {}
        if kind == "add_config":
            desired = rule.get("config") or {}
            if cid in by_id:
                if by_id[cid] == desired:
                    stats["add_config_already_applied"] += 1
                    continue
                raise CorrectionError(f"{rule_id}: duplicate addition conflict for existing {cid} with different content")
            by_id[cid] = copy.deepcopy(desired)
            stats["add_config"] += 1
        elif kind == "remove_config":
            if cid not in by_id:
                stats["remove_config_already_absent"] += 1
                continue
            del by_id[cid]
            stats["remove_config"] += 1
        elif kind == "patch_config":
            cfg = by_id.get(cid)
            if cfg is None:
                raise CorrectionError(f"{rule_id}: patch target missing: {cid}")
            for key, value in (rule.get("set") or {}).items():
                current = cfg.get(key, _ABSENT)
                if current == value:
                    stats["patch_fields_already_applied"] += 1
                    continue
                if verify_preconditions:
                    exp_val, has_exp = _expected(expect, key)
                    if not has_exp:
                        raise CorrectionError(f"{rule_id}: no recorded precondition for {cid}.{key}")
                    if current != exp_val:
                        raise CorrectionError(
                            f"{rule_id}: unexpected existing value for {cid}.{key}: "
                            f"{current if current is not _ABSENT else '<absent>'!r} "
                            f"(expected {(exp_val if exp_val is not _ABSENT else '<absent>')!r})"
                        )
                if value is _ABSENT:
                    cfg.pop(key, None)
                else:
                    cfg[key] = copy.deepcopy(value)
            for key in rule.get("unset") or []:
                current = cfg.get(key, _ABSENT)
                if current is _ABSENT:
                    stats["patch_fields_already_applied"] += 1
                    continue
                if verify_preconditions:
                    exp_val, has_exp = _expected(expect, key)
                    if not has_exp or exp_val is _ABSENT or current != exp_val:
                        raise CorrectionError(f"{rule_id}: unexpected existing value for unset {cid}.{key}")
                del cfg[key]
            stats["patch_config"] += 1
        elif kind == "patch_assertion":
            cfg = by_id.get(cid)
            if cfg is None:
                raise CorrectionError(f"{rule_id}: assertion patch target config missing: {cid}")
            assertions = cfg.get("spec_assertions")
            if not isinstance(assertions, list):
                raise CorrectionError(f"{rule_id}: {cid} has no spec_assertions list")
            index = rule.get("assertion_index")
            if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < len(assertions):
                raise CorrectionError(f"{rule_id}: assertion index out of range for {cid}: {index!r}")
            target = assertions[index]
            if not isinstance(target, dict):
                raise CorrectionError(f"{rule_id}: assertion {cid}[{index}] is not an object")
            for key, value in (rule.get("set") or {}).items():
                current = target.get(key, _ABSENT)
                if current == value:
                    stats["patch_fields_already_applied"] += 1
                    continue
                if verify_preconditions:
                    exp_val, has_exp = _expected(expect, key)
                    if not has_exp:
                        raise CorrectionError(f"{rule_id}: no recorded precondition for {cid}[{index}].{key}")
                    if current != exp_val:
                        raise CorrectionError(
                            f"{rule_id}: unexpected existing value for {cid}[{index}].{key}: "
                            f"{current if current is not _ABSENT else '<absent>'!r} "
                            f"(expected {(exp_val if exp_val is not _ABSENT else '<absent>')!r})"
                        )
                target[key] = copy.deepcopy(value)
            stats["patch_assertion"] += 1
        else:
            raise CorrectionError(f"Unknown correction rule kind: {kind!r} ({rule_id})")
    return list(by_id.values()), stats
