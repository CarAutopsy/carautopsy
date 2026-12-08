import { expect, test } from "@playwright/test";

test.describe("Operation Clarity III — Ownership Journey", () => {
  test("homepage is a calculator with no comparison checkboxes or research panels", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Ownership Cost Calculator" })).toBeVisible();
    const checkboxes = await page.locator('input[type="checkbox"].cmp-toggle').count();
    expect(checkboxes).toBe(0);
    const body = await page.locator("body").innerText();
    expect(body).not.toContain("Side-by-Side EV Operating");
    expect(body).not.toContain("Evidence-Supported European EV");
  });

  test("ownership deep link renders a single-vehicle report", async ({ page }) => {
    await page.goto("/ownership?select=kia.ev3.standard-range-air");
    await expect(page.getByRole("heading", { name: "Ownership Cost Report" })).toBeVisible();
    await expect(page.locator("#fw-output")).toBeVisible();
    await page.click("#fw-calc");
    await page.waitForTimeout(1500);
    const body = await page.locator("body").innerText();
    expect(body).toContain("Ownership cost breakdown");
    expect(body).not.toContain("Vehicle selector");
  });

  test("cash calculation produces ownership headline and cost breakdown", async ({ page }) => {
    await page.goto("/ownership?select=kia.ev3.standard-range-air");
    await page.click("#fw-calc");
    await page.waitForTimeout(1500);
    const body = await page.locator("body").innerText();
    expect(body).toMatch(/Monthly|Annual|Total|per km/i);
  });

  test("loan and lease modes calculate without comparison table", async ({ page }) => {
    await page.goto("/ownership?select=kia.ev3.standard-range-air");
    for (const mode of ["loan", "lease"]) {
      await page.selectOption("#fw-finance-type", mode);
      await page.click("#fw-calc");
      await page.waitForTimeout(1500);
      const body = await page.locator("body").innerText();
      expect(body).not.toContain("Comparison results");
    }
  });

  test("mileage, duration and tariff changes are accepted", async ({ page }) => {
    await page.goto("/ownership?select=kia.ev3.standard-range-air");
    await page.fill("#fw-km", "20000");
    await page.selectOption("#fw-years", "3");
    await page.selectOption("#fw-charge-mode", "custom");
    await page.click("#fw-calc");
    await page.waitForTimeout(1500);
    const body = await page.locator("body").innerText();
    expect(body.length).toBeGreaterThan(100);
  });

  test("change vehicle returns to homepage", async ({ page }) => {
    await page.goto("/ownership?select=kia.ev3.standard-range-air");
    await page.click('a:has-text("Change vehicle")');
    await expect(page).toHaveURL("/");
    await expect(page.getByRole("heading", { name: "Ownership Cost Calculator" })).toBeVisible();
  });

  test("add to comparison transfers to compare route", async ({ page }) => {
    await page.goto("/ownership?select=kia.ev3.standard-range-air");
    await page.click("#fw-calc");
    await page.waitForTimeout(1000);
    const href = await page.getAttribute("#fw-add-compare", "href");
    expect(href).toContain("/compare");
    expect(href).toContain("select=");
  });

  test("print stylesheet targets A4", async ({ page }) => {
    await page.goto("/ownership?select=kia.ev3.standard-range-air");
    const html = await page.content();
    expect(html).toContain("@page{size:A4");
  });

  test("compare route is independent and renders comparison heading", async ({ page }) => {
    await page.goto("/compare");
    await expect(page.getByRole("heading", { name: /Financial Workspace|Ownership Cost Report/i })).toBeVisible();
  });

  test("database route retains catalogue and scenario panel", async ({ page }) => {
    await page.goto("/database");
    await expect(page.getByRole("heading", { name: "Consolidated vehicle database" })).toBeVisible();
  });
});
