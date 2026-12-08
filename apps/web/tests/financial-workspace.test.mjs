import assert from "node:assert/strict";
import http from "node:http";
import { test } from "node:test";
import {
  FW_MAX_COMPARE,
  FW_NOT_AVAILABLE,
  requireFwMarket,
  fwKey,
  parseFwKey,
  normalizeSelection,
  offerForMarket,
  offerPriceCents,
  isEligible,
  weightedTariff,
  isTariffOverride,
  buildScenarioPayload,
  buildFinancePayload,
  deriveDisplayCosts,
  renderFwComparisonTable,
  renderFwDisclosures,
  renderWorkspacePage,
} from "../financial-workspace.mjs";
import { proxyEngine } from "../ledger-preview.mjs";

const atOffer = { market: "AT", list_price_minor: 3500000, purchase_price_excl_vat_eur: 29166.67 };
const deOffer = { country: "DE", list_price_minor: 3600000, purchase_price_excl_vat_eur: 30252.1 };
const vehicle = { variant_id: "kia.ev3.standard-range-air", accepted: true, offers: [atOffer, deOffer], make: "Kia", model: "EV3", variant_name: "Air", powertrain: "bev" };

const baseState = {
  market: "AT", annualKm: 15000, years: 5,
  financeType: "cash", acquisitionBasis: "gross",
  downPaymentEur: 0, aprPct: 5, termMonths: 60, residualPct: 40, feesEur: 0,
  leaseMonthlyEur: 400, leaseKmAllowanceAnnual: 15000, leaseExcessEurPerKm: 0.1,
  electricityTariff: null, phevShare: null,
  charging: { mode: "baseline", shares: { home: 80, workplace: 10, public: 10 }, rates: { home: 0.35, workplace: 0.35, public: 0.35 } },
};

test("market identity is explicit and fail-closed", () => {
  assert.equal(requireFwMarket("at"), "AT");
  assert.equal(requireFwMarket(" DE "), "DE");
  assert.throws(() => requireFwMarket("CH"), /unsupported market identity/);
  assert.throws(() => requireFwMarket(""), /unsupported market identity/);
  assert.equal(fwKey("kia.ev3", "AT"), "kia.ev3::AT");
  assert.deepEqual(parseFwKey("kia.ev3::DE"), { variantId: "kia.ev3", market: "DE" });
  assert.equal(parseFwKey("kia.ev3"), null);
  assert.equal(parseFwKey("kia.ev3::CH"), null);
});

test("selection caps at six, dedupes and drops ambiguous tokens", () => {
  const tokens = Array.from({ length: 9 }, (_, i) => `v${i}::AT`);
  tokens.push("v0::AT", "bare-id", "v8::CH");
  const normalized = normalizeSelection(tokens);
  assert.equal(normalized.length, FW_MAX_COMPARE);
  assert.equal(new Set(normalized).size, FW_MAX_COMPARE);
  assert.ok(normalized.every(k => k.endsWith("::AT")));
});

test("offers resolve only by explicit market tag", () => {
  assert.equal(offerForMarket(vehicle.offers, "AT"), atOffer);
  assert.equal(offerForMarket(vehicle.offers, "DE"), deOffer);
  assert.equal(offerForMarket([atOffer], "DE"), null);
  assert.equal(offerForMarket([], "AT"), null);
  assert.equal(isEligible(vehicle, "AT"), true);
  assert.equal(isEligible(vehicle, "DE"), true);
  assert.equal(isEligible({ ...vehicle, accepted: false }, "AT"), false);
  assert.equal(isEligible({ ...vehicle, offers: [atOffer] }, "DE"), false);
});

test("offer prices stay null when unavailable — never coerced to zero", () => {
  assert.equal(offerPriceCents(atOffer, "gross"), 3500000);
  assert.equal(offerPriceCents(atOffer, "net"), 2916667);
  assert.equal(offerPriceCents({ market: "AT" }, "gross"), null);
  assert.equal(offerPriceCents({ market: "AT", list_price_minor: 0 }, "gross"), null);
  assert.equal(offerPriceCents({ market: "AT", list_price_minor: 12.5 }, "gross"), null);
  assert.equal(offerPriceCents({ market: "AT", purchase_price_excl_vat_eur: -3 }, "net"), null);
  assert.equal(offerPriceCents(null, "gross"), null);
});

