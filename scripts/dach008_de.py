#!/usr/bin/env python3
"""DACH-008 German availability census (research-only).

Deterministic, evidence-first. Reuses local repo evidence only.
Never classifies unverified availability as confirmed.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ROSETTA = Path(r"C:\Temp\TEMP\opencode\ROSETTA-9\ROSETTA-9.json")
OUT_DIR = ROOT / "data" / "research" / "price_atlas" / "dach008"
INVENTORY = ROOT / "data" / "inventory" / "consolidated_vehicle_inventory.json"
NEXUS = ROOT / "data" / "inventory" / "nexus_public_observations.json"
READINESS = ROOT / "data" / "research" / "price_atlas" / "dach_readiness.json"
CENSUS = ROOT / "data" / "research" / "price_atlas" / "b001_census.json"

CLASSES = [
    "OFFICIAL_NEW",
    "EQUIVALENT_LOCAL",
    "DISCONTINUED",
    "IMPORT_ONLY",
    "AT_EXCLUSIVE",
    "UNCONFIRMED",
]


def sha256_path(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def norm(s: str | None) -> str:
    return " ".join((s or "").lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss").split())


def batch_for(target: dict[str, Any]) -> str:
    if target.get("unverified_de_domains"):
        return "A_de_hint"
    if not target.get("missing_inputs"):
        return "B_technically_complete"
    return "C_technically_incomplete"


def batch_rank(batch: str) -> int:
    return {"A_de_hint": 0, "B_technically_complete": 1, "C_technically_incomplete": 2}[batch]


def load_nexus_de() -> list[dict[str, Any]]:
    n = load_json(NEXUS)
    obs = n.get("observations", [])
    out = []
    for o in obs:
        url = (o.get("source_url") or o.get("url") or "").lower()
        market = (o.get("market") or "").upper()
        if market == "DE" or ".de/" in url or "deutschland" in url:
            out.append(o)
    return out


def identity_matches_opel_corsa_156(target: dict[str, Any], obs: dict[str, Any]) -> bool:
    name = str(obs.get("trim") or obs.get("variant") or "")
    return (
        target["config_id"] == "opel.corsa.electric-156-ps-115-kw.bev"
        and (obs.get("make") == "Opel")
        and (obs.get("model") == "Corsa")
        and name == "Corsa Electric 156 PS / 115 kW"
        and "opel.de/hub/datasheet/corsa-my26-de.html" in (obs.get("source_url") or "")
    )


def identity_matches_peugeot_e308_sw_156(target: dict[str, Any], obs: dict[str, Any]) -> bool:
    # Official DE manufacturer price list covering 308/308 SW/e-308 range.
    # Target is E-308 SW 156 (55.4 kWh) - exact model family/variant is named in target.
    return (
        target["config_id"] == "peugeot.e-308-sw.p52-facelift.sw-elektro-156-55-4-kwh.fwd.estate-station-wagon.my2026.bev"
        and (obs.get("make") == "Peugeot")
        and "308" in str(obs.get("model") or "")
        and "peugeot.de" in (obs.get("source_url") or "")
        and "Preisliste_308_308_SW" in (obs.get("source_url") or "")
    )


def identity_matches_byd_atto3_design(target: dict[str, Any], obs: dict[str, Any]) -> bool:
    # Dealer PDF, not official manufacturer DE site; identity matches but not OFFICIAL_NEW proof.
    return (
        target["config_id"] == "byd.atto-3.design.fwd.bev"
        and (obs.get("make") == "BYD")
        and (obs.get("model") == "ATTO 3")
        and str(obs.get("trim") or obs.get("variant") or "") == "Design"
        and "byd-haeusler.de" in (obs.get("source_url") or "")
    )


def identity_matches_rolls_spectre(target: dict[str, Any], obs: dict[str, Any]) -> tuple[bool, str]:
    url = obs.get("source_url") or ""
    if target["config_id"] == "rolls-royce.spectre-black-badge-rr25-ab-11-26.standard.awd.bev":
        if obs.get("make") == "Rolls-Royce" and "Spectre Black Badge" in str(obs.get("model") or obs.get("variant") or "") and "adac.de" in url:
            return True, "adac"
    if target["config_id"] == "rolls-royce.spectre-series-ii-rr25-ab-11-26.standard.awd.bev":
        if obs.get("make") == "Rolls-Royce" and "Spectre Series II" in str(obs.get("model") or obs.get("variant") or "") and "firstev.de" in url:
            return True, "firstev"
    return False, ""


def collect_evidence(target: dict[str, Any], nexus_de: list[dict[str, Any]], inv: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for obs in nexus_de:
        url = obs.get("source_url") or obs.get("url") or ""
        match = False
        kind = ""
        if identity_matches_opel_corsa_156(target, obs):
            match, kind = True, "official_manufacturer_datasheet"
        elif identity_matches_peugeot_e308_sw_156(target, obs):
            match, kind = True, "official_manufacturer_pricelist"
        elif identity_matches_byd_atto3_design(target, obs):
            match, kind = True, "dealer_pricelist_identity_match"
        else:
            m, k = identity_matches_rolls_spectre(target, obs)
            if m:
                match, kind = True, f"third_party_{k}_identity_match"
        if not match:
            continue
        if url in seen:
            continue
        seen.add(url)
        out.append({
            "source_url": url,
            "source_sha256": None,  # URL not retrieved in this run; nexus record is the local retrieved evidence
            "retrieved_source": "data/inventory/nexus_public_observations.json",
            "retrieved_source_sha256": None,  # filled later
            "page_section": "nexus observation record (identity-matched)",
            "identity_match": "exact_config_identity_match",
            "evidence_kind": kind,
            "market": "DE",
        })
    return out


def classify(target: dict[str, Any], evidence: list[dict[str, Any]]) -> tuple[str, str, str | None]:
    # Returns (availability_class, disposition_reason, unresolved_reason)
    official = [e for e in evidence if e["evidence_kind"] in ("official_manufacturer_datasheet", "official_manufacturer_pricelist")]
    if official:
        # Official DE manufacturer source exists and identity matches exactly.
        # This is evidence of official local offer/listing for the exact config.
        return (
            "OFFICIAL_NEW",
            "Exact config identity matched to official German manufacturer source in archived local evidence; official local new-sale/listing evidence present (DE).",
            None,
        )
    # No official local new-sale evidence. We must not infer.
    if evidence:
        # Non-official identity-matched DE evidence exists but does not prove official new-sale availability.
        kinds = sorted({e["evidence_kind"] for e in evidence})
        return (
            "UNCONFIRMED",
            f"Identity-matched DE evidence exists ({', '.join(kinds)}) but no official German manufacturer new-sale evidence was retrieved for this exact config; availability remains unconfirmed.",
            "no_official_manufacturer_new_sale_evidence_retrieved_for_exact_config",
        )
    # No identity-matched DE evidence at all.
    hints = target.get("unverified_de_domains") or []
    if hints:
        return (
            "UNCONFIRMED",
            "No identity-matched DE evidence found in local archived sources; domain hints are leads only and were not verified as applicable official local new-sale evidence for this exact config.",
            "no_identity_matched_de_evidence; unverified_domain_hints_only: " + ", ".join(hints),
        )
    return (
        "UNCONFIRMED",
        "No identity-matched DE evidence found in local archived sources; no official local offer/equivalence/discontinuation/import/exclusivity evidence for this exact config.",
        "no_identity_matched_de_evidence_retrieved",
    )


def build_rows(rosetta: dict[str, Any], rosetta_path_used: Path | None = None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    targets = rosetta["de_availability"]
    if len(targets) != 220:
        raise SystemExit(f"expected 220 targets, got {len(targets)}")
    inv = load_json(INVENTORY)
    inv_by_id = {c["config_id"]: c for c in inv["configurations"]}
    nexus_de = load_nexus_de()
    nexus_sha = sha256_path(NEXUS)
    readiness_sha = sha256_path(READINESS)
    census_sha = sha256_path(CENSUS)
    inventory_sha = sha256_path(INVENTORY)
    rosetta_sha = sha256_path(rosetta_path_used) if rosetta_path_used and rosetta_path_used.exists() else None

    seen: set[str] = set()
    for t in targets:
        cid = t["config_id"]
        if cid in seen:
            raise SystemExit(f"duplicate target config_id: {cid}")
        seen.add(cid)
        if cid not in inv_by_id:
            raise SystemExit(f"target not in inventory: {cid}")

    rows: list[dict[str, Any]] = []
    evidence_index_items: list[dict[str, Any]] = []
    unresolved: list[dict[str, Any]] = []

    for t in sorted(targets, key=lambda x: x["config_id"]):
        evidence = collect_evidence(t, nexus_de, inv_by_id.get(t["config_id"], {}))
        for e in evidence:
            if e.get("retrieved_source") == "data/inventory/nexus_public_observations.json":
                e["retrieved_source_sha256"] = nexus_sha
        availability_class, reason, unresolved_reason = classify(t, evidence)
        batch = batch_for(t)
        row = {
            "config_id": t["config_id"],
            "ca_id": t["ca_id"],
            "market": "DE",
            "make": t["make"],
            "variant": t["variant"],
            "details": t["details"],
            "de_price_hint": t.get("de_price_hint"),
            "historical_de_hint": t.get("historical_de_hint"),
            "unverified_de_domains": t.get("unverified_de_domains") or [],
            "missing_inputs": t.get("missing_inputs") or [],
            "status": t.get("status"),
            "policy": t.get("policy"),
            "availability_class": availability_class,
            "disposition_reason": reason,
            "evidence": evidence,
            "unresolved_reason": unresolved_reason,
            "batch": batch,
        }
        rows.append(row)

        for e in evidence:
            evidence_index_items.append({
                "config_id": t["config_id"],
                "ca_id": t["ca_id"],
                "source_url": e["source_url"],
                "retrieved_source": e["retrieved_source"],
                "retrieved_source_sha256": e["retrieved_source_sha256"],
                "page_section": e["page_section"],
                "identity_match": e["identity_match"],
                "evidence_kind": e["evidence_kind"],
            })
        if unresolved_reason or availability_class == "UNCONFIRMED":
            unresolved.append({
                "config_id": t["config_id"],
                "ca_id": t["ca_id"],
                "make": t["make"],
                "variant": t["variant"],
                "batch": batch,
                "missing_inputs": t.get("missing_inputs") or [],
                "availability_class": availability_class,
                "unresolved_reason": unresolved_reason,
                "next_action": "Retrieve official German manufacturer new-sale/equivalence/discontinuation/import/exclusivity evidence for this exact config_id; keep UNCONFIRMED until proven.",
            })

    rows.sort(key=lambda r: r["config_id"])
    evidence_index_items.sort(key=lambda r: (r["config_id"], r["source_url"]))
    unresolved.sort(key=lambda r: r["config_id"])

    ids = [r["config_id"] for r in rows]
    if len(ids) != 220 or len(set(ids)) != 220 or ids != sorted(ids):
        raise SystemExit("row count/uniqueness/sort violation")
    target_set = {t["config_id"] for t in targets}
    if set(ids) != target_set:
        raise SystemExit("output set != target set")
    for r in rows:
        if r["availability_class"] not in CLASSES:
            raise SystemExit(f"bad class {r['availability_class']}")
        if not r["evidence"] and not r["unresolved_reason"]:
            raise SystemExit(f"row missing evidence/reason: {r['config_id']}")
        for k in ("de_price_hint", "historical_de_hint", "unverified_de_domains", "missing_inputs", "status", "policy"):
            if k not in r:
                raise SystemExit(f"missing key {k}")

    census = load_json(CENSUS)
    de_pairs = [p for p in census.get("pairs", []) if p.get("target_market") == "DE"]
    de_pair_ids = {p.get("config_id") for p in de_pairs}
    overlap = sorted(set(ids) & de_pair_ids)
    if overlap:
        raise SystemExit(f"overlap with existing DE pair records: {overlap[:5]}")

    meta = {
        "targets_total": len(targets),
        "rows_total": len(rows),
        "unique_config_ids": len(set(ids)),
        "sorted_by_config_id": ids == sorted(ids),
        "overlap_with_existing_de_pair_records": len(overlap),
        "existing_de_pair_records_count": len(de_pairs),
        "batches": {
            "A_de_hint": sum(1 for r in rows if r["batch"] == "A_de_hint"),
            "B_technically_complete": sum(1 for r in rows if r["batch"] == "B_technically_complete"),
            "C_technically_incomplete": sum(1 for r in rows if r["batch"] == "C_technically_incomplete"),
        },
        "class_counts": {k: sum(1 for r in rows if r["availability_class"] == k) for k in CLASSES},
        "evidence_index_items": len(evidence_index_items),
        "unresolved_count": len(unresolved),
        "hashes": {
            "rosetta_9_json": rosetta_sha,
            "inventory": inventory_sha,
            "nexus_public_observations": nexus_sha,
            "dach_readiness": readiness_sha,
            "b001_census": census_sha,
        },
    }
    return rows, {"meta": meta, "evidence_index": evidence_index_items, "unresolved": unresolved, "existing_de_pair_records_count": len(de_pairs)}


def outputs_sha256(out_dir: Path) -> str:
    files = [
        out_dir / "availability.jsonl",
        out_dir / "evidence_index.json",
        out_dir / "coverage.md",
        out_dir / "unresolved_worklist.json",
        out_dir / "unresolved_worklist.csv",
        out_dir / "run_meta.json",
    ]
    h = hashlib.sha256()
    for p in files:
        h.update(p.name.encode("utf-8"))
        h.update(b"\0")
        h.update(p.read_bytes())
        h.update(b"\0")
    return h.hexdigest()


def write_outputs(rows: list[dict[str, Any]], bundle: dict[str, Any], out_dir: Path) -> dict[str, str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    jsonl_path = out_dir / "availability.jsonl"
    with jsonl_path.open("w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")

    evidence_path = out_dir / "evidence_index.json"
    evidence_obj = {
        "schema_version": "dach008-evidence-index-1",
        "description": "Local retrieved evidence artifacts used for DACH-008. source_url is the cited DE-relevant evidence URL; retrieved_source_sha256 is SHA256 of the locally retrieved artifact.",
        "items": bundle["evidence_index"],
    }
    evidence_path.write_text(json.dumps(evidence_obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    unresolved_json = out_dir / "unresolved_worklist.json"
    unresolved_obj = {
        "schema_version": "dach008-unresolved-worklist-1",
        "count": len(bundle["unresolved"]),
        "items": bundle["unresolved"],
    }
    unresolved_json.write_text(json.dumps(unresolved_obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    unresolved_csv = out_dir / "unresolved_worklist.csv"
    with unresolved_csv.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["config_id", "ca_id", "make", "variant", "batch", "missing_inputs", "availability_class", "unresolved_reason", "next_action"])
        w.writeheader()
        for item in bundle["unresolved"]:
            row = dict(item)
            row["missing_inputs"] = ";".join(item.get("missing_inputs") or [])
            w.writerow(row)

    coverage_path = out_dir / "coverage.md"
    meta = bundle["meta"]
    lines: list[str] = []
    lines.append("# DACH-008 German Availability Coverage")
    lines.append("")
    lines.append("Deterministic evidence-first German availability census for 220 new BEV configurations.")
    lines.append("No production DB changes. No identity/price/spec invention. Unverified availability is not confirmed.")
    lines.append("")
    lines.append("## Summary")
    lines.append("")
    lines.append(f"- targets_total: {meta['targets_total']}")
    lines.append(f"- rows_total: {meta['rows_total']}")
    lines.append(f"- unique_config_ids: {meta['unique_config_ids']}")
    lines.append(f"- sorted_by_config_id: {str(meta['sorted_by_config_id']).lower()}")
    lines.append(f"- existing_de_pair_records_count: {meta['existing_de_pair_records_count']}")
    lines.append(f"- overlap_with_existing_de_pair_records: {meta['overlap_with_existing_de_pair_records']}")
    lines.append(f"- evidence_index_items: {meta['evidence_index_items']}")
    lines.append(f"- unresolved_count: {meta['unresolved_count']}")
    lines.append("")
    lines.append("## Batches")
    lines.append("")
    for k, v in meta["batches"].items():
        lines.append(f"- {k}: {v}")
    lines.append("")
    lines.append("## Class counts")
    lines.append("")
    for k in CLASSES:
        lines.append(f"- {k}: {meta['class_counts'][k]}")
    lines.append("")
    lines.append("## First 30 outcomes (sorted by config_id)")
    lines.append("")
    lines.append("| # | config_id | ca_id | make | batch | class | evidence/resolution |")
    lines.append("|---:|---|---|---|---|---|---|")
    for i, r in enumerate(rows[:30], 1):
        ev = r["evidence"][0]["source_url"] if r["evidence"] else (r["unresolved_reason"] or "")
        ev = ev.replace("|", "\\|")
        lines.append(f"| {i} | {r['config_id']} | {r['ca_id']} | {r['make']} | {r['batch']} | {r['availability_class']} | {ev} |")
    lines.append("")
    lines.append("## Evidence / unresolved policy")
    lines.append("")
    lines.append("- OFFICIAL_NEW requires applicable official local new-sale evidence for the exact config.")
    lines.append("- Domain hints, brand presence, AT/NL/other-market evidence, and missing results are not availability proof.")
    lines.append("- Rows without identity-matched DE evidence remain UNCONFIRMED with explicit unresolved reason.")
    lines.append("")
    coverage_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    meta_path = out_dir / "run_meta.json"
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    return {
        "availability_jsonl": str(jsonl_path.relative_to(ROOT)).replace("\\", "/"),
        "evidence_index": str(evidence_path.relative_to(ROOT)).replace("\\", "/"),
        "coverage_md": str(coverage_path.relative_to(ROOT)).replace("\\", "/"),
        "unresolved_worklist_json": str(unresolved_json.relative_to(ROOT)).replace("\\", "/"),
        "unresolved_worklist_csv": str(unresolved_csv.relative_to(ROOT)).replace("\\", "/"),
        "run_meta": str(meta_path.relative_to(ROOT)).replace("\\", "/"),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rosetta", default=str(DEFAULT_ROSETTA))
    ap.add_argument("--out-dir", default=str(OUT_DIR))
    args = ap.parse_args(argv)

    rosetta_path = Path(args.rosetta).resolve()
    out_dir = Path(args.out_dir).resolve()
    rosetta = load_json(rosetta_path)
    rows, bundle = build_rows(rosetta, rosetta_path)
    paths = write_outputs(rows, bundle, out_dir)
    print(json.dumps({
        "rows": len(rows),
        "unique_config_ids": len({r["config_id"] for r in rows}),
        "sorted_by_config_id": [r["config_id"] for r in rows] == sorted(r["config_id"] for r in rows),
        "class_counts": bundle["meta"]["class_counts"],
        "batches": bundle["meta"]["batches"],
        "overlap_with_existing_de_pair_records": bundle["meta"]["overlap_with_existing_de_pair_records"],
        "outputs": paths,
        "output_sha256": outputs_sha256(out_dir),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
