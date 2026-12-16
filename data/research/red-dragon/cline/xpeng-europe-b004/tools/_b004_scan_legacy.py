"""B004-A batch 4: warranty/tyre/service scan for the remaining corpus (L03 + P7 legacy)."""
from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

import pdfplumber

logging.getLogger("pdfminer").setLevel(logging.ERROR)

ROOT = Path(__file__).resolve().parent
CAP = ROOT / "data/research/captures/red-dragon-b004"
PACKET = ROOT / "data/research/red-dragon/cline/xpeng-europe-b004"

PDF_IDS = ["l03-de-2026-10", "p7-no-2024-01", "p7-se-2023-05"]
KEYWORDS = ["garantie", "garanti", "gewähr", "warranty", "wartung", "service", "inspektion",
            "reifen", "bereifung", "felge", "hjul", "däck", "tyre", "tire",
            "mobilität", "assistance", "verschleiß", "vedlikehold",
            "garantiordning", "nyckel"]


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    scan_path = PACKET / "b004a-warranty-tyres-service-scan.json"
    scan = json.loads(scan_path.read_text(encoding="utf-8"))
    scan["scope"] = "P7+ family (5 editions) + L03 + P7 legacy (NO 2024 / SE 2023)"
    scan["keywords"] = KEYWORDS
    for pdf_id in PDF_IDS:
        hits = []
        with pdfplumber.open(CAP / f"{pdf_id}.pdf") as pdf:
            for pno, page in enumerate(pdf.pages, 1):
                text = page.extract_text() or ""
                for ln_i, line in enumerate(text.splitlines(), 1):
                    low = line.lower()
                    for kw in KEYWORDS:
                        if kw in low:
                            hits.append({"page": pno, "line": ln_i, "keyword": kw,
                                         "line_text": line.strip()[:220]})
        scan["documents"].append({"id": pdf_id, "hits": hits, "hit_count": len(hits)})
        print(f"{pdf_id}: {len(hits)} hits")
        for h in hits:
            print(f"   p.{h['page']}:{h['line']} [{h['keyword']}] {h['line_text'][:120]}")
    scan["updated_at_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    scan_path.write_text(json.dumps(scan, ensure_ascii=False, indent=1), encoding="utf-8")
    print("updated", scan_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())

