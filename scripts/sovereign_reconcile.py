#!/usr/bin/env python3
"""SOVEREIGN P0 — deterministic database reconciliation pipeline.

Scans EXISTING corpora only (no research, no network): MOTOR ATLAS batches,
FIRST100 ledger, NEXUS intake register, accepted catalogue, country packs,
audit receipts, trials. Emits: utilization matrix (JSON+MD) with per-corpus
location/observations/acceptance/restrictions/engine-utilization, the set of
accepted observations consumable without additional research, unused accepted
data, and a DATA_GAP register for research personnel. No values are invented;
no manual parameter database is created.
"""
from __future__ import annotations
import glob, hashlib, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "sovereign"


def main() -> int:
    corpora = {}
    atlas_files = sorted(glob.glob(str(ROOT / "data/research/motor_atlas_mistral_b0*.json")))
    atlas = [json.loads(Path(f).read_text(encoding="utf-8")) for f in atlas_files
             if "mapping" not in f and "review_corrections" not in f and "collision" not in f]
    recs = [r for batch in atlas for r in (batch if isinstance(batch, list) else batch.get("records", []))]
    at_bev = [r for r in recs if (r.get("identity") or {}).get("market") == "AT"
              and "elektr" in (str((r.get("identity") or {}).get("powertrain", "")) + str((r.get("powertrain") or {}).get("fuel", ""))).lower()]
    priced_at_bev = [r for r in at_bev if (r.get("pricing") or {}).get("value_eur")]
    corpora["MOTOR_ATLAS"] = {
        "location": "data/research/motor_atlas_mistral_b001..b015_20261203/04.json (+A11 mappings, review corrections)",
        "observations": len(recs), "at_bev": len(at_bev), "at_bev_priced": len(priced_at_bev),
        "acceptance": "UNVERIFIED by design; A11 shape-check only; RESEARCH_ONLY rights",
        "restrictions": "OEM price lists forbid catalog activation; approximates are ANALYTICAL_CANDIDATE_UNVERIFIED, statutory_use_permitted=false",
        "engine_utilization": "adapter gate via tco_adapter; the 15 accepted records draw identity/price/mass/WLTP/continuous from b003/b004/b005/b007/b013/b014 rows",
    }
    ledger_files = sorted(glob.glob(str(ROOT / "data/research/first100/first100_family_ledger_*.json")))
    ledger = json.loads(Path(ledger_files[-1]).read_text(encoding="utf-8")) if ledger_files else {}
    families = ledger.get("families") if isinstance(ledger, dict) else ledger
    corpora["FIRST100"] = {
        "location": f"data/research/first100/{Path(ledger_files[-1]).name}" if ledger_files else "MISSING",
        "observations": len(families) if isinstance(families, list) else (ledger.get("counts", {}) or {}).get("researched", 0),
        "acceptance": "fail-closed: 0 verified, 0 TCO-ready per ledger v3",
        "restrictions": "RESEARCH_ONLY; retraction #153 peak-vs-continuous discipline applies",
        "engine_utilization": "none direct; family-level only (no per-config fields)",
    }
    intake_files = sorted(glob.glob(str(ROOT / "data/research/intake/NEXUS_*.json")))
    corpora["NEXUS_TRANSFERS"] = {
        "location": "data/research/intake/NEXUS_INTAKE_REGISTER_20261205.json (+closeout); payload bytes in fg-agent/nexus (datasets/, processed/)",
        "observations": len(intake_files),
        "acceptance": "digest-transferred; payload bytes not committed in the engine repo",
        "restrictions": "authorized transfers only; digest provenance",
        "engine_utilization": "none direct",
    }
    variants = sorted(glob.glob(str(ROOT / "catalog/variants/*.json")))
    sys.path.insert(0, str(ROOT / "scripts"))
    from tco_adapter import adapt_record
    accepted = [rec["variant_id"] for v in variants
                if adapt_record((rec := json.loads(Path(v).read_text(encoding="utf-8"))))["accepted"]]
    corpora["ACCEPTED_CATALOGUE"] = {
        "location": "catalog/variants/*.json",
        "observations": len(variants), "accepted": len(accepted),
        "acceptance": "CONDITIONAL_SCENARIO (SENTINEL HOLD: publication blocked)",
        "restrictions": "NOT_FOR_PUBLICATION; KDV 1k guard; AT pack VERIFIED gate G-01..G-25; DATA-RIGHTS clearance",
        "engine_utilization": "bridge :8001 /coverage=15; scenario/finance/report consumed by trials + PRESSROOM",
    }
    packs = sorted(glob.glob(str(ROOT / "country-packs/AT/*.yaml")))
    corpora["COUNTRY_PACK_AT"] = {
        "location": "country-packs/AT/{taxes,defaults,incentives,inspections,sources}.yaml",
        "observations": len(packs),
        "acceptance": "taxes 1.2.0-draft; defaults carry documented UNSOURCED_DEFAULT lines",
        "restrictions": "BEV VERIFIED gate open; tariff/maintenance/insurance/tyres are UNSOURCED_DEFAULT (0.35 EUR/kWh etc.)",
        "engine_utilization": "motor tax + operating-cost defaults consumed by every trial receipt",
    }
    receipts = sorted(glob.glob(str(ROOT / "docs/roadworthy/qwen/*.md"))) + sorted(glob.glob(str(ROOT / "docs/roadworthy/sentinel/*.md")))
    corpora["AUDIT_RECEIPTS"] = {
        "location": "docs/roadworthy/qwen/*.md + docs/roadworthy/sentinel/* (field matrix, 125-entry register)",
        "observations": len(receipts),
        "acceptance": "batch-B 3/5 CONFIRMED + 2 CORRECTED (lifted); batch-C receipts re-derived; SENTINEL first-run artifacts preserved; HOLD stands",
        "restrictions": "advisory; Qwen is reviewer, not authorizer",
        "engine_utilization": "audit-driven fixes applied; matrix pending extractor cleanup",
    }
    trials = sorted(glob.glob(str(ROOT / "docs/trials/ROADWORTHY_*.md")))
    corpora["TRIALS"] = {"location": "docs/trials/ROADWORTHY_*.md", "observations": len(trials),
                         "acceptance": "TRIAL/RESEARCH_UNVERIFIED/NOT_FOR_PUBLICATION", "restrictions": "labels bind",
                         "engine_utilization": "engine receipts per variant"}
    return corpora, accepted


