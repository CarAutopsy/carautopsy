export type YearRecord = { inventory_config_id: string; make: string; model: string; model_year: number | null; variant: string | null; in_master: boolean; generation?: string | null; drivetrain?: string | null };

export function modelYearKey(row: YearRecord): string {
  return typeof row.model_year === "number" && Number.isInteger(row.model_year) && row.model_year > 0 ? String(row.model_year) : "unknown";
}

export function modelYearOptions(rows: readonly YearRecord[]): string[] {
  return [...new Set(rows.map(modelYearKey))].sort((a, b) => a === "unknown" ? (b === "unknown" ? 0 : 1) : b === "unknown" ? -1 : Number(b) - Number(a));
}

export function variantsForYear<T extends YearRecord>(rows: readonly T[], year: string): T[] {
  return year ? rows.filter((row) => modelYearKey(row) === year) : [];
}

export function variantLabel(row: YearRecord, group: readonly YearRecord[]): string {
  const name = row.variant || "Variant not recorded";
  const same = group.filter((item) => (item.variant || "Variant not recorded") === name);
  const position = same.findIndex((item) => item.inventory_config_id === row.inventory_config_id);
  const detail = same.length > 1 ? ` — ${row.generation || "generation unknown"} / research record ${position + 1}` : "";
  return name + detail + (row.in_master ? "" : " — blocked");
}
