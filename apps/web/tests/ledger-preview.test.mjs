import assert from "node:assert/strict";
import { test } from "node:test";
import { loadInventory, filterRows, canonicalRow, atlasRow, consolidatedRow } from "../ledger-data.mjs";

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

test("ROSETTA identifiers are searchable via filterRows with rights and match status", async () => {
  const data = await loadInventory();

  const natMatches = data.rows.filter(r =>
    r.fields.some(([, v]) => typeof v === "string" && (v.includes("EUROTAX_RESTRICTED") || v.includes("PUBLIC_SECONDARY_DIRECTORY") || v.includes("DL_DE_BY_2_0_OR_PUBLIC_REGISTER")))
  );
  assert.equal(natMatches.length, 0);

  // Insufficiently licensed DE code (PUBLIC_SECONDARY_DIRECTORY) is withheld from PUBLIC_ONLY preview
  assert.equal(filterRows(data.rows, "0603/CKV").length, 0);

  // Explicitly open-licensed CC BY 4.0 EU type-approval code matches strictly
  const euMatches = filterRows(data.rows, "e8*2007/46*0249*08");
  assert.ok(euMatches.length >= 1);
  assert.ok(euMatches.some(r =>
    r.fields.some(([k, v]) => k === "EU Type Approval" && v.startsWith("e8*2007/46*0249*08"))
  ));
  assert.equal(filterRows(data.rows, "e8*2007/46*0249*0").length, 0);

  // Exact normalized leading-zero check and fail-closed allowlist for synthetic rows
  const allowRow = consolidatedRow({
    config_id: "test.allowed.hsn",
    make: "Volkswagen",
    model: "ID.3",
    variant: "Pro",
    specs: {},
    provenance: ["TEST"],
    identifiers: [{
      observation_id: "DE-TEST-OK",
      system: "DE_HSN_TSN",
      raw_code: "0603/CKV",
      match_status: "FAMILY_CANDIDATE",
      rights_status: "DL_DE_BY_2_0",
      public_export_allowed: true,
    }],
    _ownerInternal: false,
  });
  assert.equal(filterRows([allowRow], "0603/CKV").length, 1);
  assert.equal(filterRows([allowRow], "603/CKV").length, 0);
  assert.equal(filterRows(data.rows, "99999").length, 0);

  // Rights allowlist hides restricted, unapproved directory/register, missing, and THIRD_PARTY rights when _ownerInternal is false
  const redactedRow = consolidatedRow({
    config_id: "test.redacted",
    make: "Tesla",
    model: "Model Y",
    variant: "Long Range AWD",
    specs: {},
    provenance: ["TEST"],
    identifiers: [
      {
        observation_id: "AT-TEST-1",
        system: "AT_NATCODE",
        raw_code: "999999",
        match_status: "AMBIGUOUS",
        rights_status: "EUROTAX_RESTRICTED",
        public_export_allowed: false,
      },
      {
        observation_id: "AT-TEST-2",
        system: "AT_NATCODE",
        raw_code: "999998",
        match_status: "AMBIGUOUS",
        rights_status: "THIRD_PARTY",
        public_export_allowed: true,
      },
      {
        observation_id: "AT-TEST-3",
        system: "AT_NATCODE",
        raw_code: "999997",
        match_status: "AMBIGUOUS",
        rights_status: null,
        public_export_allowed: true,
      },
      {
        observation_id: "DE-TEST-4",
        system: "DE_HSN_TSN",
        raw_code: "8004/ZZZ",
        match_status: "FAMILY_CANDIDATE",
        rights_status: "PUBLIC_SECONDARY_DIRECTORY",
        public_export_allowed: true,
      },
      {
        observation_id: "DE-TEST-5",
        system: "DE_HSN_TSN",
        raw_code: "8004/YYY",
        match_status: "FAMILY_CANDIDATE",
        rights_status: "DL_DE_BY_2_0_OR_PUBLIC_REGISTER",
        public_export_allowed: true,
      },
    ],
    _ownerInternal: false,
  });
  assert.equal(filterRows([redactedRow], "999999").length, 0);
  assert.equal(filterRows([redactedRow], "999998").length, 0);
  assert.equal(filterRows([redactedRow], "999997").length, 0);
  assert.equal(filterRows([redactedRow], "8004/ZZZ").length, 0);
  assert.equal(filterRows([redactedRow], "8004/YYY").length, 0);

  const zeroMatches = filterRows(data.rows, "0000/000");
  assert.equal(zeroMatches.length, 0);
});
