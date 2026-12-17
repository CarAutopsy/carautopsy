# Europe BEV ledger admission

Research stays in the research directories. Only move a candidate into the inventory after review. The admission script runs before the standard consolidator writes SQLite or JSON. Validate Catalog also compares the proposed ledger to the Git base so hand edits and database-only inserts get checked. A local Git edit can still exist in a working tree. Require the workflow in branch protection for a mandatory GitHub merge check.

## Review sequence

1. Confirm the exact model generation, variant, trim, year, drivetrain and body. Resolve existing aliases and overlapping production periods. Use the existing ID if the configuration already exists. The automatic duplicate check is a conservative comparison of normalized identity fields.
2. Stage one M1 BEV with an explicit applicable_markets array. DE alone or AT alone is valid when supported by the market research. A missing price cannot establish that the other market is unavailable. The reviewer confirms the scope.
3. Record gross or usable battery capacity, peak kW, 30-minute continuous kW, EU curb mass, GVW and combined WLTP. For AT also supply independently supported Austrian own weight. No arithmetic conversion from EU mass. Reference each spec_assertion via spec_provenance. Supply source_id, direct HTTPS source_url, source_kind, source_market, value_status VERIFIED, field and exact value. Use basis 30_MIN and AT_EIGENGEWICHT for those fields. See scripts/ledger_admission.py for the accepted evidence classes.
4. Include one active gross EUR offer per declared market, with source identity, a matching source market and an ISO effective date. Use uvp_gross or separately reviewed bdp_gross. Keep historical and promotional offers in research. Clear outstanding conflicts and holds through evidence review.
5. The reviewer checks the actual documents, field values, market scope and completeness. Record the decision under the config_id in reviews.json with decision APPROVED, reviewer, markets and sha256 from ledger_admission.digest(row). A BDP also requires the market in bdp_approved. This binds review to the entire row. The file is a review record, not a cryptographic signature. Protect it through independent PR review. The script does not authenticate reviewers or download evidence.
6. Rebuild and validate the inventory and relational snapshot together. Run the following from the repository root with the pre-change commit as BASE_SHA.

```sh
python3 scripts/ledger_admission.py --base "$BASE_SHA"
python3 -m unittest discover -s tests -p test_ledger_admission.py -v
```

The smoke check calls the real country engine with draft packs allowed. It gives no publication or statutory approval. Scope is the M1 BEV intake path. Other declared powertrains retain their existing process. Previously held research may receive evidence without being promoted. A comparison against main treats all 37 Europe II rows as additions while they are absent there. Keep them out of a main-ledger change until individually admitted. Do not copy the full research branch into main.

## SQLite scope

The gate checks database integrity, foreign keys, the entire ID set, key table counts and detailed projections for B002 and newly admitted rows. Older field discrepancies outside this group still need separate evidence review. Direct research identifier hints remain in JSON until normalized and cleared for linkage. Historical ingestion run summaries remain historical.
