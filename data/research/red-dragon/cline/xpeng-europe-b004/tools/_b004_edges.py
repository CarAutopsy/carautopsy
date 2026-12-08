"""B004-A: dump vertical/horizontal table edges near the ambiguous merged-cell rows.

pdfplumber exposes vector lines/rects as edges; the XPENG brochure tables draw their
cell borders as thin stroked rectangles, so the vertical edges bounding a value cell
settle the merge span geometrically (stronger than x-center binding alone).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pdfplumber

ROOT = Path(__file__).resolve().parent
CAP = ROOT / "data/research/captures/red-dragon-b004"

TARGETS = {
    "p7plus-de-2026-02": {
        3: [
            ("zelltyp", 172.0, 186.0),
            ("batterie_brutto", 186.0, 200.0),
            ("ac_ladezeit", 270.0, 285.0),
            ("dc_peak", 283.0, 298.0),
            ("dc_ladezeit", 295.0, 312.0),
            ("ladeanschluss", 225.0, 241.0),
            ("ladetechnik", 240.0, 256.0),
            ("v2l", 308.0, 324.0),
            ("luftwiderstand", 413.0, 428.0),
        ],
        2: [
            ("preis", 120.0, 136.0),
            ("spurweite", 186.0, 200.0),
            ("leergewicht_ohne", 248.0, 263.0),
            ("kofferraum", 303.0, 318.0),
            ("zugladung", 284.0, 300.0),
        ],
    },
}


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    out: dict = {}
    for pdf_id, pages in TARGETS.items():
        with pdfplumber.open(CAP / f"{pdf_id}.pdf") as pdf:
            for page_no, bands in pages.items():
                page = pdf.pages[page_no - 1]
                print(f"== {pdf_id} p.{page_no}: lines={len(page.lines)} rects={len(page.rects)} "
                      f"curves={len(page.curves)} edges={len(page.edges)}")
                v_edges = [e for e in page.edges if e["orientation"] == "v"]
                h_edges = [e for e in page.edges if e["orientation"] == "h"]
                print(f"   vertical edges: {len(v_edges)}  horizontal edges: {len(h_edges)}")
                for band_name, top, bottom in bands:
                    in_band_v = sorted(
                        (round(e["x0"], 1), round(e["top"], 1), round(e["bottom"], 1))
                        for e in v_edges if e["bottom"] > top - 1 and e["top"] < bottom + 1
                    )
                    in_band_h = sorted(
                        (round(e["top"], 1), round(e["x0"], 1), round(e["x1"], 1))
                        for e in h_edges if e["top"] > top - 2 and e["top"] < bottom + 2
                    )
                    print(f"   [{band_name} {top}-{bottom}] v-edges={in_band_v[:24]}")
                    print(f"      h-edges={in_band_h[:12]}")
                    out.setdefault(pdf_id, {}).setdefault(str(page_no), {})[band_name] = {
                        "band": [top, bottom],
                        "v_edges": in_band_v,
                        "h_edges": in_band_h,
                    }
    dest = CAP / "probe" / "cell-edges.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("written:", dest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
