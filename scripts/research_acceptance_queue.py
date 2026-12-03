"""Deterministic 7-state research acceptance queue evaluator (A27).

Evaluates staged research observations into explicit deterministic states:
1. ``SCHEMA_INVALID``
2. ``DUPLICATE_ID``
3. ``AMBIGUOUS_IDENTITY``
4. ``MISSING_EVIDENCE``
5. ``CONFLICTING_OBSERVATIONS``
6. ``RIGHTS_PENDING``
7. ``ACCEPTED_EVIDENCE`` (never auto-promotes; ``auto_promote=False``)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import stat
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
for _path in (str(SCRIPTS), str(ROOT)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import catalog_quality  # noqa: E402

SCHEMA_VERSION = "1.0"
MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_RECORDS = 10_000
STATES = (
    "SCHEMA_INVALID",
    "DUPLICATE_ID",
    "AMBIGUOUS_IDENTITY",
    "MISSING_EVIDENCE",
    "CONFLICTING_OBSERVATIONS",
    "RIGHTS_PENDING",
    "ACCEPTED_EVIDENCE",
)
CLEARED_RIGHTS_STATUSES = frozenset({"CLEARED_CC0", "CLEARED_CC_BY_4_0", "CLEARED_ETALAB_2_0", "CLEARED_OWNER_APPROVED"})
_AMBIGUOUS_TOKENS = frozenset({"/", "|", ",", ";"})


class AcceptanceQueueError(ValueError):
    """Fail-closed error for research acceptance queue."""


def _norm(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip())


def _no_duplicate_json_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, val in pairs:
        if key in obj:
            raise AcceptanceQueueError(f"Duplicate JSON object key detected: {key}")
        obj[key] = val
    return obj


def guard_safe_path(
    path: Path,
    *,
    is_output: bool = False,
    allow_existing_output: bool = False,
    root: Path = ROOT,
) -> Path:
    if path.exists():
        st = path.lstat()
        if stat.S_ISLNK(st.st_mode):
            raise AcceptanceQueueError("Refusing symlink path")
        if is_output and not allow_existing_output:
            raise AcceptanceQueueError("Refusing to overwrite existing output path")
    resolved = path.resolve()
    if is_output:
        for protected in ("catalog", "staging"):
            base = (root / protected).resolve()
            if resolved == base or base in resolved.parents:
                raise AcceptanceQueueError(f"Refusing write inside protected directory '{protected}/'")
    return resolved


def read_bounded_json(path: Path, *, max_bytes: int = MAX_FILE_BYTES, root: Path = ROOT) -> tuple[Any, str]:
    guard_safe_path(path, is_output=False, root=root)
    if not path.exists():
        raise AcceptanceQueueError(f"Input file does not exist: {path}")
    st_link = path.lstat()
    if stat.S_ISLNK(st_link.st_mode) or not stat.S_ISREG(st_link.st_mode):
        raise AcceptanceQueueError("Input path must be a regular non-symlink file")
    with path.open("rb") as fh:
        if not stat.S_ISREG(os.fstat(fh.fileno()).st_mode):
            raise AcceptanceQueueError("Input descriptor is not a regular file")
        raw = fh.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise AcceptanceQueueError("Input file exceeds MAX_FILE_BYTES bound")
    if not raw.strip():
        raise AcceptanceQueueError("Input file is empty")
    try:
        parsed = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_no_duplicate_json_pairs)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise AcceptanceQueueError("Malformed UTF-8/JSON input") from exc
    return parsed, hashlib.sha256(raw).hexdigest()


def _schema_reasons(rec: Any) -> list[str]:
    if not isinstance(rec, dict):
        return ["record must be a JSON object"]
    reasons: list[str] = []
    if not _norm(rec.get("observation_id")):
        reasons.append("missing observation_id")
    mkt = _norm(rec.get("market")).upper()
    if len(mkt) != 2 or not mkt.isalpha():
        reasons.append("market must be 2-letter ISO code")
    ident = rec.get("identity")
    if not isinstance(ident, dict):
        reasons.append("missing identity object")
    else:
        for req in ("make", "model", "powertrain"):
            if not _norm(ident.get(req)):
                reasons.append(f"missing identity.{req}")
    obs = rec.get("observations")
    if not isinstance(obs, dict):
        reasons.append("missing observations object")
    else:
        for k, v in obs.items():
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                if not math.isfinite(float(v)) or float(v) < 0.0:
                    reasons.append(f"invalid non-finite/negative observations.{k}")
    return reasons


def evaluate_queue(
    records: list[dict[str, Any]],
    *,
    existing_ids: set[str] | None = None,
) -> dict[str, Any]:
    """Deterministically assign each research observation to one of 7 review states."""
    if not isinstance(records, list) or not records:
        raise AcceptanceQueueError("Input records must be a non-empty list")
    if len(records) > MAX_RECORDS:
        raise AcceptanceQueueError("Record count exceeds MAX_RECORDS bound")

    prior_ids = set(existing_ids or ())
    seen_ids = Counter(
        _norm(r.get("observation_id"))
        for r in records
        if isinstance(r, dict) and _norm(r.get("observation_id"))
    )

    # Precompute cross-record commercial key collisions for ambiguity & metric conflicts.
    canon_by_idx: dict[int, dict[str, Any]] = {}
    groups_by_ck: dict[tuple[str, str, str], list[int]] = defaultdict(list)
    for idx, rec in enumerate(records):
        if _schema_reasons(rec):
            continue
        ident = rec["identity"]
        canon = catalog_quality.normalize_identity(
            {
                "identity": {
                    "make": ident.get("make"),
                    "model": ident.get("model"),
                    "generation": ident.get("generation"),
                    "variant_name": ident.get("trim") or ident.get("variant_name"),
                    "model_year_from": ident.get("model_year"),
                    "powertrain": ident.get("powertrain"),
                }
            },
            variant_id=str(rec.get("observation_id")),
        )
        canon_by_idx[idx] = canon
        groups_by_ck[(canon["canonical_key"], canon["powertrain"] or "", _norm(rec["market"]).upper())].append(idx)

    items: list[dict[str, Any]] = []
    counts: Counter[str] = Counter({s: 0 for s in STATES})

    for idx, rec in enumerate(records):
        obs_id = _norm(rec.get("observation_id")) if isinstance(rec, dict) else f"row-{idx}"
        s_reasons = _schema_reasons(rec)
        if s_reasons:
            state = "SCHEMA_INVALID"
            reasons = s_reasons
        elif seen_ids[obs_id] > 1 or obs_id in prior_ids:
            state = "DUPLICATE_ID"
            reasons = [f"duplicate observation_id '{obs_id}'"]
        else:
            canon = canon_by_idx[idx]
            ident = rec["identity"]
            trim_text = _norm(ident.get("trim") or ident.get("variant_name"))
            sources = rec.get("sources") if isinstance(rec.get("sources"), list) else []
            has_source_ref = any(
                isinstance(s, dict) and (_norm(s.get("url")) or _norm(s.get("local_ref")))
                for s in sources
            )
            fprov = rec.get("field_provenance") if isinstance(rec.get("field_provenance"), dict) else {}
            conflicts = rec.get("conflicts") if isinstance(rec.get("conflicts"), list) else []
            ck_key = (canon["canonical_key"], canon["powertrain"] or "", _norm(rec["market"]).upper())
            peer_idxs = groups_by_ck[ck_key]
            peer_prices = {
                records[p]["observations"].get("list_price_minor")
                for p in peer_idxs
                if records[p]["observations"].get("list_price_minor") is not None
            }

            if not catalog_quality.has_sufficient_identity(canon) or any(tok in trim_text for tok in _AMBIGUOUS_TOKENS):
                state = "AMBIGUOUS_IDENTITY"
                reasons = ["insufficient canonical identity or multi-trim separator detected"]
            elif not sources or not has_source_ref or not fprov:
                state = "MISSING_EVIDENCE"
                reasons = ["missing structured sources, URL/local_ref locator, or field_provenance"]
            elif conflicts or len(peer_prices) > 1:
                state = "CONFLICTING_OBSERVATIONS"
                reasons = ["explicit upstream conflicts or disagreeing peer price observations preserved"]
            else:
                rights = rec.get("rights") if isinstance(rec.get("rights"), dict) else {}
                r_status = _norm(rights.get("rights_status")).upper()
                owner_ok = rights.get("owner_reviewed") is True
                if r_status not in CLEARED_RIGHTS_STATUSES or not owner_ok:
                    state = "RIGHTS_PENDING"
                    reasons = [f"rights_status='{r_status or 'UNSET'}', owner_reviewed={owner_ok}"]
                else:
                    state = "ACCEPTED_EVIDENCE"
                    reasons = ["schema, identity, evidence, consistency, and rights cleared (staged only)"]

        counts[state] += 1
        items.append({
            "observation_id": obs_id,
            "state": state,
            "reasons": reasons,
            "auto_promote": False,
            "requires_owner_promotion": state == "ACCEPTED_EVIDENCE",
        })

    return {
        "schema_version": SCHEMA_VERSION,
        "queue": "research-acceptance-queue",
        "network_calls": 0,
        "catalog_writes": 0,
        "auto_promote": False,
        "verified_retrieval_available": bool(catalog_quality.GATES.get("VERIFIED_RETRIEVAL_AVAILABLE", False)),
        "total_records": len(records),
        "state_counts": {s: counts[s] for s in STATES},
        "items": items,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    out_path = guard_safe_path(args.out, is_output=True, allow_existing_output=False)
    payload, in_sha = read_bounded_json(args.input)
    records = payload.get("observations") if isinstance(payload, dict) else payload
    if not isinstance(records, list):
        raise AcceptanceQueueError("Input must contain a list or {'observations': [...]} object")
    report = evaluate_queue(records)
    report["input_sha256"] = in_sha
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"research_acceptance_queue: total={report['total_records']} out={out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
