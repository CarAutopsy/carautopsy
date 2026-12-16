import test from "node:test";
import assert from "node:assert/strict";
import { translateToGerman, LANG_SCRIPT } from "../preview-i18n.mjs";
import { page } from "../ledger-preview.mjs";

test("interface strings translate to German, data stays untouched", () => {
  assert.equal(translateToGerman("Manufacturer"), "Hersteller");
  assert.equal(translateToGerman(" Reset filters"), " Zurücksetzen".replace("Zurücksetzen", "Filter zurücksetzen"));
  assert.equal(translateToGerman("TCO Ready (94)"), "TCO-bereit (94)");
  assert.equal(translateToGerman("1,316 matching records · Showing 1–120 of 1316"), "1,316 passende Einträge · Angezeigt 1–120 von 1316");
  assert.equal(translateToGerman("BYD ATTO 3 Comfort"), "BYD ATTO 3 Comfort");
});

test("client script is valid JavaScript", () => {
  const body = LANG_SCRIPT.replace(/^<script>/, "").replace(/<\/script>$/, "");
  assert.doesNotThrow(() => new Function(body));
});

test("preview page carries the DE/EN toggle and script", () => {
  const html = page({ rows: [], counts: {}, tcoScenarios: [], ownerInternal: false }, new URL("http://x/"));
  assert.match(html, /class="lang-toggle no-print" role="group" aria-label="Language"/);
  assert.match(html, /carautopsy-lang/);
});
