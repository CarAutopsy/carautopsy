"""B004-A evidence renderer: renders PDF pages and row crops to PNG via pypdfium2.

Usage: python _b004_render.py <pdf_id> [cropset]
Cropsets are defined per document below. Outputs land in
data/research/captures/red-dragon-b004/renders/<pdf_id>/
"""
from __future__ import annotations

import sys
from pathlib import Path

import pypdfium2 as pdfium

ROOT = Path(__file__).resolve().parent
CAP = ROOT / "data/research/captures/red-dragon-b004"

# crops: (page_no_1based, top, bottom, x0, x1, scale, label)
CROPSETS: dict[str, list] = {
    "p7plus-de-2026-02": [
        (3, 28.0, 44.0, 250.0, 745.0, 4, "header-variant-names"),
        (3, 172.0, 200.0, 320.0, 745.0, 4, "zelltyp-batterie-brutto"),
        (3, 270.0, 312.0, 320.0, 745.0, 4, "ac-dc-charging-rows"),
        (2, 118.0, 136.0, 290.0, 745.0, 4, "preis-row"),
        (2, 186.0, 200.0, 290.0, 745.0, 4, "spurweite-row"),
        (2, 238.0, 264.0, 290.0, 745.0, 4, "leergewicht-rows"),
    ],
}


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    pdf_id = sys.argv[1]
    cropset = sys.argv[2] if len(sys.argv) > 2 else pdf_id
    pdf_path = CAP / f"{pdf_id}.pdf"
    out_dir = CAP / "renders" / pdf_id
    out_dir.mkdir(parents=True, exist_ok=True)

    doc = pdfium.PdfDocument(str(pdf_path))
    pages_done = set()
    for page_no, top, bottom, x0, x1, scale, label in CROPSETS[cropset]:
        if page_no not in pages_done:
            page = doc[page_no - 1]
            img = page.render(scale=2).to_pil()
            img.save(out_dir / f"p{page_no:02d}-full-2x.png")
            pages_done.add(page_no)
            print(f"rendered full p.{page_no} at 2x -> {out_dir / f'p{page_no:02d}-full-2x.png'}")
        page = doc[page_no - 1]
        img = page.render(scale=scale).to_pil()
        crop = img.crop((int(x0 * scale), int(top * scale), int(x1 * scale), int(bottom * scale)))
        dest = out_dir / f"p{page_no:02d}-top{top:.0f}-{label}.png"
        crop.save(dest)
        print(f"crop {label}: {crop.size} -> {dest}")
    doc.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
