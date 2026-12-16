"""B004-A probe: reconstruct the p7plus-de-2026-02 (Stand 24.02.2026) variant tables.

Outputs (under data/research/captures/red-dragon-b004/probe/):
  - p7plus-de-2026-02.words.json     all words with coordinates per page
  - p7plus-de-2026-02.rows.json      coordinate-grouped rows for table pages
  - p7plus-de-2026-02.keywords.json  warranty/tyre/service keyword hits
Prints a compact summary for the agent to plan the full extraction.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pdfplumber

ROOT = Path(__file__).resolve().parent
PDF = ROOT / "data/research/captures/red-dragon-b004/p7plus-de-2026-02.pdf"
OUT = ROOT / "data/research/captures/red-dragon-b004/probe"
OUT.mkdir(parents=True, exist_ok=True)

KEYWORDS = ["garantie", "gewaehr", "gewähr", "wartung", "service", "serviceintervall",
            "reifen", "bereifung", "radgr", "tyre", "tire", "inspektion",
            "serviceheft", "wartungsintervall", "mobilitaet", "mobilität", "assistance"]

ROWS_TOL = 3.5  # pt tolerance for grouping words into a text row


def group_rows(words: list[dict]) -> list[list[dict]]:
    words = sorted(words, key=lambda w: (w["top"], w["x0"]))
    rows: list[list[dict]] = []
    for w in words:
        if rows and abs(w["top"] - rows[-1][0]["top"]) <= ROWS_TOL:
            rows[-1].append(w)
        else:
            rows.append([w])
    return rows


def row_text(row: list[dict]) -> str:
    parts = sorted(row, key=lambda w: w["x0"])
    out = []
    last_x1 = None
    for w in parts:
        if last_x1 is not None and w["x0"] - last_x1 > 1.0:
            out.append(" ")
        out.append(w["text"])
        last_x1 = w["x1"]
    return "".join(out)


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    words_by_page: dict[str, list] = {}
    rows_by_page: dict[str, list] = {}
    keyword_hits: list[dict] = []
    with pdfplumber.open(PDF) as pdf:
        print(f"pages: {len(pdf.pages)}  file: {PDF.name}")
        for pno, page in enumerate(pdf.pages, 1):
            words = page.extract_words(use_text_flow=False, keep_blank_chars=False,
                                       extra_attrs=["size", "fontname"])
            words_by_page[str(pno)] = [
                {k: w[k] for k in ("text", "x0", "x1", "top", "bottom", "size", "fontname")}
                for w in words
            ]
            rows = group_rows(words)
            rows_by_page[str(pno)] = [
                {"top": round(min(w["top"] for w in row), 1),
                 "words": [{"t": w["text"], "x0": round(w["x0"], 1), "x1": round(w["x1"], 1),
                            "top": round(w["top"], 1)} for w in sorted(row, key=lambda x: x["x0"])]}
                for row in rows
            ]
            low_text = page.extract_text() or ""
            low = low_text.lower()
            for kw in KEYWORDS:
                if kw in low:
                    idx = low.find(kw)
                    snippet = low_text[max(0, idx - 80): idx + 120].replace("\n", " | ")
                    keyword_hits.append({"page": pno, "keyword": kw, "snippet": snippet})
        for pno in ("2", "3"):
            print(f"--- page {pno}: {len(rows_by_page[pno])} rows")
            for r in rows_by_page[pno]:
                line = row_text([{"text": w["t"], "x0": w["x0"], "x1": w["x1"]} for w in r["words"]])
                xs = [w["x0"] for w in r["words"]]
                print(f"  top={r['top']:7.1f} n={len(r['words']):2d} xs={xs[:8]}{'...' if len(xs)>8 else ''} :: {line[:150]}")
        print("--- keyword hits:")
        for h in keyword_hits:
            print(f"  p.{h['page']} [{h['keyword']}] {h['snippet'][:160]}")

    (OUT / "p7plus-de-2026-02.words.json").write_text(json.dumps(words_by_page, ensure_ascii=False), encoding="utf-8")
    (OUT / "p7plus-de-2026-02.rows.json").write_text(json.dumps(rows_by_page, ensure_ascii=False), encoding="utf-8")
    (OUT / "p7plus-de-2026-02.keywords.json").write_text(json.dumps(keyword_hits, ensure_ascii=False, indent=1), encoding="utf-8")
    print("probe files written:", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
