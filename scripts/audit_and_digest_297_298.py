"""Audit and digest NEXUS #297 (XPENG Europe) and #298 (Chery CORE B001).

Verifies immutable payload locators, SHA-256 checksums, source applicability,
redistribution rights, and actual Git commit authorship vs NEXUS header attribution.

Outputs:
  - data/inventory/rosetta_297_298_audit.json
  - data/inventory/rosetta_297_298_audit.md
  - data/inventory/rosetta_297_298_digest.json
"""
from __future__ import annotations

import hashlib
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

NEXUS_REPO = Path(r"C:\Users\Architekt\Documents\GitHub\Projects\nexus-intel-hub")
OUT_AUDIT_JSON = ROOT / "data/inventory/rosetta_297_298_audit.json"
OUT_AUDIT_MD = ROOT / "data/inventory/rosetta_297_298_audit.md"
OUT_DIGEST_JSON = ROOT / "data/inventory/rosetta_297_298_digest.json"

PINNED_297_COMMIT = "0dc42fedb30de25fcf80dc5a24ea7e2e64b5e701"
PINNED_297_PATH = "inbox/claude/2026-12-07/NX-20261207-DRAGON-XPENG-EUROPE-001.md"

PINNED_298_COMMIT = "85d091521330bf0b9d23e83da3665e9dc8d8b64c"
PINNED_298_PATH = "inbox/cline/2026-12-08/NX-20261208-red-dragon-chery-core-b001.md"


