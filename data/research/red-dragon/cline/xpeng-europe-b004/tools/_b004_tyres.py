import logging
import sys
from pathlib import Path

import pdfplumber

logging.getLogger("pdfminer").setLevel(logging.ERROR)

CAP = Path(r"C:\Users\Architekt\Documents\GitHub\Projects\_worktrees\carautopsy\dragon-xpeng-b004\data\research\captures\red-dragon-b004")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

print("== l03-de-2026-10 p.4 rows 1-60 (variant header + wheel rows) ==")
with pdfplumber.open(CAP / "l03-de-2026-10.pdf") as pdf:
    page = pdf.pages[3]
    words = page.extract_words()
    rows = {}
    for w in words:
        rows.setdefault(round(w["top"], 1), []).append(w)
    for top, group in sorted(rows.items()):
        detail = "  ".join(f"{w['text']}@{w['x0']:.0f}" for w in sorted(group, key=lambda x: x["x0"]))
        print(f"  top={top:7.1f}: {detail[:210]}")

for pdf_id, pno, needle in (("p7-no-2024-01", 11, "Michelin"), ("p7-se-2023-05", 1, "Michelin")):
    print(f"== {pdf_id} p.{pno} {needle} footnote ==")
    with pdfplumber.open(CAP / f"{pdf_id}.pdf") as pdf:
        text = pdf.pages[pno - 1].extract_text() or ""
        for line in text.splitlines():
            if needle.lower() in line.lower():
                print("  ", line.strip()[:400])

