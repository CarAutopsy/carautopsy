// Financial workspace (Mission 3): browser-safe pure helpers + page renderer.
// No Node-only imports: this module is also served verbatim to the browser.
//
// Authority rule: every statutory/financial number shown here is produced by
// the Python engine (apps/api/engine_service.py -> scripts/tco_engine.py and
// engine/finance). This module only validates user input, builds engine
// payloads, converts engine results into display units and renders HTML.
// Unavailable values stay null and render as "Not available" — never zero.

import { THEME_CSS, THEMES, THEME_LABELS } from "./themes.mjs";
import { renderAppHeader, APP_SHELL_CSS, APP_SHELL_SCRIPT } from "./app-shell.mjs";
import { resolveLocale } from "./i18n.mjs";
export { THEME_STORAGE_KEY, resolveTheme } from "./themes.mjs";
export { buildSelectorIndex, getMakeOptions, getModelOptions, getYearOptions, getTypeOptions, getEngineOptions, YEAR_UNSPECIFIED, TYPE_ALL } from "./vehicle-selector.mjs";
export const FW_MAX_COMPARE = 6;
export const FW_MARKETS = Object.freeze(["AT", "DE"]);
export const FW_MARKET_LABELS = Object.freeze({ AT: "Austria (AT)", DE: "Germany (DE)" });
export const FW_MIN_YEARS = 1;
export const FW_MAX_YEARS = 10;
export const FW_MIN_ANNUAL_KM = 1000;
export const FW_MAX_ANNUAL_KM = 100000;
export const FW_CHARGING_LOCATIONS = Object.freeze(["home", "workplace", "public"]);
export const FW_CHARGING_LABELS = Object.freeze({ home: "Home", workplace: "Workplace", public: "Public" });
export const FW_OPERATING_SCOPE = "Operating + statutory tax only: energy, motor tax / NoVA, maintenance, insurance, tyres, inspection. Excludes purchase price, depreciation and financing.";
export const FW_COMPLETE_SCOPE = "Complete ownership cost: depreciation + financing (interest, fees, lease charges) + operating + statutory tax, over the selected horizon.";
export const FW_FINANCE_LABELS = Object.freeze(["SYNTHETIC", "ILLUSTRATIVE — NOT A BINDING QUOTATION"]);
export const FW_NOT_AVAILABLE = "Not available";

