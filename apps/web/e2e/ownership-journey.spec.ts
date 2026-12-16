import { expect, test, type Page } from "@playwright/test";

test.use({ baseURL: "http://127.0.0.1:3198" });

type SelectorRecord = {
  id: string; make: string; model: string; productionFrom: number | null;
  typeLabel: string | null; generation: string | null; bodyStyleKey: string | null; engineLabel: string; engineId: string; canonical: boolean; tcoReady: boolean;
  markets: string[]; saleStatus: string;
};

async function chooseVehicle(page: Page, market: string) {
  await page.goto("/");
  const records = JSON.parse((await page.locator("#vehicle-selector-data").textContent()) || "[]") as SelectorRecord[];
  const eligible = records.filter(r => r.canonical === true && r.tcoReady === true && r.markets.includes(market) && r.saleStatus === "ACTIVE_NEW");
  expect(eligible.length, "real active calculation-ready configurations for " + market).toBeGreaterThan(0);
  const rec = eligible.find(r => r.make === "Kia" && r.model === "EV3") || eligible[0];
  await page.locator("#theme-select").selectOption("dark");
  await page.locator("#sel-make").selectOption(rec.make);
  await page.locator("#sel-model").selectOption(rec.model);
  await page.locator("#sel-year").selectOption(rec.productionFrom === null ? "__UNSPECIFIED__" : String(rec.productionFrom));
  await page.locator("#sel-generation").selectOption(rec.generation || "__UNKNOWN__");
  await page.locator("#sel-type").selectOption(rec.bodyStyleKey || "__UNKNOWN__");
  await page.locator("#sel-engine").selectOption({label:rec.engineLabel});
  if(await page.locator("#sel-exact").isVisible()) await page.locator("#sel-exact").selectOption(rec.id);
  await page.locator("#sel-market").selectOption(market);
  await expect(page.locator("#sel-go")).toBeEnabled();
  await page.locator("#sel-go").click();
  await expect(page).toHaveURL(url => url.pathname === "/ownership" && url.searchParams.get("select") === rec.engineId && url.searchParams.get("market") === market);
  await expect(page.locator("#fw-vehicle")).toContainText(rec.make);
  await expect(page.locator("#fw-vehicle")).toContainText(rec.model);
  await expect(page.locator("#fw-calc")).toBeEnabled();
  await expect(page.locator("#fw-market")).toHaveValue(market);
  await expect(page.locator("html")).toHaveAttribute("data-theme","dark");
  await expect(page.locator("#theme-select")).toHaveValue("dark");
  await expect(page.locator("#fw-results, #fw-selection, #fw-sel-engine, #fw-add-compare")).toHaveCount(0);
  await expect(page.locator("#fw-print")).toBeDisabled();
  return rec;
}

const money = (value: number) => "EUR " + value.toLocaleString("en-US", { minimumFractionDigits:2, maximumFractionDigits:2 });
for (const market of ["AT","DE"]) {
  test("real homepage selection to cash ownership report — " + market, async ({page}) => {
    const rec = await chooseVehicle(page,market);
    await page.locator("#fw-km").fill("15000");
    await page.locator("#fw-years").selectOption("5");
    await page.locator("#fw-residual").fill("45");
    const scenarioPromise = page.waitForResponse(r => r.url().endsWith("/engine/scenario") && r.request().method() === "POST");
    const financePromise = page.waitForResponse(r => r.url().endsWith("/engine/finance") && r.request().method() === "POST");
    await page.locator("#fw-calc").click();
    const [scenario,finance] = await Promise.all([scenarioPromise,financePromise]);
    expect(scenario.ok(), await scenario.text()).toBe(true);
    expect(finance.ok(), await finance.text()).toBe(true);
    expect(scenario.request().postDataJSON().variant_id).toBe(rec.engineId);
    expect(finance.request().postDataJSON().variant_id).toBe(rec.engineId);
    expect(finance.request().postDataJSON().country).toBe(market);
    const tco = (await scenario.json()).tco;
    const total = (await finance.json()).finance.totals.economic_cost_cents / 100;
    expect(Number.isFinite(total)).toBe(true);
    await expect(page.locator("#fw-status")).toHaveText("Engine calculation complete.");
    for(const [label,amount] of [["Monthly ownership cost",total/60],["Annual ownership cost",total/5],["Total ownership cost",total],["Cost per kilometre",total/75000]] as const) {
      await expect(page.getByRole("heading",{name:label,exact:true}).locator("..")).toContainText(money(amount));
    }
    await expect(page.getByRole("row",{name:/^Energy \/ fuel/})).toContainText(money(tco.energy_5y_eur));
    await expect(page.getByRole("row",{name:/^Insurance/})).toContainText(money(tco.insurance_5y_eur));
    await expect(page.locator("#fw-print")).toBeEnabled();
    await page.locator("#fw-km").fill("20000");
    await expect(page.locator("#fw-print")).toBeDisabled();
    await expect(page.getByRole("heading",{name:"Monthly ownership cost",exact:true})).toHaveCount(0);
    await page.locator(".app-header a").filter({hasText:"Vehicle Database"}).click();
    await expect(page).toHaveURL(url => url.pathname === "/database");
    await expect(page.locator("#theme-select")).toHaveValue("dark");
    await page.locator(".app-header a").filter({hasText:"Ownership Calculator"}).click();
    await expect(page.locator("#theme-select")).toHaveValue("dark");
  });
}

test("unresolved vehicle is blocked",async ({page}) => {
  await page.goto("/ownership?select=nonexistent.exact.variant&market=AT");
  await expect(page.locator("#fw-status")).toContainText("not found");
  await expect(page.locator("#fw-calc")).toBeDisabled();
  await expect(page.locator("#fw-print")).toBeDisabled();
});
test("missing selection and market fail closed",async ({page}) => {
  await page.goto("/ownership");
  await expect(page.locator("#fw-status")).toContainText("exact vehicle");
  await expect(page.locator("#fw-calc")).toBeDisabled();
  await expect(page.locator("#fw-print")).toBeDisabled();
});
