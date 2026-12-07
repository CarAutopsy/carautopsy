import assert from "node:assert/strict";
import { test } from "node:test";
import { businessEstimate } from "../src/lib/business.ts";
import { estimateOwnership } from "../src/app/estimate/ownership.mjs";
import { formatEur, loanPayment, recalculate, type Baseline, type Vehicle } from "../src/lib/vehicle.ts";
import { buildCatalogueParams, cardFromDetail, humanizeFieldPath, summarizeCoverage } from "../src/lib/inventory.ts";

const baseline: Baseline = {
  annualKm: 15000,
  years: 5,
  electricity: 0.35,
  petrol: 1.65,
  diesel: 1.55,
  tyreIntervalKm: 30000,
  tyreCost: 800,
};

const vehicle: Vehicle = {
  variant_id: "test.vehicle",
  make: "Test",
  model: "Vehicle",
  variant_name: "Standard",
  powertrain: "bev",
  power_kw: 150,
  co2_gkm: 0,
  list_price_eur: 40000,
  nova_eur: 0,
  motor_tax_monthly_eur: 0,
  energy_5y_eur: 3500,
  maintenance_5y_eur: 750,
  insurance_5y_eur: 5500,
  tyres_5y_eur: 2000,
  inspection_5y_eur: 175,
  total_5y_eur: 11925,
  monthly_eur: 198.75,
  data_confidence: "low",
};

const assumption = {
  annualKm: baseline.annualKm,
  years: baseline.years,
  electricity: baseline.electricity,
  petrol: baseline.petrol,
  diesel: baseline.diesel,
  purchaseDeltaPct: 0,
  depreciationPctPerYear: 0,
  usedCarAgeYears: 3,
  usedCarKm: 45000,
  unexpectedMaintenanceEur: 0,
};

test("published baseline recalculates to the same five-year total", () => {
  const row = recalculate(vehicle, assumption, baseline);
  assert.equal(Math.round(row.total_adjusted_eur * 100), Math.round(vehicle.total_5y_eur * 100));
  assert.equal(Math.round(row.monthly_adjusted_eur * 60 * 100), Math.round(row.total_adjusted_eur * 100));
  assert.equal(row.evidence, "VERIFIED");
});

test("user changes are estimated and energy scales with distance and tariff", () => {
  const row = recalculate(vehicle, { ...assumption, annualKm: 30000, electricity: 0.70 }, baseline);
  assert.equal(row.evidence, "ESTIMATED");
  assert.equal(Math.round(row.energy_5y_eur * 100), Math.round(vehicle.energy_5y_eur * 4 * 100));
});

test("business VAT and tax-shield arithmetic is exact in cents", () => {
  const result = businessEstimate({
    purchase: "25000", resale: "12000", running: "2400", finance: "0", years: "5", annualKm: "12000",
    vatRatePct: "20", deductiblePct: "100", taxRatePct: "25",
  });
  assert.equal(result.total, 2_500_000);
  assert.equal(result.vatRecoverable, 416_667);
  assert.equal(result.taxShield, 300_000);
  assert.equal(result.businessTotal, 1_783_333);
  assert.equal(result.businessMonthly, 29_722);
  assert.equal(result.businessPerKm, 30);
});

test("business percentages fail closed", () => {
  const base = {
    purchase: "25000", resale: "12000", running: "2400", finance: "0", years: "5", annualKm: "12000",
    vatRatePct: "20", deductiblePct: "100", taxRatePct: "25",
  };
  for (const value of ["", "-1", "101", "NaN", "1.234", "1,234"]) {
    assert.throws(() => businessEstimate({ ...base, vatRatePct: value }));
  }
});

test("personal calculator and report formatting preserve monetary parity", () => {
  const result = estimateOwnership({
    purchase: "25000", resale: "12000", running: "2400", finance: "0", years: "5", annualKm: "12000",
  });
  assert.equal(result.total, 2_500_000);
  assert.equal(formatEur(result.total / 100).replace(/\u00a0/g, " "), "€ 25.000,00");
});

test("loan payment is deterministic and rejects non-positive principals", () => {
  assert.equal(Math.round(loanPayment(10000, 0, 10) * 100), 100000);
  assert.equal(loanPayment(0, 5, 12), 0);
  assert.equal(loanPayment(10000, 5, 0), 0);
});

test("coverage counts keep research families separate from catalogue variants", () => {
  const counts = summarizeCoverage({
    catalog_variant_count: 124,
    accepted_count: 5,
    rejected_count: 119,
    research_coverage: { distinct_families_observed: 152, families_researched: 144, families_verified: 0, families_tco_ready: 0 },
  });
  assert.equal(counts.catalogVariants, 124);
  assert.equal(counts.calculationReady, 5);
  assert.equal(counts.rejected, 119);
  assert.equal(counts.familiesResearched, 144);
  assert.equal(counts.familiesVerified, 0);
  assert.equal(counts.familiesTcoReady, 0);
});

test("coverage summary tolerates missing or malformed payloads", () => {
  assert.equal(summarizeCoverage(null).catalogVariants, null);
  assert.equal(summarizeCoverage({ research_coverage: "malformed" }).familiesResearched, null);
  assert.equal(summarizeCoverage({}).calculationReady, null);
});

test("internal schema paths are humanized for customer pages", () => {
  assert.equal(humanizeFieldPath("dimensions.own_weight_kg"), "Curb weight");
  assert.equal(humanizeFieldPath("dimensions.max_permissible_mass_kg"), "Maximum permissible mass");
  assert.equal(humanizeFieldPath("offers.0.purchase_price_excl_vat_eur"), "Purchase price (net)");
  assert.equal(humanizeFieldPath("some.unknown_field_name"), "Unknown field name");
});

test("catalogue query builder omits empty filters and page 0", () => {
  const params = buildCatalogueParams({ q: "Tesla", make: "", model: "Model 3", year: "", powertrain: "bev", body_style: "", page: 0 });
  assert.equal(params.get("q"), "Tesla");
  assert.equal(params.get("model"), "Model 3");
  assert.equal(params.get("powertrain"), "bev");
  assert.equal(params.get("make"), null);
  assert.equal(params.get("page"), null);
  assert.equal(buildCatalogueParams({ page: 2 }).get("page"), "2");
  assert.equal(buildCatalogueParams({}).toString(), "");
});

test("vehicle detail payload maps to a customer card without leaking internals", () => {
  const card = cardFromDetail({
    record: {
      variant_id: "tesla.model-y.hinterradantrieb.rwd",
      identity: { make: "Tesla", model: "Model Y", variant_name: "Hinterradantrieb", powertrain: "bev", body_style: "SUV" },
      offers: [{ list_price_minor: 3999000 }],
    },
    adapter: { accepted: true },
  });
  assert.equal(card?.variant_id, "tesla.model-y.hinterradantrieb.rwd");
  assert.equal(card?.make, "Tesla");
  assert.match(card?.price_label?.replace(/\u00a0/g, " ") ?? "", /39\.990/);
  assert.equal(cardFromDetail({ record: { identity: {} } }), null);
  assert.equal(cardFromDetail({ record: { variant_id: "x", identity: {} } }), null);
  assert.equal(cardFromDetail(null), null);
});
