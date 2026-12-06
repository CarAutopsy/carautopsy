# CA-SOV-003 pre-flight record (2026-12-07)

1. PR head verified: local `feat/roadworthy-vehicle-readiness` HEAD = cc211bc (SOVEREIGN II Qwen filing) = pinned baseline cc211bc32425663f6eff606f763287bcf2609ffe. Git status clean (0 modifications). Worktrees: Windows `fg-agent/wt-roadworthy` + `architekt-vm-01:/home/architekt/wt-roadworthy`.
2. PR #280 dependency: fetched `refs/pull/280/head` -> tag `pr280`, HEAD = 8d17c79 "Quarantine receipt-only dependencies in research staging" — matches the pinned SHA exactly. NOT merged, NOT bypassed; treated as an external dependency. No competing evidence authority established.
3. Existing implementation inventory (reused, not reimplemented):
   - Canonical vehicle identity: scripts/eea_archive_ingest.py, scripts/automotive_research_intake.py, scripts/catalog_quality.py
   - Field-level provenance: scripts/eea_archive_ingest.py, scripts/motor_atlas_normalizer.py, scripts/data_bridge_offline_rehearsal.py
   - Quarantine/retraction: scripts/automotive_research_intake.py, scripts/autonomous_pipeline.py, scripts/data_bridge_offline_rehearsal.py
   - Country-pack validation: country-packs/AT/tests/ (incl. test_tesla_model_3.yaml), country-packs/manifest.yaml, sources.yaml
   - TCO input adaptation: scripts/tco_adapter.py FIELD_MAP (line 27) — the adapter gate is the acceptance machinery to bind against
4. CORRECTION (A01): tco_adapter.FIELD_MAP defines input adaptation and computational compatibility only — it does NOT establish independent evidence acceptance. The proposed evidence authority resides in PR #280 @ 8d17c79: engine/field_provenance.py, a fail-closed gate (RETRACTED_EVIDENCE_MANIFEST register; CRITICAL numerical-field regex; required measurement bases homologated_30_min_w / at_statutory_eigengewicht_kg; REQUIRED_BINDING = artifact_ref, artifact_sha256, edition, locator, variant_id, identity_sha256, market, measurement_basis, acceptance_receipt). The resolver binds to this contract as-is; it is not reimplemented, weakened or bypassed. Authoritative acceptance resolution returns DEPENDENCY_BLOCKED whenever that gate is unavailable on the active implementation branch.
5. VERDICT remains FAIL/HOLD until the work order completes; no engine connection, no merges, no publication, zero external research.
