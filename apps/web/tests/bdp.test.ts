import assert from "node:assert/strict";
import { test } from "node:test";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { BdpBadge } from "../src/lib/bdp.ts";

test("renders the BDP badge as a button linked to the tooltip", () => {
  const price = { basis: "bdp", date: "2025-03-01", source_market: "DE" };
  const html = renderToStaticMarkup(React.createElement(BdpBadge, { price }));
  assert.match(html, /<button[^>]*data-testid="bdp-badge"/);
  assert.match(html, /aria-describedby="bdp-tooltip"/);
  assert.ok(html.includes('data-testid="bdp-tooltip"'));
  assert.ok(html.includes("Best deterministic price: no Austrian list price is published for this variant, so the German list price dated 2025-03-01 is used. Austrian taxes and fees may differ."));
});

test("renders the BDP tooltip text for an Italian price", () => {
  const price = { basis: "bdp", date: "2024-11-15", source_market: "IT" };
  const html = renderToStaticMarkup(React.createElement(BdpBadge, { price }));
  assert.ok(html.includes("Best deterministic price: no Austrian list price is published for this variant, so the Italian list price dated 2024-11-15 is used. Austrian taxes and fees may differ."));
});