def emit() -> int:
    corpora, accepted = main()
    consumable = {
        "at_tax_formula": "bev_m1 progressive power/weight tiers (taxes.yaml) — consumed by all receipts",
        "at_prices_netto": "documented netto rows for the 15 accepted variants (b003/b004/b005/b007/b013/b014) — consumed",
        "adac_datasheets": "14 sha256-verified captures covering the 15 accepted configurations — consumed",
        "audit_recomputations": "SENTINEL motor-tax/TCO re-derivation machinery — consumed",
        "first100_ledgers": "family-level triage only — NOT consumable per-config without re-fielding (research required)",
        "nexus_payloads": "digests only — NOT consumable as primary evidence",
    }
    unused_accepted = [
        "atlas b003 Tier-1 siblings (R5/R4/Megane/Scenic trims) with documented netto+Dauerleistung — expansion suspended",
        "atlas b013/b014 priced rows beyond the accepted set (Q6, i5, i7, e-tron GT) — priced, continuous-power evidence absent",
        "EEA catalogue records (120) — 0 adapter-accepted; Eigengewicht guard",
        "8 OeAMTC SOURCE_BENCHMARK rows (cent-exact ignition receipt) — pack calibration lane, not vehicle records",
    ]
    gaps = [{"data_gap_id": f"DG-{vid}", "variant_id": vid,
             "gap": "KDV 1967 Par.1k Eigengewicht equivalence (own_weight approximate)",
             "assigned_to": "research personnel (separate)", "status": "OPEN"} for vid in accepted]
    gaps += [
        {"data_gap_id": "DG-scenic-battery", "variant_id": "renault.scenic.etech.220-long-range-iconic",
         "gap": "usable battery capacity unresolved (datasheet gross 87,0/-; record 89,000 usable)",
         "assigned_to": "research personnel", "status": "OPEN"},
        {"data_gap_id": "DG-g01-g25", "variant_id": "*",
         "gap": "AT pack VERIFIED gate G-01..G-25 (#280 unmerged)", "assigned_to": "research personnel", "status": "OPEN"},
        {"data_gap_id": "DG-finance-audit", "variant_id": "*", "gap": "finance-correctness recomputation (loan/lease math) missing from SENTINEL",
         "assigned_to": "audit personnel", "status": "OPEN"},
        {"data_gap_id": "DG-timestamps", "variant_id": "*", "gap": "split retrieved_at vs generated_utc across evidence artifacts",
         "assigned_to": "engineering", "status": "OPEN"},
    ]
    out = {"schema_version": 1, "operation": "SOVEREIGN P0 reconciliation (deterministic scan)",
           "corpora": corpora, "accepted_variant_ids": accepted,
           "consumable_without_additional_research": consumable, "unused_accepted_data": unused_accepted,
           "data_gaps": gaps}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "reconciliation-20261207.json").write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    md = ["# SOVEREIGN P0 — utilization matrix (deterministic scan, no research performed)", ""]
    for name, c in corpora.items():
        md.append(f"## {name}")
        md.extend(f"- {k}: {v}" for k, v in c.items())
        md.append("")
    md.append("## Consumable without additional research")
    md.extend(f"- {k}: {v}" for k, v in consumable.items())
    md.append("\n## Unused accepted data")
    md.extend(f"- {u}" for u in unused_accepted)
    md.append("\n## DATA_GAP requests (assigned to separate research personnel)")
    md.extend(f"- {g['data_gap_id']} [{g['variant_id']}]: {g['gap']}" for g in gaps)
    (OUT / "utilization-matrix-20261207.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("SOVEREIGN reconcile:", len(corpora), "corpora;", len(accepted), "accepted;", len(gaps), "data gaps")
    return 0


if __name__ == "__main__":
    raise SystemExit(emit())

