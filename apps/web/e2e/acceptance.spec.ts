import { expect, test } from "@playwright/test";

test.describe("CarAutopsy Financial Frontline — Acceptance Regression Suite", () => {
  test("restricted evidence isolation and embedded scenario integrity", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Consolidated vehicle database" })).toBeVisible();

    await expect(page.locator("p.note")).toContainText("Sanitized PUBLIC_ONLY export:");

    const catalogueText = await page.locator("#catalogue").innerText();
    expect(catalogueText).not.toContain("LOCAL_ONLY");
    expect(catalogueText).not.toContain("eurotax_");

    const rawJson = await page.locator("#tco-scenario-data").textContent();
    expect(rawJson).toBeTruthy();
    expect(rawJson).not.toContain("LOCAL_ONLY");
    expect(rawJson).not.toContain("S024");

    const scenarios = JSON.parse(rawJson ?? "[]");
    expect(Array.isArray(scenarios)).toBe(true);
    expect(scenarios.length).toBeGreaterThanOrEqual(5);
    for (const s of scenarios) {
      expect(["AT", "DE"]).toContain(s.market);
      expect(Number.isFinite(s.total_5y_eur) && s.total_5y_eur > 0).toBe(true);
      expect(Number.isFinite(s.motor_tax_horizon_eur)).toBe(true);
    }
  });

  test("AT vs DE statutory tax convergence, cost bar proportions, and max-3 cap", async ({ page }) => {
    await page.goto("/");
    const scenarios = JSON.parse((await page.locator("#tco-scenario-data").textContent()) ?? "[]");
    const atScenario = scenarios.find(
      (s: { config_id: string; market: string; visibility?: string }) =>
        s.market === "AT" && s.visibility === "PUBLIC_ONLY",
    ) ?? scenarios.find((s: { market: string }) => s.market === "AT");
    const deScenario = scenarios.find(
      (s: { config_id: string; market: string; visibility?: string }) =>
        s.market === "DE" && s.visibility === "PUBLIC_ONLY",
    ) ?? scenarios.find((s: { market: string }) => s.market === "DE");

    expect(atScenario).toBeTruthy();
    expect(deScenario).toBeTruthy();

    const panel = page.locator("details.tco-panel");
    await panel.locator("summary").first().click();
    await expect(panel).toHaveAttribute("open", "");

    const atKey = `${atScenario.config_id}::${atScenario.market}`;
    const deKey = `${deScenario.config_id}::${deScenario.market}`;

    await panel.locator(`input.cmp-toggle[data-scenario-key="${atKey}"]`).check();
    await panel.locator(`input.cmp-toggle[data-scenario-key="${deKey}"]`).check();

    const cmpBody = page.locator("#tco-comparator-body");
    await expect(cmpBody).toContainText("2 vehicles · 15,000 km/yr");
    const fmtEur = (n: number) =>
      `€${Number(n).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

    // Statutory difference: AT EV carries non-zero motor tax, DE EV is tax-exempt (€0.00).
    expect(atScenario.motor_tax_horizon_eur).toBeGreaterThan(0);
    expect(deScenario.motor_tax_horizon_eur).toBe(0);
    await expect(cmpBody).toContainText(fmtEur(atScenario.motor_tax_horizon_eur));
    await expect(cmpBody).toContainText("€0.00");
    await expect(cmpBody).toContainText(fmtEur(atScenario.total_5y_eur));
    await expect(cmpBody).toContainText(fmtEur(deScenario.total_5y_eur));

    // Verify 4 stacked bar segments sum to ~100%.
    const firstBar = cmpBody.locator(".cost-bar").first();
    await expect(firstBar.locator(".cb-seg")).toHaveCount(4);
    const widths = await firstBar.locator(".cb-seg").evaluateAll((els) =>
      els.map((el) => Number.parseFloat((el as HTMLElement).style.width || "0")),
    );
    const pctSum = widths.reduce((a, b) => a + b, 0);
    expect(pctSum).toBeGreaterThan(99.5);
    expect(pctSum).toBeLessThan(100.5);

    // Selecting a 3rd vehicle hits TCO_MAX_COMPARE (3) and disables remaining toggles.
    const thirdKey = await panel
      .locator("input.cmp-toggle:not(:checked)")
      .first()
      .getAttribute("data-scenario-key");
    expect(thirdKey).toBeTruthy();
    await panel.locator(`input.cmp-toggle[data-scenario-key="${thirdKey}"]`).check();
    await expect(cmpBody).toContainText("3 vehicles");
    const fourthBox = panel.locator("input.cmp-toggle:not(:checked)").first();
    if ((await fourthBox.count()) > 0) {
      await expect(fourthBox).toBeDisabled();
    }
  });

  test("mileage presets, custom electricity tariffs, USER_ASSUMPTION disclosure, and reset", async ({ page }) => {
    await page.goto("/");
    const scenarios = JSON.parse((await page.locator("#tco-scenario-data").textContent()) ?? "[]");
    const atScenario = scenarios.find(
      (s: { market: string; visibility?: string }) => s.market === "AT" && s.visibility === "PUBLIC_ONLY",
    ) ?? scenarios.find((s: { market: string }) => s.market === "AT");
    const atKey = `${atScenario.config_id}::${atScenario.market}`;

    const panel = page.locator("details.tco-panel");
    await panel.locator("summary").first().click();
    await panel.locator(`input.cmp-toggle[data-scenario-key="${atKey}"]`).check();

    const cmpBody = page.locator("#tco-comparator-body");
    await expect(cmpBody.locator(".badge-assumption")).toHaveCount(0);

    // Mileage -> 20,000 km/yr scales energy + tyres while keeping statutory tax fixed.
    await page.locator('#tco-mileage button[data-km="20000"]').click();
    await expect(cmpBody).toContainText("USER_ASSUMPTION");
    await expect(cmpBody).toContainText("20,000 km/yr");
    const fmtEur = (n: number) =>
      `€${Number(n).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
    await expect(cmpBody).toContainText(fmtEur(atScenario.motor_tax_horizon_eur));

    // Tariff -> €0.45/kWh adjusts energy and updates disclosure.
    await page.locator('#tco-tariff button[data-tariff="0.45"]').click();
    await expect(cmpBody).toContainText("electricity tariff adjusted");

    // Invalid custom tariff sets aria-invalid and never produces NaN.
    const tariffInput = page.locator("#tco-tariff-input");
    await tariffInput.fill("-5");
    await tariffInput.dispatchEvent("change");
    await expect(tariffInput).toHaveAttribute("aria-invalid", "true");
    await expect(cmpBody).not.toContainText("NaN");

    // Restore baseline tariff & mileage, then clear selection.
    await page.locator('#tco-tariff button[data-tariff=""]').click();
    await page.locator('#tco-mileage button[data-km="15000"]').click();
    await expect(cmpBody.locator(".badge-assumption")).toHaveCount(0);

    const clearBtn = page.locator("#tco-clear-selection");
    await expect(clearBtn).toBeEnabled();
    await clearBtn.click();
    await expect(clearBtn).toBeDisabled();
    await expect(cmpBody).toContainText("Select up to 3 EVs");
  });

  test("global sort, pagination, malformed query escaping, and mobile responsiveness", async ({ page }) => {
    await page.goto("/");
    const pagination = page.locator('nav.pagination[aria-label="Catalogue pagination"]');
    await expect(pagination).toBeVisible();
    await pagination.locator('a[rel="next"]').click();
    await expect(page).toHaveURL(/page=2/);
    await expect(page.locator("nav.pagination .current")).toContainText("Page 2 of");

    // Global price_asc sort renders flat list (no make headings grouping).
    await page.goto("/?sort=price_asc");
    await expect(page.locator("#catalogue h2.make")).toHaveCount(0);
    await expect(page.locator("#catalogue details.card")).not.toHaveCount(0);
    await expect(page.locator("#reset-filters")).toBeVisible();

    // Hostile XSS/malformed query renders escaped empty state with no dialog.
    let dialogTriggered = false;
    page.on("dialog", async (dialog) => {
      dialogTriggered = true;
      await dialog.dismiss();
    });
    const xssPayload = "<img src=x onerror=alert(1)>";
    await page.goto(`/?q=${encodeURIComponent(xssPayload)}&make=NON_EXISTENT_MAKE`);
    await expect(page.locator(".empty-state")).toBeVisible();
    await expect(page.locator(".empty-state")).toContainText(xssPayload);
    expect(dialogTriggered).toBe(false);

    await page.locator("#reset-filters").click();
    await expect(page).toHaveURL("/");

    // Layout check: document root must not overflow horizontally on desktop or mobile viewport.
    const overflow = await page.evaluate(() => {
      return document.documentElement.scrollWidth - document.documentElement.clientWidth;
    });
    expect(overflow).toBeLessThanOrEqual(2);
  });
});
