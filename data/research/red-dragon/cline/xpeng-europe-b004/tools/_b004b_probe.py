"""B004-B: probe the 5 recovered docs + g6-no-2024-01 for spec tables and key rows."""
from __future__ import annotations

import json
import logging
import sys
import urllib.request
import hashlib
from datetime import datetime, timezone
from pathlib import Path

import pdfplumber

ROOT = Path(__file__).resolve().parent
CAP = ROOT / "data/research/captures/red-dragon-b004-b"
logging.getLogger("pdfminer").setLevel(logging.ERROR)
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# fetch the B003-pinned g6-no-2024-01 first (sha256 from b003-source-manifest.json)
manifest = json.loads((ROOT / "data/research/red-dragon/cline/xpeng-europe-b003/b003-source-manifest.json").read_text(encoding="utf-8"))
g6no = next(s for s in manifest.get("sources", []) if s.get("source_id") == "g6-no-2024-01" or s.get("id") == "g6-no-2024-01")
url = g6no.get("url")
expected = g6no.get("sha256")
dest = CAP / "g6-no-2024-01.pdf"
if not dest.exists():
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (research-retrieval; CarAutopsy red-dragon)"})
    data = urllib.request.urlopen(req, timeout=90).read()
    got = hashlib.sha256(data).hexdigest()
    print(f"g6-no-2024-01: {len(data)} bytes sha256_match={got == expected}")
    dest.write_bytes(data)

DOCS = ["g6-de-2025-05", "g6-de-2024-08", "g9-de-2024-11", "g9-no-2025-10", "g9-no-2026-02-specsheet", "g6-no-2024-01"]
KEYS = ("reichweite", "pris", "reichweite", "autonomie", "batteriekapazität", "zelltyp", "zellchemie",
        "nennleistung", "dc-schnelllade", "dc-ladezeit", "ladezeit", "zelltyp", "batteri", "rekkevidde",
        "pack", "kapazität", "brutto", "netto", "brukbar", "usable")
for pdf_id in DOCS:
    print("=====", pdf_id)
    with pdfplumber.open(CAP / f"{pdf_id}.pdf") as pdf:
        for pno, page in enumerate(pdf.pages, 1):
            words = page.extract_words()
            rows = {}
            for w in words:
                rows.setdefault(round(w["top"], 1), []).append(w)
            for top, group in sorted(rows.items()):
                line = " ".join(w["text"] for w in sorted(group, key=lambda x: x["x0"]))
                low = line.lower()
                if any(k in low for k in KEYS):
                    detail = "  ".join(f"{w['text']}@{w['x0']:.0f}" for w in sorted(group, key=lambda x: x["x0"]))
                    print(f"  p.{pno} top={top:6.1f}: {detail[:190]}")

