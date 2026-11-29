# Next Actions

**Last reconciled:** 2026-11-29  
**Authoritative sequence:** [ROADMAP.md](ROADMAP.md)

## Immediate

1. PR #144 is closed without merge; overlapping scope landed in #145. [STATIC_READ]
2. Reconcile stale project state and session handover with merged `main` at
   `245f8fd`. **DONE 2026-11-22** — see
   `.carautopsy/sessions/CARAUTOPSY-SESSION-OPENCODE-20261122-0502-001.md`. [TRACE_EXECUTION]
3. Issue #47 is closed: owner PASS at reviewed PR #43 head `492390abec21ea268b22829f1017242d9b930121`. [STATIC_READ]
4. Complete the owner security review for issue #37 against the integrated retrieval/orchestration implementation. Obtain and record cross-review from the designated independent cross-review services already in use, including findings, disagreements, unresolved risks, and residual limitations.
5. Review and approve each proposed exact OEM source hostname, URL, source relevance, and automated-access terms before adding any entry to the owner-controlled manifest.
6. Select the next engineering workstream: enrich the sparse EEA-sourced
   variants (the P1 refresh backlog) or continue with owner acceptance reviews.
   [OWNER_DECISION]
7. Resolve all findings and run the full validation suite, catalog validation, module compilation, and Repository Audit on the exact final SHA.
8. Keep retrieval paused until review criteria are complete and the owner explicitly authorizes activation.

## Implemented on main

- Source retrieval and policy helpers enforce exact owner-controlled host/URL scope, fail-closed robots/terms checks, DNS-pinned HTTPS, bounded responses, and safe diagnostics.
- URL validation rejects malformed/nested encodings and placeholder identifiers; diagnostics redact credentials, query values and fragments.
- Retrieval uses a monotonic total deadline across policy callback, DNS, TCP, TLS and HTTP reads.
- HTML, plain-text, and PDF extraction is bounded; raw source bytes are not persisted in candidate evidence or durable diagnostics.
- Claim-level evidence bindings require exact quoted spans and structured locators. This proves traceability to supplied source text, not semantic relevance or factual truth.
- The runtime path preflights policy/evidence across main, Hive state, and open proposal queue snapshots before proposal checkout/state overlay.
- Deterministic candidate/identity/evidence validation runs before either independent research auditor. Both auditors receive the same bounded prompt/evidence bundle and must return an exact standalone PASS token.
- Subprocess tests cover policy/retrieval failure without durable mutation, retry recovery, abrupt process interruption, and cross-process state reconciliation.
- Full TCO mode leaves the Hive research queue untouched; provider smoke-test routing remains separate.
- Offline catalog quality and bulk-ingestion tooling landed on main (#140, #141, #145): canonical normalization, duplicate/conflict detection, completeness metrics, refresh planning, evidence harvesting and branch-scoped staging. Nothing writes `catalog/variants/` or opens a socket. [STATIC_READ]
- 120 catalog records are on main from owner-approved batches 001/002 plus EEA evidence; 114 of 154 2018 AT sample rows are identity/price resolved and already present, so repeated ingestion is idempotent with zero writes. [STATIC_READ]
 
## Required verification

- Full Python unit suite and catalog validation.
- Catalog quality report on the exact final SHA (`python scripts/catalog_quality.py --report <temp> --now <fixed>`), recording variant count, structural errors, blocking findings and completeness. The 2026-11-22 reading at HEAD `245f8fd` is 120 / 0 / 0 / 0.2633. [TRACE_EXECUTION]
- Recursive compilation of scripts and tests.
- Repository Audit and relevant GitHub Actions checks on the exact final SHA.
- Owner security review for #37; #47 owner audit is closed.
- Designated independent cross-review for #37 (CodeRabbit/Qodo/ChatGPT/Perplexity), with findings/disagreements/residual risks recorded.
- Owner review of every source manifest entry and automated-access terms.

## Do not do yet

- Do not populate `data-connectors/approved-source-hosts.json`.
- Do not set `VERIFIED_RETRIEVAL_AVAILABLE = True` or remove `HIVE_RESEARCH_PAUSED`.
- Do not perform live OEM retrieval or paid provider calls.
- Do not dispatch or automatically retry the queued vehicle research entries.
- Do not treat previous failed candidate records as verified data.
- Do not confuse the designated independent security cross-review with the two independent vendor PASS verdicts required for each candidate.
- Do not treat the 120 catalog records, or their completeness score, as verified vehicle data; most EEA-sourced records still have P1 critical-field gaps. [OWNER_DECISION]
- Do not dispatch, promote or catalog-write staging output from `scripts/ingest_bulk_catalog.py` without a separate owner-approved batch PR. [OWNER_DECISION]

## Backlog checkpoint (2026-11-25)

Prioritize #37, #86, #114, #119, #129 and #136. #118/#121/#133 are closed without merge, so their old merge instructions are not actionable. #129 repair #168 needs tests and review. #86 crawler-only runs are observed (run `44760479159`, proposal `sha256:842fb878…`); the open item is the owner's apply-path scope decision, not another scheduler. Copilot is retired; active roster CodeRabbit/Qodo/ChatGPT/Perplexity and `OPEN_OWNER_DECISION_PROVIDER_ROSTER` for any fifth service; no new review requests or spend. No activation or test execution claimed here.

## Evidence-backed closure preparation (after this PR merges)

- **#136**: CLOSE_CANDIDATE — #118/#121/#133/#144 are closed without merge, #47 is closed with owner PASS, #85 reviewed head differs from merge SHA, and the #118 diff added 11 test methods (not 59). This PR supplies the corrected documentation; owner closes after merge.
- **#119**: CLOSE_CANDIDATE — conditioned on owner acceptance of the #118 disposition and linkage of crawler-only run `44760479159` / proposal `sha256:842fb878…`. PR #168 is tracked separately for publication-path safety.
- **#129**: CLOSE_WITH_FOLLOWUP only after repaired #168 merges and independent review at its final head.
- **#37 / #86 / #114**: remain OPEN — owner review/replacement-roster decisions, apply-path scope, and runtime/Phase-4 proof are not supplied by documentation.
