import json
from pathlib import Path

import pdfplumber

base = Path(r"C:\Users\Architekt\Documents\GitHub\Projects\_worktrees\carautopsy\dragon-xpeng-b004\data\research\captures\red-dragon-b004")
out = base / "probe" / "p7plus-de-2026-02.pages.txt"
with pdfplumber.open(base / "p7plus-de-2026-02.pdf") as pdf:
    parts = []
    for i, page in enumerate(pdf.pages, 1):
        txt = page.extract_text() or ""
        parts.append(f"===== PAGE {i} =====\n{txt}\n")
out.write_text("\n".join(parts), encoding="utf-8")
print("written", out)
