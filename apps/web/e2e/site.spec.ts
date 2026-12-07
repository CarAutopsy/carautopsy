import { expect, test } from "@playwright/test";
test("one page displays existing source rows without the engine", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading",{name:"Vehicle inventory"})).toBeVisible();
  await expect(page.locator("details[data-entry-id]")).not.toHaveCount(0);
  await page.locator('select[name="make"]').selectOption("Tesla");
  await page.getByRole("button",{name:"Search"}).click();
  await expect(page.getByText("Tesla Model 3",{exact:true})).toBeVisible();
  await expect(page.getByText("Tesla Model Y",{exact:true})).toBeVisible();
  await expect(page.getByText("Tesla Model 3 Performance",{exact:true})).toBeVisible();
  await expect(page.getByText("Tesla Model 3 LR AWD",{exact:true})).toBeVisible();
  await expect(page.locator("details").filter({hasText:"Tesla Model Y Hinterradantrieb"})).toContainText("60 kWh");
  await page.locator('select[name="make"]').selectOption("BYD");
  await page.getByRole("button",{name:"Search"}).click();
  await expect(page.getByText("BYD Atto 3",{exact:true})).toBeVisible();
  await page.goto("/vehicles/tesla.model-3.highland.rwd-60");
  await expect(page).toHaveURL("/");
  await expect(page.getByRole("heading",{name:"Vehicle inventory"})).toBeVisible();
});
