import assert from "node:assert/strict";
import { test } from "node:test";
import { MONEY_LOCALES, formatEur, kwFromWatts, kwhFromWh, kwhPer100kmFromWhKm, kmFromMetres } from "../src/lib/format.ts";

// Intl groups thousands with U+00A0/U+202F depending on the ICU data; compare on plain spaces.
const plain = (s: string) => s.replace(/[\u00a0\u202f]/g, " ");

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

test("money follows the selected language: one style per language, never mixed on a page", () => {
  assert.equal(plain(formatEur(478.53, "en")), "€478.53");
  assert.equal(plain(formatEur(0.38, "en")), "€0.38");
  assert.equal(plain(formatEur(478.53, "de")), "€ 478,53");
  assert.equal(plain(formatEur(0.38, "de")), "€ 0,38");
  assert.equal(plain(formatEur(1234.5, "fr", 0)), "1 235 €");
});

test("every language has a locale and formats a per-km price with the same separator throughout", () => {
  for (const lang of Object.keys(MONEY_LOCALES)) {
    const values = [478.53, 0.38, 0.045, 12.5].map((v) => plain(formatEur(v, lang, 3)));
    for (const out of values) {
      assert.equal(out.match(/€/g)?.length, 1, `${lang}: exactly one currency symbol in "${out}"`);
      assert.match(out, /\d/);
    }
    const separators = values.map((v) => (v.includes(",") ? "," : "."));
    assert.equal(new Set(separators).size, 1, `${lang}: one decimal separator, got ${values.join(" / ")}`);
  }
});

test("an unknown language falls back to English and a missing value is never shown as zero", () => {
  assert.equal(plain(formatEur(478.53, "zz")), "€478.53");
  for (const value of [null, undefined, "", "478.53", false, NaN, Infinity]) {
    assert.equal(formatEur(value, "en"), "–");
    assert.equal(formatEur(value, "de"), "–");
  }
});
