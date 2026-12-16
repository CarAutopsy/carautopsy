import assert from "node:assert/strict";
import { test } from "node:test";
import { references, groupByReference, buildRequest, readLedger, page, createServer } from "../carautopsy-tesla-preview.mjs";

const assume = {
  country: "AT", condition: "new", model: "Model Y", year: "2026",
  registration_date: "2027-01-01", ownership_start: "2027-01-01",
  gross_price_eur: 41970, own_weight_kg: 1906, maximum_mass_kg: 2416,
  continuous_power_kw: 110, consumption_kwh_100km: 14, annual_km: 15000,
  years: 5, electricity_tariff: 0.30, resale: 18000, fees: 0, confirm: true,
};

test("reference families cover both Tesla models with generations and selectable years", () => {
  const ids = new Set(references.map(r => r.id));
  assert.equal(ids.size, references.length);
  assert.ok(references.some(r => r.model === "Model 3" && r.generation === "Pre-Highland"));
  assert.ok(references.some(r => r.model === "Model 3" && r.generation === "Highland"));
  assert.ok(references.some(r => r.model === "Model Y" && r.generation === "Pre-Juniper"));
  assert.ok(references.some(r => r.model === "Model Y" && r.generation === "Juniper" && r.from === 2025));
  for (const r of references) {
    assert.ok(r.from <= r.to);
    assert.equal(typeof r.version, "string");
    if (groupByReference[r.id]) assert.ok(r.version.length > 0);
  }
});

test("buildRequest carries customer assumptions, dates and cash terms to the engine", () => {
  const ref = references.find(r => r.model === "Model Y" && r.generation === "Juniper" && r.version === "RWD (standard)");
  const p = buildRequest({ ...assume, reference: ref.id });
  assert.equal(p.country, "AT");
  assert.equal(p.registration_date, "2027-01-01");
  assert.equal(p.ownership_start, "2027-01-01");
  assert.deepEqual(p.identity, { make: "Tesla", model: "Model Y", variant_name: "RWD (standard)" });
  assert.equal(p.gross_price_eur, 41970);
  assert.equal(p.finance.type, "cash");
  assert.equal(p.finance.acquisition_basis, "gross");
  assert.equal(p.finance.resale_cents, 1800000);
  assert.equal(p.finance.fees_cents, 0);
  assert.equal(p.years, 5);
  assert.equal(p.annual_km, 15000);
});

test("buildRequest rejects unsupported identity, years, dates and unconfirmed inputs", () => {
  const ref = references.find(r => r.model === "Model Y" && r.generation === "Juniper" && r.version === "RWD (standard)");
  assert.throws(() => buildRequest({ ...assume, reference: ref.id, model: "Model 3" }), /vehicle year|reference version/i);
  assert.throws(() => buildRequest({ ...assume, reference: ref.id, year: "2019" }), /year and reference/i);
  assert.throws(() => buildRequest({ ...assume, reference: ref.id, confirm: false }), /confirm/i);
  assert.throws(() => buildRequest({ ...assume, reference: ref.id, ownership_start: "2026-12-31" }), /ownership cannot begin/i);
  assert.throws(() => buildRequest({ ...assume, reference: ref.id, gross_price_eur: 0 }), /gross purchase price/i);
  assert.throws(() => buildRequest({ ...assume, reference: ref.id, years: 5.5 }), /duration/i);
});

test("readLedger verifies the exact reviewed SQLite and JSON snapshot", () => {
  const ledger = readLedger();
  assert.equal(ledger.safeguards ?? undefined, undefined);
  assert.equal(ledger.teslaCount, 24);
  assert.equal(ledger.groups.length, 14);
  assert.equal(ledger.unresolved.length, 1);
  assert.equal(ledger.unresolved[0], "tesla.model-3.standard-rwd.bev");
  assert.ok(ledger.total >= 900);
  assert.ok(ledger.records.every(r => r.prices instanceof Array && r.conflicts instanceof Array));
});

test("page exposes model, generation, year, commercial reference and acquisition controls", () => {
  const html = page();
  for (const id of ["country", "condition", "model", "year", "reference", "generation", "vehicle-title",
                    "gross_price_eur", "registration_date", "ownership_start", "confirm", "calculate", "results"]) {
    assert.ok(html.includes(`id="${id}"`), `missing ${id}`);
  }
  assert.ok(html.includes("financing and leasing are not supported"));
});

test("server only accepts a loopback engine target", () => {
  assert.throws(() => createServer("http://example.com:8000"), /loopback/);
  assert.ok(createServer("http://127.0.0.1:8000"));
});
