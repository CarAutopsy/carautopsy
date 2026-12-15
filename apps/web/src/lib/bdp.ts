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