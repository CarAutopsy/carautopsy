"""Stdlib-only validator for the PRESSROOM report-result JSON (PRESSROOM-A).

Two layers, both fail closed:

1. ``schema_errors`` checks the payload against ``schemas/report-result.schema.json``
   with a small JSON Schema subset (type, enum, const, required,
   additionalProperties, properties, items, pattern, minimum, maximum,
   minItems, minLength, maxLength, anyOf, $ref). An unsupported keyword is an
   error, so the schema cannot silently grow rules this validator ignores.
2. ``rule_errors`` checks the cross-field rules from the PRESSROOM
   architecture (#286) and the #282/#284 contracts.

VERIFIED_ANALYSIS is never accepted by this module. It needs the #280
field-level acceptance gate, which PRESSROOM-B will call once #280 is merged.
Until then ``VERIFIED_PATH_ENABLED`` is False, and every gate condition below
is checked as well so that enabling the path later cannot skip them.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = ROOT / "schemas" / "report-result.schema.json"


def _load_tco_publication():
    """Load scripts/tco_publication.py by path, without touching sys.path."""
    name = "carautopsy_tco_publication_for_pressroom"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / "tco_publication.py")
    if spec is None or spec.loader is None:
        raise ImportError("scripts/tco_publication.py is not loadable")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


canonical_bytes = _load_tco_publication().canonical_bytes  # reused, #286 rule 2

# Closed input registry: every input name has a fixed kind and allowed units, so
# money cannot be declared as a quantity, text or flag under another name.
# Later PRESSROOM modules extend this table; unknown names are rejected.
INPUT_REGISTRY = {
    "annual_km": ("quantity", {"km", "km_per_year"}),
    "horizon_months": ("quantity", {"months"}),
    "vehicle_count": ("quantity", {"count"}),
    "consumption_wh_km": ("quantity", {"wh_per_km"}),
    "list_price": ("money", {"cents"}),
    "energy_tariff": ("money", {"cents"}),
    "tax_rate": ("quantity", {"basis_points"}),
    "discount_rate": ("quantity", {"basis_points"}),
    "home_charging": ("flag", {None}),
    "region_label": ("text", {None}),
    "note": ("text", {None}),
    # PRESSROOM-B finance inputs (engine/finance).
    "cash_price": ("money", {"cents"}),
    "down_payment": ("money", {"cents"}),
    "nominal_rate": ("quantity", {"basis_points"}),
    "term_months": ("quantity", {"months"}),
    "balloon_payment": ("money", {"cents"}),
    "finance_fees": ("money", {"cents"}),
    "monthly_rental": ("money", {"cents"}),
    "refundable_deposit": ("money", {"cents"}),
    "km_allowance": ("quantity", {"km"}),
    "excess_km_charge_per_km": ("money", {"cents"}),  # cents per km over the allowance
    "wear_charge": ("money", {"cents"}),
    "purchase_option": ("money", {"cents"}),
    "resale_value": ("money", {"cents"}),
}
# Figures in BLOCKED free text: currency signs/codes, the word cents, or a
# number with a decimal or thousands separator.
FIGURE_TEXT = re.compile(r"[€$£¥]|\b(EUR|CHF|USD|GBP|cents?)\b|\d[.,]\d|\d{4,}|\d\s\d{3}\b",
                         re.IGNORECASE)
# Issue references (#280) and ISO dates are allowed in BLOCKED reasons.
REFERENCE_TEXT = re.compile(r"#\d+|\b\d{4}-\d{2}-\d{2}\b")


def per_100km_cents(total_cents: int, km: int) -> int:
    """Exact integer half-even of total_cents * 100 / km (km > 0)."""
    quotient, remainder = divmod(abs(total_cents) * 100, km)
    if remainder * 2 > km or (remainder * 2 == km and quotient % 2 == 1):
        quotient += 1
    return -quotient if total_cents < 0 else quotient

ILLUSTRATIVE_LABEL = "ILLUSTRATIVE — NOT A BINDING QUOTATION"
VERIFIED = "VERIFIED_ANALYSIS"
BLOCKED = "BLOCKED"

# Owner switch, not data: no payload field can turn this on (#286 section 3).
VERIFIED_PATH_ENABLED = False
# PRESSROOM-B must set this to the #280 acceptance callable. Gate values in the
# payload are claims; without a callable gate VERIFIED is refused even if the
# flag above is flipped.
FIELD_PROVENANCE_GATE = None
FIELD_PROVENANCE_MODULE = Path("engine") / "field_provenance.py"  # #280

# Weakness rank: the report mode is the weakest vehicle mode (#286 section 3).
MODE_RANK = {
    VERIFIED: 0,
    "SOURCE_BENCHMARK": 1,
    "CONDITIONAL_SCENARIO": 2,
    "SYNTHETIC_SCENARIO": 3,
    BLOCKED: 4,
}

# Explicit mapping to the #282 IGNITION vocabulary (OD-1 still open).
IGNITION_MODE = {
    "SYNTHETIC_SCENARIO": "SYNTHETIC",
    "SOURCE_BENCHMARK": "SOURCE_BENCHMARK",
    "CONDITIONAL_SCENARIO": "CONDITIONAL",
    VERIFIED: "VERIFIED",
    BLOCKED: None,  # #282 expresses this as verdict BLOCKED, not a mode
}

# Provenance classes that rule out VERIFIED_ANALYSIS.
NON_VERIFIABLE_CLASSES = frozenset({
    "MARKET_ESTIMATE", "USER_ASSUMPTION", "UNSOURCED_DEFAULT", "RESEARCH_UNVERIFIED",
    "SCENARIO", "LOCAL_ONLY", "SYNTHETIC", "SOURCE_PUBLISHED",
})
# Classes that cap a report at CONDITIONAL_SCENARIO or weaker (#286 section 3).
CONDITIONAL_CAP_CLASSES = frozenset({
    "USER_ASSUMPTION", "UNSOURCED_DEFAULT", "RESEARCH_UNVERIFIED", "SCENARIO", "LOCAL_ONLY",
})
# Evidence states that block a required input outright (#280 manifest).
BLOCKING_EVIDENCE = frozenset({"RETRACTED", "HELD", "QUARANTINED"})

MONEY_UNIT = "cents"  # monetary inputs carry this unit (with the report currency)
# Explicit money markers: a name carrying one is always money, rate suffix or not.
HARD_MONEY_NAME = re.compile(r"(^|[._])(price|cents|eur|chf|usd|amount|payment)([._]|$)")
RATE_UNITS = frozenset({"basis_points"})  # the only unit a rate exemption may use
RATE_NAME = re.compile(r"_(rate|rates|ratio|share|percent|bp|basis_points)$")
MONEY_NAME = re.compile(
    r"(^|[._])(price|cost|costs|fee|fees|tax|taxes|amount|rent|rental|payment|deposit|balloon|"
    r"residual|value|tariff|premium|discount|rebate|cents|eur|chf|usd|total|totals|quote|budget|"
    r"purchase|salary|income|loan|lease|leasing|finance|financing|interest|principal|equity|"
    r"insurance|maintenance|energy_cost|subsidy|bonus|grant|refund)([._]|$)"
)

HASH_EXCLUDED_KEYS = ("report_id", "content_sha256")

# $schema/$id/$defs are only allowed on the root node (checked in the preflight walk),
# so every $ref resolves against the one document root.
_ANNOTATIONS = frozenset({"$schema", "$id", "$defs", "title", "description"})
_SUPPORTED = {
    "$schema", "$id", "$defs", "$ref", "title", "description", "type", "enum", "const",
    "required", "additionalProperties", "properties", "items", "pattern", "minimum",
    "maximum", "minItems", "minLength", "maxLength", "anyOf",
}


def load_schema(path: Path = SCHEMA_PATH) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _type_ok(value: Any, name: str) -> bool:
    if name == "null":
        return value is None
    if name == "boolean":
        return isinstance(value, bool)
    if name == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if name == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if name == "string":
        return isinstance(value, str)
    if name == "array":
        return isinstance(value, list)
    if name == "object":
        return isinstance(value, dict)
    raise ValueError(f"unsupported schema type {name!r}")


def _same(a: Any, b: Any) -> bool:
    """Equality without Python's bool/int coercion (True != 1)."""
    return type(a) is type(b) and a == b


