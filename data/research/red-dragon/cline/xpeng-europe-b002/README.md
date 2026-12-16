# DRAGON-XPENG-EUROPE-B002-PRIMARY-SOURCES

Primary-source recovery for XPENG technical specifications, replacing the all-null #297 coverage matrix.

13 official XPENG documents (8 owner-locator brochures + 5 older-generation/earlier-edition documents found via CDN search), all sha256-pinned, text-extracted with pdfjs-dist, with coordinate-based column reconstruction for merged-cell tables.

Files:
- sources.json - all 13 documents: URL, sha256, bytes, pages, language, market, currency, VAT basis, edition label, provisional-homologation warnings
- variant-specs-g6-g9.json - G6 (3 variants), G9 new (3), G9 Oct-2025 historical (3)
- variant-specs-p7plus.json - P7+ across 5 editions (DE/AT Oct-2026, AT Jul-2026, DE Feb-2026, NL Feb-2026)
- variant-specs-x9-l03.json - X9 DE Nov + X9 AT May (H93aEVR, tba fields preserved), L03 5 variants incl. PowerX EREV
- variant-specs-p7-legacy.json - original P7 (NO 2024-01, SE 2023-05, Wing Edition)
- contradictions.json - 12 edition contradictions (recorded, not silently resolved) + 4 internal inconsistencies + all provisional-homologation warnings preserved verbatim
- cross-reference.json - ASTRA CH corpus: 0 XPENG rows (negative); KBA AT/DE corpus: 0 XPENG rows (negative); +1000 EUR AT price delta pattern; G9L configurator + manuals = JS-gated gaps

Key differentiations preserved per owner instruction: gross vs net battery (e.g. G6 68.5/67.8; L03 58.2/57.6; P7 86.2/82.7), rated vs peak power (G6 185/110 kW; P7+ 180/100 kW; X9 AWD 370/150 kW; L03 AWD 317/122.9 kW), mass definitions (Leergewicht with/without AHK vs Bruttomasse vs Zuladung), provisional warnings for P7+ (all editions), X9 AT, L03, legacy P7 NO.

No fabricated fields. No merges. Research only.