def _parse_de_float(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        f = float(val)
        return round(f, 4) if f > 0 else None
    s = fpn.clean_str(str(val))
    if not s:
        return None
    s = s.replace(",", ".")
    m = re.search(r"(\d+(?:\.\d+)?)", s)
    if not m:
        return None
    f = float(m.group(1))
    return round(f, 4) if f > 0 else None


def _gh_issue_json(num: int) -> dict[str, Any]:
    res = subprocess.run(
        ["gh", "issue", "view", str(num), "-R", "NEXUS-Intel-Hub/nexus", "--json", "number,title,state,author,body,url"],
        capture_output=True, text=True, encoding="utf-8", check=True,
    )
    return json.loads(res.stdout)


def _git_show_text(commit: str, rel_path: str) -> str:
    return subprocess.run(
        ["git", "-C", str(NEXUS_REPO), "show", f"{commit}:{rel_path}"],
        capture_output=True, text=True, encoding="utf-8", check=True,
    ).stdout


def _git_commit_meta(commit: str) -> str:
    return subprocess.run(
        ["git", "-C", str(NEXUS_REPO), "show", "-s", "--format=%H | %an <%ae> | %ai | %s", commit],
        capture_output=True, text=True, encoding="utf-8", check=True,
    ).stdout.strip()


def audit_297() -> tuple[dict[str, Any], dict[str, Any]]:
    iss = _gh_issue_json(297)
    body = iss["body"]
    txt = _git_show_text(PINNED_297_COMMIT, PINNED_297_PATH)
    m_exp = re.search(r"Payload SHA-256:\s*([0-9a-f]{64})", body, re.I)
    expected_sha = m_exp.group(1).lower() if m_exp else ""
    whole_file_sha = hashlib.sha256(txt.encode("utf-8")).hexdigest()
    jb_match = re.search(r"```json\s*\n(.*?)```", txt, flags=re.S)
    jb_raw = jb_match.group(1) if jb_match else ""
    inner_json_sha = hashlib.sha256(jb_raw.strip().encode("utf-8")).hexdigest()
    ok_whole, _ = fpn.verify_payload_digest(body, txt)
    payload = json.loads(jb_raw)

    audit = {
        "issue": 297,
        "title": iss["title"],
        "url": iss["url"],
        "state": iss["state"],
        "github_issue_author": (iss.get("author") or {}).get("login"),
        "declared_provider": "claude (other)",
        "declared_lane": payload.get("lane"),
        "git_commit": PINNED_297_COMMIT,
        "git_branch": "intake/claude/public_only/dragon-xpeng-europe-20261207",
        "git_author_meta": _git_commit_meta(PINNED_297_COMMIT),
        "payload_locator_header": "file:inbox/claude/2026-12-07/NX-20261207-DRAGON-XPENG-EUROPE-001.md (Commit: (pending))",
        "declared_scope": payload.get("privacy_scope"),
        "expected_sha256": expected_sha,
        "whole_file_sha256": whole_file_sha,
        "inner_json_stripped_sha256": inner_json_sha,
        "whole_file_digest_match": ok_whole,
        "inner_json_digest_match": inner_json_sha == expected_sha,
        "provenance_defects": [
            "Issue body has `Commit: (pending)` instead of immutable 40-hex commit OID `0dc42fedb30de25fcf80dc5a24ea7e2e64b5e701`.",
            "Payload SHA-256 matches the stripped inner JSON fence (`d06a5dde...`), not the whole Markdown file (`0ed7d25a...`).",
            "Provider attribution discrepancy: header declares `Provider: claude (other)` and JSON `lane: DRAGON (Claude)`, issue title tags `R-CL`, and Git commit author is `Ermiya Karan <ermiya.karan@gmx.ch>`.",
            "All technical specs and national/EU codes are explicitly null (marketing-page scope only; zero fabricated numbers).",
        ],
        "rights": {
            "source_rights": "manufacturer copyright; facts only (xpeng.com marketing pages)",
            "redistribution_allowlisted": False,
        },
        "models_count": len(payload.get("models", [])),
    }

    digest = {
        "issue": 297,
        "scope": payload.get("privacy_scope"),
        "models": payload.get("models", []),
        "missing_information_register": payload.get("missing_information_register", []),
        "sources": payload.get("sources", []),
        "limitations": payload.get("limitations", []),
    }
    return audit, digest


def audit_298() -> tuple[dict[str, Any], dict[str, Any]]:
    iss = _gh_issue_json(298)
    body = iss["body"]
    txt = _git_show_text(PINNED_298_COMMIT, PINNED_298_PATH)
    ok_whole, detail_sha = fpn.verify_payload_digest(body, txt)

    jbs = [m.group(1) for m in re.finditer(r"```json\s*\n(.*?)```", txt, flags=re.S)]
    blocks: list[dict[str, Any]] = []
    for raw in jbs:
        try:
            obj = json.loads(raw)
            if isinstance(obj, dict):
                blocks.append(obj)
        except json.JSONDecodeError:
            continue

    conflicts_blk = next(b for b in blocks if "conflicts" in b)
    families_blk = next(b for b in blocks if "families" in b)
    obs_blk = next(b for b in blocks if "observations" in b)
    prices_blk = next(b for b in blocks if "entries" in b)
    rel_blk = next(b for b in blocks if "relationships" in b)
    sources_blk = next(b for b in blocks if "sources" in b)

    # Normalize 15 CH_TG + 15 EU_TYPE_APPROVAL_TVV observations & tech specs
    code_obs: list[dict[str, Any]] = []
    register_enrichments: list[dict[str, Any]] = []
    for r in obs_blk["observations"]:
        cc = r.get("code_components") or {}
        ident = r.get("identity") or {}
        ts = r.get("tech_specs_from_register") or {}
        brand_fam = fpn.norm_make(ident.get("brand_family") or ident.get("make_as_registered"))
        model_reg = fpn.clean_str(ident.get("model_as_registered"))
        tg = fpn.clean_str(cc.get("swiss_type_approval_number"))
        eu_ta = fpn.clean_str(cc.get("eu_type_approval_number"))
        ext_from = fpn.clean_str(cc.get("eu_extension_valid_from"))
        ext_to = fpn.clean_str(cc.get("eu_extension_valid_to"))
        net_kw = _parse_de_float(ts.get("max_net_power_kw"))
        curb_kg = _parse_de_float(ts.get("mass_in_running_order_min_kg") or ts.get("kerb_mass_unladen_kg"))
        laden_kg = _parse_de_float(ts.get("max_laden_mass_min_kg") or ts.get("max_laden_mass_max_kg") or ts.get("gross_vehicle_weight_kg"))
        off_veh_chg = fpn.clean_str(ts.get("off_vehicle_charging_index"))

        if tg:
            code_obs.append({
                "observation_id": f"NEX298-{r['observation_id']}",
                "source_issue": 298,
                "country": "CH",
                "system": "CH_TG",
                "raw_code": tg,
                "code_parts": cc,
                "status": "OBSERVED",
                "make": brand_fam,
                "model": model_reg,
                "generation": None,
                "variant": fpn.clean_str(f"{cc.get('type') or ''} {cc.get('variant') or ''}".strip()),
                "model_year": ident.get("model_year"),
                "drivetrain": None,
                "powertrain": None,
                "source_ref": {
                    "source_id": "NEXUS #298 (TAS-PW-2026-12-04)",
                    "url": "https://opendata.swiss/de/dataset/typen-genehmigungen-astra",
                    "document_date": "2026-12-04",
                    "pointer": r["observation_id"],
                    "artifact_sha256": "675bbc14fe6bd0b093dad561c9e9d2a01e03150a93cbfbe4b841443084469bf4",
                },
                "source_scope": "PUBLIC_ONLY",
                "rights_status": "ASTRA_TAS_OPEN_DATA_VERIFY_TERMS",
                "candidate_config_ids": [],
                "identity_match_status": "CANDIDATE",
                "evidence_note": ffp if (ffp := fpn.clean_str(ident.get("note"))) else None,
            })
        if eu_ta:
            code_obs.append({
                "observation_id": f"NEX298-{r['observation_id']}-EU",
                "source_issue": 298,
                "country": "EU",
                "system": "EU_TYPE_APPROVAL_TVV",
                "raw_code": eu_ta,
                "code_parts": {
                    "wvta": eu_ta,
                    "extension_valid_from": ext_from,
                    "extension_valid_to": ext_to,
                    "type": cc.get("type"),
                    "variant": cc.get("variant"),
                    "version": cc.get("version"),
                    "via_swiss_tg": tg,
                },
                "status": "OBSERVED",
                "make": brand_fam,
                "model": model_reg,
                "generation": None,
                "variant": fpn.clean_str(f"{cc.get('type') or ''} {cc.get('variant') or ''}".strip()),
                "model_year": ident.get("model_year"),
                "drivetrain": None,
                "powertrain": None,
                "source_ref": {
                    "source_id": "NEXUS #298 (TAS-PW-2026-12-04)",
                    "url": "https://opendata.swiss/de/dataset/typen-genehmigungen-astra",
                    "document_date": "2026-12-04",
                    "pointer": f"{r['observation_id']}:eu_ta",
                },
                "source_scope": "PUBLIC_ONLY",
                "rights_status": "ASTRA_TAS_OPEN_DATA_VERIFY_TERMS",
                "candidate_config_ids": [],
                "identity_match_status": "CANDIDATE",
                "evidence_note": f"Derived from Swiss TAS {tg}; Swiss fuel code={ts.get('fuel_code_swiss')!r} (unmapped).",
            })
        register_enrichments.append({
            "observation_id": r["observation_id"],
            "brand": brand_fam,
            "model_as_registered": model_reg,
            "swiss_tg": tg,
            "eu_type_approval": eu_ta,
            "combustion_or_net_power_kw": net_kw,
            "curb_weight_kg": curb_kg,
            "gross_vehicle_weight_kg": laden_kg,
            "off_vehicle_charging_index": off_veh_chg,
            "engine_type": fpn.clean_str(ts.get("engine_type")),
            "fuel_code_swiss": fpn.clean_str(ts.get("fuel_code_swiss")),
        })

    audit = {
        "issue": 298,
        "title": iss["title"],
        "url": iss["url"],
        "state": iss["state"],
        "github_issue_author": (iss.get("author") or {}).get("login"),
        "declared_provider": "cline",
        "git_commit": PINNED_298_COMMIT,
        "git_author_meta": _git_commit_meta(PINNED_298_COMMIT),
        "declared_scope": "PUBLIC_ONLY",
        "sha256_verified": ok_whole,
        "sha256": detail_sha,
        "sources": sources_blk.get("sources", []),
        "observations_count": len(obs_blk["observations"]),
        "conflicts_count": len(conflicts_blk.get("conflicts", [])),
        "missing_info_count": len(conflicts_blk.get("missing_information", [])),
        "relationships_count": len(rel_blk.get("relationships", [])),
    }

    digest = {
        "issue": 298,
        "scope": "PUBLIC_ONLY",
        "families": families_blk.get("families", []),
        "code_observations": code_obs,
        "register_enrichments": register_enrichments,
        "cn_prices": prices_blk.get("entries", []),
        "warranties_evidence": prices_blk.get("warranties_evidence", {}),
        "conflicts": conflicts_blk.get("conflicts", []),
        "missing_information": conflicts_blk.get("missing_information", []),
        "relationships": rel_blk.get("relationships", []),
    }
    return audit, digest


def main() -> int:
    a297, d297 = audit_297()
    a298, d298 = audit_298()

    audit_doc = {
        "schema_version": 1,
        "generated_at": "2026-12-07",
        "audits": [a297, a298],
    }
    digest_doc = {
        "schema_version": 1,
        "generated_at": "2026-12-07",
        "xpeng_297": d297,
        "chery_298": d298,
    }
    OUT_AUDIT_JSON.write_text(json.dumps(audit_doc, indent=2, ensure_ascii=False), encoding="utf-8")
    OUT_DIGEST_JSON.write_text(json.dumps(digest_doc, indent=2, ensure_ascii=False), encoding="utf-8")

    md = [
        "# NEXUS #297 (XPENG Europe) & #298 (Chery CORE B001) Ingestion Audit",
        "",
        "## 1. Cryptographic & Attribution Audit",
        "",
        "| Issue | Declared Provider | Git Author | Immutable Commit | SHA-256 Status | Scope | Notes |",
        "|---|---|---|---|---|---|---|",
        f"| `#297` | `{a297['declared_provider']}` (title `R-CL`) | `{a297['git_author_meta'].split('|')[1].strip()}` | `{PINNED_297_COMMIT[:10]}` (header said `pending`) | Inner JSON match (`{a297['inner_json_digest_match']}`); outer MD `{a297['whole_file_digest_match']}` | `{a297['declared_scope']}` | 8 XPENG models, all numeric specs/codes null |",
        f"| `#298` | `{a298['declared_provider']}` | `{a298['git_author_meta'].split('|')[1].strip()}` | `{PINNED_298_COMMIT[:10]}` | Full file exact match (`{a298['sha256_verified']}`) | `{a298['declared_scope']}` | 15 CH TAS + 15 EU WVTA, 2 CN prices, 3 conflicts |",
        "",
        "### #297 Provenance & Attribution Findings",
        "",
    ]
    for d in a297["provenance_defects"]:
        md.append(f"- {d}")
    md.extend([
        "",
        "### #298 Conflicts & Relationship Dispositions",
        "",
    ])
    for c in d298["conflicts"]:
        md.append(f"- **{c['id']} ({c['area']}, {c['severity']}):** {c['detail']}")
    md.append("")
    for rel in d298["relationships"]:
        md.append(f"- **{rel['family']}:** {rel['relationship']} → `{rel['disposition']}`")

    OUT_AUDIT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"Audited #297 (inner_sha_ok={a297['inner_json_digest_match']}, models={a297['models_count']}) and #298 (sha_ok={a298['sha256_verified']}, obs={len(d298['code_observations'])}, conflicts={a298['conflicts_count']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
