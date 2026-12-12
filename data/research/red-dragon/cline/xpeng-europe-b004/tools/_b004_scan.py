"""B004-A: warranty / tyres / service keyword scan across the five P7+ family editions.

Records every keyword hit with page + line so the 'where explicitly documented' scan is
auditable; documents without hits produce explicit field-level gaps.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pdfplumber

ROOT = Path(__file__).resolve().parent
CAP = ROOT / "data/research/captures/red-dragon-b004"
PACKET = ROOT / "data/research/red-dragon/cline/xpeng-europe-b004"

PDF_IDS = ["p7plus-de-2026-02", "p7plus-de-2026-11", "p7plus-at-2026-07",
           "p7plus-at-2026-11", "p7plus-nl-2026-02"]

KEYWORDS = ["garantie", "garanti", "gewähr", "gewaehr", "warranty", "wartung", "service",
            "inspektion", "reifen", "bereifung", "felge", "radgr", "tyre", "tire",
            "mobilität", "mobilitaet", "assistance", "verschleiß", "verschleiss",
            "onderhoud", "garantievoorwaarden", "banden"]


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    out = {"schema_version": "dragon-xpeng-b004a-keyword-scan-1",
           "packet": "DRAGON-XPENG-EUROPE-B004-A",
           "scope": "P7+ model family (5 editions)",
           "keywords": KEYWORDS,
           "documents": []}
    for pdf_id in PDF_IDS:
        doc_hits = []
        with pdfplumber.open(CAP / f"{pdf_id}.pdf") as pdf:
            for pno, page in enumerate(pdf.pages, 1):
                text = page.extract_text() or ""
                lines = text.splitlines()
                for ln_i, line in enumerate(lines, 1):
                    low = line.lower()
                    for kw in KEYWORDS:
                        if kw in low:
                            doc_hits.append({
                                "page": pno, "line": ln_i, "keyword": kw,
                                "line_text": line.strip()[:220],
                            })
        out["documents"].append({"id": pdf_id, "hits": doc_hits,
                                 "hit_count": len(doc_hits)})
        print(f"{pdf_id}: {len(doc_hits)} hits")
        for h in doc_hits:
            print(f"   p.{h['page']}:{h['line']} [{h['keyword']}] {h['line_text'][:120]}")
    dest = PACKET / "b004a-warranty-tyres-service-scan.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("written", dest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
