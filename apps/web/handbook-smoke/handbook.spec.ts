import { expect, test } from "@playwright/test";

const fixture = "http://127.0.0.1:3220/handbook";

test("production handbook excludes the test badge", async ({ page }) => {
  const response = await page.goto("/handbook");
  expect(response?.status()).toBe(200);
  await expect(page.getByRole("heading", { name: "CarAutopsy Handbook & Help" })).toBeVisible();
  await expect(page.getByText("Planned verification checks")).toBeVisible();
  await expect(page.getByRole("button", { name: "~ Est.", includeHidden: true })).toHaveCount(0);
  await expect(page.getByText("Synthetic test example")).toHaveCount(0);
});

test("handbook badge supports pointer and keyboard navigation", async ({ page }) => {
  await page.goto(fixture);
  const button = page.getByRole("button", { name: "~ Est." });
  const link = page.getByRole("link", { name: "Learn more about estimates" });
  await button.hover();
  await expect(page.getByText("Synthetic test example")).toBeVisible();
  await link.hover();
  await expect(link).toBeVisible();
  await button.click();
  await page.keyboard.press("Tab");
  await expect(link).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(button).toBeFocused();
  await expect(link).toBeHidden();
  await page.keyboard.press("Enter");
  await link.click();
  await expect(page).toHaveURL(/\/handbook#badges$/);
  await expect(page.locator("#badges")).toBeInViewport();
});

test.describe("touch", () => {
  test.use({ hasTouch: true, viewport: { width: 390, height: 844 } });

  test("badge opens and closes by tap", async ({ page }) => {
    await page.goto(fixture);
    const button = page.getByRole("button", { name: "~ Est." });
    await button.tap();
    await expect(button).toHaveAttribute("aria-expanded", "true");
    await button.tap();
    await expect(button).toHaveAttribute("aria-expanded", "false");
  });
});