export const escapeHtml = input => String(input ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const round2 = value => {
  const rounded = Math.round(value * 100) / 100;
  return rounded === 0 ? 0 : rounded;
};
const money = value => value == null || !Number.isFinite(value)
  ? FW_NOT_AVAILABLE
  : `€${Number(value).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

export function requireFwMarket(market) {
  const norm = typeof market === "string" ? market.trim().toUpperCase() : "";
  if (!FW_MARKETS.includes(norm)) {
    throw new Error(`Missing or unsupported market identity: ${JSON.stringify(market)} (expected one of ${FW_MARKETS.join(", ")})`);
  }
  return norm;
}

export function fwKey(variantId, market) {
  const id = typeof variantId === "string" ? variantId.trim() : "";
  if (!id) throw new Error("Missing variant_id for financial workspace selection");
  return `${id}::${requireFwMarket(market)}`;
}

export function parseFwKey(token) {
  if (typeof token !== "string" || !token.includes("::")) return null;
  const [idPart, marketPart] = token.split("::", 2);
  const id = idPart.trim();
  if (!id) return null;
  try {
    return { variantId: id, market: requireFwMarket(marketPart) };
  } catch {
    return null;
  }
}

// Selection is capped at six explicit variant+market configurations; bare or
// ambiguous tokens are dropped, never guessed into a market.
export function normalizeSelection(tokens) {
  const out = [];
  for (const token of Array.isArray(tokens) ? tokens : []) {
    const parsed = parseFwKey(token);
    if (!parsed) continue;
    const key = fwKey(parsed.variantId, parsed.market);
    if (!out.includes(key)) out.push(key);
    if (out.length >= FW_MAX_COMPARE) break;
  }
  return out;
}

export function offerForMarket(offers, market) {
  const code = requireFwMarket(market);
  const list = Array.isArray(offers) ? offers : [];
  for (const offer of list) {
    if (offer && typeof offer === "object"
      && String(offer.country ?? offer.market ?? "").trim().toUpperCase() === code) {
      return offer;
    }
  }
  return null;
}

// Eligibility is explicit: the engine must accept the configuration AND an
// offer tagged with the selected market must exist. A foreign-market offer is
// never silently reused (the engine's finance endpoint fails closed on it).
export function isEligible(item, market) {
  return Boolean(item && item.accepted === true && item.quarantined !== true && item.restricted !== true && offerForMarket(item.offers, market) !== null);
}

export function offerPriceCents(offer, basis) {
  if (!offer || typeof offer !== "object") return null;
  if (basis === "net") {
    const net = offer.purchase_price_excl_vat_eur;
    if (typeof net !== "number" || !Number.isFinite(net) || net <= 0) return null;
    return Math.round(net * 100);
  }
  const gross = offer.list_price_minor;
  if (typeof gross !== "number" || !Number.isFinite(gross) || gross <= 0 || !Number.isInteger(gross)) return null;
  return gross;
}

const finiteOrNull = value => {
  const num = typeof value === "string" && value.trim() !== "" ? Number(value.trim()) : value;
  return typeof num === "number" && Number.isFinite(num) ? num : null;
};

// Weighted home/workplace/public charging tariff. Shares must sum to 100 and
// every rate must be a finite positive number; anything else fails closed
// with an explicit error instead of a silently coerced rate.
export function weightedTariff(charging) {
  if (!charging || charging.mode !== "custom") return { tariff: null, error: null };
  const shares = charging.shares ?? {};
  const rates = charging.rates ?? {};
  let shareSum = 0;
  let tariff = 0;
  for (const loc of FW_CHARGING_LOCATIONS) {
    const share = finiteOrNull(shares[loc]);
    const rate = finiteOrNull(rates[loc]);
    if (share === null || share < 0 || share > 100) {
      return { tariff: null, error: `Charging share for ${FW_CHARGING_LABELS[loc]} must be between 0 and 100 percent.` };
    }
    if (rate === null || rate <= 0) {
      return { tariff: null, error: `Charging rate for ${FW_CHARGING_LABELS[loc]} must be a positive EUR/kWh value.` };
    }
    shareSum += share;
    tariff += share / 100 * rate;
  }
  if (Math.abs(shareSum - 100) > 0.01) {
    return { tariff: null, error: `Charging shares must sum to 100 percent (currently ${round2(shareSum)}).` };
  }
  return { tariff: Math.round(tariff * 1e6) / 1e6, error: null };
}

export function isTariffOverride(tariff, baseline) {
  if (tariff === null || tariff === undefined) return false;
  if (baseline === null || baseline === undefined || !Number.isFinite(baseline)) return true;
  return Math.abs(tariff - baseline) > 1e-9;
}

export function buildScenarioPayload(state, variantId) {
  const market = requireFwMarket(state.market);
  const payload = {
    variant_id: variantId,
    country: market,
    annual_km: state.annualKm,
    years: state.years,
  };
  if (state.electricityTariff != null) payload.electricity_tariff = state.electricityTariff;
  if (state.phevShare != null) payload.phev_electric_share = state.phevShare;
  addRegistrationContext(payload, state);
  return payload;
}

// The customer's stated dates are passed through; the engine validates them.
function addRegistrationContext(payload, state) {
  if (!state.registrationDate) return;
  payload.registration_context = {
    first_registration_date: state.registrationDate,
    ownership_start: state.ownershipStart || state.registrationDate,
    basis: "customer_assumption",
  };
}

const eurToCents = value => Math.round(value * 100);

// Builds the authoritative /finance payload. Acquisition price is derived
// from the market offer (the engine re-derives and validates it server-side);
// residual value is an explicit user percentage of that price. Missing or
// invalid inputs return an explicit error — nothing is coerced to zero.
export function buildFinancePayload(state, item) {
  const market = requireFwMarket(state.market);
  const years = state.years;
  const horizon = years * 12;
  const kind = state.financeType;
  if (!["cash", "loan", "lease"].includes(kind)) return { error: `Unknown financing mode: ${JSON.stringify(kind)}` };
  const offer = offerForMarket(item?.offers, market);
  if (!offer) return { error: `No ${market} offer exists for this configuration — acquisition price is ${FW_NOT_AVAILABLE}.` };
  const basis = state.acquisitionBasis === "net" ? "net" : "gross";
  const priceCents = offerPriceCents(offer, basis);
  if (priceCents === null) {
    return { error: `${basis === "net" ? "Net (VAT-exclusive)" : "Gross (VAT-inclusive)"} acquisition price is ${FW_NOT_AVAILABLE} for this configuration; choose the other basis or another vehicle.` };
  }
  const residualPct = finiteOrNull(state.residualPct);
  const feesEur = finiteOrNull(state.feesEur) ?? 0;
  if (feesEur < 0) return { error: "Fees must not be negative." };
  const payload = {
    type: kind,
    variant_id: item.variant_id,
    country: market,
    annual_km: state.annualKm,
    years,
    horizon_months: horizon,
    acquisition_basis: basis,
  };
  if (state.electricityTariff != null) payload.electricity_tariff = state.electricityTariff;
  if (state.phevShare != null) payload.phev_electric_share = state.phevShare;
  addRegistrationContext(payload, state);
  if (kind === "cash" || kind === "loan") {
    if (residualPct === null || residualPct < 0 || residualPct > 100) {
      return { error: "Residual value must be an explicit percentage between 0 and 100 of the acquisition price." };
    }
    payload.resale_cents = Math.round(priceCents * residualPct / 100);
  }
  if (kind === "cash") {
    payload.fees_cents = eurToCents(feesEur);
    return { payload };
  }
  const downEur = finiteOrNull(state.downPaymentEur);
  if (downEur === null || downEur < 0) return { error: "Down payment must be an explicit EUR amount (0 or more)." };
  const downCents = eurToCents(downEur);
  if (kind === "loan") {
    if (downCents >= priceCents) return { error: "Down payment must be below the acquisition price (nothing would be financed)." };
    const aprPct = finiteOrNull(state.aprPct);
    if (aprPct === null || aprPct < 0) return { error: "Interest rate (APR) must be an explicit percentage (0 or more)." };
    const term = finiteOrNull(state.termMonths);
    if (term === null || !Number.isInteger(term) || term < 1) return { error: "Loan term must be a whole number of months (at least 1)." };
    payload.down_payment_cents = downCents;
    payload.nominal_rate_bp = Math.round(aprPct * 100);
    payload.term_months = term;
    payload.upfront_fees_cents = eurToCents(feesEur);
    return { payload };
  }
  // lease: the engine requires horizon == term, so the lease term is the
  // ownership horizon; excess mileage is priced against the same horizon.
  const rentalEur = finiteOrNull(state.leaseMonthlyEur);
  if (rentalEur === null || rentalEur < 0) return { error: `Monthly lease rental is ${FW_NOT_AVAILABLE}; enter an explicit EUR amount (leasing cannot be modelled without it).` };
  const allowanceAnnual = finiteOrNull(state.leaseKmAllowanceAnnual);
  if (allowanceAnnual === null || allowanceAnnual < 0 || !Number.isInteger(allowanceAnnual)) return { error: "Lease kilometre allowance must be a whole number of km per year (0 or more)." };
  const excessEur = finiteOrNull(state.leaseExcessEurPerKm);
  if (excessEur === null || excessEur < 0) return { error: "Excess-kilometre charge must be an explicit EUR/km amount (0 or more)." };
  payload.down_payment_cents = downCents;
  payload.monthly_rental_cents = eurToCents(rentalEur);
  payload.term_months = horizon;
  payload.nonrefundable_fees_cents = eurToCents(feesEur);
  payload.km_allowance = allowanceAnnual * years;
  payload.km_driven = state.annualKm * years;
  payload.excess_km_charge_per_km_cents = eurToCents(excessEur);
  return { payload };
}

// Unit conversions of authoritative engine results only. Null stays null.
export function deriveDisplayCosts(tco, finance, annualKm, years) {
  const months = years * 12;
  const horizonKm = annualKm * years;
  const operatingTotalEur = typeof tco?.total_5y_eur === "number" && Number.isFinite(tco.total_5y_eur) ? tco.total_5y_eur : null;
  const completeCents = finance?.totals?.economic_cost_cents;
  const completeTotalEur = typeof completeCents === "number" && Number.isFinite(completeCents) ? completeCents / 100 : null;
  const cashFlowCents = finance?.totals?.cash_flow_cents;
  const cashFlowTotalEur = typeof cashFlowCents === "number" && Number.isFinite(cashFlowCents) ? cashFlowCents / 100 : null;
  const comp = finance?.components ?? {};
  const compEur = key => typeof comp[key] === "number" && Number.isFinite(comp[key]) ? comp[key] / 100 : null;
  const depreciationEur = compEur("depreciation");
  const financingEur = completeTotalEur !== null && operatingTotalEur !== null
    ? round2(completeTotalEur - operatingTotalEur - (depreciationEur ?? 0))
    : null;
  return {
    operatingTotalEur,
    completeTotalEur,
    cashFlowTotalEur,
    depreciationEur,
    interestEur: compEur("interest"),
    feesEur: compEur("fees"),
    financingEur,
    opportunityCostEur: compEur("opportunity_cost"),
    monthlyEur: completeTotalEur === null ? null : round2(completeTotalEur / months),
    annualEur: completeTotalEur === null ? null : round2(completeTotalEur / years),
    eurPerKm: completeTotalEur === null || horizonKm <= 0 ? null : round2(completeTotalEur / horizonKm),
    operatingMonthlyEur: operatingTotalEur === null ? null : round2(operatingTotalEur / months),
    operatingEurPerKm: operatingTotalEur === null || horizonKm <= 0 ? null : round2(operatingTotalEur / horizonKm),
    horizonMonths: months,
    horizonKm,
    acquisition: finance?.acquisition ?? null,
    effectiveAprPct: typeof finance?.effective_rate_bp === "number" ? finance.effective_rate_bp / 100 : null,
  };
}

function provenanceBadge(column, state, baselineTariff) {
  const parts = [];
  const status = column.packStatus ?? state.packStatus ?? "unknown";
  const pack = column.packLabel ?? state.packLabel ?? "";
  if (isTariffOverride(state.electricityTariff, baselineTariff)) {
    parts.push(`charging tariff €${Number(state.electricityTariff).toFixed(4)}/kWh (weighted home/workplace/public)`);
  }
  if (parts.length) {
    return `<span class="badge-assumption" title="${escapeHtml(`USER_ASSUMPTION: ${parts.join("; ")}; statutory tax lines untouched`)}">USER_ASSUMPTION</span> <span class="badge-baseline">${escapeHtml(`${status}${pack ? ` (${pack})` : ""}`)}</span>`;
  }
  return `<span class="badge-baseline">${escapeHtml(`${status}${pack ? ` (${pack})` : ""}`)}</span>`;
}

// Side-by-side comparison: one column per configuration (max six), every
// column carries its explicit market identity. Metrics are rows.

export function renderOwnershipReport(column, state) {
  const c = column && column.costs ? column : { costs: null };
  const costs = c.costs || {};
  const money = v => (typeof v === "number" && Number.isFinite(v)) ? "EUR " + v.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : "Not available";
  const monthly = costs.monthlyEur;
  const annual = costs.annualEur;
  const total = costs.completeTotalEur;
  const perKm = costs.eurPerKm;
  const headline = `<div class="fw-grid">
    <div class="fw-panel"><h2>Monthly ownership cost</h2><p class="muted" style="font-size:24px;font-weight:700">${money(monthly)}</p></div>
    <div class="fw-panel"><h2>Annual ownership cost</h2><p class="muted" style="font-size:24px;font-weight:700">${money(annual)}</p></div>
    <div class="fw-panel"><h2>Total ownership cost</h2><p class="muted" style="font-size:24px;font-weight:700">${money(total)}</p></div>
    <div class="fw-panel"><h2>Cost per kilometre</h2><p class="muted" style="font-size:24px;font-weight:700">${money(perKm)}</p></div>
  </div>`;
  const energyTotal = (column.tco && typeof column.tco.energy_5y_eur === "number") ? column.tco.energy_5y_eur : null;
  const taxTotal = (column.tco && typeof column.tco.motor_tax_horizon_eur === "number") ? column.tco.motor_tax_horizon_eur : null;
  const component = key => typeof column.tco?.[key] === "number" && Number.isFinite(column.tco[key]) ? column.tco[key] : null;
  const componentRow = (label, amount) => `<tr><th scope="row">${escapeHtml(label)}</th><td class="num">${money(amount === null ? null : amount/(state.years*12))}</td><td class="num">${money(amount)}</td></tr>`;
  const breakdown = `<h2>Ownership cost breakdown</h2><table class="tco-table fw-table"><thead><tr><th>Cost component</th><th class="num">Monthly</th><th class="num">Total over period</th></tr></thead><tbody>
    <tr><th scope="row">Depreciation</th><td class="num">${money(costs.depreciationEur === null ? null : (costs.depreciationEur / (state.years * 12)))}</td><td class="num">${money(costs.depreciationEur)}</td></tr>
    <tr><th scope="row">Financing / lease charges</th><td class="num">${money(costs.financingEur === null ? null : (costs.financingEur / (state.years * 12)))}</td><td class="num">${money(costs.financingEur)}</td></tr>
    <tr><th scope="row">Energy / fuel</th><td class="num">${money(energyTotal === null ? null : (energyTotal / (state.years * 12)))}</td><td class="num">${money(energyTotal)}</td></tr>
    <tr><th scope="row">Motor tax</th><td class="num">${money(taxTotal === null ? null : (taxTotal / (state.years * 12)))}</td><td class="num">${money(taxTotal)}</td></tr>
    ${componentRow("NoVA", component("nova_eur"))}
    ${componentRow("Insurance", component("insurance_5y_eur"))}
    ${componentRow("Maintenance", component("maintenance_5y_eur"))}
    ${componentRow("Tyres", component("tyres_5y_eur"))}
    ${componentRow("Inspection", component("inspection_5y_eur"))}
    <tr><th scope="row">Total economic ownership cost</th><td class="num"><strong>${money(monthly)}</strong></td><td class="num"><strong>${money(total)}</strong></td></tr>
  </tbody></table>`;
  return headline + breakdown;
}

export function renderFwComparisonTable(columns, state, baselineTariff, single = false) {
  const cols = Array.isArray(columns) ? columns.slice(0, FW_MAX_COMPARE) : [];
  if (!cols.length) {
    return `<p class="muted">Select up to ${FW_MAX_COMPARE} eligible configurations below, then press <strong>Calculate</strong>. All costs are computed by the Python engine for the selected market, mileage and horizon.</p>`;
  }
  const withCosts = cols.filter(c => c.costs && c.costs.completeTotalEur !== null);
  const best = single ? null : (withCosts.length ? withCosts.reduce((a, b) => (b.costs.monthlyEur < a.costs.monthlyEur ? b : a)) : null);
  const head = cols.map(c => `<th>${escapeHtml(c.label)}<br><span class="fw-market-badge">${escapeHtml(requireFwMarket(c.market))}</span> <span class="muted">${escapeHtml(c.powertrain ?? "")}</span></th>`).join("");
  const cell = (c, fn) => {
    if (c.error && !c.costs) return `<td class="num na">${FW_NOT_AVAILABLE}</td>`;
    return `<td class="num">${fn(c)}</td>`;
  };
  const row = (label, fn) => `<tr><th scope="row">${escapeHtml(label)}</th>${cols.map(c => cell(c, fn)).join("")}</tr>`;
  const costs = c => c.costs ?? {};
  const bestMark = c => best && c === best ? ` <span class="best">Best</span>` : "";
  const rows = [
    row("Acquisition price (basis)", c => {
      const price = c.priceCents == null ? null : c.priceCents / 100;
      return price === null ? FW_NOT_AVAILABLE : `${money(price)} <span class="muted">(${escapeHtml(c.basis ?? "gross")})</span>`;
    }),
    row(`Operating + Tax total (${state.years}y)`, c => money(costs(c).operatingTotalEur)),
    row("Monthly Operating + Tax", c => money(costs(c).operatingMonthlyEur)),
    row("Operating + Tax €/km", c => costs(c).operatingEurPerKm == null ? FW_NOT_AVAILABLE : `${money(costs(c).operatingEurPerKm)}/km`),
    row("Depreciation", c => {
      const d = costs(c).depreciationEur;
      if (d != null) return money(d);
      return costs(c).acquisition === "operating_lease" ? "Not modelled (operating lease)" : FW_NOT_AVAILABLE;
    }),
    row("Financing / lease charges", c => money(costs(c).financingEur)),
    row("Complete ownership total", c => `<strong>${money(costs(c).completeTotalEur)}</strong>${bestMark(c)}`),
    row("Monthly (complete)", c => money(costs(c).monthlyEur)),
    row("Annual (complete)", c => money(costs(c).annualEur)),
    row("€/km (complete)", c => costs(c).eurPerKm == null ? FW_NOT_AVAILABLE : `${money(costs(c).eurPerKm)}/km`),
    row("Effective APR (loan)", c => costs(c).effectiveAprPct == null ? "—" : `${costs(c).effectiveAprPct.toFixed(2)}%`),
    row("Provenance", c => provenanceBadge(c, state, baselineTariff)),
    `<tr><th scope="row">Engine status</th>${cols.map(c => `<td class="num">${c.error ? `<span class="fw-error">${escapeHtml(c.error)}</span>` : "OK"}</td>`).join("")}</tr>`,
  ].join("");
  return `<div class="table-scroll"><table class="tco-table fw-table"><thead><tr><th scope="col">Metric</th>${head}</tr></thead><tbody>${rows}</tbody></table></div>`;
}

// Disclosures are always visible (screen and print) — never collapsed.
export function renderFwDisclosures(state, columns) {
  const cols = Array.isArray(columns) ? columns : [];
  const assumptions = [
    `Annual mileage: ${Number(state.annualKm).toLocaleString("en-US")} km/year (user scenario input)`,
    `Ownership duration: ${state.years} year${state.years === 1 ? "" : "s"} (user scenario input)`,
    `Market: ${FW_MARKET_LABELS[requireFwMarket(state.market)]}`,
  ];
  if (state.electricityTariff != null) {
    const charging = state.charging;
    const split = charging && charging.mode === "custom"
      ? FW_CHARGING_LOCATIONS.map(loc => `${FW_CHARGING_LABELS[loc]} ${charging.shares[loc]}% @ €${Number(charging.rates[loc]).toFixed(4)}/kWh`).join(", ")
      : "custom rate";
    assumptions.push(`USER_ASSUMPTION — electricity tariff €${Number(state.electricityTariff).toFixed(4)}/kWh (weighted: ${split}) overrides the scenario default${state.baselineTariff != null ? ` of €${Number(state.baselineTariff).toFixed(4)}/kWh` : ""}. Statutory tax lines are untouched.`);
  }
  if (state.phevShare != null) assumptions.push(`USER_ASSUMPTION — PHEV electric distance share: ${state.phevShare}`);
  const fin = state.financeType;
  assumptions.push(`Financing mode: ${fin} (SYNTHETIC scenario, acquisition basis: ${state.acquisitionBasis === "net" ? "net, VAT-exclusive (VAT-eligible buyer)" : "gross, VAT-inclusive"})`);
  if (fin === "cash" || fin === "loan") assumptions.push(`USER_ASSUMPTION — residual value at horizon: ${state.residualPct}% of acquisition price (explicit depreciation input)`);
  if (fin === "loan" || fin === "lease") assumptions.push(`USER_ASSUMPTION — down payment: ${money(state.downPaymentEur)}`);
  if (fin === "loan") assumptions.push(`USER_ASSUMPTION — nominal interest rate (APR): ${state.aprPct}%, term: ${state.termMonths} months`);
  if (fin === "lease") assumptions.push(`USER_ASSUMPTION — monthly rental: ${money(state.leaseMonthlyEur)}, allowance: ${Number(state.leaseKmAllowanceAnnual ?? 0).toLocaleString("en-US")} km/year, excess charge: ${money(state.leaseExcessEurPerKm)}/km`);
  assumptions.push(`Acquisition fees: ${money(state.feesEur ?? 0)}`);
  const unavailable = cols.filter(c => c.error).map(c => `${escapeHtml(c.label)} (${escapeHtml(c.market)}): ${escapeHtml(c.error)}`);
  const packLine = state.packLabel
    ? `Statutory pack: ${escapeHtml(state.packLabel)} — status <strong>${escapeHtml(state.packStatus ?? "unknown")}</strong>${state.packStatus === "draft" ? " (draft: not legally verified; figures are illustrative)" : ""}.`
    : "Statutory pack identity is reported by the engine with each result.";
  return `<section class="fw-disclosures" aria-label="Disclosures and assumptions">
<h2>Disclosures &amp; assumptions</h2>
<p><strong>Cost scope separation.</strong> ${escapeHtml(FW_OPERATING_SCOPE)}<br>${escapeHtml(FW_COMPLETE_SCOPE)}</p>
<p>${packLine} Engine: ${escapeHtml(state.engineVersion ?? "unknown")} (${escapeHtml(String(state.engineCommit ?? "").slice(0, 12))}). All statutory and financial results are computed by the authoritative Python engine; this page performs no statutory calculation of its own.</p>
<p><strong>Finance labels:</strong> ${FW_FINANCE_LABELS.map(escapeHtml).join(" · ")}.</p>
<ul>${assumptions.map(a => `<li>${escapeHtml(a)}</li>`).join("")}</ul>
${unavailable.length ? `<p><strong>Unavailable / failed closed:</strong></p><ul>${unavailable.map(u => `<li>${u}</li>`).join("")}</ul>` : ""}
<p class="muted">Missing fields are never invented or coerced to zero: unavailable values are shown as “${FW_NOT_AVAILABLE}”. Financing figures are synthetic scenarios, not binding quotations.</p>
</section>`;
}

const FW_CSS = `${THEME_CSS}*{box-sizing:border-box}html,body{margin:0;background:var(--bg);color:var(--text);font:15px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}h1,h2,h3{color:var(--text)}header{background:var(--header-bg);color:var(--header-text);padding:15px max(20px,calc((100vw - 1240px)/2));display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap;border-bottom:3px solid var(--header-accent)}.brand-wrap{display:flex;align-items:center;gap:12px}.brand{font-size:21px;font-weight:800;letter-spacing:-.02em}.tagline{font-size:13px;color:var(--header-muted)}.top-nav{display:flex;gap:10px;align-items:center;flex-wrap:wrap}.nav-link{display:inline-flex;align-items:center;padding:8px 14px;border-radius:8px;font-size:13px;font-weight:650;text-decoration:none;color:var(--header-text);background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.18)}.nav-link.active,.nav-link:hover{background:var(--header-accent);color:var(--accent-text);border-color:var(--header-accent)}.theme-select{width:auto;padding:6px 10px;border-radius:8px;font-size:12px;font-weight:700;background:rgba(255,255,255,.12);color:var(--header-text);border:1px solid rgba(255,255,255,.22);cursor:pointer}.theme-select option{background:var(--surface);color:var(--text)}main{max-width:1240px;margin:auto;padding:24px 20px 64px}h1{font-size:clamp(26px,3.6vw,36px);letter-spacing:-.02em;margin:0 0 6px}h2{font-size:18px;margin:0 0 10px}p{margin:0 0 12px}.muted{color:var(--muted)}.note{padding:11px 14px;border-left:4px solid var(--note-border);background:var(--note-bg);border-radius:0 8px 8px 0;font-size:13px}.fw-panel{background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:18px;margin:16px 0;box-shadow:var(--shadow)}.fw-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:10px}.fw-selector-box{background:var(--surface-alt);border:1px solid var(--border-soft);border-radius:10px;padding:14px;margin-bottom:14px}.fw-selector-steps{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px;align-items:end}.step-head{display:flex;align-items:center;gap:6px}.step-num{display:inline-flex;align-items:center;justify-content:center;width:20px;height:20px;border-radius:999px;background:var(--secondary);color:var(--secondary-text);font-size:11px;font-weight:800}.btn-primary{background:var(--primary);color:var(--primary-text);border-color:var(--primary)}label{display:grid;gap:5px;font-weight:600;font-size:13px;min-width:0}input,select,button{font:inherit;border:1px solid var(--border);border-radius:8px;padding:9px 10px;min-width:0;width:100%;background:var(--surface);color:var(--text)}button{background:var(--accent);color:var(--accent-text);border-color:var(--accent);cursor:pointer;font-weight:700;width:auto;padding:9px 18px}button:disabled{opacity:.5;cursor:default}a{color:var(--primary)}.fw-results{list-style:none;margin:10px 0 0;padding:0;display:grid;gap:6px;max-height:340px;overflow-y:auto}.fw-results li{display:flex;gap:10px;align-items:center;border:1px solid var(--border-soft);border-radius:8px;padding:8px 10px;background:var(--surface)}.fw-results input[type=checkbox]{width:auto}.fw-results .fw-item-name{font-weight:650}.fw-results .fw-item-meta{font-size:12px;color:var(--muted)}.fw-chips{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0}.fw-chip{display:inline-flex;align-items:center;gap:6px;background:var(--primary);color:var(--primary-text);border-radius:999px;padding:5px 12px;font-size:13px;font-weight:600}.fw-chip button{background:none;border:none;color:var(--primary-text);padding:0 2px;font-size:14px}.fw-market-badge{display:inline-block;background:var(--note-bg);color:var(--secondary);border:1px solid var(--border);border-radius:4px;padding:1px 6px;font-size:11px;font-weight:700}.badge-assumption{display:inline-block;background:#9a3412;color:#fff;border-radius:4px;padding:1px 6px;font-size:11px;font-weight:700}.badge-baseline{display:inline-block;background:var(--note-bg);color:var(--secondary);border-radius:4px;padding:1px 6px;font-size:11px;font-weight:600}.best{color:var(--secondary);font-weight:700}.fw-error{color:#ef4444;font-size:12px}.na{color:var(--muted)}.table-scroll{overflow-x:auto;max-width:100%}.tco-table{width:100%;border-collapse:collapse;margin-top:12px;font-size:13px}.tco-table th,.tco-table td{padding:8px 10px;border-bottom:1px solid var(--border-soft);text-align:left}.tco-table th.num,.tco-table td.num{text-align:right}.fw-table thead th{min-width:150px}.fw-disclosures{background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:18px;margin:16px 0;font-size:13px}.fw-disclosures ul{margin:6px 0 12px;padding-left:20px}.fw-disclosures li{margin:3px 0}.fw-actions{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin:10px 0}.fw-status{font-weight:600}.fw-status.error{color:#ef4444}.fw-charging{border:1px dashed var(--border);border-radius:8px;padding:10px;margin-top:10px}.fw-charging-grid{display:grid;grid-template-columns:repeat(3,minmax(140px,1fr));gap:10px}.fw-hidden{display:none}@media(max-width:980px){.fw-selector-steps{grid-template-columns:1fr 1fr}}@media(max-width:768px){.fw-selector-steps{grid-template-columns:1fr}.fw-grid{grid-template-columns:1fr 1fr}.fw-charging-grid{grid-template-columns:1fr}main{padding:16px 12px 48px}}.fw-single #fw-selection,.fw-single #fw-results,.fw-single #fw-search,.fw-single #fw-count,.fw-single #fw-clear,.fw-single .fw-selector-box{display:none!important}
@media print{@page{size:A4;margin:12mm}.no-print{display:none!important}body{background:#fff;color:#000;font-size:11px}header{background:#fff;color:#000;padding:0 0 6px;border-bottom:1px solid #000}header a{color:#000}.tagline{color:#333}main{max-width:none;padding:0}.fw-panel,.fw-disclosures{border:none;padding:0;margin:8px 0;break-inside:avoid;box-shadow:none}.table-scroll{overflow:visible}.tco-table{font-size:9.5px}.tco-table th,.tco-table td{padding:4px 5px}.fw-table thead th{min-width:0}.note{border-left:3px solid #000;background:#fff}.badge-assumption,.badge-baseline,.fw-market-badge{background:#fff;color:#000;border:1px solid #000}.fw-disclosures{font-size:9.5px}a{color:#000;text-decoration:none}}`;

// Inline browser module: no backticks or ${} inside so it embeds safely in the
// page template. All engine traffic goes through the same-origin /engine proxy.
const FW_CLIENT_SCRIPT = `
import { FW_MAX_COMPARE, FW_MARKETS, FW_MARKET_LABELS, FW_MIN_YEARS, FW_MAX_YEARS, FW_CHARGING_LOCATIONS, FW_NOT_AVAILABLE, escapeHtml, requireFwMarket, fwKey, parseFwKey, normalizeSelection, offerForMarket, offerPriceCents, isEligible, weightedTariff, isTariffOverride, buildScenarioPayload, buildFinancePayload, deriveDisplayCosts, renderFwComparisonTable, renderOwnershipReport, renderFwDisclosures, buildSelectorIndex, getMakeOptions, getModelOptions, getYearOptions, getTypeOptions, getEngineOptions, YEAR_UNSPECIFIED, TYPE_ALL, THEME_STORAGE_KEY, resolveTheme } from "/financial-workspace.mjs";
const el = id => document.getElementById(id);
const status = (msg, isError) => { const s = el("fw-status"); s.textContent = msg; s.classList.toggle("error", Boolean(isError)); };
const cache = new Map();
let selectorRecords = [];
let selected = [];
let defaults = null;
let columns = [];
let ownershipVehicle = null;
let ledgerEstimate = null;
let inputRevision = 0;
let pending = null;
let ownershipReady = false;
const invalidate = () => { inputRevision++; pending?.abort(); pending = null; columns = []; el("fw-print").disabled = true; if(singleMode) el("fw-calc").disabled = !ownershipReady; renderOutput(); };
const num = id => { const raw = el(id).value.trim(); if (raw === "") return null; const n = Number(raw); return Number.isFinite(n) ? n : null; };
const readState = () => {
  const market = requireFwMarket(el("fw-market").value);
  const annualKm = num("fw-km");
  const years = num("fw-years");
  const charging = {
    mode: el("fw-charge-mode").value,
    shares: { home: num("fw-share-home"), workplace: num("fw-share-workplace"), public: num("fw-share-public") },
    rates: { home: num("fw-rate-home"), workplace: num("fw-rate-workplace"), public: num("fw-rate-public") }
  };
  return {
    market, annualKm, years, charging,
    registrationDate: el("fw-registration").value, ownershipStart: el("fw-ownership-start").value,
    financeType: el("fw-finance-type").value,
    acquisitionBasis: el("fw-basis").value,
    downPaymentEur: num("fw-down"),
    aprPct: num("fw-apr"),
    termMonths: num("fw-term"),
    residualPct: num("fw-residual"),
    feesEur: num("fw-fees"),
    leaseMonthlyEur: num("fw-lease-rental"),
    leaseKmAllowanceAnnual: num("fw-lease-allowance"),
    leaseExcessEurPerKm: num("fw-lease-excess"),
    phevShare: singleMode && (ledgerEstimate || ownershipVehicle?.powertrain !== "phev") ? null : num("fw-phev-share"),
    electricityTariff: null,
    baselineTariff: defaults ? defaults.electricity_tariff_eur_kwh : null,
    packLabel: defaults ? defaults.country_pack : null,
    packStatus: defaults ? defaults.country_pack_status : null,
    engineVersion: defaults ? defaults.engine_version : null,
    engineCommit: defaults ? defaults.engine_commit : null
  };
};
const validateState = state => {
  if (state.annualKm === null || !Number.isInteger(state.annualKm) || state.annualKm < 1000 || state.annualKm > 100000) return "Annual mileage must be a whole number between 1,000 and 100,000 km.";
  if (state.years === null || !Number.isInteger(state.years) || state.years < FW_MIN_YEARS || state.years > FW_MAX_YEARS) return "Ownership duration must be between " + FW_MIN_YEARS + " and " + FW_MAX_YEARS + " years.";
  const w = weightedTariff(state.charging);
  if (w.error) return w.error;
  state.electricityTariff = w.tariff;
  if (state.phevShare !== null && (state.phevShare <= 0 || state.phevShare >= 1)) return "PHEV electric share must be strictly between 0 and 1.";
  return null;
};
const syncFinanceVisibility = () => {
  const kind = el("fw-finance-type").value;
  const show = (id, on) => el(id).classList.toggle("fw-hidden", !on);
  show("fw-down-wrap", kind === "loan" || kind === "lease");
  show("fw-apr-wrap", kind === "loan");
  show("fw-term-wrap", kind === "loan");
  show("fw-residual-wrap", kind === "cash" || kind === "loan");
  show("fw-lease-rental-wrap", kind === "lease");
  show("fw-lease-allowance-wrap", kind === "lease");
  show("fw-lease-excess-wrap", kind === "lease");
  el("fw-lease-term-note").classList.toggle("fw-hidden", kind !== "lease");
};
const syncChargingVisibility = () => {
  el("fw-charging-custom").classList.toggle("fw-hidden", el("fw-charge-mode").value !== "custom");
};
const syncTariffNote = () => {
  const state = readState();
  const w = weightedTariff(state.charging);
  const note = el("fw-tariff-note");
  if (state.charging.mode !== "custom") { note.textContent = defaults ? "Using scenario default: EUR " + Number(defaults.electricity_tariff_eur_kwh).toFixed(4) + "/kWh (" + defaults.electricity_tariff_provenance + ")." : "Using the scenario default tariff."; return; }
  if (w.error) { note.textContent = w.error; return; }
  const override = isTariffOverride(w.tariff, state.baselineTariff);
  note.textContent = "Weighted tariff: EUR " + w.tariff.toFixed(4) + "/kWh" + (override ? " — USER_ASSUMPTION (overrides the scenario default)" : " — equals the scenario default");
};
const priceText = (item, market) => {
  const offer = offerForMarket(item.offers, market);
  if (!offer) return "No " + market + " offer — " + FW_NOT_AVAILABLE;
  const gross = offerPriceCents(offer, "gross");
  const net = offerPriceCents(offer, "net");
  const parts = [];
  if (gross !== null) parts.push("gross EUR " + (gross / 100).toLocaleString("en-US"));
  if (net !== null) parts.push("net EUR " + (net / 100).toLocaleString("en-US"));
  return parts.length ? parts.join(" / ") : "price " + FW_NOT_AVAILABLE;
};
const renderResults = () => {
  const market = el("fw-market").value;
  const list = el("fw-results");
  if (!list) return;
  const items = [...cache.values()];
  if (!items.length) { list.innerHTML = "<li class=\\"muted\\">No vehicles loaded yet.</li>"; return; }
  list.innerHTML = items.map(item => {
    const eligible = isEligible(item, market);
    const key = fwKey(item.variant_id, market);
    const checked = selected.includes(key);
    const disabled = !eligible || (!checked && selected.length >= FW_MAX_COMPARE);
    const why = !item.accepted
      ? "Not calculation-ready: " + (item.missing_mandatory_inputs || []).join(", ")
      : (!offerForMarket(item.offers, market) ? "No " + market + " offer — " + FW_NOT_AVAILABLE : "");
    return "<li><input type=\\"checkbox\\" class=\\"fw-select\\" data-key=\\"" + escapeHtml(key) + "\\"" + (checked ? " checked" : "") + (disabled ? " disabled" : "") + " aria-label=\\"Select " + escapeHtml(item.make + " " + item.model + " (" + market + ")") + "\\">"
      + "<span><span class=\\"fw-item-name\\">" + escapeHtml((item.make || "") + " " + (item.model || "") + " " + (item.variant_name || "")) + "</span> <span class=\\"fw-market-badge\\">" + escapeHtml(market) + "</span>"
      + "<br><span class=\\"fw-item-meta\\">" + escapeHtml(item.powertrain || "") + " · " + escapeHtml(priceText(item, market)) + (why ? " · " + escapeHtml(why) : "") + "</span></span></li>";
  }).join("");
};
const renderChips = () => {
  const wrap = el("fw-selection");
  if (!wrap) return;
  wrap.innerHTML = selected.map(key => {
    const parsed = parseFwKey(key);
    const item = cache.get(parsed.variantId);
    const label = item ? (item.make || "") + " " + (item.model || "") + " " + (item.variant_name || "") : parsed.variantId;
    return "<span class=\\"fw-chip\\">" + escapeHtml(label.trim()) + " (" + escapeHtml(parsed.market) + ")<button type=\\"button\\" data-remove=\\"" + escapeHtml(key) + "\\" aria-label=\\"Remove " + escapeHtml(label) + "\\">&#215;</button></span>";
  }).join("");
  const clearEl = el("fw-clear"); if (clearEl) clearEl.disabled = selected.length === 0;
  const countEl = el("fw-count"); if (countEl) countEl.textContent = selected.length + " / " + FW_MAX_COMPARE + " selected";
};
const renderOutput = () => {
  const state = readState();
  const out = el("fw-output");
  if (!columns.length) {
    out.innerHTML = singleMode ? "<p>Configure your ownership assumptions and calculate the cost of this vehicle.</p>" : renderFwComparisonTable([], state, state.baselineTariff);
    return;
  }
  if (singleMode && columns.length) {
    out.innerHTML = (columns[0].estimate ? "<p><strong>Estimated ownership cost — not a verified statutory quotation.</strong> Uses the editable vehicle assumptions shown above. Confirm registration values and the actual purchase offer.</p>" : "") + renderOwnershipReport(columns[0], state) + renderFwDisclosures(state, columns);
  } else {
    out.innerHTML = renderFwComparisonTable(columns, state, state.baselineTariff) + renderFwDisclosures(state, columns);
  }
};
const search = async () => {
  if (singleMode) return;
  const params = new URLSearchParams();
  const q = el("fw-q").value.trim();
  const make = el("fw-make").value;
  const powertrain = el("fw-powertrain").value;
  if (q) params.set("q", q);
  if (make) params.set("make", make);
  if (powertrain) params.set("powertrain", powertrain);
  params.set("limit", "250");
  status("Searching the canonical catalogue…");
  const res = await fetch("/engine/vehicles?" + params.toString());
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "vehicle search failed");
  for (const item of data.items || []) cache.set(item.variant_id, item);
  syncCascadeMake();
  status((data.total ?? 0) + " catalogue configurations match; eligible ones are selectable for " + el("fw-market").value + ".");
  renderResults(); renderChips();
};
const fillSelect = (select, placeholder, items, keepDisabled) => {
  select.innerHTML = "";
  const first = document.createElement("option");
  first.value = "";
  first.textContent = placeholder;
  select.appendChild(first);
  for (const item of items) {
    const opt = document.createElement("option");
    opt.value = typeof item === "string" ? item : item.value;
    opt.textContent = typeof item === "string" ? item : item.label;
    select.appendChild(opt);
  }
  select.disabled = Boolean(keepDisabled || items.length === 0);
};
const syncCascadeMake = () => {
  const market = el("fw-market").value;
  const eligibleItems = [...cache.values()].filter(item => isEligible(item, market));
  selectorRecords = buildSelectorIndex(eligibleItems);
  const { popular, all } = getMakeOptions(selectorRecords);
  const selMake = el("fw-sel-make");
  const prev = selMake.value;
  selMake.innerHTML = "<option value=\\"\\">Select brand…</option>";
  if (popular.length) {
    const og = document.createElement("optgroup");
    og.label = "Popular brands";
    for (const m of popular) { const o = document.createElement("option"); o.value = m; o.textContent = m; og.appendChild(o); }
    selMake.appendChild(og);
  }
  const ogAll = document.createElement("optgroup");
  ogAll.label = "All eligible brands";
  for (const m of all) { const o = document.createElement("option"); o.value = m; o.textContent = m; ogAll.appendChild(o); }
  selMake.appendChild(ogAll);
  if (all.includes(prev)) { selMake.value = prev; } else {
    fillSelect(el("fw-sel-model"), "Select model…", [], true);
    fillSelect(el("fw-sel-year"), "Select year…", [], true);
    fillSelect(el("fw-sel-type"), "Select type…", [], true);
    fillSelect(el("fw-sel-engine"), "Select engine…", [], true);
    el("fw-sel-add").disabled = true;
  }
};
const syncCascadeYears = () => {
  const m = el("fw-sel-make").value; const mod = el("fw-sel-model").value;
  const { years, hasUnspecified } = getYearOptions(selectorRecords, m, mod);
  const items = years.map(y => ({ value: String(y), label: String(y) }));
  if (hasUnspecified) items.push({ value: YEAR_UNSPECIFIED, label: years.length ? "All / Year unspecified" : "Year unspecified" });
  fillSelect(el("fw-sel-year"), "Select year…", items, !m || !mod);
  if (items.length === 1) el("fw-sel-year").value = items[0].value;
  syncCascadeTypes();
};
const syncCascadeTypes = () => {
  const m = el("fw-sel-make").value; const mod = el("fw-sel-model").value; const yr = el("fw-sel-year").value;
  const { types, hasAllFallback } = getTypeOptions(selectorRecords, m, mod, yr);
  const items = types.map(t => ({ value: t, label: t }));
  if (hasAllFallback) items.push({ value: TYPE_ALL, label: types.length ? "All body types" : "All configurations" });
  fillSelect(el("fw-sel-type"), "Select type…", items, !yr);
  if (items.length === 1) el("fw-sel-type").value = items[0].value;
  syncCascadeEngines();
};
const syncCascadeEngines = () => {
  const m = el("fw-sel-make").value; const mod = el("fw-sel-model").value; const yr = el("fw-sel-year").value; const tp = el("fw-sel-type").value;
  const matches = getEngineOptions(selectorRecords, m, mod, yr, tp);
  const items = matches.map(r => ({ value: r.id, label: r.engineLabel }));
  fillSelect(el("fw-sel-engine"), "Select engine / trim…", items, !tp);
  if (items.length === 1) el("fw-sel-engine").value = items[0].value;
  el("fw-sel-add").disabled = !el("fw-sel-engine").value;
};
const estimateKeys = ["gross_price_eur","own_weight_kg","maximum_mass_kg","continuous_power_kw","consumption_kwh_100km","registration_date"];
const calculateEstimate = async state => {
  const values = {};
  for(const key of estimateKeys) values[key] = key==="registration_date" ? el("fw-est-"+key).value : num("fw-est-"+key);
  if(estimateKeys.some(k=>k==="registration_date"?!values[k]:!(values[k]>0))) {status("Enter all vehicle estimate inputs.",true);return;}
  const item={variant_id:ledgerEstimate.id,offers:[{country:state.market,list_price_minor:Math.round(values.gross_price_eur*100),purchase_price_excl_vat_eur:Math.round(values.gross_price_eur/(state.market==="AT"?1.2:1.19)*100)/100}]};
  const fin=buildFinancePayload(state,item);
  if(fin.error){status(fin.error,true);return;}
  pending?.abort();
  const controller=new AbortController();pending=controller;
  const revision=++inputRevision;
  columns=[];renderOutput();el("fw-calc").disabled=true;el("fw-print").disabled=true;
  status("Calculating ownership estimate...");
  try {
    const response=await fetch("/engine/estimate-bev",{method:"POST",headers:{"Content-Type":"application/json"},signal:controller.signal,body:JSON.stringify({...values,country:state.market,annual_km:state.annualKm,years:state.years,electricity_tariff:state.electricityTariff,identity:{make:ledgerEstimate.make,model:ledgerEstimate.model,variant_name:ledgerEstimate.version},finance:fin.payload})});
    const result=await response.json();
    if(!response.ok||result.estimate!==true)throw Error(result.error||"Estimate failed");
    if(revision!==inputRevision||controller.signal.aborted)return;
    columns=[{id:ledgerEstimate.id,label:[ledgerEstimate.make,ledgerEstimate.model,ledgerEstimate.version].join(" "),market:state.market,powertrain:"bev",estimate:true,tco:result.tco,finance:result.finance,costs:deriveDisplayCosts(result.tco,result.finance,state.annualKm,state.years),priceCents:item.offers[0].list_price_minor,basis:state.acquisitionBasis,packLabel:result.country_pack,packStatus:result.country_pack_status}];
    renderOutput();status("Ownership estimate calculated. Vehicle-specific statutory inputs remain unverified.");
    // Do not export an unverified scenario as a regular ownership report.
    el("fw-print").disabled=true;
  }catch(err){if(revision===inputRevision&&!controller.signal.aborted)status(String(err.message||err),true);}
  finally{if(revision===inputRevision){pending=null;el("fw-calc").disabled=false;}}
};
const calculate = async () => {
  const state = readState();
  const invalid = validateState(state);
  if (invalid) { status(invalid, true); return; }
  if (singleMode && ledgerEstimate) { await calculateEstimate(state); return; }
  if (singleMode && (!ownershipReady || !ownershipVehicle)) { status("The selected vehicle is not ready for calculation.", true); return; }
  if (!singleMode && !selected.length) { status("Select at least one eligible configuration first.", true); return; }
  const market = state.market;
  const picked = singleMode ? [{variantId: ownershipVehicle.variant_id, market}] : selected.map(parseFwKey).filter(p => p && p.market === market);
  if (!picked.length) { status("No selected configuration belongs to market " + market + ".", true); return; }
  pending?.abort();
  const controller = new AbortController(); pending = controller;
  const revision = ++inputRevision;
  const nextColumns = [];
  el("fw-print").disabled = true;
  el("fw-calc").disabled = true;
  status("Calculating with the Python engine (" + picked.length + " configuration" + (picked.length === 1 ? "" : "s") + ", " + market + ")…");
  columns = [];
  renderOutput();
  for (const p of picked) {
    const item = singleMode ? ownershipVehicle : cache.get(p.variantId);
    const label = item ? ((item.make || "") + " " + (item.model || "") + " " + (item.variant_name || "")).trim() : p.variantId;
    const column = { id: p.variantId, label, market, powertrain: item ? item.powertrain : null, tco: null, finance: null, costs: null, error: null, priceCents: null, basis: state.acquisitionBasis, packLabel: null, packStatus: null };
    try {
      if (!item) throw new Error("Vehicle details are not loaded; run the search again.");
      if (!isEligible(item, market)) throw new Error("Configuration is not eligible for " + market + " (engine acceptance + explicit " + market + " offer required).");
      const offer = offerForMarket(item.offers, market);
      column.priceCents = offerPriceCents(offer, state.acquisitionBasis === "net" ? "net" : "gross");
      const sRes = await fetch("/engine/scenario", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(buildScenarioPayload(state, p.variantId)), signal:controller.signal });
      const sData = await sRes.json();
      if (!sRes.ok) throw new Error(sData.error || "scenario failed");
      column.tco = sData.tco;
      column.packLabel = sData.country_pack;
      column.packStatus = sData.country_pack_status;
      const fin = buildFinancePayload(state, item);
      if (fin.error) throw new Error(fin.error);
      const fRes = await fetch("/engine/finance", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(fin.payload), signal:controller.signal });
      const fData = await fRes.json();
      if (!fRes.ok) throw new Error(fData.error || "finance failed");
      column.finance = fData.finance;
      column.costs = deriveDisplayCosts(column.tco, column.finance, state.annualKm, state.years);
    } catch (err) {
      column.error = String(err && err.message ? err.message : err);
      if (column.tco) column.costs = deriveDisplayCosts(column.tco, null, state.annualKm, state.years);
    }
    if (revision !== inputRevision || controller.signal.aborted) return;
    nextColumns.push(column);
  }
  if (revision !== inputRevision || controller.signal.aborted) return;
  columns = nextColumns; pending = null;
  renderOutput();
  const failed = columns.filter(c => c.error).length;
  status(failed ? columns.filter(c => c.error).map(c => c.error).join("; ") : "Engine calculation complete.", Boolean(failed));
  el("fw-calc").disabled = false;
  el("fw-print").disabled = failed > 0 || !columns.length || columns.some(c => c.costs?.completeTotalEur == null);
};
const loadDefaults = async () => {
  try {
  const market = el("fw-market").value;
  const res = await fetch("/engine/defaults?country=" + market);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "defaults failed");
  defaults = data;
  el("fw-km").value = String(data.annual_km_default ?? 15000);
  if ([...el("fw-years").options].some(o => o.value === String(data.horizon_years_default))) el("fw-years").value = String(data.horizon_years_default);
  for (const loc of FW_CHARGING_LOCATIONS) {
    const rate = el("fw-rate-" + loc);
    rate.placeholder = Number(data.electricity_tariff_eur_kwh).toFixed(4);
    if (rate.value.trim() === "") rate.value = Number(data.electricity_tariff_eur_kwh).toFixed(4);
  }
  syncTariffNote();
  } catch (e) { console.error("loadDefaults fail", e); throw e; }
};
const loadFacets = async () => {
  if (singleMode) return;
  const res = await fetch("/engine/facets");
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "facets failed");
  const fill = (id, values) => {
    const select = el(id);
    const current = select.value;
    select.innerHTML = "<option value=\\\"\\\">All</option>" + (values || []).map(v => "<option value=\\\"" + escapeHtml(v) + "\\\">" + escapeHtml(v) + "</option>").join("");
    select.value = current;
  };
  fill("fw-make", data.makes);
  fill("fw-powertrain", data.powertrains);
};
const singleMode = window.FW_SINGLE_MODE === true || location.pathname === "/ownership" || new URLSearchParams(location.search).get("single") === "1";
const loadOwnership = async () => {
  const params = new URLSearchParams(location.search);
  const id = params.get("select"), market = params.get("market");
  ownershipReady = false; ownershipVehicle = null;
  el("fw-calc").disabled = true; el("fw-print").disabled = true;
  el("fw-vehicle").textContent = "Loading selected vehicle…";
  const ledgerId=params.get("ledger");
  if ((!id && !ledgerId) || !FW_MARKETS.includes(market)) throw Error("Choose an exact vehicle and registration country on the homepage.");
  if(ledgerId && !id) {
    el("fw-market").value=market;
    const response=await fetch("/api/ownership-ledger?"+new URLSearchParams({id:ledgerId,market}),{signal:AbortSignal.timeout(10000)});
    const data=await response.json();
    if(!response.ok || data.id!==ledgerId) throw Error(data.error||"Exact vehicle could not be resolved.");
    el("fw-vehicle").textContent=[data.make,data.model,data.version,market].filter(Boolean).join(" · ");
    await loadDefaults();
    el("fw-phev-share").closest("label").classList.toggle("fw-hidden",data.powertrain!=="phev");
    if(data.estimate){
      ledgerEstimate=data;
      el("fw-estimate-panel").hidden=false;
      el("fw-estimate-note").textContent=data.estimate.note;
      for(const key of estimateKeys)el("fw-est-"+key).value=data.estimate[key]??"";
      ownershipReady=true;
      el("fw-calc").disabled=false;
      el("fw-calc").textContent="Calculate ownership estimate";
      status("Review the editable vehicle assumptions, then calculate.");
      return;
    }
    status("Ownership total not available: "+data.missing.join("; ")+".",true);
    el("fw-output").textContent="The vehicle is in the ledger. A complete financial result requires the listed inputs and an accepted engine configuration.";
    return;
  }
  el("fw-market").value = market;
  const response = await fetch("/engine/vehicles/" + encodeURIComponent(id) + "?country=" + encodeURIComponent(market), {signal:AbortSignal.timeout(10000)});
  if (!response.ok) throw Error(response.status === 404 ? "This exact vehicle was not found." : "Vehicle service unavailable.");
  const data = await response.json();
  const item = data.summary;
  if (!item || item.variant_id !== id) throw Error("The engine did not return the exact selected vehicle.");
  const label = [item.make,item.model,item.variant_name].filter(Boolean).join(" ");
  el("fw-vehicle").textContent = label + " · " + market + " · " + (item.powertrain || "") + " · " + priceText(item,market);
  el("fw-phev-share").closest("label").hidden = item.powertrain !== "phev";
  await loadDefaults();
  if (!isEligible(item,market) || offerPriceCents(offerForMarket(item.offers,market),el("fw-basis").value) === null) throw Error("This exact vehicle is not eligible for ownership calculation in " + market + ".");
  ownershipVehicle = item;
  ownershipReady = true; el("fw-calc").disabled = false;
  status("Selected vehicle ready. Enter your ownership assumptions.");
};
const boot = async () => {
  syncFinanceVisibility(); syncChargingVisibility();
  try {
    if (singleMode) { await loadOwnership(); return; }
    await loadDefaults(); await loadFacets(); await search();
    const params = new URLSearchParams(location.search);
    const pre = params.get("select");
    const market = params.get("market");
    if (FW_MARKETS.includes(market)) { el("fw-market").value = market; await loadDefaults(); }
    if (pre) {
      const response = await fetch("/engine/vehicles/" + encodeURIComponent(pre) + "?country=" + el("fw-market").value);
      const data = await response.json();
      const item = data.summary;
      if (response.ok && item?.variant_id === pre && isEligible(item,el("fw-market").value)) {
        cache.set(pre,item); selected = normalizeSelection([fwKey(pre,el("fw-market").value)]);
        renderResults(); renderChips();
      } else status("Selected vehicle is unavailable.",true);
    }
  } catch (err) {
    status(String(err?.message || err), true);
    el("fw-calc").disabled = true; el("fw-print").disabled = true;
    if(singleMode && !ownershipVehicle) el("fw-vehicle").textContent = "Vehicle unavailable — change vehicle or retry.";
  }
};
el("fw-sel-make")?.addEventListener("change", () => {
  const models = getModelOptions(selectorRecords, el("fw-sel-make").value);
  fillSelect(el("fw-sel-model"), "Select model…", models, !el("fw-sel-make").value);
  fillSelect(el("fw-sel-year"), "Select year…", [], true);
  fillSelect(el("fw-sel-type"), "Select type…", [], true);
  fillSelect(el("fw-sel-engine"), "Select engine / trim…", [], true);
  el("fw-sel-add").disabled = true;
  if (models.length === 1) { el("fw-sel-model").value = models[0]; syncCascadeYears(); }
});
el("fw-sel-model")?.addEventListener("change", syncCascadeYears);
el("fw-sel-year")?.addEventListener("change", syncCascadeTypes);
el("fw-sel-type")?.addEventListener("change", syncCascadeEngines);
el("fw-sel-engine")?.addEventListener("change", () => { if (el("fw-sel-add")) el("fw-sel-add").disabled = !el("fw-sel-engine").value; });
el("fw-sel-add")?.addEventListener("click", () => {
  const id = el("fw-sel-engine").value;
  if (!id) return;
  const key = fwKey(id, el("fw-market").value);
  if (selected.length >= FW_MAX_COMPARE) {
    status("Maximum " + FW_MAX_COMPARE + " vehicles: remove one before adding another.", true);
    return;
  }
  if (selected.includes(key)) {
    status(id + " is already selected.", true);
    return;
  }
  selected = normalizeSelection([...selected, key]);
  columns = [];
  renderResults(); renderChips(); renderOutput();
  status("Added " + id + " to comparison (" + selected.length + " / " + FW_MAX_COMPARE + ").");
});
el("fw-search")?.addEventListener("click", () => { search().catch(err => status(String(err.message || err), true)); });
el("fw-q")?.addEventListener("keydown", e => { if (e.key === "Enter") { e.preventDefault(); search().catch(err => status(String(err.message || err), true)); } });
el("fw-calc").addEventListener("click", () => { calculate().catch(err => { status(String(err.message || err), true); el("fw-calc").disabled = false; }); });
el("fw-print").addEventListener("click", () => { if (!el("fw-print").disabled) window.print(); });
el("fw-clear")?.addEventListener("click", () => { selected = []; columns = []; renderResults(); renderChips(); renderOutput(); });
el("fw-selection")?.addEventListener("click", e => {
  const btn = e.target.closest("[data-remove]");
  if (!btn) return;
  selected = selected.filter(k => k !== btn.dataset.remove);
  columns = columns.filter(c => fwKey(c.id, c.market) !== btn.dataset.remove);
  renderResults(); renderChips(); renderOutput();
});
el("fw-results")?.addEventListener("change", e => {
  const box = e.target.closest(".fw-select");
  if (!box) return;
  const key = box.dataset.key;
  if (box.checked) { if (selected.length < FW_MAX_COMPARE && !selected.includes(key)) selected.push(key); }
  else selected = selected.filter(k => k !== key);
  selected = normalizeSelection(selected);
  columns = [];
  renderResults(); renderChips(); renderOutput();
});
el("fw-market").addEventListener("change", () => {
  if (singleMode) { const url = new URL(location.href); url.searchParams.set("market",el("fw-market").value); location.assign(url.href); return; }
  const market = el("fw-market").value;
  selected = normalizeSelection(selected.map(k => { const p = parseFwKey(k); return p ? fwKey(p.variantId, market) : null; }).filter(Boolean));
  const dropped = [];
  selected = selected.filter(k => { const p = parseFwKey(k); const item = cache.get(p.variantId); const ok = !item || isEligible(item, market); if (!ok) dropped.push(p.variantId); return ok; });
  columns = [];
  loadDefaults().then(() => { syncCascadeMake(); renderResults(); renderChips(); renderOutput(); status(dropped.length ? "Market switched to " + market + "; " + dropped.length + " selection(s) dropped: no explicit " + market + " offer (" + FW_NOT_AVAILABLE + ")." : "Market switched to " + market + ". Recalculate to refresh engine results."); }).catch(err => status(String(err.message || err), true));
});
el("fw-finance-type").addEventListener("change", () => { syncFinanceVisibility(); invalidate(); });
el("fw-charge-mode").addEventListener("change", () => { syncChargingVisibility(); syncTariffNote(); invalidate(); });
for (const id of ["fw-share-home", "fw-share-workplace", "fw-share-public", "fw-rate-home", "fw-rate-workplace", "fw-rate-public"]) el(id).addEventListener("input", () => { syncTariffNote(); invalidate(); });
for(const key of estimateKeys)el("fw-est-"+key)?.addEventListener("input",invalidate);
for (const id of ["fw-registration","fw-ownership-start"]) el(id).value = new Date().toISOString().slice(0,10);
for (const id of ["fw-registration","fw-ownership-start","fw-km","fw-years","fw-basis","fw-down","fw-apr","fw-term","fw-residual","fw-fees","fw-lease-rental","fw-lease-allowance","fw-lease-excess","fw-phev-share"]) el(id).addEventListener("input", invalidate);
window.addEventListener("beforeprint", () => { renderOutput(); });
boot();
`;

export function renderWorkspacePage(single = false, locale = "en") {
  locale = resolveLocale(locale);
  const yearOptions = Array.from({ length: FW_MAX_YEARS - FW_MIN_YEARS + 1 }, (_, i) => {
    const y = FW_MIN_YEARS + i;
    return `<option value="${y}"${y === 5 ? " selected" : ""}>${y} year${y === 1 ? "" : "s"}</option>`;
  }).join("");
  const chargingRows = FW_CHARGING_LOCATIONS.map(loc =>
    `<label>${FW_CHARGING_LABELS[loc]} share (%)<input type="number" id="fw-share-${loc}" min="0" max="100" step="1" value="${loc === "home" ? 80 : 10}" inputmode="decimal"></label>
     <label>${FW_CHARGING_LABELS[loc]} rate (EUR/kWh)<input type="number" id="fw-rate-${loc}" min="0.0001" step="0.0001" inputmode="decimal" placeholder="scenario default"></label>`
  ).join("");
  return `<!doctype html><html lang="${escapeHtml(locale)}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex,nofollow"><title>CarAutopsy — Financial Workspace</title><style>${FW_CSS}${APP_SHELL_CSS}</style></head><body>
${renderAppHeader(locale)}${APP_SHELL_SCRIPT}
<main>
<h1>${single ? "Ownership Cost Report" : "Financial Workspace"}</h1>
${single ? `<section class="fw-panel" id="fw-vehicle" aria-live="polite">Loading selected vehicle…</section><p class="muted">Calculate the ownership cost of your selected vehicle.</p>` : `<p class="muted">Compare eligible configurations using engine-backed financial results.</p>`}
<p class="note"><strong>Two cost scopes, never merged:</strong> ${escapeHtml(FW_OPERATING_SCOPE)} <em>vs.</em> ${escapeHtml(FW_COMPLETE_SCOPE)}</p>

<section class="fw-panel" id="fw-estimate-panel" hidden aria-label="Editable vehicle assumptions">
<h2>Vehicle assumptions — estimated scenario</h2>
<p id="fw-estimate-note" class="muted"></p>
<div class="fw-grid">
<label>Gross purchase price (€)<input type="number" id="fw-est-gross_price_eur" min="1" step="0.01"></label>
<label>Own weight (kg)<input type="number" id="fw-est-own_weight_kg" min="1"></label>
<label>Maximum permissible mass (kg)<input type="number" id="fw-est-maximum_mass_kg" min="1"></label>
<label>30-minute power (kW)<input type="number" id="fw-est-continuous_power_kw" min="1" step="0.1"></label>
<label>Electricity consumption (kWh/100 km)<input type="number" id="fw-est-consumption_kwh_100km" min="0.1" step="0.1"></label>
<label>Assumed first registration<input type="date" id="fw-est-registration_date"></label>
</div></section>
<section class="fw-panel no-print" aria-label="Scenario controls">
<h2>Scenario</h2>
<div class="fw-grid">
<label>Market<select id="fw-market"><option value="AT" selected>Austria (AT)</option><option value="DE">Germany (DE)</option></select></label>
<label>Annual mileage (km)<input type="number" id="fw-km" min="1000" max="100000" step="1000" value="15000" inputmode="numeric"></label>
<label>Ownership duration<select id="fw-years">${yearOptions}</select></label>
<label>Assumed first registration<input type="date" id="fw-registration"></label>
<label>Ownership start<input type="date" id="fw-ownership-start"></label>
<label>PHEV electric share (0–1, optional)<input type="number" id="fw-phev-share" min="0.01" max="0.99" step="0.01" value="0.5" inputmode="decimal"></label>
</div>
<div class="fw-charging">
<label>Charging tariff<select id="fw-charge-mode"><option value="baseline" selected>Estimated scenario default</option><option value="custom">Custom weighted home / workplace / public split</option></select></label>
<div id="fw-charging-custom" class="fw-hidden">
<div class="fw-charging-grid">${chargingRows}</div>
<p class="muted" style="margin:8px 0 0">Shares must sum to 100%. The weighted EUR/kWh rate is sent to the engine; any deviation from the scenario default is flagged USER_ASSUMPTION.</p>
</div>
<p class="muted" id="fw-tariff-note" style="margin:8px 0 0"></p>
</div>
</section>

<section class="fw-panel no-print" aria-label="Financing controls">
<h2>Financing</h2>
<div class="fw-grid">
<label>Mode<select id="fw-finance-type"><option value="cash" selected>Cash purchase</option><option value="loan">Loan (annuity)</option><option value="lease">Lease (operating)</option></select></label>
<label>Acquisition basis<select id="fw-basis"><option value="gross" selected>Gross (VAT-inclusive)</option><option value="net">Net (VAT-exclusive, VAT-eligible)</option></select></label>
<label id="fw-down-wrap" class="fw-hidden">Down payment (EUR)<input type="number" id="fw-down" min="0" step="100" value="0" inputmode="decimal"></label>
<label id="fw-apr-wrap" class="fw-hidden">Interest rate APR (%)<input type="number" id="fw-apr" min="0" step="0.01" value="5.0" inputmode="decimal"></label>
<label id="fw-term-wrap" class="fw-hidden">Loan term (months)<input type="number" id="fw-term" min="1" step="12" value="60" inputmode="numeric"></label>
<label id="fw-residual-wrap">Residual value (% of price)<input type="number" id="fw-residual" min="0" max="100" step="1" value="40" inputmode="decimal"></label>
<label id="fw-fees-wrap">Acquisition fees (EUR)<input type="number" id="fw-fees" min="0" step="10" value="0" inputmode="decimal"></label>
<label id="fw-lease-rental-wrap" class="fw-hidden">Monthly rental (EUR)<input type="number" id="fw-lease-rental" min="0" step="10" value="400" inputmode="decimal"></label>
<label id="fw-lease-allowance-wrap" class="fw-hidden">Km allowance (km/year)<input type="number" id="fw-lease-allowance" min="0" step="1000" value="15000" inputmode="numeric"></label>
<label id="fw-lease-excess-wrap" class="fw-hidden">Excess km charge (EUR/km)<input type="number" id="fw-lease-excess" min="0" step="0.01" value="0" inputmode="decimal"></label>
</div>
<p class="muted fw-hidden" id="fw-lease-term-note">Lease term equals the ownership horizon (the engine does not model early exit). Residual value is not modelled for an operating lease.</p>
<p class="muted">Editable illustrative scenario defaults: resale 40%, loan interest 5%, lease rental EUR 400/month, PHEV electric share 50%. These are assumptions, not manufacturer offers or resale forecasts. Down payment and fees default to zero; adjust to your contract. Depreciation = acquisition price − residual value, computed by the engine.</p>
</section>

${single ? "" : `<section class="fw-panel no-print" aria-label="Vehicle search and selection">
<h2>Vehicle selector &amp; comparison</h2>
<div class="fw-selector-box">
<div class="fw-selector-steps">
<label><span class="step-head"><span class="step-num">1</span>Brand / Marke</span><select id="fw-sel-make"><option value="">Select brand…</option></select></label>
<label><span class="step-head"><span class="step-num">2</span>Model</span><select id="fw-sel-model" disabled><option value="">Select model…</option></select></label>
<label><span class="step-head"><span class="step-num">3</span>Year</span><select id="fw-sel-year" disabled><option value="">Select year…</option></select></label>
<label><span class="step-head"><span class="step-num">4</span>Type</span><select id="fw-sel-type" disabled><option value="">Select type…</option></select></label>
<label><span class="step-head"><span class="step-num">5</span>Engine / Trim</span><select id="fw-sel-engine" disabled><option value="">Select engine…</option></select></label>
</div>
<div class="fw-actions" style="margin-bottom:0"><button type="button" id="fw-sel-add" class="btn-primary" disabled>Add Vehicle to Comparison</button><span class="muted" style="font-size:12px">Populated from engine-accepted configurations with explicit market pricing</span></div>
</div>
<div class="fw-grid">
<label>Keyword filter<input id="fw-q" placeholder="make, model, variant…"></label>
<label>Make<select id="fw-make"><option value="">All</option></select></label>
<label>Powertrain<select id="fw-powertrain"><option value="">All</option></select></label>
</div>
<div class="fw-actions"><button type="button" id="fw-search">Search</button><span id="fw-count" class="muted">0 / ${FW_MAX_COMPARE} selected</span><button type="button" id="fw-clear" disabled>Clear selection</button></div>
<div id="fw-selection" class="fw-chips" aria-label="Selected configurations"></div>
<ul id="fw-results" class="fw-results" aria-label="Search results"></ul>
`}

<div class="fw-actions no-print"><button type="button" id="fw-calc"${single ? " disabled" : ""}>Calculate</button><button type="button" id="fw-print" disabled>Print A4 report</button><a class="btn-hero-secondary" href="/?lang=${encodeURIComponent(locale)}">Change vehicle</a><span id="fw-status" class="fw-status" role="status"></span></div>

<section id="fw-output" aria-label="${single ? "Ownership cost breakdown" : "Comparison results"}">${single ? "<p>Configure your ownership assumptions and calculate the cost of this vehicle.</p>" : renderFwComparisonTable([], { market: "AT", years: 5 }, null, false)}</section>
</main>
<script>window.FW_SINGLE_MODE = ${single ? 'true' : 'false'};</script><script type="module">${FW_CLIENT_SCRIPT}</script>
</body></html>`;
}
