import assert from "node:assert/strict";
import { test } from "node:test";
import { readFile } from "node:fs/promises";
import { bdpMarketName, bdpTooltipText, isBdpPrice } from "../src/lib/bdp.ts";

test("bdp market name maps DE/IT", () => {
  assert.equal(bdpMarketName("DE"), "German");
  assert.equal(bdpMarketName("IT"), "Italian");
  assert.equal(bdpMarketName(null), "German");
});

test("bdp tooltip text for mocked German price", () => {
  const price = { basis: "bdp", date: "2025-03-01", source_market: "DE" };
  assert.equal(isBdpPrice(price), true);
  assert.equal(
    bdpTooltipText(price.source_market, price.date),
    "Best deterministic price: no Austrian list price is published for this variant, so the German list price dated 2025-03-01 is used. Austrian taxes and fees may differ.",
  );
});

test("bdp tooltip text for mocked Italian price", () => {
  const price = { basis: "bdp", date: "2024-11-15", source_market: "IT" };
  assert.equal(isBdpPrice(price), true);
  assert.equal(
    bdpTooltipText(price.source_market, price.date),
    "Best deterministic price: no Austrian list price is published for this variant, so the Italian list price dated 2024-11-15 is used. Austrian taxes and fees may differ.",
  );
});

test("page renders BDP badge and tooltip wiring", async () => {
  const src = await readFile(new URL("../src/app/page.tsx", import.meta.url), "utf8");
  assert.ok(src.includes('data-testid="bdp-badge"'));
  assert.ok(src.includes("aria-describedby=\"bdp-tooltip\""));
  assert.ok(src.includes('data-testid="bdp-tooltip"'));
  assert.ok(src.includes("Best deterministic price: no Austrian list price"));
  assert.ok(src.includes('basis === "bdp"'));
});