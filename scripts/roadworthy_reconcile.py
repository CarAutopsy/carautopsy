#!/usr/bin/env python3
"""ROADWORTHY III reconciliation manifest generator.

For every calculation-ready variant: evidence hash, record hash, adapter
verdict, scenario output hash, PRESSROOM output hash, audit verdict and
publication restriction. Machine-readable; committed as the reconciliation
of record for the OpenCode integration (engine on :8001).
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

VARIANTS = [
    "renault.5.etech.52kwh-150",
    "renault.scenic.etech.220-long-range-iconic",
    "kia.ev3.standard-range-air",
    "tesla.model-y.hinterradantrieb.rwd",
    "volkswagen.id3.neo.79-style",
    "renault.megane.etech.220-long-range-techno",
    "renault.r4.etech.150-techno",
    "citroen.c3.etank.113-standard-you",
    "fiat.grande-panda.electro.la-prima",
    "peugeot.208.etank.156-gt-exclusive",
    "jeep.avenger.elettrica.longitude",
    "alfa-romeo.junior.elettrica",
    "audi.q4-etron.40-advanced",
    "bmw.ix1.xdrive30",
    "peugeot.2008.etank.156-style",
]

AUDIT_VERDICTS = {
    "renault.5.etech.52kwh-150": "CONFIRMED (ROADWORTHY II audit; drive re-verified at6481 Frontantrieb)",
    "renault.scenic.etech.220-long-range-iconic": "CONFIRMED (ROADWORTHY II batch-2; drive re-verified at6440 Kraftuebertragung Vorderrad)",
    "kia.ev3.standard-range-air": "CONFIRMED (ROADWORTHY II batch-2; drive re-verified at6480 Frontantrieb)",
    "tesla.model-y.hinterradantrieb.rwd": "CONFIRMED with CORRECTED drive (checkpoint F-fix: silent-fwd default replaced by AT6613 Hinterrad evidence)",
    "volkswagen.id3.neo.79-style": "CONFIRMED with CORRECTED drive (checkpoint F-fix: silent-fwd default replaced by at6679 Hinterrad evidence)",
    "renault.megane.etech.220-long-range-techno": "CONFIRMED (Qwen batch-B audit5; drive re-verified at6222 Frontantrieb)",
    "renault.r4.etech.150-techno": "CONFIRMED (Qwen batch-B audit5; drive re-verified at6541 Frontantrieb)",
    "citroen.c3.etank.113-standard-you": "CONFIRMED (Qwen batch-B audit5; drive re-verified AT6525 Frontantrieb)",
    "fiat.grande-panda.electro.la-prima": "CONFIRMED after CORRECTED price (Qwen audit5 flagged VAT-pair break; PDF-verified netto 23.666,67; drive re-verified at6526)",
    "peugeot.208.etank.156-gt-exclusive": "CONFIRMED after CORRECTED WLTP (Qwen audit5 flagged implausible ratio; header-verified 14,5; drive re-verified at6392)",
    "jeep.avenger.elettrica.longitude": "PENDING (Qwen batch-C audit6 in flight)",
    "alfa-romeo.junior.elettrica": "PENDING (Qwen batch-C audit6 in flight)",
    "audi.q4-etron.40-advanced": "PENDING (Qwen batch-C audit6 in flight; drive CORRECTED to rwd per checkpoint F02)",
    "bmw.ix1.xdrive30": "PENDING (Qwen batch-C audit6 in flight; drive CORRECTED to awd per checkpoint F01)",
    "peugeot.2008.etank.156-style": "PENDING (Qwen batch-C audit6 in flight)",
}


def sha(p: Path):
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None


def main() -> int:
    from tco_adapter import adapt_record
    engine_commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    restriction = ("NOT_FOR_PUBLICATION; CONDITIONAL_SCENARIO only; blocked on KDV 1967 Par. 1k "
                   "equivalence, AT pack VERIFIED gate (G-01..G-25, #280 unmerged), independent "
                   "acceptance, DATA-RIGHTS clearance")
    entries = []
    for vid in VARIANTS:
        rec_path = ROOT / "catalog" / "variants" / f"{vid}.json"
        rec = json.loads(rec_path.read_text(encoding="utf-8"))
        adapted = adapt_record(rec)
        ev_rel = (rec.get("extensions", {}).get("roadworthy", {}) or {}).get("evidence_artifact")
        ev_path = ROOT / ev_rel if ev_rel else None
        sc_path = ROOT / "docs" / "roadworthy" / "engine_runs" / f"scenario_{vid}.json"
        pr_path = ROOT / "docs" / "roadworthy" / "engine_runs" / f"report_{vid}.json"
        entries.append({
            "variant_id": vid,
            "identity": {
                "make": rec["identity"]["make"], "model": rec["identity"]["model"],
                "variant": rec["identity"]["variant_name"], "trim": rec["identity"]["trim"],
                "body_style": rec["identity"].get("body_style"),
                "drive": rec["performance"].get("drive"),
                "drive_source": (rec.get("field_provenance", {}).get("performance.drive", {}) or {}).get("limitation"),
            },
            "evidence_artifact": {"file": ev_rel, "sha256": sha(ev_path) if ev_path else None},
            "catalogue_record": {"file": f"catalog/variants/{vid}.json", "sha256": sha(rec_path)},
            "adapter_verdict": {
                "accepted": adapted["accepted"],
                "approximate_fields": adapted["approximate_fields"],
                "missing_mandatory_inputs": adapted["missing_mandatory_inputs"],
            },
            "scenario_output": {"file": f"docs/roadworthy/engine_runs/scenario_{vid}.json", "sha256": sha(sc_path)},
            "pressroom_output": {"file": f"docs/roadworthy/engine_runs/report_{vid}.json", "sha256": sha(pr_path)},
            "audit_verdict": AUDIT_VERDICTS.get(vid, "PENDING"),
            "publication_restriction": restriction,
        })
    manifest = {
        "schema_version": 1,
        "generated_utc": "2026-12-07T00:00:00Z",
        "operation": "OPERATION ROADWORTHY III checkpoint reconciliation",
        "engine": {"service": "apps/api/engine_service.py", "bridge_port": 8001, "legacy_website_port": 8000,
                   "engine_commit": engine_commit,
                   "coordination": "OpenCode MUST consume the 15-vehicle engine instance on :8001 (bridge) and verify its catalogue revision; :8000 is restarted from the same head for the legacy website path"},
        "accepted_count": len(entries),
        "variants": entries,
    }
    out = ROOT / "docs" / "roadworthy" / "reconciliation-manifest-20261206.json"
    out.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("wrote", out, "variants:", len(entries))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
