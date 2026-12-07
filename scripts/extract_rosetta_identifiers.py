"""Extract ROSETTA national/EU vehicle identifier observations into a uniform JSON file.

Ingests:
  1. NEXUS #292 (R-AT-001: Austrian 6-digit Natcodes + confirmed absence / unknown)
  2. NEXUS #293 (R-DE-001: German KBA HSN/TSN candidates)
  3. NEXUS #291 (R-DE-001: Section 9 KBA candidates + 0000/000 ZERO_FILLED negative controls)
  4. docs/data-sources/identity-map/v1.json (R-EU: CC BY 4.0 EEA EU type-approval numbers)

Enforces PUBLIC_ONLY receipt header check + Payload SHA-256 verification for all
NEXUS sources. Preserves raw code strings (including leading zeros) and strict
rights/licensing metadata (e.g. EUROTAX_RESTRICTED). Never fabricates codes.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import fetch_public_nexus_observations as fpn  # noqa: E402

NEXUS_LOCAL_REPO = Path(r"C:\Users\Architekt\Documents\GitHub\Projects\nexus-intel-hub")
IDENTITY_MAP_V1 = ROOT / "docs/data-sources/identity-map/v1.json"
OUT_PATH = ROOT / "data/inventory/rosetta_identifier_observations.json"

SEED_PREFIX = "ROSETTA-310-v1"
PUBLIC_EXPORT_RIGHTS_ALLOWLIST = frozenset({
    "CC BY 4.0",
    "CC BY 4.0 (EEA type-approval microdata)",
    "CC0 1.0",
    "DL_DE_BY_2_0",
})
ALLOWED_PEER_VERDICTS = frozenset({"MATCH", "CONFLICT", "INSUFFICIENT_EVIDENCE", "ACCESS_BLOCKED"})
OPPOSITE_PEER_LANE = {"opencode": "cline", "cline": "opencode"}


def is_high_risk_obs(obs: dict[str, Any]) -> bool:
    if obs.get("status") != "OBSERVED":
        return True
    if obs.get("identity_match_status") == "AMBIGUOUS":
        return True
    parts = obs.get("code_parts") or obs.get("code_components") or {}
    if obs.get("system") == "DE_HSN_TSN" and not fpn.clean_str(parts.get("tsn")):
        return True
    return False


def is_public_export_allowed(rights_status: Any, source_scope: Any) -> bool:
    """Fail-closed explicit allowlist for PUBLIC_ONLY export/search eligibility."""
    if source_scope != "PUBLIC_ONLY":
        return False
    rights = fpn.clean_str(rights_status)
    if not rights:
        return False
    return rights in PUBLIC_EXPORT_RIGHTS_ALLOWLIST


def canonical_manifest_sha256(manifest: dict[str, Any]) -> str:
    body = {k: v for k, v in manifest.items() if k != "manifest_sha256"}
    encoded = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def compute_stratified_sample_ids(observations: list[dict[str, Any]], manifest_sha256: str) -> set[str]:
    strata: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    for obs in observations:
        key = (str(obs["country"]), str(obs["system"]), fpn.clean_str(obs.get("make")) or "UNSPECIFIED")
        strata.setdefault(key, []).append(obs)
    required: set[str] = set()
    for items in strata.values():
        ranked = sorted(
            items,
            key=lambda o: (
                hashlib.sha256(f"{SEED_PREFIX}|{manifest_sha256}|{o['observation_id']}".encode("utf-8")).hexdigest(),
                o["observation_id"],
            ),
        )
        required.update(o["observation_id"] for o in ranked[: math.ceil(len(items) / 2)])
    return required


def load_verified_nexus_issue(issue_num: int) -> tuple[str, dict[str, Any]]:
    res = subprocess.run(
        ["gh", "issue", "view", str(issue_num), "-R", "NEXUS-Intel-Hub/nexus", "--json", "number,title,body,url"],
        capture_output=True, text=True, encoding="utf-8", check=True,
    )
    iss = json.loads(res.stdout)
    body = iss.get("body") or ""
    m_scope = re.search(r"(?mi)^External audit scope:\s*([A-Za-z0-9_]+)\s*$", body)
    if not m_scope or m_scope.group(1).upper() != "PUBLIC_ONLY":
        raise ValueError(f"Issue #{issue_num} is not PUBLIC_ONLY")
    if re.search(r"\bLOCAL_ONLY\b", body):
        raise ValueError(f"Issue #{issue_num} contains LOCAL_ONLY marker")

    m_loc = re.search(r"Payload locator:\s*https://github\.com/[^/]+/[^/]+/blob/([0-9a-f]{40})/([^\s\r\n]+)", body)
    if m_loc:
        commit, rel_path = m_loc.group(1), m_loc.group(2)
        txt = subprocess.run(
            ["git", "-C", str(NEXUS_LOCAL_REPO), "show", f"{commit}:{rel_path}"],
            capture_output=True, text=True, encoding="utf-8", check=True,
        ).stdout
    else:
        txt = body

    ok, detail = fpn.verify_payload_digest(body, txt)
    if not ok:
        raise ValueError(f"Issue #{issue_num} SHA-256 verification failed: {detail}")
    return txt, {"issue": issue_num, "url": iss.get("url"), "title": iss.get("title"), "sha256": detail}


def parse_issue_292(txt: str) -> list[dict[str, Any]]:
    jb = re.search(r"```json\s*\n(.*?)```", txt, flags=re.S)
    if not jb:
        return []
    data = json.loads(jb.group(1))
    out: list[dict[str, Any]] = []
    for row in data.get("observations", []):
        nc = str(row["natcode"]).strip() if row.get("natcode") is not None else None
        raw_status = str(row.get("natcode_status") or row.get("match_class") or "").upper()
        if nc:
            status = "OBSERVED"
        elif "ABSEN" in raw_status:
            status = "EXPLICITLY_NOT_ASSIGNED"
        elif "NOT_FOUND" in raw_status:
            status = "NOT_FOUND"
        else:
            status = "UNKNOWN"

        mc = str(row.get("match_class") or "").upper()
        match_status = "CANDIDATE" if status == "OBSERVED" else "UNMATCHED"
        if mc == "EXACT_CONFIGURATION" and status == "OBSERVED":
            match_status = "CANDIDATE"

        out.append({
            "observation_id": row["id"],
            "source_issue": 292,
            "country": "AT",
            "system": "AT_NATCODE",
            "raw_code": nc,
            "code_parts": {"natcode": nc},
            "status": status,
            "make": fpn.norm_make(row.get("make")),
            "model": fpn.clean_str(row.get("model")),
            "generation": None,
            "variant": fpn.clean_str(row.get("variant")),
            "model_year": None,
            "drivetrain": None,
            "powertrain": None,
            "source_ref": {
                "source_id": "NEXUS #292",
                "url": fpn.clean_str(row.get("evidence_url")),
                "document_date": fpn.clean_str(row.get("evidence_date")),
                "pointer": row["id"],
            },
            "source_scope": "PUBLIC_ONLY",
            "rights_status": fpn.clean_str(row.get("licensing")),
            "candidate_config_ids": [],
            "identity_match_status": match_status,
            "evidence_note": fpn.clean_str(row.get("notes") or row.get("evidence_quote")),
        })
    return out


def parse_issue_293(txt: str) -> list[dict[str, Any]]:
    jb = re.search(r"```json\s*\n(.*?)```", txt, flags=re.S)
    if not jb:
        return []
    data = json.loads(jb.group(1))
    out: list[dict[str, Any]] = []
    for idx, row in enumerate(data.get("candidates", [])):
        hsn = str(row.get("hsn")).strip() if row.get("hsn") is not None else None
        tsn = str(row.get("tsn")).strip() if row.get("tsn") is not None else None
        zb1 = fpn.clean_str(row.get("zb1_field_2_2_raw"))
        if not hsn or not tsn:
            continue
        raw_code = f"{hsn}/{tsn}"
        is_zero = hsn == "0000" or tsn == "000"
        status = "EXCEPTION_MARKER" if is_zero else "OBSERVED"
        mc = str(row.get("match_class") or "").upper()
        match_status = "UNMATCHED" if is_zero else ("AMBIGUOUS" if "AMBIGUOUS" in mc else "CANDIDATE")
        obs_id = f"DE-293-{hsn}-{tsn}-{idx}"
        out.append({
            "observation_id": obs_id,
            "source_issue": 293,
            "country": "DE",
            "system": "DE_HSN_TSN",
            "raw_code": raw_code,
            "code_parts": {"hsn": hsn, "tsn": tsn, "zb1_2_2": zb1},
            "status": status,
            "make": fpn.norm_make(row.get("make")),
            "model": fpn.clean_str(row.get("family")),
            "generation": None,
            "variant": fpn.clean_str(row.get("variant_hint")),
            "model_year": None,
            "drivetrain": None,
            "powertrain": None,
            "source_ref": {
                "source_id": "NEXUS #293",
                "url": fpn.clean_str(row.get("source_url")),
                "document_date": data.get("date"),
                "pointer": f"candidates[{idx}]",
            },
            "source_scope": "PUBLIC_ONLY",
            "rights_status": fpn.clean_str(row.get("license") or row.get("rights_status")),
            "candidate_config_ids": [],
            "identity_match_status": match_status,
            "evidence_note": fpn.clean_str(row.get("note")),
        })
    return out


def parse_issue_291_section9(txt: str) -> list[dict[str, Any]]:
    idx = txt.find("## 9.")
    if idx < 0:
        return []
    next_sec = txt.find("\n## ", idx + 4)
    sec = txt[idx:next_sec] if next_sec >= 0 else txt[idx:]
    out: list[dict[str, Any]] = []
    for line in sec.splitlines():
        if not line.startswith("|") or line.startswith("|---") or "| HSN |" in line:
            continue
        cols = [c.strip() for c in line.split("|")[1:-1]]
        if len(cols) < 8:
            continue
        row_num, hsn, tsn, model_name, power, year_from, cls_str, src = cols[:8]
        hsn = hsn.strip()
        tsn = tsn.strip() if tsn.strip() not in ("—", "-", "") else None
        raw_code = f"{hsn}/{tsn}" if tsn else hsn
        is_zero = hsn == "0000" or tsn == "000"
        if is_zero or "ZERO_FILLED" in cls_str.upper():
            status = "EXCEPTION_MARKER"
            match_status = "UNMATCHED"
        elif tsn is None:
            # HSN-only anchor (must not join directly to trim/config without TSN)
            status = "OBSERVED"
            match_status = "UNMATCHED"
        else:
            status = "OBSERVED"
            match_status = "AMBIGUOUS" if "AMBIGUOUS" in cls_str.upper() else "CANDIDATE"

        # Infer make from model_name or anchor
        make = fpn.infer_make_from_text(model_name)
        if not make and hsn == "1480":
            make = "Tesla"
        model = model_name
        if make and model.lower().startswith(make.lower() + " "):
            model = model[len(make):].strip()

        my = int(year_from) if year_from.isdigit() else None
        out.append({
            "observation_id": f"DE-291-R{row_num}-{hsn}-{tsn or 'ANCHOR'}",
            "source_issue": 291,
            "country": "DE",
            "system": "DE_HSN_TSN",
            "raw_code": raw_code,
            "code_parts": {"hsn": hsn, "tsn": tsn, "zb1_2_2": None},
            "status": status,
            "make": make,
            "model": model,
            "generation": None,
            "variant": fpn.clean_str(f"{model_name} ({power})".strip()) if power not in ("—", "-") else model_name,
            "model_year": my,
            "drivetrain": None,
            "powertrain": None,
            "source_ref": {
                "source_id": "NEXUS #291",
                "url": "https://www.kba.de/",
                "document_date": "2026-04-13",
                "pointer": f"section9.row.{row_num} ({src})",
            },
            "source_scope": "PUBLIC_ONLY",
            "rights_status": None,
            "candidate_config_ids": [],
            "identity_match_status": match_status,
            "evidence_note": f"class={cls_str}; source={src}",
        })
    return out


def parse_identity_map_v1() -> list[dict[str, Any]]:
    if not IDENTITY_MAP_V1.exists():
        return []
    data = json.loads(IDENTITY_MAP_V1.read_text(encoding="utf-8"))
    out: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for idx, entry in enumerate(data.get("entries", [])):
        ev = entry.get("evidence") or {}
        tas = ev.get("type_approval_numbers") or []
        make = fpn.norm_make(entry.get("consumer_make") or entry.get("make"))
        model = fpn.clean_str(entry.get("consumer_model") or entry.get("model"))
        variant = fpn.clean_str(entry.get("variant"))
        my = entry.get("model_year") if isinstance(entry.get("model_year"), int) else None
        pt = fpn.clean_str(entry.get("powertrain"))
        for ti, ta in enumerate(tas):
            ta_str = str(ta).strip()
            if not ta_str:
                continue
            obs_id = f"EU-IMAP-{idx}-{ti}-{re.sub(r'[^A-Za-z0-9]+', '_', ta_str).strip('_')}"
            if obs_id in seen_ids:
                continue
            seen_ids.add(obs_id)
            out.append({
                "observation_id": obs_id,
                "source_issue": None,
                "country": "EU",
                "system": "EU_TYPE_APPROVAL_TVV",
                "raw_code": ta_str,
                "code_parts": {"wvta": ta_str, "tvv_variant": variant},
                "status": "OBSERVED",
                "make": make,
                "model": model,
                "generation": fpn.clean_str(entry.get("generation")),
                "variant": variant,
                "model_year": my,
                "drivetrain": None,
                "powertrain": pt,
                "source_ref": {
                    "source_id": "docs/data-sources/identity-map/v1.json",
                    "url": fpn.clean_str(entry.get("source_url")),
                    "document_date": str(data.get("dataset_year") or "2018"),
                    "pointer": f"entries[{idx}].evidence.type_approval_numbers[{ti}]",
                },
                "source_scope": "PUBLIC_ONLY",
                "rights_status": fpn.clean_str(entry.get("license")),
                "candidate_config_ids": [],
                "identity_match_status": "CANDIDATE",
                "evidence_note": fpn.clean_str(ev.get("mapping")),
            })
    return out


def validate_and_load_frozen_lane(
    lane_root: Path,
    expected_lane: str,
    peer_check_dir: Path | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Fail-closed validator for frozen OpenCode (#311) / Cline (#312) lanes and peer verification."""
    manifest_path = lane_root / "manifest.json"
    if not manifest_path.exists():
        return [], {}
    if expected_lane not in OPPOSITE_PEER_LANE:
        raise ValueError(f"Unsupported lane name {expected_lane!r}")
    expected_auditor = OPPOSITE_PEER_LANE[expected_lane]

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("lane") != expected_lane:
        raise ValueError(f"{lane_root}: manifest lane {manifest.get('lane')!r} != expected {expected_lane!r}")

    frozen_commit = str(manifest.get("frozen_commit") or "")
    manifest_sha = str(manifest.get("manifest_sha256") or "")
    if not re.fullmatch(r"[0-9a-f]{40}", frozen_commit):
        raise ValueError(f"{lane_root}: invalid frozen_commit {frozen_commit!r}")
    if not re.fullmatch(r"[0-9a-f]{64}", manifest_sha):
        raise ValueError(f"{lane_root}: invalid manifest_sha256 {manifest_sha!r}")
    if manifest_sha != canonical_manifest_sha256(manifest):
        raise ValueError(f"{lane_root}: manifest_sha256 does not match canonical manifest content")

    obs_dir = lane_root / "observations"
    files_map = manifest.get("files")
    if not obs_dir.exists() or not isinstance(files_map, dict) or not files_map:
        raise ValueError(f"{lane_root}: missing observations/ directory or empty manifest.files map")

    actual_shards = {f"observations/{p.name}": p for p in sorted(obs_dir.glob("*.jsonl"))}
    if not actual_shards or set(actual_shards.keys()) != set(files_map.keys()):
        raise ValueError(f"{lane_root}: observations shard set {sorted(actual_shards)} != manifest.files {sorted(files_map)}")

    rows: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for rel, path in sorted(actual_shards.items()):
        actual_sha = hashlib.sha256(path.read_bytes()).hexdigest()
        expected_sha = str(files_map.get(rel) or "")
        if actual_sha != expected_sha:
            raise ValueError(f"{lane_root}: SHA-256 mismatch on {rel}: actual={actual_sha} != manifest={expected_sha}")
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if row.get("source_scope") != "PUBLIC_ONLY":
                raise ValueError(f"{lane_root}: non-PUBLIC_ONLY row in frozen corpus ({row.get('observation_id')!r})")
            oid = row.get("observation_id")
            if not oid or oid in seen_ids:
                raise ValueError(f"{lane_root}: missing or duplicate observation_id {oid!r}")
            if not row.get("country") or not row.get("system"):
                raise ValueError(f"{lane_root}: missing country/system on {oid!r}")
            seen_ids.add(oid)
            rows.append(row)

    if not rows:
        raise ValueError(f"{lane_root}: frozen manifest contains 0 observation rows")

    # Coordinate cross-agent peer-check location: opposite agent's peer-check/ directory
    peer_dir = peer_check_dir or (lane_root.parent / expected_auditor / "peer-check")
    peer_sample_path = peer_dir / "sample.json"
    peer_results_path = peer_dir / "results.jsonl"
    if not peer_sample_path.exists() or not peer_results_path.exists():
        raise ValueError(f"{lane_root}: missing opposite-agent peer-check artifacts in {peer_dir}")

    peer_sample = json.loads(peer_sample_path.read_text(encoding="utf-8"))
    if (
        peer_sample.get("auditor_lane") != expected_auditor
        or peer_sample.get("peer_lane") != expected_lane
        or peer_sample.get("peer_frozen_commit") != frozen_commit
        or peer_sample.get("peer_manifest_sha256") != manifest_sha
    ):
        raise ValueError(f"{lane_root}: peer-check/sample.json auditor/corpus identity mismatch")

    required_sample_ids = compute_stratified_sample_ids(rows, manifest_sha)
    raw_sample_ids = peer_sample.get("sampled_ids")
    if not isinstance(raw_sample_ids, list):
        raise ValueError(f"{lane_root}: peer-check/sample.json missing sampled_ids list")
    sampled_set = set(raw_sample_ids)
    if len(sampled_set) < math.ceil(len(rows) / 2) or not required_sample_ids.issubset(sampled_set):
        raise ValueError(f"{lane_root}: peer-check sample fails >=50% deterministic stratified coverage")

    verdicts: dict[str, str] = {}
    for line in peer_results_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        res = json.loads(line)
        roid = res.get("observation_id")
        verdict = res.get("verdict")
        if not roid or verdict not in ALLOWED_PEER_VERDICTS:
            raise ValueError(f"{lane_root}: malformed peer-check disposition row ({roid!r}: {verdict!r})")
        if roid not in seen_ids:
            raise ValueError(f"{lane_root}: foreign observation_id {roid!r} in peer-check/results.jsonl")
        if roid in verdicts:
            raise ValueError(f"{lane_root}: duplicate observation_id {roid!r} in peer-check/results.jsonl")
        verdicts[roid] = verdict

    high_risk_ids = {r["observation_id"] for r in rows if is_high_risk_obs(r)}
    required_reviewed = required_sample_ids | high_risk_ids
    missing_verdicts = required_reviewed - set(verdicts.keys())
    if missing_verdicts:
        raise ValueError(
            f"{lane_root}: missing peer-check dispositions for required sample/high-risk IDs: {sorted(missing_verdicts)[:5]}"
        )

    # Never default unsampled rows to MATCH: stamp explicit NOT_SAMPLED / PROVISIONAL
    accepted: list[dict[str, Any]] = []
    rejected_count = 0
    peer_matched_count = 0
    not_sampled_count = 0
    for r in rows:
        oid = r["observation_id"]
        row_copy = dict(r)
        if oid in verdicts:
            if verdicts[oid] != "MATCH":
                rejected_count += 1
                continue
            row_copy["peer_verification_status"] = "PEER_MATCH"
            row_copy["verification_tier"] = "PEER_CHECKED"
            peer_matched_count += 1
        else:
            row_copy["peer_verification_status"] = "NOT_SAMPLED"
            row_copy["verification_tier"] = "PROVISIONAL"
            not_sampled_count += 1
        accepted.append(row_copy)

    meta = {
        "lane": expected_lane,
        "auditor_lane": expected_auditor,
        "manifest_sha256": manifest_sha,
        "frozen_commit": frozen_commit,
        "total_rows": len(rows),
        "sample_size": len(sampled_set),
        "high_risk_count": len(high_risk_ids),
        "accepted_rows": len(accepted),
        "peer_matched_rows": peer_matched_count,
        "not_sampled_provisional_rows": not_sampled_count,
        "rejected_peer_rows": rejected_count,
    }
    return accepted, meta


