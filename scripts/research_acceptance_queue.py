"""Deterministic multi-state research acceptance queue evaluator (A27).

Evaluates staged research observations into explicit deterministic states:
1. ``SCHEMA_INVALID``
2. ``DUPLICATE_ID``
3. ``AMBIGUOUS_IDENTITY``
4. ``MISSING_EVIDENCE``
5. ``CONFLICTING_OBSERVATIONS``
6. ``RIGHTS_PENDING``
7. ``REVIEW_CANDIDATE`` (staged for owner/authenticated review; never accepted on self-attestation)
8. ``ACCEPTED_EVIDENCE`` (only reachable when ``VERIFIED_RETRIEVAL_AVAILABLE=True`` AND
   independently bound evidence + rights receipts pass trusted ``authority_verifier``; ``auto_promote=False``)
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
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
for _path in (str(SCRIPTS), str(ROOT)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import catalog_quality  # noqa: E402

SCHEMA_VERSION = "1.1"
MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_RECORDS = 10_000
STATES = (
    "SCHEMA_INVALID",
    "DUPLICATE_ID",
    "AMBIGUOUS_IDENTITY",
    "MISSING_EVIDENCE",
    "CONFLICTING_OBSERVATIONS",
    "RIGHTS_PENDING",
    "REVIEW_CANDIDATE",
    "ACCEPTED_EVIDENCE",
)
CLEARED_RIGHTS_STATUSES = frozenset({"CLEARED_CC0", "CLEARED_CC_BY_4_0", "CLEARED_ETALAB_2_0", "CLEARED_OWNER_APPROVED"})
_AMBIGUOUS_TOKENS = frozenset({"/", "|", ",", ";"})

TECHNICAL_FIELDS = (
    "system_power_kw",
    "peak_power_kw",
    "continuous_power_30min_kw",
    "ice_power_kw",
    "electric_motor_power_kw",
    "displacement_cm3",
    "curb_mass_kg",
    "mass_in_running_order_kg",
    "max_permissible_mass_kg",
    "wltp_consumption_l_100km",
    "wltp_consumption_wh_km",
    "co2_wltp_gpkm",
)

_FIELD_PROVENANCE_ALIASES: dict[str, tuple[str, ...]] = {
    "list_price_minor": ("list_price_minor", "price", "observations.list_price_minor", "observations.price"),
    "starting_price_minor": ("starting_price_minor", "price", "observations.starting_price_minor", "observations.price"),
    "system_power_kw": ("system_power_kw", "power.system_power_kw", "power", "observations.system_power_kw"),
    "peak_power_kw": ("peak_power_kw", "power.peak_power_kw", "power", "observations.peak_power_kw"),
    "continuous_power_30min_kw": (
        "continuous_power_30min_kw",
        "power.continuous_power_30min_kw",
        "power",
        "observations.continuous_power_30min_kw",
    ),
    "ice_power_kw": ("ice_power_kw", "power.ice_power_kw", "power"),
    "electric_motor_power_kw": ("electric_motor_power_kw", "power.electric_motor_power_kw", "power"),
    "displacement_cm3": ("displacement_cm3", "powertrain.displacement_cm3"),
    "curb_mass_kg": ("curb_mass_kg", "masses.curb_mass_kg", "masses"),
    "mass_in_running_order_kg": ("mass_in_running_order_kg", "masses.mass_in_running_order_kg", "masses"),
    "max_permissible_mass_kg": ("max_permissible_mass_kg", "masses.max_permissible_mass_kg", "masses"),
    "wltp_consumption_l_100km": ("wltp_consumption_l_100km", "wltp.consumption_l_100km", "wltp"),
    "wltp_consumption_wh_km": ("wltp_consumption_wh_km", "wltp.consumption_wh_km", "wltp"),
    "co2_wltp_gpkm": ("co2_wltp_gpkm", "wltp.co2_g_km", "wltp"),
}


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


def _extract_tech_value(obs: dict[str, Any], field: str) -> float | None:
    raw = obs.get(field)
    if raw is None and isinstance(obs.get("power"), dict):
        raw = obs["power"].get(field)
    if raw is None and isinstance(obs.get("masses"), dict):
        raw = obs["masses"].get(field)
    if raw is None or isinstance(raw, bool):
        return None
    val = float(raw)
    return round(val, 4) if math.isfinite(val) else None


def _extract_price_signature(rec: dict[str, Any]) -> tuple[int, tuple[str, str, str, str]] | None:
    """Return (price_minor, (currency, price_date, price_class, vat_status)) when exact comparison applies."""
    obs = rec.get("observations") or {}
    pblock = obs.get("price") if isinstance(obs.get("price"), dict) else {}
    dates = rec.get("dates") if isinstance(rec.get("dates"), dict) else {}

    pclass = _norm(pblock.get("price_class") or obs.get("price_class") or "").upper()
    if not pclass and obs.get("list_price_minor") is not None:
        pclass = "EXACT"
    elif not pclass and obs.get("starting_price_minor") is not None:
        pclass = "STARTING_FROM"

    if pclass == "EXACT":
        minor = pblock.get("amount_minor") if pblock.get("amount_minor") is not None else obs.get("list_price_minor")
    elif pclass == "STARTING_FROM":
        minor = pblock.get("amount_minor") if pblock.get("amount_minor") is not None else obs.get("starting_price_minor")
    else:
        return None

    if not isinstance(minor, int) or isinstance(minor, bool) or minor < 0:
        return None

    currency = _norm(pblock.get("currency") or obs.get("currency")).upper() or "UNKNOWN"
    price_date = _norm(pblock.get("price_date") or dates.get("price_date") or obs.get("price_date")) or "UNKNOWN"
    vat_status = _norm(pblock.get("vat_status") or obs.get("vat_status")).upper() or "UNKNOWN"
    return minor, (currency, price_date, pclass, vat_status)


def _populated_metric_keys(rec: dict[str, Any]) -> list[str]:
    obs = rec.get("observations") or {}
    keys: list[str] = []
    if obs.get("list_price_minor") is not None:
        keys.append("list_price_minor")
    elif obs.get("starting_price_minor") is not None:
        keys.append("starting_price_minor")
    elif isinstance(obs.get("price"), dict) and obs["price"].get("amount_minor") is not None:
        pcls = _norm(obs["price"].get("price_class")).upper()
        keys.append("starting_price_minor" if pcls == "STARTING_FROM" else "list_price_minor")

    for field in TECHNICAL_FIELDS:
        if _extract_tech_value(obs, field) is not None:
            keys.append(field)
    return keys


def _has_bound_field_provenance(
    metric: str,
    fprov: dict[str, Any],
    source_ids: set[str],
) -> bool:
    candidates = _FIELD_PROVENANCE_ALIASES.get(metric, (metric,))
    entry: Any = None
    for alias in candidates:
        if alias in fprov and fprov[alias]:
            entry = fprov[alias]
            break
    if entry is None:
        return False
    if isinstance(entry, str):
        return bool(_norm(entry))
    if isinstance(entry, dict):
        has_locator = any(bool(_norm(entry.get(k))) for k in ("locator", "section", "url", "local_ref", "source_id"))
        has_list_ids = isinstance(entry.get("source_ids"), list) and any(bool(_norm(x)) for x in entry["source_ids"])
        if not has_locator and not has_list_ids:
            return False
        if source_ids:
            cited: list[str] = []
            if _norm(entry.get("source_id")):
                cited.append(_norm(entry["source_id"]))
            if isinstance(entry.get("source_ids"), list):
                cited.extend(_norm(x) for x in entry["source_ids"] if _norm(x))
            if cited and not all(cid in source_ids for cid in cited):
                return False
        return True
    return False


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
    authority_verifier: Callable[[str, str, dict[str, Any]], bool] | None = None,
    trusted_receipts: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Deterministically assign each research observation to an explicit review state.

    Self-attested ``rights.owner_reviewed=True`` or inline receipt dicts inside
    a record NEVER grant ``ACCEPTED_EVIDENCE``. Without ``VERIFIED_RETRIEVAL_AVAILABLE=True``
    and an independently bound receipt confirmed by ``authority_verifier``, clean
    records stop at ``REVIEW_CANDIDATE``.
    """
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

    canon_by_idx: dict[int, dict[str, Any]] = {}
    tech_groups: dict[tuple[str, str, str], list[int]] = defaultdict(list)
    price_groups: dict[tuple[str, str, str, str, str, str, str], list[tuple[int, int]]] = defaultdict(list)

    for idx, rec in enumerate(records):
        if _schema_reasons(rec):
            continue
        ident = rec["identity"]
        mkt = _norm(rec["market"]).upper()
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
        ck = canon["canonical_key"]
        pt = canon["powertrain"] or ""
        tech_groups[(ck, pt, mkt)].append(idx)

        psig = _extract_price_signature(rec)
        if psig is not None:
            minor, (cur, pdate, pcls, vat) = psig
            if "UNKNOWN" not in (cur, pdate, pcls, vat):
                price_groups[(ck, pt, mkt, cur, pdate, pcls, vat)].append((idx, minor))

    # Precompute conflicting technical groups and conflicting price buckets.
    tech_conflict_groups: set[tuple[str, str, str]] = set()
    for gk, idxs in tech_groups.items():
        if len(idxs) < 2:
            continue
        for field in TECHNICAL_FIELDS:
            vals = {
                _extract_tech_value(records[i]["observations"], field)
                for i in idxs
                if _extract_tech_value(records[i]["observations"], field) is not None
            }
            if len(vals) > 1:
                tech_conflict_groups.add(gk)
                break

    price_conflict_buckets: set[tuple[str, str, str, str, str, str, str]] = {
        pk for pk, pairs in price_groups.items() if len({m for _, m in pairs}) > 1
    }

    verified_gate = bool(catalog_quality.GATES.get("VERIFIED_RETRIEVAL_AVAILABLE", False))
    items: list[dict[str, Any]] = []
    counts: Counter[str] = Counter({s: 0 for s in STATES})

    for idx, rec in enumerate(records):
        obs_id = _norm(rec.get("observation_id")) if isinstance(rec, dict) else f"row-{idx}"
        rec_digest = hashlib.sha256(
            json.dumps(rec, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        ).hexdigest()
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
            mkt = _norm(rec["market"]).upper()
            trim_text = _norm(ident.get("trim") or ident.get("variant_name"))
            sources = rec.get("sources") if isinstance(rec.get("sources"), list) else []
            has_source_ref = any(
                isinstance(s, dict) and (_norm(s.get("url")) or _norm(s.get("local_ref")))
                for s in sources
            )
            source_ids = {_norm(s.get("source_id")) for s in sources if isinstance(s, dict) and _norm(s.get("source_id"))}
            fprov = rec.get("field_provenance") if isinstance(rec.get("field_provenance"), dict) else {}
            populated_metrics = _populated_metric_keys(rec)
            unbound_metrics = [m for m in populated_metrics if not _has_bound_field_provenance(m, fprov, source_ids)]

            conflicts = rec.get("conflicts") if isinstance(rec.get("conflicts"), list) else []
            ck_tech = (canon["canonical_key"], canon["powertrain"] or "", mkt)
            has_tech_conflict = ck_tech in tech_conflict_groups
            psig = _extract_price_signature(rec)
            has_price_conflict = False
            if psig is not None:
                _, (cur, pdate, pcls, vat) = psig
                if "UNKNOWN" not in (cur, pdate, pcls, vat):
                    has_price_conflict = (canon["canonical_key"], canon["powertrain"] or "", mkt, cur, pdate, pcls, vat) in price_conflict_buckets

            if not catalog_quality.has_sufficient_identity(canon) or any(tok in trim_text for tok in _AMBIGUOUS_TOKENS):
                state = "AMBIGUOUS_IDENTITY"
                reasons = ["insufficient canonical identity or multi-trim separator detected"]
            elif not sources or not has_source_ref or not populated_metrics or unbound_metrics:
                state = "MISSING_EVIDENCE"
                reasons = [
                    "missing structured sources, URL/local_ref locator, populated metric, or field-level provenance: "
                    + ", ".join(unbound_metrics or ["no_bound_metrics"])
                ]
            elif conflicts or has_tech_conflict or has_price_conflict:
                state = "CONFLICTING_OBSERVATIONS"
                reasons = ["explicit upstream conflicts or disagreeing peer technical/price observations"]
            else:
                rights = rec.get("rights") if isinstance(rec.get("rights"), dict) else {}
                r_status = _norm(rights.get("rights_status")).upper()
                owner_ok = rights.get("owner_reviewed") is True
                if r_status not in CLEARED_RIGHTS_STATUSES or not owner_ok:
                    state = "RIGHTS_PENDING"
                    reasons = [f"rights_status='{r_status or 'UNSET'}', owner_reviewed={owner_ok}"]
                else:
                    # Independently verified acceptance is impossible on self-attested flags or inline receipts.
                    receipt_bundle = (trusted_receipts or {}).get(obs_id)
                    receipt_ok = (
                        verified_gate
                        and authority_verifier is not None
                        and isinstance(receipt_bundle, dict)
                        and authority_verifier(obs_id, rec_digest, receipt_bundle)
                    )
                    if receipt_ok:
                        state = "ACCEPTED_EVIDENCE"
                        reasons = ["independently verified evidence & rights receipt cleared (manual promotion only)"]
                    else:
                        state = "REVIEW_CANDIDATE"
                        reasons = [
                            "review-candidate only: self-attested rights/provenance never grant ACCEPTED_EVIDENCE "
                            "(VERIFIED_RETRIEVAL_AVAILABLE=False or missing trusted authority receipt)"
                        ]

        counts[state] += 1
        items.append({
            "observation_id": obs_id,
            "canonical_record_sha256": rec_digest,
            "state": state,
            "reasons": reasons,
            "auto_promote": False,
            "requires_owner_promotion": state in {"REVIEW_CANDIDATE", "ACCEPTED_EVIDENCE"},
        })

    return {
        "schema_version": SCHEMA_VERSION,
        "queue": "research-acceptance-queue",
        "network_calls": 0,
        "catalog_writes": 0,
        "auto_promote": False,
        "verified_retrieval_available": verified_gate,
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
