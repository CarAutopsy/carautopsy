# TERMINUS B012-R1 — Final Decision Synchronization (COMPLETE)

- Operation: TERMINUS B012-R1 — FINAL DECISION SYNCHRONIZATION
- Agent: FreeBUF
- Start HEAD: `8b6abc27198ec387a1534a07d05b26f1325703ab`; start tree: `c40fa8982231e60d5480d04d1734b6786af185f6`
- Previous database reference: `d5fb8d31e25927d8f5f24462c081439fb3fc4e1e`
- Corrective database reference: `2509e0d1a3cfb4868ae269d6069b2120a7ff02b4` (tree `8cd5d54c782688be2a23df39d327ec7e0e1fdd9e`), published on `fix/rosetta-europe-ii-terminus-b001`.
- **Digest revalidation: COMPLETE.** 48 configurations rechecked; 44 unchanged; 4 changed. 14 stale decisions found and repaired/reclassified; 0 stale digests remain.
- Decision counts (no automatic approvals): READY 72; CONDITIONAL 24; MISSING_EVIDENCE 10; RESEARCH_ONLY 3; DUPLICATE_OBSERVATION 2; ALREADY_RESOLVED 1; production admission ready 0.
- Proposed final row digests recalculated: 19; affected by corrective row changes: 0.

## Corrective row diffs

- `tesla.model-3.highland.long-range-rwd.bev`: `16f3b6f388b4a75b72bdd9ae7222721bc7891ec6324567feafad0fb24d509548` -> `19c57407dec9c5963f8dd73776467dfa9c1b798bf89e0f7600d6b97bc967cc53`; fields cleared: `specs.at_own_weight_kg`, `specs.gross_vehicle_weight_kg`, `specs.wltp_consumption_kwh_100km`; quarantine notice added: TERMINUS-B011-STATUTORY-BOUNDARY; market observations changed: no; identifier fields changed: no.
- `tesla.model-3.highland.performance.bev`: `f9d1ac8726e44a3b02ae790a273624affa1357b995c2c8aff608d7bb1d007aa1` -> `c59b814064c1c79777ae456949b57821812375c096952d91e01a241cdaa91e8b`; fields cleared: `specs.at_own_weight_kg`, `specs.gross_vehicle_weight_kg`, `specs.wltp_consumption_kwh_100km`; quarantine notice added: TERMINUS-B011-STATUTORY-BOUNDARY; market observations changed: no; identifier fields changed: no.
- `tesla.model-3.highland.standard-rwd.bev`: `f4ee034c5be9b49d4fb1c54a35cbada8f4ef9e702d83f3149555f56225c56283` -> `9b5d5d12681c5eb9498449c31e0d428fe800b4b68e3827a2c00091ac8d53eb7a`; fields cleared: `specs.at_own_weight_kg`, `specs.gross_vehicle_weight_kg`; quarantine notice added: TERMINUS-B011-STATUTORY-BOUNDARY; market observations changed: no; identifier fields changed: no.
- `xpeng.g9l.standard.rwd.my2026.bev`: `06d4b7f90d05b1506bf0c15387fcd4960689da8a4f50eb12717e19425776e41d` -> `274089b4fc19a7d2ff01f455ab8fed2d30aadd616d2688ae258ba94432803027`; fields cleared: `specs.at_own_weight_kg`, `specs.electric_continuous_power_kw`, `specs.gross_vehicle_weight_kg`, `specs.wltp_consumption_kwh_100km`, `specs.wltp_range_km`; quarantine notice added: TERMINUS-B011-STATUTORY-BOUNDARY; spec assertions dropped: 2; market observations changed: no; identifier fields changed: no.

## Reclassified stale decisions

