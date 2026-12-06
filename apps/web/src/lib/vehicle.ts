export type Vehicle = {
  variant_id: string;
  make: string | null;
  model: string | null;
  variant_name: string | null;
  powertrain: string;
  fuel_type?: string;
  production_year?: number | null;
  power_kw: number;
  co2_gkm: number | null;
  list_price_eur: number | null;
  nova_eur: number;
  motor_tax_monthly_eur: number;
  energy_5y_eur: number;
  maintenance_5y_eur: number;
  insurance_5y_eur: number;
  tyres_5y_eur: number;
  inspection_5y_eur: number;
  total_5y_eur: number;
  monthly_eur: number;
  data_confidence: string | null;
};

export type Baseline = {
  annualKm: number;
  years: number;
  electricity: number;
  petrol: number;
  diesel: number;
  tyreIntervalKm: number;
  tyreCost: number;
};

export type Assumption = {
  annualKm: number;
  years: number;
  electricity: number;
  petrol: number;
  diesel: number;
  purchaseDeltaPct: number;
  depreciationPctPerYear: number;
  usedCarAgeYears: number;
  usedCarKm: number;
  unexpectedMaintenanceEur: number;
};

export type Recalculated = Vehicle & {
  purchase_eur: number;
  depreciation_eur: number;
  total_adjusted_eur: number;
  monthly_adjusted_eur: number;
  evidence: "VERIFIED" | "ESTIMATED";
};

export const DEFAULT_ASSUMPTION: Assumption = {
  annualKm: 15000,
  years: 5,
  electricity: 0.35,
  petrol: 1.65,
  diesel: 1.55,
  purchaseDeltaPct: 0,
  depreciationPctPerYear: 0,
  usedCarAgeYears: 3,
  usedCarKm: 45000,
  unexpectedMaintenanceEur: 0,
};

export const ASSUMPTION_BOUNDS: Record<keyof Assumption, [number, number]> = {
  annualKm: [1000, 100000],
  years: [1, 15],
  electricity: [0.01, 2],
  petrol: [0.1, 5],
  diesel: [0.1, 5],
  purchaseDeltaPct: [-90, 200],
  depreciationPctPerYear: [0, 50],
  usedCarAgeYears: [0, 30],
  usedCarKm: [0, 500000],
  unexpectedMaintenanceEur: [0, 50000],
};

export function clampAssumptions(raw: Partial<Assumption>, fallback: Assumption): Assumption {
  const next = { ...fallback };
  for (const key of Object.keys(ASSUMPTION_BOUNDS) as (keyof Assumption)[]) {
    const value = raw[key];
    const [min, max] = ASSUMPTION_BOUNDS[key];
    if (typeof value === "number" && Number.isFinite(value)) {
      next[key] = Math.min(max, Math.max(min, value));
    }
  }
  return next;
}

const fuelLabel: Record<string, string> = {
  BEV: "Electric",
  ELECTRIC: "Electric",
  ICE_PETROL: "Petrol",
  PETROL: "Petrol",
  ICE_DIESEL: "Diesel",
  DIESEL: "Diesel",
  HYBRID: "Hybrid",
  PLUG_IN_HYBRID: "Plug-in hybrid",
  UNKNOWN: "UNKNOWN",
};

export function fuelOf(result: Vehicle): string {
  const key = String(result.fuel_type ?? result.powertrain ?? "UNKNOWN").toUpperCase();
  return fuelLabel[key] ?? key;
}

export function formatEur(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "UNKNOWN";
  return new Intl.NumberFormat("de-AT", {
    style: "currency",
    currency: "EUR",
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(value);
}

export function formatNumber(value: number): string {
  return new Intl.NumberFormat("de-AT", { maximumFractionDigits: 0 }).format(value);
}

export function recalculate(result: Vehicle, assumption: Assumption, baseline: Baseline): Recalculated {
  const kmRatio = assumption.annualKm / baseline.annualKm;
  const yearRatio = assumption.years / baseline.years;
  const priceRatio = result.powertrain === "bev"
    ? assumption.electricity / baseline.electricity
    : result.powertrain === "ice_diesel"
      ? assumption.diesel / baseline.diesel
      : assumption.petrol / baseline.petrol;
  const purchase = (result.list_price_eur ?? 0) * (1 + assumption.purchaseDeltaPct / 100);
  const depreciation = purchase * (assumption.depreciationPctPerYear / 100) * assumption.years;
  const energy = result.energy_5y_eur * kmRatio * yearRatio * priceRatio;
  const maintenance = result.maintenance_5y_eur * yearRatio;
  const insurance = result.insurance_5y_eur * yearRatio;
  const tyres = result.tyres_5y_eur * kmRatio * yearRatio;
  const inspection = result.inspection_5y_eur * yearRatio;
  const motorTax = result.motor_tax_monthly_eur * 12 * assumption.years;
  const total = result.nova_eur + motorTax + energy + maintenance + insurance + tyres + inspection
    + depreciation + assumption.unexpectedMaintenanceEur;
  const estimated = assumption.annualKm !== baseline.annualKm
    || assumption.years !== baseline.years
    || assumption.purchaseDeltaPct !== 0
    || assumption.depreciationPctPerYear !== 0
    || assumption.electricity !== baseline.electricity
    || assumption.petrol !== baseline.petrol
    || assumption.diesel !== baseline.diesel;
  return {
    ...result,
    purchase_eur: purchase,
    depreciation_eur: depreciation,
    total_adjusted_eur: total,
    monthly_adjusted_eur: total / (assumption.years * 12),
    energy_5y_eur: energy,
    maintenance_5y_eur: maintenance,
    insurance_5y_eur: insurance,
    tyres_5y_eur: tyres,
    inspection_5y_eur: inspection,
    evidence: estimated ? "ESTIMATED" : "VERIFIED",
  };
}

export function evidenceBadge(result: Vehicle, synthetic: boolean): string {
  if (synthetic) return "SYNTHETIC";
  const confidence = String(result.data_confidence ?? "").toLowerCase();
  if (confidence === "high") return "HIGH CONFIDENCE";
  if (confidence === "medium") return "MEDIUM CONFIDENCE";
  if (confidence === "low") return "LOW CONFIDENCE";
  return "UNAVAILABLE";
}

export function vehicleLabel(result: Vehicle): string {
  return [result.make ?? "UNKNOWN", result.model ?? "UNKNOWN", result.variant_name ?? ""].filter(Boolean).join(" ");
}

export function loanPayment(principal: number, annualRatePct: number, months: number): number {
  if (!Number.isFinite(principal) || principal <= 0) return 0;
  if (!Number.isFinite(months) || months <= 0) return 0;
  const rate = annualRatePct / 100 / 12;
  if (rate === 0) return principal / months;
  return (principal * rate) / (1 - (1 + rate) ** -months);
}
