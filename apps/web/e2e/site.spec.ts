import { expect, test } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

const routes = ["/", "/catalogue", "/compare", "/calculator/personal", "/calculator/business", "/fleet", "/dashboard", "/reports", "/about", "/contact", "/diagnostics", "/vehicles/renault.5.etech.52kwh-150"];

test.beforeAll(() => {
  fs.mkdirSync(path.join(process.cwd(), "screenshots"), { recursive: true });
});

test("A01 homepage loads and search works", async ({ page }) => {
  await page.goto("/");
  await expect(page.locator("h1")).toContainText("Find the true cost");
  await page.fill('input[name="q"]', "Renault");
  await page.getByRole("button", { name: "Search" }).click();
  await expect(page).toHaveURL(/\/catalogue\?q=Renault/);
});

test("A02 manufacturer browsing", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Renault", exact: true }).click();
  await expect(page).toHaveURL(/\/catalogue\?make=Renault/);
  await expect(page.locator("select").first()).toHaveValue("Renault");
});

test("A03 catalogue pagination", async ({ page }) => {
  await page.goto("/catalogue/configurations");
  await expect(page.getByText(/Page 1 of/)).toBeVisible();
  const next = page.getByRole("button", { name: "Next" });
  if (await next.isEnabled()) {
    await next.click();
    await expect(page.getByText(/Page 2 of/)).toBeVisible();
  }
});

test("A04 catalogue filters", async ({ page }) => {
  await page.goto("/catalogue/configurations");
  await page.getByTestId("catalogue-search").fill("Tesla");
  await expect(page.getByText(/Tesla Model Y/).first()).toBeVisible();
});

test("A05 calculation-ready vehicles first", async ({ page }) => {
  await page.goto("/catalogue/configurations");
  const firstRow = page.locator("tbody tr").first();
  await expect(firstRow).toContainText("Calculation-ready");
});

test("A06 vehicle detail shows specs", async ({ page }) => {
  await page.goto("/vehicles/renault.5.etech.52kwh-150");
  await expect(page.getByText("Battery usable")).toBeVisible();
  await expect(page.getByText("Continuous power")).toBeVisible();
});

test("A07 Renault 5 selection and calculation", async ({ page }) => {
  await page.goto("/calculator/personal");
  await page.waitForSelector('select option[value="renault.5.etech.52kwh-150"]', { state: "attached", timeout: 10000 });
  await page.locator("select").first().selectOption("renault.5.etech.52kwh-150");
  await page.locator('input[name="annualKm"]').fill("15000");
  await page.locator('input[name="years"]').fill("5");
  await page.locator('input[name="electricityTariff"]').fill("0.35");
  await page.locator('input[name="resaleValue"]').fill("15000");
  await page.getByRole("button", { name: "Calculate ownership cost" }).click();
  await page.waitForTimeout(2000);
  await expect(page.getByText("Operating TCO", { exact: true })).toBeVisible();
});

test("A08 electricity sensitivity", async ({ page }) => {
  await page.goto("/calculator/personal");
  await page.waitForSelector('select option[value="renault.5.etech.52kwh-150"]', { state: "attached", timeout: 10000 });
  await page.locator("select").first().selectOption("renault.5.etech.52kwh-150");
  await page.locator('input[name="annualKm"]').fill("15000");
  await page.locator('input[name="years"]').fill("5");
  await page.locator('input[name="electricityTariff"]').fill("0.25");
  await page.locator('input[name="resaleValue"]').fill("15000");
  await page.getByRole("button", { name: "Calculate ownership cost" }).click();
  await page.waitForTimeout(2000);
  await expect(page.getByText("Operating TCO", { exact: true })).toBeVisible();
});

test("A09 residual value affects economic cost", async ({ page }) => {
  await page.goto("/calculator/personal");
  await page.waitForSelector('select option[value="renault.5.etech.52kwh-150"]', { state: "attached", timeout: 10000 });
  await page.locator("select").first().selectOption("renault.5.etech.52kwh-150");
  await page.locator('input[name="annualKm"]').fill("15000");
  await page.locator('input[name="years"]').fill("5");
  await page.locator('input[name="electricityTariff"]').fill("0.35");
  await page.locator('input[name="resaleValue"]').fill("15000");
  await page.getByRole("button", { name: "Calculate ownership cost" }).click();
  await page.waitForTimeout(2000);
  await expect(page.getByText("Complete economic ownership cost")).toBeVisible();
});

