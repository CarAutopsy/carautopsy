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

const REQUIRED_TCO_COST_FIELDS = [
  "energy_5y_eur",
  "tyres_5y_eur",
  "motor_tax_horizon_eur",
  "maintenance_5y_eur",
  "insurance_5y_eur",
  "inspection_5y_eur",
];

export function resolveTariffEurPerKwh(value) {
  const num = typeof value === "string" && value.trim() !== "" ? Number(value.trim()) : value;
  return typeof num === "number" && Number.isFinite(num) && num > 0 ? num : null;
}

const sumOperating = (tax, energy, maintenance, insurance, tyres, inspection) =>
  round2(tax + energy + maintenance + insurance + tyres + inspection);

const costPerKm = (operating, km) => round2(operating / (km * 5));

export function scaleTcoScenario(scenario, { annualKm = TCO_BASELINE_ANNUAL_KM, tariffEurPerKwh = null } = {}) {
  const market = requireMarket(scenario?.market);
  // Fail closed: a missing/NaN/non-numeric cost field must never surface as a
  // NaN price in the comparator, on the baseline path either.
  for (const field of REQUIRED_TCO_COST_FIELDS) {
    if (!Number.isFinite(scenario?.[field])) {
      throw new Error(`TCO scenario ${scenario?.config_id ?? "(unknown config_id)"} has missing or non-finite ${field}: ${JSON.stringify(scenario?.[field])}; refusing to compute costs`);
    }
  }
  const km = validAnnualKm(annualKm);
  let scaled;
  if (km === TCO_BASELINE_ANNUAL_KM) {
    const operating = Number.isFinite(scenario.operating_5y_excl_list_eur)
      ? scenario.operating_5y_excl_list_eur
      : sumOperating(scenario.motor_tax_horizon_eur, scenario.energy_5y_eur, scenario.maintenance_5y_eur, scenario.insurance_5y_eur, scenario.tyres_5y_eur, scenario.inspection_5y_eur);
    scaled = {
      ...scenario,
      annual_km: km,
      cost_per_km_eur: costPerKm(operating, km),
      isUserAssumption: false,
      provenanceBadge: `${scenario.country_pack_status} (${scenario.country_pack})`,
    };
  } else {
    // Energy and tyres scale with distance: the engine computes both linear in
    // km (wh/km * km and km / interval * cost), so the same ratio applies.
    // Motor tax, maintenance, insurance and inspection stay (per year/interval).
    const ratio = km / TCO_BASELINE_ANNUAL_KM;
    const energy = round2(scenario.energy_5y_eur * ratio);
    const tyres = round2(scenario.tyres_5y_eur * ratio);
    const operating = sumOperating(scenario.motor_tax_horizon_eur, energy, scenario.maintenance_5y_eur, scenario.insurance_5y_eur, tyres, scenario.inspection_5y_eur);
    scaled = {
      ...scenario,
      annual_km: km,
      energy_5y_eur: energy,
      tyres_5y_eur: tyres,
      operating_5y_excl_list_eur: operating,
      total_5y_eur: operating,
      monthly_eur: round2(operating / 60),
      cost_per_km_eur: costPerKm(operating, km),
      isUserAssumption: true,
      provenanceBadge: `USER_ASSUMPTION (energy and tyres scaled to ${km} km/yr; draft statutory pack)`,
    };
  }
  const tariff = resolveTariffEurPerKwh(tariffEurPerKwh);
  if (tariff === null) return scaled;
  const baselineTariff = resolveTariffEurPerKwh(scenario.electricity_tariff_eur_kwh)
    ?? TCO_MARKET_DEFAULT_TARIFF_EUR_KWH[market] ?? null;
  // Fail closed: without a usable baseline tariff the custom tariff is ignored
  // rather than producing a NaN energy cost.
  if (baselineTariff === null || tariff === baselineTariff) return scaled;
  const energy = round2(scaled.energy_5y_eur * (tariff / baselineTariff));
  const operating = sumOperating(scaled.motor_tax_horizon_eur, energy, scaled.maintenance_5y_eur, scaled.insurance_5y_eur, scaled.tyres_5y_eur, scaled.inspection_5y_eur);
  const tariffText = value => `€${value.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 4 })}/kWh`;
  const parts = [];
  if (km !== TCO_BASELINE_ANNUAL_KM) parts.push(`energy and tyres scaled to ${km} km/yr`);
  parts.push(`electricity tariff ${tariffText(tariff)} vs baseline ${tariffText(baselineTariff)}`);
  return {
    ...scaled,
    energy_5y_eur: energy,
    operating_5y_excl_list_eur: operating,
    total_5y_eur: operating,
    monthly_eur: round2(operating / 60),
    cost_per_km_eur: costPerKm(operating, km),
    tariff_eur_kwh: tariff,
    baseline_tariff_eur_kwh: baselineTariff,
    isUserAssumption: true,
    provenanceBadge: `USER_ASSUMPTION (${parts.join("; ")}; draft statutory pack)`,
  };
}

