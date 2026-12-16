import assert from "node:assert/strict";
import { test } from "node:test";
import { buildPayload, compareSelectionValid, formatEUR, parsePairKey } from "../ledger-client.mjs";
import { renderLedgerPage } from "../ledger-preview.mjs";

const pair = (overrides = {}) => ({
  key: "AT|test.config.bev|ca.test1", market: "AT", config_id: "test.config.bev",
  ca_id: "ca.test1", make: "TestMake", model: "Model <script>alert(1)</script>",
  variant: "Long Range", commercial_version: "Long Range", powertrain: "BEV",
  drivetrain: "FWD", battery_kwh: 82, battery_basis: "usable", price_eur: 45000,
  price_date: "2026-11", price_date_precision: "MONTH", price_origin: "verified_local",
  source_market: "AT", historical: false, cohort: "STRICT", operating_available: true,
  ownership_availability: "available_existing", consumption_basis: "measured_real_world",
  consumption_evidence_quality: "approximate", missing_fields: [], publishable: false,
  ...overrides,
});

test("ledger page groups by ca_id, shows badges and escapes hostile text", () => {
  const at = pair();
  const de = pair({
    key: "DE|test.config.bev|ca.test1", market: "DE", historical: true,
    price_origin: "historical_price", ownership_availability: "customer_acquisition_and_resale_required",
    consumption_basis: "wltp_combined_fallback",
  });
  const payload = {
    pairs: [at, de],
    counts: { pairs: 2, groups_unique_ca_ids: 1, AT: 1, DE: 1, operating: 2, total_AT: 416, total_DE: 196, total_unique_ca_ids: 416 },
    facets: { makes: ["TestMake"], drivetrains: ["FWD"] },
  };
  const html = renderLedgerPage(payload, new URL("http://127.0.0.1/ledger"));
  assert.match(html, /612 assessed/);
  assert.match(html, /Operating calculation available/);
  assert.match(html, /Measured consumption/);
  assert.match(html, /WLTP fallback/);
  assert.match(html, /Historical price/);
  assert.match(html, /Customer acquisition \+ resale required/);
  assert.match(html, /month precision/);
  assert.ok(!html.includes("<script>alert(1)</script>"), "model text must be escaped");
  assert.match(html, /id="ledger-filters"/);
  assert.match(html, /Reset filters/);
  assert.match(html, /Compare 2–6 vehicles/);
  assert.equal((html.match(/ledger-group/g) || []).length >= 1, true);
});

test("ledger calc panel renders only for the selected pair with customer fields", () => {
  const at = pair();
  const payload = { pairs: [at], counts: { pairs: 1, groups_unique_ca_ids: 1, AT: 1, DE: 0, operating: 1, total_AT: 416, total_DE: 196, total_unique_ca_ids: 416 }, facets: { makes: ["TestMake"], drivetrains: [] } };
  const html = renderLedgerPage(payload, new URL(`http://127.0.0.1/ledger?calc=${encodeURIComponent(at.key)}`));
  assert.match(html, /id="calc-form"/);
  assert.match(html, /id="calc-customer-acquisition"/);
  assert.match(html, /id="calc-customer-resale"/);
  assert.match(html, /Hypothetical/);
  assert.match(html, /Calculate operating/);
  assert.match(html, /Calculate ownership/);
});

test("buildPayload omits empty customer fields and rejects conflicts", () => {
  const built = buildPayload({
    pairKey: "DE|test.config.bev|ca.test1", mode: "ownership", annualKm: "20000",
    years: "5", tariff: "0.35", start: "2026-12-16", customerAcquisition: "",
    customerResale: "", residualPct: "40",
  });
  assert.equal(built.error, undefined);
  assert.equal(built.payload.market, "DE");
  assert.equal(built.payload.annual_km, 20000);
  assert.equal(built.payload.residual_scenario_pct, 40);
  assert.equal("customer_resale_value_eur" in built.payload, false);
  assert.equal("customer_acquisition_price_eur" in built.payload, false);

  const conflict = buildPayload({
    pairKey: "DE|test.config.bev|ca.test1", mode: "ownership", annualKm: "15000",
    years: "5", tariff: "0.30", customerResale: "10000", residualPct: "40",
  });
  assert.match(conflict.error, /either/);

  const invalid = buildPayload({
    pairKey: "DE|test.config.bev|ca.test1", mode: "operating", annualKm: "abc",
    years: "5", tariff: "0.30",
  });
  assert.match(invalid.error, /annual_km/);
});

test("parsePairKey and formatting helpers", () => {
  assert.deepEqual(parsePairKey("AT|a.b.c|ca.x1"), { market: "AT", config_id: "a.b.c", ca_id: "ca.x1" });
  assert.equal(parsePairKey("bogus"), null);
  assert.equal(formatEUR(1234.5), "€1,234.50");
  assert.equal(formatEUR(null), "—");
  assert.equal(compareSelectionValid(["a", "b"]), true);
  assert.equal(compareSelectionValid(["a"]), false);
  assert.equal(compareSelectionValid(["a", "b", "c", "d", "e", "f", "g"]), false);
});
