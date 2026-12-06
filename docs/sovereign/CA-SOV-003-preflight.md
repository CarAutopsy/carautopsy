# CA-SOV-003 pre-flight record (2026-12-07)

1. PR head verified: local `feat/roadworthy-vehicle-readiness` HEAD = cc211bc (SOVEREIGN II Qwen filing) = pinned baseline cc211bc32425663f6eff606f763287bcf2609ffe. Git status clean (0 modifications). Worktrees: Windows `fg-agent/wt-roadworthy` + `architekt-vm-01:/home/architekt/wt-roadworthy`.
2. PR #280 dependency: fetched `refs/pull/280/head` -> tag `pr280`, HEAD = 8d17c79 "Quarantine receipt-only dependencies in research staging" — matches the pinned SHA exactly. NOT merged, NOT bypassed; treated as an external dependency. No competing evidence authority established.
3. Existing implementation inventory (reused, not reimplemented):
   - Canonical vehicle identity: scripts/eea_archive_ingest.py, scripts/automotive_research_intake.py, scripts/catalog_quality.py
   - Field-level provenance: scripts/eea_archive_ingest.py, scripts/motor_atlas_normalizer.py, scripts/data_bridge_offline_rehearsal.py
   - Quarantine/retraction: scripts/automotive_research_intake.py, scripts/autonomous_pipeline.py, scripts/data_bridge_offline_rehearsal.py
   - Country-pack validation: country-packs/AT/tests/ (incl. test_tesla_model_3.yaml), country-packs/manifest.yaml, sources.yaml
   - TCO input adaptation: scripts/tco_adapter.py FIELD_MAP (line 27) — the adapter gate is the acceptance machinery to bind against
4. Open implementation queue (exact-head corrections pending): SOV-001..SOV-005 resolver hardening (conditional-vs-accepted classes, null/invalid/conflict states, canonical identity dedupe via the found identity contract, array-aware traversal fixture tesla.model-y.hinterradantrieb.rwd offers.0.list_price_minor=3999000, full 64-char hashes + integrity binding + retrieved/extracted/composed/audited timestamp separation), corpus reconciliation contract (atlas 541-vs-542 reconciliation via b001 correction addenda, FIRST100 supersession schema, GL/FOUNDRY numerical inspection, financial observation extraction), engine-consumed vs mapped distinction, and the mandated adversarial tests. Qwen-Max will review actual source code and committed artifacts (file-reading session), not a prompt summary.
5. VERDICT remains FAIL/HOLD until the work order completes; no engine connection, no merges, no publication, zero external research.
