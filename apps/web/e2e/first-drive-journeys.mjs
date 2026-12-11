// 24 browser journeys against the running first-drive shadow site (see docs/shadow/FIRST_DRIVE.md).
// usage: BASE=http://127.0.0.1:3199 OUT=<dir> CHROME=<path to chrome/edge, optional> node e2e/first-drive-journeys.mjs
import { chromium } from "playwright";
import fs from "fs";
import path from "path";

const base = process.env.BASE ?? "http://127.0.0.1:3199";
const out = process.env.OUT ?? "first-drive-out";
fs.mkdirSync(out, { recursive: true });
const MY = "tesla.model-y.juniper.standard-rwd.my2025.bev";
const DOLPHIN = "byd.dolphin.eu-2026.comfort-60-4-kwh.fwd.my2026.bev";
const G6 = "xpeng.g6.oct-2026-facelift.rwd-standard-range.my2026.bev";
const P7 = "xpeng.p7-plus.oct-2026.rwd-long-range.my2026.bev";
const OMODA = "omoda.5-ev.b005-de-2026.exclusive-61-kwh.fwd.my2026.bev";
const JAECOO = "jaecoo.5.bev.bev";
const results = [];
let failures = 0;

const launch = { args: ["--no-sandbox"] };
if (process.env.CHROME) launch.executablePath = process.env.CHROME; else launch.channel = "chrome";
const browser = await chromium.launch(launch);
const ctx = await browser.newContext({ viewport: { width: 1280, height: 1100 } });
const page = await ctx.newPage();
const api = [];
page.on("response", (r) => { if (r.url().includes("/api/shadow/")) api.push(`${r.request().method()} ${new URL(r.url()).pathname.replace(/[0-9a-f]{64}/, "<sha>")} ${r.status()}`); });
const catalogue = (await (await ctx.request.get(base + "/api/shadow/configs")).json()).items;
const byId = Object.fromEntries(catalogue.map((i) => [i.inventory_config_id, i]));