- `ID-G9L-QUARANTINE` (`xpeng.g9l.standard.rwd.my2026.bev`): READY_FOR_OWNER_DECISION -> READY_FOR_OWNER_DECISION — RECLASSIFIED_READY_QUARANTINE_PRESERVATION_CONFIRMED (approval PENDING, no automatic approval).
- `ID-G9L-OBS-1152` (`xpeng.g9l.standard.rwd.my2026.bev`): READY_FOR_OWNER_DECISION -> READY_FOR_OWNER_DECISION — RECLASSIFIED_READY_PRICE_CLASSIFICATION_OBSERVATION_UNCHANGED (approval PENDING, no automatic approval).
- `TECH-TESLA-STANDARD-RWD-AT_OWN_WEIGHT_KG` (`tesla.model-3.highland.standard-rwd.bev`): MISSING_EVIDENCE -> MISSING_EVIDENCE — RECLASSIFIED_MISSING_EVIDENCE_CONFIRMED_CORRECTIVE_VALUES_CLEARED (approval PENDING, no automatic approval).
- `TECH-TESLA-STANDARD-RWD-GROSS_VEHICLE_WEIGHT_KG` (`tesla.model-3.highland.standard-rwd.bev`): MISSING_EVIDENCE -> MISSING_EVIDENCE — RECLASSIFIED_MISSING_EVIDENCE_CONFIRMED_CORRECTIVE_VALUES_CLEARED (approval PENDING, no automatic approval).
- `TECH-TESLA-LONG-RANGE-RWD-WLTP_CONSUMPTION_KWH_100KM` (`tesla.model-3.highland.long-range-rwd.bev`): MISSING_EVIDENCE -> MISSING_EVIDENCE — RECLASSIFIED_MISSING_EVIDENCE_CONFIRMED_CORRECTIVE_VALUES_CLEARED (approval PENDING, no automatic approval).
- `TECH-TESLA-LONG-RANGE-RWD-AT_OWN_WEIGHT_KG` (`tesla.model-3.highland.long-range-rwd.bev`): MISSING_EVIDENCE -> MISSING_EVIDENCE — RECLASSIFIED_MISSING_EVIDENCE_CONFIRMED_CORRECTIVE_VALUES_CLEARED (approval PENDING, no automatic approval).
- `TECH-TESLA-LONG-RANGE-RWD-GROSS_VEHICLE_WEIGHT_KG` (`tesla.model-3.highland.long-range-rwd.bev`): MISSING_EVIDENCE -> MISSING_EVIDENCE — RECLASSIFIED_MISSING_EVIDENCE_CONFIRMED_CORRECTIVE_VALUES_CLEARED (approval PENDING, no automatic approval).
- `TECH-TESLA-PERFORMANCE-WLTP_CONSUMPTION_KWH_100KM` (`tesla.model-3.highland.performance.bev`): MISSING_EVIDENCE -> MISSING_EVIDENCE — RECLASSIFIED_MISSING_EVIDENCE_CONFIRMED_CORRECTIVE_VALUES_CLEARED (approval PENDING, no automatic approval).
- `TECH-TESLA-PERFORMANCE-AT_OWN_WEIGHT_KG` (`tesla.model-3.highland.performance.bev`): MISSING_EVIDENCE -> MISSING_EVIDENCE — RECLASSIFIED_MISSING_EVIDENCE_CONFIRMED_CORRECTIVE_VALUES_CLEARED (approval PENDING, no automatic approval).
- `TECH-TESLA-PERFORMANCE-GROSS_VEHICLE_WEIGHT_KG` (`tesla.model-3.highland.performance.bev`): MISSING_EVIDENCE -> MISSING_EVIDENCE — RECLASSIFIED_MISSING_EVIDENCE_CONFIRMED_CORRECTIVE_VALUES_CLEARED (approval PENDING, no automatic approval).
- `TECH-G9L-CONTINUOUS-POWER` (`xpeng.g9l.standard.rwd.my2026.bev`): READY_FOR_OWNER_DECISION -> READY_FOR_OWNER_DECISION — RECLASSIFIED_READY_TECHNICAL_VALUE_CORRECTION_ON_NULLED_ROW (approval PENDING, no automatic approval).
- `TECH-G9L-WLTP-CONSUMPTION` (`xpeng.g9l.standard.rwd.my2026.bev`): READY_FOR_OWNER_DECISION -> READY_FOR_OWNER_DECISION — RECLASSIFIED_READY_TECHNICAL_VALUE_CORRECTION_ON_NULLED_ROW (approval PENDING, no automatic approval).
- `TECH-G9L-AT-OWN-WEIGHT` (`xpeng.g9l.standard.rwd.my2026.bev`): CONDITIONAL_DECISION -> CONDITIONAL_DECISION — RECLASSIFIED_CONDITIONAL_OEM_LEERGEICHT_ONLY_ON_NULLED_ROW (approval PENDING, no automatic approval).
- `TECH-G9L-GVW` (`xpeng.g9l.standard.rwd.my2026.bev`): READY_FOR_OWNER_DECISION -> READY_FOR_OWNER_DECISION — RECLASSIFIED_READY_TECHNICAL_VALUE_CORRECTION_ON_NULLED_ROW (approval PENDING, no automatic approval).

## Draft reconciliation

- FreeBUF original drafts: **8**; OpenCode original drafts: **19**.
- Duplicate drafts: **9** OpenCode confirmed drafts (7 exact one-to-one pairs + 2 smart document-family drafts matching 1 combined FreeBUF smart draft).
- Unique request groups: **19** = **9 confirmed** + **10 conditional**.
- Duplicate requested vehicles: 3 smart #5 IDs in draft bodies; 6 in full requirement-register target sets. Draft defect: `EXT-REQ-SMART-IDENTITY-AT` text lists only 2 variants while register has 5 targets (missing Pro, Premium, Brabus).
- Not required if market absence accepted: 3 conditional non-offer drafts / 6 variant targets (Lucid Gravity, Renault R4 Advance, Hyundai Inster Trend 42, Trend 49, Lounge 49, Prime 49).
- Consolidated private acquisition index: `C:/Users/Architekt/Documents/GitHub/Projects/_b002_cache/archive/private/TERMINUS-B012-R1-CONSOLIDATED-ACQUISITION-INDEX.md` — SHA-256 `9d80294e4da8bd122ed505399c9935e2bde5a8da82c383e4d68e342f9fd29f15` (outside Git; not published).
- Public structured artifacts: `corrective_revalidation.json`, `draft_reconciliation.json`, updated owner JSON/Markdown, updated digest reconciliation.

## Constraints confirmed

- No production SQLite or inventory modification; no admission rule changes; no approvals; no merge.
- No emails sent; no external forms submitted; no additional external vehicle research; OpenCode worktree not modified.
- No private correspondence or restricted source bytes published to GitHub.

