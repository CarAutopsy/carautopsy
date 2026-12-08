import { expect, test } from "@playwright/test";

test("one page displays consolidated inventory, segment isolation, and comparator", async ({ page }) => {
  await page.goto("/?make=Tesla");
  await expect(page.getByRole("heading", { name: "Consolidated vehicle database" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Side-by-Side EV Operating & Tax Cost Comparator" })).toBeVisible();
  await expect(page.locator("#tco-comparator")).toContainText("depreciation, and financing are excluded");
  const bodyText = await page.locator("body").innerText();
  expect(bodyText).toContain("€");
  expect(bodyText).not.toContain("\u0393\u00e9\u00bc");
  expect(bodyText).not.toContain("\u252c\u2556");
  expect(bodyText).not.toContain("\ufffd");
  await expect(page.locator("details[data-entry-id]")).not.toHaveCount(0);
  await expect(page.getByRole("heading", { name: /^Model 3\b/ })).toBeVisible();
  await expect(page.getByRole("heading", { name: /^Model Y\b/ })).toBeVisible();
  await expect(
    page.locator('details[data-entry-id="tesla.model-y.juniper.standard-rwd.my2025.bev"]'),
  ).toContainText("60 kWh");

  await page.locator('select[name="make"]').selectOption("BYD");
  await page.getByRole("button", { name: "Apply" }).click();
  await expect(page.getByRole("heading", { name: /^Atto 3\b/ })).toBeVisible();
  await expect(
    page.locator('details[data-entry-id="byd.atto-3.ev-design.bev"]'),
  ).toBeVisible();

  await page.goto("/vehicles/tesla.model-3.highland.rwd-60");
  await expect(page).toHaveURL("/");
  await expect(page.getByRole("heading", { name: "Consolidated vehicle database" })).toBeVisible();
});
