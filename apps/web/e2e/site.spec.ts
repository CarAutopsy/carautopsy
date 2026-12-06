import { expect, test } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

const routes = [
  "/",
  "/catalogue",
  "/compare?v=tesla.model-3.highland.rwd-60,vw.tiguan.2026.tdi-150",
  "/calculator/personal",
  "/calculator/business",
  "/fleet",
  "/dashboard",
  "/reports?v=tesla.model-3.highland.rwd-60,vw.tiguan.2026.tdi-150",
  "/about",
  "/contact",
];

test.beforeAll(() => {
  fs.mkdirSync(path.join(process.cwd(), "screenshots"), { recursive: true });
});

test("primary routes load without page errors and do not overflow", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  for (const route of routes) {
    const response = await page.goto(route);
    expect(response?.status(), route).toBeLessThan(400);
    await expect(page.locator("h1").first()).toBeVisible();
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(overflow, `${route} horizontal overflow`).toBeLessThanOrEqual(2);
  }
  expect(errors, errors.join("\n")).toEqual([]);
});

test("internal links resolve and navigation stays error-free", async ({ page }) => {
  const errors: string[] = [];
  const checked = new Set<string>();
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  for (const route of routes) {
    await page.goto(route);
    const hrefs = await page.locator("a[href]").evaluateAll((anchors) =>
      anchors.map((anchor) => anchor.getAttribute("href") ?? ""),
    );
    for (const href of hrefs) {
      if (!href.startsWith("/")) continue;
      const url = new URL(href, "http://127.0.0.1:3199");
      const target = url.pathname + url.search;
      if (checked.has(target)) continue;
      checked.add(target);
      const response = await page.request.get(url.toString());
      expect(response.status(), target).toBeLessThan(400);
    }
  }
  expect(checked.size).toBeGreaterThan(8);
  expect(errors, errors.join("\n")).toEqual([]);
});

test("homepage and dashboard screenshots", async ({ page }, testInfo) => {
  const project = testInfo.project.name;
  await page.goto("/");
  await page.screenshot({ path: `screenshots/${project}-home.png`, fullPage: true });
  await page.goto("/dashboard");
  await page.screenshot({ path: `screenshots/${project}-dashboard.png`, fullPage: true });
  if (project === "desktop") {
    await page.goto("/catalogue");
    await page.screenshot({ path: "screenshots/desktop-catalogue.png", fullPage: true });
  }
});

test("catalogue search and comparison navigation", async ({ page }) => {
  await page.goto("/catalogue");
  await page.getByTestId("catalogue-search").fill("Tesla");
  await expect(page.getByText("Tesla Model 3")).toBeVisible();
  await page.getByRole("button", { name: "Compare Tesla Model 3 RWD" }).click();
  await page.getByRole("button", { name: /Compare selected/ }).press("Enter");
  await expect(page).toHaveURL(/\/compare\?v=/);
  await expect(page.getByRole("heading", { name: "Cost comparison" })).toBeVisible();
});

test("personal calculator validates and reconciles", async ({ page }) => {
  await page.goto("/calculator/personal");
  const form = page.getByTestId("personal-calculator");
  await form.locator('input[name="purchase"]').fill("not-a-number");
  await form.locator('input[name="resale"]').fill("12000");
  await form.locator('input[name="running"]').fill("2400");
  await form.locator('input[name="finance"]').fill("0");
  await form.locator('input[name="years"]').fill("5");
  await form.locator('input[name="annualKm"]').fill("12000");
  await form.getByRole("button", { name: "Calculate ownership cost" }).click();
  await expect(page.locator(".error")).toBeVisible();

  await form.locator('input[name="purchase"]').fill("25000");
  await form.getByRole("button", { name: "Calculate ownership cost" }).click();
  await expect(page.getByText("Net cost over 5 years")).toBeVisible();
  await expect(page.locator(".metric-value").filter({ hasText: "25.000,00" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Open printable report" })).toBeVisible();
});

test("business calculator validates and reconciles", async ({ page }) => {
  await page.goto("/calculator/business");
  const form = page.getByTestId("business-calculator");
  for (const [name, value] of Object.entries({
    purchase: "25000", resale: "12000", running: "2400", finance: "0", years: "5",
    annualKm: "12000", vatRatePct: "20", deductiblePct: "100", taxRatePct: "25",
  })) {
    await form.locator(`input[name="${name}"]`).fill(value);
  }
  await form.getByRole("button", { name: "Calculate business cost" }).click();
  await expect(page.getByText("Net business cost")).toBeVisible();
  await expect(page.getByRole("link", { name: "Open printable report" })).toBeVisible();
});

test("print report hides chrome and remains A4-readable", async ({ page }, testInfo) => {
  await page.goto("/reports?v=tesla.model-3.highland.rwd-60,vw.tiguan.2026.tdi-150");
  await expect(page.getByTestId("print-report")).toBeVisible();
  await expect(page.locator(".report-brand img")).toBeVisible();
  expect(await page.locator(".report-brand img").evaluate((image) => (image as HTMLImageElement).naturalWidth)).toBeGreaterThan(0);
  await page.emulateMedia({ media: "print" });
  await expect(page.locator(".site-header")).toBeHidden();
  await expect(page.locator(".site-footer")).toBeHidden();
  await expect(page.getByTestId("print-report")).toBeVisible();
  await page.screenshot({ path: `screenshots/${testInfo.project.name}-print-report.png`, fullPage: true });
});

test("report saves as an A4 PDF", async ({ page }) => {
  await page.goto("/reports?v=tesla.model-3.highland.rwd-60,vw.tiguan.2026.tdi-150");
  const pdf = await page.pdf({ format: "A4", printBackground: true });
  expect(pdf.subarray(0, 4).toString("latin1")).toBe("%PDF");
  expect(pdf.byteLength).toBeGreaterThan(1000);
});
