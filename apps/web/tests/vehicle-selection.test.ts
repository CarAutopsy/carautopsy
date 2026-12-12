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
test("all records reachable exactly once", () => {
  const all = modelYearOptions(items).flatMap((year) => variantsForYear(items, year));
  assert.equal(all.length, items.length);
  for (const item of items) assert.equal(all.filter((r) => r === item).length, 1);
});
