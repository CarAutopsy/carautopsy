export type YearRecord = {
  inventory_config_id: string; make: string; model: string; model_year: number | null; variant: string | null; in_master: boolean;
  generation?: string | null; drivetrain?: string | null;
  /** Evidenced model-year span of a merged configuration (one car, one ID). `to` null = still offered. */
  model_year_from?: number | null; model_year_to?: number | null;
};

/** Fallback for the newest model year of an open span; callers pass the gateway's as-of year (yearOf(as_of)). */
export const LATEST_MODEL_YEAR = 2026;

/** The year of an ISO as-of date from /configs, or the fallback when it is absent or malformed. */
export function yearOf(asOf: unknown): number {
  const y = typeof asOf === "string" ? Number(asOf.slice(0, 4)) : NaN;
  return Number.isInteger(y) && y > 1900 ? y : LATEST_MODEL_YEAR;
}

const isYear = (y: unknown): y is number => typeof y === "number" && Number.isInteger(y) && y > 0;

/** Every model year a configuration covers, newest first; ["unknown"] when the ledger states none. */
export function modelYearsOf(row: YearRecord, latest: number = LATEST_MODEL_YEAR): string[] {
  if (isYear(row.model_year_from)) {
    const to = isYear(row.model_year_to) ? row.model_year_to : latest;
    const out: string[] = [];
    for (let y = Math.max(to, row.model_year_from); y >= row.model_year_from; y--) out.push(String(y));
    return out;
  }
  return isYear(row.model_year) ? [String(row.model_year)] : ["unknown"];
}

/** The default year for a configuration: its newest one. */
export function modelYearKey(row: YearRecord, latest: number = LATEST_MODEL_YEAR): string {
  return modelYearsOf(row, latest)[0];
}

export function modelYearOptions(rows: readonly YearRecord[], latest: number = LATEST_MODEL_YEAR): string[] {
  return [...new Set(rows.flatMap((r) => modelYearsOf(r, latest)))].sort((a, b) => a === "unknown" ? (b === "unknown" ? 0 : 1) : b === "unknown" ? -1 : Number(b) - Number(a));
}

export function variantsForYear<T extends YearRecord>(rows: readonly T[], year: string, latest: number = LATEST_MODEL_YEAR): T[] {
  return year ? rows.filter((row) => modelYearsOf(row, latest).includes(year)) : [];
}

export function variantLabel(row: YearRecord, group: readonly YearRecord[]): string {
  const name = row.variant || "Variant not recorded";
  const same = group.filter((item) => (item.variant || "Variant not recorded") === name);
  const position = same.findIndex((item) => item.inventory_config_id === row.inventory_config_id);
  const gens = new Set(same.map((item) => item.generation || ""));
  const detail = same.length < 2 ? "" : gens.size === same.length ? ` — ${row.generation || "generation unknown"}` : ` — ${row.generation || "generation unknown"} / research record ${position + 1}`;
  return name + detail + (row.in_master ? "" : " — blocked");
}

/** New mode excludes known historical and unavailable records, not unknown research records. */
export function selectableInMode(row: YearRecord & { section?: string | null; market_status?: string | null }, mode: "new" | "used"): boolean {
  if (mode === "used") return true;
  if (row.section === "used" || ["historical", "not_sold_new", "used_market_only", "quarantined"].includes(row.market_status ?? "")) return false;
  const end = row.model_year_to ?? (row.model_year_from == null ? row.model_year : null);
  return end == null || end >= 2025;
}

/** A historical or foreign reference is never an automatic purchase-price assumption. */
export function purchasePrefill(row: YearRecord & { section?: string | null; market_status?: string | null }, mode: "new" | "used", price: { prefill: number | null; basis?: string | null }, market: "AT" | "DE"): number | null {
  return mode === "new" && selectableInMode(row, mode) && price.basis !== "bdp" && !(market === "AT" && row.market_status === "not_offered_in_AT") ? price.prefill : null;
}
