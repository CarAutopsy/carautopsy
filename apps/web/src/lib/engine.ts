import { cardFromDetail, type VehicleCard } from "./inventory";

// Explicit configuration only: no hardcoded private runner address. When the
// variable is absent the engine is treated as unavailable (fail closed).
export const ENGINE_URL: string | undefined = process.env.CARAUTOPSY_ENGINE_URL;

export type EngineVehicle = {
  variant_id: string;
  make: string | null;
  model: string | null;
  variant_name: string | null;
  generation: string | null;
  model_year_from: number | null;
  model_year_to: number | null;
  powertrain: string | null;
  vehicle_class: string | null;
  body_style: string | null;
  price_tier: string | null;
  offers: unknown[];
  accepted: boolean;
  missing_mandatory_inputs: string[];
  approximate_fields: string[];
  unavailable_fields: string[];
  owner_decision_fields: string[];
  validation_failures: string[];
  quarantined: boolean;
  // Optional explicit per-market TCO readiness; absent means no market may
  // be advertised as TCO-ready (readiness is never inferred from offers).
  tco_ready_markets?: string[];
};

export type EngineResearchCoverage = {
  distinct_families_observed?: number;
  families_researched?: number;
  families_verified?: number;
  families_tco_ready?: number;
  roster_size?: number;
  note?: string;
};

// BACKBONE II contract: the obsolete `ledger_count` field was removed.
// Canonical catalogue variants, calculation-ready configurations and
// research families are separate populations and must never be merged
// into a single vehicle count.
export type EngineCoverage = {
  catalog_variant_count?: number;
  accepted_count: number;
  rejected_count: number;
  accepted_ids: string[];
  rejected: {
    variant_id: string;
    missing_mandatory_inputs: string[];
    validation_failures: string[];
    approximate_fields: string[];
    unavailable_fields: string[];
    owner_decision_fields: string[];
  }[];
  engine_version?: string;
  engine_commit?: string;
  catalog_revision?: string;
  country_pack?: string;
  country_pack_status?: string;
  research_coverage?: EngineResearchCoverage;
};

export type EngineFacets = {
  makes?: string[];
  models?: string[];
  body_styles?: string[];
  powertrains?: string[];
};

export type EngineVehicleDetail = {
  record?: Record<string, unknown>;
  adapter?: {
    accepted?: boolean;
    tco_calculated?: boolean;
    engine_invoked?: boolean;
    missing_mandatory_inputs?: string[];
    approximate_fields?: string[];
    unavailable_fields?: string[];
    owner_decision_fields?: string[];
    validation_failures?: string[];
  };
};

export type TcoResult = Record<string, unknown>;

export class EngineUnavailableError extends Error {
  constructor() {
    super("engine unreachable");
    this.name = "EngineUnavailableError";
  }
}

export class EngineHttpError extends Error {
  status: number;

  constructor(status: number, path: string) {
    super(`engine request failed: ${status} ${path}`);
    this.name = "EngineHttpError";
    this.status = status;
  }
}

export async function engineFetch(path: string, init?: RequestInit): Promise<Response> {
  if (!ENGINE_URL) {
    throw new EngineUnavailableError();
  }
  return fetch(`${ENGINE_URL}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    cache: "no-store",
  });
}

async function engineJson<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await engineFetch(path, init);
  } catch {
    throw new EngineUnavailableError();
  }
  if (!res.ok) throw new EngineHttpError(res.status, path);
  try {
    return (await res.json()) as T;
  } catch {
    throw new Error(`engine returned a non-JSON response for ${path}`);
  }
}

export function getFacets(): Promise<EngineFacets> {
  return engineJson<EngineFacets>("/facets");
}

export function getCoverage(): Promise<EngineCoverage> {
  return engineJson<EngineCoverage>("/coverage");
}

export function getVehicleDetail(id: string): Promise<EngineVehicleDetail> {
  return engineJson<EngineVehicleDetail>(`/vehicles/${encodeURIComponent(id)}`);
}

export async function searchVehicles(
  params: Record<string, string>,
): Promise<{ items: EngineVehicle[]; total: number }> {
  const qs = new URLSearchParams(params).toString();
  return engineJson<{ items: EngineVehicle[]; total: number }>(`/vehicles${qs ? `?${qs}` : ""}`);
}

export async function runScenario(
  body: unknown,
): Promise<{ tco: TcoResult; [key: string]: unknown }> {
  return engineJson("/scenario", { method: "POST", body: JSON.stringify(body) });
}

export async function runReport(
  body: unknown,
): Promise<{ report: unknown; html: string; mode: string; mode_reasons: string[] }> {
  return engineJson("/report", { method: "POST", body: JSON.stringify(body) });
}

// Authoritative calculation-ready selection: coverage.accepted_ids resolved
// to individual vehicle details. The /vehicles list endpoint is capped at
// 100 records and does not support an accepted filter, so it must never be
// used as the source of the calculation-ready inventory.
export async function getAcceptedCards(): Promise<VehicleCard[]> {
  const coverage = await getCoverage();
  const ids = Array.isArray(coverage.accepted_ids) ? coverage.accepted_ids : [];
  const details = await Promise.all(ids.map((id) => getVehicleDetail(id).catch(() => null)));
  return details
    .map((detail) => (detail ? cardFromDetail(detail) : null))
    .filter((card): card is VehicleCard => card !== null);
}