test("weighted charging tariff math and fail-closed validation", () => {
  assert.deepEqual(weightedTariff({ mode: "baseline" }), { tariff: null, error: null });
  const mixed = weightedTariff({ mode: "custom", shares: { home: 70, workplace: 20, public: 10 }, rates: { home: 0.30, workplace: 0.40, public: 0.55 } });
  assert.equal(mixed.error, null);
  assert.equal(mixed.tariff, 0.345);
  const badSum = weightedTariff({ mode: "custom", shares: { home: 70, workplace: 20, public: 5 }, rates: { home: 0.3, workplace: 0.4, public: 0.5 } });
  assert.equal(badSum.tariff, null);
  assert.match(badSum.error, /sum to 100/);
  const badRate = weightedTariff({ mode: "custom", shares: { home: 80, workplace: 10, public: 10 }, rates: { home: 0.35, workplace: 0, public: 0.5 } });
  assert.match(badRate.error, /Workplace/);
  const missing = weightedTariff({ mode: "custom", shares: { home: 80, workplace: 10, public: 10 }, rates: { home: 0.35, workplace: null, public: 0.5 } });
  assert.match(missing.error, /Workplace/);
});

test("tariff override flag compares against the statutory baseline", () => {
  assert.equal(isTariffOverride(null, 0.35), false);
  assert.equal(isTariffOverride(0.35, 0.35), false);
  assert.equal(isTariffOverride(0.345, 0.35), true);
  assert.equal(isTariffOverride(0.35, null), true);
});

test("scenario payload carries market, mileage, horizon and optional overrides only", () => {
  const payload = buildScenarioPayload(baseState, "kia.ev3");
  assert.deepEqual(payload, { variant_id: "kia.ev3", country: "AT", annual_km: 15000, years: 5 });
  const withOverrides = buildScenarioPayload({ ...baseState, electricityTariff: 0.345, phevShare: 0.6 }, "kia.ev3");
  assert.equal(withOverrides.electricity_tariff, 0.345);
  assert.equal(withOverrides.phev_electric_share, 0.6);
});

test("cash finance payload derives residual and fees in cents", () => {
  const { payload, error } = buildFinancePayload(baseState, vehicle);
  assert.equal(error, undefined);
  assert.equal(payload.type, "cash");
  assert.equal(payload.country, "AT");
  assert.equal(payload.horizon_months, 60);
  assert.equal(payload.acquisition_basis, "gross");
  assert.equal(payload.resale_cents, 1400000);
  assert.equal(payload.fees_cents, 0);
  assert.equal(payload.cash_price_cents, undefined);
});

test("loan finance payload converts APR to basis points and validates inputs", () => {
  const { payload } = buildFinancePayload({ ...baseState, financeType: "loan", downPaymentEur: 5000, aprPct: 4.9, termMonths: 48, feesEur: 150 }, vehicle);
  assert.equal(payload.down_payment_cents, 500000);
  assert.equal(payload.nominal_rate_bp, 490);
  assert.equal(payload.term_months, 48);
  assert.equal(payload.upfront_fees_cents, 15000);
  assert.equal(payload.resale_cents, 1400000);
  const tooMuchDown = buildFinancePayload({ ...baseState, financeType: "loan", downPaymentEur: 40000 }, vehicle);
  assert.match(tooMuchDown.error, /below the acquisition price/);
  const noApr = buildFinancePayload({ ...baseState, financeType: "loan", aprPct: null }, vehicle);
  assert.match(noApr.error, /APR/);
});

test("lease finance payload binds term to horizon and requires an explicit rental", () => {
  const { payload } = buildFinancePayload({ ...baseState, financeType: "lease", years: 4, leaseMonthlyEur: 450, leaseKmAllowanceAnnual: 12000, leaseExcessEurPerKm: 0.15, downPaymentEur: 1000 }, vehicle);
  assert.equal(payload.term_months, 48);
  assert.equal(payload.horizon_months, 48);
  assert.equal(payload.monthly_rental_cents, 45000);
  assert.equal(payload.km_allowance, 48000);
  assert.equal(payload.km_driven, 60000);
  assert.equal(payload.excess_km_charge_per_km_cents, 15);
  assert.equal(payload.down_payment_cents, 100000);
  assert.equal(payload.resale_cents, undefined);
  const noRental = buildFinancePayload({ ...baseState, financeType: "lease", leaseMonthlyEur: null }, vehicle);
  assert.match(noRental.error, /Monthly lease rental is Not available/);
});

