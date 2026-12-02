import test from "node:test";
import assert from "node:assert/strict";
import { estimateOwnership } from "../src/app/estimate/ownership.mjs";

const example = { purchase: "25000", resale: "12000", running: "2400", finance: "0", years: "5", annualKm: "12000" };
test("cash scenario reconciles in cents", () => {
  const r = estimateOwnership(example);
  assert.equal(r.depreciation, 1_300_000);
  assert.equal(r.running, 1_200_000);
  assert.equal(r.total, 2_500_000);
  assert.equal(r.monthly, 41667);
  assert.equal(r.perKm, 42);
  assert.equal(r.evidence, "USER_ASSUMPTIONS_NOT_VERIFIED");
});
test("financing interest and fees added exactly once", () => {
  const r = estimateOwnership({ ...example, finance: "1250.25" });
  assert.equal(r.total, 2_625_025);
  assert.equal(r.total - estimateOwnership(example).total, 125025);
});
test("commas and cents remain exact", () => {
  const r = estimateOwnership({ purchase: "1,23", resale: "0.12", running: "0,10", finance: "0.01", years: "2", annualKm: "1" });
  assert.equal(r.total, 132);
  assert.equal(r.perKm, 66);
});
test("zero distance has no cost per kilometre", () => {
  assert.equal(estimateOwnership({ ...example, annualKm: "0" }).perKm, null);
});
test("resale greater than purchase retains signed net gain", () => {
  const r = estimateOwnership({ purchase: "100", resale: "101", running: "0", finance: "0", years: "1", annualKm: "1" });
  assert.equal(r.total, -100);
  assert.equal(r.monthly, -8);
  assert.equal(r.perKm, -100);
});
test("zero fields are valid when explicitly entered", () => {
  assert.equal(estimateOwnership({ purchase: "0", resale: "0", running: "0", finance: "0", years: "1", annualKm: "0" }).total, 0);
});
test("signed rounding is half away from zero", () => {
  const r = estimateOwnership({ purchase: "0", resale: "0.06", running: "0", finance: "0", years: "1", annualKm: "12" });
  assert.equal(r.monthly, -1);
  assert.equal(r.perKm, -1);
});
test("reject blank, ambiguous, negative, nonfinite and excessive monetary inputs", () => {
  for (const key of ["purchase", "resale", "running", "finance"]) {
    for (const value of ["", " ", "-1", "NaN", "Infinity", "1e3", "1.234", "1,234.50", "10000000.01", null, 123, true]) {
      assert.throws(() => estimateOwnership({ ...example, [key]: value }));
    }
  }
});
test("reject invalid periods and distances", () => {
  for (const years of ["0", "31", "1.5", "NaN", "", true]) assert.throws(() => estimateOwnership({ ...example, years }));
  for (const annualKm of ["-1", "1000001", "1.5", "NaN", "", null]) assert.throws(() => estimateOwnership({ ...example, annualKm }));
});
test("largest supported scenario remains integer safe", () => {
  const r = estimateOwnership({ purchase: "10000000", resale: "0", running: "10000000", finance: "10000000", years: "30", annualKm: "1000000" });
  assert.equal(r.total, 32_000_000_000);
  assert.ok(Number.isSafeInteger(r.total));
  assert.equal(r.distance, 30_000_000);
});
