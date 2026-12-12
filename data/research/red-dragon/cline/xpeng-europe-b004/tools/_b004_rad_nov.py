import sys
from pathlib import Path

import pdfplumber

CAP = Path(r"C:\Users\Architekt\Documents\GitHub\Projects\_worktrees\carautopsy\dragon-xpeng-b004\data\research\captures\red-dragon-b004")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
for pdf_id in ("p7plus-de-2026-11", "p7plus-at-2026-11"):
    with pdfplumber.open(CAP / f"{pdf_id}.pdf") as pdf:
        page = pdf.pages[6]
        words = page.extract_words()
        rows = {}
        for w in words:
            rows.setdefault(round(w["top"], 1), []).append(w)
        for top, group in sorted(rows.items()):
            text = " ".join(w["text"] for w in sorted(group, key=lambda x: x["x0"]))
            if "Radgr" in text or ("20" in text and '"' in text) or "19" in text:
                detail = "  ".join(f"{w['text']}@{w['x0']:.0f}-{w['x1']:.0f}" for w in sorted(group, key=lambda x: x["x0"]))
                print(f"{pdf_id} p7 top={top}: {detail}")