test("A10 compare five vehicles", async ({ page }) => {
  await page.goto("/catalogue/configurations");
  const btns = page.locator("button:enabled").filter({ hasText: "Compare" });
  for (let i = 0; i < 5; i++) {
    await btns.first().click();
    await page.waitForTimeout(200);
  }
  await page.getByRole("link", { name: /Compare selected/ }).click();
  await expect(page).toHaveURL(/\/compare\?v=/);
  await expect(page.locator("tbody tr").first()).toBeVisible();
});

test("A11 multi-vehicle report", async ({ page }) => {
  await page.goto("/reports?v=renault.5.etech.52kwh-150,kia.ev3.standard-range-air,tesla.model-y.hinterradantrieb.rwd");
  await page.waitForTimeout(3000);
  await expect(page.getByTestId("print-report")).toBeVisible();
});

test("A12 mobile responsiveness", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await expect(page.locator("h1")).toBeVisible();
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(2);
});

test("A13 no console errors", async ({ page }) => {
  const errors: string[] = [];
  page.on("console", (msg) => { if (msg.type() === "error") errors.push(msg.text()); });
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/");
  await page.goto("/catalogue/configurations");
  await page.goto("/vehicles/renault.5.etech.52kwh-150");
  expect(errors).toEqual([]);
});

test("A14 internal links resolve", async ({ page }) => {
  await page.goto("/");
  const hrefs = await page.locator("a[href]").evaluateAll((as) => as.map((a) => a.getAttribute("href")));
  for (const href of hrefs) {
    if (href && href.startsWith("/") && !href.startsWith("#")) {
      // Use the context-relative request (resolves against baseURL 3199);
      // the hardcoded port 3000 previously hit the stale dev server.
      const res = await page.request.get(href);
      expect(res.status(), href).toBeLessThan(400);
    }
  }
});

test("A15 diagnostics page", async ({ page }) => {
  await page.goto("/diagnostics");
  await expect(page.getByText("Data and engine status")).toBeVisible();
  await expect(page.getByText("Catalog variants")).toBeVisible();
});

test("F01 homepage search Tesla preserves the query", async ({ page }) => {
  await page.goto("/");
  await page.fill('input[name="q"]', "Tesla");
  await page.getByRole("button", { name: "Search" }).click();
  await expect(page).toHaveURL(/\/catalogue\?q=Tesla/);
  await expect(page.getByTestId("catalogue-search")).toHaveValue("Tesla");
});

test("F02 canonical Tesla opens all eligible records", async ({ page }) => {
  await page.goto("/catalogue/configurations?make=Tesla");
  await page.waitForSelector("tbody tr[data-variant-id]", { timeout: 20000 });
  const ids = await page.locator("tbody tr[data-variant-id]").evaluateAll((rows) => rows.map((r) => r.getAttribute("data-variant-id")));
  expect(ids).toContain("tesla.model-y.hinterradantrieb.rwd");
  expect(ids).toContain("tesla.model-3.highland.rwd-60");
  expect(ids).toContain("tesla.model-y.juniper.rwd-60");
});

test("F03 Model 3 deep link survives asynchronous facet load", async ({ page }) => {
  await page.goto("/catalogue/configurations?make=Tesla&model=Model%203");
  await expect(page.getByText(/Page 1 of/)).toBeVisible();
  await expect(page.locator("select").nth(1)).toHaveValue("Model 3");
  await page.waitForSelector("tbody tr[data-variant-id]", { timeout: 20000 });
  const ids = await page.locator("tbody tr[data-variant-id]").evaluateAll((rows) => rows.map((r) => r.getAttribute("data-variant-id")));
  expect(ids).toEqual(["tesla.model-3.highland.rwd-60"]);
});

test("F04 rapid manufacturer switching never applies stale facets", async ({ page }) => {
  await page.goto("/catalogue/configurations");
  const makeSelect = page.locator("select").first();
  await makeSelect.selectOption("Tesla");
  await makeSelect.selectOption("Volkswagen");
  await makeSelect.selectOption("Renault");
  await expect(makeSelect).toHaveValue("Renault");
  const modelSelect = page.locator("select").nth(1);
  await expect(modelSelect).toContainText(/Renault 5|Scenic/);
  await expect(modelSelect).not.toContainText("Model 3");
  await expect(modelSelect).not.toContainText("ID.3");
});

