import test from "node:test";
import assert from "node:assert/strict";
import {
  SUPPORTED_LOCALES,
  TRANSLATIONS,
  resolveLocale,
  t,
  translateBodyStyle,
  translateTypeLabel,
} from "../i18n.mjs";

test("DACH locales normalize cleanly and cover identical label keys", () => {
  assert.deepEqual(SUPPORTED_LOCALES, ["en", "de", "fr", "it"]);
  assert.equal(resolveLocale("de-AT"), "de");
  assert.equal(resolveLocale("de-CH"), "de");
  assert.equal(resolveLocale("fr-CH"), "fr");
  assert.equal(resolveLocale("it-CH"), "it");
  assert.equal(resolveLocale("es-ES"), "en");
  assert.equal(resolveLocale(null), "en");

  const enKeys = Object.keys(TRANSLATIONS.en).sort();
  for (const loc of SUPPORTED_LOCALES) {
    assert.deepEqual(Object.keys(TRANSLATIONS[loc]).sort(), enKeys, `Key parity mismatch for ${loc}`);
    assert.deepEqual(
      Object.keys(TRANSLATIONS[loc].bodyStyles).sort(),
      Object.keys(TRANSLATIONS.en.bodyStyles).sort(),
      `Body style key parity mismatch for ${loc}`,
    );
  }
});

test("DACH UI and canonical body_style labels translate cleanly", () => {
  assert.equal(t("de", "stepMake"), "Fahrzeugmarke");
  assert.equal(t("fr", "stepMake"), "Marque");
  assert.equal(t("it", "stepMake"), "Marca");

  assert.equal(translateBodyStyle("en", "sedan"), "Sedan");
  assert.equal(translateBodyStyle("de", "sedan"), "Limousine");
  assert.equal(translateBodyStyle("fr", "sedan"), "Berline");
  assert.equal(translateBodyStyle("it", "sedan"), "Berlina");

  assert.equal(translateTypeLabel("de", "sedan", "Highland", "Sedan (Highland)"), "Limousine (Highland)");
  assert.equal(translateTypeLabel("fr", "wagon", null, "Wagon"), "Break");
  assert.equal(translateTypeLabel("it", "wagon", "Avant", "Wagon (Avant)"), "Station Wagon (Avant)");
});
