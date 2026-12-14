import assert from "node:assert/strict";
import { test } from "node:test";
import { businessEstimate } from "../src/lib/business.ts";
import { estimateOwnership } from "../src/app/estimate/ownership.mjs";
import { formatEur, loanPayment, recalculate, type Baseline, type Vehicle } from "../src/lib/vehicle.ts";
import {
  buildCatalogueParams,
  cardFromDetail,
  filterByTcoReadiness,
  firstOfferPriceLabel,
  humanizeFieldPath,
  isTcoReadinessFilter,
  marketPriceLabels,
  photoUrlFromDetail,
  sortCatalogueItems,
  specStrip,
  summarizeCoverage,
  tcoReadinessBadge,
  vehicleMonogram,
  type TcoReadinessFilter,
} from "../src/lib/inventory.ts";
import { filterRows } from "../ledger-data.mjs";
import { page } from "../ledger-preview.mjs";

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

test("readiness pill never inflates held or unverified records", () => {
  assert.deepEqual(tcoReadinessBadge({ accepted: true }), { label: "Calculation-ready", tone: "ready" });
  assert.deepEqual(tcoReadinessBadge({ accepted: false }), { label: "Research Only", tone: "research" });
  assert.deepEqual(tcoReadinessBadge({}), { label: "Research Only", tone: "research" });
  assert.deepEqual(tcoReadinessBadge({ accepted: true, quarantined: true }), { label: "Quarantined", tone: "held" });
  assert.deepEqual(
    tcoReadinessBadge({ accepted: false, tco_ready_markets: ["AT", "DE"] }),
    { label: "Research Only", tone: "research" },
  );
});

test("readiness pill shows explicit per-market TCO readiness only when accepted", () => {
  assert.equal(tcoReadinessBadge({ accepted: true, tco_ready_markets: ["AT", "DE"] }).label, "AT + DE TCO Ready");
  assert.equal(tcoReadinessBadge({ accepted: true, tco_ready_markets: ["at"] }).label, "AT TCO Ready");
  assert.equal(tcoReadinessBadge({ accepted: true, tco_ready_markets: ["DE"] }).label, "DE TCO Ready");
  assert.equal(tcoReadinessBadge({ accepted: true, tco_ready_markets: ["CH", 7, null] }).label, "Calculation-ready");
  assert.equal(tcoReadinessBadge({ accepted: true, tco_ready_markets: "AT" }).label, "Calculation-ready");
});

test("AT / DE price labels use country-tagged offers and never render zero or invented prices", () => {
  const labels = marketPriceLabels([
    { country: "AT", list_price_minor: 3999000 },
    { market: "DE", purchase_price_excl_vat_eur: 35000 },
  ]);
  assert.match(labels.at?.replace(/\u00a0/g, " ") ?? "", /39\.990/);
  assert.equal(labels.de?.replace(/[\u00a0\u202f]/g, " "), "35 000 EUR net");
  assert.deepEqual(marketPriceLabels([{ country: "AT", list_price_minor: 0 }]), { at: null, de: null });
  assert.deepEqual(marketPriceLabels([{ country: "DE", list_price_minor: -5 }]), { at: null, de: null });
  assert.deepEqual(marketPriceLabels([{ list_price_minor: 100000 }]), { at: null, de: null });
  assert.deepEqual(marketPriceLabels(null), { at: null, de: null });
  assert.deepEqual(marketPriceLabels(["malformed", null]), { at: null, de: null });
});

test("first-offer fallback price stays null-safe", () => {
  assert.match(firstOfferPriceLabel([{ list_price_minor: 2500000 }])?.replace(/\u00a0/g, " ") ?? "", /25\.000/);
  assert.equal(firstOfferPriceLabel([{ list_price_minor: 0 }]), null);
  assert.equal(firstOfferPriceLabel([]), null);
  assert.equal(firstOfferPriceLabel(undefined), null);
});

test("spec strip formats available metrics and omits missing ones cleanly", () => {
  const chips = specStrip({
    identity: { powertrain: "bev" },
    energy: { battery_usable_wh: 60000, range_m: { wltp: 430000 } },
    performance: { power_w: 208000 },
  });
  assert.deepEqual(chips, [
    { label: "Powertrain", value: "Battery electric" },
    { label: "Battery", value: "60 kWh" },
    { label: "WLTP range", value: "430 km" },
    { label: "Power", value: "208 kW" },
  ]);
  const partial = specStrip({ identity: { powertrain: "ice_diesel" }, energy: { battery_usable_wh: null }, performance: {} });
  assert.deepEqual(partial, [{ label: "Powertrain", value: "Diesel" }]);
  assert.deepEqual(specStrip(null), []);
  assert.deepEqual(specStrip({}), []);
});

