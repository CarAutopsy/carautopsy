import { promises as fs } from "node:fs";
import path from "node:path";
import Explorer, { type Baseline, type Payload, type Result } from "../explorer";



function parseStrictTimestamp(value: unknown): number {
  if (
    typeof value !== "string" ||
    !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$/.test(value)
  ) {
    return Number.NaN;
  }
  const [year, month, day] = value.slice(0, 10).split("-").map(Number);
  const calendarDate = new Date(0);
  calendarDate.setUTCHours(0, 0, 0, 0);
  calendarDate.setUTCFullYear(year, month - 1, day);
  if (
    year < 1 ||
    calendarDate.getUTCFullYear() !== year ||
    calendarDate.getUTCMonth() !== month - 1 ||
    calendarDate.getUTCDate() !== day
  ) {
    return Number.NaN;
  }
  return Date.parse(value);
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isFiniteNumber(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

function isNullableFiniteNumber(value: unknown): value is number | null {
  return value === null || isFiniteNumber(value);
}

function isNullableString(value: unknown): value is string | null {
  return value === null || typeof value === "string";
}

function isStringArray(value: unknown): value is string[] {
  return Array.isArray(value) && value.every((item) => typeof item === "string");
}

function isPositiveIntegerArray(value: unknown): value is number[] {
  return Array.isArray(value) && value.length > 0 && value.every((item) => Number.isSafeInteger(item) && item > 0);
}

function isStringRecord(value: unknown): value is Record<string, string> {
  return isRecord(value) && Object.values(value).every((item) => typeof item === "string");
}

function isResult(value: unknown): value is Result {
  if (!isRecord(value)) return false;
  return (
    typeof value.variant_id === "string" &&
    isNullableString(value.make) &&
    isNullableString(value.model) &&
    isNullableString(value.variant_name) &&
    typeof value.powertrain === "string" &&
    isFiniteNumber(value.power_kw) &&
    isNullableFiniteNumber(value.co2_gkm) &&
    isNullableFiniteNumber(value.list_price_eur) &&
    isNullableFiniteNumber(value.production_year ?? null) &&
    (value.fuel_type === undefined || typeof value.fuel_type === "string") &&
    isFiniteNumber(value.nova_eur) &&
    isFiniteNumber(value.motor_tax_monthly_eur) &&
    isFiniteNumber(value.energy_5y_eur) &&
    isFiniteNumber(value.maintenance_5y_eur) &&
    isFiniteNumber(value.insurance_5y_eur) &&
    isFiniteNumber(value.tyres_5y_eur) &&
    isFiniteNumber(value.inspection_5y_eur) &&
    isFiniteNumber(value.total_5y_eur) &&
    isFiniteNumber(value.monthly_eur) &&
    isNullableString(value.data_confidence) &&
    // #209 optional schedule and provenance keys: absent on older artifacts.
    (value.inspection_count === undefined || (Number.isSafeInteger(value.inspection_count) && Number(value.inspection_count) >= 0)) &&
    (value.inspection_due_dates === undefined || isStringArray(value.inspection_due_dates)) &&
    (value.first_registration_date === undefined || typeof value.first_registration_date === "string") &&
    (value.inspection_intervals_years === undefined || isPositiveIntegerArray(value.inspection_intervals_years)) &&
    (value.inspection_unit_cost_eur === undefined || isFiniteNumber(value.inspection_unit_cost_eur)) &&
    (value.inspection_unit_cost_min_eur == null || isFiniteNumber(value.inspection_unit_cost_min_eur)) &&
    (value.inspection_unit_cost_max_eur == null || isFiniteNumber(value.inspection_unit_cost_max_eur)) &&
    (value.cost_provenance === undefined || isStringRecord(value.cost_provenance)) &&
    (value.contains_unsourced === undefined || typeof value.contains_unsourced === "boolean")
  );
}

function isPayload(value: unknown): value is Payload {
  if (!isRecord(value) || !Array.isArray(value.results) || !value.results.every(isResult)) return false;
  if (!isRecord(value.summary) || !isRecord(value.envelope)) return false;
  const { summary, envelope } = value;
  return (
    typeof summary.variants === "number" &&
    Number.isSafeInteger(summary.variants) &&
    summary.variants >= 0 &&
    isNullableFiniteNumber(summary.bev_avg_monthly_eur) &&
    isNullableFiniteNumber(summary.ice_avg_monthly_eur) &&
    typeof envelope.engine_version === "string" &&
    typeof envelope.country_pack === "string" &&
    typeof envelope.country_pack_status === "string" &&
    typeof envelope.generated_utc === "string" &&
    (envelope.note === undefined || typeof envelope.note === "string")
  );
}

function yamlNumber(text: string, key: string): number {
  const match = text.match(new RegExp(`^\\s*${key}:\\s*([0-9.]+)\\s*$`, "m"));
  const parsed = match ? Number(match[1]) : Number.NaN;
  return Number.isFinite(parsed) ? parsed : 0;
}

export const dynamic = "force-dynamic";

async function publicationIssues(data: Payload): Promise<string[]> {
  const issues: string[] = [];
  const root = path.resolve(process.cwd(), "..", "..");
  let manifest: string;
  let contractRaw: string;
  let defaultsRaw: string;
  try {
    [manifest, contractRaw, defaultsRaw] = await Promise.all([
      fs.readFile(path.join(root, "country-packs", "AT", "manifest.yaml"), "utf8"),
      fs.readFile(path.join(root, "tco-contract.json"), "utf8"),
      fs.readFile(path.join(root, "country-packs", "AT", "defaults.yaml"), "utf8"),
    ]);
  } catch {
    return ["The country-pack manifest, TCO contract or defaults could not be read; no figures are shown."];
  }
  let contract: Record<string, unknown>;
  try {
    const parsed: unknown = JSON.parse(contractRaw);
    if (!isRecord(parsed)) throw new Error("invalid contract");
    contract = parsed;
  } catch {
    return ["The shared TCO contract is invalid; no figures are shown."];
  }
  const expectedEngineVersion = contract.engine_version;
  const maxAgeDays = contract.max_artifact_age_days;
  const futureSkewMinutes = contract.max_future_skew_minutes;
  if (
    typeof expectedEngineVersion !== "string" ||
    typeof maxAgeDays !== "number" || !Number.isFinite(maxAgeDays) || maxAgeDays <= 0 ||
    typeof futureSkewMinutes !== "number" || !Number.isFinite(futureSkewMinutes) || futureSkewMinutes < 0
  ) {
    return ["The shared TCO contract has invalid version or freshness settings; no figures are shown."];
  }
  const version = manifest.match(/^version:\s*["']?([^"'\s#]+)["']?\s*$/m)?.[1];
  const status = manifest.match(/^status:\s*([A-Za-z_-]+)\s*$/m)?.[1];
  if (!version || !status) {
    return ["The Austrian country-pack version or status is invalid; no figures are shown."];
  }
  if (data.envelope.engine_version !== expectedEngineVersion) {
    issues.push(`Artifact engine ${String(data.envelope.engine_version ?? "missing")} does not match current engine.`);
  }
  if (data.envelope.country_pack !== `AT@${version}`) {
    issues.push(`Artifact country pack ${String(data.envelope.country_pack ?? "missing")} does not match current pack.`);
  }
  if (data.envelope.country_pack_status !== status) {
    issues.push("Artifact country-pack status does not match the current manifest.");
  }
  if (status !== "verified") {
    issues.push(`The current Austrian tax pack is "${status}"; legal verification is required before figures are shown.`);
  }
  const generatedAt = parseStrictTimestamp(data.envelope.generated_utc);
  if (!Number.isFinite(generatedAt)) {
    issues.push("Artifact generation timestamp is missing or invalid.");
  } else {
    const age = Date.now() - generatedAt;
    if (age > maxAgeDays * 86400000) issues.push("Artifact is older than the freshness limit.");
    if (age < -futureSkewMinutes * 60000) issues.push("Artifact timestamp is unexpectedly in the future.");
  }
  if (yamlNumber(defaultsRaw, "annual_km_default") <= 0 || yamlNumber(defaultsRaw, "horizon_years_default") <= 0) {
    issues.push("Baseline assumptions are unavailable; no figures are shown.");
  }
  return issues;
}

export default async function Home() {
  let data: Payload | null = null;
  let loadError = false;
  try {
    const raw = await fs.readFile(path.join(process.cwd(), "public", "data", "autopsies.json"), "utf8");
    const parsed: unknown = JSON.parse(raw);
    if (!isPayload(parsed)) throw new Error("Invalid TCO publication payload");
    data = parsed;
  } catch {
    loadError = true;
  }

  const root = path.resolve(process.cwd(), "..", "..");
  const [defaultsRaw, countriesRaw, profilesRaw] = await Promise.all([
    fs.readFile(path.join(root, "country-packs", "AT", "defaults.yaml"), "utf8").catch(() => ""),
    fs.readFile(path.join(root, "data", "country_ownership_config.json"), "utf8").catch(() => "{}"),
    fs.readFile(path.join(root, "data", "generation_profiles.json"), "utf8").catch(() => "{}"),
  ]);
  const baseline: Baseline = {
    annualKm: yamlNumber(defaultsRaw, "annual_km_default") || 15000,
    years: yamlNumber(defaultsRaw, "horizon_years_default") || 5,
    electricity: yamlNumber(defaultsRaw, "default_tariff_eur_kwh") || 0.35,
    petrol: yamlNumber(defaultsRaw, "petrol_eur_l") || 1.65,
    diesel: yamlNumber(defaultsRaw, "diesel_eur_l") || 1.55,
    tyreIntervalKm: yamlNumber(defaultsRaw, "replacement_interval_km") || 30000,
    tyreCost: yamlNumber(defaultsRaw, "average_cost_eur") || 800,
  };
  const countries = JSON.parse(countriesRaw) as { countries: Record<string, { status: string; statutory_rates: string }> };
  const generationProfiles = JSON.parse(profilesRaw) as { status: string; profiles: Record<string, unknown> };
  const issues = loadError || !data ? ["The published data file is missing or invalid."] : await publicationIssues(data);

  return (
    <Explorer
      data={data ?? { results: [], summary: { variants: 0, bev_avg_monthly_eur: null, ice_avg_monthly_eur: null }, envelope: {} }}
      baseline={baseline}
      countries={countries}
      generationProfiles={generationProfiles}
      publicationIssues={issues}
      stale={loadError}
    />
  );
}