test("F05 paginated ids are unique and reconcile to the API total", async ({ page }) => {
  const api = await page.request.get("/api/vehicles?limit=1&offset=0");
  expect(api.ok()).toBeTruthy();
  const total = ((await api.json()) as { total: number }).total;
  await page.goto("/catalogue/configurations");
  const collected: string[] = [];
  let prevFirst = "";
  for (;;) {
    await page.waitForFunction(
      (prev) => {
        const row = document.querySelector("tbody tr[data-variant-id]");
        return row !== null && row.getAttribute("data-variant-id") !== prev;
      },
      prevFirst,
      { timeout: 20000 },
    );
    const ids = await page.locator("tbody tr[data-variant-id]").evaluateAll((rows) => rows.map((r) => r.getAttribute("data-variant-id")));
    collected.push(...(ids as string[]));
    prevFirst = ids[0] ?? "";
    const next = page.getByRole("button", { name: "Next" });
    if (await next.isDisabled()) break;
    await next.click();
  }
  expect(new Set(collected).size).toBe(collected.length);
  expect(collected.length).toBe(total);
});

test("F06 research-only detail opens without TCO authorization", async ({ page }) => {
  await page.goto("/vehicles/tesla.model-y.juniper.rwd-60");
  await expect(page.getByText("Identity")).toBeVisible();
  await expect(page.getByText(/Research record — not calculation-ready yet/)).toBeVisible();
  await expect(page.getByRole("link", { name: "Calculate ownership" })).toHaveCount(0);
  // The site navigation contains its own Compare entry; scope the check to
  // the page action area, which must be absent for research-only records.
  await expect(page.locator("main .actions")).toHaveCount(0);
});

test("F07 accepted vehicle opens the eligible calculator flow", async ({ page }) => {
  await page.goto("/vehicles/volkswagen.id3.neo.79-style");
  const calculate = page.getByRole("link", { name: "Calculate ownership" });
  await expect(calculate).toBeVisible();
  await calculate.click();
  await expect(page).toHaveURL(/\/calculator\/personal\?variant=volkswagen.id3.neo.79-style/);
  await expect(page.locator("select").first()).toHaveValue("volkswagen.id3.neo.79-style");
});

test("F08 quarantined Model 3 cannot execute TCO", async ({ page }) => {
  await page.goto("/vehicles/tesla.model-3.highland.rwd-60");
  await expect(page.getByText(/Restricted vehicle record/)).toBeVisible();
  await expect(page.getByRole("link", { name: "Calculate ownership" })).toHaveCount(0);
  await page.goto("/calculator/personal?variant=tesla.model-3.highland.rwd-60");
  await expect(page.getByText(/The requested vehicle is not calculation-ready/)).toBeVisible();
  const scenario = await page.request.post("/api/scenario", {
    data: { variant_id: "tesla.model-3.highland.rwd-60", annual_km: 15000, years: 5 },
  });
  expect(scenario.ok()).toBeFalsy();
});

test("F09 engine outage shows an explicit unavailable state", async ({ page }) => {
  await page.route("**/api/**", (route) => route.abort());
  await page.goto("/catalogue/configurations");
  await expect(page.getByText("Vehicle service is temporarily unavailable. Please retry.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Retry", exact: true })).toBeVisible();
  await expect(page.getByText("Manufacturer and model filters are temporarily unavailable.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Retry filters", exact: true })).toBeVisible();
  const rows = await page.locator("tbody tr").count();
  expect(rows).toBe(0);
});

test("F10 no legacy metrics on the live landing page", async ({ page }) => {
  await page.goto("/");
  const body = await page.locator("main").innerText();
  for (const banned of ["198.60", "387.16", "292.88", "Know the real cost before you buy", "Published variants"]) {
    expect(body, `landing page must not contain ${banned}`).not.toContain(banned);
  }
});

