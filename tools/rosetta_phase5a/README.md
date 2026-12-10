# Phase 5a — Tesla Gold Standard M1.3, isolated estimate contract probe

Parent #342, execution #344; exact base 7ced2a813cd77fa3d44ae9ddb1f483fc049e930a (PR #340). This is an additive test-only draft, not a production resolver, migration, or a release. The eight explicit unittest methods exercise the existing engine service with a wholly synthetic BEV. Run from a clean checkout: `python tools/rosetta_phase5a/estimate_probe.py`. Do not run against production or mutate any catalogue. The two known contract-gap probes may be red; they intentionally surface defects. No test execution claimed in this commit.

## Next ordered gates
1. Local runner: actual SQLite mode=ro census and before/after hashes; pin engine and pack revisions. Run this probe, capture exact head, command, stdout, exits. Review missing inputs, user-assumption labelling, dates, cost parity and no mutation.
2. Isolated resolver T1–T17, independent oracle and review, as specified by #342. Keep user estimates separate from catalogue identity and public rights. Do not equate front/rear ratings with registered aggregate; no generic MRO conversion.
3. Manual scenario pilot for Model Y RWD (owner inputs only, no source promotion): cash price inclusive of delivery, explicit registered or assumed own weight and continuous power, maximum permissible mass, chosen consumption, registration and ownership dates, horizon, mileage and charging price, explicit resale. Order fee credit unknown: separate scenario cases only, never silently double-count. No real-data fixture or raw source in this draft.
4. Only after owner/reviewer approval: test actual engine output, cash flows, used horizon, charging sensitivity and report parity. Existing /estimate-bev requires gross price and maximum mass; scope independence (operating-only vs full ownership) not implemented in this probe. Existing estimate route is loopback-only; do not expose it or change access controls. Verify no synthetic value becomes catalogue-verified.
5. Subsequent gates: owner GO for shadow migration/5b, then 5c rehearsal, not authorized here.

## Known source-inspection findings
- _estimate_bev forwards registration date but not ownership_start. Used acquisition can use wrong horizon.
- _validate_scenario_bounds accepts bool through int conversion; test actual path.
- Adapter requires real-world BEV consumption while manual engine supports a supplied WLTP consumption assumption; distinguish these policies, not a blanket substitution.
- Catalogue's Tesla conditional record has drive=fwd despite rear-wheel label; D-02 and incomplete placeholder remain quarantined. No catalogue modifications in this PR.
- Estimate response is not a report endpoint. Report parity and acquisition fee treatment require separate implementation review.
