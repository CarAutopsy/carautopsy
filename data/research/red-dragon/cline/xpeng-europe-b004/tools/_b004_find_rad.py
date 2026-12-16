import json
from pathlib import Path

base = Path(r"C:\Users\Architekt\Documents\GitHub\Projects\_worktrees\carautopsy\dragon-xpeng-b004\data\research\captures\red-dragon-b004\probe")
words = json.loads((base / "p7plus-de-2026-02.words.json").read_text(encoding="utf-8"))
# find rows containing Radgroesse / Reifen / Felgen on pages 4-12
for pno, ws in words.items():
    if int(pno) < 4:
        continue
    rows = {}
    for w in ws:
        rows.setdefault(round(w["top"] / 4) * 4, []).append(w)
    for top, group in sorted(rows.items()):
        text = " ".join(w["text"] for w in sorted(group, key=lambda x: x["x0"]))
        low = text.lower()
        if any(k in low for k in ("radgr", "reifen", "felge", "bereif", "garantie", "wartung", "service")):
            print(pno, round(top, 1), [(w["text"], round(w["x0"], 1)) for w in sorted(group, key=lambda x: x["x0"])][:16])