test("finance payload fails closed without a market offer or price", () => {
  const noDe = buildFinancePayload({ ...baseState, market: "DE" }, { ...vehicle, offers: [atOffer] });
  assert.match(noDe.error, /No DE offer/);
  const noGross = buildFinancePayload(baseState, { ...vehicle, offers: [{ market: "AT", purchase_price_excl_vat_eur: 29000 }] });
  assert.match(noGross.error, /Gross .* Not available/);
  const netOk = buildFinancePayload({ ...baseState, acquisitionBasis: "net" }, { ...vehicle, offers: [{ market: "AT", purchase_price_excl_vat_eur: 29000 }] });
  assert.equal(netOk.payload.acquisition_basis, "net");
});

test("display costs are unit conversions of engine results; nulls stay null", () => {
  const tco = { total_5y_eur: 13053.45 };
  const finance = {
    acquisition: "cash",
    totals: { economic_cost_cents: 3405345, cash_flow_cents: 3405345 },
    components: { depreciation: 2100000, operating: 1305345 },
    effective_rate_bp: null,
  };
  const costs = deriveDisplayCosts(tco, finance, 15000, 5);
  assert.equal(costs.operatingTotalEur, 13053.45);
  assert.equal(costs.completeTotalEur, 34053.45);
  assert.equal(costs.depreciationEur, 21000);
  assert.equal(costs.financingEur, 0);
  assert.equal(costs.monthlyEur, 567.56);
  assert.equal(costs.annualEur, 6810.69);
  assert.equal(costs.eurPerKm, 0.45);
  assert.equal(costs.operatingMonthlyEur, 217.56);
  assert.equal(costs.horizonKm, 75000);
  const operatingOnly = deriveDisplayCosts(tco, null, 15000, 5);
  assert.equal(operatingOnly.completeTotalEur, null);
  assert.equal(operatingOnly.monthlyEur, null);
  assert.equal(operatingOnly.annualEur, null);
  assert.equal(operatingOnly.eurPerKm, null);
  assert.equal(operatingOnly.operatingTotalEur, 13053.45);
  const lease = deriveDisplayCosts(tco, { acquisition: "operating_lease", totals: { economic_cost_cents: 2500000 }, components: { rentals: 1200000, operating: 1305345 } }, 15000, 5);
  assert.equal(lease.depreciationEur, null);
  assert.equal(lease.financingEur, 11946.55);
});

