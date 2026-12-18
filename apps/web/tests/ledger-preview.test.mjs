import assert from "node:assert/strict";
import path from "node:path";
import { readFile } from "node:fs/promises";
import { DatabaseSync } from "node:sqlite";
import { test } from "node:test";
import { loadInventory, filterRows, lookupExactNationalCode, ROOT, canonicalRow, atlasRow, consolidatedRow } from "../ledger-data.mjs";

test("consolidated inventory merges all eligible research and canonical sources", async () => {
  const data = await loadInventory();
  assert.ok(data.counts.unique_configurations >= 900);
  assert.ok(data.counts.nexus_eligible_issues >= 150);
  assert.ok(data.counts.motor_atlas_correction_applications > 0);
  const inventory = JSON.parse(await readFile(path.join(ROOT, "data/inventory/consolidated_vehicle_inventory.json"), "utf8"));
  const ids = new Set(inventory.configurations.map(c => c.config_id));
  assert.equal(ids.size, inventory.configurations.length);
  assert.equal(data.counts.unique_configurations, ids.size);
  assert.deepEqual(new Set(data.rows.filter(r => ids.has(r.id)).map(r => r.id)), ids);
  assert.equal(Object.values(inventory.summary.by_make).reduce((sum, n) => sum + n, 0), ids.size);
  // Public research additions can postdate the SQLite snapshot. Check the actual DB in owner mode.
  const snapshot = data.counts.sqlite_table_counts.configurations;
  assert.ok(Number.isInteger(snapshot) && snapshot > 0 && snapshot <= ids.size);
  if (data.ownerInternal) {
    const db = new DatabaseSync(path.join(ROOT, "data/inventory/carautopsy.db"), { readOnly: true });
    try {
      const stored = db.prepare("SELECT config_id FROM configurations").all();
      assert.equal(stored.length, snapshot);
      assert.ok(stored.every(row => ids.has(row.config_id)));
    } finally {
      db.close();
    }
  }
  assert.equal(typeof data.safeguards.local_only_excluded, "boolean");
  assert.equal(data.safeguards.null_to_zero_coercion, false);
  assert.deepEqual(data.safeguards.s024_blocked_issues_excluded, [213, 216, 218, 222, 223]);

  // Unique row IDs
  assert.equal(new Set(data.rows.map(row => row.id)).size, data.rows.length);

  // Tesla consolidated configurations (resolved + unresolved separated)
  const teslaResolved = filterRows(data.rows, "", "Tesla", "Vehicle configuration");
  const teslaUnresolved = filterRows(data.rows, "", "Tesla", "Unresolved observation");
  assert.ok(teslaResolved.length >= 33);
  assert.equal(teslaUnresolved.length, 1);
  assert.equal(teslaUnresolved[0].id, "tesla.model-3.standard-rwd.bev");

  const m3sr = teslaResolved.find(r => r.id === "tesla.model-3.highland.standard-rwd.my2023.bev");
  assert.ok(m3sr);
  assert.ok(m3sr.fields.some(([k, v]) => k === "Usable battery" && v === "60 kWh"));
  assert.ok(m3sr.fields.some(([k, v]) => k === "Peak electric power" && v === "208 kW"));
  // AT own weight is never conflated with ADAC curb mass (F02): this row has
  // no Austrian Eigengewicht, so the statutory field label must be absent
  // while the reported EU curb weight stays visible below.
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

  if (data.ownerInternal) {
    const natMatches = filterRows(data.rows, "267620");
    assert.ok(natMatches.length >= 1);
    assert.ok(natMatches.some(r =>
      r.fields.some(([k, v]) => k === "AT Natcode" && v.includes("267620") && v.includes("EUROTAX_RESTRICTED"))
    ));

    const hsnMatches = filterRows(data.rows, "0603/CKV");
    assert.ok(hsnMatches.length >= 1);
    assert.ok(hsnMatches.some(r =>
      r.fields.some(([k, v]) => k === "DE HSN/TSN" && v.startsWith("0603/CKV"))
    ));

    // Exact normalized identifier matching rejects stripped leading zeros and partial substrings
    assert.equal(filterRows(data.rows, "603/CKV").length, 0);
    assert.equal(filterRows(data.rows, "26762").length, 0);
    assert.equal(filterRows(data.rows, "67620").length, 0);
  } else {
    assert.equal(data.ownerInternal, false);
    assert.equal(data.safeguards.local_only_excluded, true);
    assert.equal(filterRows(data.rows, "267620").length, 0);
  }

  // Rights restriction hides EUROTAX_RESTRICTED codes when _ownerInternal is false
  const redactedRow = consolidatedRow({
    config_id: "test.redacted",
    make: "Tesla",
    model: "Model Y",
    variant: "Long Range AWD",
    specs: {},
    provenance: ["TEST"],
    identifiers: [{
      observation_id: "AT-TEST",
      system: "AT_NATCODE",
      raw_code: "267620",
      match_status: "AMBIGUOUS",
      rights_status: "EUROTAX_RESTRICTED",
      public_export_allowed: false,
    }],
    _ownerInternal: false,
  });
  assert.equal(filterRows([redactedRow], "267620").length, 0);

  const zeroMatches = filterRows(data.rows, "0000/000");
  assert.equal(zeroMatches.length, 0);

  if (data.ownerInternal) {
    // R-INT-006: CH matched code via consolidated preview + exact SQLite lookup for unmatched staged codes
    const chMatched = filterRows(data.rows, "1TD801");
    assert.ok(chMatched.length >= 1);

    const chNonM1 = lookupExactNationalCode("1AA101", ROOT, data.ownerInternal);
    assert.equal(chNonM1.matchedConfigIds.length, 0);
    assert.ok(chNonM1.unmatchedRows.some(r => r.category === "Unmatched national code (staged observation)" && r.fields.some(([k, v]) => k === "Raw code" && v === "1AA101")));

    const deUnmatched = lookupExactNationalCode("0001/096", ROOT, data.ownerInternal);
    assert.equal(deUnmatched.matchedConfigIds.length, 0);
    assert.ok(deUnmatched.unmatchedRows.some(r => r.fields.some(([k, v]) => k === "Raw code" && v === "0001/096")));
  } else {
    assert.equal(lookupExactNationalCode("1AA101", ROOT, false).unmatchedRows.length, 0);
    assert.equal(lookupExactNationalCode("0001/096", ROOT, false).unmatchedRows.length, 0);
    assert.equal(lookupExactNationalCode("AXK103", ROOT, false).matchedConfigIds.length, 0);
  }

  // Rights gating hides non-allowlisted SQLite observations when ownerInternal === false
  assert.equal(lookupExactNationalCode("1AA101", ROOT, false).unmatchedRows.length, 0);

  // R-INT-007: CNY formatting, Chery 1CO101 CH_TG lookup, DE_KBA_HHN_PARTIAL lookup, XPeng deduplication
  const tiggo7 = filterRows(data.rows, "Tiggo 7", "Chery");
  assert.ok(tiggo7.length >= 1);
  assert.ok(tiggo7.some(r => r.fields.some(([k, v]) => k === "Price (CN)" && v.includes("CN¥69,900") && !v.includes("€69,900"))));

  if (data.ownerInternal) {
    const chery1co101 = lookupExactNationalCode("1CO101", ROOT, data.ownerInternal);
    assert.ok(chery1co101.matchedConfigIds.length >= 1, "1CO101 should match enriched Chery Tiggo configuration");
    assert.ok(filterRows(data.rows, "1CO101").length >= 1);

    const db = new DatabaseSync(path.join(ROOT, "data/inventory/carautopsy.db"), { readOnly: true });
    let partialCode;
    try {
      partialCode = db.prepare("SELECT raw_code FROM identifier_observations WHERE system = 'DE_KBA_HHN_PARTIAL' LIMIT 1").get()?.raw_code;
    } finally {
      db.close();
    }
    assert.ok(partialCode);

    // Bare 3-letter brand names like BMW must NOT match DE_KBA_HHN_PARTIAL TSN rows without TSN: prefix
    const bmwBare = lookupExactNationalCode("BMW", ROOT, data.ownerInternal);
    assert.deepEqual(bmwBare, { matchedConfigIds: [], unmatchedRows: [] });

    const partialRes = lookupExactNationalCode(`TSN:${partialCode}`, ROOT, data.ownerInternal);
    const partialRows = partialRes.matchedConfigIds.length
      ? data.rows.filter(r => partialRes.matchedConfigIds.includes(r.id))
      : partialRes.unmatchedRows;
    assert.ok(partialRows.length >= 1);
    assert.ok(
      partialRows.some(r =>
        r.fields.some(([k, v]) => k === "DE KBA Commercial Model (TSN only)" && v.includes(partialCode)) ||
        (r.fields.some(([k, v]) => k === "System" && v === "DE_KBA_HHN_PARTIAL") &&
          r.fields.some(([k, v]) => k === "Raw code" && v === partialCode))
      )
    );
  }

  const xpengRows = filterRows(data.rows, "", "XPeng");
  assert.equal(xpengRows.length, 28);
  assert.ok(filterRows(data.rows, "P7+", "XPeng", "Vehicle configuration").length === 3);
  assert.equal(filterRows(data.rows, "G9L", "XPeng", "Vehicle configuration").length, 4);

  // R-INT-008: Original P7 NOK/SEK formatting, P7+ separation, L03 EREV vs BEV, EXEED CN¥199,900, AXK103 & 1JC201 lookup
  const p7Orig = filterRows(data.rows, "Wing Edition", "XPeng", "Vehicle configuration");
  assert.equal(p7Orig.length, 1);
  assert.ok(p7Orig[0].status.includes("SEK 799,900"));
  assert.ok(p7Orig[0].fields.some(([k, v]) => k === "Price (SE)" && v.includes("SEK 799,900")));

  const l03Erev = filterRows(data.rows, "PowerX", "XPeng", "Vehicle configuration");
  assert.equal(l03Erev.length, 1);
  assert.ok(l03Erev[0].status.includes("EREV"));

  const exeedEx7 = filterRows(data.rows, "Exlantix ET (export) EREV", "EXEED");
  assert.equal(exeedEx7.length, 1);
  assert.ok(exeedEx7[0].status.includes("CN¥199,900"), `Expected CN¥ in summary pill: ${exeedEx7[0].status}`);
  assert.ok(exeedEx7[0].fields.some(([k, v]) => k === "Price (CN)" && v.includes("CN¥199,900")));

  if (data.ownerInternal) {
    const xpengAxk103 = lookupExactNationalCode("AXK103", ROOT, data.ownerInternal);
    assert.ok(xpengAxk103.matchedConfigIds.length >= 1, "AXK103 should match recovered XPENG G6 Swiss TG");
    const jaecoo1jc201 = lookupExactNationalCode("1JC201", ROOT, data.ownerInternal);
    assert.ok(jaecoo1jc201.matchedConfigIds.length >= 1, "1JC201 should match JAECOO 8 PHEV");
  }

  // R-INT-009 / R-INT-010: Segment isolation, Tesla/BYD/XPeng browsing, TCO readiness & 20 EV scenarios + near-ready queue
  assert.equal(data.tcoScenarios.length, 20);
  const uniqueScenarioConfigs = new Set(data.tcoScenarios.map(s => s.config_id)).size;
  assert.equal(filterRows(data.rows, "", "", "", "", "scenario").length, uniqueScenarioConfigs);
  const queue = JSON.parse(await readFile(path.join(ROOT, "data/inventory/tco_near_ready_queue.json"), "utf8"));
  const expected = new Map();
  for (const entry of queue.entries) {
    const prev = expected.get(entry.config_id);
    if (!prev || entry.missing_count < prev.missing_count) expected.set(entry.config_id, entry);
  }
  assert.equal(queue.entries.length, queue.counts.total_entries);
  assert.equal(data.counts.tco_near_ready_count, expected.size);
  const projected = data.rows.filter(row => row.tcoNearReady);
  assert.deepEqual(new Set(projected.map(row => row.id)), new Set(expected.keys()));
  for (const row of projected) {
    assert.equal(row.tcoNearReady.market, expected.get(row.id).market);
    assert.deepEqual(row.tcoNearReady.missing_fields, expected.get(row.id).missing_fields);
  }
  assert.equal(filterRows(data.rows, "", "", "", "", "near-ready").length, data.counts.tco_near_ready_count);
  const exeedCommercial = filterRows(data.rows, "", "EXEED", "", "European commercial");
  assert.equal(exeedCommercial.length, 0);
  const exeedNonEu = filterRows(data.rows, "", "EXEED", "", "Non-European research");
  assert.equal(exeedNonEu.length, 11);

  assert.equal(filterRows(data.rows, "", "Tesla").length, data.ownerInternal ? 37 : 34);
  assert.equal(filterRows(data.rows, "", "BYD", "", "European commercial").length, 20);
  assert.equal(filterRows(data.rows, "", "BYD", "Research gap (family only)").length, 0);
  assert.ok(filterRows(data.rows, "", "XPeng", "", "European commercial").length >= 1);;
  assert.equal(filterRows(data.rows, "", "XPeng", "", "Historical research").length, 6);
});
