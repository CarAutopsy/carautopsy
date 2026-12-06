import { promises as fs } from "node:fs";
import path from "node:path";
import type { Baseline, Vehicle } from "./vehicle";

export type SiteData = {
  vehicles: Vehicle[];
  baseline: Baseline;
  envelope: Record<string, unknown>;
  warnings: string[];
  synthetic: boolean;
};

const FALLBACK_BASELINE: Baseline = {
  annualKm: 15000,
  years: 5,
  electricity: 0.35,
  petrol: 1.65,
  diesel: 1.55,
  tyreIntervalKm: 30000,
  tyreCost: 800,
};

export const DATA_NOTICE =
  "Illustrative local build. Published vehicle figures are evidence-gated and may be low-confidence; user-adjusted values are estimates, not verified quotations.";

function yamlNumber(text: string, key: string): number {
  const match = text.match(new RegExp(`^\\s*${key}:\\s*([0-9.]+)\\s*$`, "m"));
  const parsed = match ? Number(match[1]) : Number.NaN;
  return Number.isFinite(parsed) ? parsed : 0;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isVehicle(value: unknown): value is Vehicle {
  if (!isRecord(value)) return false;
  const numeric = [
    "power_kw", "nova_eur", "motor_tax_monthly_eur", "energy_5y_eur", "maintenance_5y_eur",
    "insurance_5y_eur", "tyres_5y_eur", "inspection_5y_eur", "total_5y_eur", "monthly_eur",
  ];
  return typeof value.variant_id === "string"
    && typeof value.powertrain === "string"
    && numeric.every((key) => typeof value[key] === "number" && Number.isFinite(value[key] as number))
    && (value.list_price_eur === null || typeof value.list_price_eur === "number")
    && (value.co2_gkm === null || typeof value.co2_gkm === "number");
}

export async function loadSiteData(): Promise<SiteData> {
  const webRoot = process.cwd();
  const repoRoot = path.resolve(webRoot, "..", "..");
  const warnings: string[] = [];
  let vehicles: Vehicle[] = [];
  let envelope: Record<string, unknown> = {};
  const baseline: Baseline = { ...FALLBACK_BASELINE };

  try {
    const raw = await fs.readFile(path.join(webRoot, "public", "data", "autopsies.json"), "utf8");
    const parsed: unknown = JSON.parse(raw);
    if (!isRecord(parsed) || !Array.isArray(parsed.results) || !parsed.results.every(isVehicle)) {
      warnings.push("The published vehicle artifact is missing or invalid. No vehicle figures are shown.");
    } else {
      vehicles = parsed.results;
      envelope = isRecord(parsed.envelope) ? parsed.envelope : {};
      if (parsed.results.some((vehicle) => vehicle.variant_id.startsWith("demo."))) {
        warnings.push("This catalogue contains synthetic demonstration records.");
      }
    }
  } catch {
    warnings.push("The published vehicle artifact could not be read. No vehicle figures are shown.");
  }

  try {
    const defaults = await fs.readFile(path.join(repoRoot, "country-packs", "AT", "defaults.yaml"), "utf8");
    baseline.annualKm = yamlNumber(defaults, "annual_km_default") || FALLBACK_BASELINE.annualKm;
    baseline.years = yamlNumber(defaults, "horizon_years_default") || FALLBACK_BASELINE.years;
    baseline.electricity = yamlNumber(defaults, "default_tariff_eur_kwh") || FALLBACK_BASELINE.electricity;
    baseline.petrol = yamlNumber(defaults, "petrol_eur_l") || FALLBACK_BASELINE.petrol;
    baseline.diesel = yamlNumber(defaults, "diesel_eur_l") || FALLBACK_BASELINE.diesel;
    baseline.tyreIntervalKm = yamlNumber(defaults, "replacement_interval_km") || FALLBACK_BASELINE.tyreIntervalKm;
    baseline.tyreCost = yamlNumber(defaults, "average_cost_eur") || FALLBACK_BASELINE.tyreCost;
  } catch {
    warnings.push("The Austrian defaults could not be read; built-in planning defaults are shown.");
  }

  if (envelope.country_pack_status && envelope.country_pack_status !== "verified") {
    warnings.push(`The current Austrian tax pack is "${String(envelope.country_pack_status)}"; figures remain illustrative until owner verification.`);
  }
  if (!envelope.generated_utc) warnings.push("The published artifact has no generation timestamp.");

  return {
    vehicles,
    baseline,
    envelope,
    warnings,
    synthetic: vehicles.some((vehicle) => vehicle.variant_id.startsWith("demo.")),
  };
}
