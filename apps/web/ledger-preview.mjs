import http from "node:http";
import { readFile } from "node:fs/promises";
import { pathToFileURL } from "node:url";
import { loadInventory, filterRows, sortRows, CATALOGUE_SORT_KEYS, lookupExactNationalCode, ROOT } from "./ledger-data.mjs";
import { COST_SCOPE_NOTE, buildTcoComparison, renderComparatorHtml, renderMileageButtons, renderMarketFilterButtons, renderTariffControls, scenarioKey } from "./tco-compare.mjs";
const escape = input => String(input ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const option = (value, selected, label = value) => `<option value="${escape(value)}"${value === selected ? " selected" : ""}>${escape(label)}</option>`;
const availableBrandLogos = new Set("abarth alfa-romeo alpine audi bmw byd chery citroen cupra dacia dongfeng ds-automobiles exeed fiat firefly ford forthing forthing-dfm gac geely honda hyundai jaecoo jeep kgm kia lancia land-rover leapmotor lotus maxus mazda mercedes-benz mg mini mitsubishi nio nissan omoda opel peugeot polestar porsche renault rimac rolls-royce seat skoda smart suzuki tesla toyota volkswagen volvo xpeng".split(" "));
const makeLogoSlug = make => {
  const slug = String(make ?? "").toLowerCase().replace(/&/g, "and").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
  return availableBrandLogos.has(slug) ? slug : null;
};
const brandLogoHtml = make => {
  const slug = makeLogoSlug(make);
  return slug ? `<img src="/brand-logos/${slug}.png" alt="" width="20" height="20" loading="lazy" style="width:20px;height:20px;object-fit:contain;vertical-align:middle" onerror="this.hidden=true">` : "";
};
const brandNameHtml = make => `<span style="display:inline-flex;align-items:center;gap:5px">${brandLogoHtml(make)}${escape(make)}</span>`;
const vehicleNameHtml = (make, label) => {
  const name = String(make ?? "");
  const full = String(label ?? "");
  return full.startsWith(name) ? `${brandNameHtml(name)}${escape(full.slice(name.length))}` : `${brandLogoHtml(name)}${escape(full)}`;
};
const css = `*{box-sizing:border-box}body{margin:0;background:#f4f7f6;color:#172623;font:15px/1.5 system-ui,sans-serif}header{background:#142323;color:#fff;padding:18px max(20px,calc((100vw - 1220px)/2));display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}.brand{font-size:20px;font-weight:700}.tagline{font-size:13px;color:#b8d4cc}main{max-width:1220px;margin:auto;padding:24px 20px 60px}h1{font-size:clamp(26px,4vw,38px);margin:0 0 8px}p{margin:0 0 12px}.muted{color:#536762}.pills{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0}.pill{display:inline-block;padding:6px 12px;border-radius:999px;background:#fff;border:1px solid #b6cac3;text-decoration:none;font-size:13px;font-weight:600;color:#172623}.pill.active{background:#142323;border-color:#142323;color:#fff}.filters{display:grid;grid-template-columns:2fr 1fr 1fr 1fr 1fr 1fr 1fr auto;gap:10px;padding:16px;background:white;border:1px solid #d5e0dc;border-radius:12px;margin:16px 0}label{display:grid;gap:5px;font-weight:600;font-size:13px;min-width:0}input,select,button{font:inherit;border:1px solid #b6cac3;border-radius:6px;padding:9px;min-width:0;width:100%;background:#fff;color:#172623}button{background:#48b395;cursor:pointer;font-weight:700;align-self:end}a{color:#1b6a58}.tco-panel{background:#fff;border:1px solid #d5e0dc;border-radius:12px;padding:16px;margin:18px 0}.tco-panel summary{cursor:pointer;font-weight:700;font-size:16px}.tco-table{width:100%;border-collapse:collapse;margin-top:12px;font-size:13px}.tco-table th,.tco-table td{padding:8px 10px;border-bottom:1px solid #e6eeec;text-align:left}.tco-table th.num,.tco-table td.num{text-align:right}.make{margin:28px 0 8px;font-size:23px;border-bottom:2px solid #d5e0dc;padding-bottom:4px}.model-head{margin:16px 0 6px;font-size:16px;color:#245247}details.card{background:#fff;border:1px solid #d5e0dc;border-radius:8px;margin:7px 0;overflow:hidden}details.card>summary{cursor:pointer;padding:12px 15px;display:grid;grid-template-columns:minmax(0,1.4fr) minmax(0,1fr);gap:10px}summary::-webkit-details-marker{display:none}details.card>summary strong::before{content:"+ ";color:#287961}details.card[open]>summary strong::before{content:"− "}summary span{font-size:13px;color:#536762}.details{border-top:1px solid #e0e9e5;padding:12px 16px;display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px}dt{font-size:12px;color:#536762}dd{margin:0;font-weight:600;overflow-wrap:anywhere}.audit{border-top:1px dashed #d5e0dc;background:#f8fbfa;padding:8px 16px;font-size:12px;color:#536762}.audit summary{cursor:pointer;font-weight:600}.audit dl{margin:8px 0 0;display:grid;gap:6px}.audit dt{font-size:11px;color:#536762}.audit dd{font-weight:500}.note{padding:10px 12px;border-left:3px solid #48b395;background:#e8f4ef}.result{margin:16px 0;font-weight:650}.comparator h2{margin:0 0 6px;font-size:18px}.km-buttons{display:flex;gap:8px;margin:10px 0;flex-wrap:wrap}.km-btn,.mkt-btn{width:auto;padding:7px 14px;border-radius:999px;background:#fff;font-weight:600;font-size:13px}.km-btn.active,.mkt-btn.active{background:#142323;color:#fff;border-color:#142323}.is-hidden-market{display:none}.cmp-mkt{display:inline-flex;align-items:center;gap:2px;margin-right:6px;font-size:12px;font-weight:600;color:#245247}.badge-assumption{display:inline-block;background:#8a4b00;color:#fff;border-radius:4px;padding:1px 6px;font-size:11px;font-weight:700}.badge-baseline{display:inline-block;background:#e8f4ef;color:#245247;border-radius:4px;padding:1px 6px;font-size:11px;font-weight:600}.cmp-toggle{width:auto;margin-right:6px}.best{color:#1b6a58;font-weight:700}.table-scroll{overflow-x:auto;max-width:100%}a:focus-visible,button:focus-visible,input:focus-visible,select:focus-visible,summary:focus-visible{outline:3px solid #1b6a58;outline-offset:2px}.empty-state{background:#fff;border:1px solid #d5e0dc;border-radius:12px;padding:20px;margin:16px 0}.empty-state h2{margin:0 0 8px;font-size:20px}.empty-state ul{margin:0 0 14px;padding-left:20px}.reset-filters{display:inline-block;font-weight:700;padding:8px 14px;border:1px solid #1b6a58;border-radius:6px;text-decoration:none}.cost-bar{display:flex;width:100%;max-width:260px;height:12px;border:1px solid #172623;border-radius:3px;overflow:hidden;margin-top:6px;background:#fff}.cb-seg{display:block;height:100%;print-color-adjust:exact;-webkit-print-color-adjust:exact}.cb-tax{background:#8a4b00}.cb-energy{background:#1b6a58}.cb-tyres{background:#34558b}.cb-other{background:#7d938c}.cb-legend{display:flex;flex-wrap:wrap;gap:12px;font-size:12px;margin:8px 0 0}.cb-key{display:inline-block;width:10px;height:10px;border:1px solid #172623;margin-right:4px;vertical-align:-1px}.tariff-controls{display:flex;gap:8px;align-items:end;flex-wrap:wrap;margin:10px 0}.tariff-btn{width:auto;padding:7px 14px;border-radius:999px;background:#fff;font-weight:600;font-size:13px}.tariff-btn.active{background:#142323;color:#fff;border-color:#142323}.tariff-custom{max-width:170px}.clear-selection{width:auto;background:#fff;border:1px solid #1b6a58;color:#1b6a58;padding:7px 14px;border-radius:999px;font-weight:600;font-size:13px}.clear-selection:disabled{opacity:.5;cursor:default}.pagination{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin:14px 0;font-weight:600}.pagination a{padding:6px 12px;border:1px solid #1b6a58;border-radius:6px;text-decoration:none}.pagination .disabled{padding:6px 12px;border:1px solid #d5e0dc;border-radius:6px;color:#7d938c}.pagination .current{padding:6px 0}.badge{display:inline-block;padding:2px 8px;border-radius:999px;font-size:11px;font-weight:700;background:#e8f4ef;color:#14532d;border:1px solid #9fc9b8}.badge.warn{background:#fff7e6;color:#7c4a00;border-color:#e3c07a}.badge.blocked{background:#fdecec;color:#7a1f1f;border-color:#e5a3a3}.badge.research{background:#eef1f5;color:#334155;border-color:#b6c2d2}.ledger-group{background:#fff;border:1px solid #d5e0dc;border-radius:12px;padding:14px 16px;margin:14px 0}.ledger-group h2{margin:0 0 4px;font-size:19px}.ledger-pairs{display:grid;grid-template-columns:repeat(auto-fit,minmax(290px,1fr));gap:10px;margin-top:10px}.ledger-pair{border:1px solid #d5e0dc;border-radius:8px;padding:10px 12px;background:#fbfdfc}.ledger-pair h3{margin:2px 0 8px;font-size:15px}.ledger-form{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;background:#fff;border:1px solid #d5e0dc;border-radius:12px;padding:14px;margin:14px 0}.ledger-form label{display:grid;gap:5px;font-weight:600;font-size:13px}.calc-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:10px}.calc-grid label{display:grid;gap:5px;font-weight:600;font-size:13px}.calc-actions{display:flex;gap:10px;flex-wrap:wrap;margin-top:12px}.calc-actions button{width:auto}.blocked-note{background:#fdecec;border-left:3px solid #b42318;padding:10px 12px}.calc-error{background:#fdecec;border-left:3px solid #b42318;padding:10px 12px;font-weight:600}.compare-vehicle{display:flex;flex-wrap:wrap;gap:10px;align-items:end;border:1px solid #d5e0dc;border-radius:8px;padding:8px 10px;margin:8px 0;background:#fbfdfc}.compare-vehicle label{display:grid;gap:4px;font-size:12px;font-weight:600}.compare-vehicle input,.compare-vehicle select{width:auto}@media(max-width:980px){.filters{grid-template-columns:1fr 1fr}}@media(max-width:768px){.filters{grid-template-columns:1fr}.km-buttons{flex-direction:column;align-items:stretch}.km-btn{width:100%}.mkt-btn{width:100%}main{padding:16px 12px 48px}.pills{gap:6px}.pill{font-size:12px;padding:5px 10px}}@media(max-width:700px){.filters{grid-template-columns:1fr}details.card>summary{grid-template-columns:1fr;gap:3px}.details{grid-template-columns:1fr 1fr}}@media print{.no-print,.cmp-toggle{display:none!important}body{background:#fff;color:#000}header{background:#fff;color:#000;padding:10px 0}.tagline{color:#333}main{max-width:none;padding:0}a{color:#000;text-decoration:none}.tco-panel,details.card{border:1px solid #999;break-inside:avoid}.table-scroll{overflow:visible}.tco-table{font-size:11px}.note{border-left:3px solid #000;background:#fff}.badge-assumption{background:#fff;color:#000;border:1px solid #000}.badge-baseline{background:#fff;color:#000;border:1px solid #666}.cost-bar{border:1px solid #000;background:#fff}.cb-seg{border:1px solid #000}.cb-key{border:1px solid #000}.cb-legend{color:#000}}`;

function buildUrl(paramsObj) {
  const sp = new URLSearchParams();
  for (const [k, v] of Object.entries(paramsObj)) {
    if (v) sp.set(k, v);
  }
  const qs = sp.toString();
  return qs ? `/?${qs}` : "/";
}

function renderCardCompareControls(row) {
  const scenarios = Array.isArray(row.tcoScenarios) ? row.tcoScenarios : (row.tcoScenario ? [row.tcoScenario] : []);
  if (!scenarios.length) return "";
  if (scenarios.length === 1) {
    const key = scenarioKey(scenarios[0]);
    return `<input type="checkbox" class="cmp-toggle" data-config-id="${escape(row.id)}" data-scenario-key="${escape(key)}" aria-label="Compare ${escape(row.name)} (${escape(scenarios[0].market)})">`;
  }
  return scenarios.map(sc => {
    const key = scenarioKey(sc);
    return `<span class="cmp-mkt no-print"><input type="checkbox" class="cmp-toggle" data-config-id="${escape(row.id)}" data-scenario-key="${escape(key)}" aria-label="Compare ${escape(row.name)} (${escape(sc.market)})">${escape(sc.market)}</span>`;
  }).join("");
}

export function renderTcoScenariosPanel(scenarios, isOpen, activeMarket = "") {
  if (!scenarios?.length) return "";
  const normMarket = String(activeMarket ?? "").trim().toUpperCase();
  const familyCount = new Set(scenarios.map(s => `${s.make ?? ""} ${s.model ?? ""}`.trim())).size;
  const body = scenarios.map((s, idx) => {
    const opsOther = (s.maintenance_5y_eur + s.insurance_5y_eur + s.tyres_5y_eur + s.inspection_5y_eur).toFixed(2);
    const hiddenCls = normMarket && String(s.market ?? "").toUpperCase() !== normMarket ? ` class="is-hidden-market"` : "";
    return `<tr${hiddenCls} data-market="${escape(s.market)}"><td class="no-print"><input type="checkbox" class="cmp-toggle" data-config-id="${escape(s.config_id)}" data-scenario-key="${escape(scenarioKey(s))}" aria-label="Compare ${escape(s.label)} (${escape(s.market)})"></td><td>${idx + 1}</td><td>${escape(s.market)}</td><td><a href="${buildUrl({ q: s.config_id })}">${vehicleNameHtml(s.make, s.label)}</a></td><td class="num">€${Number(s.list_price_eur).toLocaleString("en-US")}</td><td class="num">€${Number(s.motor_tax_horizon_eur).toFixed(2)}</td><td class="num">€${Number(s.energy_5y_eur).toFixed(2)}</td><td class="num">€${Number(opsOther).toLocaleString("en-US")}</td><td class="num"><strong>€${Number(s.total_5y_eur).toLocaleString("en-US")}</strong></td><td class="num">€${Number(s.monthly_eur).toFixed(2)}</td><td>${escape(s.consumption_basis)} (${escape(s.consumption_kwh_100km)})</td><td>${escape(s.country_pack)}</td></tr>`;
  }).join("");
  return `<details class="tco-panel"${isOpen ? " open" : ""}><summary>First ${scenarios.length} Evidence-Supported European EV Operating &amp; Tax Cost Scenarios across ${familyCount} Model Families (${escape(COST_SCOPE_NOTE)} · AT &amp; DE draft statutory packs, 5y / 15,000 km yr)</summary><p class="muted" style="margin-top:8px">Calculated dynamically by <code>scripts/tco_engine.py</code> with <code>scenario_registration_date=2026-01-15</code>. Scope: <strong>${escape(COST_SCOPE_NOTE)}</strong> — vehicle purchase price, depreciation, and financing are excluded, so this is not a complete ownership TCO figure. Filter by explicit market (AT or DE) or tick up to 3 checkboxes to compare operating + tax costs below.</p><div class="km-buttons no-print" id="tco-market-filter" role="group" aria-label="TCO scenario market filter">${renderMarketFilterButtons(normMarket, scenarios)}</div><div class="table-scroll" style="overflow-x:auto"><table class="tco-table"><thead><tr><th class="no-print">Compare</th><th>#</th><th>Market</th><th>Configuration</th><th class="num">List Price (Ref.)</th><th class="num">5y Tax</th><th class="num">5y Energy</th><th class="num">Maint/Ins/Tyre/Insp</th><th class="num">5y Op. + Tax (excl. dep./fin.)</th><th class="num">Monthly Op. + Tax</th><th>Energy Basis</th><th>Pack</th></tr></thead><tbody>${body}</tbody></table></div></details>`;
}

// Inline browser module: no backticks or ${} inside so it embeds safely in the page template.
const comparatorClientScript = `
import { buildTcoComparison, parseFilterHash, parseTcoMarketHash, parseTcoTariffHash, serializeFilterHash, renderComparatorHtml, renderMileageButtons, renderMarketFilterButtons } from "/tco-compare.mjs";
const scenarios = JSON.parse(document.getElementById("tco-scenario-data").textContent);
const form = document.querySelector("form.filters");
const panel = document.getElementById("tco-comparator-body");
const mileageWrap = document.getElementById("tco-mileage");
const marketWrap = document.getElementById("tco-market-filter");
const tariffWrap = document.getElementById("tco-tariff");
const clearBtn = document.getElementById("tco-clear-selection");
const validKm = n => Number.isFinite(n) && n >= 1000 && n <= 100000 ? n : 15000;
const validTariff = t => Number.isFinite(t) && t > 0 ? t : null;
let selected = [];
let km = 15000;
let activeMarket = "";
let tariff = null;
const formState = () => ({
  q: form.elements.q.value.trim(),
  make: form.elements.make.value,
  segment: form.elements.segment.value,
  powertrain: form.elements.powertrain.value,
  tcoFilter: form.elements.tco.value
});
const writeHash = () => {
  let hash = serializeFilterHash(Object.assign(formState(), { compare: selected.join(","), km: String(km) }));
  if (activeMarket) hash = (hash ? hash + "&" : "#") + "tcoMarket=" + encodeURIComponent(activeMarket);
  if (tariff !== null) hash = (hash ? hash + "&" : "#") + "tariff=" + encodeURIComponent(String(tariff));
  history.replaceState(null, "", location.pathname + location.search + hash);
};
const boxKey = box => box.dataset.scenarioKey || box.dataset.configId;
const syncToggles = () => {
  for (const box of document.querySelectorAll(".cmp-toggle")) {
    const id = boxKey(box);
    box.checked = selected.includes(id);
    box.disabled = !box.checked && selected.length >= 3;
  }
  if (clearBtn) clearBtn.disabled = selected.length === 0;
};
const syncTariffControls = () => {
  if (!tariffWrap) return;
  for (const btn of tariffWrap.querySelectorAll(".tariff-btn")) {
    const value = btn.dataset.tariff ? validTariff(Number(btn.dataset.tariff)) : null;
    const active = value === tariff;
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-pressed", String(active));
  }
  const input = tariffWrap.querySelector("#tco-tariff-input");
  if (input && document.activeElement !== input) {
    input.value = tariff === null ? "" : String(tariff);
    input.removeAttribute("aria-invalid");
  }
};
const syncMarketRows = () => {
  if (marketWrap) marketWrap.innerHTML = renderMarketFilterButtons(activeMarket, scenarios);
  for (const tr of document.querySelectorAll("tr[data-market]")) {
    const hide = Boolean(activeMarket && tr.dataset.market !== activeMarket);
    tr.classList.toggle("is-hidden-market", hide);
  }
};
const render = () => {
  mileageWrap.innerHTML = renderMileageButtons(km);
  panel.innerHTML = renderComparatorHtml(buildTcoComparison(scenarios, selected, km, tariff));
  syncMarketRows();
  syncTariffControls();
  syncToggles();
};
const applyHash = () => {
  const state = parseFilterHash(location.hash);
  const params = new URLSearchParams(location.search);
  const pick = (key, param) => state[key] || params.get(param) || "";
  form.elements.q.value = pick("q", "q");
  form.elements.make.value = pick("make", "make");
  form.elements.segment.value = pick("segment", "segment");
  form.elements.powertrain.value = pick("powertrain", "powertrain");
  form.elements.tco.value = pick("tcoFilter", "tco");
  selected = state.compare ? state.compare.split(",").filter(Boolean).slice(0, 3) : [];
  km = validKm(Number(state.km));
  activeMarket = parseTcoMarketHash(location.hash);
  tariff = parseTcoTariffHash(location.hash);
  render();
};
document.addEventListener("change", e => {
  const box = e.target.closest(".cmp-toggle");
  if (!box) return;
  const id = boxKey(box);
  if (box.checked) { if (selected.length < 3 && !selected.includes(id)) selected.push(id); }
  else selected = selected.filter(x => x !== id);
  render(); writeHash();
});
mileageWrap.addEventListener("click", e => {
  const btn = e.target.closest(".km-btn");
  if (!btn) return;
  km = validKm(Number(btn.dataset.km));
  render(); writeHash();
});
if (marketWrap) {
  marketWrap.addEventListener("click", e => {
    const btn = e.target.closest(".mkt-btn");
    if (!btn) return;
    activeMarket = btn.dataset.market || "";
    syncMarketRows();
    writeHash();
  });
}
if (tariffWrap) {
  tariffWrap.addEventListener("click", e => {
    const btn = e.target.closest(".tariff-btn");
    if (!btn) return;
    tariff = btn.dataset.tariff ? validTariff(Number(btn.dataset.tariff)) : null;
    render(); writeHash();
  });
  tariffWrap.addEventListener("change", e => {
    if (e.target.id !== "tco-tariff-input") return;
    const raw = e.target.value.trim();
    tariff = raw === "" ? null : validTariff(Number(raw));
    if (raw !== "" && tariff === null) e.target.setAttribute("aria-invalid", "true");
    else e.target.removeAttribute("aria-invalid");
    render(); writeHash();
  });
}
if (clearBtn) {
  clearBtn.addEventListener("click", () => {
    selected = [];
    for (const box of document.querySelectorAll(".cmp-toggle")) box.checked = false;
    render(); writeHash();
  });
}
form.addEventListener("submit", () => writeHash());
window.addEventListener("hashchange", applyHash);
const resetLink = document.getElementById("reset-filters");
if (resetLink) resetLink.addEventListener("click", e => { e.preventDefault(); location.assign(location.pathname); });
window.addEventListener("beforeprint", () => { for (const d of document.querySelectorAll("details.tco-panel")) d.open = true; });
applyHash();
`;

function renderComparatorSection(scenarios) {
  if (!scenarios?.length) return "";
  const json = JSON.stringify(scenarios).replace(/</g, "\\u003c");
  return `<section class="tco-panel comparator" id="tco-comparator" role="region" aria-label="Side-by-Side EV Operating & Tax Cost Comparator"><h2>Side-by-Side EV Operating &amp; Tax Cost Comparator</h2><p class="muted">Compare up to 3 scenario-verified EVs on 5-year operating + statutory tax costs only (energy, motor tax, maintenance, insurance, tyres, inspection). Purchase price, depreciation, and financing are excluded — not a complete ownership TCO figure. Mileage presets scale energy and tyres; any mileage other than 15,000 km/yr or a custom electricity tariff is flagged USER_ASSUMPTION.</p><div class="km-buttons no-print" id="tco-mileage" role="group" aria-label="Annual mileage presets">${renderMileageButtons(15000)}</div><div class="tariff-controls no-print" id="tco-tariff" role="group" aria-label="Electricity tariff adjustment">${renderTariffControls(null)}</div><div class="no-print"><button type="button" id="tco-clear-selection" class="clear-selection" disabled>Clear selection</button></div><div id="tco-comparator-body">${renderComparatorHtml(buildTcoComparison(scenarios, [], 15000))}</div></section><script type="application/json" id="tco-scenario-data">${json}</script><script type="module">${comparatorClientScript}</script>`;
}

function renderCatalogueCard(row, open) {
  return `<details class="card" data-entry-id="${escape(row.id)}"${open ? " open" : ""}><summary><strong>${renderCardCompareControls(row)}${vehicleNameHtml(row.make, row.name)}</strong><span>${escape(row.status)}</span></summary><dl class="details">${row.fields.length ? row.fields.map(([label, value]) => `<div><dt>${escape(label)}</dt><dd>${escape(value)}</dd></div>`).join("") : "<div><dt>Specifications</dt><dd>Not available in this record</dd></div>"}</dl>${row.auditFields?.length ? `<details class="audit"><summary>Provenance, conflicts &amp; safeguards (${row.auditFields.length})</summary><dl>${row.auditFields.map(([label, value]) => `<div><dt>${escape(label)}</dt><dd>${escape(value)}</dd></div>`).join("")}</dl></details>` : ""}</details>`;
}

const LEDGER_API_URL = (process.env.DACH012_API_URL || "http://127.0.0.1:3212").replace(/\/+$/, "");
const AVAILABILITY_LABELS = {
  available_existing: ["Ownership available", ""],
  customer_acquisition_price_required: ["Customer acquisition price required", " warn"],
  customer_resale_value_required: ["Customer resale value required", " warn"],
  customer_acquisition_and_resale_required: ["Customer acquisition + resale required", " warn"],
  not_available: ["Research only — missing technical information", " research"],
};
const fmtMoney = value => value === null || value === undefined || value === ""
  ? "—" : "€" + Number(value).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const fmtDate = pair => {
  if (!pair.price_date) return "date unknown";
  return pair.price_date_precision === "MONTH" ? `${pair.price_date} (month precision)` : String(pair.price_date);
};

function pairBadges(pair) {
  const badges = [];
  badges.push(pair.operating_available
    ? `<span class="badge">Operating calculation available</span>`
    : `<span class="badge research">Research only</span>`);
  const [label, cls] = AVAILABILITY_LABELS[pair.ownership_availability] || [String(pair.ownership_availability || ""), ""];
  if (label) badges.push(`<span class="badge${cls}">${escape(label)}</span>`);
  if (pair.historical) badges.push(`<span class="badge warn">Historical price</span>`);
  if (pair.consumption_basis === "measured_real_world") badges.push(`<span class="badge">Measured consumption</span>`);
  if (pair.consumption_basis === "wltp_combined_fallback") badges.push(`<span class="badge warn">WLTP fallback</span>`);
  return badges.join(" ");
}

function renderLedgerPair(pair, url) {
  const calcParams = new URLSearchParams(url.searchParams);
  calcParams.set("calc", pair.key);
  const calcHref = `/ledger?${calcParams.toString()}`;
  const fields = [
    ["Market", pair.market], ["ca_id", pair.ca_id], ["config_id", pair.config_id],
    ["Powertrain", pair.powertrain], ["Drivetrain", pair.drivetrain],
    ["Battery", pair.battery_kwh ? `${pair.battery_kwh} kWh (${escape(pair.battery_basis || "basis unspecified")})` : null],
    ["Ledger price", `${fmtMoney(pair.price_eur)} · ${escape(pair.source_market || "")} · ${escape(pair.price_origin || "")}`],
    ["Price date", fmtDate(pair)],
    ["Consumption basis", pair.consumption_basis],
    ["Missing technical information", pair.missing_fields?.length ? pair.missing_fields.join(", ") : null],
  ].filter(([, v]) => v !== null && v !== undefined && v !== "");
  return `<article class="ledger-pair" data-pair-key="${escape(pair.key)}">
    <h3>${escape(pair.market)} — ${escape(pair.variant || pair.model || "")} ${pair.historical ? `<span class="badge warn">Historical</span>` : ""}</h3>
    <p>${pairBadges(pair)}</p>
    <dl class="details">${fields.map(([k, v]) => `<div><dt>${escape(k)}</dt><dd>${escape(v)}</dd></div>`).join("")}</dl>
    <p><label><input type="checkbox" class="ledger-compare-toggle" data-pair-key="${escape(pair.key)}"
      data-label="${escape(`${pair.make || ""} ${pair.model || ""} (${pair.market})`)}"
      data-price="${escape(pair.price_eur ?? "")}" ${pair.operating_available ? "" : "disabled"} style="width:auto">
      Compare ${escape(pair.market)}</label>
    <a href="${escape(calcHref)}">Calculate ${escape(pair.market)} →</a></p>
  </article>`;
}

function renderCalcPanel(pair) {
  const warnings = [];
  if (pair.historical) warnings.push("Historical price: current ownership requires an explicit customer acquisition price; the historical price is never promoted to a current offer.");
  if (pair.ownership_availability === "customer_resale_value_required") warnings.push("German ownership requires a customer resale value, or choose a labelled hypothetical 30/40/50% residual scenario (not a market forecast).");
  if (pair.ownership_availability === "customer_acquisition_price_required") warnings.push("Austrian ownership for this foreign-reference pair requires an explicit Austrian customer acquisition price; the German reference price is never converted.");
  if (pair.ownership_availability === "customer_acquisition_and_resale_required") warnings.push("Current German ownership requires both a customer acquisition price and a resale basis.");
  if (pair.ownership_availability === "available_existing") warnings.push("Austrian ownership is available; without a resale value the existing labelled AT depreciation assumption is used.");
  if (!pair.operating_available) warnings.push("Research-only pair: calculation will be refused by the API with the missing-information reasons.");
  return `<section class="tco-panel" id="calculator" aria-label="Live calculation">
    <h2>Live calculation — ${escape(pair.make || "")} ${escape(pair.model || "")} (${escape(pair.market)})</h2>
    <p>${pairBadges(pair)}</p>
    <p class="muted">Ledger price ${fmtMoney(pair.price_eur)} · source market ${escape(pair.source_market || "—")} · ${escape(pair.price_origin || "")} · ${escape(fmtDate(pair))}.
    Every figure below is calculated fresh by the Python engine when you press Calculate; nothing is precomputed in the browser.</p>
    ${warnings.map(w => `<p class="note">${escape(w)}</p>`).join("")}
    <form id="calc-form" data-pair-key="${escape(pair.key)}" onsubmit="return false">
      <div class="calc-grid">
        <label>Annual kilometres<input id="calc-annual-km" type="number" min="1" step="1" value="15000"></label>
        <label>Ownership duration (years)<input id="calc-years" type="number" min="1" max="50" step="1" value="5"></label>
        <label>Ownership start<input id="calc-start" type="date" value="2026-12-16"></label>
        <label>Electricity tariff (€/kWh)<input id="calc-tariff" type="number" min="0" step="0.01" value="0.30"></label>
        <label>Customer acquisition price (€, optional)<input id="calc-customer-acquisition" type="number" min="0" step="0.01" placeholder="only if required above"></label>
        <label>Customer resale value (€, optional)<input id="calc-customer-resale" type="number" min="0" step="0.01" placeholder="DE ownership / AT override"></label>
        <label>Hypothetical residual scenario<select id="calc-residual-pct"><option value="">none</option><option value="30">30% (hypothetical)</option><option value="40">40% (hypothetical)</option><option value="50">50% (hypothetical)</option></select></label>
      </div>
      <div class="calc-actions">
        <button type="button" id="calc-operating">Calculate operating</button>
        <button type="button" id="calc-ownership">Calculate ownership</button>
      </div>
    </form>
    <p id="calc-error" class="calc-error" role="alert" hidden></p>
    <div id="calc-results" aria-live="polite"></div>
  </section>`;
}

export function renderLedgerPage(payload, url, calcPairOverride = null) {
  const pairs = payload.pairs || [];
  const counts = payload.counts || {};
  const facets = payload.facets || {};
  const get = name => url.searchParams.get(name) || "";
  const market = get("market"), make = get("make"), model = get("model"), variant = get("variant");
  const drivetrain = get("drivetrain"), availability = get("availability"), priceClass = get("price_class");
  const calcKey = get("calc");
  const calcPair = calcPairOverride || pairs.find(p => p.key === calcKey) || null;
  const makes = facets.makes?.length ? facets.makes : [...new Set(pairs.map(p => p.make).filter(Boolean))].sort();
  const drivetrains = facets.drivetrains?.length ? facets.drivetrains : [...new Set(pairs.map(p => p.drivetrain).filter(Boolean))].sort();
  const groups = new Map();
  for (const pair of pairs) {
    if (!groups.has(pair.ca_id)) groups.set(pair.ca_id, { ca_id: pair.ca_id, make: pair.make, model: pair.model, pairs: [] });
    groups.get(pair.ca_id).pairs.push(pair);
  }
  const groupHtml = [...groups.values()].map(group => `
    <section class="ledger-group" data-ca-id="${escape(group.ca_id)}">
      <h2>${escape(group.make || "")} ${escape(group.model || "")} <small class="muted">ca_id ${escape(group.ca_id)}</small></h2>
      <div class="ledger-pairs">${group.pairs.map(p => renderLedgerPair(p, url)).join("")}</div>
    </section>`).join("");
  const empty = pairs.length ? "" : `<div class="empty-state" role="status"><h2>No matching ledger pairs</h2><p>No assessed pairs match the active filters.</p><a href="/ledger" class="reset-filters">Reset all filters</a></div>`;
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex,nofollow"><title>CarAutopsy — Live vehicle ledger</title><style>${css}</style></head><body>
  <header><span class="brand">CarAutopsy</span><span class="tagline">Live ledger · local owner research mode · freshly calculated by the Python engine</span></header>
  <main>
    <h1>Vehicle ledger</h1>
    <p class="muted">612 assessed configuration–market pairs from the consolidated ledger (AT ${counts.total_AT ?? 416} · DE ${counts.total_DE ?? 196} · ${counts.total_unique_ca_ids ?? 416} vehicle identities grouped by ca_id). Only ${counts.operating || 0} shown pairs are DACH-010-R1 operating candidates; the rest are research-only with their missing information shown. Draft packs, publishable=false, loopback only.</p>
    <form class="ledger-form no-print" id="ledger-filters" method="get" action="/ledger" aria-label="Ledger filters">
      <label>Market<select name="market"><option value="">AT + DE</option>${option("AT", market)}${option("DE", market)}</select></label>
      <label>Manufacturer<select name="make"><option value="">All manufacturers</option>${makes.map(m => option(m, make)).join("")}</select></label>
      <label>Model<input name="model" value="${escape(model)}" placeholder="e.g. Model 3"></label>
      <label>Variant<input name="variant" value="${escape(variant)}" placeholder="variant text"></label>
      <label>Drivetrain<select name="drivetrain"><option value="">All drivetrains</option>${drivetrains.map(d => option(d, drivetrain)).join("")}</select></label>
      <label>Battery min (kWh)<input name="battery_min" type="number" min="0" step="0.1" value="${escape(get("battery_min"))}"></label>
      <label>Price min (€)<input name="price_min" type="number" min="0" step="1" value="${escape(get("price_min"))}"></label>
      <label>Price max (€)<input name="price_max" type="number" min="0" step="1" value="${escape(get("price_max"))}"></label>
      <label>Calculation availability<select name="availability">
        <option value="">All</option>${option("operating", availability, "Operating available")}${option("ownership", availability, "Ownership available (existing)")}${option("customer_price", availability, "Customer acquisition price required")}${option("customer_resale", availability, "Customer resale required")}${option("historical", availability, "Historical price")}${option("research_only", availability, "Research only")}${option("missing_info", availability, "Missing technical information")}</select></label>
      <label>Price kind<select name="price_class"><option value="">New + historical</option>${option("new", priceClass, "New (current)")}${option("historical", priceClass, "Historical")}</select></label>
      <label>Text search<input name="q" value="${escape(get("q"))}" placeholder="make, model, config_id, ca_id…"></label>
      <button type="submit">Apply filters</button>
      <a href="/ledger" class="reset-filters">Reset filters</a>
    </form>
    <p class="result" id="ledger-count" role="status">${counts.pairs ?? pairs.length} matching pairs · ${counts.groups_unique_ca_ids ?? groups.size} vehicles · AT ${counts.AT ?? 0} · DE ${counts.DE ?? 0} · ${counts.operating ?? 0} operating candidates</p>
    ${calcPair ? renderCalcPanel(calcPair) : ""}
    <section class="tco-panel comparator" id="ledger-compare" aria-label="Vehicle comparison">
      <h2>Compare 2–6 vehicles</h2>
      <p class="muted">Tick “Compare” on operating-eligible pairs above. Common mileage, duration and tariff apply to all; acquisition and resale assumptions stay per vehicle. Incomplete ownership is never ranked as cheaper.</p>
      <div class="calc-grid">
        <label>Common annual km<input id="cmp-annual-km" type="number" min="1" step="1" value="15000"></label>
        <label>Common years<input id="cmp-years" type="number" min="1" max="50" step="1" value="5"></label>
        <label>Common tariff (€/kWh)<input id="cmp-tariff" type="number" min="0" step="0.01" value="0.30"></label>
        <label>Common start<input id="cmp-start" type="date" value="2026-12-16"></label>
      </div>
      <div id="compare-vehicle-inputs"></div>
      <p><button type="button" id="compare-run">Compare selected (API)</button> <span id="compare-status" class="muted"></span></p>
      <p id="compare-error" class="calc-error" role="alert" hidden></p>
      <div id="compare-results" aria-live="polite"></div>
    </section>
    ${groupHtml}${empty}
  </main>
  <script type="module" src="/ledger-client.mjs"></script>
  </body></html>`;
}

async function fetchLedgerJson(pathname, options = {}) {
  const res = await fetch(`${LEDGER_API_URL}${pathname}`, options);
  const text = await res.text();
  let data = null;
  try { data = JSON.parse(text); } catch { data = { error: { code: "BAD_API_RESPONSE", message: text.slice(0, 200) } }; }
  return { status: res.status, data };
}

const CATALOGUE_PAGE_SIZE = 120;

export function page(data, url) {
  const q = url.searchParams.get("q") ?? "";
  const make = url.searchParams.get("make") ?? "";
  const category = url.searchParams.get("category") ?? "";
  const segment = url.searchParams.get("segment") ?? "";
  const tcoFilter = url.searchParams.get("tco") ?? "";
  const powertrain = url.searchParams.get("powertrain") ?? "";
  const sortRaw = url.searchParams.get("sort") ?? "";
  const sort = CATALOGUE_SORT_KEYS.includes(sortRaw) ? sortRaw : "default";
  const pageRaw = url.searchParams.get("page");

  const makes = [...new Set(data.rows.map(row => row.make))].sort((a, b) => a.localeCompare(b));
  const powertrains = [...new Set(data.rows.map(row => row.powertrain).filter(Boolean))].sort();
  const codeLookup = q.trim() ? lookupExactNationalCode(q, ROOT, data.ownerInternal) : { unmatchedRows: [] };
  const extraUnmatched = codeLookup.unmatchedRows.filter(row =>
    (!make || row.make === make) &&
    (!category || row.category === category) &&
    (!segment || row.segment === segment) &&
    (!powertrain || row.powertrain === powertrain) &&
    !tcoFilter
  );
  const categories = [...new Set([...data.rows.map(row => row.category), ...codeLookup.unmatchedRows.map(row => row.category)])].sort();
  const segments = [...new Set(data.rows.map(row => row.segment).filter(Boolean))].sort();
  const rows = [...filterRows(data.rows, q, make, category, segment, tcoFilter, powertrain), ...extraUnmatched];
  const sorted = sortRows(rows, sort);

  // Pagination applies only to the unfiltered catalogue: any narrowing filter
  // (q/make/category/segment/tco/powertrain) keeps the full result set on one
  // page so filtered views and their tests stay exhaustive.
  const narrowingFilter = Boolean(q || make || category || segment || tcoFilter || powertrain);
  const paginate = !narrowingFilter && (sorted.length > CATALOGUE_PAGE_SIZE || pageRaw !== null);
  const totalPages = Math.max(1, Math.ceil(sorted.length / CATALOGUE_PAGE_SIZE));
  const pageNum = paginate ? Math.min(Math.max(1, Number.parseInt(pageRaw ?? "1", 10) || 1), totalPages) : 1;
  const visible = paginate ? sorted.slice((pageNum - 1) * CATALOGUE_PAGE_SIZE, pageNum * CATALOGUE_PAGE_SIZE) : sorted;
  const openCards = rows.length <= 25;

  let sections;
  if (sort !== "default") {
    // A global sort renders a flat list so the ordering is truly catalogue-wide
    // (null prices/power last) instead of being regrouped under make headings.
    sections = visible.map(row => renderCatalogueCard(row, openCards)).join("");
  } else {
    const groupedByMake = new Map();
    for (const row of visible) {
      if (!groupedByMake.has(row.make)) groupedByMake.set(row.make, new Map());
      const byModel = groupedByMake.get(row.make);
      const modKey = row.model || row.name;
      if (!byModel.has(modKey)) byModel.set(modKey, []);
      byModel.get(modKey).push(row);
    }
    sections = [...groupedByMake].map(([brand, byModel]) => {
      const brandTotal = [...byModel.values()].reduce((acc, arr) => acc + arr.length, 0);
      const modelBlocks = [...byModel].map(([modName, items]) => {
        const cards = items.map(row => renderCatalogueCard(row, openCards)).join("");
        return `<h3 class="model-head">${escape(modName)} <small class="muted">(${items.length})</small></h3>${cards}`;
      }).join("");
      return `<section><h2 class="make">${brandNameHtml(brand)} <small class="muted">(${brandTotal})</small></h2>${modelBlocks}</section>`;
    }).join("");
  }

  const filterActive = narrowingFilter || sort !== "default";
  const resetLink = filterActive && rows.length ? ` <a href="/" id="reset-filters" class="reset-filters no-print">Reset filters</a>` : "";
  const rangeStart = (pageNum - 1) * CATALOGUE_PAGE_SIZE + 1;
  const showing = paginate && sorted.length ? ` · Showing ${rangeStart}–${rangeStart + visible.length - 1} of ${sorted.length}` : "";
  const pageUrl = n => buildUrl({ sort: sort !== "default" ? sort : "", page: n > 1 ? String(n) : "" });
  const pagination = paginate && totalPages > 1
    ? `<nav class="pagination no-print" aria-label="Catalogue pagination">${pageNum > 1 ? `<a href="${pageUrl(pageNum - 1)}" rel="prev">← Prev</a>` : `<span class="disabled" aria-disabled="true">← Prev</span>`}<span class="current">Page ${pageNum} of ${totalPages}</span>${pageNum < totalPages ? `<a href="${pageUrl(pageNum + 1)}" rel="next">Next →</a>` : `<span class="disabled" aria-disabled="true">Next →</span>`}</nav>`
    : "";

  const c = data.counts;
  const segCounts = c.segments ?? {};
  const scopeNote = data.ownerInternal
    ? "Local owner-internal preview (includes LOCAL_ONLY receipts, CH/EU #314, DE #315/#316 staged SQLite lookup; do not publish externally)."
    : "Sanitized PUBLIC_ONLY export: S024 retracted issues, D-02 quarantined values, LOCAL_ONLY records, and non-allowlisted restricted national codes are excluded.";

  const quickPills = [
    ["All Records", buildUrl({}), !make && !segment && !tcoFilter && !q],
    [`European Commercial (${segCounts["European commercial"] ?? "—"})`, buildUrl({ segment: "European commercial" }), segment === "European commercial"],
    [`Historical Research (${segCounts["Historical research"] ?? "—"})`, buildUrl({ segment: "Historical research" }), segment === "Historical research"],
    [`Non-European Research (${segCounts["Non-European research"] ?? "—"})`, buildUrl({ segment: "Non-European research" }), segment === "Non-European research"],
    [`${c.tco_scenario_count ?? "UNKNOWN"} EV Op. + Tax Scenarios`, buildUrl({ tco: "scenario" }), tcoFilter === "scenario"],
    [`TCO Ready (${c.tco_ready_count ?? 0})`, buildUrl({ tco: "ready", segment: "European commercial" }), tcoFilter === "ready"],
    ["Tesla", buildUrl({ make: "Tesla", segment: "European commercial" }), make === "Tesla", "Tesla"],
    ["BYD", buildUrl({ make: "BYD", segment: "European commercial" }), make === "BYD", "BYD"],
    ["XPeng", buildUrl({ make: "XPeng", segment: "European commercial" }), make === "XPeng", "XPeng"],
    ["EXEED (CN)", buildUrl({ make: "EXEED", segment: "Non-European research" }), make === "EXEED", "EXEED"],
  ].map(([label, href, active, pillMake]) => `<a class="pill${active ? " active" : ""}" href="${href}" role="button" aria-pressed="${active}">${pillMake ? `${brandLogoHtml(pillMake)}${escape(label)}` : escape(label)}</a>`).join("");

  const tcoFilterLabels = { scenario: "EV operating + tax scenarios", ready: "TCO Ready (AT / DE)", "near-ready": "Near TCO-Ready", missing: "EU missing statutory fields", research: "Research Only (not TCO-ready)" };
  const activeFilters = [
    ["Search", q], ["Make", make], ["Segment", segment], ["Powertrain", powertrain],
    ["TCO readiness", tcoFilter ? tcoFilterLabels[tcoFilter] ?? tcoFilter : ""], ["Record type", category],
  ].filter(([, value]) => value);
  const emptyState = `<div class="empty-state" role="status"><h2>No matching vehicles</h2><p>${activeFilters.length ? "No records match the active filters:" : "No records are available in this view."}</p>${activeFilters.length ? `<ul>${activeFilters.map(([name, value]) => `<li><strong>${escape(name)}:</strong> ${name === "Make" ? brandNameHtml(value) : escape(value)}</li>`).join("")}</ul>` : ""}<a href="/" id="reset-filters" class="reset-filters">Reset all filters</a></div>`;

  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex,nofollow"><title>CarAutopsy — Consolidated vehicle database</title><style>${css}</style></head><body><header><span class="brand">CarAutopsy</span><span class="tagline">Evidence-Backed European Vehicle Inventory &amp; TCO Readiness</span></header><main><h1>Consolidated vehicle database</h1><p class="muted">Backed by consolidated inventory across MOTOR ATLAS, canonical catalogue, approximate candidates, ${c.nexus_eligible_issues} eligible NEXUS issues, and ${(c.sqlite_table_counts?.identifier_observations ?? 0).toLocaleString("en-US")} staged national/EU identifier observations.</p><p class="note">Missing fields are never invented or coerced to zero. European commercial stock is separated from Historical and Non-European research records. ${scopeNote}</p><nav class="pills no-print" aria-label="Quick filters">${quickPills}</nav><form class="filters no-print" action="/" method="get" aria-label="Inventory filters"><label>Search / Code<input name="q" value="${escape(q)}" placeholder="Tesla, XPeng, AXK103, 1CO101, TSN:ABK…"></label><label>Segment<select name="segment"><option value="">All segments</option>${segments.map(x => option(x, segment)).join("")}</select></label><label>Manufacturer<select name="make"><option value="">All manufacturers</option>${makes.map(x => option(x, make)).join("")}</select></label><label>Powertrain<select name="powertrain"><option value="">All powertrains</option>${powertrains.map(x => option(x, powertrain)).join("")}</select></label><label>TCO Readiness<select name="tco"><option value="">All readiness</option>${option("scenario", tcoFilter, `${c.tco_scenario_count ?? "UNKNOWN"} EV Operating & Tax Scenarios`)}${option("ready", tcoFilter, "TCO Ready (AT / DE)")}${option("near-ready", tcoFilter, `Near TCO-Ready (${c.tco_near_ready_count ?? 0})`)}${option("missing", tcoFilter, "EU Missing Statutory Fields")}${option("research", tcoFilter, "Research Only (not TCO-ready)")}</select></label><label>Record type<select name="category"><option value="">All record types</option>${categories.map(x => option(x, category)).join("")}</select></label><label>Sort<select name="sort">${option("default", sort, "Default (make & model)")}${option("price_asc", sort, "Price (low to high)")}${option("power_desc", sort, "Power (high to low)")}${option("completeness_desc", sort, "Field coverage (high to low)")}</select></label><button type="submit">Apply</button></form><p class="muted">${c.distinct_manufacturers} manufacturers · ${c.unique_configurations} configurations (avg field coverage ${c.average_completeness_score}%) · ${c.configs_with_price} with price · ${c.configs_with_power} with power · ${c.configs_with_battery} with battery · ${c.tco_ready_count ?? 0} statutory TCO-ready (${c.tco_near_ready_count ?? 0} near-ready) · FIRST100 families: ${c.first100_families_with_configs ?? "UNKNOWN"} of ${c.first100_families_total ?? "UNKNOWN"} populated, ${c.family_gaps ?? "UNKNOWN"} unpopulated gaps</p>${renderTcoScenariosPanel(data.tcoScenarios, tcoFilter === "scenario")}${renderComparatorSection(data.tcoScenarios)}<p class="result">${rows.length} matching records${showing}${resetLink}</p><section id="catalogue" role="region" aria-label="Vehicle catalogue">${sections || emptyState}</section>${pagination}</main></body></html>`;
}

const isMain = process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href;
if (isMain) {
  const args = process.argv.slice(2);
  const portIndex = args.findIndex(a => a === "--port" || a === "-p");
  const port = portIndex < 0 ? 3199 : Number(args[portIndex + 1]);
  if (!Number.isInteger(port) || port < 1 || port > 65535) throw Error("Invalid port");
  const server = http.createServer(async (req, res) => {
    res.setHeader("Cache-Control", "no-store");
    res.setHeader("X-Content-Type-Options", "nosniff");
    res.setHeader("Content-Security-Policy", "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; script-src 'self' 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'");
    const url = new URL(req.url ?? "/", "http://127.0.0.1");
    if (url.pathname === "/ledger") {
      // Live ledger page: allow same-origin fetch to the proxied Python API.
      res.setHeader("Content-Security-Policy", "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; script-src 'self' 'unsafe-inline'; connect-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'");
    }
    const isCalculatePost = req.method === "POST" && url.pathname === "/api/ledger/calculate";
    if (req.method !== "GET" && req.method !== "HEAD" && !isCalculatePost) { res.writeHead(405, { Allow: "GET, HEAD, POST" }); res.end(); return; }
    if (url.pathname === "/ledger-client.mjs") {
      res.setHeader("Content-Type", "text/javascript; charset=utf-8");
      res.writeHead(200);
      res.end(req.method === "HEAD" ? "" : await readFile(new URL("./ledger-client.mjs", import.meta.url), "utf8"));
      return;
    }
    if (url.pathname.startsWith("/api/ledger/")) {
      try {
        let apiPath = url.pathname + url.search;
        let fetchOptions = { method: req.method, headers: { "Content-Type": "application/json" } };
        if (isCalculatePost) {
          const chunks = [];
          let total = 0;
          for await (const chunk of req) {
            total += chunk.length;
            if (total > 64000) { res.writeHead(413, { "Content-Type": "application/json" }); res.end(JSON.stringify({ error: { code: "INVALID_BODY", message: "request body too large" } })); return; }
            chunks.push(chunk);
          }
          fetchOptions.body = Buffer.concat(chunks).toString("utf8");
        }
        const upstream = await fetch(`${LEDGER_API_URL}${apiPath}`, fetchOptions);
        const body = await upstream.text();
        res.writeHead(upstream.status, { "Content-Type": "application/json; charset=utf-8" });
        res.end(req.method === "HEAD" ? "" : body);
      } catch {
        res.writeHead(502, { "Content-Type": "application/json; charset=utf-8" });
        res.end(JSON.stringify({ error: { code: "API_UNAVAILABLE", message: "live ledger API unavailable; start both services with npm run live" }, publishable: false }));
      }
      return;
    }
    if (url.pathname === "/ledger") {
      res.setHeader("Content-Type", "text/html; charset=utf-8");
      try {
        const filterParams = new URLSearchParams(url.searchParams);
        const calcKey = filterParams.get("calc") || "";
        filterParams.delete("calc");
        const qs = filterParams.toString();
        const { status, data } = await fetchLedgerJson(`/api/ledger/pairs${qs ? `?${qs}` : ""}`);
        if (status !== 200 || !data || !Array.isArray(data.pairs)) {
          const message = data?.error?.message || "live ledger API returned an error";
          res.writeHead(status === 404 ? 404 : 503);
          res.end(req.method === "HEAD" ? "" : `<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Live ledger unavailable</title></head><body><h1>Live ledger unavailable</h1><p>${escape(message)}</p><p>Start both services with <code>npm run live</code> in apps/web, then reload this page.</p></body></html>`);
          return;
        }
        let calcPair = null;
        if (calcKey && !data.pairs.some(p => p.key === calcKey)) {
          const all = await fetchLedgerJson("/api/ledger/pairs");
          if (all.status === 200 && Array.isArray(all.data.pairs)) {
            calcPair = all.data.pairs.find(p => p.key === calcKey) || null;
          }
        }
        res.writeHead(200);
        res.end(req.method === "HEAD" ? "" : renderLedgerPage(data, url, calcPair));
      } catch {
        res.writeHead(503);
        res.end(req.method === "HEAD" ? "" : "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\"><title>Live ledger unavailable</title></head><body><h1>Live ledger unavailable</h1><p>Start both services with <code>npm run live</code> in apps/web, then reload this page.</p></body></html>");
      }
      return;
    }
    if (url.pathname === "/favicon.ico") { res.writeHead(204); res.end(); return; }
    if (url.pathname === "/tco-compare.mjs") {
      res.setHeader("Content-Type", "text/javascript; charset=utf-8");
      res.writeHead(200);
      res.end(req.method === "HEAD" ? "" : await readFile(new URL("./tco-compare.mjs", import.meta.url), "utf8"));
      return;
    }
    const logoMatch = url.pathname.match(/^\/brand-logos\/([a-z0-9-]+)\.png$/);
    if (logoMatch && availableBrandLogos.has(logoMatch[1])) {
      try {
        const image = await readFile(new URL(`./public/brand-logos/${logoMatch[1]}.png`, import.meta.url));
        res.setHeader("Content-Type", "image/png");
        res.writeHead(200);
        res.end(req.method === "HEAD" ? "" : image);
      } catch {
        res.writeHead(404);
        res.end();
      }
      return;
    }
    if (url.pathname !== "/") { res.writeHead(302, { Location: "/" }); res.end(); return; }
    res.setHeader("Content-Type", "text/html; charset=utf-8");
    try { const data = await loadInventory(); res.end(req.method === "HEAD" ? "" : page(data, url)); }
    catch (error) { console.error("Inventory load failed:", error); res.statusCode = 503; res.end("<!doctype html><h1>Vehicle inventory could not be loaded</h1><p>Check the local terminal for the missing or invalid source file.</p>"); }
  });
  server.on("error", error => { console.error(error.message); process.exitCode = 1; });
  server.listen(port, "127.0.0.1", () => console.log("CarAutopsy inventory: http://127.0.0.1:" + port + "/"));
}