test("spec strip falls back to gross battery and combustion power without inventing values", () => {
  const chips = specStrip({
    energy: { battery_usable_wh: null, battery_gross_wh: 79000 },
    performance: { power_w: null, combustion_engine_power_w: 110000 },
  });
  assert.deepEqual(chips, [
    { label: "Battery", value: "79 kWh" },
    { label: "Power", value: "110 kW" },
  ]);
  assert.deepEqual(specStrip({ energy: { battery_usable_wh: 0 }, performance: { power_w: -1 } }), []);
});

test("monogram derives from real identity and never fabricates one", () => {
  assert.equal(vehicleMonogram("Tesla", "Model 3"), "TM");
  assert.equal(vehicleMonogram("VW", "ID.3"), "VI");
  assert.equal(vehicleMonogram(null, null), "—");
  assert.equal(vehicleMonogram("", "  "), "—");
});

test("photo url requires a reviewed licence and a local asset path", () => {
  const detail = (media: unknown) => ({ record: { extensions: { media } } });
  assert.equal(
    photoUrlFromDetail(detail({ licence_status: "REVIEWED", photo_url: "/media/vehicles/x/front.jpg" })),
    "/media/vehicles/x/front.jpg",
  );
  assert.equal(photoUrlFromDetail(detail({ licence_status: "UNVERIFIED", photo_url: "/media/x.jpg" })), null);
  assert.equal(photoUrlFromDetail(detail({ licence_status: "REVIEWED", photo_url: "https://cdn.example/x.jpg" })), null);
  assert.equal(photoUrlFromDetail(detail({ licence_status: "REVIEWED", photo_url: "//cdn.example/x.jpg" })), null);
  assert.equal(photoUrlFromDetail(detail({ licence_status: "REVIEWED" })), null);
  assert.equal(photoUrlFromDetail({ record: {} }), null);
  assert.equal(photoUrlFromDetail(null), null);
});

const sortItems = [
  { variant_id: "b.no-price", accepted: true, offers: [], missing_mandatory_inputs: [], unavailable_fields: [] },
  { variant_id: "a.cheap", accepted: true, offers: [{ list_price_minor: 2000000 }], missing_mandatory_inputs: [], unavailable_fields: [] },
  { variant_id: "c.dear", accepted: true, offers: [{ list_price_minor: 5000000 }], missing_mandatory_inputs: [], unavailable_fields: [] },
  { variant_id: "d.held", accepted: true, quarantined: true, offers: [{ list_price_minor: 1000000 }], missing_mandatory_inputs: [], unavailable_fields: [] },
];

test("default sort preserves the engine order", () => {
  assert.deepEqual(sortCatalogueItems(sortItems, "default").map((item) => item.variant_id), sortItems.map((item) => item.variant_id));
});

test("price sort is null-safe: missing prices sort last, never as zero", () => {
  const sorted = sortCatalogueItems(sortItems, "price_asc").map((item) => item.variant_id);
  assert.deepEqual(sorted, ["d.held", "a.cheap", "c.dear", "b.no-price"]);
});

test("power sort uses detail records and puts missing power last", () => {
  const details = {
    "a.cheap": { record: { performance: { power_w: 150000 } } },
    "c.dear": { record: { performance: { power_w: 250000 } } },
  };
  const sorted = sortCatalogueItems(sortItems, "power_desc", details).map((item) => item.variant_id);
  assert.deepEqual(sorted, ["c.dear", "a.cheap", "b.no-price", "d.held"]);
  assert.deepEqual(sortCatalogueItems(sortItems, "power_desc").map((item) => item.variant_id), ["a.cheap", "b.no-price", "c.dear", "d.held"]);
});

