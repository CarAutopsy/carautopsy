import { spawn } from "node:child_process";
import { readFile } from "node:fs/promises";
import path from "node:path";

// Repository root: apps/web is the working directory for dev/start.
export const REPO_ROOT = path.resolve(process.cwd(), "..", "..");
export const INVENTORY_PATH = path.join(REPO_ROOT, "data", "inventory", "consolidated_vehicle_inventory.json");
export const HOLDS_PATH = path.join(REPO_ROOT, "data", "inventory", "research_europe_ii", "tco_holds.json");
export const DEMO_RESULTS_PATH = path.join(REPO_ROOT, "docs", "first-ten", "demo-vehicle-results.json");
export const SELECTION_SCRIPT = path.join(REPO_ROOT, "scripts", "offer_selection.py");
export const CALCULATE_SCRIPT = path.join(REPO_ROOT, "scripts", "first_ten_demo.py");
// Fixed executable, never taken from the request.
const PYTHON = process.env.FIRST_TEN_PYTHON || "python";
const SUBPROCESS_TIMEOUT_MS = 180_000;

export type InventoryConfig = {
  config_id: string;
  make: string;
  model: string;
  variant: string;
  trim?: string | null;
  model_year?: number | null;
  drivetrain?: string | null;
  powertrain?: string | null;
  identity_status?: string;
  specs?: Record<string, number | null>;
  market_observations?: Array<Record<string, unknown>>;
  quarantine_notices?: Array<Record<string, unknown>>;
  offer_attribution_review?: Array<Record<string, unknown>>;
};

export type Selection = {
  status: string;
  selected: { index: number; price_value: number; price_basis?: string; source_id?: string; source_url?: string; price_date?: string | null; source_document_date?: string | null; price_effective_date?: string | null; source_market?: string | null } | null;
  source_document_date: string | null;
  price_effective_date: string | null;
  quarantined: boolean;
  candidates: Array<{ index: number; price_value?: number; disposition: string; reason: string | null }>;
};

// Run one fixed script with a JSON stdin payload. No shell, no interpolated
// command line, fixed executable and script path.
export function runPythonJson(script: string, payload: unknown, args: string[] = []): Promise<{ ok: boolean; data?: unknown; error?: string; detail?: string }> {
  return new Promise((resolve) => {
    // args are fixed literals chosen by the server code, never request data.
    const child = spawn(PYTHON, [script, ...args], { cwd: REPO_ROOT, shell: false, windowsHide: true });
    let stdout = "";
    let stderr = "";
    const timer = setTimeout(() => child.kill(), SUBPROCESS_TIMEOUT_MS);
    child.stdout.on("data", (chunk) => { stdout += String(chunk); if (stdout.length > 64 * 1024 * 1024) child.kill(); });
    child.stderr.on("data", (chunk) => { stderr += String(chunk); });
    child.on("error", (error) => { clearTimeout(timer); resolve({ ok: false, error: "SUBPROCESS_FAILED", detail: String(error) }); });
    child.on("close", (code) => {
      clearTimeout(timer);
      if (code !== 0) { resolve({ ok: false, error: `SUBPROCESS_EXIT_${code}`, detail: stderr.slice(0, 2000) }); return; }
      try { resolve({ ok: true, data: JSON.parse(stdout) }); }
      catch { resolve({ ok: false, error: "SUBPROCESS_INVALID_JSON", detail: stderr.slice(0, 2000) }); }
    });
    child.stdin.on("error", () => {});
    child.stdin.write(JSON.stringify(payload));
    child.stdin.end();
  });
}

let selectionCache: { mtimeMs: number; register: Record<string, Selection> } | null = null;

export async function loadSelections(): Promise<{ policy_version: string; reference_date: string; selections: Record<string, Selection> }> {
  const inventoryStat = await import("node:fs/promises").then((fs) => fs.stat(INVENTORY_PATH));
  if (selectionCache && selectionCache.mtimeMs === inventoryStat.mtimeMs) {
    return { policy_version: "offer-selection-v1", reference_date: "2026-12-18", selections: selectionCache.register };
  }
  const out = await runPythonJson(SELECTION_SCRIPT, null, ["--all"]);
  if (!out.ok) throw new Error(`${out.error}: ${out.detail ?? ""}`);
  const doc = out.data as { policy_version: string; reference_date: string; selections: Record<string, Selection> };
  selectionCache = { mtimeMs: inventoryStat.mtimeMs, register: doc.selections };
  return doc;
}

export async function loadInventory(): Promise<{ configurations: InventoryConfig[] }> {
  return JSON.parse(await readFile(INVENTORY_PATH, "utf8"));
}

export async function loadHolds(): Promise<Record<string, string>> {
  return JSON.parse(await readFile(HOLDS_PATH, "utf8"));
}

export async function loadDemoIds(): Promise<string[]> {
  const doc = JSON.parse(await readFile(DEMO_RESULTS_PATH, "utf8"));
  return (doc.vehicles ?? []).map((v: { canonical_id: string }) => v.canonical_id);
}
