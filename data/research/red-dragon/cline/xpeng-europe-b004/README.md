# DRAGON-XPENG-EUROPE-B004

Continuation of the XPENG Europe lane (B002 primary sources -> B003 coverage + corrections).
Owner work order: OPERATION RED DRAGON B004 (missions B004-A and B004-B), then B005
(OMODA/JAECOO/EXLANTIX EU). Status: PUBLIC_ONLY. UNVERIFIED. RESEARCH_ONLY. No fabrication;
values that cannot be established stay UNKNOWN or are recorded as gaps at field level.

## Method (B004-A)

- Corpus: the 13 sha256-pinned XPENG PDFs from `xpeng-europe-b002/sources.json`. The binaries
  were never committed, so the corpus was restored byte-exactly from the pinned official
  `s-cdn.xpeng.com` URLs and every sha256 was verified before any extraction
  (`b004a-source-manifest.json`: 13/13 verified; PDFs kept local under
  `data/research/captures/red-dragon-b004/`, uncommitted).
- Extraction: pdfplumber 0.11.10 word-level coordinates + vector cell-edge geometry. Row
  bounds come from horizontal edges; the cell structure of every row comes from the internal
  vertical edges present within the row band; every value is bound to the cell containing its
  center. Ambiguous rows are additionally rendered via pypdfium2 and visually inspected at 4x
  (evidence renders committed per source under `evidence-renders/`).
- Key methodological result: the XPENG table layout convention
  (`b004a-table-layout-convention.json`) - merged rows carry no internal vertical borders,
  while row-wide values in bordered rows are printed exactly centered in the middle (Long
  Range) column cell (+/-5.3 pt across all observed instances). This resolves the Feb-2026
  "DC-Ladezeit 20-80% = 10 Min." scope question and is the tool for the X9 chemistry and
  G6/G9 DC-column verifications in batches 2-3.

## Batches

- **Batch 1 (this commit): B004-A / p7plus-de-2026-02** - complete February-2026 German P7+
  variant-column extraction with page/table/row/column references:
  `b004a-p7plus-de-2026-02-variant-columns.json` (37 rows, exact coordinates and cell spans),
  `b004a-source-manifest.json`, `b004a-table-layout-convention.json`,
  `b004a-warranty-tyres-service-scan.json` (P7+ family, 5 editions), `gaps.json`,
  `evidence-renders/p7plus-de-2026-02/`.
- Batch 2 (next): X9 battery-chemistry column visual verification (x9-de-2026-11 +
  x9-at-2026-05) against the B003 addendum corrections.
- Batch 3: G6/G9 ambiguous DC charging-power column verification (g6-de-2026-10,
  g9-de-2026-10, g9-de-2025-10).
- Batch 4: warranty/tyre/service extraction wherever documented for the remaining corpus
  (l03-de-2026-10, p7-no-2024-01, p7-se-2023-05, p7plus-nl-2026-02) + B004-B document
  recovery (pre-facelift G6, G3/G3i, historical G9, G9L EU availability).
- B005 (separate packet): OMODA 5/7/9, JAECOO 5/7/8, EXLANTIX ES/ET European commercial
  configurations; cross-referenced against the existing chery-omoda-jaecoo-eu-b002 packet.

## Scope boundary

Vehicle data tables (prices, dimensions, masses, battery, consumption, charging, per-variant
equipment data with values or availability differences) are extracted with full references.
Cosmetic bullet rows that are identical across all variants are summarized, not transcribed
row-by-row; rows with per-variant differences (e.g. seat materials, rear-seat features,
2nd-row screen, wheel size, paint options) are recorded. No values are invented; nothing is
merged into the ledger from here (ingestion is a separate, owner-gated step).

