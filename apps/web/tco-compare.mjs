// Browser-safe pure helpers for the interactive EV operating & tax cost comparator.
// No Node-only imports: this module is also served verbatim to the browser.

export const TCO_BASELINE_ANNUAL_KM = 15000;
export const TCO_MIN_ANNUAL_KM = 1000;
export const TCO_MAX_ANNUAL_KM = 100000;
export const TCO_MAX_COMPARE = 3;
export const TCO_MILEAGE_PRESETS = [10000, 15000, 20000];
export const SUPPORTED_TCO_MARKETS = Object.freeze(["AT", "DE"]);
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

const REQUIRED_TCO_COST_FIELDS = [
  "energy_5y_eur",
  "tyres_5y_eur",
  "motor_tax_horizon_eur",
  "maintenance_5y_eur",
  "insurance_5y_eur",
  "inspection_5y_eur",
];

export function scaleTcoScenarioByMileage(scenario, annualKm = TCO_BASELINE_ANNUAL_KM) {
  requireMarket(scenario?.market);
  // Fail closed: a missing/NaN/non-numeric cost field must never surface as a
  // NaN price in the comparator, on the baseline path either.
  for (const field of REQUIRED_TCO_COST_FIELDS) {
    if (!Number.isFinite(scenario?.[field])) {
      throw new Error(`TCO scenario ${scenario?.config_id ?? "(unknown config_id)"} has missing or non-finite ${field}: ${JSON.stringify(scenario?.[field])}; refusing to compute costs`);
    }
  }
  const km = validAnnualKm(annualKm);
  if (km === TCO_BASELINE_ANNUAL_KM) {
    return {
      ...scenario,
      annual_km: km,
      isUserAssumption: false,
      provenanceBadge: `${scenario.country_pack_status} (${scenario.country_pack})`,
    };
  }
  // Energy and tyres scale with distance: the engine computes both linear in
  // km (wh/km * km and km / interval * cost), so the same ratio applies.
  // Motor tax, maintenance, insurance and inspection stay (per year/interval).
  const ratio = km / TCO_BASELINE_ANNUAL_KM;
  const energy = round2(scenario.energy_5y_eur * ratio);
  const tyres = round2(scenario.tyres_5y_eur * ratio);
  const operating = round2(
    scenario.motor_tax_horizon_eur + energy +
    scenario.maintenance_5y_eur + scenario.insurance_5y_eur +
    tyres + scenario.inspection_5y_eur
  );
  return {
    ...scenario,
    annual_km: km,
    energy_5y_eur: energy,
    tyres_5y_eur: tyres,
    operating_5y_excl_list_eur: operating,
    total_5y_eur: operating,
    monthly_eur: round2(operating / 60),
    isUserAssumption: true,
    provenanceBadge: `USER_ASSUMPTION (energy and tyres scaled to ${km} km/yr; draft statutory pack)`,
  };
}

export function buildTcoComparison(scenarios, selectedIds, annualKm = TCO_BASELINE_ANNUAL_KM) {
  const km = validAnnualKm(annualKm);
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
  const scaled = picked.map(s => scaleTcoScenarioByMileage(s, km));
  const cheapest = scaled.length ? scaled.reduce((a, b) => (b.monthly_eur < a.monthly_eur ? b : a)) : null;
  const rows = scaled.map(row => ({
    ...row,
    deltaMonthlyEur: cheapest ? round2(row.monthly_eur - cheapest.monthly_eur) : 0,
    delta5yEur: cheapest ? round2(row.total_5y_eur - cheapest.total_5y_eur) : 0,
    isLowestMonthly: cheapest ? row.monthly_eur === cheapest.monthly_eur : false,
  }));
  return {
    annualKm: km,
    isUserAssumption: km !== TCO_BASELINE_ANNUAL_KM,
    rows,
    ambiguousIds,
    summary: {
      count: rows.length,
      annualKm: km,
      isUserAssumption: km !== TCO_BASELINE_ANNUAL_KM,
      costScope: COST_SCOPE_NOTE,
      ambiguousIds,
      cheapestConfigId: cheapest?.config_id ?? null,
      cheapestLabel: cheapest?.label ?? null,
      cheapestMonthlyEur: cheapest?.monthly_eur ?? null,
      cheapestTotal5yEur: cheapest?.total_5y_eur ?? null,
    },
  };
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
    const opsOther = round2(row.maintenance_5y_eur + row.insurance_5y_eur + row.tyres_5y_eur + row.inspection_5y_eur);
    const badge = row.isUserAssumption
      ? `<span class="badge-assumption" title="${escapeHtml(row.provenanceBadge)}">USER_ASSUMPTION</span>`
      : `<span class="badge-baseline">${escapeHtml(row.provenanceBadge)}</span>`;
    const delta = row.isLowestMonthly
      ? `<span class="best">Best monthly (Op.+Tax)</span>`
      : `+${money(row.deltaMonthlyEur)}/mo · +${money(row.delta5yEur)} 5y`;
    return `<tr><td>${escapeHtml(row.label)}<br>${badge}</td><td>${escapeHtml(row.market)}</td><td class="num">${money(row.list_price_eur)}</td><td class="num">${money(row.motor_tax_horizon_eur)}</td><td class="num">${money(row.energy_5y_eur)}</td><td class="num">${money(opsOther)}</td><td class="num"><strong>${money(row.total_5y_eur)}</strong></td><td class="num">${money(row.monthly_eur)}</td><td class="num">${delta}</td></tr>`;
  }).join("");
  const assumptionNote = comparison.isUserAssumption
    ? `<p class="note">USER_ASSUMPTION: energy and tyres scaled to ${comparison.annualKm.toLocaleString("en-US")} km/yr; statutory motor tax and NoVA left untouched. Not a statutory engine result.</p>`
    : "";
  return `${ambiguousNote}${assumptionNote}<p class="muted">${summary.count} vehicle${summary.count === 1 ? "" : "s"} · ${comparison.annualKm.toLocaleString("en-US")} km/yr · Lowest monthly operating + tax: ${escapeHtml(summary.cheapestLabel)} (${money(summary.cheapestMonthlyEur)}/mo) · Scope: ${escapeHtml(COST_SCOPE_NOTE)}</p><div class="table-scroll" style="overflow-x:auto"><table class="tco-table"><thead><tr><th>Vehicle</th><th>Market</th><th class="num">List Price (Ref.)</th><th class="num">5y Tax</th><th class="num">5y Energy</th><th class="num">Maint/Ins/Tyres/Insp</th><th class="num">5y Op. + Tax (excl. dep./fin.)</th><th class="num">Monthly Op. + Tax</th><th class="num">Delta vs Best</th></tr></thead><tbody>${body}</tbody></table></div>`;
}
