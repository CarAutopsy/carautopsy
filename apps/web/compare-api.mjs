// Server side of the comparator: rows come from the server's public inventory,
// every figure comes from the engine.
import { selectScenarios } from "./tco-compare.mjs";

export async function engineComparison(engineBase, scenarios, params) {
  const visible = (Array.isArray(scenarios) ? scenarios : []).filter(s => s?.visibility === "PUBLIC_ONLY");
  const { picked, ambiguousIds } = selectScenarios(visible, (params.get("ids") ?? "").split(",").filter(Boolean));
  const response = await fetch(engineBase + "/compare-scenarios", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ rows: picked, annual_km: Number(params.get("km")) || null, tariff_eur_kwh: params.get("tariff") }),
    signal: AbortSignal.timeout(10000),
  });
  if (!response.ok) throw Error("Engine comparison unavailable");
  const result = await response.json();
  return { ...result, ambiguousIds, summary: { ...result.summary, ambiguousIds } };
}
