import sys
from pathlib import Path

import pdfplumber

CAP = Path(r"C:\Users\Architekt\Documents\GitHub\Projects\_worktrees\carautopsy\dragon-xpeng-b004\data\research\captures\red-dragon-b004")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

TARGETS = {"x9-de-2026-11": 3, "x9-at-2026-05": 1}
for pdf_id, pno in TARGETS.items():
    print("=====", pdf_id, "p.", pno)
    with pdfplumber.open(CAP / f"{pdf_id}.pdf") as pdf:
        page = pdf.pages[pno - 1]
        words = page.extract_words()
        rows = {}
        for w in words:
            rows.setdefault(round(w["top"], 1), []).append(w)
        for top, group in sorted(rows.items()):
            detail = "  ".join(f"{w['text']}@{w['x0']:.0f}" for w in sorted(group, key=lambda x: x["x0"]))
            print(f"  top={top:7.1f}: {detail[:190]}")

