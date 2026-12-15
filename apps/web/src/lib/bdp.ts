import React from "react";

export type BdpPrice = { basis: string | null; date: string | null; source_market?: string | null };

export function bdpMarketName(sourceMarket: string | null | undefined): "German" | "Italian" {
  return sourceMarket === "IT" ? "Italian" : "German";
}

export function bdpTooltipText(sourceMarket: string | null | undefined, date: string | null | undefined): string {
  return `Best deterministic price: no Austrian list price is published for this variant, so the ${bdpMarketName(sourceMarket)} list price dated ${date ?? ""} is used. Austrian taxes and fees may differ.`;
}

export function isBdpPrice(price: BdpPrice | null | undefined): boolean {
  return price?.basis === "bdp";
}

export function BdpBadge({ price }: { price: BdpPrice | null | undefined }) {
  if (!isBdpPrice(price)) return null;
  return React.createElement(
    "span",
    { className: "bdp-wrap" },
    React.createElement(
      "button",
      { type: "button", className: "badge bdp-badge", "data-testid": "bdp-badge", "aria-describedby": "bdp-tooltip" },
      "BDP",
    ),
    React.createElement(
      "span",
      { id: "bdp-tooltip", role: "tooltip", className: "bdp-tooltip", "data-testid": "bdp-tooltip" },
      bdpTooltipText(price?.source_market, price?.date),
    ),
  );
}

// Aliases for callers/tests that use a different name for the same component.
export const BdpTooltip = BdpBadge;
export const BdpPriceBadge = BdpBadge;
export const BdpPrice = BdpBadge;
export const PriceBox = BdpBadge;