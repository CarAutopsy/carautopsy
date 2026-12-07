"""Audit and digest R-INT-008: XPENG #301 (d5653c6), #299 OMODA/JAECOO (48c93e8),
#300 EXEED (140619f), and #314 XPENG Swiss approval reproduction.

Outputs:
  - data/inventory/rosetta_r_int_008_audit.json
  - data/inventory/rosetta_r_int_008_audit.md
  - data/inventory/rosetta_r_int_008_digest.json
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

NEXUS_REPO = Path(r"C:\Users\Architekt\Documents\GitHub\Projects\nexus")
OUT_AUDIT_JSON = ROOT / "data/inventory/rosetta_r_int_008_audit.json"
OUT_AUDIT_MD = ROOT / "data/inventory/rosetta_r_int_008_audit.md"
OUT_DIGEST_JSON = ROOT / "data/inventory/rosetta_r_int_008_digest.json"

XPENG_B002_COMMIT = "d5653c6d156a791d16d342318233c0360bfc2d40"
OMODA_JAECOO_B002_COMMIT = "48c93e8"
EXEED_B003_COMMIT = "140619f"
PR_314_HEAD_COMMIT = "1f2640da2b99d708149233a10b1fb48787d6295a"
PR_314_PRIMARY_COMMIT = "645bcb1ecd073ae77b676855d680110981ae1ffc"

NEXUS_SPECS = [
    {
        "issue": 299,
        "commit": "c14aaa6a9d5febcaadc23ab82efa007f78afdffb",
        "path": "inbox/cline/2026-12-08/NX-20261208-red-dragon-omoda-jaecoo-eu-b002.md",
        "expected_sha256": "fc7500b3f0143a706680988ad33db741132e2d018b2a68e230a034af3097b134",
        "carautopsy_commit": OMODA_JAECOO_B002_COMMIT,
        "label": "RED-DRAGON-OMODA-JAECOO-EU-B002-20261208",
    },
    {
        "issue": 300,
        "commit": "facffd2d6bacb7cbbff3efd51682c9992cd8bfef",
        "path": "inbox/cline/2026-12-08/NX-20261208-red-dragon-exeed-cn-b003.md",
        "expected_sha256": "feb7c4d70dcc4e382701b26cf863d4d616d80bef433abec2e8f3c647e0ea4a18",
        "carautopsy_commit": EXEED_B003_COMMIT,
        "label": "RED-DRAGON-EXEED-CN-B003-20261208",
    },
    {
        "issue": 301,
        "commit": "2d8a591e078085b9922af27d58bcc6ae184827a3",
        "path": "inbox/cline/2026-12-08/NX-20261208-DRAGON-XPENG-EUROPE-B002-PRIMARY-SOURCES.md",
        "expected_sha256": "50430fafcd4d974692ddbb5cdbb0f4593ecdd5683477d71b4b52167eb999d0de",
        "carautopsy_commit": XPENG_B002_COMMIT,
        "label": "DRAGON-XPENG-EUROPE-B002-PRIMARY-SOURCES",
    },
]


def _git_show_bytes(repo: Path, rev_path: str) -> bytes:
    return subprocess.run(
        ["git", "-C", str(repo), "show", rev_path],
        capture_output=True,
        check=True,
    ).stdout


def _git_show_text(repo: Path, rev_path: str) -> str:
    return _git_show_bytes(repo, rev_path).decode("utf-8")


def _git_show_json(repo: Path, rev_path: str) -> Any:
    return json.loads(_git_show_text(repo, rev_path))


def _git_meta(repo: Path, commit: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), "show", "-s", "--format=%H | %an <%ae> | %aI | %s", commit],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    ).stdout.strip()


def _gh_issue_json(num: int) -> dict[str, Any]:
    res = subprocess.run(
        ["gh", "issue", "view", str(num), "-R", "NEXUS-Intel-Hub/nexus", "--json", "number,title,state,author,createdAt,body,url"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return json.loads(res.stdout)


def _de_float(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return float(val) if val > 0 else None
    s = str(val).strip().replace(",", ".")
    m = re.search(r"(\d+(?:\.\d+)?)", s)
    if not m:
        return None
    f = float(m.group(1))
    return f if f > 0 else None


def audit_nexus_submissions() -> list[dict[str, Any]]:
    audits = []
    for spec in NEXUS_SPECS:
        iss = _gh_issue_json(spec["issue"])
        raw = _git_show_bytes(NEXUS_REPO, f"{spec['commit']}:{spec['path']}")
        actual_sha = hashlib.sha256(raw).hexdigest()
        m_body_sha = re.search(r"Payload SHA-256:\s*([0-9a-f]{64})", iss["body"], re.I)
        body_sha = m_body_sha.group(1).lower() if m_body_sha else ""
        m_cap = re.search(r"Actual UTC capture:\s*([^\r\n]+)", iss["body"], re.I)
        declared_capture = m_cap.group(1).strip() if m_cap else None
        commit_meta = _git_meta(NEXUS_REPO, spec["commit"])
        car_meta = _git_meta(ROOT, spec["carautopsy_commit"])
        future_dated = bool(declared_capture and "2026-12-08" in declared_capture and iss["createdAt"].startswith("2026-12-07"))

        audits.append({
            "issue": spec["issue"],
            "label": spec["label"],
            "title": iss["title"],
            "url": iss["url"],
            "state": iss["state"],
            "github_issue_author": (iss.get("author") or {}).get("login"),
            "github_created_at": iss["createdAt"],
            "declared_capture_timestamp": declared_capture,
            "future_dated_metadata_receipt": {
                "detected": future_dated,
                "declared": declared_capture,
                "actual_issue_created_at": iss["createdAt"],
                "actual_nexus_commit_meta": commit_meta,
                "resolution": "Preserved additively in audit receipt without rewriting upstream git commit.",
            },
            "nexus_commit": spec["commit"],
            "nexus_blob_path": spec["path"],
            "carautopsy_commit": spec["carautopsy_commit"],
            "carautopsy_commit_meta": car_meta,
            "expected_sha256": spec["expected_sha256"],
            "body_declared_sha256": body_sha,
            "actual_blob_sha256": actual_sha,
            "sha256_verified": actual_sha == spec["expected_sha256"] and body_sha == spec["expected_sha256"],
            "blob_bytes": len(raw),
            "scope": "PUBLIC_ONLY",
        })
    return audits


def reproduce_pr314_xpeng_swiss() -> dict[str, Any]:
    """Reproduce all 33 XPENG Swiss TAS rows directly from pinned #314 commits."""
    results_by_commit: dict[str, list[dict[str, Any]]] = {}
    for commit in (PR_314_HEAD_COMMIT, PR_314_PRIMARY_COMMIT):
        files = subprocess.run(
            ["git", "-C", str(ROOT), "ls-tree", "-r", "--name-only", commit, "data/research/rosetta/cline/observations"],
            capture_output=True, text=True, check=True,
        ).stdout.splitlines()
        rows: list[dict[str, Any]] = []
        for rel in sorted(files):
            if not rel.endswith(".jsonl"):
                continue
            txt = _git_show_text(ROOT, f"{commit}:{rel}")
            for line_no, line in enumerate(txt.splitlines(), 1):
                if not line.strip():
                    continue
                if "xpeng" not in line.lower() and "xiaopeng" not in line.lower():
                    continue
                obj = json.loads(line)
                cp = obj.get("code_components") or {}
                ident = obj.get("identity") or {}
                rows.append({
                    "shard": rel,
                    "line": line_no,
                    "locator": (obj.get("source_ref") or {}).get("locator"),
                    "observation_id": obj.get("observation_id"),
                    "swiss_tg": cp.get("swiss_type_approval_number"),
                    "eu_type_approval": cp.get("eu_type_approval_number"),
                    "type": cp.get("type"),
                    "variant": cp.get("variant"),
                    "version": cp.get("version"),
                    "make": ident.get("make"),
                    "model": ident.get("model"),
                    "drivetrain": ident.get("drivetrain"),
                    "powertrain": ident.get("powertrain"),
                    "date_of_approval": (obj.get("evidence") or {}).get("date_of_approval"),
                    "fuel_code_swiss": (obj.get("evidence") or {}).get("fuel_code_swiss"),
                })
        results_by_commit[commit] = rows

    head_rows = results_by_commit[PR_314_HEAD_COMMIT]
    primary_rows = results_by_commit[PR_314_PRIMARY_COMMIT]
    same_tg_set = [r["swiss_tg"] for r in head_rows] == [r["swiss_tg"] for r in primary_rows]
    by_model = dict(Counter(r["model"] for r in head_rows))
    return {
        "pr_314_head_commit": PR_314_HEAD_COMMIT,
        "pr_314_primary_commit": PR_314_PRIMARY_COMMIT,
        "head_xpeng_count": len(head_rows),
        "primary_xpeng_count": len(primary_rows),
        "identical_across_head_and_primary": same_tg_set,
        "by_model": by_model,
        "shards": sorted({r["shard"] for r in head_rows}),
        "correction_to_issue_301": (
            "NEXUS #301 cross-reference claimed 0 XPENG rows in ASTRA TAS frozen commit 645bcb1; "
            f"reproduced scan across {PR_314_PRIMARY_COMMIT[:8]} and {PR_314_HEAD_COMMIT[:8]} proves "
            f"{len(head_rows)} XPENG CH_TG rows in ch-036.jsonl and ch-037.jsonl ({by_model})."
        ),
        "rows": head_rows,
    }


