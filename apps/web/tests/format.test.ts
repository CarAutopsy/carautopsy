import assert from "node:assert/strict";
import { test } from "node:test";
import { kwFromWatts, kwhFromWh, kwhPer100kmFromWhKm, kmFromMetres } from "../src/lib/format.ts";

test("missing and nonphysical vehicle measurements are never formatted as zero", () => {
  for (const format of [kwFromWatts, kwhFromWh, kwhPer100kmFromWhKm, kmFromMetres]) {
    for (const value of [null, undefined, "", "0", "1000", false, true, 0, -1, NaN, Infinity]) {
      assert.equal(format(value), "Unavailable");
    }
  }
});

test("valid measurements retain correct unit conversions", () => {
  assert.equal(kwFromWatts(78000), "78 kW");
  assert.equal(kwhFromWh(52000), "52 kWh");
  assert.equal(kwhPer100kmFromWhKm(173), "17.3 kWh/100 km");
  assert.equal(kmFromMetres(400000), "400 km");
});