def _is_count(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _keyword_shape_errors(node: dict[str, Any], path: str) -> list[str]:
    """Each keyword value must have the shape this validator expects."""
    errors = []
    checks = {
        "type": lambda v: isinstance(v, str) or (isinstance(v, list) and v and all(isinstance(t, str) for t in v)),
        "enum": lambda v: isinstance(v, list) and len(v) > 0,
        "required": lambda v: isinstance(v, list) and all(isinstance(k, str) for k in v),
        "properties": lambda v: isinstance(v, dict),
        "$defs": lambda v: isinstance(v, dict),
        "items": lambda v: isinstance(v, dict),
        "anyOf": lambda v: isinstance(v, list) and len(v) > 0,
        "$ref": lambda v: isinstance(v, str),
        "pattern": lambda v: isinstance(v, str),
        "minimum": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
        "maximum": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
        "minItems": _is_count, "minLength": _is_count, "maxLength": _is_count,
        "title": lambda v: isinstance(v, str), "description": lambda v: isinstance(v, str),
    }
    for keyword, ok in checks.items():
        if keyword in node and not ok(node[keyword]):
            errors.append(f"{path}: invalid value for {keyword}")
    if isinstance(node.get("pattern"), str):
        try:
            re.compile(node["pattern"])
        except re.error:
            errors.append(f"{path}: pattern does not compile")
    return errors


def schema_keyword_errors(node: Any, path: str = "#", root: dict[str, Any] | None = None) -> list[str]:
    """Walk the whole schema once; any unsupported keyword or form anywhere is an error."""
    if not isinstance(node, dict):
        return [f"{path}: schema node is not an object"]
    is_root = root is None
    root = node if root is None else root
    errors = [f"{path}: {key} is only supported on the root schema"
              for key in ("$schema", "$id", "$defs") if key in node and not is_root]
    errors += [f"{path}: unsupported keywords {sorted(set(node) - _SUPPORTED)}"] if set(node) - _SUPPORTED else []
    for keyword in ("$ref", "anyOf"):
        if keyword in node and set(node) - _ANNOTATIONS - {keyword}:
            errors.append(f"{path}: {keyword} with sibling keywords is unsupported")
    if "additionalProperties" in node and node["additionalProperties"] is not False:
        errors.append(f"{path}: only additionalProperties: false is supported")
    if "$ref" in node:
        ref = node["$ref"]
        target = ref[len("#/$defs/"):] if isinstance(ref, str) and ref.startswith("#/$defs/") else None
        if target is None:
            errors.append(f"{path}: only local #/$defs/ references are supported")
        elif root is not None and target not in (root.get("$defs") or {}):
            errors.append(f"{path}: $ref target {ref} does not exist")
    errors += _keyword_shape_errors(node, path)
    types = node.get("type", [])
    for name in (types if isinstance(types, list) else [types]) if isinstance(types, (list, str)) else []:
        if name not in {"null", "boolean", "integer", "number", "string", "array", "object"}:
            errors.append(f"{path}: unsupported type {name!r}")
    for key in ("$defs", "properties"):
        for name, sub in (node.get(key) or {}).items():
            errors += schema_keyword_errors(sub, f"{path}/{key}/{name}", root)
    if "items" in node:
        errors += schema_keyword_errors(node["items"], f"{path}/items", root)
    for index, sub in enumerate(node.get("anyOf") or []):
        errors += schema_keyword_errors(sub, f"{path}/anyOf/{index}", root)
    return errors


def schema_errors(value: Any, schema: dict[str, Any] | None = None) -> list[str]:
    root = schema if schema is not None else load_schema()
    errors = schema_keyword_errors(root)
    if errors:
        return errors
    _check(value, root, root, "$", errors)
    return errors


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in pairs:
        if key in out:
            raise ValueError(f"duplicate JSON key {key!r}")
        out[key] = value
    return out


def loads_strict(text: str) -> Any:
    """Parse JSON, rejecting duplicate keys at every level and NaN/Infinity."""
    def _no_constant(name: str) -> Any:
        raise ValueError(f"non-finite JSON number {name}")
    def _finite_float(literal: str) -> float:
        value = float(literal)
        if not math.isfinite(value):
            raise ValueError(f"non-finite JSON number {literal}")
        return value
    return json.loads(text, object_pairs_hook=_reject_duplicate_keys, parse_constant=_no_constant,
                      parse_float=_finite_float)


def _check(value: Any, node: dict[str, Any], root: dict[str, Any], path: str, errors: list[str]) -> None:
    unknown = set(node) - _SUPPORTED
    if unknown:
        errors.append(f"{path}: schema uses unsupported keywords {sorted(unknown)}")
        return
    for keyword in ("$ref", "anyOf"):
        if keyword in node and set(node) - _ANNOTATIONS - {keyword}:
            errors.append(f"{path}: {keyword} with sibling keywords is unsupported")
            return
    if "additionalProperties" in node and node["additionalProperties"] is not False:
        errors.append(f"{path}: only additionalProperties: false is supported")
        return
    if "$ref" in node:
        ref = node["$ref"]
        if not ref.startswith("#/$defs/"):
            errors.append(f"{path}: unsupported $ref {ref}")
            return
        _check(value, root["$defs"][ref[len("#/$defs/"):]], root, path, errors)
        return
    if "anyOf" in node:
        if not any(not _sub_errors(value, alt, root, path) for alt in node["anyOf"]):
            errors.append(f"{path}: matches no allowed alternative")
        return
    if "const" in node and not _same(value, node["const"]):
        errors.append(f"{path}: must be {node['const']!r}")
        return
    if "enum" in node and not any(_same(value, item) for item in node["enum"]):
        errors.append(f"{path}: {value!r} not in {node['enum']!r}")
        return
    if "type" in node:
        types = node["type"] if isinstance(node["type"], list) else [node["type"]]
        if not any(_type_ok(value, t) for t in types):
            errors.append(f"{path}: expected {'/'.join(types)}")
            return
    if isinstance(value, str):
        if "minLength" in node and len(value) < node["minLength"]:
            errors.append(f"{path}: shorter than {node['minLength']}")
        if "maxLength" in node and len(value) > node["maxLength"]:
            errors.append(f"{path}: longer than {node['maxLength']}")
        if "pattern" in node and (not re.search(node["pattern"], value) or "\n" in value):
            errors.append(f"{path}: does not match {node['pattern']}")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in node and value < node["minimum"]:
            errors.append(f"{path}: below {node['minimum']}")
        if "maximum" in node and value > node["maximum"]:
            errors.append(f"{path}: above {node['maximum']}")
    if isinstance(value, list):
        if "minItems" in node and len(value) < node["minItems"]:
            errors.append(f"{path}: fewer than {node['minItems']} items")
        if "items" in node:
            for index, item in enumerate(value):
                _check(item, node["items"], root, f"{path}[{index}]", errors)
    if isinstance(value, dict):
        for key in node.get("required", []):
            if key not in value:
                errors.append(f"{path}: missing required key {key!r}")
        props = node.get("properties", {})
        if node.get("additionalProperties") is False:
            for key in value:
                if key not in props:
                    errors.append(f"{path}: unknown key {key!r}")
        for key, sub in props.items():
            if key in value:
                _check(value[key], sub, root, f"{path}.{key}", errors)


def _sub_errors(value: Any, node: dict[str, Any], root: dict[str, Any], path: str) -> list[str]:
    errors: list[str] = []
    _check(value, node, root, path, errors)
    return errors


def content_hash(report: dict[str, Any]) -> str:
    body = {k: v for k, v in report.items() if k not in HASH_EXCLUDED_KEYS}
    return hashlib.sha256(canonical_bytes(body)).hexdigest()


def input_hash(inputs: list[Any]) -> str:
    return hashlib.sha256(canonical_bytes(inputs)).hexdigest()


def report_id_for(digest: str) -> str:
    return f"PRESSROOM-{digest[:16]}"


def pack_status(root: Path, country: str) -> str:
    """Read ``status:`` from the pack manifest; anything unreadable is 'unknown'."""
    if not isinstance(country, str) or not re.fullmatch(r"[A-Z]{2}", country):
        return "unknown"
    manifest = Path(root) / "country-packs" / country / "manifest.yaml"
    try:
        text = manifest.read_text(encoding="utf-8")
    except OSError:
        return "unknown"
    found = re.findall(r"^status:\s*(?:'([a-z_-]+)'|\"([a-z_-]+)\"|([a-z_-]+))\s*(?:#.*)?$",
                       text, re.MULTILINE)
    found = [next(part for part in groups if part) for groups in found]
    if len(re.findall(r"^status:", text, re.MULTILINE)) != len(found):
        return "unknown"
    return found[0].lower() if len(found) == 1 else "unknown"


def pack_digest(root: Path, country: str) -> str | None:
    """SHA-256 over the country pack files in this checkout (sorted; length-prefixed path and bytes)."""
    if not isinstance(country, str) or not re.fullmatch(r"[A-Z]{2}", country):
        return None
    pack = Path(root) / "country-packs" / country
    try:
        files = sorted(p for p in pack.rglob("*") if p.is_file())
        if not files:
            return None
        digest = hashlib.sha256()
        for path in files:
            name = path.relative_to(pack).as_posix().encode("utf-8")
            body = path.read_bytes()
            # Length-prefixed framing: no file content can imitate a file boundary.
            digest.update(len(name).to_bytes(8, "big") + name)
            digest.update(len(body).to_bytes(8, "big") + body)
    except OSError:
        return None
    return digest.hexdigest()


def checkout_commit(root: Path) -> str | None:
    """HEAD of the checkout at ``root``, or None if it cannot be read (fails closed)."""
    import subprocess
    try:
        out = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True,
                             text=True, timeout=10, check=True).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None
    return out if re.fullmatch(r"[0-9a-f]{40}", out) else None


