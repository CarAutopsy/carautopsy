"""Build b004a-table-layout-convention.json (the merged-cell layout convention finding)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PACKET = ROOT / "data/research/red-dragon/cline/xpeng-europe-b004"

convention = {
    "schema_version": "dragon-xpeng-b004a-table-layout-convention-1",
    "packet": "DRAGON-XPENG-EUROPE-B004-A",
    "finding": (
        "XPENG brochure variant tables use three distinct row layouts that must be "
        "distinguished before binding values to variants: "
        "(A) row-wide values in fully MERGED cells - no internal vertical cell borders; "
        "(B) row-wide values printed ONCE, exactly centered in the middle (RWD Long Range) "
        "column cell while all three cell borders are drawn; "
        "(C) per-variant values - internal borders present and one value per cell."
    ),
    "rule": (
        "A missing internal vertical edge within a row band == merged cells; a present edge == "
        "separate cells. For pattern B the value center matches the middle column center within "
        "+/-5.3 pt across every observed instance, and the row-wide semantics are confirmed "
        "cross-edition: the 2026-11 editions print the identical structure for the same rows."
    ),
    "evidence_p7plus": {
        "column_centers_pt": {"Std": 339.6, "Long": 523.1, "Perf": 714.5,
                              "merged_value_span_center": 531.0},
        "pattern_B_rows": [
            {"edition": "p7plus-de-2026-02", "row": "Zellentyp", "value": "LFP",
             "internal_v": [247.5, 431.7, 614.5], "value_center": 523.1, "off_center": -0.0},
            {"edition": "p7plus-de-2026-02", "row": "Ladeanschluss", "value": "CCS2",
             "internal_v": [247.5, 431.7, 614.5], "value_center": 523.1, "off_center": 0.0},
            {"edition": "p7plus-de-2026-02", "row": "AC-Ladeleistung (kW)", "value": "11 (3-phasig)",
             "internal_v": [247.5, 431.7, 614.5], "value_center": 517.8, "off_center": -5.3},
            {"edition": "p7plus-de-2026-02", "row": "DC-Ladezeit 20-80% (h)", "value": "10 Min.",
             "internal_v": [247.5, 431.7, 614.5], "value_center": 521.4, "off_center": -1.7},
            {"edition": "p7plus-de-2026-11", "row": "Zelltyp", "value": "LFP",
             "internal_v": [247.5, 431.7, 614.5], "value_center": 523.1, "off_center": -0.0},
            {"edition": "p7plus-de-2026-11", "row": "Ladeanschluss", "value": "CCS2",
             "internal_v": [247.5, 431.7, 614.5], "value_center": 523.1, "off_center": 0.0},
            {"edition": "p7plus-de-2026-11", "row": "5C DC-Ladezeit 10-80% / 20-80% (h)",
             "value": "12 Min. / 10 Min.",
             "internal_v": [247.5, 431.7, 614.5], "value_center": 521.2, "off_center": -1.9},
        ],
        "pattern_A_rows": [
            {"edition": "p7plus-de-2026-02", "row": "Ladetechnik", "value": "800 Volt",
             "internal_v": [247.5], "value_center": 531.7},
            {"edition": "p7plus-de-2026-02", "row": "Luftwiderstandskoeffizient", "value": "0,211",
             "internal_v": [247.5], "value_center": 531.0},
            {"edition": "p7plus-de-2026-02", "row": "Hoechstgeschwindigkeit (km/h)", "value": "200 .",
             "internal_v": [247.5], "value_center": 535.0},
            {"edition": "p7plus-de-2026-02", "row": "V2L (Vehicle to Load)",
             "internal_v": [247.5]},
        ],
        "pattern_C_examples": [
            {"edition": "p7plus-de-2026-02", "row": "DC-Schnellladeleistung (kW)",
             "values": ["350", "446", "446"], "internal_v": [247.5, 431.7, 614.5]},
            {"edition": "p7plus-de-2026-02", "row": "Batteriekapazitaet brutto (kWh)",
             "values": ["61,7", "74,9 (merged Long+Perf, center 623.1 = merged center)"],
             "internal_v": [247.5, 431.7]},
            {"edition": "p7plus-de-2026-02", "row": "Spurweite vorne / hinten (mm)",
             "values": ["1636 / 1666", "1632 / 1662 (merged Long+Perf, center 624.1)"],
             "internal_v": [226.3, 432.7]},
            {"edition": "p7plus-de-2026-11", "row": "Radgroesse",
             "values": ["19\"", "20\" (merged Long+Perf, center 623)"],
             "internal_v": "col2+col3 merged"},
        ],
    },
    "resolution_dc_ladezeit_feb2026": {
        "question": ("p7plus-de-2026-02 prints a single '10 Min.' for 'DC-Ladezeit 20-80% (h)' - "
                     "does it apply to all three variants or only RWD Long Range?"),
        "answer": ("row-wide (all three variants): the cell structure and value centering are "
                   "identical to the 2026-11 editions' '12 Min. / 10 Min.' cell whose label names "
                   "both DC phases explicitly, and the middle-column centering matches pattern B "
                   "(off -1.7 vs the +/-5.3 pt convention band)"),
        "confidence": ("high (geometry + cross-edition identity); the document itself never prints "
                       "per-variant DC times for P7+"),
    },
    "status": ("VERIFIED for the P7+ family; to be re-applied per-model-family for X9 (chemistry "
               "columns), G6/G9 (DC charging columns) and L03 in B004-A batches 2-3"),
}


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    dest = PACKET / "b004a-table-layout-convention.json"
    dest.write_text(json.dumps(convention, ensure_ascii=False, indent=1), encoding="utf-8")
    print("written", dest)


if __name__ == "__main__":
    main()
