export const ENGINE_URL =
  process.env.CARAUTOPSY_ENGINE_URL || "http://100.77.22.45:8000";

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
};

export type EngineCoverage = {
  catalog_variant_count?: number;
  ledger_count: number;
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
  engine_version: string;
  country_pack: string;
  country_pack_status: string;
};

export type TcoResult = Record<string, unknown>;

export async function engineFetch(path: string, init?: RequestInit): Promise<Response> {
  return fetch(`${ENGINE_URL}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    cache: "no-store",
  });
}

export async function searchVehicles(params: Record<string, string>): Promise<{ items: EngineVehicle[]; total: number }> {
  const qs = new URLSearchParams(params).toString();
  const res = await engineFetch(`/vehicles${qs ? `?${qs}` : ""}`);
  if (!res.ok) throw new Error(`engine search failed: ${res.status}`);
  return res.json();
}

export async function getCoverage(): Promise<EngineCoverage> {
  const res = await engineFetch("/coverage");
  if (!res.ok) throw new Error(`engine coverage failed: ${res.status}`);
  return res.json();
}

export async function getVehicle(id: string): Promise<{ record: unknown; adapter: unknown }> {
  const res = await engineFetch(`/vehicles/${encodeURIComponent(id)}`);
  if (!res.ok) throw new Error(`engine vehicle failed: ${res.status}`);
  return res.json();
}

export async function runScenario(body: unknown): Promise<{ tco: TcoResult; [key: string]: unknown }> {
  const res = await engineFetch("/scenario", { method: "POST", body: JSON.stringify(body) });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error((err as { error?: string }).error || `engine scenario failed: ${res.status}`);
  }
  return res.json();
}

export async function runReport(body: unknown): Promise<{ report: unknown; html: string; mode: string; mode_reasons: string[] }> {
  const res = await engineFetch("/report", { method: "POST", body: JSON.stringify(body) });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error((err as { error?: string }).error || `engine report failed: ${res.status}`);
  }
  return res.json();
}
