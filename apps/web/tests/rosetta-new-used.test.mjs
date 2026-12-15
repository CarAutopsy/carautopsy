import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import ts from "typescript";

const source = readFileSync(new URL("../src/app/vehicle-selection.ts", import.meta.url), "utf8");
const { outputText } = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } });
const { selectableInMode, purchasePrefill } = await import("data:text/javascript;base64," + Buffer.from(outputText).toString("base64"));
const base = { inventory_config_id: "car", make: "Example", model: "EV", variant: "Long Range", in_master: true, model_year: 2026 };
const list = { prefill: 35000, basis: "list" };

test("historical models remain available for used calculations only", () => {
  for (const row of [{ ...base, model_year: 2024 }, { ...base, section: "used" }, { ...base, market_status: "not_sold_new" }, { ...base, model_year_from: 2022, model_year_to: 2024 }]) {
    assert.equal(selectableInMode(row, "new"), false);
    assert.equal(selectableInMode(row, "used"), true);
    assert.equal(purchasePrefill(row, "new", list, "AT"), null);
  }
  assert.equal(selectableInMode({ ...base, model_year_from: 2024, model_year_to: 2026 }, "new"), true);
  assert.equal(selectableInMode({ ...base, model_year: null }, "new"), true);
});
test("used purchase price must be entered rather than copied from an OEM list", () => {
  assert.equal(purchasePrefill(base, "used", list, "AT"), null);
  assert.equal(purchasePrefill(base, "new", list, "AT"), 35000);
});
test("foreign references and unavailable Austrian offers never auto-prefill", () => {
  assert.equal(purchasePrefill(base, "new", { prefill: 34000, basis: "bdp" }, "AT"), null);
  const unavailable = { ...base, market_status: "not_offered_in_AT" };
  assert.equal(purchasePrefill(unavailable, "new", list, "AT"), null);
  assert.equal(purchasePrefill(unavailable, "new", list, "DE"), 35000);
});
