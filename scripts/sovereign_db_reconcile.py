#!/usr/bin/env python3
"""SOVEREIGN II Ã¢â‚¬â€ executable database reconciliation (Tasks 1-5).

Content-level corpus discovery, field-level extraction (no manual retyping),
acceptance classification, engine-input utilization counts computed from
tco_adapter's FIELD_MAP, and a deterministic engine input contract resolver.
Zero network access. Read-only over existing repositories/branches/worktrees.
"""
from __future__ import annotations
import glob, hashlib, json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
OUT = ROOT / "docs" / "sovereign"
FOUNDRY_PATH = Path("/home/architekt/wt-gemini-foundry-math-lab")


def sha(p: Path):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _dig_any(node, path):
    """SOV-004 shared read-only path resolver: dict keys + numeric list indices.
    Returns (found, value); distinguishes missing path from a present null."""
    cur = node
    for part in path.split("."):
        if isinstance(cur, list):
            if not re.fullmatch(r"0|[1-9][0-9]*", part):
                return False, None
            idx = int(part)
            if idx >= len(cur):
                return False, None
            cur = cur[idx]
        elif isinstance(cur, dict):
            if part not in cur:
                return False, None
            cur = cur[part]
        else:
            return False, None
    return True, cur


def _dig(node, path):
    return _dig_any(node, path)[1]


def unit_of(field: str) -> str:
    if field.endswith("_eur") or "eur_" in field:
        return "EUR"
    for u in ("_wh_km", "_wh", "_w", "_kg", "_gpkm", "_pct", "_kw", "_minor"):
        if field.endswith(u):
            return {"_wh_km": "Wh/km", "_wh": "Wh", "_w": "W", "_kg": "kg", "_gpkm": "g/km", "_pct": "%", "_kw": "kW", "_minor": "EUR minor"}[u]
    if "date" in field:
        return "ISO date"
    return "scalar"


def classify(rec: dict, adapted: dict) -> str:
    if (rec.get("extensions") or {}).get("quarantine"):
        return "QUARANTINED"
    if adapted.get("accepted"):
        return "ADAPTER_COMPATIBLE_CONDITIONAL"
    if str(rec.get("status", "")) == "UNVERIFIED" or "RESEARCH" in str(rec.get("status", "")):
        return "RESEARCH_ONLY"
    return "RAW_OBSERVATION"


def extract_record_observations(vid: str, rec: dict, ev: dict, corpus_meta: dict) -> list:
    """Task 2: field-level observations for one accepted variant, traced to artifacts."""
    from tco_adapter import adapt_record
    adapted = adapt_record(rec)
    rec_path = f"catalog/variants/{vid}.json"
    ev_rel = (rec.get("extensions", {}).get("roadworthy", {}) or {}).get("evidence_artifact")
    obs = []
    prov = {p.get("field"): p for p in rec.get("field_provenance", {}).get("provenance", []) if isinstance(p, dict)}
    for prov_list in rec.get("field_provenance", {}).values():
        pass
    fp = rec.get("field_provenance", {})
    entries = []
    for k, v in fp.items():
        if isinstance(v, dict) and "status" in v:
            entries.append((k, v))
    ident = rec.get("identity", {})
    for field, meta in entries:
        found, value = _dig_any(rec, field)
        extraction = "missing" if not found else ("null" if value is None else "found")
        is_price = field.startswith("offers.")
        src = next((s for s in ev.get("primary_sources", []) if s.get("source_id") == ("AT-PL" if is_price else "ADAC-TEST")), {})
        obs.append({
            "corpus_id": "ACCEPTED_CATALOGUE",
            "artifact_path": rec_path, "artifact_sha256": None,
            "source_locator": {"record_path": field, "evidence_artifact": ev_rel, "evidence_field": field},
            "identity": f"{ident.get('make')} {ident.get('model')} {ident.get('variant_name')}",
            "variant_id": vid, "market": rec.get("offers", [{}])[0].get("market", "AT"),
            "field": field, "value": value, "unit": unit_of(field),
            "measurement_basis": meta.get("limitation") or meta.get("source_url", ""),
            "evidence_status": meta.get("status", "unknown"),
            "acceptance_receipt": "ADAPTER_COMPATIBLE (tco_adapter) + CONDITIONAL_SCENARIO extension Ã¢â‚¬â€ NOT independent acceptance",
            "permitted_use": "conditional scenario calculation only; publication blocked (SENTINEL HOLD, DATA-RIGHTS)",
            "mapped_by_adapter": field in adapted.get("mapped_fields", []),
            "extraction": extraction,
        })
    return obs


