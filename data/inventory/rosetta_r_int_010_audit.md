# R-INT-010 Audit Receipt (XPENG B003 `c9a0615` + MG B001 `a9d9208`)

- B003 source manifest: **12** sources, structure_ok=`True`, sha256-pinned: `['g6-no-2024-01']`, future-dated retrievals: **0**.
- MG B001 sources: **7** sha256-pinned documents, structure_ok=`True`, ledger targets: **8**.
- B002 correction addendum: **13** target-scoped corrections flattened (X9 NCM/110/106.7/DC 542; G6 LR rated 110 kW & 440 Nm; G6 AWD DC 451 kW; G9 DC 445/525 mapping; L03 confirmed), RDX-C05 retraction preserved.
- XPENG G9L: **3** Ultra variants (DE 74.600/79.600/85.600 EUR, AT from 75.600 EUR, 110-kWh-NCM, 270/430 kW, 591/553 km, 540 kW DC), provisional WLTP notice preserved.
- MG B001: **6** observations (MG4 Urban x3 full tech tables, MGS5 EV partial, MG HS PHEV, MG IM5 DE prices) with exact sha256 provenance; nulls stay null.
- Duplicate collisions preserved: **5** (RDX-D01..D05) + **4** document anomalies (RDX-A01..A04); gaps preserved: **9**.
- Expected-value checks: all_ok=`True`; digest scope scan clean (no restricted-scope strings).

| Blob | SHA-256 | Bytes |
|---|---|---:|
| `data/research/red-dragon/cline/xpeng-europe-b003/b002-correction-addendum.json` | `dd7dce268b088861065e7261e8bbdc404e80cfa298dc86cb48f0a01da7cbdcf7` | 9659 |
| `data/research/red-dragon/cline/xpeng-europe-b003/b003-source-manifest.json` | `982ea7427ecb0cf17cd582cde26b241c369ea57b85c3711e379b2ff6091e8440` | 5059 |
| `data/research/red-dragon/cline/xpeng-europe-b003/b003-variant-observations.json` | `909c9b5c06462f6054766ab3ab4c7782afd6240fff9b209ea48f761da92b55cf` | 10773 |
| `data/research/red-dragon/cline/xpeng-europe-b003/duplicate-collision-report.json` | `9545eee8b3cc534167c6d5148f49668eda7ae2c6e8299c203c85ac8ffa7de891` | 2612 |
| `data/research/red-dragon/cline/xpeng-europe-b003/market-coverage-matrix.json` | `fb1f297d586d32a7e9f9c4eef5e226ef6112f523431602ea9fd0c9212563573d` | 3447 |
| `data/research/red-dragon/cline/xpeng-europe-b003/gaps.json` | `b5d897b07eb70e8abd41849af985b703eecf8814976a3661e992e67262d60268` | 2346 |
| `data/research/red-dragon/cline/mg-europe-b001/observations.json` | `e58047e1e00abb9700da0ec0ad130ecab71789bb9029c22dabea4e18a4339ecf` | 5712 |
| `data/research/red-dragon/cline/mg-europe-b001/sources.json` | `60800ff79be0a7b5f5f81085bdd0353883c23aa0e50cda569dc61ecf61686e50` | 2933 |