test("comparison table renders explicit markets, best marker and Not available cells", () => {
  const state = { ...baseState, packLabel: "AT@1.2.0-draft", packStatus: "draft" };
  const ok = { id: "a", label: "Kia EV3 Air", market: "AT", powertrain: "bev", priceCents: 3500000, basis: "gross", costs: deriveDisplayCosts({ total_5y_eur: 13000 }, { acquisition: "cash", totals: { economic_cost_cents: 3000000 }, components: { depreciation: 1700000 } }, 15000, 5), error: null };
  const cheaper = { ...ok, id: "b", label: "Renault 5", costs: deriveDisplayCosts({ total_5y_eur: 12000 }, { acquisition: "cash", totals: { economic_cost_cents: 2800000 }, components: { depreciation: 1600000 } }, 15000, 5) };
  const broken = { id: "c", label: "No DE offer", market: "DE", powertrain: "bev", priceCents: null, basis: "gross", costs: null, error: "No DE offer exists for this configuration" };
  const html = renderFwComparisonTable([ok, cheaper, broken], state, 0.35);
  assert.match(html, /Kia EV3 Air/);
  assert.match(html, /fw-market-badge">AT</);
  assert.match(html, /fw-market-badge">DE</);
  assert.match(html, /Best/);
  assert.match(html, /Not available/);
  assert.match(html, /No DE offer exists/);
  assert.match(renderFwComparisonTable([], state, null), /up to 6/);
});

test("disclosures are visible, flag USER_ASSUMPTION and never hide disclaimers", () => {
  const state = { ...baseState, electricityTariff: 0.345, baselineTariff: 0.35, charging: { mode: "custom", shares: { home: 70, workplace: 20, public: 10 }, rates: { home: 0.3, workplace: 0.4, public: 0.55 } }, packLabel: "AT@1.2.0-draft", packStatus: "draft", engineVersion: "0.5.0", engineCommit: "abcdef1234567890" };
  const html = renderFwDisclosures(state, [{ label: "X", market: "DE", error: "No DE offer" }]);
  assert.match(html, /USER_ASSUMPTION/);
  assert.match(html, /0\.3450/);
  assert.match(html, /SYNTHETIC/);
  assert.match(html, /NOT A BINDING QUOTATION/);
  assert.match(html, /Operating \+ statutory tax only/);
  assert.match(html, /Complete ownership cost/);
  assert.match(html, /draft/);
  assert.match(html, /No DE offer/);
  assert.ok(!html.includes("<details"));
});

test("workspace page exposes all required controls and A4 print layout", () => {
  const html = renderWorkspacePage();
  for (const id of ["fw-market", "fw-km", "fw-years", "fw-charge-mode", "fw-share-home", "fw-share-workplace", "fw-share-public", "fw-rate-home", "fw-rate-workplace", "fw-rate-public", "fw-finance-type", "fw-basis", "fw-down", "fw-apr", "fw-term", "fw-residual", "fw-fees", "fw-lease-rental", "fw-lease-allowance", "fw-lease-excess", "fw-calc", "fw-print", "fw-results", "fw-output"]) {
    assert.ok(html.includes(`id="${id}"`), `missing control ${id}`);
  }
  assert.match(html, /Austria \(AT\)/);
  assert.match(html, /Germany \(DE\)/);
  assert.match(html, /value="cash"/);
  assert.match(html, /value="loan"/);
  assert.match(html, /value="lease"/);
  assert.match(html, /@page\{size:A4/);
  assert.match(html, /@media print/);
  assert.match(html, /from "\/financial-workspace\.mjs"/);
  for (let y = 1; y <= 10; y += 1) assert.ok(html.includes(`value="${y}"`), `missing year ${y}`);
  assert.ok(!html.includes('value="11"'));
});

test("inline client module script is syntactically valid", async () => {
  const vm = await import("node:vm");
  const html = renderWorkspacePage();
  const match = html.match(/<script type="module">([\s\S]*?)<\/script>/);
  assert.ok(match, "inline module script present");
  const withoutImport = match[1].replace(/^import .*$/m, "");
  assert.doesNotThrow(() => new vm.Script(withoutImport), "client script must parse");
  assert.ok(!match[1].includes("`"), "no backticks in embedded client script");
  assert.ok(!match[1].includes("${"), "no template interpolation in embedded client script");
});

test("engine proxy forwards GET and POST and fails closed when unreachable", async () => {
  const seen = [];
  const stub = http.createServer((req, res) => {
    let body = "";
    req.on("data", chunk => { body += chunk; });
    req.on("end", () => {
      seen.push({ method: req.method, url: req.url, body, contentLength: req.headers["content-length"] });
      res.writeHead(200, { "Content-Type": "application/json" });
      res.end(JSON.stringify({ ok: true, path: req.url }));
    });
  });
  await new Promise(resolve => stub.listen(0, "127.0.0.1", resolve));
  const stubBase = `http://127.0.0.1:${stub.address().port}`;
  const front = http.createServer((req, res) => {
    const url = new URL(req.url ?? "/", "http://127.0.0.1");
    if (url.pathname.startsWith("/engine/")) proxyEngine(req, res, url, stubBase);
    else { res.writeHead(404); res.end(); }
  });
  await new Promise(resolve => front.listen(0, "127.0.0.1", resolve));
  const frontBase = `http://127.0.0.1:${front.address().port}`;
  try {
    const getRes = await fetch(`${frontBase}/engine/defaults?country=DE`);
    assert.equal(getRes.status, 200);
    assert.deepEqual(await getRes.json(), { ok: true, path: "/defaults?country=DE" });
    const postRes = await fetch(`${frontBase}/engine/scenario`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ variant_id: "x" }) });
    assert.equal(postRes.status, 200);
    assert.equal(seen[1].method, "POST");
    assert.equal(seen[1].body, '{"variant_id":"x"}');
    assert.equal(seen[1].contentLength, String(Buffer.byteLength('{"variant_id":"x"}')));
  } finally {
    front.closeAllConnections();
    stub.closeAllConnections();
    await new Promise(resolve => front.close(resolve));
    await new Promise(resolve => stub.close(resolve));
  }
  const dead = http.createServer((req, res) => proxyEngine(req, res, new URL(req.url ?? "/", "http://127.0.0.1"), "http://127.0.0.1:1"));
  await new Promise(resolve => dead.listen(0, "127.0.0.1", resolve));
  try {
    const res = await fetch(`http://127.0.0.1:${dead.address().port}/engine/health`);
    assert.equal(res.status, 502);
    const data = await res.json();
    assert.match(data.error, /engine unreachable/);
  } finally {
    dead.closeAllConnections();
    await new Promise(resolve => dead.close(resolve));
  }
});
