import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import { mkdir } from "node:fs/promises";
import path from "node:path";

type Pair = {
  key: string; market: string; config_id: string; ca_id: string; make?: string;
  model?: string; price_eur?: number; historical?: boolean;
  consumption_basis?: string | null; ownership_availability?: string;
  source_market?: string; operating_available?: boolean;
};

let measuredAt: Pair;
let fallbackAt: Pair;
let fallbackDe: Pair;
let atForeign: Pair;
let deCurrent: Pair;
let deHistorical: Pair;
let blockedPair: Pair;

async function pairsWhere(request: APIRequestContext, query: string): Promise<Pair[]> {
  const res = await request.get(`/api/ledger/pairs?${query}`);
  expect(res.ok()).toBeTruthy();
  const body = await res.json();
  return body.pairs as Pair[];
}

test.beforeAll(async ({ request }) => {
  const operating = await pairsWhere(request, "availability=operating");
  expect(operating.length).toBe(148);
  measuredAt = operating.find(p => p.market === "AT" && p.consumption_basis === "measured_real_world" && p.source_market === "AT")!;
  fallbackAt = operating.find(p => p.market === "AT" && p.consumption_basis === "wltp_combined_fallback")!;
  fallbackDe = operating.find(p => p.market === "DE" && p.consumption_basis === "wltp_combined_fallback")!;
  atForeign = operating.find(p => p.ownership_availability === "customer_acquisition_price_required")!;
  deCurrent = operating.find(p => p.ownership_availability === "customer_resale_value_required")!;
  deHistorical = operating.find(p => p.market === "DE" && p.historical)!;
  const blocked = await pairsWhere(request, "availability=research_only");
  blockedPair = blocked[0]!;
  for (const [name, pair] of Object.entries({ measuredAt, fallbackAt, fallbackDe, atForeign, deCurrent, deHistorical, blockedPair })) {
    expect(pair, name).toBeTruthy();
  }
});

async function gotoCalc(page: Page, pair: Pair) {
  await page.goto(`/ledger?calc=${encodeURIComponent(pair.key)}`);
  await expect(page.locator("#calc-form")).toBeVisible();
}

async function resultAmount(page: Page, label: string): Promise<number> {
  const text = await page.locator("#calc-results").innerText();
  const row = text.split("\n").find(line => line.includes(label));
  expect(row, `row ${label} in: ${text}`).toBeTruthy();
  const match = row!.match(/[\d,]+\.\d{2}/);
  expect(match, `amount in row ${row}`).toBeTruthy();
  return Number(match![0]!.replace(/,/g, ""));
}

async function screenshot(page: Page, name: string) {
  const dir = path.join(process.cwd(), "screenshots", "dach012");
  await mkdir(dir, { recursive: true });
  await page.screenshot({ path: path.join(dir, name), fullPage: false });
}

test("ledger browser: 612 pairs, dynamic filters, reset", async ({ page }, testInfo) => {
  await page.goto("/ledger");
  await expect(page.locator("#ledger-count")).toContainText("612 matching pairs");
  await expect(page.locator("#ledger-count")).toContainText("416 vehicles");
  await screenshot(page, `ledger-${testInfo.project.name}.png`);

  await page.selectOption('select[name="market"]', "DE");
  await page.locator('#ledger-filters button[type="submit"]').click();
  await expect(page.locator("#ledger-count")).toContainText("196 matching pairs");

  const makeSelect = page.locator('select[name="make"]');
  const firstMake = await makeSelect.locator("option").nth(1).getAttribute("value");
  expect(firstMake).toBeTruthy();
  await makeSelect.selectOption(firstMake!);
  await page.locator('#ledger-filters button[type="submit"]').click();
  await expect(page.locator("#ledger-count")).not.toContainText("612 matching pairs");

  await page.locator('a.reset-filters[href="/ledger"]').first().click();
  await expect(page.locator("#ledger-count")).toContainText("612 matching pairs");
});

test("AT measured-consumption ownership calculates fresh", async ({ page }, testInfo) => {
  await gotoCalc(page, measuredAt);
  await expect(page.locator("#calculator")).toContainText("Measured consumption");
  await page.locator("#calc-ownership").click();
  await expect(page.locator("#calc-results")).toContainText("Ownership total", { timeout: 60_000 });
  await expect(page.locator("#calc-results")).toContainText("AT@");
  await expect(page.locator("#calc-results")).toContainText("draft");
  await screenshot(page, `at-ownership-${testInfo.project.name}.png`);
});

test("AT foreign-reference vehicle requires customer acquisition price", async ({ page }) => {
  await gotoCalc(page, atForeign);
  await page.locator("#calc-ownership").click();
  await expect(page.locator("#calc-results")).toContainText("CUSTOMER_ACQUISITION_PRICE_REQUIRED", { timeout: 60_000 });
  await page.fill("#calc-customer-acquisition", "40000");
  await page.locator("#calc-ownership").click();
  await expect(page.locator("#calc-results")).toContainText("Ownership total", { timeout: 60_000 });
  await expect(page.locator("#calc-results")).toContainText("customer_acquisition_price");
});