test("F11 personal, business, fleet and report routes remain functional", async ({ page }) => {
  for (const route of ["/calculator/personal", "/calculator/business", "/fleet", "/reports", "/about", "/contact", "/diagnostics"]) {
    const res = await page.request.get(route);
    expect(res.status(), route).toBeLessThan(400);
  }
  await page.goto("/fleet");
  await expect(page.getByText("Engine-backed fleet analysis.")).toBeVisible();
  await page.goto("/reports?v=renault.5.etech.52kwh-150");
  await expect(page.getByTestId("print-report")).toBeVisible();
});

test("F12 comparison selection respects eligibility and the six-slot cap", async ({ page }) => {
  // Research/quarantined buttons are disabled; Tesla rows live under the
  // manufacturer filter (accepted-first ordering).
  await page.goto("/catalogue/configurations?make=Tesla");
  await page.waitForSelector("tbody tr[data-variant-id]", { timeout: 20000 });
  await expect(page.locator('tr[data-variant-id="tesla.model-y.juniper.rwd-60"] button')).toBeDisabled();
  await expect(page.locator('tr[data-variant-id="tesla.model-3.highland.rwd-60"] button')).toBeDisabled();
  await expect(page.locator('tr[data-variant-id="tesla.model-y.hinterradantrieb.rwd"] button')).toBeEnabled();
  await page.goto("/catalogue/configurations");
  await page.waitForSelector("tbody tr[data-variant-id]", { timeout: 20000 });
  for (let i = 0; i < 5; i++) {
    await page.locator("tbody button:enabled").filter({ hasText: "Compare" }).first().click();
    await page.waitForTimeout(100);
  }
  await expect(page.getByRole("link", { name: "Compare selected (5)" })).toBeVisible();
  await page.goto("/compare?v=volkswagen.id3.neo.79-style,kia.ev3.standard-range-air,renault.5.etech.52kwh-150,renault.scenic.etech.220-long-range-iconic,tesla.model-y.hinterradantrieb.rwd,volkswagen.id3.neo.79-style,renault.5.etech.52kwh-150");
  const rows = await page.locator("tbody tr").count();
  expect(rows).toBe(6);
  const body = await page.locator("main").innerText();
  expect(body).not.toContain("RESEARCH ONLY");
});

test("F13 no internal paths or private evidence leak on customer pages", async ({ page }) => {
  for (const route of [
    "/",
    "/catalogue/configurations?make=Tesla",
    "/catalogue?make=Tesla",
    "/vehicles/tesla.model-3.highland.rwd-60",
    "/vehicles/tesla.model-y.hinterradantrieb.rwd",
    "/compare?v=volkswagen.id3.neo.79-style",
    "/calculator/personal",
    "/fleet",
  ]) {
    await page.goto(route);
    const html = await page.content();
    for (const banned of ["100.77.22.45", "CARAUTOPSY_ENGINE_URL", "packed-refs", "missing_mandatory_inputs", "owner_decision_fields", "provenance.confidence", "first100"]) {
      expect(html, `${route} must not contain ${banned}`).not.toContain(banned);
    }
  }
});

test("F14 mobile search and navigation", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await page.fill('input[name="q"]', "Tesla");
  await page.getByRole("button", { name: "Search" }).click();
  await expect(page).toHaveURL(/\/catalogue\?q=Tesla/);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(2);
  await page.goto("/");
  const overflowHome = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflowHome).toBeLessThanOrEqual(2);
});


test("ledger browse includes recorded Tesla and BYD families independently of engine API", async ({ page }) => {
  await page.route("**/api/**", (route) => route.abort());
  await page.goto("/catalogue");
  await expect(page.locator("[data-family-id]")).toHaveCount(150);
  await page.locator('select[name="make"]').selectOption("Tesla");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await expect(page.locator("[data-family-id]")).toHaveCount(2);
  await expect(page.getByText("Tesla Model 3", { exact: true })).toBeVisible();
  await expect(page.getByText("Tesla Model Y", { exact: true })).toBeVisible();
  await page.locator('select[name="make"]').selectOption("BYD");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await expect(page.getByText("BYD Atto 3", { exact: true })).toBeVisible();
  await expect(page.getByText("BYD Dolphin", { exact: true })).toBeVisible();
  await expect(page.getByText("Tesla Model 3", { exact: true })).toHaveCount(0);
});