def verified_blockers(report: dict[str, Any], root: Path = ROOT) -> list[str]:
    """Every reason VERIFIED_ANALYSIS is not allowed. Empty only if all gates pass."""
    reasons: list[str] = []
    if not VERIFIED_PATH_ENABLED:
        reasons.append("verified path disabled until the #280 gate is merged and wired")
    if not callable(FIELD_PROVENANCE_GATE):
        reasons.append("the #280 acceptance gate is not wired into this module")
    else:
        try:
            accepted = FIELD_PROVENANCE_GATE(report)
        except Exception as exc:  # fail closed
            accepted = False
            reasons.append(f"the #280 acceptance gate raised {type(exc).__name__}")
        if accepted is not True:
            reasons.append("the #280 acceptance gate did not accept every input")
    if not (Path(root) / FIELD_PROVENANCE_MODULE).is_file():
        reasons.append("field_provenance_gate_absent: #280 is not in this checkout")
    country = (report.get("geography") or {}).get("country")
    if pack_status(root, country) != "verified":
        reasons.append(f"country pack {country} is not verified in this checkout")
    if not report.get("inputs"):
        reasons.append("VERIFIED_ANALYSIS needs at least one input")
    actual_digest = pack_digest(root, country)
    if actual_digest is None or report.get("country_pack_digest") != actual_digest:
        reasons.append("country_pack_digest does not match the pack in this checkout")
    commit = checkout_commit(root)
    if commit is None or (report.get("engine") or {}).get("commit") != commit:
        reasons.append("engine.commit does not match this checkout")
    gates = report.get("gates") or {}
    if gates.get("field_provenance_gate") != "PASSED":
        reasons.append("field provenance gate did not pass")
    if gates.get("country_pack_status") != "verified":
        reasons.append("report records a non-verified country pack")
    if gates.get("engine_readiness") != "PASSED":
        reasons.append("engine readiness did not pass")
    for item in report.get("inputs") or []:
        if not isinstance(item, dict):
            continue
        if item.get("provenance_class") in NON_VERIFIABLE_CLASSES:
            reasons.append(f"input {item.get('name')} is {item.get('provenance_class')}")
        if item.get("evidence_status") != "ACCEPTED":
            reasons.append(f"input {item.get('name')} evidence is {item.get('evidence_status')}")
    return reasons


