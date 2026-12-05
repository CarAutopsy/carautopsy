// node --test --experimental-strip-types tests/  (Node >= 22.6; native in Node >= 23.6)
import assert from "node:assert/strict";
import { test } from "node:test";
import { anniversary, dueDates, lineClasses, periodEnd, totalEvidence, weakest } from "../src/lib/inspections.ts";

const AT = [3, 2, 1, 1, 1];

test("A1 new car, 5 years: one inspection (half-open)", () => {
  assert.deepEqual(dueDates("2026-03-01", AT, 0, 5), ["2029-03-01"]);
});

test("A2 first due date on the end boundary is excluded", () => {
  assert.deepEqual(dueDates("2026-03-01", AT, 0, 3), []);
});

test("A3 used car bought at age 4 counts four", () => {
  assert.deepEqual(dueDates("2022-06-15", AT, 4, 5), ["2027-06-15", "2028-06-15", "2029-06-15", "2030-06-15"]);
});

test("A5 due date on the start day belongs to the period", () => {
  assert.deepEqual(dueDates("2023-04-20", AT, 3, 1), ["2026-04-20"]);
});

test("A6 and A10 leap-day anchor", () => {
  assert.deepEqual(dueDates("2024-02-29", AT, 0, 6), ["2027-02-28", "2029-02-28"]);
  assert.deepEqual(anniversary({ y: 2024, m: 2, d: 29 }, 4), { y: 2028, m: 2, d: 29 });
});

test("A9 long horizon", () => {
  const dates = dueDates("2010-05-01", AT, 15, 10);
  assert.equal(dates?.length, 10);
});

test("invalid inputs refuse instead of guessing", () => {
  assert.equal(dueDates("2026-02-30", AT, 0, 5), null);
  assert.equal(dueDates("not a date", AT, 0, 5), null);
  assert.equal(dueDates("2026-03-01", [], 0, 5), null);
  assert.equal(dueDates("2026-03-01", [3, 0], 0, 5), null);
  assert.equal(dueDates("2026-03-01", AT, -1, 5), null);
});

const PUBLISHED = {
  nova: "STATUTORY", motor_tax: "STATUTORY", energy: "UNSOURCED_DEFAULT", maintenance: "UNSOURCED_DEFAULT",
  insurance: "UNSOURCED_DEFAULT", tyres: "UNSOURCED_DEFAULT", inspection: "UNSOURCED_DEFAULT",
};

test("B6 an unadjusted total with unsourced lines is never VERIFIED", () => {
  const classes = lineClasses(PUBLISHED, {});
  assert.equal(totalEvidence(classes, "verified"), "UNSOURCED_DEFAULT");
});

test("B7 a user-set price makes energy USER_ASSUMPTION, others unchanged", () => {
  const classes = lineClasses(PUBLISHED, {}, { energy: true });
  assert.equal(classes?.energy, "USER_ASSUMPTION");
  assert.equal(classes?.inspection, "UNSOURCED_DEFAULT");
  assert.equal(classes?.insurance, "UNSOURCED_DEFAULT");
  // Changing only one of several inputs (annual km) keeps the weaker class.
  assert.equal(lineClasses(PUBLISHED, { tyres: true })?.tyres, "UNSOURCED_DEFAULT");
  assert.equal(lineClasses({ ...PUBLISHED, tyres: "MARKET_ESTIMATE" }, { tyres: true })?.tyres, "USER_ASSUMPTION");
});

test("B9 an artifact without provenance renders as UNLABELLED", () => {
  assert.equal(lineClasses(undefined, {}), null);
  assert.equal(lineClasses({ nova: "STATUTORY" }, {}), null);
  assert.equal(lineClasses({ ...PUBLISHED, nova: "VERIFIED" }, {}), null);
  assert.equal(lineClasses({ ...PUBLISHED, nova: "constructor" }, {}), null);
  assert.equal(totalEvidence(null, "verified"), "UNLABELLED");
});

test("all-statutory totals stay qualified on a draft pack", () => {
  const all = Object.fromEntries(Object.keys(PUBLISHED).map((k) => [k, "STATUTORY"]));
  assert.equal(totalEvidence(lineClasses(all, {}), "draft"), "STATUTORY (DRAFT PACK)");
  assert.equal(totalEvidence(lineClasses(all, {}), "verified"), "STATUTORY");
});

test("weakest class ordering", () => {
  assert.equal(weakest(["STATUTORY", "MARKET_ESTIMATE"]), "MARKET_ESTIMATE");
  assert.equal(weakest(["USER_ASSUMPTION", "UNSOURCED_DEFAULT"]), "UNSOURCED_DEFAULT");
  assert.equal(weakest([]), null);
});

test("fractional horizons keep the schedule instead of falling back", () => {
  // CodeRabbit #222: 2.5 years used to return null and revert to per-year scaling.
  assert.deepEqual(dueDates("2026-03-01", AT, 0, 2.5), []);
  assert.deepEqual(dueDates("2026-03-01", AT, 0, 3.5), ["2029-03-01"]);
  assert.deepEqual(dueDates("2022-06-15", AT, 4, 1.5), ["2027-06-15"]);
  assert.deepEqual(periodEnd({ y: 2026, m: 3, d: 1 }, 2.5), { y: 2028, m: 8, d: 31 });
  assert.equal(dueDates("2026-03-01", AT, 0, Number.NaN), null);
  assert.equal(dueDates("2026-03-01", AT, 0, 0), null);
});
