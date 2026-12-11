import test from "node:test";
import assert from "node:assert/strict";
import { page } from "../carautopsy-tesla-preview.mjs";

test("monthly and per-kilometre figures come from the engine receipt", () => {
  const html = page();
  assert.ok(html.includes("euro(f.display?.monthlyEur)"));
  assert.ok(html.includes("euro(f.display?.eurPerKm)"));
  assert.ok(!html.includes("total/(years"));
});
