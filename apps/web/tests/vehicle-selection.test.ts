import assert from "node:assert/strict";
import test from "node:test";
import { modelYearKey, modelYearOptions, variantLabel, variantsForYear, type YearRecord } from "../src/app/vehicle-selection.ts";
const row = (id: string, year: number | null, variant: string, in_master = true): YearRecord => ({ inventory_config_id: id, make: "Tesla", model: "Model 3", model_year: year, variant, in_master });
const items = [
  row("2021-awd", 2021, "Long Range AWD"), row("2023-awd", 2023, "Long Range AWD"),
  row("2024-rwd", 2024, "Long Range RWD"), row("2026-rwd", 2026, "Standard Range RWD"),
  row("undated-a", null, "Standard Range RWD"), row("undated-b", null, "Standard Range RWD"),
  row("undated-blocked", null, "Performance", false),
];
test("known years are unique, descending, unknown isolated last", () => assert.deepEqual(modelYearOptions(items), ["2026", "2024", "2023", "2021", "unknown"]));
test("no year selected exposes no variants", () => assert.deepEqual(variantsForYear(items, ""), []));
test("2026 exposes only exact 2026 records", () => assert.deepEqual(variantsForYear(items, "2026").map((r) => r.inventory_config_id), ["2026-rwd"]));
test("unknown year stays unknown, not inferred from ID", () => {
  assert.equal(modelYearKey(row("my2026", null, "RWD")), "unknown");
  assert.deepEqual(variantsForYear(items, "unknown").map((r) => r.inventory_config_id), ["undated-a", "undated-b", "undated-blocked"]);
});
test("duplicate unresolved names are distinct and blocked variant stays visible", () => {
  const unknown = variantsForYear(items, "unknown");
  assert.equal(new Set(unknown.map((r) => variantLabel(r, unknown))).size, unknown.length);
  assert.match(variantLabel(unknown[2], unknown), /blocked/);
});
test("a merged configuration is offered in every year of its span, open span up to the latest year", () => {
  const span = (id: string, from: number, to: number | null, variant: string, generation: string): YearRecord =>
    ({ ...row(id, null, variant), model_year_from: from, model_year_to: to, generation });
  const m3 = [span("hl-std", 2023, null, "Standard Range RWD", "Highland"), span("hl-lr-awd", 2023, null, "Long Range AWD", "Highland"),
    span("hl-perf", 2024, null, "Performance", "Highland"), span("ph-lr-awd", 2021, 2023, "Long Range AWD", "Pre-Highland")];
  assert.deepEqual(modelYearOptions(m3), ["2026", "2025", "2024", "2023", "2022", "2021"]);
  assert.deepEqual(variantsForYear(m3, "2025").map((r) => r.inventory_config_id), ["hl-std", "hl-lr-awd", "hl-perf"]);
  assert.deepEqual(variantsForYear(m3, "2023").map((r) => r.inventory_config_id), ["hl-std", "hl-lr-awd", "ph-lr-awd"]);
  assert.equal(modelYearKey(m3[3]), "2023");
  const y23 = variantsForYear(m3, "2023");
  assert.deepEqual(y23.map((r) => variantLabel(r, y23)), ["Standard Range RWD", "Long Range AWD — Highland", "Long Range AWD — Pre-Highland"]);
});
test("all records reachable exactly once", () => {
  const all = modelYearOptions(items).flatMap((year) => variantsForYear(items, year));
  assert.equal(all.length, items.length);
  for (const item of items) assert.equal(all.filter((r) => r === item).length, 1);
});