test("completeness sort ranks held records last and tolerates missing field lists", () => {
  const items = [
    { variant_id: "x.held", accepted: true, quarantined: true, missing_mandatory_inputs: [], unavailable_fields: [] },
    { variant_id: "y.gaps", accepted: false, missing_mandatory_inputs: ["offers.0.list_price_minor"], unavailable_fields: ["energy.range_m.wltp"] },
    { variant_id: "z.full", accepted: true, missing_mandatory_inputs: [], unavailable_fields: [] },
    { variant_id: "w.sparse" },
  ];
  const sorted = sortCatalogueItems(items, "completeness_desc").map((item) => item.variant_id);
  assert.deepEqual(sorted, ["w.sparse", "z.full", "y.gaps", "x.held"]);
});

test("catalogue query builder carries a non-default sort and rejects unknown values", () => {
  assert.equal(buildCatalogueParams({ sort: "price_asc" }).get("sort"), "price_asc");
  assert.equal(buildCatalogueParams({ sort: "default" }).get("sort"), null);
  assert.equal(buildCatalogueParams({ sort: "bogus" }).get("sort"), null);
  assert.equal(buildCatalogueParams({}).get("sort"), null);
});

test("tcoReadiness filter guard accepts only the three canonical values", () => {
  for (const value of ["all", "ready", "research"]) assert.equal(isTcoReadinessFilter(value), true);
  for (const value of ["", "All", "READY", "tco-ready", null, undefined, 7, {}]) {
    assert.equal(isTcoReadinessFilter(value), false);
  }
});

const readinessItems = [
  { variant_id: "ready.plain", accepted: true },
  { variant_id: "ready.markets", accepted: true, quarantined: false },
  { variant_id: "research.plain", accepted: false },
  { variant_id: "held", accepted: true, quarantined: true },
  { variant_id: "unflagged" },
];

test("readiness filter partitions the catalogue without inflating ready counts", () => {
  const all = filterByTcoReadiness(readinessItems, "all");
  const ready = filterByTcoReadiness(readinessItems, "ready");
  const research = filterByTcoReadiness(readinessItems, "research");
  assert.deepEqual(all.map((item) => item.variant_id), readinessItems.map((item) => item.variant_id));
  assert.notEqual(all, readinessItems);
  assert.deepEqual(ready.map((item) => item.variant_id), ["ready.plain", "ready.markets"]);
  assert.deepEqual(research.map((item) => item.variant_id), ["research.plain", "held", "unflagged"]);
  assert.equal(ready.length + research.length, all.length);
  assert.deepEqual(filterByTcoReadiness([], "ready"), []);
});

test("readiness filter fails closed on held, malformed and unknown inputs", () => {
  const malformed = [
    { variant_id: "string-accepted", accepted: "true" },
    { variant_id: "numeric-accepted", accepted: 1 },
    { variant_id: "held-with-markets", accepted: true, quarantined: true },
    { variant_id: "null-flags", accepted: null, quarantined: null },
  ] as unknown as Array<{ accepted?: boolean; quarantined?: boolean }>;
  assert.deepEqual(filterByTcoReadiness(malformed, "ready"), []);
  assert.equal(filterByTcoReadiness(malformed, "research").length, malformed.length);
  assert.deepEqual(filterByTcoReadiness(readinessItems, "bogus" as TcoReadinessFilter), []);
});

test("catalogue query builder deep-links tcoReadiness and omits default or unknown values", () => {
  assert.equal(buildCatalogueParams({ tcoReadiness: "ready" }).get("tcoReadiness"), "ready");
  assert.equal(buildCatalogueParams({ tcoReadiness: "research" }).get("tcoReadiness"), "research");
  assert.equal(buildCatalogueParams({ tcoReadiness: "all" }).get("tcoReadiness"), null);
  assert.equal(buildCatalogueParams({ tcoReadiness: "bogus" }).get("tcoReadiness"), null);
  assert.equal(buildCatalogueParams({}).get("tcoReadiness"), null);
  const combined = buildCatalogueParams({ make: "Tesla", page: 2, sort: "price_asc", tcoReadiness: "ready" });
  assert.equal(combined.get("make"), "Tesla");
  assert.equal(combined.get("page"), "2");
  assert.equal(combined.get("sort"), "price_asc");
  assert.equal(combined.get("tcoReadiness"), "ready");
});

