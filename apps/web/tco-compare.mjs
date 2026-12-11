// Browser-safe pure helpers for the interactive EV operating & tax cost comparator.
// No Node-only imports: this module is also served verbatim to the browser.

export const TCO_BASELINE_ANNUAL_KM = 15000;
export const TCO_MIN_ANNUAL_KM = 1000;
export const TCO_MAX_ANNUAL_KM = 100000;
export const TCO_MAX_COMPARE = 3;
export const TCO_MILEAGE_PRESETS = [10000, 15000, 20000];
export const SUPPORTED_TCO_MARKETS = Object.freeze(["AT", "DE"]);
// Mirror of country-packs/<market>/defaults.yaml electricity.default_tariff_eur_kwh
// (browser-safe module: no YAML/Node imports allowed here).
export const TCO_MARKET_DEFAULT_TARIFF_EUR_KWH = Object.freeze({ AT: 0.35, DE: 0.3618 });
export const TCO_TARIFF_PRESETS = Object.freeze([0.3, 0.45]);
export const COST_SCOPE_NOTE = "5y operating + statutory tax only (excludes vehicle purchase price, depreciation, and financing)";

export function requireMarket(market) {
  const norm = typeof market === "string" ? market.trim().toUpperCase() : "";
  if (!SUPPORTED_TCO_MARKETS.includes(norm)) {
    throw new Error(`Missing or unsupported TCO market identity: ${JSON.stringify(market)} (expected one of ${SUPPORTED_TCO_MARKETS.join(", ")})`);
  }
  return norm;
}

export function scenarioKey(scenario) {
  const configId = typeof scenario?.config_id === "string" ? scenario.config_id.trim() : "";
  if (!configId) {
    throw new Error("Missing scenario config_id for TCO scenarioKey");
  }
  return `${configId}::${requireMarket(scenario?.market)}`;
}

export function filterTcoScenariosByMarket(scenarios, market = "") {
  const list = Array.isArray(scenarios) ? scenarios : [];
  for (const s of list) {
    requireMarket(s?.market);
  }
  const norm = typeof market === "string" ? market.trim() : "";
  if (!norm) return list;
  const validMarket = requireMarket(norm);
  return list.filter(s => requireMarket(s?.market) === validMarket);
}

const round2 = value => Math.round(value * 100) / 100;
const validAnnualKm = value =>
  typeof value === "number" && Number.isFinite(value) && value >= TCO_MIN_ANNUAL_KM && value <= TCO_MAX_ANNUAL_KM
    ? value
    : TCO_BASELINE_ANNUAL_KM;

export const escapeHtml = input => String(input ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));


export function resolveTariffEurPerKwh(value) {
  const num = typeof value === "string" && value.trim() !== "" ? Number(value.trim()) : value;
  return typeof num === "number" && Number.isFinite(num) && num > 0 ? num : null;
}

// Which stored scenarios the customer picked. Costs are the engine's job.
export function selectScenarios(scenarios, selectedIds) {
  const list = Array.isArray(scenarios) ? scenarios : [];
  for (const s of list) {
    scenarioKey(s);
  }
  const ids = Array.isArray(selectedIds) ? selectedIds : [];
  const picked = [];
  const ambiguousIds = [];
  for (const id of ids) {
    if (picked.length >= TCO_MAX_COMPARE) break;
    const token = typeof id === "string" ? id.trim() : "";
    if (!token) continue;
    let match = null;
    if (token.includes("::")) {
      const [cfgPart, marketPart] = token.split("::", 2);
      const validMarket = requireMarket(marketPart);
      const canonicalKey = `${cfgPart}::${validMarket}`;
      match = list.find(s => scenarioKey(s) === canonicalKey) ?? null;
    } else {
      const matches = list.filter(s => s?.config_id === token);
      if (matches.length === 1) {
        match = matches[0];
      } else if (matches.length > 1) {
        if (!ambiguousIds.includes(token)) ambiguousIds.push(token);
        continue;
      }
    }
    if (match && !picked.some(p => scenarioKey(p) === scenarioKey(match))) picked.push(match);
  }
  return { picked, ambiguousIds };
}

const HASH_KEYS = ["make", "segment", "powertrain", "tcoFilter", "q", "compare", "km"];

export function parseFilterHash(hashString) {
  const state = Object.fromEntries(HASH_KEYS.map(key => [key, ""]));
  if (typeof hashString !== "string") return state;
  const raw = hashString.startsWith("#") ? hashString.slice(1) : hashString;
  if (!raw) return state;
  const params = new URLSearchParams(raw);
  for (const key of HASH_KEYS) {
    const value = params.get(key);
    if (value !== null) state[key] = value.trim();
  }
  return state;
}

