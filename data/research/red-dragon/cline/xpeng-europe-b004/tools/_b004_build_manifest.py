"""Build b004a-source-manifest.json + gaps.json for B004-A batch 1."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CAP = ROOT / "data/research/captures/red-dragon-b004"
PACKET = ROOT / "data/research/red-dragon/cline/xpeng-europe-b004"


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    log = json.loads((CAP / "retrieval-log.json").read_text(encoding="utf-8"))
    verified = sum(1 for r in log["results"] if r["match"])
    manifest = {
        "schema_version": "dragon-xpeng-b004a-source-manifest-1",
        "packet": "DRAGON-XPENG-EUROPE-B004-A",
        "generated_at_utc": utc_now(),
        "basis": ("B002 sources.json pinned 13 sha256-verified XPENG PDFs; the binaries were never "
                  "committed, so B004-A restores the corpus byte-exactly from the pinned official "
                  "s-cdn.xpeng.com URLs and verifies every sha256 before extraction"),
        "retrieval_method": "urllib GET, research User-Agent; UTC timestamp recorded per file",
        "verification": {"expected": 13, "verified": verified, "all_match": verified == 13},
        "sources": [
            {"id": r["id"], "url": r["url"], "sha256_expected": r["expected_sha256"],
             "sha256_observed": r["sha256"], "bytes": r["bytes"],
             "retrieved_at_utc": r["retrieved_at_utc"], "match": r["match"]}
            for r in log["results"]
        ],
        "storage_note": ("PDF binaries kept local under data/research/captures/red-dragon-b004/ "
                         "(uncommitted, same convention as B002/B003); sha256 pins make them reproducible"),
    }
    (PACKET / "b004a-source-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")

    gaps = {
        "schema_version": "dragon-xpeng-b004a-gaps-1",
        "packet": "DRAGON-XPENG-EUROPE-B004-A",
        "gaps": [
            {"id": "B004A-G01", "area": "warranty", "model_family": "P7+ (all 5 editions)",
             "missing": ["vehicle warranty terms", "battery warranty terms"],
             "reason": ("no Garantie/Wartung/Service/Gewaehr rows or footnotes exist anywhere in the "
                        "five P7+ brochure editions (b004a-warranty-tyres-service-scan.json); the B003 "
                        "DE warranty source remains the only evidenced XPENG DE warranty data")},
            {"id": "B004A-G02", "area": "service_intervals", "model_family": "P7+ (all 5 editions)",
             "missing": ["service interval schedule", "service cost data"],
             "reason": "not documented in any P7+ brochure edition (keyword scan)"},
            {"id": "B004A-G03", "area": "tyres", "model_family": "P7+ (all 5 editions)",
             "missing": ["tyre size designation", "tyre pressure values"],
             "reason": ("brochures print only wheel diameter per variant (Radgroesse 19/20/20 in "
                        "Feb-DE; 19in + merged 20in Long+Perf in 2026-11) and TPMS availability")},
            {"id": "B004A-G04", "area": "provenance", "model_family": "p7plus-de-2026-02",
             "missing": ["issuer street address verification"],
             "reason": ("p.13 imprint is printed mirrored; reversal reconstruction reads 'XPeng Motors "
                        "(Germany) GmbH, Weimarer Strasse 32, 80807 Muenchen' - recorded UNVERIFIED")},
            {"id": "B004A-G05", "area": "range_x_consumption_arithmetic", "model_family": "P7+",
             "missing": ["documented measurement basis for WLTP consumption"],
             "reason": ("standing B003 interpretation (wall-to-wall hypothesis ~1.17-1.27x) unchanged; "
                        "Feb-DE prints the same values as Nov (15,2/16,4/17,4 kWh/100km with "
                        "455/530/500 km)")},
        ],
    }
    (PACKET / "gaps.json").write_text(json.dumps(gaps, ensure_ascii=False, indent=1), encoding="utf-8")
    print("written manifest + gaps; verified", verified, "of 13")


if __name__ == "__main__":
    main()