const ledgerFilterRows = [
  { id: "cfg.ready", make: "Tesla", category: "Vehicle configuration", segment: "European commercial", tcoReady: true, fields: [], identifierCodes: [] },
  { id: "cfg.partial", make: "Tesla", category: "Vehicle configuration", segment: "European commercial", tcoReady: false, fields: [], identifierCodes: [] },
  { id: "gap:family", make: "Tesla", category: "Research gap (family only)", segment: "Research gap (family only)", fields: [], identifierCodes: [] },
  { id: "catalog:held", make: "Tesla", category: "Catalogue record", status: "Restricted — specifications withheld", fields: [], identifierCodes: [] },
  { id: "cfg.malformed", make: "Tesla", category: "Vehicle configuration", segment: "European commercial", tcoReady: "yes", fields: [], identifierCodes: [] },
];

test("ledger research filter keeps every non-ready record and never inflates readiness", () => {
  const research = filterRows(ledgerFilterRows, "", "", "", "", "research").map((row: { id: string }) => row.id);
  assert.deepEqual(research, ["cfg.partial", "gap:family", "catalog:held", "cfg.malformed"]);
  const ready = filterRows(ledgerFilterRows, "", "", "", "", "ready").map((row: { id: string }) => row.id);
  assert.deepEqual(ready, ["cfg.ready"]);
  const all = filterRows(ledgerFilterRows, "", "", "", "", "");
  assert.equal(all.length, ledgerFilterRows.length);
  const combined = filterRows(ledgerFilterRows, "", "Tesla", "", "European commercial", "research");
  assert.deepEqual(combined.map((row: { id: string }) => row.id), ["cfg.partial", "cfg.malformed"]);
});

const previewCounts = {
  distinct_manufacturers: 2,
  unique_configurations: 3,
  average_completeness_score: 50,
  configs_with_price: 1,
  configs_with_power: 2,
  configs_with_battery: 2,
  nexus_eligible_issues: 0,
  sqlite_table_counts: { identifier_observations: 0 },
  segments: {},
  tco_ready_count: 1,
  tco_scenario_count: 20,
  tco_near_ready_count: 5,
  family_gaps: 7,
  first100_families_total: 100,
  first100_families_with_configs: 93,
};

const previewData = { rows: [], ownerInternal: false, tcoScenarios: [], counts: previewCounts };

test("preview summary reads FIRST100 coverage and TCO counts from the payload, not a baseline", () => {
  const html = page(previewData, new URL("http://127.0.0.1/"));
  assert.ok(html.includes("20 EV Op. + Tax Scenarios"));
  assert.ok(html.includes("1 statutory TCO-ready (5 near-ready)"));
  assert.ok(html.includes("FIRST100 families: 93 of 100 populated, 7 unpopulated gaps"));
  const sparse = page(
    { ...previewData, counts: { ...previewCounts, tco_scenario_count: undefined, first100_families_total: undefined, first100_families_with_configs: undefined, family_gaps: undefined } },
    new URL("http://127.0.0.1/"),
  );
  assert.ok(sparse.includes("UNKNOWN EV Op. + Tax Scenarios"));
  assert.ok(!sparse.includes("10 EV Op. + Tax Scenarios"));
  assert.ok(sparse.includes("FIRST100 families: UNKNOWN of UNKNOWN populated, UNKNOWN unpopulated gaps"));
});

test("preview offers a Research Only readiness option with a clean deep link and empty state", () => {
  const html = page(previewData, new URL("http://127.0.0.1/?tco=research"));
  assert.ok(html.includes('<option value="research" selected>Research Only (not TCO-ready)</option>'));
  assert.ok(html.includes('class="empty-state" role="status"'));
  assert.ok(html.includes("<strong>TCO readiness:</strong> Research Only (not TCO-ready)"));
  assert.ok(html.includes('<a href="/" id="reset-filters" class="reset-filters">Reset all filters</a>'));
  const combined = page(previewData, new URL("http://127.0.0.1/?tco=research&make=Tesla&segment=European+commercial"));
  assert.ok(combined.includes('<strong>Make:</strong> <span style="display:inline-flex;align-items:center;gap:5px"><img src="/brand-logos/tesla.png" alt="" width="20" height="20" loading="lazy"'));
  assert.match(combined, /<strong>Make:<\/strong> <span[^>]*><img src="\/brand-logos\/tesla\.png"[^>]*>Tesla<\/span>/);
  assert.ok(combined.includes("<strong>Segment:</strong> European commercial"));
  assert.ok(combined.includes("<strong>TCO readiness:</strong> Research Only (not TCO-ready)"));
});
