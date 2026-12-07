"""Perform mandatory >=50% stratified random cross-check on ROSETTA observations.

Sampling unit: unique observation row in `data/inventory/rosetta_identifier_observations.json`.
Stratification: (country, system, make or "UNSPECIFIED").
Deterministic selection per stratum of size N:
  Sort by SHA256("ROSETTA-310-v1|" + manifest_sha256 + "|" + observation_id) ascending,
  tie-broken by observation_id ascending; select ceil(N / 2) rows (covering singletons).

Also audits every high-risk row (status != "OBSERVED", AMBIGUOUS, or HSN-only anchor
without TSN) in a separate high-risk sweep without substituting for the random sample.

All checks independently re-read and re-verify the original pinned source (NEXUS issue
SHA-256 verification via load_verified_nexus_issue, or docs/data-sources/identity-map/v1.json)
and are labeled honestly as SAME_SOURCE_INDEPENDENT_EXTRACTION.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import extract_rosetta_identifiers as eri  # noqa: E402
import fetch_public_nexus_observations as fpn  # noqa: E402

ROSETTA_OBS_PATH = ROOT / "data/inventory/rosetta_identifier_observations.json"
IDENTITY_MAP_V1 = ROOT / "docs/data-sources/identity-map/v1.json"

SAMPLE_OUT = ROOT / "data/inventory/rosetta_crosscheck_sample.json"
RESULTS_OUT = ROOT / "data/inventory/rosetta_crosscheck_results.jsonl"
REPORT_OUT = ROOT / "data/inventory/rosetta_crosscheck_report.md"

SEED_PREFIX = "ROSETTA-310-v1"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def selection_digest(manifest_sha256: str, observation_id: str) -> str:
    msg = f"{SEED_PREFIX}|{manifest_sha256}|{observation_id}".encode("utf-8")
    return hashlib.sha256(msg).hexdigest()


def is_high_risk(obs: dict[str, Any]) -> bool:
    if obs.get("status") != "OBSERVED":
        return True
    if obs.get("identity_match_status") == "AMBIGUOUS":
        return True
    parts = obs.get("code_parts") or {}
    if obs.get("system") == "DE_HSN_TSN" and not fpn.clean_str(parts.get("tsn")):
        return True
    return False


def load_pinned_sources() -> dict[str, Any]:
    """Load and cryptographically verify original pinned sources independently."""
    sources: dict[str, Any] = {}
    for num in (291, 292, 293):
        txt, meta = eri.load_verified_nexus_issue(num)
        sources[num] = {"text": txt, "meta": meta}

    # Pre-parse raw JSON blocks for 292 & 293 directly from pinned payload
    for num in (292, 293):
        jb = re.search(r"```json\s*\n(.*?)```", sources[num]["text"], flags=re.S)
        sources[num]["json"] = json.loads(jb.group(1)) if jb else {}

    # Pre-index Section 9 rows for 291
    sec_rows: dict[str, list[str]] = {}
    txt291 = sources[291]["text"]
    idx9 = txt291.find("## 9.")
    if idx9 >= 0:
        next_sec = txt291.find("\n## ", idx9 + 4)
        sec = txt291[idx9:next_sec] if next_sec >= 0 else txt291[idx9:]
        for line in sec.splitlines():
            if not line.startswith("|") or line.startswith("|---") or "| HSN |" in line:
                continue
            cols = [c.strip() for c in line.split("|")[1:-1]]
            if len(cols) >= 8:
                sec_rows[cols[0].strip()] = cols[:8]
    sources[291]["sec9_rows"] = sec_rows

    sources["identity_map_v1"] = json.loads(IDENTITY_MAP_V1.read_text(encoding="utf-8"))
    return sources


def recheck_observation(obs: dict[str, Any], pinned: dict[str, Any]) -> dict[str, Any]:
    """Independently re-extract key assertion fields from pinned source and compare."""
    src_issue = obs.get("source_issue")
    src_ref = obs.get("source_ref") or {}
    pointer = src_ref.get("pointer") or ""
    diffs: list[str] = []
    observed_from_source: dict[str, Any] = {}

    if src_issue == 292:
        rows = pinned[292]["json"].get("observations", [])
        match = next((r for r in rows if r.get("id") == pointer or r.get("id") == obs["observation_id"]), None)
        if match is None:
            verdict = "INSUFFICIENT_EVIDENCE"
            diffs.append(f"Pointer {pointer!r} not found in NEXUS #292 JSON")
        else:
            raw_nc = str(match["natcode"]).strip() if match.get("natcode") is not None else None
            raw_st = str(match.get("natcode_status") or match.get("match_class") or "").upper()
            st = "OBSERVED" if raw_nc else ("EXPLICITLY_NOT_ASSIGNED" if "ABSEN" in raw_st else ("NOT_FOUND" if "NOT_FOUND" in raw_st else "UNKNOWN"))
            observed_from_source = {
                "raw_code": raw_nc,
                "status": st,
                "make": fpn.norm_make(match.get("make")),
                "model": fpn.clean_str(match.get("model")),
                "rights_status": fpn.clean_str(match.get("licensing")) or "EUROTAX_RESTRICTED",
                "url": fpn.clean_str(match.get("evidence_url")),
            }
            for k in ("raw_code", "status", "make", "model", "rights_status"):
                if observed_from_source[k] != obs.get(k):
                    diffs.append(f"{k}: obs={obs.get(k)!r} vs src={observed_from_source[k]!r}")
            if observed_from_source["url"] != src_ref.get("url"):
                diffs.append(f"url mismatch")
            verdict = "CONFLICT" if diffs else "MATCH"

    elif src_issue == 293:
        m = re.fullmatch(r"candidates\[(\d+)\]", pointer)
        cands = pinned[293]["json"].get("candidates", [])
        row = cands[int(m.group(1))] if m and int(m.group(1)) < len(cands) else None
        if row is None:
            verdict = "INSUFFICIENT_EVIDENCE"
            diffs.append(f"Pointer {pointer!r} not found in NEXUS #293 candidates")
        else:
            hsn = str(row.get("hsn")).strip() if row.get("hsn") is not None else None
            tsn = str(row.get("tsn")).strip() if row.get("tsn") is not None else None
            raw_code = f"{hsn}/{tsn}" if hsn and tsn else None
            st = "EXCEPTION_MARKER" if (hsn == "0000" or tsn == "000") else "OBSERVED"
            observed_from_source = {
                "raw_code": raw_code,
                "hsn": hsn,
                "tsn": tsn,
                "status": st,
                "make": fpn.norm_make(row.get("make")),
                "model": fpn.clean_str(row.get("family")),
                "rights_status": "PUBLIC_SECONDARY_DIRECTORY",
                "url": fpn.clean_str(row.get("source_url")),
            }
            if observed_from_source["raw_code"] != obs.get("raw_code"):
                diffs.append(f"raw_code mismatch: {obs.get('raw_code')!r} vs {observed_from_source['raw_code']!r}")
            if (obs.get("code_parts") or {}).get("hsn") != hsn or (obs.get("code_parts") or {}).get("tsn") != tsn:
                diffs.append("hsn/tsn mismatch")
            for k in ("status", "make", "model", "rights_status"):
                if observed_from_source[k] != obs.get(k):
                    diffs.append(f"{k} mismatch")
            if observed_from_source["url"] != src_ref.get("url"):
                diffs.append("url mismatch")
            verdict = "CONFLICT" if diffs else "MATCH"

    elif src_issue == 291:
        m = re.match(r"section9\.row\.(\d+)\s+\((.+)\)", pointer)
        row_cols = pinned[291]["sec9_rows"].get(m.group(1)) if m else None
        if row_cols is None:
            verdict = "INSUFFICIENT_EVIDENCE"
            diffs.append(f"Pointer {pointer!r} not found in NEXUS #291 section 9")
        else:
            _, hsn, tsn, model_name, _, _, cls_str, src = row_cols
            hsn = hsn.strip()
            tsn_clean = tsn.strip() if tsn.strip() not in ("—", "-", "") else None
            raw_code = f"{hsn}/{tsn_clean}" if tsn_clean else hsn
            is_zero = hsn == "0000" or tsn_clean == "000" or "ZERO_FILLED" in cls_str.upper()
            st = "EXCEPTION_MARKER" if is_zero else "OBSERVED"
            rights = "DL_DE_BY_2_0_OR_PUBLIC_REGISTER" if "KBA" in src else "PUBLIC_SECONDARY_DIRECTORY"
            observed_from_source = {
                "raw_code": raw_code,
                "hsn": hsn,
                "tsn": tsn_clean,
                "status": st,
                "rights_status": rights,
                "raw_model": model_name,
            }
            if observed_from_source["raw_code"] != obs.get("raw_code"):
                diffs.append(f"raw_code mismatch: {obs.get('raw_code')!r} vs {raw_code!r}")
            if (obs.get("code_parts") or {}).get("hsn") != hsn or (obs.get("code_parts") or {}).get("tsn") != tsn_clean:
                diffs.append("hsn/tsn mismatch")
            if st != obs.get("status") or rights != obs.get("rights_status"):
                diffs.append("status/rights mismatch")
            verdict = "CONFLICT" if diffs else "MATCH"

    elif src_ref.get("source_id") == "docs/data-sources/identity-map/v1.json":
        m = re.fullmatch(r"entries\[(\d+)\]\.evidence\.type_approval_numbers\[(\d+)\]", pointer)
        entries = pinned["identity_map_v1"].get("entries", [])
        entry = entries[int(m.group(1))] if m and int(m.group(1)) < len(entries) else None
        tas = (entry.get("evidence") or {}).get("type_approval_numbers", []) if entry else []
        ti = int(m.group(2)) if m else -1
        if entry is None or not (0 <= ti < len(tas)):
            verdict = "INSUFFICIENT_EVIDENCE"
            diffs.append(f"Pointer {pointer!r} not found in v1.json")
        else:
            ta_val = str(tas[ti]).strip()
            observed_from_source = {
                "raw_code": ta_val,
                "status": "OBSERVED",
                "make": fpn.norm_make(entry.get("consumer_make") or entry.get("make")),
                "model": fpn.clean_str(entry.get("consumer_model") or entry.get("model")),
                "rights_status": fpn.clean_str(entry.get("license")) or "CC BY 4.0",
                "url": fpn.clean_str(entry.get("source_url")),
            }
            for k in ("raw_code", "status", "make", "model", "rights_status"):
                if observed_from_source[k] != obs.get(k):
                    diffs.append(f"{k} mismatch")
            if observed_from_source["url"] != src_ref.get("url"):
                diffs.append("url mismatch")
            verdict = "CONFLICT" if diffs else "MATCH"
    else:
        verdict = "INSUFFICIENT_EVIDENCE"
        diffs.append(f"Unsupported source pointer {pointer!r}")

    return {
        "observation_id": obs["observation_id"],
        "country": obs["country"],
        "system": obs["system"],
        "make": obs.get("make") or "UNSPECIFIED",
        "source_id": src_ref.get("source_id"),
        "pointer": pointer,
        "verdict": verdict,
        "classification": "SAME_SOURCE_INDEPENDENT_EXTRACTION",
        "diffs": diffs,
        "observed_from_source": observed_from_source,
    }


def _redact_id(obs_id: str) -> str:
    return "REDACTED-OBS-" + hashlib.sha256(obs_id.encode("utf-8")).hexdigest()[:12]


def main(public_only: bool | None = None) -> int:
    if public_only is None:
        public_only = os.environ.get("CARAUTOPSY_SCOPE", "").upper() == "PUBLIC_ONLY"
    manifest_sha = sha256_file(ROSETTA_OBS_PATH)
    payload = json.loads(ROSETTA_OBS_PATH.read_text(encoding="utf-8"))
    observations: list[dict[str, Any]] = payload["identifier_observations"]
    restricted_ids = {
        o["observation_id"]
        for o in observations
        if not eri.is_public_export_allowed(o.get("rights_status"), o.get("source_scope"))
    }

    strata: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for obs in observations:
        key = (obs["country"], obs["system"], obs.get("make") or "UNSPECIFIED")
        strata[key].append(obs)

    sampled_ids: list[str] = []
    stratum_summary: list[dict[str, Any]] = []
    for key in sorted(strata):
        items = strata[key]
        ranked = sorted(
            items,
            key=lambda o: (selection_digest(manifest_sha, o["observation_id"]), o["observation_id"]),
        )
        k = math.ceil(len(items) / 2)
        chosen = ranked[:k]
        sampled_ids.extend(o["observation_id"] for o in chosen)
        stratum_summary.append({
            "country": key[0],
            "system": key[1],
            "make": key[2],
            "total": len(items),
            "sampled": len(chosen),
            "sampled_ids": [
                _redact_id(o["observation_id"]) if (public_only and o["observation_id"] in restricted_ids) else o["observation_id"]
                for o in chosen
            ],
        })

    sampled_set = set(sampled_ids)
    sample_doc = {
        "schema_version": 1,
        "public_only_redacted": public_only,
        "seed_rule": "SHA256('ROSETTA-310-v1|' + manifest_sha256 + '|' + observation_id) ascending per stratum ceil(N/2)",
        "manifest_path": "data/inventory/rosetta_identifier_observations.json",
        "manifest_sha256": manifest_sha,
        "total_observations": len(observations),
        "sample_size": len(sampled_set),
        "minimum_required": math.ceil(len(observations) / 2),
        "strata_count": len(strata),
        "strata": stratum_summary,
    }
    SAMPLE_OUT.write_text(json.dumps(sample_doc, indent=2, ensure_ascii=False), encoding="utf-8")

    # Independent re-verification of sampled rows + all high-risk rows
    pinned = load_pinned_sources()
    obs_by_id = {o["observation_id"]: o for o in observations}
    high_risk_ids = {o["observation_id"] for o in observations if is_high_risk(o)}
    audit_target_ids = sorted(sampled_set | high_risk_ids)

    results: list[dict[str, Any]] = []
    random_verdicts: Counter[str] = Counter()
    high_risk_verdicts: Counter[str] = Counter()

    for oid in audit_target_ids:
        obs = obs_by_id[oid]
        in_random = oid in sampled_set
        is_hr = oid in high_risk_ids
        res = recheck_observation(obs, pinned)
        res["in_random_sample"] = in_random
        res["high_risk_flagged"] = is_hr
        if in_random:
            random_verdicts[res["verdict"]] += 1
        if is_hr:
            high_risk_verdicts[res["verdict"]] += 1
        if public_only and oid in restricted_ids:
            red_id = _redact_id(oid)
            res["observation_id"] = red_id
            res["pointer"] = red_id
            if isinstance(res.get("observed_from_source"), dict):
                if res["observed_from_source"].get("raw_code") is not None:
                    res["observed_from_source"]["raw_code"] = "[REDACTED_EUROTAX_RESTRICTED]"
                if res["observed_from_source"].get("url") is not None:
                    res["observed_from_source"]["url"] = "[REDACTED_EUROTAX_RESTRICTED_URL]"
            res["rights_redacted"] = True
        results.append(res)

    RESULTS_OUT.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in results) + "\n",
        encoding="utf-8",
    )

    lines = [
        "# ROSETTA Stratified Random Cross-Check Report",
        "",
        f"- Manifest file: `data/inventory/rosetta_identifier_observations.json`",
        f"- Manifest SHA-256: `{manifest_sha}`",
        f"- Total observations (denominator N): **{len(observations)}**",
        f"- Mandatory random sample selected (`>= 50%` per `(country, system, make)` stratum): **{len(sampled_set)}** (`{round(100 * len(sampled_set) / len(observations), 1)}%`)",
        f"- Separate high-risk observations audited (`status != OBSERVED`, `AMBIGUOUS`, or HSN-only anchor): **{len(high_risk_ids)}** ({len(high_risk_ids - sampled_set)} additional outside random sample; zero substitution)",
        f"- Random sample verdicts: `{dict(random_verdicts)}` (`SAME_SOURCE_INDEPENDENT_EXTRACTION`)",
        f"- High-risk sweep verdicts: `{dict(high_risk_verdicts)}`",
        f"- Public-only rights redaction: `{public_only}` (`{len(restricted_ids)}` `EUROTAX_RESTRICTED` IDs/codes redacted in sample & results when true)",
        "",
        "> **Scope limitation:** Passing the stratified random cross-check verifies only the **sampled** rows against their pinned source payloads; unsampled rows remain provisional (`SAME_SOURCE_INDEPENDENT_EXTRACTION` applies only to checked rows). Same-source independent extraction does NOT establish independent factual corroboration.",
        "",
        "## Per-Stratum Sample Allocation",
        "",
        "| Country | System | Make | Stratum N | Sampled (`ceil(N/2)`) |",
        "|---|---|---|---:|---:|",
    ]
    for st in stratum_summary:
        lines.append(f"| {st['country']} | `{st['system']}` | {st['make']} | {st['total']} | {st['sampled']} |")

    REPORT_OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(
        f"Cross-check complete: total={len(observations)}, random_sample={len(sampled_set)}, "
        f"high_risk={len(high_risk_ids)}, random_verdicts={dict(random_verdicts)}, high_risk_verdicts={dict(high_risk_verdicts)}"
    )
    if random_verdicts.get("CONFLICT", 0) or random_verdicts.get("INSUFFICIENT_EVIDENCE", 0):
        return 1
    if high_risk_verdicts.get("CONFLICT", 0) or high_risk_verdicts.get("INSUFFICIENT_EVIDENCE", 0):
        return 1
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Run mandatory >=50% ROSETTA stratified random cross-check.")
    ap.add_argument("--public-only", action="store_true", help="Redact EUROTAX_RESTRICTED observation IDs, pointers, and raw codes from exported audit files.")
    args = ap.parse_args()
    raise SystemExit(main(public_only=True if args.public_only else None))
