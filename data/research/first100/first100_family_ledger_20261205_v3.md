# first100_family_ledger_20261205_v3

Supersedes `first100_family_ledger_20261205_v2.json` **by pointer only** (v2 file retained unchanged; v2 LF SHA-256 `7728b8dbf855ecdac86f5b806a065625bcc582894c0eb06fa508701302a18e59`).

## Why v3 exists — G18 Top-100 European BEVs roster fill (nexus #208)

Chore: if nexus #208 (G18-TOP-100-EUROPEAN-BEVS) carries a ranked list with a stated basis (sales year, market, source), register it as a **separate ranking source** — never as `target_rank`, never overwriting a published rank.

Outcome: **#208 is marked `External audit scope: LOCAL_ONLY`**, so its payload was **not read** (privacy rule). It is registered in the new top-level `ranking_sources` block as `held_local_only`, by locator + payload SHA-256 only:

- pinned commit `51481c6cc020e87e46ce2a9cef013f0c459723ae`
- locator `inbox/other/2026-12-05/NX-20261205-b6e364cf-fb0d-40b3-b97a-6c7c92ad254e.md`
- payload SHA-256 `fa2c62f335e4c0c7b47f63d7b215a618c521b8ecc91d29aa4178c8e399139bc4` (as recorded on the issue; not re-verified — payload not read)

Whether #208 contains a ranked list with a stated basis is not assessable externally. Roster fill from this source is reserved to the authorized local lanes (owner note on #208: Codex/Kilo verify the pinned SHA-256 and parse locally).

## Roster rank state (unchanged)

- rank 1 and ranks 3–23: published as FIRST100 `priority_rank` anchors (JSON `evidence_policy.roster_provenance.published_rank_anchors`): rank 1 nexus #143 (S007); 3–10 nexus #137 (S003); 11–13 nexus #139 (S004); 14–18 nexus #141 (S005); 19–23 nexus #142 (S006)
- `europe_fy2025_sales_rank_s017` (nexus #191, 12 families) is a separate Europe FY2025 sales-rank field, not the roster rank basis
- rank 2 and ranks 24–100: UNKNOWN
- no `target_rank` value and no published rank was modified by this ledger version.

## Stacked work

The intake backlog triage (nexus #16–#134) is built on top of this branch and records its DIGEST observations — the public Autobahn A01 Europe FY2024 top-10 ranking (nexus #65, added as a second ranking source) and the Peugeot E-3008 peak-power enrichment (nexus #93) — into this same ledger version. See the stacked triage PR.
