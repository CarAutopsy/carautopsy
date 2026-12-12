"""Build b004b-source-recovery.json (B004-B batch 1) + commit-ready packet note."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CAPB = ROOT / "data/research/captures/red-dragon-b004-b"
PACKET = ROOT / "data/research/red-dragon/cline/xpeng-europe-b004"

log = json.loads((CAPB / "recovery-log.json").read_text(encoding="utf-8"))

RELABEL = {
    "g6-de-2024-08": "g6-fr-2024-08",
    "g9-de-2024-11": "g9-fr-2024-11",
}

identification = {
    "g6-de-2025-05": {"model": "G6", "market": "DE", "language": "de", "doc_type": "Preisliste und technische Daten",
                      "pages": 13, "edition_status": "pre-facelift-era candidate (CDN 2025-05-21); facelift status to confirm from content",
                      "mission_target": "pre-facelift G6"},
    "g6-fr-2024-08": {"model": "G6", "market": "FR", "language": "fr", "doc_type": "Tarifs, Equipements & Specifications Techniques",
                      "pages": 3, "edition_status": "pre-facelift era (CDN 2024-08-21); variants AUTONOMIE STANDARD / ... visible",
                      "mission_target": "pre-facelift G6"},
    "g9-fr-2024-11": {"model": "G9", "market": "FR", "language": "fr", "doc_type": "Tarifs, Equipements & Specifications Techniques",
                      "pages": 8, "edition_status": "historical G9 (CDN 2024-11-08)",
                      "mission_target": "historical G9 configurations"},
    "g9-no-2026-02-specsheet": {"model": "G9", "market": "NO", "language": "no", "doc_type": "specsheet/prisliste",
                                "pages": 2, "edition_status": "G9L-era Norway (CDN 2026-02-12); RWD Std 609900 NOK / AWD Perf 719900 NOK visible",
                                "mission_target": "G9L European availability"},
    "g9-no-2025-10": {"model": "G9", "market": "NO", "language": "no", "doc_type": "brochure/prisliste",
                      "pages": 2, "edition_status": "CDN 2025-10-07; ELEKTRISK FLAGSKIP; RWD Std 499900 / RWD Long 579900 / AWD Perf 629900 NOK",
                      "mission_target": "historical G9 configurations + G9L availability timeline"},
}

CANDIDATE_URLS_NEXT_BATCH = [
    {"id": "g9-de-2024-08", "url": "https://s-cdn.xpeng.com/commoncms/prod/2024-08-21/830020f6a5b7410dbfa090d77c86a956.pdf", "hint": "G9 (Aug 2024)"},
    {"id": "g6-se-2024-10", "url": "https://s-cdn.xpeng.com/commoncms/prod/2024-10-01/44a090e337174494a4a3901cf1617f10.pdf", "hint": "G6 SE prislista"},
    {"id": "g9-se-2024-10", "url": "https://s-cdn.xpeng.com/commoncms/prod/2024-10-01/5c5285e7a30d4b6190afdd390022e4ec.pdf", "hint": "G9 SE prislista"},
    {"id": "p7-se-2024-11", "url": "https://s-cdn.xpeng.com/commoncms/prod/2024-11-06/8b7525cd55f94c7ab5094c908cecd6e5.pdf", "hint": "P7 SE prislista (P7 legacy)"},
    {"id": "g6-no-2025-04", "url": "https://s-cdn.xpeng.com/commoncms/prod/2025-04-07/f7f5c25806254ec78e4b73ba41a1d3ab.pdf", "hint": "G6 NO leasing/private leasing"},
    {"id": "g9-no-2024-07", "url": "https://s-cdn.xpeng.com/commoncms/prod/2024-07-05/6a1fc8b91ff0443286d21b52f806ee39.pdf", "hint": "G9 NO privatleasing"},
]

GAPS = [
    {"target": "G3 / G3i official European documents",
     "status": "NOT RECOVERED in batch 1",
     "reason": ("no official s-cdn.xpeng.com price list or specsheet for G3/G3i surfaced in the "
                "official-domain-restricted search; G3/G3i sales ended in Europe before the current "
                "site generation; next-batch approach: Internet Archive snapshots of xpeng.no/xpeng.se/"
                "xpeng.nl G3 pages (2021-2023) and the XPENG newsroom archive"),
     "gap_id": "B004B-G01"},
    {"target": "G9L European availability beyond NO",
     "status": "PARTIAL in batch 1",
     "reason": ("B003 already evidenced G9L newsroom DE/AT; batch 1 adds NO pricing evidence "
                "(g9-no-2026-02-specsheet, g9-no-2025-10); NL configurator (store.xpeng.com/nl New_G9) "
                "and other markets remain for the next batch"),
     "gap_id": "B004B-G02"},
]

doc = {
    "schema_version": "dragon-xpeng-b004b-source-recovery-1",
    "packet": "DRAGON-XPENG-EUROPE-B004-B",
    "batch": 1,
    "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "mission": "recover publicly accessible official documents: pre-facelift G6, original G3/G3i, historical G9, G9L EU availability",
    "discovery_method": "web search restricted to official XPENG domains (s-cdn.xpeng.com CDN document paths); owner-authorized retrieval; no paywalled or unofficial sources",
    "recovered": [
        {**r, **({"id": RELABEL[r["id"]]} if r["id"] in RELABEL else {}),
         "identification": identification[RELABEL.get(r["id"], r["id"])],
         "local_file": f"data/research/captures/red-dragon-b004-b/{r['id']}.pdf"}
        for r in log["results"] if r.get("sha256")
    ],
    "candidates_next_batch": CANDIDATE_URLS_NEXT_BATCH,
    "gaps": GAPS,
    "note": ("documents are hash-pinned and stored locally (uncommitted binaries, per lane convention); "
             "full variant-column extraction of the recovered documents is the next B004-B batch"),
}

dest = PACKET / "b004b-source-recovery.json"
dest.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
json.loads(dest.read_text(encoding="utf-8"))
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
print("written + validated:", dest)

