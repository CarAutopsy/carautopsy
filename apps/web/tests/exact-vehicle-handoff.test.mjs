// Exact vehicle handoff regression, recovered from PR #340 (7ced2a8) and
// integrated with the surviving ledger, financial-workspace contract and
// authoritative engine. Uses real catalogue/ledger data only — no fixtures
// with fabricated financial outputs or identities.
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import test from "node:test";
import { loadInventory, ROOT } from "../ledger-data.mjs";
import { buildSelectorIndex } from "../vehicle-selector.mjs";
import {
  fwKey, parseFwKey, isEligible, offerForMarket,
  buildScenarioPayload, buildFinancePayload,
} from "../financial-workspace.mjs";

const exactEngineItem = () => {
  const code = [
    "import sys, json",
    "sys.path.insert(0, 'apps/api')",
    "import engine_service as e",
    "items = e._search_variants('', 'Tesla', 'Model Y', '', '', '')",
    "item = next(x for x in items if x.get('accepted') and any(o.get('country') == 'AT' for o in (x.get('offers') or [])))",
    "print(json.dumps(item, ensure_ascii=False))",
  ].join("\n");
  return JSON.parse(execFileSync("python3", ["-c", code], { cwd: ROOT, encoding: "utf8" }));
};

test("exact variant + market key round-trips without substitution", () => {
  const id = "tesla.model-y.hinterradantrieb.rwd";
  const key = fwKey(id, "AT");
  assert.equal(key, `${id}::AT`);
  assert.deepEqual(parseFwKey(key), { variantId: id, market: "AT" });
  assert.equal(parseFwKey("tesla.model-y::ZZ"), null);
  assert.equal(parseFwKey(`${id}`), null);
});

test("ledger selector preserves exact make, model, year and variant", async () => {
  const data = await loadInventory(ROOT, { allowOwnerInternal: false });
  const index = buildSelectorIndex(data.rows);
  const record = index.find(r => r.id === "tesla.model-y.juniper.long-range-awd.my2025.bev");
  assert.ok(record, "exact recorded configuration must remain discoverable");
  assert.equal(record.make, "Tesla");
  assert.equal(record.model, "Model Y");
  assert.equal(record.year, 2025);
  assert.equal(record.generation, "Juniper");
  assert.equal(record.id, "tesla.model-y.juniper.long-range-awd.my2025.bev");
});

test("catalogue-backed handoff keeps the exact variant and market in engine payloads", () => {
  const item = exactEngineItem();
  assert.equal(item.variant_id, "tesla.model-y.hinterradantrieb.rwd");
  assert.equal(isEligible(item, "AT"), true);
  const offer = offerForMarket(item.offers, "AT");
  assert.equal(offer.country, "AT");
  const state = {
    market: "AT", annualKm: 15000, years: 5, electricityTariff: 0.30,
    financeType: "cash", acquisitionBasis: "gross", residualPct: 40, feesEur: 0,
  };
  const scenario = buildScenarioPayload(state, item.variant_id);
  assert.equal(scenario.variant_id, item.variant_id);
  assert.equal(scenario.country, "AT");
  const finance = buildFinancePayload(state, item);
  assert.equal(finance.error, undefined);
  assert.equal(finance.payload.variant_id, item.variant_id);
  assert.equal(finance.payload.country, "AT");
  assert.equal(finance.payload.residual_pct, 40);
  assert.equal(finance.payload.resale_cents, undefined);
});

test("a missing market offer is a blocked configuration, never a foreign-market substitution", () => {
  const item = exactEngineItem();
  assert.equal(offerForMarket(item.offers, "DE"), null);
  assert.equal(isEligible(item, "DE"), false);
  const state = {
    market: "DE", annualKm: 15000, years: 5, electricityTariff: 0.30,
    financeType: "cash", acquisitionBasis: "gross", residualPct: 40, feesEur: 0,
  };
  const finance = buildFinancePayload(state, item);
  assert.match(finance.error, /No DE offer exists for this configuration/);
  assert.equal(finance.payload, undefined);
});
