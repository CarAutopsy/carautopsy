import { expect, test } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

const dir = path.join(process.cwd(), "screenshots", "frontline-ii");

test.beforeAll(() => {
  fs.mkdirSync(dir, { recursive: true });
});

// OPERATION FRONTLINE II — required runtime screenshots. Runs on both the
// desktop and mobile projects; filenames are tagged with the project name.
test("capture required frontline-ii screenshots", async ({ page }, testInfo) => {
  const tag = testInfo.project.name === "mobile" ? "mobile" : "desktop";

  await page.goto("/");
  await page.waitForSelector(".manufacturer-card, .notice.warning", { timeout: 30000 });
  await page.waitForTimeout(500);
  await page.screenshot({ path: path.join(dir, `${tag}-homepage.png`), fullPage: true });

  await page.goto("/catalogue/configurations?make=Tesla");
  await page.waitForSelector("tbody tr[data-variant-id]", { timeout: 30000 });
  await page.screenshot({ path: path.join(dir, `${tag}-tesla-catalogue.png`), fullPage: true });

  if (tag === "desktop") {
    await page.goto("/vehicles/tesla.model-y.hinterradantrieb.rwd");
    await page.waitForSelector(".report-grid", { timeout: 30000 });
    await page.screenshot({ path: path.join(dir, "desktop-tesla-model-detail.png"), fullPage: true });

    await page.goto("/vehicles/tesla.model-y.juniper.rwd-60");
    await page.waitForSelector(".report-grid", { timeout: 30000 });
    await expect(page.getByText(/Research record — not calculation-ready yet/)).toBeVisible();
    await page.screenshot({ path: path.join(dir, "desktop-research-only-detail.png"), fullPage: true });

    await page.goto("/vehicles/volkswagen.id3.neo.79-style");
    const calculate = page.getByRole("link", { name: "Calculate ownership" });
    await page.waitForSelector("a.button-primary", { timeout: 30000 });
    await calculate.click();
    await page.waitForSelector("[data-testid=personal-calculator]", { timeout: 30000 });
    await page.screenshot({ path: path.join(dir, "desktop-calculation-ready-flow.png"), fullPage: true });
  }
});
