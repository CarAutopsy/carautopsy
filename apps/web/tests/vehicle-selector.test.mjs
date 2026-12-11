import test from "node:test";
import assert from "node:assert/strict";
import {
  POPULAR_MAKES,
  SALE_STATUS,
  YEAR_UNSPECIFIED,
  TYPE_ALL,
  buildSelectorRecord,
  buildSelectorIndex,
  getMakeOptions,
  getModelOptions,
  getYearOptions,
  getTypeOptions,
  getEngineOptions,
} from "../vehicle-selector.mjs";

const SAMPLE_LEDGER_ROWS = [
  {
    id: "tesla.model-3.highland.long-range-awd.my2023.bev",
    make: "Tesla",
    model: "Model 3",
    name: "Tesla Model 3 (Highland) Long Range AWD",
    powertrain: "BEV",
    segment: "European commercial",
    price: 49990,
    power: 366,
    tcoReady: true,
    tcoScenarios: [{ config_id: "tesla.model-3.highland.long-range-awd.my2023.bev", market: "DE" }],
    fields: [
      ["Generation", "Highland"],
      ["Model year", "2023"],
      ["Body style", "sedan"],
      ["Powertrain", "BEV"],
      ["Price (AT)", "€49,990 · uvp gross · 2026-12"],
    ],
  },
  {
    id: "tesla.model-3.highland.rwd.my2025.bev",
    make: "Tesla",
    model: "Model 3",
    name: "Tesla Model 3 (Highland) RWD",
    powertrain: "BEV",
    segment: "European commercial",
    price: 40990,
    power: 208,
    tcoReady: false,
    tcoScenarios: [],
    fields: [
      ["Generation", "Highland"],
      ["Model year", "2025"],
      ["Body style", "sedan"],
      ["Price (AT)", "€40,990 · uvp gross · 2026-12"],
    ],
  },
  // Shadow duplicate without price or model_year should be suppressed cleanly.
  {
    id: "tesla.model-3.highland.long-range-awd.bev",
    make: "Tesla",
    model: "Model 3",
    name: "Tesla Model 3 (Highland) Long Range AWD",
    powertrain: "BEV",
    segment: "European commercial",
    price: null,
    power: null,
    tcoReady: false,
    tcoScenarios: [],
    fields: [["Generation", "Highland"], ["Powertrain", "BEV"]],
  },
  // Discontinued Pre-Highland (2021) must stay out of "new" mode and appear in "used" mode.
  {
    id: "tesla.model-3.pre-highland.long-range-awd.my2021.bev",
    make: "Tesla",
    model: "Model 3",
    name: "Tesla Model 3 (Pre-Highland) Long Range AWD",
    powertrain: "BEV",
    segment: "Historical research",
    price: 58990,
    power: 324,
    tcoReady: false,
    tcoScenarios: [],
    fields: [
      ["Generation", "Pre-Highland"],
      ["Model year", "2021"],
      ["Body style", "sedan"],
      ["Price (DE)", "€58,990 · historical list price · 2022-06"],
    ],
  },
  {
    id: "tesla.model-3.unnamed-year.bev",
    make: "Tesla",
    model: "Model 3",
    name: "Tesla Model 3 Standard",
    powertrain: "BEV",
    segment: "European commercial",
    price: null,
    power: null,
    tcoReady: false,
    tcoScenarios: [],
    fields: [["Powertrain", "BEV"]],
  },
  {
    id: "vw.id3.style.bev",
    make: "Volkswagen",
    model: "ID.3",
    name: "Volkswagen ID.3 Style 79 kWh",
    powertrain: "BEV",
    segment: "European commercial",
    price: 48490,
    power: 150,
    tcoReady: true,
    tcoScenarios: [{ config_id: "vw.id3.style.bev", market: "AT" }],
    fields: [["Body style", "hatchback"], ["Model year", "2026"]],
  },
  {
    id: "gap:skipped-family",
    make: "Audi",
    model: "Q6",
    name: "Audi Q6 e-tron",
    fields: [],
  },
];

