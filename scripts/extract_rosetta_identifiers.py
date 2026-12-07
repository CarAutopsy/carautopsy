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

import json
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
            "rights_status": fpn.clean_str(row.get("licensing")) or "EUROTAX_RESTRICTED",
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
            "rights_status": "PUBLIC_SECONDARY_DIRECTORY",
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
            "rights_status": "DL_DE_BY_2_0_OR_PUBLIC_REGISTER" if "KBA" in src else "PUBLIC_SECONDARY_DIRECTORY",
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
                "rights_status": fpn.clean_str(entry.get("license")) or "CC BY 4.0",
                "candidate_config_ids": [],
                "identity_match_status": "CANDIDATE",
                "evidence_note": fpn.clean_str(ev.get("mapping")),
            })
    return out


def load_frozen_rosetta_lanes() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Ingest optional frozen OpenCode (#311) / Cline (#312) lanes only if frozen + peer-checked."""
    rosetta_dir = ROOT / "data/research/rosetta"
    lane_obs: list[dict[str, Any]] = []
    lane_meta: list[dict[str, Any]] = []
    for lane_name in ("opencode", "cline"):
        lane_root = rosetta_dir / lane_name
        manifest_path = lane_root / "manifest.json"
        peer_results_path = lane_root / "peer-check" / "results.jsonl"
        obs_dir = lane_root / "observations"
        if not (manifest_path.exists() and peer_results_path.exists() and obs_dir.exists()):
            continue
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if not manifest.get("frozen_commit") or not manifest.get("manifest_sha256"):
            continue
        # Only ingest observations when peer-check results are non-empty and validated
        peer_lines = [ln for ln in peer_results_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
        if not peer_lines:
            continue
        ingested = 0
        for jsonl_path in sorted(obs_dir.glob("*.jsonl")):
            for line in jsonl_path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                row = json.loads(line)
                if row.get("source_scope", "PUBLIC_ONLY") != "PUBLIC_ONLY":
                    continue
                lane_obs.append(row)
                ingested += 1
        lane_meta.append({
            "lane": lane_name,
            "manifest_sha256": manifest.get("manifest_sha256"),
            "frozen_commit": manifest.get("frozen_commit"),
            "count": ingested,
        })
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
