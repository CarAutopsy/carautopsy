import sys
from pathlib import Path

import pdfplumber

CAP = Path(r"C:\Users\Architekt\Documents\GitHub\Projects\_worktrees\carautopsy\dragon-xpeng-b004\data\research\captures\red-dragon-b004")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
KEYS = ("zelltyp", "batteriekapazität", "dc-schnelllade", "ac-ladeleistung", "energieverbrauch", "reichweite")
for pdf_id in ("x9-de-2026-11", "x9-at-2026-05"):
    print("=====", pdf_id)
    with pdfplumber.open(CAP / f"{pdf_id}.pdf") as pdf:
        print("pages:", len(pdf.pages))
        for pno, page in enumerate(pdf.pages, 1):
            text = (page.extract_text() or "").lower()
            hits = [k for k in KEYS if k in text]
            header = ""
            if hits:
                words = page.extract_words()
                top_words = [w["text"] for w in words if w["top"] < 60][:14]
                header = " | ".join(top_words)
            if hits or pno <= 2:
                print(f"  p.{pno}: hits={hits} header={header[:130]}")