def _valid_number(v):
    """A03: finite, non-boolean, non-negative numeric validation."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return False
    if v != v or v in (float("inf"), float("-inf")):
        return False
    return v >= 0


def resolve_input(field: str, rec: dict, pack: dict) -> dict:
    """Task 5: engine input contract Ã¢â‚¬â€ accepted observation | approved pack rule |
    explicit user assumption | DATA_GAP. Unapproved defaults never enter."""
    if field.startswith("offers."):
        SUPPORTED = ("offers.0.purchase_price_excl_vat_eur", "offers.0.list_price_minor")
        if field not in SUPPORTED:
            return {"field": field, "value": None, "source_class": "UNSUPPORTED_FIELD",
                    "locator": f"catalog/variants/{rec['variant_id']}.json#{field}",
                    "note": "offer field not in the supported allowlist (exact-path resolution)"}
        found, v = _dig_any(rec, field)
        if not found or v is None or not _valid_number(v) or v <= 0:
            return {"field": field, "value": v, "source_class": "DATA_GAP",
                    "locator": f"catalog/variants/{rec['variant_id']}.json#{field}",
                    "note": "missing/null/invalid price cannot be accepted (SOV-002)"}
        return {"field": field, "value": v, "source_class": "CONDITIONAL_OBSERVATION",
                "locator": f"catalog/variants/{rec['variant_id']}.json#{field}",
                "note": "SOV-001 independent-acceptance receipt binding pending (queue item 2); never ACCEPTED without it"}
    if field == "registration.first_registration_date":
        return {"field": field, "value": rec.get("registration", {}).get("first_registration_date"),
                "source_class": "USER_ASSUMPTION", "locator": "SCENARIO-labeled trial input (SENTINEL F05)"}
    if field in ("dimensions.max_permissible_mass_kg", "dimensions.own_weight_kg",
                 "performance.electric_motor_continuous_power_w", "emissions.co2_wltp_gpkm",
                 "energy.consumption_wh_km.wltp_combined", "energy.consumption_wh_km.real_world",
                 "identity.powertrain", "identity.vehicle_class"):
        node = rec
        for part in field.split("."):
            node = node.get(part) if isinstance(node, dict) else None
        return {"field": field, "value": node, "source_class": "ACCEPTED_OBSERVATION",
                "locator": f"catalog/variants/{rec['variant_id']}.json#{field}"}
    if field == "engine.motor_tax":
        return {"field": field, "value": None, "source_class": "COUNTRY_PACK_RULE",
                "locator": "country-packs/AT/taxes.yaml#bev_m1 (status: draft 1.2.0)",
                "note": "rule structure consumed; VERIFIED gate open"}
    if field in ("energy.tariff_eur_kwh", "costs.maintenance_eur_year", "costs.insurance_eur_year",
                 "costs.tyres_eur_year", "costs.inspection_eur_year"):
        return {"field": field, "value": None, "source_class": "DATA_GAP",
                "locator": f"country-packs/AT/defaults.yaml#{field}",
                "note": "pack line is UNSOURCED_DEFAULT Ã¢â‚¬â€ unapproved default must not enter calculations"}
    return {"field": field, "value": None, "source_class": "DATA_GAP", "locator": None}


class DataGapError(Exception):
    pass


def calculate_with_contract(rec: dict, pack: dict, user_assumptions: dict) -> dict:
    """Every input resolved; DATA_GAP blocks unless an explicit user assumption exists."""
    resolved = {}
    for f in ("identity.powertrain", "identity.vehicle_class", "registration.first_registration_date",
              "dimensions.max_permissible_mass_kg", "dimensions.own_weight_kg",
              "performance.electric_motor_continuous_power_w", "emissions.co2_wltp_gpkm",
              "energy.consumption_wh_km.wltp_combined", "energy.consumption_wh_km.real_world",
              "offers.0.purchase_price_excl_vat_eur", "energy.tariff_eur_kwh",
              "costs.maintenance_eur_year", "costs.insurance_eur_year", "costs.tyres_eur_year",
              "costs.inspection_eur_year", "engine.motor_tax"):
        r = resolve_input(f, rec, pack)
        if r["source_class"] == "DATA_GAP" and f in user_assumptions:
            r = {**r, "source_class": "USER_ASSUMPTION", "value": user_assumptions[f],
                 "note": (r.get("note") or "") + " | explicit user assumption supplied"}
        resolved[f] = r
        if r["source_class"] == "DATA_GAP":
            raise DataGapError(f"{f}: DATA_GAP ({r.get('note')})")
    return resolved


def main() -> int:
    from tco_adapter import adapt_record
    import tco_adapter as ta
    report = {"operation": "SOVEREIGN II executable database reconciliation", "corpora": {}, "observations": [], "classification": {}, "utilization": {}, "resolver_demo": {}}
    atlas_files = [f for f in sorted(glob.glob(str(ROOT / "data/research/motor_atlas_mistral_b0*.json")))
                   if not any(x in f for x in ("mapping", "review_corrections", "collision"))]
    recs = [r for f in atlas_files for r in json.loads(Path(f).read_text(encoding="utf-8")) if isinstance(r, dict)]
    seen, dupes = set(), 0
    for r in recs:
        i = r.get("identity") or {}
        key = (i.get("make"), i.get("model"), i.get("market"))
        if key in seen:
            dupes += 1
        seen.add(key)
    report["corpora"]["MOTOR_ATLAS"] = {
        "location": "data/research/motor_atlas_mistral_b001..b015 (+mappings/corrections)",
        "records": len(recs), "unique_configurations": len(seen), "duplicate_observations_reconciled": dupes,
        "sha256_index": {Path(f).name: sha(Path(f))[:16] for f in atlas_files}}
    ledger_files = sorted(glob.glob(str(ROOT / "data/research/first100/first100_family_ledger_*.json")))
    ledger = json.loads(Path(ledger_files[-1]).read_text(encoding="utf-8")) if ledger_files else {}
    counts = ledger.get("counts", {}) if isinstance(ledger, dict) else {}
    fams = ledger.get("families", []) if isinstance(ledger, dict) else []
    researched = [f for f in fams if isinstance(f, dict) and f.get("researched")] if fams else []
    report["corpora"]["FIRST100"] = {
        "location": Path(ledger_files[-1]).name if ledger_files else None,
        "entries": len(fams), "researched_families": counts.get("families_researched", len(researched)),
        "unattempted_families": counts.get("families_unattempted", max(0, len(fams) - len(researched))),
        "distinct_observed": counts.get("distinct_families_observed"), "verified": counts.get("families_verified", 0)}
    intake = json.loads((ROOT / "data/research/intake/NEXUS_INTAKE_REGISTER_20261205.json").read_text(encoding="utf-8"))
    items = intake if isinstance(intake, list) else intake.get("items", intake.get("register", []))
    cls_counts = {}
    for it in (items if isinstance(items, list) else []):
        c = str(it.get("classification") or it.get("disposition") or "UNCLASSIFIED")
        cls_counts[c] = cls_counts.get(c, 0) + 1
    report["corpora"]["NEXUS"] = {"location": "data/research/intake/NEXUS_INTAKE_REGISTER_20261205.json (+ fg-agent/nexus payload store)",
                                  "intake_entries": len(items) if isinstance(items, list) else None,
                                  "classification_counts": cls_counts}
    gl = subprocess.run(["git", "ls-tree", "-r", "--name-only", "origin/research/grand-ledger-274"], cwd=ROOT, capture_output=True, text=True)
    gl_files = gl.stdout.splitlines()
    report["corpora"]["GRAND_LEDGER"] = {
        "location": "branch research/grand-ledger-274 (scripts/grand_ledger.py; catalog/candidates/owner-approved-approximate-2026-11-22/)",
        "candidate_files": len([f for f in gl_files if "/candidates/" in f]),
        "grand_ledger_script": any(f.endswith("scripts/grand_ledger.py") for f in gl_files),
        "note": "owner-approved-approximate price tier (documented protocol)"}
    report["corpora"]["FOUNDRY"] = {
        "location": "/home/architekt/wt-gemini-foundry-math-lab (VM worktree)",
        "exists": Path("/home/architekt/wt-gemini-foundry-math-lab").exists(),
        "note": "historical receipts/dispositions lane"}
    fin = sorted(glob.glob(str(ROOT / "docs/evidence/at-tax-pack/retained-2026-12-05/*")))
    regw = json.loads((ROOT / "docs/research/registration-weights-v1.json").read_text(encoding="utf-8"))
    report["corpora"]["FINANCIAL_RESEARCH"] = {
        "location": "docs/evidence/at-tax-pack/retained-2026-12-05 + docs/research/{at-tax-pack,registration-weights-v1.json,pilot-*price*}",
        "retained_tax_files": len(fin),
        "registration_weight_entries": len(regw) if isinstance(regw, list) else len(regw.get("entries", regw)),
        "gap_register": "docs/operations/AT_TAX_PACK_GAP_REGISTER_2026-12-05.json (G-01..G-25)"}
    variants = sorted(glob.glob(str(ROOT / "catalog/variants/*.json")))
    cls, field_counts = {}, {}
    FIELD_UNIVERSE = {row[0] for row in ta.FIELD_MAP}
    for v in variants:
        rec = json.loads(Path(v).read_text(encoding="utf-8"))
        a = adapt_record(rec)
        c = classify(rec, a)
        cls[c] = cls.get(c, 0) + 1
        if a["accepted"]:
            ev_rel = (rec.get("extensions", {}).get("roadworthy", {}) or {}).get("evidence_artifact")
            ev = json.loads((ROOT / ev_rel).read_text(encoding="utf-8")) if ev_rel else {}
            report["observations"].extend(extract_record_observations(rec["variant_id"], rec, ev, {}))
            field_counts[rec["variant_id"]] = {"utilized": len([f for f in a["mapped_fields"] if f in FIELD_UNIVERSE])}
    report["classification"] = cls
    report["utilization"] = {"field_map_universe": len(FIELD_UNIVERSE), "per_variant": field_counts,
                             "total_utilized": sum(v["utilized"] for v in field_counts.values()),
                             "note": "computed from tco_adapter.FIELD_MAP x adapt_record(mapped_fields) Ã¢â‚¬â€ not hardcoded"}
    demo = next((v for v in variants if json.loads(Path(v).read_text(encoding="utf-8")).get("variant_id") == "renault.5.etech.52kwh-150"), None)
    if demo:
        rec = json.loads(Path(demo).read_text(encoding="utf-8"))
        try:
            report["resolver_demo"]["renault.5"] = calculate_with_contract(rec, {}, {})
            report["resolver_demo"]["outcome"] = "CALCULATION_PROCEEDED"
        except DataGapError as e:
            report["resolver_demo"]["renault.5"] = {"blocked_by": str(e)}
            report["resolver_demo"]["outcome"] = "BLOCKED_ON_DATA_GAP (unapproved defaults refused)"
            wa = calculate_with_contract(rec, {}, {"energy.tariff_eur_kwh": 0.35, "costs.maintenance_eur_year": 150.0,
                                                   "costs.insurance_eur_year": 900.0, "costs.tyres_eur_year": 400.0,
                                                   "costs.inspection_eur_year": 94.0})
            report["resolver_demo"]["with_explicit_user_assumptions"] = {
                "fields_resolved": len(wa), "outcome": "CALCULATION_PROCEEDS_ONLY_WITH_EXPLICIT_ASSUMPTIONS"}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "db-reconciliation-20261207.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
    print("SOVEREIGN II:", len(report["corpora"]), "corpora;", len(report["observations"]), "field observations;",
          json.dumps(report["classification"]), ";", report["utilization"]["total_utilized"], "engine fields utilized;",
          report["resolver_demo"].get("outcome"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