def digest_xpeng_b002() -> dict[str, Any]:
    prefix = "data/research/red-dragon/cline/xpeng-europe-b002"
    sources_doc = _git_show_json(ROOT, f"{XPENG_B002_COMMIT}:{prefix}/sources.json")
    g6_g9_doc = _git_show_json(ROOT, f"{XPENG_B002_COMMIT}:{prefix}/variant-specs-g6-g9.json")
    p7plus_doc = _git_show_json(ROOT, f"{XPENG_B002_COMMIT}:{prefix}/variant-specs-p7plus.json")
    x9_l03_doc = _git_show_json(ROOT, f"{XPENG_B002_COMMIT}:{prefix}/variant-specs-x9-l03.json")
    p7_leg_doc = _git_show_json(ROOT, f"{XPENG_B002_COMMIT}:{prefix}/variant-specs-p7-legacy.json")
    contradictions_doc = _git_show_json(ROOT, f"{XPENG_B002_COMMIT}:{prefix}/contradictions.json")
    crossref_doc = _git_show_json(ROOT, f"{XPENG_B002_COMMIT}:{prefix}/cross-reference.json")

    sources_by_id = {s["id"]: s for s in sources_doc.get("sources", [])}
    parsed_editions: list[dict[str, Any]] = []
    narrative_only_editions: list[dict[str, Any]] = []
    skipped_metadata_entries = 0

    def _collect_variants(model_label: str, doc_file: str, ed_source: str, container: dict[str, Any]) -> None:
        nonlocal skipped_metadata_entries
        raw_variants = container.get("variants") or []
        valid_variants = []
        for item in raw_variants:
            if isinstance(item, dict) and item.get("variant"):
                valid_variants.append(item)
            else:
                skipped_metadata_entries += 1
        if not valid_variants and container.get("variants_note"):
            narrative_only_editions.append({
                "model": model_label,
                "source": ed_source,
                "doc_file": doc_file,
                "status": "narrative_note_only",
                "variants_note": container.get("variants_note"),
            })
            return
        parsed_editions.append({
            "model": model_label,
            "doc_file": doc_file,
            "source": ed_source,
            "source_meta": sources_by_id.get(ed_source, {}),
            "edition_warnings": container.get("provisional_warning") or (sources_by_id.get(ed_source) or {}).get("warning_text"),
            "variants": valid_variants,
        })

    for fn, doc in (
        ("variant-specs-g6-g9.json", g6_g9_doc),
        ("variant-specs-p7plus.json", p7plus_doc),
        ("variant-specs-x9-l03.json", x9_l03_doc),
        ("variant-specs-p7-legacy.json", p7_leg_doc),
    ):
        for m in doc.get("models", []):
            mlabel = m["model"]
            if "editions" in m:
                for ed in m["editions"]:
                    _collect_variants(mlabel, fn, ed.get("source") or "", ed)
            else:
                _collect_variants(mlabel, fn, m.get("source") or "", m)

    return {
        "commit": XPENG_B002_COMMIT,
        "sources_count": len(sources_doc.get("sources", [])),
        "sources": sources_doc.get("sources", []),
        "parsed_editions_count": len(parsed_editions),
        "parsed_variant_rows_total": sum(len(e["variants"]) for e in parsed_editions),
        "skipped_metadata_entries": skipped_metadata_entries,
        "narrative_only_editions": narrative_only_editions,
        "parsed_editions": parsed_editions,
        "edition_contradictions": contradictions_doc.get("edition_contradictions", []),
        "internal_inconsistencies": contradictions_doc.get("internal_inconsistencies", []),
        "gaps": crossref_doc.get("gaps", []),
    }


