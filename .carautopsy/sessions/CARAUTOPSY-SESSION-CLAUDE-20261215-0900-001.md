# Handover — Claude, 2026-12-15 (morning)

Base branch: `feat/first-drive-web-restoration` @ `978d8f82` (merge of #411).
Owner app: shadow stack on gateway 8792 / web 3092, from `_worktrees/carautopsy/app-base` at `978d8f82`. `shadow_verify` result: ALL CHECKS PASSED.
Selector: 406 configs, 3 blocked, 12 with an AT BDP price.

## Merged since 2026-12-14 (each after an independent Kilo `openai/gpt-5.6-sol` review at the exact head)

| PR | What |
|---|---|
| #396 | R-INT-037: 31 duplicate groups folded (final; the PR title says 32, one ID. Polo group was removed in review); about 115 model years added |
| #397 | R-INT-038: 218 vetted agent-research fills |
| #398 | ROSETTA first master load: `data/master/rosetta_cars.csv`, master DB (not committed), opt-in `CARAUTOPSY_SELECTOR_SOURCE=rosetta` |
| #399 | R-INT-039: 6 derived drivetrains; 3 non-BEV powertrains corrected |
| #400 | ROSETTA used section (46 used rows); model-year span passthrough |
| #401 | R-INT-040: Fiat 600e FWD; Dacia Duster MHEV out of BEV |
| #402 | Web: single theme picker (the hero animation from this PR was later removed in #410) |
| #403 | R-INT-041: one Skoda Enyaq duplicate folded; wrong 338 kW cleared on Tesla LR pre-Highland / pre-Juniper |
| #404 | Web: hero spacing (superseded by #410) |
| #406 | R-INT-042: 20 sourced drivetrains (final; title says 22, 2 Abarth Turismo rows removed in review) + 7 official AT prices |
| #407 | R-INT-043: 12 official AT prices (final; title says 14, Peugeot 208 GT Plus and one XPeng row removed in review) |
| #408 | Web: BDP badge + accessible tooltip in the price box |
| #409 | R-INT-044: BYD Atto 2 = FWD (official BYD; owner decision 2026-12-15) |
| #410 | Web: HeroAutopsy animation removed; LED-strip glow on `.win` panels |
| #411 | R-INT-045: BDP. No live AT list/ab price → DE (else IT) price by the same selection as the AT prefill (`Gateway.price_refs`); an ambiguous case gets no BDP. Owner decision 2026-12-15 |

## Owner decisions recorded (2026-12-14/15)

- ROSETTA keeps used/historical BEVs in a separate `section=used`. A used price is never a current prefill.
- The BYD Atto 2 is FWD.
- BDP fallback: AT price falls back to the DE list price, else IT, labelled "BDP" with a tooltip. A real AT price always wins.
- The hero car animation is rejected. Panels get an LED glow instead.

## Open / next (in order)

1. **Copied trim prices** (Freebuff audit `audit_prices.csv`): one AT starting price is copied to many trims.
   - Ford Explorer EV: €41,200 on 8 trims.
   - Skoda Enyaq: €44,780 on 13 trims. Skoda Elroq: €37,780 on 8 trims.
   - DS N°7: €47,700 on 4 variants.
   - Kia EV6 84 AWD Air is cheaper than the 62.9 RWD.

   Next: run Freebuff chore D (fix proposals), then a small R-INT-046 PR. Never invent a price; relabel a model-level starting price as `ab_model` or replace it with the trim's own official price.
2. **Spec plausibility** (Freebuff chore B: WLTP, battery, weights, power ranges). It has not run yet.
3. **Selector display names** (Freebuff `audit_identity.csv`): 7 garbage ids, 18 labels repeating the id, 27 double spellings. Fix the labels only; never change `config_id` or `ca_id`.
4. **ROSETTA reload must update cars.** Today a rerun skips any issued `ca_id`, so a stale master needs `rm data/master/carautopsy_master.sqlite3` before the load. Freebuff chore 1 in worktree `rosetta-reload` (branch `feat/rosetta-reload-update`) has no reply yet.
5. **Owner decision pending:** switch the calculator to the ROSETTA master (`--selector-source rosetta`) once 1–4 are in.
6. **Still without an AT price:** about 61 cars. Many have no AT market (Lancia, EXEED, Rolls-Royce), and the ledger holds no IT prices.

## Process notes

- Rebuild: `consolidate_vehicle_inventory.py`, then `build_r_int_009_artifacts.py`, then `build_r_int_010_tco_suite.py`; then `rm data/master/carautopsy_master.sqlite3` and run `rosetta_master_load.py`; then re-pin INVENTORY (sha256 of `data/inventory/carautopsy.db`) on both lines of `scripts/shadow_verify.py`.
- Agents: Qwen `qwen3.8-max` does code and web research; OpenCode `opencode-go/beam-contributor` does code and AT price research; Kilo `openai/gpt-5.6-sol` does the independent review; Freebuff (owner terminal) does read-only audits. Codex is out of credits.
- Merge only with `gh pr merge N --merge --match-head-commit <sha>` after an APPROVE at that exact head.
