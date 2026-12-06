# CarAutopsy session handover — Operation Costbase

Date: 2026-12-06
Agent: OpenCode
Work order: OPERATION COSTBASE
Repository: CarAutopsy/carautopsy
Branch: feat/costbase-at-operating-costs
Exact head: ddcca7bbfad6d8c211a89884c588501a8393a048

## Deliverable

Reusable Austrian operating-cost scenario package:
- country-packs/AT/operating-cost-scenario.yaml

It documents the engine input contract for every operating-cost component,
current values, evidence classes and sources, and identifies which inputs can
support conditional real-vehicle calculations.

## Mapping repair

- Fixed `scripts/tco_engine.py` power calculation to use the adapter-mapped
  `performance.electric_motor_continuous_power_w` / `performance.combustion_engine_power_w`
  fields when `performance.power_w` is absent.

## Regression tests

- tests/test_costbase_mapping.py (3 tests, passing on VM)

## Guardrails

- No synthetic production records.
- No unauthorized evidence promotion.
- No merge, deployment, DNS change or hosting purchase.
- No Python on Windows; VM tests only.
- PR #305 remains frozen and on HOLD.
EOF