def digest_omoda_jaecoo_b002() -> dict[str, Any]:
    prefix = "data/research/red-dragon/cline/chery-omoda-jaecoo-eu-b002"
    cfg_doc = _git_show_json(ROOT, f"{OMODA_JAECOO_B002_COMMIT}:{prefix}/configurations.json")
    conf_doc = _git_show_json(ROOT, f"{OMODA_JAECOO_B002_COMMIT}:{prefix}/conflicts-and-missing.json")
    recon_doc = _git_show_json(ROOT, f"{OMODA_JAECOO_B002_COMMIT}:{prefix}/reconciliation.json")
    src_doc = _git_show_json(ROOT, f"{OMODA_JAECOO_B002_COMMIT}:{prefix}/sources.json")

    code_obs: list[dict[str, Any]] = []
    register_rows: list[dict[str, Any]] = []
    for c in cfg_doc.get("configs", []):
        oid = c["observation_id"]
        brand = c["brand"].title() if c["brand"] != "OMODA" and c["brand"] != "JAECOO" else c["brand"]
        model = c["model_eu"]
        tg = c["swiss_tg"]
        eu_app = c["eu_type_approval"]
        tvv = c.get("tvv") or {}
        specs = c.get("specs") or {}
        masses = c.get("masses") or {}
        ovc = specs.get("off_vehicle_charging_index")
        inferred_pt = "BEV" if specs.get("fuel_code_swiss") == "E" else ("PHEV" if str(ovc).upper() == "TRUE" else ("HEV" if str(ovc).upper() == "FALSE" else None))
        sref = c.get("source_ref") or {}
        src_obj = {
            "source_id": sref.get("source_id", "astra-tas-personenwagen"),
            "url": sref.get("url"),
            "document_date": sref.get("release", "TAS-PW-2026-12-04"),
            "pointer": sref.get("locator"),
        }
        code_obs.append({
            "observation_id": f"NX299_{oid}_CH",
            "source_issue": 299,
            "country": "CH",
            "system": "CH_TG",
            "raw_code": tg,
            "code_parts": {
                "swiss_tg": tg,
                "eu_type_approval_number": eu_app,
                "eu_extension_range": c.get("eu_extension_range"),
                "type": tvv.get("type"),
                "variant": tvv.get("variant"),
                "version": tvv.get("version"),
                "off_vehicle_charging_index": ovc,
                "engine_type": specs.get("engine_type"),
            },
            "status": "OBSERVED",
            "make": brand,
            "model": model,
            "generation": None,
            "variant": f"{tvv.get('type', '')}/{tvv.get('variant', '')}".strip("/"),
            "model_year": 2026,
            "drivetrain": "AWD" if "4X4" in model.upper() or "GL" in str(tvv.get("variant")) else None,
            "powertrain": inferred_pt,
            "source_ref": src_obj,
            "source_scope": "PUBLIC_ONLY",
            "rights_status": "OGD-CH-ATTRIBUTION-REQUIRED",
            "identity_match_status": "UNMATCHED",
            "evidence_note": f"NEXUS #299 Swiss ASTRA TAS ({sref.get('locator')}); ovc={ovc}; engine={specs.get('engine_type')}",
        })
        code_obs.append({
            "observation_id": f"NX299_{oid}_EU",
            "source_issue": 299,
            "country": "EU",
            "system": "EU_TYPE_APPROVAL_TVV",
            "raw_code": eu_app,
            "code_parts": {
                "eu_type_approval_number": eu_app,
                "eu_extension_range": c.get("eu_extension_range"),
                "type": tvv.get("type"),
                "variant": tvv.get("variant"),
                "version": tvv.get("version"),
                "linked_swiss_tg": tg,
            },
            "status": "OBSERVED",
            "make": brand,
            "model": model,
            "generation": None,
            "variant": f"{tvv.get('type', '')}/{tvv.get('variant', '')}".strip("/"),
            "model_year": 2026,
            "drivetrain": "AWD" if "4X4" in model.upper() or "GL" in str(tvv.get("variant")) else None,
            "powertrain": inferred_pt,
            "source_ref": src_obj,
            "source_scope": "PUBLIC_ONLY",
            "rights_status": "OGD-CH-ATTRIBUTION-REQUIRED",
            "identity_match_status": "UNMATCHED",
            "evidence_note": f"NEXUS #299 EU WVTA via Swiss ASTRA TAS ({tg}; {sref.get('locator')})",
        })
        register_rows.append({
            "observation_id": oid,
            "brand": brand,
            "model_eu": model,
            "swiss_tg": tg,
            "eu_type_approval": eu_app,
            "eu_extension_range": c.get("eu_extension_range"),
            "tvv": tvv,
            "powertrain": inferred_pt,
            "max_net_power_kw": _de_float(specs.get("max_net_power_kw")),
            "fuel_code_swiss": specs.get("fuel_code_swiss"),
            "off_vehicle_charging_index": ovc,
            "engine_type": specs.get("engine_type"),
            "running_order_min_kg": _de_float(masses.get("running_order_min_kg")),
            "running_order_max_kg": _de_float(masses.get("running_order_max_kg")),
            "laden_min_kg": _de_float(masses.get("laden_min_kg")),
            "dimensions_mm": c.get("dimensions"),
            "seating": c.get("seating"),
            "approved": (c.get("lifecycle") or {}).get("approved"),
        })

    return {
        "commit": OMODA_JAECOO_B002_COMMIT,
        "configs_count": len(register_rows),
        "code_observations_count": len(code_obs),
        "code_observations": code_obs,
        "register_rows": register_rows,
        "conflicts": conf_doc.get("conflicts", []),
        "missing_information": conf_doc.get("missing_information", []),
        "reconciliation": recon_doc,
        "sources": src_doc,
    }


