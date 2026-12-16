import assert from "node:assert/strict";
import path from "node:path";
import { DatabaseSync } from "node:sqlite";
import { test } from "node:test";
import { loadInventory, filterRows, lookupExactNationalCode, ROOT, canonicalRow, atlasRow, consolidatedRow } from "../ledger-data.mjs";

test("consolidated inventory merges all eligible research and canonical sources", async () => {
  const data = await loadInventory();
  assert.ok(data.counts.unique_configurations >= 900);
  assert.ok(data.counts.nexus_eligible_issues >= 150);
  assert.ok(data.counts.motor_atlas_correction_applications > 0);
  assert.ok(data.counts.sqlite_table_counts.configurations === data.counts.unique_configurations);
  assert.equal(typeof data.safeguards.local_only_excluded, "boolean");
  assert.equal(data.safeguards.null_to_zero_coercion, false);
  assert.deepEqual(data.safeguards.s024_blocked_issues_excluded, [213, 216, 218, 222, 223]);

  // Unique row IDs
  assert.equal(new Set(data.rows.map(row => row.id)).size, data.rows.length);

  // Tesla consolidated configurations (resolved + unresolved separated)
  const teslaResolved = filterRows(data.rows, "", "Tesla", "Vehicle configuration");
  const teslaUnresolved = filterRows(data.rows, "", "Tesla", "Unresolved observation");
  assert.equal(teslaResolved.length, 26); // one car, one ID: 26 Tesla cars (was >= 33 per-year rows)
  // One car, one ID: the yearless generationless Model 3 observation folded into the Highland car it does not
  // contradict, so no Tesla observation is left unresolved and none of the old per-year ids survives.
  assert.equal(teslaUnresolved.length, 0);
  for (const old of ["tesla.model-3.standard-rwd.bev", "tesla.model-3.highland.standard-rwd.my2023.bev", "tesla.model-3.highland.standard-rwd.my2026.bev"]) {
    assert.ok(!data.rows.some(r => r.id === old), `${old} must be folded into its car`);
  }

  const m3sr = teslaResolved.find(r => r.id === "tesla.model-3.highland.standard-rwd.bev");
  assert.ok(m3sr);
  assert.ok(m3sr.fields.some(([k, v]) => k === "Usable battery" && v === "60 kWh"));
  assert.ok(m3sr.fields.some(([k, v]) => k === "Peak electric power" && v === "208 kW"));
  assert.ok(m3sr.fields.some(([k, v]) => k === "AT own weight (Eigengewicht)" && v === "1772 kg"));
  assert.ok(m3sr.fields.some(([k, v]) => k === "Curb weight (EU / reported)" && v === "1847 kg"));

  // The MY2026 rows are the same car: its safeguard notice must survive the fold.
  // Publication firewall: the public view names public source identifiers only,
  // so the non-allowlisted research filename is redacted to "source withheld".
  assert.ok(m3sr.auditFields.some(([k, v]) => k === "Safeguard notice" && v.includes("source withheld")));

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
  // 37 after the consolidated inventory refresh: prose drivetrains normalized to FWD/RWD/AWD in the consolidator.
  assert.equal(xpengRows.length, 37);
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

  // R-INT-009 / R-INT-010: Segment isolation, Tesla/BYD/XPeng browsing, TCO readiness & EV scenarios + near-ready queue
  // Publication firewall: only PUBLIC_ONLY scenarios are exported (13 of the 20 committed).
  assert.equal(data.tcoScenarios.length, 13);
  assert.ok(data.tcoScenarios.every(s => s.visibility === "PUBLIC_ONLY"));
  const uniqueScenarioConfigs = new Set(data.tcoScenarios.map(s => s.config_id)).size;
  assert.equal(filterRows(data.rows, "", "", "", "", "scenario").length, uniqueScenarioConfigs);
  assert.ok(data.counts.tco_near_ready_count >= 140);
  assert.equal(filterRows(data.rows, "", "", "", "", "near-ready").length, data.counts.tco_near_ready_count);
  const exeedCommercial = filterRows(data.rows, "", "EXEED", "", "European commercial");
  assert.equal(exeedCommercial.length, 0);
  const exeedNonEu = filterRows(data.rows, "", "EXEED", "", "Non-European research");
  assert.equal(exeedNonEu.length, 11);

  // One car, one ID: 26 Tesla cars; the owner-internal export keeps its 3 extra local-only rows (was 37 : 34)
  assert.equal(filterRows(data.rows, "", "Tesla").length, data.ownerInternal ? 29 : 26);
  // 32 since 2026-12-12 (was 20): the consolidator run for NEXUS #336 materialized the committed
  // rosetta/canonical BYD stubs (Seal, Sealion 7, Dolphin, Dolphin G DM-i) and the new Dolphin Surf
  // / ATTO 3 Design one-id-per-car configs into the European commercial segment.
  assert.equal(filterRows(data.rows, "", "BYD", "", "European commercial").length, 26);
  assert.equal(filterRows(data.rows, "", "BYD", "Research gap (family only)").length, 0);
  assert.ok(filterRows(data.rows, "", "XPeng", "", "European commercial").length >= 18);
  assert.equal(filterRows(data.rows, "", "XPeng", "", "Historical research").length, 6);
});
