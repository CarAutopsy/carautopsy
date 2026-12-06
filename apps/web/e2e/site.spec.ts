import { expect, test } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

const routes = [
  "/",
  "/catalogue",
  "/compare",
  "/calculator/personal",
  "/calculator/business",
  "/fleet",
  "/dashboard",
  "/reports",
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

test("catalogue search shows canonical variants", async ({ page }) => {
  await page.goto("/catalogue");
  await page.getByTestId("catalogue-search").fill("Tesla");
  await expect(page.getByText("Tesla Model 3")).toBeVisible();
});

test("personal calculator can select a calculation-ready variant", async ({ page }) => {
  await page.goto("/calculator/personal");
  await expect(page.getByRole("button", { name: "Calculate ownership cost" })).toBeVisible();
  await expect(page.locator("select option").first()).not.toHaveText("");
});

test("business calculator can select a calculation-ready variant", async ({ page }) => {
  await page.goto("/calculator/business");
  await expect(page.getByRole("button", { name: "Calculate business cost" })).toBeVisible();
  await expect(page.locator("select option").first()).not.toHaveText("");
});

test("reports page reports missing variant honestly", async ({ page }) => {
  await page.goto("/reports");
  await expect(page.getByText("No variant selected")).toBeVisible();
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
