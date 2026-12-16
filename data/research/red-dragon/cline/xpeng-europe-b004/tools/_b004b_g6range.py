import sys
from pathlib import Path

import pdfplumber

CAP = Path(r"C:\Users\Architekt\Documents\GitHub\Projects\_worktrees\carautopsy\dragon-xpeng-b004\data\research\captures\red-dragon-b004")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
with pdfplumber.open(CAP / "g6-de-2026-10.pdf") as pdf:
    page = pdf.pages[2]
    words = page.extract_words()
    rows = {}
    for w in words:
        rows.setdefault(round(w["top"], 1), []).append(w)
    for top, group in sorted(rows.items()):
        if 240 <= top <= 320:
            detail = "  ".join(f"{w['text']}@{w['x0']:.0f}-{w['x1']:.0f}" for w in sorted(group, key=lambda x: x["x0"]))
            print(f"top={top:6.1f}: {detail[:220]}")