async function choose(id, market = "AT") {
  const c = byId[id];
  await page.goto(base + "/", { waitUntil: "networkidle" });
  await page.selectOption("select[name=make]", c.make);
  await page.selectOption("select[name=model]", c.model);
  await page.selectOption("select[name=variant]", id);
  await page.getByRole("button", { name: market === "AT" ? "Austria" : "Germany" }).click();
  await page.waitForTimeout(150);
}
const set = async (name, v) => page.fill(`[name=${name}]`, String(v));
async function calculate() {
  await page.click("button:has-text('Calculate')");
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
let baseline = null;

await step("01-all-77-configurations-selectable", (r) => r.total === 77 && r.makes === 5 || `total ${r.total}`, async () => {
  await page.goto(base + "/", { waitUntil: "networkidle" });
  const makes = await page.locator("select[name=make] option").allInnerTexts(); let total = 0;
  for (const mk of makes) { await page.selectOption("select[name=make]", mk); const models = await page.locator("select[name=model] option").allInnerTexts();
    for (const md of models) { await page.selectOption("select[name=model]", md); total += await page.locator("select[name=variant] option").count(); } }
  return { makes: makes.length, total };
});
await step("02-modely-AT-new", figures, async () => { await choose(MY); const r = await calculate(); baseline = r; return r; });
await step("03-modely-AT-used", (r) => figures(r) && num(r.operating) !== num(baseline.operating), async () => { await choose(MY); await page.getByRole("button", { name: "Used" }).click(); await set("registration_date", "2024-03-15"); return calculate(); });
await step("04-modely-DE-new", (r) => figures(r) && num(r.operating) !== num(baseline.operating), async () => { await choose(MY, "DE"); return calculate(); });
await step("05-modely-AT-25000km", (r) => figures(r) && num(r.operating) > num(baseline.operating), async () => { await choose(MY); await set("annual_km", 25000); return calculate(); });
await step("06-modely-AT-8y-tariff040", (r) => figures(r) && num(r.operating) > num(baseline.operating), async () => { await choose(MY); await set("years", 8); await set("electricity_tariff", 0.4); return calculate(); });
await step("07-modely-AT-residual30", (r) => figures(r) && num(r.economic) > num(baseline.economic), async () => { await choose(MY); await set("residual_pct", 30); return calculate(); });
await step("08-modely-AT-loan", (r) => figures(r) && num(r.economic) > num(baseline.economic), async () => { await choose(MY); await page.getByRole("button", { name: "Loan" }).click(); await set("down_payment_eur", 5000); await set("rate_pct", 4.5); await set("term_months", 48); return calculate(); });
await step("09-modely-missing-own-weight-blocked", blocked, async () => { await choose(MY); await set("own_weight_kg", ""); if (!/own weight|Own weight/.test(await page.locator("[data-testid=missing-list]").innerText())) throw new Error("missing list does not name own weight"); return calculate(); });
await step("10-modely-longrange-incomplete", blocked, async () => { await choose("tesla.model-y.juniper.long-range-rwd.bev"); return calculate(); });
await step("11-byd-dolphin-DE-blocked", blocked, async () => { await choose(DOLPHIN, "DE"); return calculate(); });
await step("12-byd-dolphin-DE-operator-values", figures, async () => { await choose(DOLPHIN, "DE"); await set("own_weight_kg", 1700); await set("maximum_mass_kg", 2100); await set("continuous_power_kw", 90); await set("consumption_kwh_100km", 15); return calculate(); });
await step("13-xpeng-g6-AT-blocked", blocked, async () => { await choose(G6); return calculate(); });
await step("14-xpeng-g6-AT-operator-values", figures, async () => { await choose(G6); await set("own_weight_kg", 2065); await set("continuous_power_kw", 110); return calculate(); });
await step("15-xpeng-p7-DE-operator-values", figures, async () => { await choose(P7, "DE"); await set("own_weight_kg", 2100); await set("continuous_power_kw", 110); return calculate(); });
await step("16-omoda5-DE-blocked", blocked, async () => { await choose(OMODA, "DE"); return calculate(); });
await step("17-omoda5-DE-operator-values", figures, async () => { await choose(OMODA, "DE"); await set("own_weight_kg", 1785); await set("continuous_power_kw", 67); return calculate(); });
await step("18-jaecoo5-blocker-visible", (r) => /drivetrain/.test(r.blocker) && r.noForm, async () => { await choose(JAECOO, "DE"); return { blocker: await page.locator("[data-testid=blocker]").innerText(), noForm: (await page.locator("[data-testid=inputs]").count()) === 0 }; });
await step("19-report-a4-matches-page", (r) => r.pages >= 1 && r.match.every(Boolean) && r.a4, async () => {
  await choose(MY); const r = await calculate(); const rp = await ctx.newPage(); await rp.goto(base + r.report);
  const text = await rp.innerText("body"); const file = path.join(out, "report-modely-AT.pdf");
  await rp.pdf({ path: file, format: "A4", printBackground: true }); await rp.close();
  const nums = [r.operating, r.economic].map((s) => String(num(s)));
  const raw = fs.readFileSync(file, "latin1");
  return { pages: (raw.match(/\/Type\s*\/Page[^s]/g) ?? []).length, a4: /MediaBox\s*\[\s*0\s+0\s+59[0-9.]+\s+84[0-9.]+/.test(raw), match: nums.map((n) => text.includes(n) || text.includes(Number(n).toFixed(2).replace(/\.00$/, ""))), operating: r.operating };
});
await step("20-tesla-model3-missing-inputs-visible", (r) => (/Missing inputs/.test(r.list) && blocked(r)) || "no missing list or not blocked", async () => {
  await choose("tesla.model-3.highland.long-range-rwd.bev"); const list = await page.locator("[data-testid=missing-list]").innerText(); return { list, ...(await calculate()) };
});

// F02: a figure may only be shown while it still matches the inputs that produced it.
await step("21-edit-after-result-hides-figures", (r) => r.hidden && r.stale && r.back, async () => {
  await choose(MY); const first = await calculate(); await set("annual_km", 20000);
  const hidden = (await page.locator("[data-testid=result]").count()) === 0; const stale = (await page.locator("[data-testid=stale]").count()) === 1;
  await set("annual_km", 15000); const back = (await page.locator("[data-testid=result]").count()) === 1 && first.operating !== undefined;
  return { hidden, stale, back };
});
await step("22-switch-vehicle-while-request-in-flight", (r) => r.none, async () => {
  await choose(MY);
  await page.route("**/api/shadow/estimate", async (route) => { await new Promise((res) => setTimeout(res, 1500)); await route.continue(); });
  await page.click("button:has-text('Calculate')"); await page.selectOption("select[name=variant]", "tesla.model-y.juniper.long-range-rwd.bev"); await page.waitForTimeout(2500);
  await page.unroute("**/api/shadow/estimate");
  return { none: (await page.locator("[data-testid=result]").count()) === 0 && (await page.locator("[data-testid=blocked]").count()) === 0 };
});
await step("23-out-of-order-replies-do-not-overwrite", (r) => r.operating && r.kept, async () => {
  await choose(MY); let n = 0;
  await page.route("**/api/shadow/estimate", async (route) => { const mine = ++n; if (mine === 1) await new Promise((res) => setTimeout(res, 2500)); await route.continue(); });
  await page.click("button:has-text('Calculate')"); await set("annual_km", 25000); await page.click("button:has-text('Calculate')");
  await page.waitForSelector("[data-testid=result]"); const operating = await page.locator("[data-testid=operating]").innerText(); await page.waitForTimeout(3200);
  await page.unroute("**/api/shadow/estimate");
  return { operating, kept: (await page.locator("[data-testid=operating]").innerText()) === operating && num(operating) > num(baseline.operating) };
});
await step("24-network-failure-shows-no-figures", (r) => r.msg && r.none, async () => {
  await choose(MY); await page.route("**/api/shadow/estimate", (route) => route.abort());
  await page.click("button:has-text('Calculate')"); await page.waitForSelector("[data-testid=blocked]"); await page.unroute("**/api/shadow/estimate");
  return { msg: /Network failure/.test(await page.locator("[data-testid=blocked]").innerText()), none: (await page.locator("[data-testid=result]").count()) === 0 };
});
fs.writeFileSync(path.join(out, "journeys.json"), JSON.stringify(results, null, 1));
await browser.close();
console.log(`${results.length - failures}/${results.length} journeys passed`);
process.exit(failures ? 1 : 0);