def load_frozen_rosetta_lanes(rosetta_dir: Path | None = None) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Ingest optional frozen OpenCode (#311) / Cline (#312) lanes only after strict validation."""
    base = rosetta_dir or (ROOT / "data/research/rosetta")
    lane_obs: list[dict[str, Any]] = []
    lane_meta: list[dict[str, Any]] = []
    for lane_name in ("opencode", "cline"):
        obs, meta = validate_and_load_frozen_lane(base / lane_name, lane_name)
        if meta:
            lane_obs.extend(obs)
            lane_meta.append(meta)
    return lane_obs, lane_meta


def main() -> int:
    sources_meta: list[dict[str, Any]] = []
    observations: list[dict[str, Any]] = []

    txt292, meta292 = load_verified_nexus_issue(292)
    sources_meta.append(meta292)
    observations.extend(parse_issue_292(txt292))

    txt293, meta293 = load_verified_nexus_issue(293)
    sources_meta.append(meta293)
    observations.extend(parse_issue_293(txt293))

    txt291, meta291 = load_verified_nexus_issue(291)
    sources_meta.append(meta291)
    observations.extend(parse_issue_291_section9(txt291))

    eu_obs = parse_identity_map_v1()
    sources_meta.append({
        "issue": None,
        "url": "https://www.eea.europa.eu/data-and-maps/data/co2-cars-emission-20",
        "title": "docs/data-sources/identity-map/v1.json",
        "count": len(eu_obs),
    })
    observations.extend(eu_obs)

    frozen_obs, frozen_meta = load_frozen_rosetta_lanes()
    sources_meta.extend(frozen_meta)
    observations.extend(frozen_obs)

    # Guarantee unique observation_ids
    assert len({o["observation_id"] for o in observations}) == len(observations), "Duplicate ROSETTA observation_id"

    by_system: dict[str, int] = {}
    for o in observations:
        by_system[o["system"]] = by_system.get(o["system"], 0) + 1

    payload = {
        "schema_version": 1,
        "lane": "ROSETTA-CROSSWALK",
        "scope": "PUBLIC_ONLY",
        "sources": sources_meta,
        "counts": {
            "total_observations": len(observations),
            "by_system": by_system,
        },
        "identifier_observations": observations,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Extracted {len(observations)} ROSETTA identifier observations: {by_system}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
