"""B004-B batch 1: recover official XPENG documents for pre-facelift G6 / historical G9 / G9L-era NO.

Downloads each candidate official s-cdn.xpeng.com document, records sha256 + bytes + UTC
retrieval timestamp, and identifies model/edition/market from the text layer.
"""
from __future__ import annotations

import hashlib
import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import pdfplumber

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "data/research/captures/red-dragon-b004-b"
OUT.mkdir(parents=True, exist_ok=True)

CANDIDATES = [
    {"id": "g6-de-2025-05", "url": "https://s-cdn.xpeng.com/commoncms/prod/2025-05-21/206396d2a8934ed588fbd6218d333533.pdf",
     "hint": "G6 DE PREISE & DATEN (search title)"},
    {"id": "g6-de-2024-08", "url": "https://s-cdn.xpeng.com/commoncms/prod/2024-08-21/03c7760b42154cd88149a750f6b51d78.pdf",
     "hint": "G6 (Aug 2024, pre-facelift era)"},
    {"id": "g9-de-2024-11", "url": "https://s-cdn.xpeng.com/commoncms/prod/2024-11-08/33cb7902dc754deab8b3ff3b3d295e51.pdf",
     "hint": "G9 (Nov 2024, historical)"},
    {"id": "g9-no-2026-02-specsheet", "url": "https://s-cdn.xpeng.com/commoncms/prod/2026-02-12/d60f32d533694b6caf33c846ccc9953e.pdf",
     "hint": "G9 specsheet NO (G9L-era availability)"},
    {"id": "g9-no-2025-10", "url": "https://s-cdn.xpeng.com/commoncms/prod/2025-10-07/729e059db62644fbb979aae98c744b2a.pdf",
     "hint": "G9 NO brochure ELEKTRISK FLAGSKIP (Oct 2025)"},
]


def identify(path: Path) -> dict:
    try:
        with pdfplumber.open(path) as pdf:
            pages = len(pdf.pages)
            p1 = (pdf.pages[0].extract_text() or "")[:400].replace("\n", " | ")
            return {"pages": pages, "page1_text_head": p1}
    except Exception as exc:  # noqa: BLE001
        return {"pages": None, "identify_error": f"{type(exc).__name__}: {exc}"}


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    results = []
    for cand in CANDIDATES:
        dest = OUT / f"{cand['id']}.pdf"
        entry = {"id": cand["id"], "url": cand["url"], "hint": cand["hint"],
                 "retrieved_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                 "sha256": None, "bytes": None, "error": None}
        try:
            req = urllib.request.Request(cand["url"], headers={"User-Agent": "Mozilla/5.0 (research-retrieval; CarAutopsy red-dragon)"})
            with urllib.request.urlopen(req, timeout=90) as resp:
                data = resp.read()
            dest.write_bytes(data)
            entry["bytes"] = len(data)
            entry["sha256"] = hashlib.sha256(data).hexdigest()
            entry.update(identify(dest))
            print(f"[OK] {cand['id']}: {entry['bytes']} bytes sha256={entry['sha256'][:16]}.. pages={entry.get('pages')}")
            print(f"     p1: {str(entry.get('page1_text_head', ''))[:200]}")
        except Exception as exc:  # noqa: BLE001
            entry["error"] = f"{type(exc).__name__}: {exc}"
            print(f"[FAIL] {cand['id']}: {entry['error']}")
        results.append(entry)
    log = {"schema_version": "dragon-xpeng-b004b-source-recovery-1",
           "packet": "DRAGON-XPENG-EUROPE-B004-B",
           "batch": 1,
           "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "discovery_method": "web search restricted to official XPENG domains (s-cdn.xpeng.com CDN paths)",
           "results": results}
    (OUT / "recovery-log.json").write_text(json.dumps(log, indent=2, ensure_ascii=False), encoding="utf-8")
    print("log written:", OUT / "recovery-log.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())

