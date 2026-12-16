"""B004-A binder: derive cell structure from vector edges and bind value words to cells.

For every bordered table row (row bounds from horizontal edges):
  - internal vertical boundaries present within the row  -> cell intervals
  - value words assigned to the cell containing their center
  - multi-line cells keep per-line values (e.g. Leergewicht mit/ohne AHK)
Rows with missing internal boundaries are recorded as merged spans.

Usage: python _b004_bind.py <pdf_id> [page numbers...]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pdfplumber

ROOT = Path(__file__).resolve().parent
CAP = ROOT / "data/research/captures/red-dragon-b004"

PAGE_CFG = {
    # pdf_id -> page -> (label_right, table_left, table_right)
    "p7plus-de-2026-02": {2: (226.3, 26.3, 815.5), 3: (247.5, 26.4, 814.5)},
    "p7plus-de-2026-11": {2: (226.3, 26.3, 815.5), 3: (247.5, 26.4, 814.5)},
    "p7plus-at-2026-07": {2: (226.3, 26.3, 815.5), 3: (247.5, 26.4, 814.5)},
    "p7plus-at-2026-11": {2: (226.3, 26.3, 815.5), 3: (247.5, 26.4, 814.5)},
}


def dedupe(items: list[tuple], tol: float = 0.6) -> list[tuple]:
    out: list[tuple] = []
    for it in sorted(items):
        if not out or any(abs(a - b) > tol for a, b in zip(it, out[-1])):
            out.append(it)
    return out


def bind_page(pdf_id: str, page_no: int) -> dict:
    label_right, table_left, table_right = PAGE_CFG[pdf_id][page_no]
    with pdfplumber.open(CAP / f"{pdf_id}.pdf") as pdf:
        page = pdf.pages[page_no - 1]
        h = dedupe([(round(e["top"], 1), round(e["x0"], 1), round(e["x1"], 1))
                    for e in page.edges if e["orientation"] == "h"])
        v = dedupe([(round(e["x0"], 1), round(e["top"], 1), round(e["bottom"], 1))
                    for e in page.edges if e["orientation"] == "v"])
        tops = sorted({t for (t, x0, x1) in h if x0 <= label_right - 2 and x1 - x0 > 40})
        bounds: list[float] = []
        for t in tops:
            if not bounds or t - bounds[-1] > 2.0:
                bounds.append(t)
        words = page.extract_words(use_text_flow=False, keep_blank_chars=False)
        rows = []
        for i in range(len(bounds) - 1):
            top, bottom = bounds[i], bounds[i + 1]
            if bottom - top < 6.0:
                continue
            internal = sorted({x for (x, vt, vb) in v
                               if table_left + 1 < x < table_right - 1
                               and vt >= top - 1.5 and vb <= bottom + 1.5
                               and (vb - vt) >= 0.8 * (bottom - top)})
            cells = [table_left] + [x for x in internal if label_right + 1 < x < table_right - 1] + [table_right]
            row_words = [w for w in words if w["top"] >= top - 1 and w["bottom"] <= bottom + 1]
            label_words = [w for w in row_words if w["x1"] <= label_right + 0.5]
            value_words = [w for w in row_words if w["x0"] > label_right + 0.5]
            label = " ".join(w["text"] for w in sorted(label_words, key=lambda w: (round(w["top"]), w["x0"])))
            buckets: dict[tuple, list] = {}
            for w in value_words:
                cx = (w["x0"] + w["x1"]) / 2
                cell_idx = None
                for ci in range(len(cells) - 1):
                    if cells[ci] - 0.5 <= cx <= cells[ci + 1] + 0.5:
                        cell_idx = ci
                        break
                if cell_idx is None:
                    cell_idx = -1
                line_no = round((w["top"] - top) / 12.0)
                buckets.setdefault((cell_idx, line_no), []).append(w)
            cell_values = []
            for (ci, ln), ws in sorted(buckets.items()):
                ws = sorted(ws, key=lambda w: w["x0"])
                text = " ".join(w["text"] for w in ws)
                center = sum(w["x0"] + w["x1"] for w in ws) / (2 * len(ws))
                cell_span = (cells[ci], cells[ci + 1]) if ci >= 0 else None
                cell_center = (cell_span[0] + cell_span[1]) / 2 if cell_span else None
                cell_values.append({
                    "cell": ci, "line": ln, "text": text,
                    "center": round(center, 1),
                    "cell_span": [round(c, 1) for c in cell_span] if cell_span else None,
                    "cell_center": round(cell_center, 1) if cell_center else None,
                    "off_center": round(center - cell_center, 1) if cell_center else None,
                    "x0": round(min(w["x0"] for w in ws), 1),
                    "x1": round(max(w["x1"] for w in ws), 1),
                })
            rows.append({
                "band": [round(top, 1), round(bottom, 1)],
                "internal_v": [round(x, 1) for x in internal],
                "label": label,
                "values": cell_values,
            })
    return {"pdf_id": pdf_id, "page": page_no, "label_right": label_right,
            "table": [table_left, table_right], "row_bounds": [round(b, 1) for b in bounds],
            "rows": rows}


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    pdf_id = sys.argv[1]
    pages = [int(a) for a in sys.argv[2:]] or [2, 3]
    out_dir = CAP / "probe"
    out_dir.mkdir(parents=True, exist_ok=True)
    for page_no in pages:
        doc = bind_page(pdf_id, page_no)
        dest = out_dir / f"bind-{pdf_id}-p{page_no}.json"
        dest.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"== {pdf_id} p.{page_no} -> {dest.name} ({len(doc['rows'])} rows)")
        for row in doc["rows"]:
            if not row["label"] and not row["values"]:
                continue
            vals = "; ".join(f"[c{v['cell']}]{v['text']}" for v in row["values"])
            off = ",".join(str(v["off_center"]) for v in row["values"] if v["off_center"] is not None)
            print(f"  {str(row['band']):24s} iv={str(row['internal_v']):38s} {row['label'][:44]:44s} :: {vals[:110]}  off={off}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
