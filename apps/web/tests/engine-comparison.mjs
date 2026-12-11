import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { resolveTariffEurPerKwh, selectScenarios } from "../tco-compare.mjs";

// Test harness only: runs the Python comparison on fixture rows, including
// internal ones the public endpoint refuses.
const root = fileURLToPath(new URL("../../..", import.meta.url));
const python = process.env.PYTHON ?? (process.platform === "win32" ? "python" : "python3");
const program = `import json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from engine import comparison
a = json.load(sys.stdin)
root = Path(sys.argv[1]).resolve()
inventory = {c["config_id"]: c for c in json.loads((root / comparison.INVENTORY).read_text(encoding="utf-8"))["configurations"]}
rows = {f"{r['config_id']}::{r['market']}": r for r in a["rows"]}
comparison.load_scenarios = lambda root=None: (rows, "2026-01-15", "fixture")
comparison.scenario_field_eligibility = lambda *args: (True, "fixture")
comparison._authorize = lambda *args: None
try:
    print(json.dumps(comparison.compare(list(rows), a["km"], a["tariff"], root)))
except ValueError as error:
    print(json.dumps({"engineError": str(error)}))`;

export const buildTcoComparison = (scenarios, ids, annualKm = 15000, tariff = null) => {
  const { picked, ambiguousIds } = selectScenarios(scenarios, ids);
  const km = Number.isInteger(annualKm) && annualKm >= 1000 && annualKm <= 100000 ? annualKm : null;
  const result = JSON.parse(execFileSync(python, ["-c", program, root], { input: JSON.stringify({ rows: picked, km, tariff: resolveTariffEurPerKwh(tariff) }), encoding: "utf8" }));
  if (result.engineError) throw new Error(result.engineError);
  return { ...result, ambiguousIds, summary: { ...result.summary, ambiguousIds } };
};
export const scaleTcoScenario = (scenario, { annualKm = 15000, tariffEurPerKwh = null } = {}) =>
  buildTcoComparison([scenario], [`${scenario.config_id}::${scenario.market}`], annualKm, tariffEurPerKwh).rows[0];
export const scaleTcoScenarioByMileage = (scenario, annualKm = 15000) => scaleTcoScenario(scenario, { annualKm });