export function scaleTcoScenarioByMileage(scenario, annualKm = TCO_BASELINE_ANNUAL_KM) {
  return scaleTcoScenario(scenario, { annualKm });
}

export function buildTcoComparison(scenarios, selectedIds, annualKm = TCO_BASELINE_ANNUAL_KM, tariffEurPerKwh = null) {
  const km = validAnnualKm(annualKm);
  const tariff = resolveTariffEurPerKwh(tariffEurPerKwh);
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
  const scaled = picked.map(s => scaleTcoScenario(s, { annualKm: km, tariffEurPerKwh: tariff }));
  const cheapest = scaled.length ? scaled.reduce((a, b) => (b.monthly_eur < a.monthly_eur ? b : a)) : null;
  const rows = scaled.map(row => ({
    ...row,
    deltaMonthlyEur: cheapest ? round2(row.monthly_eur - cheapest.monthly_eur) : 0,
    delta5yEur: cheapest ? round2(row.total_5y_eur - cheapest.total_5y_eur) : 0,
    isLowestMonthly: cheapest ? row.monthly_eur === cheapest.monthly_eur : false,
  }));
  const isUserAssumption = km !== TCO_BASELINE_ANNUAL_KM || rows.some(row => row.isUserAssumption);
  return {
    annualKm: km,
    tariffEurPerKwh: tariff,
    isUserAssumption,
    rows,
    ambiguousIds,
    summary: {
      count: rows.length,
      annualKm: km,
      tariffEurPerKwh: tariff,
      isUserAssumption,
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
  const availableBrandLogos = new Set("abarth alfa-romeo alpine audi bmw byd chery citroen cupra dacia dongfeng ds-automobiles exeed fiat firefly ford forthing forthing-dfm gac geely honda hyundai jaecoo jeep kgm kia lancia land-rover leapmotor lotus maxus mazda mercedes-benz mg mini mitsubishi nio nissan omoda opel peugeot polestar porsche renault rimac rolls-royce seat skoda smart suzuki tesla toyota volkswagen volvo xpeng".split(" "));
  const vehicleName = row => {
    const make = String(row.make ?? "");
    const slug = make.toLowerCase().replace(/&/g, "and").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
    const logo = availableBrandLogos.has(slug) ? `<img src="/brand-logos/${slug}.png" alt="" width="20" height="20" loading="lazy" style="width:20px;height:20px;object-fit:contain;vertical-align:middle" onerror="this.hidden=true">` : "";
    const label = String(row.label ?? "");
    return label.startsWith(make) ? `<span style="display:inline-flex;align-items:center;gap:5px">${logo}${escapeHtml(make)}</span>${escapeHtml(label.slice(make.length))}` : `${logo}${escapeHtml(label)}`;
  };
  const body = rows.map(row => {
    const opsOther = round2(row.maintenance_5y_eur + row.insurance_5y_eur + row.tyres_5y_eur + row.inspection_5y_eur);
    const badge = row.isUserAssumption
      ? `<span class="badge-assumption" title="${escapeHtml(row.provenanceBadge)}">USER_ASSUMPTION</span>`
      : `<span class="badge-baseline">${escapeHtml(row.provenanceBadge)}</span>`;
    const delta = row.isLowestMonthly
      ? `<span class="best">Best monthly (Op.+Tax)</span>`
      : `+${money(row.deltaMonthlyEur)}/mo · +${money(row.delta5yEur)} 5y`;
    return `<tr><td>${vehicleName(row)}<br>${badge}${renderCostBreakdownBar(row)}</td><td>${escapeHtml(row.market)}</td><td class="num">${money(row.list_price_eur)}</td><td class="num">${money(row.motor_tax_horizon_eur)}</td><td class="num">${money(row.energy_5y_eur)}</td><td class="num">${money(opsOther)}</td><td class="num"><strong>${money(row.total_5y_eur)}</strong></td><td class="num">${money(row.monthly_eur)}</td><td class="num">${money(row.cost_per_km_eur)}/km</td><td class="num">${delta}</td></tr>`;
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
  const cheapest = rows.find(row => row.isLowestMonthly);
  return `${ambiguousNote}${assumptionNote}<p class="muted">${summary.count} vehicle${summary.count === 1 ? "" : "s"} · ${comparison.annualKm.toLocaleString("en-US")} km/yr · Lowest monthly operating + tax: ${cheapest ? vehicleName(cheapest) : escapeHtml(summary.cheapestLabel)} (${money(summary.cheapestMonthlyEur)}/mo) · Scope: ${escapeHtml(COST_SCOPE_NOTE)}</p>${legend}<div class="table-scroll" style="overflow-x:auto"><table class="tco-table"><thead><tr><th>Vehicle</th><th>Market</th><th class="num">List Price (Ref.)</th><th class="num">5y Tax</th><th class="num">5y Energy</th><th class="num">Maint/Ins/Tyres/Insp</th><th class="num">5y Op. + Tax (excl. dep./fin.)</th><th class="num">Monthly Op. + Tax</th><th class="num">€/km</th><th class="num">Delta vs Best</th></tr></thead><tbody>${body}</tbody></table></div>`;
}
