"""Build b004a-g6-g9-dc-charging-verification.json (batch 3)."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PACKET = ROOT / "data/research/red-dragon/cline/xpeng-europe-b004"

checks = [
    {"source": "g6-de-2026-10", "page": 3, "sha256": "b2115ea19d2ece771144d727410531f8a7af931a73dcad44933a85d98f5619bc",
     "row": "DC-Schnellladeleistung (kW) @ top 347.7",
     "binding": {"Std": "382 @332", "Long+Perf_merged": "451 @616 (merged center 613.5)"},
     "b003_addendum": "382 at xc=340 (Std only), 451 at xc=623 = merged Long+AWD center 619",
     "visual": "CONFIRMED (render p03-top333-ac-dc-charging-rows.png)", "status": "CONFIRMED"},
    {"source": "g6-de-2026-10", "page": 3, "row": "AC-Ladezeit 5-100% (h) @ top 333.6",
     "binding": {"Std": "7,3 @334", "Long+Perf_merged": "9,2 @617"},
     "b003_addendum": "7,3 at Std; 9,2 at merged", "visual": "CONFIRMED", "status": "CONFIRMED"},
    {"source": "g6-de-2026-10", "page": 3, "row": "Nennleistung (kW) @ top 125.2",
     "binding": {"Std+Long_merged": "110 @424 (merged center 425.5)",
                 "AWD_Performance": "160 (Front 50 + Heck 110), group 662-760 center ~711 = Perf 710"},
     "b003_addendum": "110 at merged Std+Long; 160 (Front 50 + Heck 110) at Perf",
     "visual": "CONFIRMED (render p03-top121-nennleistung-drehmoment-rows.png)", "status": "CONFIRMED"},
    {"source": "g6-de-2026-10", "page": 3, "row": "Drehmoment (Nm) @ top 139.4",
     "binding": {"Std+Long_merged": "440 @422", "AWD_Performance": "660 (Front 220 + Heck 440)"},
     "b003_addendum": "440 merged Std+Long; 660 (Front 220 + Heck 440) Perf",
     "visual": "CONFIRMED", "status": "CONFIRMED"},
    {"source": "g9-de-2026-10", "page": 3, "sha256": "45389a213089f43c8752b57959060248f88b3d02524811cbef81887e05f8c369",
     "row": "DC-Schnellladeleistung (kW) @ top 312.4",
     "binding": {"Std": "445 @324", "Long+Perf_merged": "525 @615 (merged center 612.5)"},
     "b003_addendum": "445 = Std (xc=333); 525 = merged Long+AWD (xc=623)",
     "visual": "CONFIRMED (render p03-top295-ac-dc-charging-rows.png)", "status": "CONFIRMED"},
    {"source": "g9-de-2026-10", "page": 3, "row": "AC-Ladezeit 5-100% (h) @ top 299.1",
     "binding": {"Std": ">=9 @327", "Long+Perf_merged": ">=10,5 @613"},
     "b003_addendum": "Std >=9; Long+AWD >=10.5", "visual": "CONFIRMED", "status": "CONFIRMED"},
    {"source": "g9-de-2025-10", "page": 3, "sha256": "46a451f823d83dd0b88fb960c292476548fa26933ce84965aab94836404ee0b5",
     "row": "DC-Schnellladeleistung (kW) @ top 301.3",
     "binding": {"Std": "445 @321", "Long+Perf_merged": "525 @616 (merged center 613.5)"},
     "b003_addendum": "not separately recorded for the 2025-10 edition",
     "visual": "CONFIRMED (render p03-top297-ac-dc-charging-rows.png)",
     "status": "CONFIRMED - the G9 DC binding is edition-stable across 2025-10 and 2026-10"},
]
observations = [
    {"source": "g6-de-2026-10", "finding": "Zelltyp row prints a single 'LFP' at x=515 = middle-column center (pattern B) - all three G6 variants LFP; consistent with B002/B003 (no G6 chemistry contradiction)"},
    {"source": "g6-de-2026-10", "finding": "Batteriekapazitaet brutto 68,5 (Std) / 80,8 (Long) / 80,8 (Perf) and netto 67,8 / 80 / 80 - three separate cells; Long and Performance share the 80,8/80 kWh pack"},
    {"source": "g6-de-2026-10", "finding": "Reichweite (WLTP) kombiniert row prints only 525 (Long) and 510 (Perf) - NO Standard Range value at x~334; B003's WLTP-basis arithmetic used 'G6 Std 480 km' whose provenance should be re-checked against the B003 packet (candidates: g6-no-2024-01 or another edition)", "severity": "provenance question, recorded as B004A-G06 in gaps.json"},
    {"source": "g9-de-2026-10", "finding": "Nennleistung 110 kW merged Std+Long; 160 kW (Front 50 + Heck 110) Performance; Drehmoment 465 Nm merged Std+Long; 695 Nm (Front 287 + Heck 430) Performance - first precise recording of the G9 Nennleistung/torque structure"},
    {"source": "g9-de-2026-10", "finding": "Zelltyp single 'LFP' at x=516 = middle-column center - all G9 variants LFP"},
    {"source": "g9-de-2026-10", "finding": "Batteriekapazitaet brutto 79 (Std) / 93,1 (merged Long+Perf); netto 78,2 / 92,2"},
    {"source": "g9-de-2025-10", "finding": "EDITION DELTA: the 2025-10 edition prints only '12 Min.' for DC-Ladezeit 10-80% (h) - no 20-80% value; the 2026-10 edition adds '/ 10 Min.' (20-80%). Also no Nennleistung row in 2025-10 (added by 2026-10); Drehmoment Performance wording '695 (V287 + H430)' uses the V/H prefix style"},
    {"source": "g9-de-2025-10", "finding": "AC-Ladezeit >=9 / >=10,5 and DC 445 / 525 identical to the 2026-10 edition - charging specs are edition-stable"},
]

renders = [
    "evidence-renders/g6-de-2026-10/p03-full-2x.png",
    "evidence-renders/g6-de-2026-10/p03-top31-header-variant-names.png",
    "evidence-renders/g6-de-2026-10/p03-top121-nennleistung-drehmoment-rows.png",
    "evidence-renders/g6-de-2026-10/p03-top333-ac-dc-charging-rows.png",
    "evidence-renders/g9-de-2026-10/p03-full-2x.png",
    "evidence-renders/g9-de-2026-10/p03-top31-header-variant-names.png",
    "evidence-renders/g9-de-2026-10/p03-top122-nennleistung-drehmoment-rows.png",
    "evidence-renders/g9-de-2026-10/p03-top295-ac-dc-charging-rows.png",
    "evidence-renders/g9-de-2025-10/p03-full-2x.png",
    "evidence-renders/g9-de-2025-10/p03-top297-ac-dc-charging-rows.png",
]

centers = {
    "g6-de-2026-10": {"Std": 334.0, "Long": 517.0, "Perf": 710.0, "merged_Std+Long": 425.5, "merged_Long+Perf": 613.5},
    "g9-de-2026-10": {"Std": 326.0, "Long": 517.0, "Perf": 708.0, "merged_Std+Long": 421.5, "merged_Long+Perf": 612.5},
    "g9-de-2025-10": {"Std": 323.0, "Long": 518.0, "Perf": 709.0, "merged_Long+Perf": 613.5},
}


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    doc = {
        "schema_version": "dragon-xpeng-b004a-g6g9-dc-charging-verification-1",
        "packet": "DRAGON-XPENG-EUROPE-B004-A",
        "batch": 3,
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "mission": "verify the G6 and G9 ambiguous DC charging-power columns (B003 addendum)",
        "verdict": ("CONFIRMED in all three editions - G6 DC-Schnellladeleistung binds 382 kW to RWD Standard "
                    "Range only and 451 kW to a merged RWD Long Range + AWD Performance cell; G9 binds 445 kW "
                    "to Standard Range and 525 kW to merged Long Range + Performance, identically in the "
                    "2025-10 and 2026-10 editions; no edition contradicts another"),
        "column_centers_pt": centers,
        "checks": checks,
        "new_observations_b004a": observations,
        "evidence_renders": renders,
    }
    dest = PACKET / "b004a-g6-g9-dc-charging-verification.json"
    dest.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    json.loads(dest.read_text(encoding="utf-8"))
    print("written + validated:", dest)


if __name__ == "__main__":
    main()
