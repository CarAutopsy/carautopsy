// Live-browser acceptance for the recovered exact-vehicle handoff (PR #340).
// Requires engine 127.0.0.1:8000, single-car app 127.0.0.1:3199 and the
// preserved Tesla preview 127.0.0.1:3001.
import assert from "node:assert/strict";
import { chromium } from "playwright";

const BASE = process.env.HANDOFF_URL || "http://127.0.0.1:3199";
const TESLA = process.env.TESLA_PREVIEW_URL || "http://127.0.0.1:3001";
const VARIANT = "tesla.model-y.hinterradantrieb.rwd";
const results = { checks: [], blockers: [] };
const ok = (name, detail) => { results.checks.push({ name, detail }); console.log("PASS", name, "-", detail); };
const blocked = (name, detail) => { results.blockers.push({ name, detail }); console.log("BLOCKED", name, "-", detail); };

const browser = await chromium.launch({ headless: true });
try {
  const page = await browser.newPage();
  const responses = [];
  page.on("response", response => {
    if (/\/(scenario|finance|estimate-bev)$/.test(response.url())) responses.push(response);
  });
  const bodies = async () => {
    await page.waitForTimeout(200);
    const out = [];
    for (const response of responses) {
      out.push({ url: response.url(), body: await response.json().catch(() => null) });
    }
    return out;
  };

  // 1. Catalogue-backed calculation with exact identity.
  await page.goto(`${BASE}/ownership?select=${VARIANT}&market=AT`, { waitUntil: "load" });
  await page.waitForFunction(() => {
    const el = document.getElementById("fw-vehicle");
    return el && !/Loading|unavailable/i.test(el.textContent);
  }, null, { timeout: 20000 });
  const identity = (await page.textContent("#fw-vehicle")) || "";
  assert.match(identity, /Tesla/);
  assert.match(identity, /Model Y/);
  assert.match(identity, /Hinterradantrieb/);
  assert.match(identity, /AT/);
  await page.click("#fw-calc");
  await page.waitForFunction(() => /Engine calculation complete/.test(document.getElementById("fw-status")?.textContent || ""), null, { timeout: 20000 });
  const calls = await bodies();
  const scenario = calls.filter(c => c.url.endsWith("/engine/scenario"));
  const finance = calls.filter(c => c.url.endsWith("/engine/finance"));
  assert.equal(scenario.length, 1);
  const t = scenario[0].body.tco;
  assert.equal(scenario[0].body.variant_id, VARIANT);
  assert.equal(t.variant_id, VARIANT);
  assert.equal(t.make, "Tesla");
  assert.equal(t.model, "Model Y");
  assert.equal(t.variant_name, "Hinterradantrieb");
  assert.equal(finance.length, 1);
  const output = (await page.textContent("#fw-output")) || "";
  assert.match(output, /Total economic ownership cost/);
  assert.equal((await page.textContent("#fw-vehicle")) || "", identity, "identity must not change after calculation");
  ok("catalogue-backed exact identity", `${identity.trim()} → ${t.variant_id} / ${t.make} ${t.model} ${t.variant_name}`);

  // 2. Blocked configuration: selected market has no offer for this exact vehicle.
  await page.goto(`${BASE}/ownership?select=${VARIANT}&market=DE`, { waitUntil: "load" });
  await page.waitForFunction(() => {
    const el = document.getElementById("fw-vehicle");
    return el && !/Loading/i.test(el.textContent);
  }, null, { timeout: 20000 });
  await page.waitForFunction(() => /not eligible for ownership calculation in DE/i.test(document.getElementById("fw-status")?.textContent || ""), null, { timeout: 10000 });
  assert.equal(await page.isDisabled("#fw-calc"), true, "blocked configuration must not be calculable");
  blocked("no DE offer for exact variant", (await page.textContent("#fw-status")) || "");

  // 3. Customer-assumption estimate from an exact ledger record (Batch 13 engine route).
  await page.goto(`${BASE}/ownership?ledger=tesla.model-y.juniper.long-range-awd.my2025.bev&market=AT`, { waitUntil: "load" });
  await page.waitForSelector("#fw-est-gross_price_eur", { timeout: 20000 });
  await page.fill("#fw-est-gross_price_eur", "54990");
  await page.fill("#fw-est-own_weight_kg", "2020");
  await page.fill("#fw-est-maximum_mass_kg", "2520");
  await page.fill("#fw-est-continuous_power_kw", "338");
  await page.fill("#fw-est-consumption_kwh_100km", "15");
  await page.click("#fw-calc");
  await page.waitForFunction(() => /Ownership estimate calculated/.test(document.getElementById("fw-status")?.textContent || ""), null, { timeout: 20000 });
  const estimateCalls = (await bodies()).filter(c => c.url.endsWith("/engine/estimate-bev"));
  assert.ok(estimateCalls.length >= 1, "estimate route must be used");
  const est = estimateCalls.at(-1).body;
  assert.equal(est.estimate, true);
  assert.equal(est.tco.data_confidence, "USER_ASSUMPTION");
  assert.equal(est.tco.model, "Model Y");
  assert.equal(est.tco.variant_name, "Long Range AWD");
  assert.equal(est.tco.list_price_eur, 54990);
  ok("customer-assumption estimate", `USER_ASSUMPTION · ${est.tco.model} ${est.tco.variant_name} · €${est.tco.list_price_eur}`);

  // 4. Preserved Tesla preview from Batch 13 still serves its reviewed ledger.
  const preview = await browser.newPage();
  await preview.goto(TESLA, { waitUntil: "load" });
  await preview.waitForFunction(() => /Tesla records/.test(document.getElementById("ledger-summary")?.textContent || ""), null, { timeout: 15000 });
  ok("preserved Tesla preview", (await preview.textContent("#ledger-summary")) || "");

  results.status = "ACCEPTED";
} catch (error) {
  results.status = "FAILED";
  results.error = String(error?.stack || error);
  console.error(results.error);
  process.exitCode = 1;
} finally {
  await browser.close();
  console.log("HANDOFF_ACCEPTANCE " + JSON.stringify(results, null, 2));
}
