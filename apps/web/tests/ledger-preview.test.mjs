import assert from "node:assert/strict";
import { test } from "node:test";
import { loadInventory, filterRows, canonicalRow, atlasRow } from "../ledger-data.mjs";

test("consolidated inventory merges all eligible research and canonical sources", async () => {
  const data = await loadInventory();
  assert.ok(data.counts.unique_configurations >= 900);
  assert.ok(data.counts.nexus_eligible_issues >= 150);
  assert.ok(data.counts.motor_atlas_correction_applications > 0);
  assert.ok(data.counts.sqlite_table_counts.configurations === data.counts.unique_configurations);
  assert.equal(data.safeguards.local_only_excluded, true);
  assert.equal(data.safeguards.null_to_zero_coercion, false);
  assert.deepEqual(data.safeguards.s024_blocked_issues_excluded, [213, 216, 218, 222, 223]);

  // Unique row IDs
  assert.equal(new Set(data.rows.map(row => row.id)).size, data.rows.length);

  // Tesla consolidated configurations (resolved + unresolved separated)
  const teslaResolved = filterRows(data.rows, "", "Tesla", "Vehicle configuration");
  const teslaUnresolved = filterRows(data.rows, "", "Tesla", "Unresolved observation");
  assert.equal(teslaResolved.length, 33);
  assert.equal(teslaUnresolved.length, 1);
  assert.equal(teslaUnresolved[0].id, "tesla.model-3.standard-rwd.bev");

  const m3sr = teslaResolved.find(r => r.id === "tesla.model-3.highland.standard-rwd.my2023.bev");
  assert.ok(m3sr);
  assert.ok(m3sr.fields.some(([k, v]) => k === "Usable battery" && v === "60 kWh"));
  assert.ok(m3sr.fields.some(([k, v]) => k === "Peak electric power" && v === "208 kW"));
  assert.ok(!m3sr.fields.some(([k]) => k === "AT own weight (Eigengewicht)"));
  assert.ok(m3sr.fields.some(([k, v]) => k === "Curb weight (EU / reported)" && v === "1847 kg"));

  const m3sr26 = teslaResolved.find(r => r.id === "tesla.model-3.highland.standard-rwd.my2026.bev");
  assert.ok(m3sr26);
  assert.ok(m3sr26.auditFields.some(([k, v]) => k === "Safeguard notice" && v.includes("tesla.model-3.highland.rwd-60.json")));

  const myMax = teslaResolved.find(r => r.id === "tesla.model-y.juniper.long-range-rwd.bev");
  assert.ok(myMax);
  assert.ok(myMax.fields.some(([k, v]) => k === "Price (AT)" && v.includes("50,990")));

  // BYD and other NEXUS brands present
  assert.ok(filterRows(data.rows, "Atto 3", "BYD").length >= 1);

  // Zero "0 kWh" / "0 kW" null-coercion artifacts anywhere
  for (const row of data.rows) {
    for (const [label, val] of row.fields) {
      assert.notEqual(val, "0 kWh", `${row.id} ${label} coerced to 0 kWh`);
      assert.notEqual(val, "0 kW", `${row.id} ${label} coerced to 0 kW`);
    }
  }
});

test("restricted canonical values are withheld and null measurements are absent", () => {
  const record = { identity: { make: "Tesla", model: "Model 3" }, extensions: { quarantine: {} }, energy: { battery_usable_wh: 60000000 } };
  assert.ok(!canonicalRow(record, "x").fields.some(([name]) => name.includes("battery")));
  const row = atlasRow({ identity: { make: "Test", model: "Car" }, powertrain: { battery_kWh: null } }, "batch", 0);
  assert.ok(!row.fields.some(([name]) => name.includes("Battery")));
});
