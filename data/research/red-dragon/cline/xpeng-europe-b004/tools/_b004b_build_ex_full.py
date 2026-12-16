"""Build b004b-extractions.json (B004-B batch 2: XPENG finalization) + resolve B004A-G06."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CAPB = ROOT / "data/research/captures/red-dragon-b004-b"
PACKET = ROOT / "data/research/red-dragon/cline/xpeng-europe-b004"


def rows_of(pdf_id: str, page: int) -> dict:
    p = CAPB / f"bind-{pdf_id}-p{page}.json"
    if not p.exists():
        p = CAPB.parent / "red-dragon-b004" / "probe" / f"bind-{pdf_id}-p{page}.json"
    doc = json.loads(p.read_text(encoding="utf-8"))
    return {r["label"]: r for r in doc["rows"] if r["label"]}


def ev(row: dict, page: int) -> dict:
    return {"page": page, "row_band_pt": row["band"], "internal_v": row["internal_v"],
            "values_raw": list(row["values"])}


RESOLUTION = {
    "resolution": ("RESOLVED - the 'G6 Std 480 km' value IS printed in g6-de-2026-10 p.3: the Reichweite "
                   "row's Standard Range cell is a TWO-LINE cell with '480 (18-Zoll Raeder)' at top 250.3 "
                   "(x 300-379, Std column) and '470 (20-Zoll Raeder)' at top 260.3; the single-line row at "
                   "top 255.3 carries only the Long (525) and Perf (510) values. B002's '480 on 18-inch "
                   "wheels' condition was correct and is hereby confirmed."),
    "same_pattern": ("Energieverbrauch row: '16,6 (18-Zoll Raeder)' / '16,9 (20-Zoll Raeder)' two-line Std "
                     "cell; main line 17,5 (Long) / 18,4 (Perf)"),
    "retraction": ("B004A-G06 ('Reichweite row prints no Standard Range value') is RETRACTED - it was an "
                   "artifact of single-line row grouping in the batch-3 binder; the two-line cell was missed "
                   "by the keyword filter. Lesson: the binder must merge multi-line cells."),
    "wltp_arithmetic": ("Std 480 x 16,6 = 79,68 vs 67,8 kWh net (factor 1.175) - the standing B003 "
                        "wall-to-wall interpretation question is unchanged but now rests on a confirmed "
                        "printed pair"),
}

G6_DE_2025 = {
    "source": {"id": "g6-de-2025-05", "sha256_head": "211cd4d65a7de625", "pages": 13, "language": "de",
               "market": "DE", "era": "pre-facelift"},
    "values": {
        "Antriebsstrang": {"Std+Long_merged": "Heckantrieb", "AWD": "Allrad"},
        "Leistung_kW_peak": {"Std": 190, "Long": 210, "AWD": "350 (V140+H210)"},
        "Drehmoment_Nm": {"Std": 440, "Long": 440, "AWD": "660 (V220+H440)"},
        "Zellentyp": {"Std": "LFP", "Long": "NCM", "AWD": "NCM",
                      "note": "THREE separate cells - pre-facelift chemistry printed per variant explicitly"},
        "Batterie_Nettokapazitaet_kWh": {"Std": "66,0", "Long": "87,5", "AWD": "87,5",
                                         "note": "no brutto row in this edition; NO Jan-2024 prints brutto 66/87,5 with netto 65,34/84"},
        "Energieverbrauch_kWh_100km": {"Std": "17,5", "Long": "17,5", "AWD": "17,9"},
        "WLTP_Reichweite_km": {"Std": 435, "Long": 570, "AWD": 550},
        "AC_Ladeleistung": "11 (3-phasig) row-wide",
        "AC_Ladezeit_5_100": {"Std": ">=7,5h", "Long+AWD_merged": ">=9,5h"},
        "DC_Schnellladeleistung_kW": {"Std": 215, "Long+AWD_merged": 280},
        "DC_Ladezeit": "20min = 10-80% SOC (row-wide; 10-80% only - no 20-80% value)",
        "Ladetechnik": "800 Volt", "Ladeanschluss": "CCS2", "cd": "0,248", "Bremsweg_100_0_m": "33,4",
        "no_Nennleistung_row": "continuous power NOT printed in the pre-facelift DE edition",
    },
    "page3_rows_bound": None,
}

G9_NO_2025 = {
    "source": {"id": "g9-no-2025-10", "sha256_head": "100732ca9c14b813", "pages": 2, "language": "no",
               "market": "NO", "era": "current"},
    "values": {
        "variants": ["RWD Standard Range", "RWD Long Range", "AWD Performance"],
        "frapriser_nok": [499900, 579900, 629900],
        "range_wltp_km": [502, 585, 540],
        "dc_peak_kw": [445, 525, 525],
        "ac_time_5_100_h": ["9", "10,5", "10,5"],
        "dc_time_10_80": "12 min (Std cell prints the fragment 'min = 10%-80%'; Long/AWD '12 min = 10%-80%')",
        "peak_power_kw": [258, 258, 423],
        "peak_power_hk": [351, 351, 575],
        "accel_0_100_s": [6.6, 6.4, 4.2],
        "battery_type": ["LFP", "LFP", "LFP"],
        "battery_gross_kwh": [79, 93.1, 93.1],
        "consumption_kwh_100km": [18.4, 18.6, 20.1],
        "towing_kg": 1500,
        "warranty_years_km": ("7 / 160.000 (Fabriksgaranti row, ALL THREE variants) - the FIRST explicit "
                              "in-corpus warranty documentation; matches the B003 DE warranty source terms"),
        "label_quirk": ("the row labelled 'AC/DC ladeeffekt (kW)' prints only the DC values (445/525/525); "
                        "AC values live in the separate 'Opladningstid hjemme AC' row"),
        "norway_tax_datapoint": "Halvaarlig groen ejerafgift 420 kr.",
    },
}

G9_NO_2026 = {
    "source": {"id": "g9-no-2026-02-specsheet", "sha256_head": "ace1447b5c5529dd", "pages": 2, "language": "no",
               "market": "NO", "printed_version": "Versjon 10. feb 2026", "era": "current"},
    "lineup": ["RWD Standard Range", "AWD Performance"],
    "lineup_note": "RWD Long Range ABSENT from the Feb-2026 specsheet - lineup consolidated 3 -> 2 vs Oct-2025",
    "prices_nok": {"RWD Standard Range": 609900, "AWD Performance": 719900,
                   "note": "+110.000/+90.000 NOK vs Oct-2025 Frapriser - market evolution, recorded"},
    "values_p2": {
        "peak_power_kw": {"RWD Std": 258, "AWD": "423 (F165+R258)"},
        "torque_nm": {"RWD Std": 465, "AWD": "695 (F287+R430)"},
        "accel_0_100_s": {"RWD Std": 6.6, "AWD": 4.2},
        "battery_gross_kwh": {"RWD Std": 79, "AWD": 93.1},
        "consumption_kwh_100km": {"RWD Std": 18.4, "AWD": 20.1},
        "range_wltp_km": {"RWD Std": 502, "AWD": 540},
        "ac_time_5_100_h": {"RWD Std": ">=9", "AWD": ">=10.5"},
        "dc_peak_kw": {"RWD Std": 445, "AWD": 525},
    },
}

DISTINCTIONS = {
    "battery_gross_vs_usable": [
        "g6-no-2024-01: brutto 66/87,5 vs netto 65,34/84 (NO Jan-2024, pre-facelift)",
        "g6-de-2025-05: netto only 66,0/87,5/87,5 (DE May-2025, pre-facelift)",
        "g6-de-2026-10: brutto 68,5/80,8/80,8 + netto 67,8/80/80 (DE Oct-2026, facelift)",
        "g9-fr-2024-11: brutto 78,4 (FR) vs g9-no-2024-01 brutto 78,2 (edition delta, B003); netto 75,8",
        "g9-no-2025-10: brutto only 79/93,1/93,1; g9-de-2026-10: brutto 79/93,1 + netto 78,2/92,2",
    ],
    "continuous_vs_peak_power": [
        "facelift editions print BOTH: Nennleistung (continuous) 110 merged Std+Long / 160 Perf; peak 185/218/358 kW (G6)",
        "pre-facelift DE 2025-05 G6 prints NO Nennleistung row - peak only (190/210/350 kW)",
        "NO editions print peak as kW/HK pairs (258/351, 423/575)",
    ],
    "dc_times_10_80_vs_20_80": [
        "g6-de-2025-05 and g9-no-2025-10: 10-80% only (20min / 12 min)",
        "g9-de-2026-10 and g6-de-2026-10: '12 Min. / 10 Min.' for 10-80% / 20-80%",
    ],
    "historical_vs_current": {
        "g6_pre_facelift": {"battery": "66 LFP / 87,5 NCM", "peak_kw": [190, 210, 350], "dc_kw": [215, 280], "range_km": [435, 570, 550]},
        "g6_facelift": {"battery": "68,5 LFP / 80,8 LFP", "peak_kw": [185, 218, 358], "dc_kw": [382, 451], "range_km": ["480 (18in) / 470 (20in)", 525, 510]},
        "generation_changes": "chemistry all-LFP; DC power more than doubled; Std range 435 -> 480 - GENERATION changes, not edition corrections (as B003 concluded)",
        "g9_first_gen": {"battery": "78,4 brutto / 75,8 netto Std (FR 2024-11)", "peak_kw": 230, "dc_kw": "up to 260", "range_km": 460},
        "g9_current": {"battery": "79/93,1 LFP brutto", "peak_kw": [258, 258, 423], "dc_kw": [445, 525], "range_km": [502, 585, 540]},
    },
    "national_prices_currency": {
        "g6_no_2024": {"currency": "NOK", "basis": "Pris veil. inkl. vrakpant, frakt og levering Oslo", "values": [423049, 513083], "lineup": 2},
        "g6_fr_2024": {"currency": "EUR (TTC)", "note": "B003 already extracted - not repeated"},
        "g9_no_2025_10": {"currency": "NOK", "values": [499900, 579900, 629900], "lineup": 3},
        "g9_no_2026_02": {"currency": "NOK", "values": [609900, 719900], "lineup": 2},
    },
}


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    g6 = rows_of("g6-de-2025-05", 3)
    G6_DE_2025["page3_rows_bound"] = {label: ev(row, 3) for label, row in g6.items()}
    doc = {
        "schema_version": "dragon-xpeng-b004b-extractions-1",
        "packet": "DRAGON-XPENG-EUROPE-B004-B",
        "batch": 2,
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "mission": ("extract the newly recovered official documents; resolve G6 Std 480 km provenance; "
                    "distinguish gross/usable battery, continuous/peak power, 10-80%/20-80% DC times, "
                    "historical/current configurations, national prices/currency"),
        "g6_std_480km_provenance_resolution": RESOLUTION,
        "g6_de_2025_05_pre_facelift": G6_DE_2025,
        "g9_no_2025_10": G9_NO_2025,
        "g9_no_2026_02_specsheet": G9_NO_2026,
        "distinctions_requested": DISTINCTIONS,
        "b003_coverage_note": ("g6-fr-2024-08 and g9-fr-2024-11 were already extracted in B003 "
                               "(b003-variant-observations.json) - not repeated per work order; the recovered "
                               "binaries are now sha256-pinned in b004b-source-recovery.json, closing the B003 "
                               "provenance gap for those sources"),
    }
    dest = PACKET / "b004b-extractions.json"
    dest.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    json.loads(dest.read_text(encoding="utf-8"))

    gaps_path = PACKET / "gaps.json"
    gaps = json.loads(gaps_path.read_text(encoding="utf-8"))
    for g in gaps["gaps"]:
        if g["id"] == "B004A-G06":
            g["status"] = ("RESOLVED+RETRACTED 2026-12-08: the Std value exists as a two-line cell "
                           "'480 (18-Zoll Raeder)' / '470 (20-Zoll Raeder)' in g6-de-2026-10 p.3; the batch-3 "
                           "binder grouping missed it; B002's 480-on-18-inch provenance confirmed")
    gaps_path.write_text(json.dumps(gaps, ensure_ascii=False, indent=1), encoding="utf-8")
    print("written + validated:", dest)
    print("B004A-G06 marked resolved")


if __name__ == "__main__":
    main()