test("DE current-price vehicle: resale required, scenario, resale recalculation", async ({ page }, testInfo) => {
  await gotoCalc(page, deCurrent);
  await page.locator("#calc-ownership").click();
  await expect(page.locator("#calc-results")).toContainText("RESIDUAL_VALUE_REQUIRED", { timeout: 60_000 });
  await page.selectOption("#calc-residual-pct", "40");
  await page.locator("#calc-ownership").click();
  await expect(page.locator("#calc-results")).toContainText("Hypothetical residual scenario", { timeout: 60_000 });
  const scenarioTotal = await resultAmount(page, "Ownership total");
  await screenshot(page, `de-ownership-${testInfo.project.name}.png`);

  await page.fill("#calc-customer-resale", "10000");
  await page.selectOption("#calc-residual-pct", "");
  await page.locator("#calc-ownership").click();
  await expect(page.locator("#calc-results")).toContainText("customer_resale_value", { timeout: 60_000 });
  const customerTotal = await resultAmount(page, "Ownership total");
  expect(customerTotal).not.toBe(scenarioTotal);
});

test("DE historical vehicle requires customer acquisition + resale", async ({ page }) => {
  await gotoCalc(page, deHistorical);
  await expect(page.locator("#calculator")).toContainText("Historical price");
  await page.locator("#calc-ownership").click();
  await expect(page.locator("#calc-results")).toContainText("CUSTOMER_ACQUISITION_PRICE_REQUIRED", { timeout: 60_000 });
  await page.fill("#calc-customer-acquisition", String(deHistorical.price_eur));
  await page.fill("#calc-customer-resale", "15000");
  await page.locator("#calc-ownership").click();
  await expect(page.locator("#calc-results")).toContainText("Ownership total", { timeout: 60_000 });
});

test("WLTP fallback vehicle discloses fallback basis", async ({ page }) => {
  await gotoCalc(page, fallbackDe);
  await expect(page.locator("#calculator")).toContainText("WLTP fallback");
  await page.locator("#calc-operating").click();
  await expect(page.locator("#calc-results")).toContainText("Operating total", { timeout: 60_000 });
  await expect(page.locator("#calc-results")).toContainText("wltp_combined_fallback");
});

test("blocked research vehicle is refused by the API", async ({ page }) => {
  await gotoCalc(page, blockedPair);
  await page.locator("#calc-operating").click();
  await expect(page.locator("#calc-error")).toContainText("CALCULATION_NOT_AVAILABLE", { timeout: 60_000 });
});

test("tariff and mileage recalculate; invalid input refused; stale guard", async ({ page, request }) => {
  await gotoCalc(page, measuredAt);
  await page.locator("#calc-operating").click();
  await expect(page.locator("#calc-results")).toContainText("Operating total", { timeout: 60_000 });
  const baseTotal = await resultAmount(page, "Operating total");

  await page.fill("#calc-tariff", "0.60");
  await page.locator("#calc-operating").click();
  await expect.poll(async () => resultAmount(page, "Operating total"), { timeout: 60_000 }).toBeGreaterThan(baseTotal);

  await page.fill("#calc-tariff", "0.30");
  await page.fill("#calc-annual-km", "30000");
  await page.locator("#calc-operating").click();
  await expect.poll(async () => resultAmount(page, "Operating total"), { timeout: 60_000 }).toBeGreaterThan(baseTotal);

  // Rapid double submit: the later (0.62) response must win.
  await page.fill("#calc-annual-km", "15000");
  await page.fill("#calc-tariff", "0.31");
  await page.locator("#calc-operating").click();
  await page.fill("#calc-tariff", "0.62");
  await page.locator("#calc-operating").click();
  const expectedRes = await request.post("/api/ledger/calculate", {
    data: { config_id: measuredAt.config_id, ca_id: measuredAt.ca_id, market: "AT",
            mode: "operating", electricity_tariff_eur_kwh: 0.62 },
  });
  const expected = await expectedRes.json();
  const expectedTotal = Number(expected.operating.total_eur);
  await expect.poll(async () => resultAmount(page, "Operating total"), { timeout: 60_000 }).toBeCloseTo(expectedTotal, 2);

  await page.fill("#calc-annual-km", "-5");
  await page.locator("#calc-operating").click();
  await expect(page.locator("#calc-error")).toContainText("INVALID_NUMERIC", { timeout: 60_000 });
});

test("comparison of three vehicles with per-vehicle resale", async ({ page }, testInfo) => {
  await page.goto("/ledger");
  await expect(page.locator("#ledger-count")).toContainText("612 matching pairs");
  for (const pair of [measuredAt, fallbackAt, deCurrent]) {
    const box = page.locator(`input.ledger-compare-toggle[data-pair-key="${pair.key}"]`);
    await box.scrollIntoViewIfNeeded();
    await box.check();
  }
  await expect(page.locator("#compare-vehicle-inputs")).toContainText(deCurrent.model || "");
  await page.locator(`.cmp-resale[data-pair-key="${deCurrent.key}"]`).fill("20000");
  await page.locator("#compare-run").click();
  await expect(page.locator("#compare-results")).toContainText("Ownership total", { timeout: 120_000 });
  await expect(page.locator("#compare-results")).toContainText("never ranked");
  await expect(page.locator("#compare-results")).toContainText("DE@");
  await screenshot(page, `comparison-${testInfo.project.name}.png`);
});
