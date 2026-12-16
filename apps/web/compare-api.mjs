// Server side of the comparator: only scenario IDs and assumptions reach the
// engine, which resolves the scenarios and returns every figure.
import { resolveTariffEurPerKwh, scenarioKey, selectScenarios } from "./tco-compare.mjs";

export async function engineComparison(engineBase, scenarios, params) {
  const visible = (Array.isArray(scenarios) ? scenarios : []).filter(s => s?.visibility === "PUBLIC_ONLY");
  const { picked, ambiguousIds } = selectScenarios(visible, (params.get("ids") ?? "").split(",").filter(Boolean));
  const response = await fetch(engineBase + "/compare-scenarios", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ids: picked.map(scenarioKey), annual_km: Number(params.get("km")) || null, tariff_eur_kwh: resolveTariffEurPerKwh(params.get("tariff")), revision: params.get("rev") || null }),
    signal: AbortSignal.timeout(10000),
  });
  if (!response.ok) {
    const { error } = await response.json().catch(() => ({}));
    throw Object.assign(Error("Engine comparison unavailable"), { stale: error === "stale scenario revision" });
  }
  const result = await response.json();
  return { ...result, ambiguousIds, summary: { ...result.summary, ambiguousIds } };
}