export function parseTcoMarketHash(hashString) {
  if (typeof hashString !== "string") return "";
  const raw = hashString.startsWith("#") ? hashString.slice(1) : hashString;
  const val = (new URLSearchParams(raw).get("tcoMarket") ?? "").trim().toUpperCase();
  return SUPPORTED_TCO_MARKETS.includes(val) ? val : "";
}

export function parseTcoTariffHash(hashString) {
  if (typeof hashString !== "string") return null;
  const raw = hashString.startsWith("#") ? hashString.slice(1) : hashString;
  return resolveTariffEurPerKwh(new URLSearchParams(raw).get("tariff"));
}

export function serializeFilterHash(state = {}) {
  const params = new URLSearchParams();
  for (const key of HASH_KEYS) {
    let value = state?.[key];
    if (Array.isArray(value)) value = value.join(",");
    value = value == null ? "" : String(value).trim();
    if (value) params.set(key, value);
  }
  const qs = params.toString();
  return qs ? `#${qs}` : "";
}

const money = value => `€${Number(value).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

export function renderMarketFilterButtons(activeMarket = "", scenarios = []) {
  const list = Array.isArray(scenarios) ? scenarios : [];
  const marketOf = s => String(s?.market ?? "").trim().toUpperCase();
  const atCount = list.filter(s => marketOf(s) === "AT").length;
  const deCount = list.filter(s => marketOf(s) === "DE").length;
  const norm = typeof activeMarket === "string" && activeMarket.trim() ? requireMarket(activeMarket) : "";
  const defs = [
    ["", `All (${list.length})`, "Show all EV operating & tax scenarios"],
    ["AT", `Austria (AT) (${atCount})`, "Filter EV operating & tax scenarios to Austria"],
    ["DE", `Germany (DE) (${deCount})`, "Filter EV operating & tax scenarios to Germany"],
  ];
  return defs.map(([code, label, aria]) => {
    const active = norm === code;
    return `<button type="button" class="mkt-btn${active ? " active" : ""}" data-market="${code}" aria-pressed="${active}" aria-label="${escapeHtml(aria)}">${escapeHtml(label)}</button>`;
  }).join("");
}

export function renderMileageButtons(annualKm = TCO_BASELINE_ANNUAL_KM) {
  const km = validAnnualKm(annualKm);
  return TCO_MILEAGE_PRESETS.map(preset =>
    `<button type="button" class="km-btn${preset === km ? " active" : ""}" data-km="${preset}" aria-pressed="${preset === km}" aria-label="Set annual mileage to ${preset.toLocaleString("en-US")} km per year${preset === TCO_BASELINE_ANNUAL_KM ? " (baseline)" : ""}">${preset.toLocaleString("en-US")} km/yr${preset === TCO_BASELINE_ANNUAL_KM ? " baseline" : ""}</button>`
  ).join("");
}

export function renderTariffControls(activeTariff = null) {
  const active = resolveTariffEurPerKwh(activeTariff);
  const pills = [[null, "Baseline tariff"], ...TCO_TARIFF_PRESETS.map(value => [value, `€${value.toFixed(2)}/kWh`])];
  const buttons = pills.map(([value, label]) => {
    const isActive = value === active;
    const aria = value === null
      ? "Use the scenario baseline electricity tariff"
      : `Set electricity tariff to €${value.toFixed(2)} per kWh`;
    return `<button type="button" class="tariff-btn${isActive ? " active" : ""}" data-tariff="${value === null ? "" : value}" aria-pressed="${isActive}" aria-label="${escapeHtml(aria)}">${escapeHtml(label)}</button>`;
  }).join("");
  return `${buttons}<label class="tariff-custom">Custom €/kWh<input type="number" id="tco-tariff-input" min="0.01" step="0.01" inputmode="decimal" placeholder="baseline" value="${active === null ? "" : active}" aria-label="Custom electricity tariff in euro per kWh (leave empty for baseline)"></label>`;
}

export function renderCostBreakdownBar(row) {
  const parts = [
    ["tax", "Tax", row.motor_tax_horizon_eur],
    ["energy", "Energy", row.energy_5y_eur],
    ["tyres", "Tyres", row.tyres_5y_eur],
    ["other", "Maintenance+Insurance+Inspection", round2(row.maintenance_5y_eur + row.insurance_5y_eur + row.inspection_5y_eur)],
  ];
  const total = round2(parts.reduce((acc, [, , value]) => acc + value, 0));
  const aria = `5-year cost breakdown: ${parts.map(([, label, value]) => `${label} ${money(value)}`).join(", ")} (total ${money(total)})`;
  const segments = parts.map(([key, label, value]) => {
    const pct = total > 0 ? (value / total * 100).toFixed(2) : "0.00";
    return `<span class="cb-seg cb-${key}" style="width:${pct}%" title="${escapeHtml(label)}: ${money(value)}" aria-hidden="true"></span>`;
  }).join("");
  return `<div class="cost-bar" role="img" aria-label="${escapeHtml(aria)}">${segments}</div>`;
}

export function renderComparatorHtml(comparison) {
  const rows = comparison?.rows ?? [];
  const ambiguousIds = comparison?.ambiguousIds ?? [];
  const ambiguousNote = ambiguousIds.length
    ? `<p class="note">Ambiguous bare selection skipped (${escapeHtml(ambiguousIds.join(", "))}): select an explicit Austria (AT) or Germany (DE) scenario checkbox.</p>`
    : "";
  if (!rows.length) {
    return `${ambiguousNote}<p class="muted">Select up to ${TCO_MAX_COMPARE} EVs (checkboxes in the scenario table or on scenario-verified vehicle cards) to compare 5-year operating + statutory tax costs (${escapeHtml(COST_SCOPE_NOTE)}).</p>`;
  }
  const summary = comparison.summary;
  const body = rows.map(row => {
    const opsOther = row.other_ops_5y_eur;
    const badge = row.isUserAssumption
      ? `<span class="badge-assumption" title="${escapeHtml(row.provenanceBadge)}">USER_ASSUMPTION</span>`
      : `<span class="badge-baseline">${escapeHtml(row.provenanceBadge)}</span>`;
    const delta = row.isLowestMonthly
      ? `<span class="best">Best monthly (Op.+Tax)</span>`
      : `+${money(row.deltaMonthlyEur)}/mo · +${money(row.delta5yEur)} 5y`;
    return `<tr><td>${escapeHtml(row.label)}<br>${badge}${renderCostBreakdownBar(row)}</td><td>${escapeHtml(row.market)}</td><td class="num">${money(row.list_price_eur)}</td><td class="num">${money(row.motor_tax_horizon_eur)}</td><td class="num">${money(row.energy_5y_eur)}</td><td class="num">${money(opsOther)}</td><td class="num"><strong>${money(row.total_5y_eur)}</strong></td><td class="num">${money(row.monthly_eur)}</td><td class="num">${money(row.cost_per_km_eur)}/km</td><td class="num">${delta}</td></tr>`;
  }).join("");
  const noteParts = [];
  if (comparison.annualKm !== TCO_BASELINE_ANNUAL_KM) {
    noteParts.push(`energy and tyres scaled to ${comparison.annualKm.toLocaleString("en-US")} km/yr`);
  }
  if (rows.some(row => row.tariff_eur_kwh != null)) {
    noteParts.push("electricity tariff adjusted from the scenario/market baseline (user assumption)");
  }
  const assumptionNote = comparison.isUserAssumption && noteParts.length
    ? `<p class="note">USER_ASSUMPTION: ${noteParts.join("; ")}; statutory motor tax and NoVA left untouched. Not a statutory engine result.</p>`
    : "";
  const legend = `<p class="cb-legend muted" aria-hidden="true"><span><span class="cb-key cb-tax"></span>Tax</span><span><span class="cb-key cb-energy"></span>Energy</span><span><span class="cb-key cb-tyres"></span>Tyres</span><span><span class="cb-key cb-other"></span>Maint/Ins/Insp</span></p>`;
  return `${ambiguousNote}${assumptionNote}<p class="muted">${summary.count} vehicle${summary.count === 1 ? "" : "s"} · ${comparison.annualKm.toLocaleString("en-US")} km/yr · Lowest monthly operating + tax: ${escapeHtml(summary.cheapestLabel)} (${money(summary.cheapestMonthlyEur)}/mo) · Scope: ${escapeHtml(COST_SCOPE_NOTE)}</p>${legend}<div class="table-scroll" style="overflow-x:auto"><table class="tco-table"><thead><tr><th>Vehicle</th><th>Market</th><th class="num">List Price (Ref.)</th><th class="num">5y Tax</th><th class="num">5y Energy</th><th class="num">Maint/Ins/Tyres/Insp</th><th class="num">5y Op. + Tax (excl. dep./fin.)</th><th class="num">Monthly Op. + Tax</th><th class="num">€/km</th><th class="num">Delta vs Best</th></tr></thead><tbody>${body}</tbody></table></div>`;
}
