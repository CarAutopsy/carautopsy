"""Build the B004-A deliverable: complete Feb-2026 German P7+ variant-column extraction.

Curated values + interpretations from _b004_p7plus_data are merged with the machine-bound
cell geometry from the probe bind JSONs, so every coordinate in the deliverable is copied
from measured evidence instead of being transcribed by hand.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _b004_p7plus_data import BULLETS_P3, P2_ROWS, P3_ROWS  # noqa: E402

ROOT = Path(__file__).resolve().parent
CAP = ROOT / "data/research/captures/red-dragon-b004"
PROBE = CAP / "probe"
PACKET = ROOT / "data/research/red-dragon/cline/xpeng-europe-b004"
PACKET.mkdir(parents=True, exist_ok=True)

SRC_ID = "p7plus-de-2026-02"


def rows_of(pdf_id: str, page: int) -> dict[str, dict]:
    doc = json.loads((PROBE / f"bind-{pdf_id}-p{page}.json").read_text(encoding="utf-8"))
    return {r["label"]: r for r in doc["rows"] if r["label"]}


def evidence(row: dict, page: int) -> dict:
    return {
        "page": page,
        "row_band_pt": row["band"],
        "internal_vertical_boundaries_pt": row["internal_v"],
        "values_raw": list(row["values"]),
    }


def build_rows() -> list[dict]:
    p2 = rows_of(SRC_ID, 2)
    p3 = rows_of(SRC_ID, 3)
    rows_out = []
    for label, kind, curated in P2_ROWS:
        rows_out.append({"label_verbatim": label, "page": 2, "binding": kind,
                         "curated": curated, "evidence": evidence(p2[label], 2)})
    for label, kind, curated in P3_ROWS:
        rows_out.append({"label_verbatim": label, "page": 3, "binding": kind,
                         "curated": curated, "evidence": evidence(p3[label], 3)})
    for label in BULLETS_P3:
        stem = label.split(" (")[0]
        row = next((r for k, r in p3.items() if k.startswith(stem)), None)
        rows_out.append({
            "label_verbatim": label, "page": 3, "binding": "per_variant_bullets",
            "curated": {"RWD Standard Range": "•", "RWD Long Range": "•", "AWD Performance": "•"},
            "evidence": {
                "page": 3,
                "row_band_pt": row["band"] if row else None,
                "bullet_words": [
                    {"text": v["text"], "x0": v["x0"], "x1": v["x1"]}
                    for v in (row["values"] if row else [])
                ],
                "note": "bullet glyphs bound to the three variant column centers",
            },
        })
    return rows_out


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    log = json.loads((CAP / "retrieval-log.json").read_text(encoding="utf-8"))
    src = next(r for r in log["results"] if r["id"] == SRC_ID)
    assert src["match"] and src["bytes"] == 730415, src
    doc = {
        "schema_version": "dragon-xpeng-b004a-variant-columns-1",
        "packet": "DRAGON-XPENG-EUROPE-B004-A",
        "source": {
            "id": SRC_ID,
            "url": src["url"],
            "sha256": src["sha256"],
            "bytes": src["bytes"],
            "pages": 13,
            "language": "de",
            "market": "DE",
            "edition_label": "Stand 24.02.2026 (printed p.12 footnote 1; CDN date 2026-03-03)",
            "issuer": ("XPeng Motors (Germany) GmbH, Weimarer Straße 32, 80807 München "
                       "(p.13 imprint printed mirrored; reversal reconstruction, UNVERIFIED)"),
            "vat_basis": "Preis UVP inkl. MwSt. (Euro) (p.2 row label)",
            "provisional_warning": ("Dies sind die voraussichtlichen technischen Daten. Alle Angaben "
                                    "gelten vorbehaltlich der abschließenden Homologation. "
                                    "(p.2 top banner, p.2 bottom banner, p.3 bottom banner, p.12 footnote 1)"),
            "retrieval": ("re-downloaded " + src["retrieved_at_utc"] + " from the pinned B002 URL; "
                          "sha256 verified byte-exact"),
        },
        "method": {
            "extraction": ("pdfplumber 0.11.10 word-level extraction with vector cell-edge geometry; "
                           "row bounds from horizontal edges, cell structure from internal vertical edges "
                           "present within each row band; every value bound to the cell containing its center"),
            "visual_verification": ("pages re-rendered via pypdfium2 at 2x; ambiguous rows cropped at 4x and "
                                    "visually inspected (evidence renders under "
                                    "data/research/captures/red-dragon-b004/renders/p7plus-de-2026-02/)"),
            "column_centers_pt_page3": {"RWD Standard Range": 339.6, "RWD Long Range": 523.1,
                                        "AWD Performance": 714.5},
            "column_centers_pt_page2": {"RWD Standard Range": 329.5, "RWD Long Range": 524.1,
                                        "AWD Performance": 715.5},
        },
        "variant_order": ["RWD Standard Range", "RWD Long Range", "AWD Performance"],
        "rows": build_rows(),
    }
    dest = PACKET / "b004a-p7plus-de-2026-02-variant-columns.json"
    dest.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print("written", dest, f"({len(doc['rows'])} rows)")


if __name__ == "__main__":
    main()
