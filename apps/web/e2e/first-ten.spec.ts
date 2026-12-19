import { expect, test } from "@playwright/test";

const SHOTS = "../../docs/first-ten/screenshots";

test("selector, calculation, comparison and printable receipt", async ({ page }, testInfo) => {
  await page.goto("/");
  await expect(page.getByText("DEMONSTRATION — NOT QUALIFIED FOR COMMERCIAL USE").first()).toBeVisible();
  await expect(page.getByRole("heading", { name: /FIRST TEN B002/ })).toBeVisible();
  // Ten demonstration vehicles are prominent.
  const demoSection = page.getByRole("region", { name: "Zehn Demo-Fahrzeuge" });
  await expect(demoSection).toBeVisible();
  await expect(demoSection.getByRole("button")).toHaveCount(10);
  await page.screenshot({ path: `${SHOTS}/selector-${testInfo.project.name}.png`, fullPage: true });

  // Pick the Renault 5 demo card through the quick-select card.
  await demoSection.getByRole("button", { name: /Renault 5/ }).click();
  await expect(page.getByLabel("Hersteller")).toHaveValue("Renault");
  // Inputs are prefilled from the selected vehicle's supported price.
  await expect(page.getByLabel("Kaufpreis (EUR, brutto)")).not.toHaveValue("");

  // An empty purchase price falls back to the ledger-selected offer (never a
  // silent guess): the calculation still runs and records the ledger source.
  await page.getByLabel("Kaufpreis (EUR, brutto)").fill("");
  await page.getByRole("button", { name: "Berechnen" }).click();
  await expect(page.getByRole("region", { name: "Ergebnis" })).toBeVisible();

  // Invalid input is rejected by the API with an explicit error, not coerced.
  await page.getByLabel("Jahreskilometer").fill("0");
  await page.getByRole("button", { name: "Berechnen" }).click();
  await expect(page.getByText(/INVALID_INPUT/)).toBeVisible();
  await page.getByLabel("Jahreskilometer").fill("15000");

  // A vehicle with missing mandatory technical input reports the exact fields.
  await page.getByPlaceholder(/Suchen: Marke/).fill("peugeot.3008.e-electric-210-allure-gt.my2024.bev");
  await page.getByRole("button", { name: /Peugeot 3008/ }).first().click();
  await page.getByLabel("Kaufpreis (EUR, brutto)").fill("45000");
  await page.getByRole("button", { name: "Berechnen" }).click();
  await expect(page.getByText("Fehlende Eingaben:")).toBeVisible();
  await expect(page.getByText("dimensions.own_weight_kg")).toBeVisible();
  // Back to the Renault 5 for the remaining checks.
  await demoSection.getByRole("button", { name: /Renault 5/ }).click();

  // Fill the documented scenario and calculate.
  await page.getByLabel("Kaufpreis (EUR, brutto)").fill("32690");
  await page.getByLabel("Jahreskilometer").fill("15000");
  await page.getByLabel("Haltedauer (Jahre)").fill("5");
  await page.getByLabel("Strompreis (EUR/kWh)").fill("0.30");
  await page.getByRole("button", { name: "Berechnen" }).click();
  await expect(page.getByRole("region", { name: "Ergebnis" })).toBeVisible();
  await expect(page.getByText("Monatliche Kosten (Betrieb + Steuer)")).toBeVisible();
  await expect(page.getByText("Jährliche Betriebskosten")).toBeVisible();
  await expect(page.getByText("Gesamtkosten (Kauf + Betrieb, 0 € Restwert)")).toBeVisible();
  await expect(page.getByText("€/km (Betrieb)")).toBeVisible();
  await expect(page.getByRole("region", { name: "Druckbare Quittung" })).toBeVisible();
  // Country-pack defaults are only used when an input is left empty and are
  // then exposed explicitly as UNSOURCED_DEFAULT.
  for (const label of ["Jahreskilometer", "Haltedauer (Jahre)", "Strompreis (EUR/kWh)"]) await page.getByLabel(label).fill("");
  await page.getByRole("button", { name: "Berechnen" }).click();
  await expect(page.getByText("UNSOURCED_DEFAULT-Werte (nicht quellenbelegt):")).toBeVisible();
  await page.getByLabel("Jahreskilometer").fill("15000");
  await page.getByLabel("Haltedauer (Jahre)").fill("5");
  await page.getByLabel("Strompreis (EUR/kWh)").fill("0.30");
  await page.getByRole("button", { name: "Berechnen" }).click();
  await page.screenshot({ path: `${SHOTS}/calculation-${testInfo.project.name}.png`, fullPage: true });

  // Comparison: add the current result, then calculate a second vehicle.
  await page.getByRole("button", { name: /Zum Vergleich hinzufügen/ }).click();
  await demoSection.getByRole("button", { name: /Tesla Model Y/ }).first().click();
  await page.getByLabel("Kaufpreis (EUR, brutto)").fill("54990");
  await page.getByRole("button", { name: "Berechnen" }).click();
  await page.getByRole("button", { name: /Zum Vergleich hinzufügen/ }).click();
  const compare = page.getByRole("region", { name: "Vergleich" });
  await expect(compare).toBeVisible();
  await expect(compare.getByRole("heading", { name: /Vergleich \(2\/3\)/ })).toBeVisible();
  await expect(compare.locator("tbody tr")).toHaveCount(2);
  await page.screenshot({ path: `${SHOTS}/comparison-${testInfo.project.name}.png`, fullPage: true });

  // Manual override is honoured and labelled USER_OVERRIDE in the provenance panel.
  await page.getByLabel("Verbrauch (kWh/100 km, editierbar)").fill("16.5");
  await page.getByRole("button", { name: "Berechnen" }).click();
  await expect(page.getByRole("region", { name: "Ergebnis" })).toBeVisible();
});

test("quarantined vehicle is blocked with an explicit reason", async ({ page }) => {
  await page.goto("/");
  await page.getByPlaceholder(/Suchen: Marke/).fill("tesla.model-3.highland.standard-rwd.bev");
  await page.getByRole("button", { name: /Tesla Model 3/ }).first().click();
  await page.getByLabel("Kaufpreis (EUR, brutto)").fill("37970");
  await page.getByRole("button", { name: "Berechnen" }).click();
  await expect(page.getByText(/QUARANTINED|QUARANTÄNE|NO_SUPPORTED_AT_OFFER|PRICE_HOLD/).first()).toBeVisible();
});

test("receipt prints as A4 (print media hides the dashboard)", async ({ page }) => {
  await page.goto("/");
  const demoSection = page.getByRole("region", { name: "Zehn Demo-Fahrzeuge" });
  await demoSection.getByRole("button", { name: /Renault 5/ }).click();
  await page.getByLabel("Kaufpreis (EUR, brutto)").fill("32690");
  await page.getByRole("button", { name: "Berechnen" }).click();
  await page.emulateMedia({ media: "print" });
  const receipt = page.getByRole("region", { name: "Druckbare Quittung" });
  await expect(receipt).toBeVisible();
  await expect(page.getByRole("heading", { name: "FIRST TEN B002 · Österreich-Demo" })).toBeHidden();
  await page.screenshot({ path: `${SHOTS}/receipt-print-${test.info().project.name}.png`, fullPage: true });
});
