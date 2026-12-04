// KFG 1967 § 57a schedule and cost-provenance helpers for the explorer (#209).
// Mirrors engine/countries/at.py section_57a_due_dates; keep the two in step.

export type ProvenanceClass = "STATUTORY" | "MARKET_ESTIMATE" | "UNSOURCED_DEFAULT" | "USER_ASSUMPTION";

const RANK: Record<ProvenanceClass, number> = {
  STATUTORY: 0,
  MARKET_ESTIMATE: 1,
  USER_ASSUMPTION: 2,
  UNSOURCED_DEFAULT: 3,
};

export const PROVENANCE_CLASSES = Object.keys(RANK) as ProvenanceClass[];

export function isProvenanceClass(value: unknown): value is ProvenanceClass {
  return typeof value === "string" && Object.hasOwn(RANK, value);
}

/** The least reliable class; a total inherits its weakest component. */
export function weakest(classes: ProvenanceClass[]): ProvenanceClass | null {
  if (classes.length === 0) return null;
  return classes.reduce((a, b) => (RANK[b] > RANK[a] ? b : a));
}

type Ymd = { y: number; m: number; d: number };

export function parseIsoDate(value: string): Ymd | null {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  if (!match) return null;
  const [y, m, d] = [Number(match[1]), Number(match[2]), Number(match[3])];
  const probe = new Date(Date.UTC(y, m - 1, d));
  if (probe.getUTCFullYear() !== y || probe.getUTCMonth() !== m - 1 || probe.getUTCDate() !== d) return null;
  return { y, m, d };
}

const isLeap = (y: number) => (y % 4 === 0 && y % 100 !== 0) || y % 400 === 0;

/** Calendar anniversary; a 29 February anchor falls on 28 February in common years. */
export function anniversary(date: Ymd, years: number): Ymd {
  const y = date.y + years;
  if (date.m === 2 && date.d === 29 && !isLeap(y)) return { y, m: 2, d: 28 };
  return { y, m: date.m, d: date.d };
}

const key = (date: Ymd) => date.y * 10000 + date.m * 100 + date.d;

function addDays(date: Ymd, days: number): Ymd {
  const t = new Date(Date.UTC(date.y, date.m - 1, date.d + days));
  return { y: t.getUTCFullYear(), m: t.getUTCMonth() + 1, d: t.getUTCDate() };
}

/**
 * End of the half-open period [start, start + years). Whole years end on the
 * anniversary; a fractional remainder adds that share of the following year's
 * days (rounded), so 2.5 years ends about half a year after the 2nd anniversary.
 */
export function periodEnd(start: Ymd, years: number): Ymd {
  const whole = Math.floor(years);
  const base = anniversary(start, whole);
  const fraction = years - whole;
  if (fraction === 0) return base;
  const next = anniversary(start, whole + 1);
  const yearDays = Math.round((Date.UTC(next.y, next.m - 1, next.d) - Date.UTC(base.y, base.m - 1, base.d)) / 86400000);
  return addDays(base, Math.round(fraction * yearDays));
}

export function formatIsoDate(date: Ymd): string {
  return `${String(date.y).padStart(4, "0")}-${String(date.m).padStart(2, "0")}-${String(date.d).padStart(2, "0")}`;
}

/**
 * Modelled § 57a due dates in the half-open period [start, end).
 * Returns null (refuse) on invalid input instead of guessing.
 */
export function dueDates(
  firstRegistration: string,
  intervalsYears: number[],
  startOffsetYears: number,
  horizonYears: number,
): string[] | null {
  const first = parseIsoDate(firstRegistration);
  if (
    !first || intervalsYears.length === 0
    || intervalsYears.some((n) => !Number.isInteger(n) || n <= 0)
    || !Number.isInteger(startOffsetYears) || startOffsetYears < 0
    || !Number.isFinite(horizonYears) || horizonYears <= 0
  ) {
    return null;
  }
  const start = anniversary(first, startOffsetYears);
  const end = periodEnd(start, horizonYears);
  const dates: string[] = [];
  let offset = 0;
  for (let k = 0; ; k += 1) {
    offset += intervalsYears[Math.min(k, intervalsYears.length - 1)];
    const due = anniversary(first, offset);
    if (key(due) >= key(end)) return dates;
    if (key(due) >= key(start)) dates.push(formatIsoDate(due));
  }
}

export const COST_LINES = ["nova", "motor_tax", "energy", "maintenance", "insurance", "tyres", "inspection"] as const;
export type CostLine = (typeof COST_LINES)[number];

/**
 * Per-line provenance after the user's adjustments.
 * - `replaced`: the user supplied every default input of the line (e.g. the
 *   energy price), so the line becomes USER_ASSUMPTION.
 * - `weakened`: the user changed one input of several (e.g. annual km), so the
 *   line keeps the weaker of its own class and USER_ASSUMPTION.
 * Returns null for an artifact published before #209 (no provenance block).
 */
export function lineClasses(
  costProvenance: unknown,
  weakened: Partial<Record<CostLine, boolean>>,
  replaced: Partial<Record<CostLine, boolean>> = {},
): Record<CostLine, ProvenanceClass> | null {
  if (typeof costProvenance !== "object" || costProvenance === null) return null;
  const source = costProvenance as Record<string, unknown>;
  const out = {} as Record<CostLine, ProvenanceClass>;
  for (const line of COST_LINES) {
    const cls = source[line];
    if (!isProvenanceClass(cls)) return null;
    out[line] = replaced[line]
      ? "USER_ASSUMPTION"
      : weakened[line] ? (weakest([cls, "USER_ASSUMPTION"]) as ProvenanceClass) : cls;
  }
  return out;
}

/**
 * Evidence label for a cost total. Never "VERIFIED": the strongest possible
 * outcome is STATUTORY, and only when every line is statutory on a verified pack.
 */
export function totalEvidence(
  classes: Record<CostLine, ProvenanceClass> | null,
  packStatus: unknown,
): string {
  if (!classes) return "UNLABELLED";
  const worst = weakest(Object.values(classes)) as ProvenanceClass;
  if (worst === "STATUTORY" && packStatus !== "verified") return "STATUTORY (DRAFT PACK)";
  return worst;
}
