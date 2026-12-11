import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { selectScenarios } from "../tco-compare.mjs";

const root = fileURLToPath(new URL("../../..", import.meta.url));
const python = process.env.PYTHON ?? (process.platform === "win32" ? "python" : "python3");
const program = `import json, sys
sys.path.insert(0, sys.argv[1])
from engine.comparison import compare, scale_scenario
a = json.load(sys.stdin)
try:
    out = compare(a["rows"], a["km"], a["tariff"]) if a["op"] == "compare" else scale_scenario(a["rows"][0], a["km"], a["tariff"])
except ValueError as error:
    out = {"engineError": str(error)}
print(json.dumps(out))`;

function engine(op, rows, km, tariff) {
  const out = JSON.parse(execFileSync(python, ["-c", program, root], { input: JSON.stringify({ op, rows, km, tariff }), encoding: "utf8" }));
  if (out.engineError) throw new Error(out.engineError);
  return out;
}

export const scaleTcoScenario = (scenario, { annualKm = 15000, tariffEurPerKwh = null } = {}) => {
  const { other_ops_5y_eur, ...row } = engine("scale", [scenario], annualKm, tariffEurPerKwh);
  return { ...row, other_ops_5y_eur };
};
export const scaleTcoScenarioByMileage = (scenario, annualKm = 15000) => scaleTcoScenario(scenario, { annualKm });
export const buildTcoComparison = (scenarios, ids, annualKm = 15000, tariff = null) => {
  const { picked, ambiguousIds } = selectScenarios(scenarios, ids);
  const result = engine("compare", picked, annualKm, tariff);
  return { ...result, ambiguousIds, summary: { ...result.summary, ambiguousIds } };
};