test("buildSelectorIndex deduplicates shadow rows and assigns production spans and sale status", () => {
  const index = buildSelectorIndex(SAMPLE_LEDGER_ROWS);
  assert.equal(index.some(r => r.id.startsWith("gap:")), false);
  // Shadow empty duplicate for Long Range AWD removed
  assert.equal(index.some(r => r.id === "tesla.model-3.highland.long-range-awd.bev"), false);
  assert.equal(index.length, 5);

  const lrawd = index.find(r => r.id === "tesla.model-3.highland.long-range-awd.my2023.bev");
  assert.equal(lrawd.productionFrom, 2023);
  assert.equal(lrawd.productionTo, null);
  assert.equal(lrawd.saleStatus, SALE_STATUS.ACTIVE_NEW);
  assert.equal(lrawd.priceYear, 2026);
  assert.equal(lrawd.productionSpanLabel, "from 2023 (end not recorded)");

  const disc = index.find(r => r.id === "tesla.model-3.pre-highland.long-range-awd.my2021.bev");
  assert.equal(disc.saleStatus, SALE_STATUS.DISCONTINUED);
  assert.equal(disc.productionFrom, 2021);
  assert.equal(disc.productionTo, null);
});

test("production spans match 2026 in New mode and expose discontinued models only in Used mode", () => {
  // yearGroups stands in for the engine's year projection.
  const index = buildSelectorIndex(SAMPLE_LEDGER_ROWS).map(r => ({ ...r, yearGroups: Object.fromEntries(
    r.productionFrom === null ? [] : Array.from({ length: (r.productionTo ?? r.productionFrom) - r.productionFrom + 1 }, (_, i) => [r.productionFrom + i, "possible"])) }));

  const makes = getMakeOptions(index, "new");
  assert.equal(makes.popular[0], POPULAR_MAKES[0]); // Volkswagen first
  assert.deepEqual(makes.popular, ["Volkswagen", "Tesla"]);

  const models = getModelOptions(index, "tesla", "new");
  assert.deepEqual(models, ["Model 3"]);

  // An unrecorded end covers only the start year (D3); 2021 Pre-Highland is excluded.
  const newYears = getYearOptions(index, "Tesla", "Model 3", "new");
  assert.deepEqual(newYears.years, [2025, 2023]);
  assert.equal(newYears.years.includes(2021), false);
  assert.equal(newYears.hasUnspecified, true);

  // In USED mode: 2021 discontinued Pre-Highland IS included.
  const usedYears = getYearOptions(index, "Tesla", "Model 3", "used");
  assert.equal(usedYears.years.includes(2021), true);

  // 2025 returns only the 2025 record; the 2023 record is not stretched forward.
  const types2025 = getTypeOptions(index, "Tesla", "Model 3", "2025", "new");
  assert.deepEqual(types2025.types, ["Sedan (Highland)"]);
  assert.equal(types2025.hasAllFallback, false);
  const engines2025 = getEngineOptions(index, "Tesla", "Model 3", "2025", "Sedan (Highland)", "new");
  assert.deepEqual(engines2025.map(e => e.id), ["tesla.model-3.highland.rwd.my2025.bev"]);

  // Selecting 2021 in USED mode finds Pre-Highland.
  const usedEngines2021 = getEngineOptions(index, "Tesla", "Model 3", "2021", "Sedan (Pre-Highland)", "used");
  assert.equal(usedEngines2021.length, 1);
  assert.equal(usedEngines2021[0].id, "tesla.model-3.pre-highland.long-range-awd.my2021.bev");

  // The unknown-year group holds only records without a start year, never year matches.
  const unknown = getEngineOptions(index, "Tesla", "Model 3", YEAR_UNSPECIFIED, TYPE_ALL, "new");
  assert.equal(unknown.length, 1);
  assert.ok(unknown.every(r => r.productionFrom === null));
  assert.equal(newYears.years.length, 2);
});

test("buildSelectorRecord supports canonical /engine/vehicles items", () => {
  const rec = buildSelectorRecord({
    variant_id: "kia.ev3.air.bev",
    make: "Kia",
    model: "EV3",
    variant_name: "Air Standard Range",
    powertrain: "BEV",
    accepted: true,
    identity: { model_year_from: 2025, body_style: "suv" },
    offers: [{ country: "AT", list_price_minor: 3749000 }],
  });
  assert.equal(rec.make, "Kia");
  assert.equal(rec.productionFrom, 2025);
  assert.equal(rec.saleStatus, SALE_STATUS.ACTIVE_NEW);
  assert.equal(rec.typeLabel, "Suv");
  assert.equal(rec.priceLabel, "AT €37,490");
  assert.equal(rec.tcoReady, true);
});
