# Current Project Session

**Latest full handover:** `.carautopsy/sessions/CARAUTOPSY-SESSION-OPENCODE-20261130-1612-001.md`

**Repository:** CarAutopsy/carautopsy  
**Commit SHA:** `7ff010d202e6399e6114ae5004e6edae5f3494fb` (base `origin/main`; REST-confirmed at reconciliation). [TRACE_EXECUTION]  
**Branch:** `docs/opencode-state-reconcile-20261130` (draft PR branch; no push to `main`). [TRACE_EXECUTION]  
**Open PRs:** [TRACE_EXECUTION] Refreshed via REST (no GraphQL) at 2026-11-30T16:19:54Z; exact open-PR head SHAs are recorded here only.
- #178 `8147161ff1ec5126de5f051b03563b0a5fa25d56` — fix(staging): specification-input adapter.
- #183 `ed11e6bd07acaec7f7251b092627fc4ae6dff80b` — docs: Austrian tax-pack evidence intake structure.
- #185 `05f228378d846258d09ba0e35c04f24053f4fe98` — docs: per-item evidence requests E01–E23.
- #186 `fe612bf1fddf30c7f8007bc4a5d0f34e3d12271a` — docs: Austrian tax-pack source map E01–E23 (updated from `f15cd98c…`).
- This reconciliation's own draft PR is additional to the REST list above and is reported by number and head SHA in the PR handoff. [TRACE_EXECUTION]

**Active task:** `CA-DOCS-RECON-20261130` — reconcile state docs with GitHub reality via REST. [OWNER_DECISION]  
**Status:** COMPLETE for the documentation task; no merge or activation performed. [TRACE_EXECUTION]  
**Next action:** Owner reviews the draft reconciliation PR and the Austrian tax-pack evidence path. #37 and #114 remain PARKED; no further status, consolidation or decision-package documents for them until the owner un-parks them. [OWNER_DECISION]  
**Owner GO required:** true for merge, verification, activation or any new document for parked issues. [OWNER_DECISION]  
**Note:** TCO figures remain withheld because `autopsies.json` envelope is engine `0.4.0` / `AT@1.0.0` / generated `2026-11-10`, while `tco-contract.json` requires engine `0.5.0` and max age 7 days. [STATIC_READ] No tests, CI checks, provider calls, credential access, code/catalog/pack/gate/host changes or merges were performed by this task. Tax-pack evidence retrieval work orders CA-ATTAX-EVIDENCE-20261130 and -B were executed under separate per-work-order owner GOs, not by this reconciliation. [OWNER_DECISION]
