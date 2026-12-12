export type YearRecord = {
  inventory_config_id: string; make: string; model: string; model_year: number | null; variant: string | null; in_master: boolean;
  generation?: string | null; drivetrain?: string | null;
  /** Evidenced model-year span of a merged configuration (one car, one ID). `to` null = still offered. */
  model_year_from?: number | null; model_year_to?: number | null;
};

/** Newest model year the selector offers for an open span (the ledger's as-of year). */
export const LATEST_MODEL_YEAR = 2026;

const isYear = (y: unknown): y is number => typeof y === "number" && Number.isInteger(y) && y > 0;

/** Every model year a configuration covers, newest first; ["unknown"] when the ledger states none. */
export function modelYearsOf(row: YearRecord): string[] {
  if (isYear(row.model_year_from)) {
    const to = isYear(row.model_year_to) ? row.model_year_to : LATEST_MODEL_YEAR;
    const out: string[] = [];
    for (let y = Math.max(to, row.model_year_from); y >= row.model_year_from; y--) out.push(String(y));
    return out;
  }
  return isYear(row.model_year) ? [String(row.model_year)] : ["unknown"];
}

/** The default year for a configuration: its newest one. */
export function modelYearKey(row: YearRecord): string {
  return modelYearsOf(row)[0];
}

export function modelYearOptions(rows: readonly YearRecord[]): string[] {
  return [...new Set(rows.flatMap(modelYearsOf))].sort((a, b) => a === "unknown" ? (b === "unknown" ? 0 : 1) : b === "unknown" ? -1 : Number(b) - Number(a));
}

export function variantsForYear<T extends YearRecord>(rows: readonly T[], year: string): T[] {
  return year ? rows.filter((row) => modelYearsOf(row).includes(year)) : [];
}

export function variantLabel(row: YearRecord, group: readonly YearRecord[]): string {
  const name = row.variant || "Variant not recorded";
  const same = group.filter((item) => (item.variant || "Variant not recorded") === name);
  const position = same.findIndex((item) => item.inventory_config_id === row.inventory_config_id);
  const gens = new Set(same.map((item) => item.generation || ""));
  const detail = same.length < 2 ? "" : gens.size === same.length ? ` — ${row.generation || "generation unknown"}` : ` — ${row.generation || "generation unknown"} / research record ${position + 1}`;
  return name + detail + (row.in_master ? "" : " — blocked");
}