def rule_errors(report: dict[str, Any], root: Path = ROOT) -> list[str]:
    errors: list[str] = []
    mode = report.get("mode")
    vehicles = report.get("vehicles") or []
    inputs = report.get("inputs") or []
    labels = report.get("labels") or []

    # Hashes and report ID (P02).
    digest = content_hash(report)
    if report.get("content_sha256") != digest:
        errors.append("content_sha256 does not match the canonical bytes")
    if report.get("report_id") != report_id_for(digest):
        errors.append("report_id does not embed the content hash")
    if report.get("input_sha256") != input_hash(inputs):
        errors.append("input_sha256 does not match the inputs")

    # Mode vocabulary and inheritance (P09).
    if report.get("ignition_mode", "missing") != IGNITION_MODE.get(mode, "missing"):
        errors.append("ignition_mode does not follow the #282 mapping")
    if vehicles:
        weakest = max((v.get("mode") for v in vehicles), key=lambda m: MODE_RANK.get(m, 99))
        if mode != weakest:
            errors.append(f"report mode {mode} is not the weakest vehicle mode {weakest}")

    # VERIFIED_ANALYSIS is granted by gates, never by data (P05, P08).
    modes_used = {mode} | {v.get("mode") for v in vehicles}
    if VERIFIED in modes_used:
        for reason in verified_blockers(report, root):
            errors.append(f"VERIFIED_ANALYSIS refused: {reason}")

    # Illustrative label unless verified.
    if mode != VERIFIED and ILLUSTRATIVE_LABEL not in labels:
        errors.append(f"label {ILLUSTRATIVE_LABEL!r} is required unless the report is verified")
    if mode == "SYNTHETIC_SCENARIO" and not {"SYNTHETIC", "NOT_FOR_PUBLICATION"} <= set(labels):
        errors.append("synthetic reports must carry SYNTHETIC and NOT_FOR_PUBLICATION")

    # Input classes cap the mode (P06): research-only, scenario, local-only or
    # assumed inputs at CONDITIONAL_SCENARIO, synthetic inputs at SYNTHETIC_SCENARIO.
    for item in inputs:
        cls = item.get("provenance_class")
        cap = "SYNTHETIC_SCENARIO" if cls == "SYNTHETIC" else (
            "CONDITIONAL_SCENARIO" if cls in CONDITIONAL_CAP_CLASSES else None)
        if cap and mode != BLOCKED and MODE_RANK.get(mode, 99) < MODE_RANK[cap]:
            errors.append(f"input {item.get('name')} ({cls}) caps the report at {cap}")
        # 5: authoritative classes need an authoritative origin.
        if cls in ("STATUTORY", "SOURCE_PUBLISHED") and item.get("origin") not in (
                "catalogue", "country_pack", "source_benchmark"):
            errors.append(f"input {item.get('name')}: {cls} cannot come from origin {item.get('origin')}")

    names = [i.get("name") for i in inputs]
    if len(names) != len(set(names)):
        errors.append("duplicate input names")
    ids = [v.get("vehicle_id") for v in vehicles]
    if len(ids) != len(set(ids)):
        errors.append("duplicate vehicle_id values")

    # Missing inputs are listed, never defaulted (P04); a missing or retracted
    # required input blocks the report (P07).
    missing = set(report.get("missing_inputs") or [])
    evidence_status: dict[str, Any] = {}
    for entry in report.get("evidence") or []:
        if entry.get("ref") in evidence_status:
            errors.append(f"duplicate evidence ref {entry.get('ref')}")
        evidence_status[entry.get("ref")] = entry.get("status")
        if entry.get("status") == "ACCEPTED" and entry.get("digest") is None:
            errors.append(f"evidence {entry.get('ref')}: ACCEPTED evidence needs a digest")
    for key in ("missing_inputs", "labels", "mode_reasons"):
        values = report.get(key) or []
        if len(values) != len(set(values)):
            errors.append(f"{key} contains duplicates")
    # Recorded gates must match this checkout in every mode, not only VERIFIED.
    gates = report.get("gates") or {}
    country = (report.get("geography") or {}).get("country")
    if gates.get("country_pack_status") not in (None, pack_status(root, country)):
        errors.append("gates.country_pack_status does not match the checkout")
    if not (Path(root) / FIELD_PROVENANCE_MODULE).is_file() and gates.get("field_provenance_gate") != "ABSENT":
        errors.append("gates.field_provenance_gate must be ABSENT while #280 is not in the checkout")
    for item in inputs:
        name = item.get("name")
        value = item.get("value")
        kind, status, unit = item.get("kind"), item.get("value_status"), item.get("unit")
        # Money is declared by kind: integer cents, unit "cents". Units are a closed
        # vocabulary (schema), quantities need one, text and flags have none, and
        # money-like names must be declared as money, so a price cannot hide as a
        # unitless quantity or as text.
        if (kind == "money") != (unit == MONEY_UNIT):
            errors.append(f"input {name}: kind money and unit {MONEY_UNIT!r} must go together")
        if kind == "quantity" and unit is None:
            errors.append(f"input {name}: quantity inputs need a unit")
        if kind in ("text", "flag") and unit is not None:
            errors.append(f"input {name}: {kind} inputs carry no unit")
        is_rate = (bool(RATE_NAME.search(str(name))) and not HARD_MONEY_NAME.search(str(name))
                   and kind == "quantity" and unit in RATE_UNITS)
        if MONEY_NAME.search(str(name)) and not is_rate and kind != "money":
            errors.append(f"input {name}: money-like input names must be declared kind money")
        if kind in ("money", "quantity") and value is not None and (
                isinstance(value, bool) or not isinstance(value, int)):
            errors.append(f"{kind} input {name} must be an integer or null")
        if kind == "flag" and value is not None and not isinstance(value, bool):
            errors.append(f"flag input {name} must be boolean or null")
        if kind == "text" and value is not None and not isinstance(value, str):
            errors.append(f"text input {name} must be a string or null")
        # value_status gives every null an explicit reason (P04).
        if (value is None) == (status == "present"):
            errors.append(f"input {name}: value_status {status} does not match its value")
        if (status == "missing") != (name in missing):
            errors.append(f"input {name}: missing_inputs must list exactly the missing inputs")
        if status == "withheld" and mode != BLOCKED:
            errors.append(f"input {name}: only BLOCKED reports may withhold values")
        if mode == BLOCKED and kind == "money" and value is not None:
            errors.append(f"BLOCKED reports must not carry monetary input {name}")
        registered = INPUT_REGISTRY.get(name)
        if registered is None:
            errors.append(f"input {name} is not in the input registry")
        elif kind != registered[0] or unit not in registered[1]:
            errors.append(f"input {name} must be kind {registered[0]} with unit in {sorted(map(str, registered[1]))}")
        if mode == BLOCKED and kind != "money" and value is not None:
            errors.append(f"BLOCKED reports must not carry input values ({kind} input {name})")
        if mode == BLOCKED and kind == "text" and isinstance(value, str) and re.search(r"\d", value):
            errors.append(f"BLOCKED reports must not carry figures in text input {name}")
        if kind == "quantity" and isinstance(value, int) and not isinstance(value, bool) and value < 0 \
                and unit != "basis_points":
            errors.append(f"quantity input {name} must not be negative")
        ref = item.get("evidence_ref")
        claimed = item.get("evidence_status")
        if ref is None:
            if claimed not in ("NOT_APPLICABLE", "UNVERIFIED"):
                errors.append(f"input {name}: evidence status {claimed} needs an evidence_ref")
        elif ref not in evidence_status:
            errors.append(f"input {name}: evidence_ref {ref} is not in evidence[]")
        elif evidence_status[ref] != claimed:
            errors.append(f"input {name}: evidence status {claimed} contradicts evidence[] ({evidence_status[ref]})")
        if claimed in BLOCKING_EVIDENCE and (value is not None or status != "missing"):
            errors.append(f"input {name} is {claimed}: its value must be dropped and listed as missing")
        if item.get("required") and mode != BLOCKED:
            if item.get("value") is None:
                errors.append(f"required input {name} is missing; mode must be BLOCKED")
            if item.get("evidence_status") in BLOCKING_EVIDENCE:
                errors.append(f"required input {name} is {item.get('evidence_status')}; mode must be BLOCKED")
    known = {item.get("name") for item in inputs}
    for name in missing - known:
        errors.append(f"missing_inputs lists unknown input {name}")

    # Verdict figures must agree with the verdict status (#282 expected/actual cents).
    verdicts = [("verdict", report.get("verdict") or {})] + [
        (f"vehicles[{i}].benchmark.verdict", (v.get("benchmark") or {}).get("verdict") or {})
        for i, v in enumerate(vehicles) if v.get("benchmark")]
    for where, item in verdicts:
        expected, actual, status = item.get("expected_cents"), item.get("actual_cents"), item.get("status")
        if status == "PASS" and (expected is None or expected != actual):
            errors.append(f"{where}: PASS needs equal expected and actual cents")
        if status == "FAIL" and expected is not None and expected == actual:
            errors.append(f"{where}: FAIL with equal expected and actual cents")
        if status in ("NOT_RUN", "BLOCKED") and (expected is not None or actual is not None):
            errors.append(f"{where}: {status} must not carry figures")

    # BLOCKED carries reasons only, never figures.
    verdict = report.get("verdict") or {}
    if mode == BLOCKED:
        texts = [verdict.get("reason")] + list(report.get("mode_reasons") or [])
        texts += list(report.get("limitations") or [])
        texts += [s.get("ref") for s in report.get("source_snapshots") or []]
        texts += [e.get("ref") for e in report.get("evidence") or []]
        if any(isinstance(t, str) and re.search(r"\d", REFERENCE_TEXT.sub("", t)) for t in texts):
            errors.append("BLOCKED reasons and limitations must not contain money figures")
        if vehicles:
            errors.append("BLOCKED reports must not contain vehicle figures")
        if verdict.get("status") != "BLOCKED":
            errors.append("BLOCKED reports must have verdict BLOCKED")
        if verdict.get("expected_cents") is not None or verdict.get("actual_cents") is not None:
            errors.append("BLOCKED verdict must not carry figures")
    elif not vehicles:
        errors.append("a non-BLOCKED report needs at least one vehicle")
    elif verdict.get("status") == "BLOCKED":
        errors.append("verdict BLOCKED requires mode BLOCKED")

    # Per-vehicle money rules.
    km = (report.get("horizon") or {}).get("km")
    for index, vehicle in enumerate(vehicles):
        where = f"vehicles[{index}]"
        if vehicle.get("mode") == BLOCKED:
            errors.append(f"{where}: blocked vehicles are omitted, not reported with figures")
        cents = [vehicle.get("engine_total_cents"), vehicle.get("cost_per_100km_cents")]
        cents += list((vehicle.get("totals") or {}).values()) + list((vehicle.get("residual") or {}).values())
        cents += [c.get("amount_cents") for c in vehicle.get("components") or []]
        if any(c is not None and (isinstance(c, bool) or not isinstance(c, int)) for c in cents):
            errors.append(f"{where}: money must be integer cents")
        if km == 0 and vehicle.get("cost_per_100km_cents") is not None:
            errors.append(f"{where}: cost per distance must be null at zero km")
        total = vehicle.get("engine_total_cents")
        if vehicle.get("rounding_source") == "source_published" and vehicle.get("benchmark") is None:
            errors.append(f"{where}: source_published figures need a benchmark citation")
        if vehicle.get("rounding_source") != "source_published" and isinstance(km, int) and km > 0:
            expected = per_100km_cents(total, km) if isinstance(total, int) and not isinstance(total, bool) else None
            if vehicle.get("cost_per_100km_cents") != expected:
                errors.append(f"{where}: cost per distance does not match engine total and horizon km")
        names = [c.get("name") for c in vehicle.get("components") or []]
        if len(names) != len(set(names)):
            errors.append(f"{where}: duplicate component names")
        snapshot_refs = {s.get("ref") for s in report.get("source_snapshots") or []}
        if vehicle.get("benchmark") and vehicle["benchmark"].get("source_ref") not in snapshot_refs:
            errors.append(f"{where}: benchmark source_ref is not in source_snapshots")
        is_benchmark = vehicle.get("mode") == "SOURCE_BENCHMARK"
        if is_benchmark != (vehicle.get("benchmark") is not None):
            errors.append(f"{where}: benchmark block is required for, and only for, SOURCE_BENCHMARK")
        errors += _series_errors(vehicle, report, where)
    errors += _comparison_errors(report)
    return errors