def digest_exeed_b003() -> dict[str, Any]:
    prefix = "data/research/red-dragon/cline/chery-exeed-cn-b003"
    cfg_doc = _git_show_json(ROOT, f"{EXEED_B003_COMMIT}:{prefix}/configurations.json")
    conf_doc = _git_show_json(ROOT, f"{EXEED_B003_COMMIT}:{prefix}/conflicts-and-missing.json")
    recon_doc = _git_show_json(ROOT, f"{EXEED_B003_COMMIT}:{prefix}/reconciliation.json")
    return {
        "commit": EXEED_B003_COMMIT,
        "configs_count": len(cfg_doc.get("configs", [])),
        "configs": cfg_doc.get("configs", []),
        "conflicts": conf_doc.get("conflicts", []),
        "missing_information": conf_doc.get("missing_information", []),
        "reconciliation": recon_doc,
    }


def main() -> None:
    audits = audit_nexus_submissions()
    pr314_xpeng = reproduce_pr314_xpeng_swiss()
    xpeng_b002 = digest_xpeng_b002()
    oj_b002 = digest_omoda_jaecoo_b002()
    exeed_b003 = digest_exeed_b003()

    audit_out = {
        "schema_version": 1,
        "generated_at": "2026-12-07",
        "work_order": "R-INT-008",
        "all_nexus_sha256_verified": all(a["sha256_verified"] for a in audits),
        "audits": audits,
        "pr_314_xpeng_reproduction": {
            k: v for k, v in pr314_xpeng.items() if k != "rows"
        },
        "xpeng_b002_audit": {
            "commit": xpeng_b002["commit"],
            "sources_count": xpeng_b002["sources_count"],
            "parsed_editions_count": xpeng_b002["parsed_editions_count"],
            "parsed_variant_rows_total": xpeng_b002["parsed_variant_rows_total"],
            "skipped_metadata_entries": xpeng_b002["skipped_metadata_entries"],
            "narrative_only_editions": xpeng_b002["narrative_only_editions"],
            "edition_contradictions_count": len(xpeng_b002["edition_contradictions"]),
            "internal_inconsistencies_count": len(xpeng_b002["internal_inconsistencies"]),
            "gaps_count": len(xpeng_b002["gaps"]),
        },
        "omoda_jaecoo_299_summary": {
            "commit": oj_b002["commit"],
            "configs_count": oj_b002["configs_count"],
            "code_observations_count": oj_b002["code_observations_count"],
            "conflicts_count": len(oj_b002["conflicts"]),
        },
        "exeed_300_summary": {
            "commit": exeed_b003["commit"],
            "configs_count": exeed_b003["configs_count"],
            "conflicts_count": len(exeed_b003["conflicts"]),
        },
    }
    OUT_AUDIT_JSON.write_text(json.dumps(audit_out, indent=2, ensure_ascii=False), encoding="utf-8")

    md_lines = [
        "# R-INT-008 Audit Receipt (#299, #300, #301 & PR #314 XPENG Reproduction)",
        "",
        "| NEXUS Issue | Commit | Expected & Actual SHA-256 Match | CarAutopsy Commit | Capture Metadata Receipt |",
        "|---:|---|---|---|---|",
    ]
    for a in audits:
        md_lines.append(
            f"| `#{a['issue']}` ({a['label']}) | `{a['nexus_commit'][:10]}` | `{a['sha256_verified']}` (`{a['actual_blob_sha256'][:12]}...`) | `{a['carautopsy_commit'][:10]}` | Declared `{a['declared_capture_timestamp']}` vs issue `{a['github_created_at']}` |"
        )
    md_lines.extend([
        "",
        "## PR #314 XPENG Swiss TAS Reproduction",
        f"- {pr314_xpeng['correction_to_issue_301']}",
        f"- Identical across `#314` primary (`{PR_314_PRIMARY_COMMIT[:8]}`) and head (`{PR_314_HEAD_COMMIT[:8]}`): `{pr314_xpeng['identical_across_head_and_primary']}`.",
        "",
        "## XPENG B002 (`d5653c6`) Digest",
        f"- Official sources pinned: **{xpeng_b002['sources_count']}**; parsed editions: **{xpeng_b002['parsed_editions_count']}** (**{xpeng_b002['parsed_variant_rows_total']}** populated variant rows; **{xpeng_b002['skipped_metadata_entries']}** non-variant metadata objects skipped).",
        f"- Narrative-note-only edition flagged (not column-complete): `{[e['source'] for e in xpeng_b002['narrative_only_editions']]}`.",
        f"- Edition contradictions preserved: **{len(xpeng_b002['edition_contradictions'])}**; internal inconsistencies preserved: **{len(xpeng_b002['internal_inconsistencies'])}**; research gaps: **{len(xpeng_b002['gaps'])}**.",
        "",
        "## Chery-Group B002 (#299) & B003 (#300) Digest",
        f"- `#299` OMODA/JAECOO EU B002 (`{OMODA_JAECOO_B002_COMMIT}`): **{oj_b002['configs_count']}** Swiss TAS rows (**{oj_b002['code_observations_count']}** `CH_TG` + `EU_TYPE_APPROVAL_TVV` observations), resolves `RD-B001-C02` via `off_vehicle_charging_index`, **{len(oj_b002['conflicts'])}** conflicts.",
        f"- `#300` EXEED China B003 (`{EXEED_B003_COMMIT}`): **{exeed_b003['configs_count']}** CN observations with server-side prices (`CNY`) and specs, **{len(exeed_b003['conflicts'])}** conflicts.",
    ])
    OUT_AUDIT_MD.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    digest_out = {
        "schema_version": 1,
        "generated_at": "2026-12-07",
        "pr_314_xpeng": pr314_xpeng,
        "xpeng_b002": xpeng_b002,
        "omoda_jaecoo_299": oj_b002,
        "exeed_300": exeed_b003,
    }
    OUT_DIGEST_JSON.write_text(json.dumps(digest_out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        f"R-INT-008 audited #299-#301 (all_sha_ok={audit_out['all_nexus_sha256_verified']}), "
        f"reproduced #314 XPENG CH={pr314_xpeng['head_xpeng_count']} ({pr314_xpeng['by_model']}), "
        f"digested XPENG B002={xpeng_b002['parsed_variant_rows_total']} variant rows, "
        f"#299={oj_b002['configs_count']} TAS rows, #300={exeed_b003['configs_count']} EXEED rows."
    )


if __name__ == "__main__":
    main()
