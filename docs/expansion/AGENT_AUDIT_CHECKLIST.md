# Agent audit checklist: new market or region (#387)

Reviewers (Kilo, Cline, Codex, paid reviewers) use this list for every PR that adds or changes a market, a region or market data. Answer each line with PASS / FAIL / N/A and the evidence (command output, file:line). AGENTS.md still applies.

## A. Nothing existing changes
- [ ] AT/DE golden vectors unchanged (`pytest tests/test_*adapter*.py`).
- [ ] `python scripts/shadow_verify.py --gateway … --web …` passes (FIRST-03 = 30,464.04, inventory pin).
- [ ] The 34 first-drive journeys pass.
- [ ] Config count, 0 IDs lost, Tesla = 26 (or the PR states and explains a change).

## B. Pack correctness
- [ ] Every rule has a source URL, retrieval date and `status` (`draft_unverified` until the owner approves).
- [ ] The pack's currency matches the market; amounts are in minor units.
- [ ] Rounding follows the statute (cite the paragraph), with a golden vector that tests the rounding edge.
- [ ] Fail-closed: a missing input or uncovered region is refused, never treated as 0.

## C. Data
- [ ] Prices: the gross/list basis matches the market rule (EU incl. VAT; US/CA MSRP before sales tax; PH SRP incl. VAT). Promo, dealer, stock and after-bonus prices are never a list price.
- [ ] Every value has source, date, confidence and needs_research.
- [ ] Bulk sources are listed with their licence in `SOURCE_PERMISSION_MANIFEST.md`.
- [ ] Units: canonical metric is stored; any conversion is shown with the original figure.

## D. Scope and safety
- [ ] No secrets, tokens or personal data in the diff.
- [ ] No location data stored or sent without consent.
- [ ] The market stays `draft` unless the owner promoted it in writing.
- [ ] No status documents (CURRENT_STATE / NEXT_ACTIONS are retired).

## Verdict
APPROVE only if A–D have no FAIL. Bind the verdict to the exact head SHA.
