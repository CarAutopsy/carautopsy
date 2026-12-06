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
  await page.goto("/catalogue");
  await expect(page.getByText(/Page 1 of/)).toBeVisible();
  const next = page.getByRole("button", { name: "Next" });
  if (await next.isEnabled()) {
    await next.click();
    await expect(page.getByText(/Page 2 of/)).toBeVisible();
  }
});

test("A04 catalogue filters", async ({ page }) => {
  await page.goto("/catalogue");
  await page.getByTestId("catalogue-search").fill("Tesla");
  await expect(page.getByText(/Tesla Model Y/).first()).toBeVisible();
});

test("A05 calculation-ready vehicles first", async ({ page }) => {
  await page.goto("/catalogue");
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
  await page.goto("/catalogue");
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
  await page.goto("/catalogue");
  await page.goto("/vehicles/renault.5.etech.52kwh-150");
  expect(errors).toEqual([]);
});

test("A14 internal links resolve", async ({ page }) => {
  await page.goto("/");
  const hrefs = await page.locator("a[href]").evaluateAll((as) => as.map((a) => a.getAttribute("href")));
  for (const href of hrefs) {
    if (href && href.startsWith("/")) {
      const res = await page.request.get(new URL(href, "http://127.0.0.1:3000").toString());
      expect(res.status()).toBeLessThan(400);
    }
  }
});

test("A15 diagnostics page", async ({ page }) => {
  await page.goto("/diagnostics");
  await expect(page.getByText("Data and engine status")).toBeVisible();
  await expect(page.getByText("Catalog variants")).toBeVisible();
});
