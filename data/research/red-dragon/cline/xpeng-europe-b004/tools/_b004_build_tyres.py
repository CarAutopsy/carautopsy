"""Build b004a-warranty-tyres-service-findings.json (batch 4) + update gaps.json."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PACKET = ROOT / "data/research/red-dragon/cline/xpeng-europe-b004"

doc = {
    "schema_version": "dragon-xpeng-b004a-warranty-tyres-service-findings-1",
    "packet": "DRAGON-XPENG-EUROPE-B004-A",
    "batch": 4,
    "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "mission": "extract missing warranty, tyre and service interval information wherever explicitly documented",
    "headline": ("NO warranty terms and NO service intervals are documented anywhere in the 13-document "
                 "corpus (keyword scan across all scanned documents: 0 hits for warranty and service/"
                 "interval vocabulary). The only tyre/wheel data in the corpus is recorded below."),
    "tyre_wheel_findings": [
        {"source": "p7plus-de-2026-02", "page": 7, "row": "Radgroesse @ top 297.7",
         "values": {"RWD Standard Range": "19 Zoll", "RWD Long Range": "20 Zoll", "AWD Performance": "20 Zoll"},
         "coordinates": "19@334-345 / 20@516-530 / 20@707-722 against column centers 339.6/523.1/714.5",
         "note": ("2026-11 editions print the same values with Long+Perf as one merged 20-inch cell "
                  "(20@616-630, merged center 623); no tyre size/designation printed")},
        {"source": "l03-de-2026-10", "page": 4, "section": "Optionen",
         "rows": [
             {"row": ("Dekorative Bremssattel-Abdeckung vorne (Gelb) + Dekorative Bremssattel-Abdeckung "
                      "hinten (PT-Gelb) + 20-Zoll-Felgen + Markenreifen"),
              "availability": {"L03 AWD Performance Ultra": "standard (bullet at x=451)",
                               "all other variants": "not available (- at 250/312/375/532)"},
              "evidence": ("option row bullets top 352.2: -@250 -@312 -@375 BUL@451 -@532; option group "
                           "header 'L03 AWD Performance Ultra' at top 339.3")},
             {"row": ("Black Edition: alle Elemente in Schwarz - Lackierung Midnight Black, "
                      "Bremssattel-Abdeckungen vorne + hinten, Tuergriffe vorne + hinten + "
                      "20-Zoll-Felgen - Design B + Markenreifen"),
              "availability": {"L03 AWD Performance Ultra": "optional 1.200 EUR (o@440, 1200@446)",
                               "all other variants": "not available"},
              "evidence": "row bullets top 419.0; wheel design explicitly named 'Design B'"},
         ],
         "note": ("the L03 sheet names 'Markenreifen' (branded tyres) without a brand and '20-Zoll-Felgen' "
                  "in two designs (Design B on Black Edition); no tyre size printed; TPMS standard on all "
                  "five L03 variants (p.4 top 109.8)")},
        {"source": "p7-no-2024-01", "page": 11, "footnote": 8,
         "text": ("Bremselengden paa 33m er minimum lengde testet med 19-tommer Michelin felger. "
                  "Bremselengden kommer fra XPENG Laboratoriet..."),
         "finding": "19-inch Michelin wheels/tyres named as the braking-distance test configuration (P7 NO 2024)"},
        {"source": "p7-se-2023-05", "page": 1, "footnote": 8,
         "text": ("Bromsstraeckan paa 33 m aer det minsta antalet som testats med 19 tum Michelin-daeck. "
                  "Uppgifterna kommer fraan XPENG testl..."),
         "finding": "19-inch Michelin tyres named as the braking-distance test configuration (P7 SE 2023)"},
    ],
    "warranty_findings": [],
    "service_findings": [],
    "gaps": ["see gaps.json B004A-G01/G02/G03"],
}

gaps_path = PACKET / "gaps.json"
gaps = json.loads(gaps_path.read_text(encoding="utf-8"))
gaps["gaps"].append({
    "id": "B004A-G06", "area": "range_provenance", "model_family": "G6 (g6-de-2026-10)",
    "missing": ["Standard Range WLTP combined range value in the 2026-10 DE edition"],
    "reason": ("the Reichweite row on p.3 prints only 525 (Long) and 510 (Perf); no Std value at x~334; "
               "B003's wall-to-wall arithmetic used 'G6 Std 480 km' - re-check the 480 provenance "
               "(g6-no-2024-01 candidate) before ledger ingestion"),
})
gaps_path.write_text(json.dumps(gaps, ensure_ascii=False, indent=1), encoding="utf-8")

dest = PACKET / "b004a-warranty-tyres-service-findings.json"
dest.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
json.loads(dest.read_text(encoding="utf-8"))
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
print("written + validated:", dest)

