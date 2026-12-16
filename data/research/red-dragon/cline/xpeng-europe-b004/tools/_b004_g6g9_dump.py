import sys
from pathlib import Path

import pdfplumber

CAP = Path(r"C:\Users\Architekt\Documents\GitHub\Projects\_worktrees\carautopsy\dragon-xpeng-b004\data\research\captures\red-dragon-b004")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
KEYS = ("zelltyp", "zelltyp", "nennleistung", "dc-schnelllade", "dc-ladezeit", "ac-ladezeit",
        "ac-ladeleistung", "drehmoment", "batteriekapazität", "beschleunigung", "reichweite")
TARGETS = {"g6-de-2026-10": None, "g9-de-2026-10": None, "g9-de-2025-10": None}
for pdf_id in TARGETS:
    print("=====", pdf_id)
    with pdfplumber.open(CAP / f"{pdf_id}.pdf") as pdf:
        # locate the spec-table page
        spec_page = None
        for pno, page in enumerate(pdf.pages, 1):
            t = (page.extract_text() or "").lower()
            if "zelltyp" in t or ("dc-schnelllade" in t and "batteriekapazität" in t):
                spec_page = pno
                break
        print("spec page:", spec_page, "of", len(pdf.pages))
        page = pdf.pages[spec_page - 1]
        words = page.extract_words()
        rows = {}
        for w in words:
            rows.setdefault(round(w["top"], 1), []).append(w)
        for top, group in sorted(rows.items()):
            line = " ".join(w["text"] for w in sorted(group, key=lambda x: x["x0"]))
            low = line.lower()
            if any(k in low for k in KEYS) or top < 40:
                detail = "  ".join(f"{w['text']}@{w['x0']:.0f}" for w in sorted(group, key=lambda x: x["x0"]))
                print(f"  top={top:7.1f}: {detail[:200]}")
