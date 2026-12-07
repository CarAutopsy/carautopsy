import { cardFromDetail, type VehicleCard } from "./inventory";

// The engine caps /vehicles at limit=100 while the catalogue holds more
// records, and it does not support an "accepted" query filter. The
// authoritative calculation-ready list is coverage.accepted_ids; each id is
// then fetched individually. Never fall back to filtering a capped page and
// presenting it as the full inventory.
export async function fetchAcceptedCards(): Promise<VehicleCard[]> {
  const coverageRes = await fetch("/api/coverage", { cache: "no-store" });
  if (!coverageRes.ok) throw new Error("Vehicle service unavailable. Please retry.");
  const coverage: unknown = await coverageRes.json();
  const ids = acceptedIdsFrom(coverage);
  const cards = await Promise.all(
    ids.map(async (id) => {
      const res = await fetch(`/api/vehicles/${encodeURIComponent(id)}`, { cache: "no-store" });
      if (!res.ok) return null;
      const detail: unknown = await res.json();
      return cardFromDetail(detail);
    }),
  );
  return cards.filter((card): card is VehicleCard => card !== null);
}

export function acceptedIdsFrom(coverage: unknown): string[] {
  if (typeof coverage !== "object" || coverage === null) return [];
  const ids = (coverage as { accepted_ids?: unknown }).accepted_ids;
  return Array.isArray(ids) ? ids.filter((id): id is string => typeof id === "string") : [];
}
