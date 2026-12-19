// 34 browser journeys against the running first-drive shadow site (see docs/shadow/FIRST_DRIVE.md),
// plus 8 First Ten design journeys (acknowledgement gate, finder comparison, A4 summary, English money format)
// run once on desktop and once at 375 px mobile.
// usage: BASE=http://127.0.0.1:3199 OUT=<dir> CHROME=<path to chrome/edge, optional> node e2e/first-drive-journeys.mjs
import { chromium } from "playwright";
import fs from "fs";
import path from "path";

const base = process.env.BASE ?? "http://127.0.0.1:3199";
const out = process.env.OUT ?? "first-drive-out";
fs.mkdirSync(out, { recursive: true });
const MY = "tesla.model-y.juniper.standard-rwd.bev";
const DOLPHIN = "byd.dolphin.eu-2026.comfort-60-4-kwh.fwd.bev";
const G6 = "xpeng.g6.oct-2026-facelift.rwd-standard-range.bev";
const P7 = "xpeng.p7-plus.oct-2026.rwd-long-range.bev";
const OMODA = "omoda.5-ev.b005-de-2026.exclusive-61-kwh.fwd.bev";
// any config the gateway blocks for a missing drivetrain (was jaecoo.5.bev.bev, folded by R-INT-037)
let JAECOO = "jaecoo.5.bev.bev";
const results = [];
let failures = 0;

const launch = { args: ["--no-sandbox"] };
if (process.env.CHROME) launch.executablePath = process.env.CHROME; else launch.channel = "chrome";
const browser = await chromium.launch(launch);
const ctx = await browser.newContext({ viewport: { width: 1280, height: 1100 } });
const page = await ctx.newPage();
const api = [];
page.on("response", (r) => { if (r.url().includes("/api/shadow/")) api.push(`${r.request().method()} ${new URL(r.url()).pathname.replace(/[0-9a-f]{64}/, "<sha>")} ${r.status()}`); });
const configs = await (await ctx.request.get(base + "/api/shadow/configs")).json();
JAECOO = ((configs.items || configs).find((i) => i.blocker && /drivetrain/.test(i.blocker)) || {}).inventory_config_id || JAECOO;
const catalogue = configs.items, latestYear = Number(String(configs.as_of ?? "2026").slice(0, 4));
const byId = Object.fromEntries(catalogue.map((i) => [i.inventory_config_id, i]));
// Years a configuration is offered in, newest first (mirrors src/app/vehicle-selection.ts: merged rows carry a span).
const yearsOf = (c) => { if (c.model_year_from != null) { const out = []; for (let y = c.model_year_to ?? latestYear; y >= c.model_year_from; y--) out.push(String(y)); return out; }
  return [c.model_year == null ? "unknown" : String(c.model_year)]; };
const teslaCount = catalogue.filter((i) => i.make === "Tesla").length, teslaBlocked = catalogue.filter((i) => i.make === "Tesla" && !i.in_master).length;

