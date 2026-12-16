import json
from pathlib import Path

p = Path(r"C:\Users\Architekt\Documents\GitHub\Projects\_worktrees\carautopsy\dragon-xpeng-b004\data\research\captures\red-dragon-b004\probe\bind-p7plus-de-2026-02-p3.json")
doc = json.loads(p.read_text(encoding="utf-8"))
WANT = ("Zellentyp", "Batteriekapazit", "Ladeanschluss", "Ladetechnik", "AC-Ladeleistung",
        "AC-Ladezeit", "DC-Schnellladeleistung", "DC-Ladezeit", "V2L", "Luftwiderstand",
        "Hochstgeschwindigkeit", "Höchstgeschwindigkeit", "Bremssystem")
for row in doc["rows"]:
    if any(k in row["label"] for k in WANT):
        print(row["band"], row["label"], "| internal_v:", row["internal_v"])
        for v in row["values"]:
            print("   ", v)