def _series_errors(vehicle: dict[str, Any], report: dict[str, Any], where: str) -> list[str]:
    """Chart series (PRESSROOM-E) must agree with the vehicle totals exactly."""
    series = vehicle.get("series")
    if series is None:
        return []
    rows = series.get("monthly") or []
    months = (report.get("horizon") or {}).get("months")
    if [r.get("month") for r in rows] != list(range(0, (months or 0) + 1)):
        return [f"{where}: series must cover every month from 0 to the horizon"]
    running = 0
    for row in rows:
        running += row.get("cash_flow_cents")
        if row.get("cumulative_cents") != running:
            return [f"{where}: series cumulative_cents is not the running sum at month {row.get('month')}"]
    operating = sum(c.get("amount_cents") for c in vehicle.get("components") or []
                    if c.get("name") == "operating")
    if running + operating != (vehicle.get("totals") or {}).get("cash_flow_cents"):
        return [f"{where}: series does not sum to totals.cash_flow_cents"]
    return []


def _comparison_errors(report: dict[str, Any]) -> list[str]:
    if "comparisons" not in report:
        return []
    if report.get("mode") == BLOCKED:
        return ["BLOCKED reports must not carry comparisons"]
    from .series import comparisons as expected_comparisons  # local: series has no engine imports
    if report["comparisons"] != expected_comparisons(report.get("vehicles") or []):
        return ["comparisons do not match the vehicle series"]
    return []


def validate_report(report: Any, root: Path = ROOT) -> list[str]:
    """Return all errors; an empty list means the report is valid.

    The canonical schema is always enforced; there is no schema override.
    """
    try:
        errors = schema_errors(report)
        if errors:
            return errors
        return rule_errors(report, root)
    except Exception as exc:  # fail closed: a validator fault is never a pass
        return [f"validator error: {type(exc).__name__}: {exc}"]


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if not args:
        print("usage: python -m engine.report.validate REPORT.json [...]", file=sys.stderr)
        return 2
    status = 0
    for name in args:
        try:
            report = loads_strict(Path(name).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            print(f"{name}: unreadable: {exc}")
            status = 1
            continue
        errors = validate_report(report)
        for error in errors:
            print(f"{name}: {error}")
        if errors:
            status = 1
        else:
            print(f"{name}: OK")
    return status


if __name__ == "__main__":
    raise SystemExit(main())