async function choose(id, market = "AT") {
  const c = byId[id];
  await page.goto(base + "/", { waitUntil: "networkidle" });
  await page.selectOption("select[name=make]", c.make);
  await page.selectOption("select[name=model]", c.model);
  // newest year the configuration covers (merged rows carry a span; open span ends at the ledger's as-of year)
  await page.selectOption("select[name=model_year]", yearsOf(c)[0]);
  await page.selectOption("select[name=variant]", id);
  await page.selectOption("select[name=market]", market);
  await page.waitForTimeout(150);
  if (await page.locator("input[name=ack_uncertain]").count()) await page.check("input[name=ack_uncertain]");
}
const set = async (name, v) => page.fill(`[name=${name}]`, String(v));
async function calculate() {
  await page.click("[data-testid=calculate]");
  await page.waitForSelector("[data-testid=result], [data-testid=blocked]", { timeout: 30000 });
  if (await page.locator("[data-testid=result]").count() === 0) return { blocked: (await page.locator("[data-testid=blocked]").innerText()).replace(/\s+/g, " ") };
  const t = async (id) => (await page.locator(`[data-testid=${id}]`).innerText()).replace(/\s+/g, " ");
  const checks = await page.locator("[data-testid=consistency] li").allInnerTexts();
  return { monthly: await t("monthly"), perkm: await t("perkm"), operating: await t("operating"), economic: await t("economic"), checks: checks.length,
           report: await page.locator("[data-testid=report-link]").getAttribute("href") };
}
async function step(name, expect, fn) {
  api.length = 0; let r = {}, ok = true, note = "";
  try { r = (await fn()) ?? {}; const verdict = expect(r); ok = verdict === true; note = ok ? "" : String(verdict); } catch (e) { ok = false; note = String(e).split("\n")[0]; }
  await page.screenshot({ path: path.join(out, name + ".png"), fullPage: true });
  if (!ok) failures++;
  results.push({ name, ok, note, api: [...api], ...r });
  console.log(ok ? "PASS" : "FAIL", name, note, JSON.stringify(r).slice(0, 200));
}
const figures = (r) => r.checks === 9 && /\d/.test(r.monthly) && /\d/.test(r.operating) && /\d/.test(r.economic);
const blocked = (r) => typeof r.blocked === "string";
const num = (s) => Number(s.replace(/[^0-9,.-]/g, "").replace(/\./g, "").replace(",", "."));
// The app prints money in the locale of the page language (apps/web/src/lib/format.ts MONEY_LOCALES), so
// parse the result page's figures with that language instead of assuming one separator style.
const MONEY_LOCALES = { en: "en-IE", de: "de-AT", fr: "fr-FR", it: "it-IT", es: "es-ES", pt: "pt-PT", nl: "nl-NL", pl: "pl-PL", cs: "cs-CZ", sv: "sv-SE", da: "da-DK", nb: "nb-NO", fi: "fi-FI" };
const moneyValue = (text, lang) => {
  const parts = new Intl.NumberFormat(MONEY_LOCALES[lang] ?? MONEY_LOCALES.en).formatToParts(1234567.89);
  const group = parts.find((p) => p.type === "group")?.value ?? "";
  const decimal = parts.find((p) => p.type === "decimal")?.value ?? ".";
  let t = String(text).replace(/[^0-9.,-]/g, "");
  if (group) t = t.split(group).join("");
  if (decimal !== ".") t = t.replace(decimal, ".");
  return Number(t);
};
const moneyText = (value, lang) => new Intl.NumberFormat(MONEY_LOCALES[lang] ?? MONEY_LOCALES.en, { style: "currency", currency: "EUR", minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(value);
let baseline = null;

// A merged configuration appears in every year of its span, so count distinct IDs, not options.
// The selector must offer exactly the makes the catalogue serves (R-INT-023 added the five EU5 brands).
const expectedMakes = new Set(catalogue.map((i) => i.make)).size;
await step("01-every-configuration-selectable", (r) => r.total === catalogue.length && r.makes === expectedMakes || `total ${r.total} of ${catalogue.length}, makes ${r.makes} of ${expectedMakes}`, async () => {
  await page.goto(base + "/", { waitUntil: "networkidle" });
  const makes = await page.locator("select[name=make] option").allInnerTexts(); const seen = new Set();
  for (const mk of makes) { await page.selectOption("select[name=make]", mk); const models = await page.locator("select[name=model] option").allInnerTexts();
    for (const md of models) { await page.selectOption("select[name=model]", md);
      for (const y of await page.locator("select[name=model_year] option").evaluateAll((os) => os.map((o) => o.value))) { await page.selectOption("select[name=model_year]", y);
        for (const v of await page.locator("select[name=variant] option").evaluateAll((os) => os.map((o) => o.value))) seen.add(v); } } }
  return { makes: makes.length, total: seen.size };
});
await step("02-modely-AT-new", figures, async () => { await choose(MY); const r = await calculate(); baseline = r; return r; });
await step("03-modely-AT-used", (r) => figures(r) && num(r.operating) !== num(baseline.operating), async () => { await choose(MY); await page.getByRole("button", { name: "Used" }).click(); await set("registration_date", "2024-03-15"); return calculate(); });
await step("04-modely-DE-new", (r) => figures(r) && num(r.operating) !== num(baseline.operating), async () => { await choose(MY, "DE"); return calculate(); });
await step("05-modely-AT-25000km", (r) => figures(r) && num(r.operating) > num(baseline.operating), async () => { await choose(MY); await set("annual_km", 25000); return calculate(); });
await step("06-modely-AT-8y-tariff040", (r) => figures(r) && num(r.operating) > num(baseline.operating), async () => { await choose(MY); await set("years", 8); await set("electricity_tariff", 0.4); return calculate(); });
await step("07-modely-AT-residual30", (r) => figures(r) && num(r.economic) > num(baseline.economic), async () => { await choose(MY); await set("residual_pct", 30); return calculate(); });
await step("08-modely-AT-loan", (r) => figures(r) && num(r.economic) > num(baseline.economic), async () => { await choose(MY); await page.getByRole("button", { name: "Loan" }).click(); await set("down_payment_eur", 5000); await set("rate_pct", 4.5); await set("term_months", 48); return calculate(); });
await step("09-modely-missing-own-weight-blocked", blocked, async () => { await choose(MY); await set("own_weight_kg", ""); if (!/unladen weight/i.test(await page.locator("[data-testid=missing-list]").innerText())) throw new Error("missing list does not name own weight"); return calculate(); });
// The merged Long Range RWD carries the my2025 row's values: it is complete unless the catalogue says otherwise.
await step("10-modely-longrange-matches-catalogue", (r) => (byId["tesla.model-y.juniper.long-range-rwd.bev"].markets.AT.estimate_inputs_missing.length ? blocked(r) : figures(r)) || JSON.stringify(r), async () => { await choose("tesla.model-y.juniper.long-range-rwd.bev"); return calculate(); });
// R-INT-018: the vetted primary curb weight fills the ledger, so the derived own weight
// (curb minus the 75 kg driver allowance) completes the car: it now calculates in DE
// instead of blocking (same journey update as PR #367 made for cars that gained data).
// R-INT-025: Dolphin own weight is now present (filled from curb), so it calculates without a derived label.
await step("11-byd-dolphin-DE-derived-weight-calculates", (r) => figures(r), async () => { await choose(DOLPHIN, "DE"); return calculate(); });
await step("12-byd-dolphin-DE-operator-values", figures, async () => { await choose(DOLPHIN, "DE"); await set("own_weight_kg", 1700); await set("maximum_mass_kg", 2100); await set("continuous_power_kw", 90); await set("consumption_kwh_100km", 15); return calculate(); });
// owner 2026-12-12: a missing continuous power is prefilled from peak power, labelled derived and editable
// (the label is checked in the catalogue: once the acknowledgement is ticked the page shows every field as adopted by the user)
await step("13-xpeng-g6-AT-derived-power-calculates", (r) => figures(r) && /^derived: .*unverified/.test(r.label), async () => { await choose(G6); return { label: byId[G6].derived?.electric_continuous_power_kw ?? "", ...(await calculate()) }; });
await step("14-xpeng-g6-AT-operator-values", figures, async () => { await choose(G6); await set("own_weight_kg", 2065); await set("continuous_power_kw", 110); return calculate(); });
await step("15-xpeng-p7-DE-operator-values", figures, async () => { await choose(P7, "DE"); await set("own_weight_kg", 2100); await set("continuous_power_kw", 110); return calculate(); });
await step("16-omoda5-DE-derived-power-calculates", (r) => figures(r) && /^derived: .*unverified/.test(r.label), async () => { await choose(OMODA, "DE"); return { label: byId[OMODA].derived?.electric_continuous_power_kw ?? "", ...(await calculate()) }; });
await step("17-omoda5-DE-operator-values", figures, async () => { await choose(OMODA, "DE"); await set("own_weight_kg", 1785); await set("continuous_power_kw", 67); return calculate(); });
await step("18-blocked-config-blocker-visible", (r) => /drivetrain/.test(r.blocker) && r.noForm, async () => { await choose(JAECOO, "DE"); return { blocker: await page.locator("[data-testid=blocker]").innerText(), noForm: (await page.locator("[data-testid=inputs]").count()) === 0 }; });
await step("19-report-a4-matches-page", (r) => r.pages === 1 && r.match.every(Boolean) && r.a4, async () => {
  await choose(MY); const r = await calculate(); const lang = await page.inputValue("select[name=lang]");
  const rp = await ctx.newPage(); await rp.goto(base + r.report);
  const text = await rp.innerText("body"); const file = path.join(out, "report-modely-AT.pdf");
  await rp.pdf({ path: file, format: "A4", printBackground: true }); await rp.close();
  // The result page prints money in the page language; the A4 report is server-rendered in English.
  const nums = [r.operating, r.economic].map((s) => moneyValue(s, lang));
  const raw = fs.readFileSync(file, "latin1");
  return { pages: (raw.match(/\/Type\s*\/Page[^s]/g) ?? []).length, a4: /MediaBox\s*\[\s*0\s+0\s+59[0-9.]+\s+84[0-9.]+/.test(raw), lang, match: nums.map((n) => text.includes(n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 }))), operating: r.operating, economic: r.economic };
});
await step("20-tesla-model3-missing-inputs-visible", (r) => (/Missing inputs/.test(r.list) && blocked(r)) || "no missing list or not blocked", async () => {
  // Model 3 now gets a derived own weight (curb - 75 kg); this car has no weight data at all, so inputs stay missing.
  await choose("tesla.model-y.pre-juniper.long-range-awd.bev"); const list = await page.locator("[data-testid=missing-list]").innerText(); return { list, ...(await calculate()) };
});

// F02: a figure may only be shown while it still matches the inputs that produced it.
await step("21-edit-after-result-hides-figures", (r) => r.hidden && r.stale && r.back, async () => {
  await choose(MY); const first = await calculate(); await set("annual_km", 20000);
  const hidden = (await page.locator("[data-testid=result]").count()) === 0; const stale = (await page.locator("[data-testid=stale]").count()) === 1;
  await set("annual_km", 15000); const back = (await page.locator("[data-testid=result]").count()) === 1 && first.operating !== undefined;
  return { hidden, stale, back };
});
// The route must delay the click's own request: "button:has-text('Calculate')" also matches the
// finder's "Calculate full cost per km", whose batch would be delayed instead (and its late
// continue() can reject once the journey moved on).
await step("22-switch-vehicle-while-request-in-flight", (r) => r.none, async () => {
  await choose(MY);
  const handler = async (route) => { await new Promise((res) => setTimeout(res, 1500)); await route.continue().catch(() => {}); };
  await page.route("**/api/shadow/estimate", handler);
  try {
    await page.click("[data-testid=calculate]"); await page.selectOption("select[name=model_year]", "2025"); await page.selectOption("select[name=variant]", "tesla.model-y.juniper.long-range-rwd.bev"); await page.waitForTimeout(2500);
  } finally { await page.unroute("**/api/shadow/estimate", handler); }
  return { none: (await page.locator("[data-testid=result]").count()) === 0 && (await page.locator("[data-testid=blocked]").count()) === 0 };
});
await step("23-out-of-order-replies-do-not-overwrite", (r) => r.operating && r.kept, async () => {
  await choose(MY); let n = 0;
  const handler = async (route) => { const mine = ++n; if (mine === 1) await new Promise((res) => setTimeout(res, 2500)); await route.continue().catch(() => {}); };
  await page.route("**/api/shadow/estimate", handler);
  try {
    await page.click("[data-testid=calculate]"); await set("annual_km", 25000); await page.click("[data-testid=calculate]");
    await page.waitForSelector("[data-testid=result]"); const operating = await page.locator("[data-testid=operating]").innerText(); await page.waitForTimeout(3200);
    return { operating, kept: (await page.locator("[data-testid=operating]").innerText()) === operating && num(operating) > num(baseline.operating) };
  } finally { await page.unroute("**/api/shadow/estimate", handler); }
});
await step("24-network-failure-shows-no-figures", (r) => r.msg && r.none, async () => {
  await choose(MY); await page.route("**/api/shadow/estimate", (route) => route.abort());
  await page.click("[data-testid=calculate]"); await page.waitForSelector("[data-testid=blocked]"); await page.unroute("**/api/shadow/estimate");
  return { msg: /Network failure/.test(await page.locator("[data-testid=blocked]").innerText()), none: (await page.locator("[data-testid=result]").count()) === 0 };
});

// Tesla One: all 34 Tesla configurations are reachable through the page's own selectors, and the acknowledgement is enforced.
// R-INT-025: headline count text changed; assert ids/blocked only.
await step("25-every-tesla-discoverable-with-blocker", (r) => r.ids === teslaCount && r.blocked === teslaBlocked || `ids ${r.ids}/${teslaCount}`, async () => {
  await page.goto(base + "/", { waitUntil: "networkidle" });
  await page.selectOption("select[name=make]", "Tesla");
  const models = await page.locator("select[name=model] option").allInnerTexts();
  const ids = new Set(), blockedIds = new Set();
  for (const m of models) {
    await page.selectOption("select[name=model]", m);
    for (const y of await page.locator("select[name=model_year] option").evaluateAll((os) => os.map((o) => o.value))) {
      await page.selectOption("select[name=model_year]", y);
      for (const o of await page.locator("select[name=variant] option").evaluateAll((os) => os.map((x) => [x.value, x.textContent]))) { ids.add(o[0]); if (/blocked/.test(o[1])) blockedIds.add(o[0]); }
    }
  }
  return { ids: ids.size, blocked: blockedIds.size, models: models.length, count: await page.locator("[data-testid=catalogue-count]").innerText() };
});
// Vehicle picker: every Tesla is reached through manufacturer, model, model year, variant, and what is pre-filled matches the ledger exactly.
const INPUT_SOURCES = { own_weight_kg: "at_own_weight_kg", maximum_mass_kg: "gross_vehicle_weight_kg", continuous_power_kw: "electric_continuous_power_kw", consumption_kwh_100km: "wltp_consumption_kwh_100km" };
await step("32-all-tesla-via-four-selectors-prefill-matches-ledger", (r) => r.problems.length === 0 && r.checked === teslaCount && r.withPrice === r.expectedWithPrice, async () => {
  const problems = []; let checked = 0, withPrice = 0;
  for (const market of ["AT"]) for (const c of catalogue.filter((i) => i.make === "Tesla")) {
    await page.goto(base + "/", { waitUntil: "networkidle" });
    await page.selectOption("select[name=make]", "Tesla"); await page.selectOption("select[name=model]", c.model);
    const years = await page.locator("select[name=model_year] option").evaluateAll((os) => os.map((o) => o.value));
    const wantYear = yearsOf(c)[0];
    if (!years.includes(wantYear)) { problems.push(`${c.inventory_config_id}: year ${wantYear} not offered`); continue; }
    await page.selectOption("select[name=model_year]", wantYear);
    const offered = await page.locator("select[name=variant] option").evaluateAll((os) => os.map((o) => o.value));
    if (!offered.includes(c.inventory_config_id)) { problems.push(`${c.inventory_config_id}: not offered under ${wantYear}`); continue; }
    await page.selectOption("select[name=variant]", c.inventory_config_id);
    checked++;
    if ((await page.locator("[data-testid=identity]").innerText()).indexOf(c.inventory_config_id) < 0) problems.push(`${c.inventory_config_id}: identity line shows another vehicle`);
    if (!c.in_master) { if (!(await page.locator("[data-testid=blocker]").count())) problems.push(`${c.inventory_config_id}: blocker not shown`); continue; }
    const want = c.markets[market].price.prefill;
    const got = await page.inputValue("input[name=gross_price_eur]");
    if (want != null) withPrice++;
    if ((want == null ? "" : String(want)) !== got) problems.push(`${c.inventory_config_id}: price field "${got}" but ledger prefill ${want}`);
    if (want == null && !c.markets[market].price.ambiguous && !/enter the price yourself/.test(await page.locator("[data-testid=price-source]").innerText())) problems.push(`${c.inventory_config_id}: missing price not explained`);
    if (want != null && !/unverified/.test(await page.locator("[data-testid=price-source]").innerText())) problems.push(`${c.inventory_config_id}: price source not labelled unverified`);
    for (const [field, src] of Object.entries(INPUT_SOURCES)) {
      const v = c.values[src], shown = await page.inputValue(`input[name=${field}]`);
      if ((v == null ? "" : String(v)) !== shown) problems.push(`${c.inventory_config_id}: ${field} shows "${shown}" but ledger ${v}`);
    }
  }
  const expectedWithPrice = catalogue.filter((i) => i.make === "Tesla" && i.in_master && i.markets.AT.price.prefill != null).length;
  return { problems: problems.slice(0, 12), checked, withPrice, expectedWithPrice };
});
await step("33-year-selector-offers-only-that-years-variants", (r) => r.ok, async () => {
  await page.goto(base + "/", { waitUntil: "networkidle" });
  await page.selectOption("select[name=make]", "Tesla"); await page.selectOption("select[name=model]", "Model 3");
  const sets = {};
  for (const y of await page.locator("select[name=model_year] option").evaluateAll((os) => os.map((o) => o.value))) {
    await page.selectOption("select[name=model_year]", y);
    sets[y] = await page.locator("select[name=variant] option").evaluateAll((os) => os.map((o) => o.value));
  }
  const ids = Object.values(sets).flat();
  // each year lists exactly the configurations whose span covers it, and every Model 3 is reachable
  const m3 = catalogue.filter((i) => i.make === "Tesla" && i.model === "Model 3");
  const right = Object.entries(sets).every(([y, list]) => list.length === m3.filter((c) => yearsOf(c).includes(y)).length && list.every((id) => yearsOf(byId[id]).includes(y)));
  return { ok: right && new Set(ids).size === m3.length && ["2021", "2022", "2023", "2024", "2025", "2026"].every((y) => y in sets) };
});
await step("34-reference-scenario-loads-and-reproduces-first-01", (r) => r.loaded && r.origin && r.noAck && r.total, async () => {
  const id = "tesla.model-3.highland.standard-rwd.bev", pr = byId[id].reference_profile;
  await page.goto(base + "/", { waitUntil: "networkidle" });
  await page.selectOption("select[name=make]", "Tesla"); await page.selectOption("select[name=model]", "Model 3");
  await page.selectOption("select[name=model_year]", "2026"); await page.selectOption("select[name=variant]", id);
  await page.click("button[name=load_reference]");
  const vals = { gross_price_eur: pr.gross_price_eur, own_weight_kg: pr.own_weight_kg, maximum_mass_kg: pr.maximum_mass_kg, continuous_power_kw: pr.continuous_power_kw, consumption_kwh_100km: pr.consumption_kwh_100km };
  let loaded = true; for (const [k, v] of Object.entries(vals)) if (Number(await page.inputValue(`input[name=${k}]`)) !== v) loaded = false;
  const origin = /reference scenario FIRST-01, unverified assumption/.test(await page.locator("[data-testid=inputs]").innerText());
  const noAck = !(await page.isChecked("input[name=ack_uncertain]"));
  await page.check("input[name=ack_uncertain]"); await page.click("[data-testid=calculate]"); await page.waitForSelector("[data-testid=result]");
  const text = await page.locator("[data-testid=result]").innerText();
  const lang = await page.inputValue("select[name=lang]");
  return { loaded, origin, noAck, total: text.includes(moneyText(28525.08, lang)) };
});
await step("26-acknowledgement-required-no-request-sent", (r) => r.gated && r.noResult && r.noPost, async () => {
  await choose(MY); await page.uncheck("input[name=ack_uncertain]"); api.length = 0;
  const gated = (await page.locator("[data-testid=calculate]").isDisabled())
    && /Tick the box above to calculate/.test(await page.locator("[data-testid=ack-hint]").innerText());
  await page.locator("input[name=annual_km]").press("Enter");  // implicit submission must not bypass the gate
  await page.waitForTimeout(300);
  return { gated, noResult: (await page.locator("[data-testid=result]").count()) === 0, noPost: !api.some((l) => l.startsWith("POST")) };
});
await step("27-customer-result-labels-and-separate-receipt", (r) => r.clean && r.receiptSeparate, async () => {
  await choose(MY); const r = await calculate(); const body = await page.locator("[data-testid=result]").innerText();
  const rp = await ctx.newPage(); await rp.goto(base + r.report); const sum = await rp.innerText("body"); await rp.close();
  const rc = await ctx.newPage(); await rc.goto(base + (await page.locator("[data-testid=receipt-link]").getAttribute("href"))); const rec = await rc.innerText("body"); await rc.close();
  const internal = /total_5y|_eur\b|motor_tax_horizon|assumption_calculable|5y/.test(body + sum);
  return { clean: !internal && /Residual value/.test(body) && /Economic cost per month/.test(body) && /Total economic cost/.test(sum), receiptSeparate: /Technical audit receipt/.test(rec) && !/Technical audit receipt/.test(sum) };
});

// Financial contract: valid edge cases are calculated, never mysteriously refused, and shown in plain customer words.
const loanSetup = async (down, residual, term, rate = "4.5") => {
  await choose(MY); await set("residual_pct", residual); await page.click("button:has-text('Loan')");
  await set("down_payment_eur", down); await set("rate_pct", rate); await set("term_months", term);
};
await step("28-zero-down-loan-full-residual-shows-zero-depreciation", (r) => r.ok && r.dep === 0 && r.down === 0 && /48 months of ownership/.test(r.financing) && !/null|undefined|NaN|n\/a|–/.test(r.body + r.financing), async () => {
  await loanSetup(0, 100, 48); const r = await calculate();
  const lang = await page.inputValue("select[name=lang]");
  const financing = await page.locator("[data-testid=financing]").innerText();
  const down = (financing.match(/down payment (.*?), \d+ instalments/) ?? [])[1];
  return { ok: !!r.monthly, dep: moneyValue(await page.locator("[data-testid=depreciation]").innerText(), lang), down: down == null ? null : moneyValue(down, lang), financing, body: await page.locator("[data-testid=result]").innerText() };
});
await step("29-loan-longer-than-ownership-settles-balance", (r) => r.ok && /remaining loan balance/.test(r.financing) && /36 instalments|48 instalments/.test(r.financing) && /60 months/.test(r.financing), async () => {
  await loanSetup(5000, 50, 60); const r = await calculate();
  return { ok: !!r.monthly, financing: await page.locator("[data-testid=financing]").innerText() };
});
await step("30-invalid-down-payment-refused-before-calculation", (r) => r.noResult && /nothing would be financed/.test(r.msg), async () => {
  await loanSetup(99999999, 50, 48); await page.click("[data-testid=calculate]"); await page.waitForSelector("[data-testid=blocked]");
  return { noResult: (await page.locator("[data-testid=result]").count()) === 0, msg: await page.locator("[data-testid=blocked]").innerText() };
});
await step("31-zero-residual-long-loan-discloses-cash-shortfall", (r) => r.ok && /CASH SHORTFALL/.test(r.financing) && /nominal rate 4\.5%/.test(r.financing) && !/is settled from the sale proceeds/.test(r.financing) && /CASH SHORTFALL/.test(r.summary) && /Nominal interest rate/.test(r.summary) && /\/kWh/.test(r.summary), async () => {
  await loanSetup(5000, 0, 60); const r = await calculate();
  const rp = await ctx.newPage(); await rp.goto(base + r.report); const summary = (await rp.innerText("body")).replace(/\s+/g, " "); await rp.close();
  return { ok: !!r.monthly, financing: await page.locator("[data-testid=financing]").innerText(), summary };
});
// First Ten design: acknowledgement gate, finder comparison, A4 summary and one English money format,
// each run on desktop and at 375 px mobile.
const money = (s) => {
  const t = String(s).replace(/[^0-9.,-]/g, "");
  const comma = t.lastIndexOf(","), dot = t.lastIndexOf(".");
  return comma > dot ? Number(t.replace(/\./g, "").replace(",", ".")) : Number(t.replace(/,/g, ""));
};
const RENAULT5 = "ca.000000000236";
const byCa = Object.fromEntries(catalogue.filter((i) => i.ca_id).map((i) => [i.ca_id, i]));
async function openVehicle(id) {
  const c = byId[id];
  await page.goto(base + "/", { waitUntil: "networkidle" });
  await page.selectOption("select[name=make]", c.make);
  await page.selectOption("select[name=model]", c.model);
  await page.selectOption("select[name=model_year]", yearsOf(c)[0]);
  await page.selectOption("select[name=variant]", id);
  await page.waitForTimeout(150);
}
async function calculateOne(id) {
  await openVehicle(id);
  if (!(await page.isChecked("input[name=ack_uncertain]"))) await page.check("input[name=ack_uncertain]");
  await page.click("[data-testid=calculate]");
  await page.waitForSelector("[data-testid=result]", { timeout: 60000 });
  return { economic: (await page.locator("[data-testid=economic]").innerText()).trim(), perkm: (await page.locator("[data-testid=perkm]").innerText()).trim() };
}
for (const [vp, size, n] of [["desktop", { width: 1280, height: 1100 }, 35], ["mobile", { width: 375, height: 812 }, 39]]) {
  await page.setViewportSize(size);
  await step(`${n}-renault5-acknowledgement-gate-${vp}`, (r) => r.disabledBefore && r.hint && r.enabledAfter && r.identity && r.price === 27590 && r.acquisition === 27590,
    async () => {
      const c = byCa[RENAULT5];
      await openVehicle(c.inventory_config_id);
      const disabledBefore = await page.locator("[data-testid=calculate]").isDisabled();
      const hint = /Tick the box above to calculate/.test(await page.locator("[data-testid=ack-hint]").innerText());
      await page.check("input[name=ack_uncertain]");
      const enabledAfter = !(await page.locator("[data-testid=calculate]").isDisabled());
      await page.click("[data-testid=calculate]");
      await page.waitForSelector("[data-testid=result]", { timeout: 60000 });
      return { disabledBefore, hint, enabledAfter, identity: (await page.locator("[data-testid=identity]").innerText()).includes("ca.000000000236"),
               price: Number(await page.inputValue("input[name=gross_price_eur]")), acquisition: money(await page.locator("[data-testid=acquisition]").innerText()) };
    });
  await step(`${n + 1}-finder-compare-three-totals-${vp}`, (r) => r.rows > 3 && r.threeTicked && r.fourthDisabled && r.button === "Compare (3)" && r.opened && r.same.every(Boolean),
    async () => {
      await page.goto(base + "/", { waitUntil: "networkidle" });
      await page.click("[data-testid=finder-full]");
      await page.waitForFunction(() => { const b = document.querySelector("[data-testid=finder-full]"); return b && !b.disabled && /Calculate full cost per km/.test(b.textContent || ""); }, null, { timeout: 300000 });
      const rows = page.locator(".finder-table tbody tr"), rowCount = await rows.count();
      const boxes = page.locator("[data-testid=compare-check]");
      for (let i = 0; i < 3; i++) await boxes.nth(i).check();
      const threeTicked = (await Promise.all([0, 1, 2].map((i) => boxes.nth(i).isChecked()))).every(Boolean);
      const fourthDisabled = await boxes.nth(3).isDisabled();
      const button = await page.locator("[data-testid=compare-open]").innerText();
      await page.click("[data-testid=compare-open]");
      await page.waitForSelector("[data-testid=compare-vehicles]");
      await page.waitForFunction(() => { const el = document.querySelector("[data-testid=compare-vehicles]"); return el && !/Loading comparison/.test(el.textContent || "") && el.querySelectorAll("tr[data-row=total] td").length > 0; }, null, { timeout: 180000 });
      const opened = /Compare vehicles/.test(await page.locator("[data-testid=compare]").innerText());
      const ids = await page.locator("[data-testid=compare-vehicles] th[data-testid^=compare-col-]").evaluateAll((ths) => ths.map((t) => t.getAttribute("data-testid").replace("compare-col-", "")));
      const totals = (await page.locator("[data-testid=compare-vehicles] tr[data-row=total] td").allInnerTexts()).map((s) => s.trim());
      const singles = [];
      for (const id of ids) singles.push((await calculateOne(id)).economic);
      return { rows: rowCount, threeTicked, fourthDisabled, button, opened, ids, totals, singles, same: totals.map((t, i) => money(t) === money(singles[i])) };
    });
  await step(`${n + 2}-a4-summary-name-and-total-${vp}`, (r) => r.opened && r.named && r.total,
    async () => {
      const c = byCa[RENAULT5], one = await calculateOne(c.inventory_config_id);
      const href = await page.locator("[data-testid=report-link]").getAttribute("href");
      const rp = await ctx.newPage();
      try {
        await rp.goto(base + href);
        const text = (await rp.innerText("body")).replace(/\s+/g, " ");
        const named = text.includes(c.make) && text.includes(c.model) && text.includes(c.variant);
        const shown = text.match(/Total economic cost over \d+ years EUR ([\d,.]+)/);
        return { opened: /Ownership cost summary/.test(text), named, total: !!shown && money(shown[1]) === money(one.economic), summaryTotal: shown?.[1], pageTotal: one.economic };
      } finally { await rp.close(); }
    });
  await step(`${n + 3}-english-money-one-format-${vp}`, (r) => r.lang === "en" && r.euroNodes >= 5 && r.germanStyle.length === 0 && r.unprefixed.length === 0,
    async () => {
      await calculateOne(byCa[RENAULT5].inventory_config_id);
      await page.selectOption("select[name=lang]", "en");
      await page.waitForTimeout(200);
      const nodes = await page.evaluate(() => {
        const w = document.createTreeWalker(document.querySelector("main"), NodeFilter.SHOW_TEXT), out = [];
        for (let n = w.nextNode(); n; n = w.nextNode()) { const t = (n.nodeValue || "").trim(); if (t) out.push(t); }
        return out;
      });
      const moneyNodes = nodes.filter((t) => t.includes("€"));
      const germanStyle = moneyNodes.filter((t) => /\d[\d.,]*\s?€/.test(t));
      const unprefixed = moneyNodes.filter((t) => !/€\s?-?\d/.test(t));
      return { lang: await page.inputValue("select[name=lang]"), euroNodes: moneyNodes.filter((t) => /€\s?-?\d/.test(t)).length,
               germanStyle: germanStyle.slice(0, 5), unprefixed: unprefixed.slice(0, 5) };
    });
}

fs.writeFileSync(path.join(out, "journeys.json"), JSON.stringify(results, null, 1));
await browser.close();
console.log(`${results.length - failures}/${results.length} journeys passed`);
process.exit(failures ? 1 : 0);
