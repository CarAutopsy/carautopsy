import assert from "node:assert/strict";
import { test } from "node:test";
import { type FinderItem, findVehicles, toRow } from "../src/lib/finder.ts";

const car = (id: string, price: number | null, battery: number | null, consumption: number | null, in_master = true): FinderItem => ({
  inventory_config_id: id, make: "Make", model: id, variant: null, in_master,
  values: { battery_usable_kwh: battery, wltp_consumption_kwh_100km: consumption, electric_peak_power_kw: 150 },
  markets: { AT: { price: { prefill: price } } },
});
const items = [car("a", 40000, 60, 15), car("b", 30000, 50, 18), car("c", null, 80, 14), car("d", 50000, null, null), car("e", 20000, 40, 16, false)];

test("energy cost per km, range and price per kWh are derived, never invented", () => {
  const r = toRow(items[0], "AT", 0.3);
  assert.equal(r.energyPerKm, 0.045);
  assert.equal(r.rangeKm, 400);
  assert.equal(Math.round(r.pricePerKwh ?? 0), 667);
  const missing = toRow(items[3], "AT", 0.3);
  assert.equal(missing.energyPerKm, null);
  assert.equal(missing.rangeKm, null);
});

test("ranking by energy cost puts the most efficient first and missing values last", () => {
  const rows = findVehicles(items, { market: "AT", tariff: 0.3, sort: "energy_per_km", onlyEstimable: true });
  assert.deepEqual(rows.map((r) => r.item.inventory_config_id), ["c", "a", "b", "d"]);
});

test("range filters exclude vehicles without the value and respect min/max", () => {
  const rows = findVehicles(items, { market: "AT", tariff: 0.3, sort: "price", price: { max: 45000 }, battery: { min: 45 } });
  assert.deepEqual(rows.map((r) => r.item.inventory_config_id), ["b", "a"]);
});

test("blocked vehicles are hidden only when asked", () => {
  assert.equal(findVehicles(items, { market: "AT", tariff: 0.3, sort: "price", onlyEstimable: true }).length, 4);
  assert.equal(findVehicles(items, { market: "AT", tariff: 0.3, sort: "price", onlyEstimable: false }).length, 5);
});

test("full cost per km ranks first when calculated; uncalculated vehicles go last", () => {
  const rows = findVehicles(items, { market: "AT", tariff: 0.3, sort: "full_per_km", onlyEstimable: true, full: { b: 0.41, a: 0.38 } });
  assert.deepEqual(rows.slice(0, 2).map((r) => r.item.inventory_config_id), ["a", "b"]);
  assert.equal(rows[2].fullPerKm, null);
});
