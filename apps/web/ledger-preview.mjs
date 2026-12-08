import http from "node:http";
import { readFile } from "node:fs/promises";
import { pathToFileURL } from "node:url";
import { loadInventory, filterRows, sortRows, CATALOGUE_SORT_KEYS, lookupExactNationalCode, filterVisibleScenarios, ROOT } from "./ledger-data.mjs";
import { COST_SCOPE_NOTE, buildTcoComparison, renderComparatorHtml, renderMileageButtons, renderMarketFilterButtons, renderTariffControls, scenarioKey } from "./tco-compare.mjs";
import { renderWorkspacePage } from "./financial-workspace.mjs";

// Same-origin bridge to the authoritative Python engine. The workspace never
// calculates statutory/financial figures itself; it forwards to this service.
export const ENGINE_BASE = process.env.CARAUTOPSY_ENGINE_URL || "http://127.0.0.1:8000";

export function proxyEngine(req, res, url, engineBase = ENGINE_BASE) {
  let target;
  try {
    target = new URL(engineBase);
  } catch {
    res.writeHead(500, { "Content-Type": "application/json; charset=utf-8" });
    res.end(JSON.stringify({ error: "CARAUTOPSY_ENGINE_URL is not a valid URL" }));
    return;
  }
  const path = url.pathname.slice("/engine".length) + url.search;
  // The stdlib engine reads Content-Length only, so the body is buffered and
  // forwarded with an explicit length instead of chunked transfer-encoding.
  const chunks = [];
  let size = 0;
  let overflow = false;
  req.on("data", chunk => {
    size += chunk.length;
    if (size > 1_000_000) overflow = true;
    else chunks.push(chunk);
  });
  req.on("error", () => {
    if (!res.headersSent) res.writeHead(400, { "Content-Type": "application/json; charset=utf-8" });
    res.end(JSON.stringify({ error: "request body could not be read" }));
  });
  req.on("end", () => {
    if (overflow) {
      res.writeHead(413, { "Content-Type": "application/json; charset=utf-8" });
      res.end(JSON.stringify({ error: "request body too large" }));
      return;
    }
    const body = Buffer.concat(chunks);
    const headers = { Accept: "application/json" };
    if (req.method === "POST") {
      headers["Content-Type"] = "application/json";
      headers["Content-Length"] = String(body.length);
    }
    const upstream = http.request({
      hostname: target.hostname,
      port: target.port || 80,
      path,
      method: req.method,
      headers,
    }, up => {
      res.writeHead(up.statusCode ?? 502, { "Content-Type": up.headers["content-type"] ?? "application/json; charset=utf-8" });
      up.pipe(res);
    });
    upstream.on("error", () => {
      if (!res.headersSent) res.writeHead(502, { "Content-Type": "application/json; charset=utf-8" });
      res.end(JSON.stringify({ error: "engine unreachable: start the authoritative engine with python apps/api/engine_service.py (or set CARAUTOPSY_ENGINE_URL)" }));
    });
    upstream.end(req.method === "POST" ? body : undefined);
  });
}
const escape = input => String(input ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const option = (value, selected, label = value) => `<option value="${escape(value)}"${value === selected ? " selected" : ""}>${escape(label)}</option>`;
const css = `*{box-sizing:border-box}body{margin:0;background:#f4f7f6;color:#172623;font:15px/1.5 system-ui,sans-serif}header{background:#142323;color:#fff;padding:18px max(20px,calc((100vw - 1220px)/2));display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}.brand{font-size:20px;font-weight:700}.tagline{font-size:13px;color:#b8d4cc}main{max-width:1220px;margin:auto;padding:24px 20px 60px}h1{font-size:clamp(26px,4vw,38px);margin:0 0 8px}p{margin:0 0 12px}.muted{color:#536762}.pills{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0}.pill{display:inline-block;padding:6px 12px;border-radius:999px;background:#fff;border:1px solid #b6cac3;text-decoration:none;font-size:13px;font-weight:600;color:#172623}.pill.active{background:#142323;border-color:#142323;color:#fff}.filters{display:grid;grid-template-columns:2fr 1fr 1fr 1fr 1fr 1fr 1fr auto;gap:10px;padding:16px;background:white;border:1px solid #d5e0dc;border-radius:12px;margin:16px 0}label{display:grid;gap:5px;font-weight:600;font-size:13px;min-width:0}input,select,button{font:inherit;border:1px solid #b6cac3;border-radius:6px;padding:9px;min-width:0;width:100%;background:#fff;color:#172623}button{background:#48b395;cursor:pointer;font-weight:700;align-self:end}a{color:#1b6a58}.tco-panel{background:#fff;border:1px solid #d5e0dc;border-radius:12px;padding:16px;margin:18px 0}.tco-panel summary{cursor:pointer;font-weight:700;font-size:16px}.tco-table{width:100%;border-collapse:collapse;margin-top:12px;font-size:13px}.tco-table th,.tco-table td{padding:8px 10px;border-bottom:1px solid #e6eeec;text-align:left}.tco-table th.num,.tco-table td.num{text-align:right}.make{margin:28px 0 8px;font-size:23px;border-bottom:2px solid #d5e0dc;padding-bottom:4px}.model-head{margin:16px 0 6px;font-size:16px;color:#245247}details.card{background:#fff;border:1px solid #d5e0dc;border-radius:8px;margin:7px 0;overflow:hidden}details.card>summary{cursor:pointer;padding:12px 15px;display:grid;grid-template-columns:minmax(0,1.4fr) minmax(0,1fr);gap:10px}summary::-webkit-details-marker{display:none}details.card>summary strong::before{content:"+ ";color:#287961}details.card[open]>summary strong::before{content:"− "}summary span{font-size:13px;color:#536762}.details{border-top:1px solid #e0e9e5;padding:12px 16px;display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px}dt{font-size:12px;color:#536762}dd{margin:0;font-weight:600;overflow-wrap:anywhere}.audit{border-top:1px dashed #d5e0dc;background:#f8fbfa;padding:8px 16px;font-size:12px;color:#536762}.audit summary{cursor:pointer;font-weight:600}.audit dl{margin:8px 0 0;display:grid;gap:6px}.audit dt{font-size:11px;color:#536762}.audit dd{font-weight:500}.note{padding:10px 12px;border-left:3px solid #48b395;background:#e8f4ef}.result{margin:16px 0;font-weight:650}.comparator h2{margin:0 0 6px;font-size:18px}.km-buttons{display:flex;gap:8px;margin:10px 0;flex-wrap:wrap}.km-btn,.mkt-btn{width:auto;padding:7px 14px;border-radius:999px;background:#fff;font-weight:600;font-size:13px}.km-btn.active,.mkt-btn.active{background:#142323;color:#fff;border-color:#142323}.is-hidden-market{display:none}.cmp-mkt{display:inline-flex;align-items:center;gap:2px;margin-right:6px;font-size:12px;font-weight:600;color:#245247}.badge-assumption{display:inline-block;background:#8a4b00;color:#fff;border-radius:4px;padding:1px 6px;font-size:11px;font-weight:700}.badge-baseline{display:inline-block;background:#e8f4ef;color:#245247;border-radius:4px;padding:1px 6px;font-size:11px;font-weight:600}.cmp-toggle{width:auto;margin-right:6px}.best{color:#1b6a58;font-weight:700}.table-scroll{overflow-x:auto;max-width:100%}a:focus-visible,button:focus-visible,input:focus-visible,select:focus-visible,summary:focus-visible{outline:3px solid #1b6a58;outline-offset:2px}.empty-state{background:#fff;border:1px solid #d5e0dc;border-radius:12px;padding:20px;margin:16px 0}.empty-state h2{margin:0 0 8px;font-size:20px}.empty-state ul{margin:0 0 14px;padding-left:20px}.reset-filters{display:inline-block;font-weight:700;padding:8px 14px;border:1px solid #1b6a58;border-radius:6px;text-decoration:none}.cost-bar{display:flex;width:100%;max-width:260px;height:12px;border:1px solid #172623;border-radius:3px;overflow:hidden;margin-top:6px;background:#fff}.cb-seg{display:block;height:100%;print-color-adjust:exact;-webkit-print-color-adjust:exact}.cb-tax{background:#8a4b00}.cb-energy{background:#1b6a58}.cb-tyres{background:#34558b}.cb-other{background:#7d938c}.cb-legend{display:flex;flex-wrap:wrap;gap:12px;font-size:12px;margin:8px 0 0}.cb-key{display:inline-block;width:10px;height:10px;border:1px solid #172623;margin-right:4px;vertical-align:-1px}.tariff-controls{display:flex;gap:8px;align-items:end;flex-wrap:wrap;margin:10px 0}.tariff-btn{width:auto;padding:7px 14px;border-radius:999px;background:#fff;font-weight:600;font-size:13px}.tariff-btn.active{background:#142323;color:#fff;border-color:#142323}.tariff-custom{max-width:170px}.clear-selection{width:auto;background:#fff;border:1px solid #1b6a58;color:#1b6a58;padding:7px 14px;border-radius:999px;font-weight:600;font-size:13px}.clear-selection:disabled{opacity:.5;cursor:default}.pagination{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin:14px 0;font-weight:600}.pagination a{padding:6px 12px;border:1px solid #1b6a58;border-radius:6px;text-decoration:none}.pagination .disabled{padding:6px 12px;border:1px solid #d5e0dc;border-radius:6px;color:#7d938c}.pagination .current{padding:6px 0}@media(max-width:980px){.filters{grid-template-columns:1fr 1fr}}@media(max-width:768px){.filters{grid-template-columns:1fr}.km-buttons{flex-direction:column;align-items:stretch}.km-btn{width:100%}.mkt-btn{width:100%}main{padding:16px 12px 48px}.pills{gap:6px}.pill{font-size:12px;padding:5px 10px}}@media(max-width:700px){.filters{grid-template-columns:1fr}details.card>summary{grid-template-columns:1fr;gap:3px}.details{grid-template-columns:1fr 1fr}}@media print{.no-print,.cmp-toggle{display:none!important}body{background:#fff;color:#000}header{background:#fff;color:#000;padding:10px 0}.tagline{color:#333}main{max-width:none;padding:0}a{color:#000;text-decoration:none}.tco-panel,details.card{border:1px solid #999;break-inside:avoid}.table-scroll{overflow:visible}.tco-table{font-size:11px}.note{border-left:3px solid #000;background:#fff}.badge-assumption{background:#fff;color:#000;border:1px solid #000}.badge-baseline{background:#fff;color:#000;border:1px solid #666}.cost-bar{border:1px solid #000;background:#fff}.cb-seg{border:1px solid #000}.cb-key{border:1px solid #000}.cb-legend{color:#000}}`;

function buildUrl(paramsObj) {
  const sp = new URLSearchParams();
  for (const [k, v] of Object.entries(paramsObj)) {
    if (v) sp.set(k, v);
  }
  const qs = sp.toString();
  return qs ? `/?${qs}` : "/";
}

function renderCardCompareControls(row, ownerInternal = false) {
  const raw = Array.isArray(row.tcoScenarios) ? row.tcoScenarios : (row.tcoScenario ? [row.tcoScenario] : []);
  const scenarios = filterVisibleScenarios(raw, null, ownerInternal);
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

export function renderTcoScenariosPanel(scenarios, isOpen, activeMarket = "", ownerInternal = false) {
  const visibleScenarios = filterVisibleScenarios(scenarios, null, ownerInternal);
  if (!visibleScenarios.length) return "";
  const normMarket = String(activeMarket ?? "").trim().toUpperCase();
  const familyCount = new Set(visibleScenarios.map(s => `${s.make ?? ""} ${s.model ?? ""}`.trim())).size;
  const body = visibleScenarios.map((s, idx) => {
    const opsOther = (s.maintenance_5y_eur + s.insurance_5y_eur + s.tyres_5y_eur + s.inspection_5y_eur).toFixed(2);
    const hiddenCls = normMarket && String(s.market ?? "").toUpperCase() !== normMarket ? ` class="is-hidden-market"` : "";
    return `<tr${hiddenCls} data-market="${escape(s.market)}"><td class="no-print"><input type="checkbox" class="cmp-toggle" data-config-id="${escape(s.config_id)}" data-scenario-key="${escape(scenarioKey(s))}" aria-label="Compare ${escape(s.label)} (${escape(s.market)})"></td><td>${idx + 1}</td><td>${escape(s.market)}</td><td><a href="${buildUrl({ q: s.config_id })}">${escape(s.label)}</a></td><td class="num">€${Number(s.list_price_eur).toLocaleString("en-US")}</td><td class="num">€${Number(s.motor_tax_horizon_eur).toFixed(2)}</td><td class="num">€${Number(s.energy_5y_eur).toFixed(2)}</td><td class="num">€${Number(opsOther).toLocaleString("en-US")}</td><td class="num"><strong>€${Number(s.total_5y_eur).toLocaleString("en-US")}</strong></td><td class="num">€${Number(s.monthly_eur).toFixed(2)}</td><td>${escape(s.consumption_basis)} (${escape(s.consumption_kwh_100km)})</td><td>${escape(s.country_pack)}</td></tr>`;
  }).join("");
  return `<details class="tco-panel"${isOpen ? " open" : ""}><summary>First ${visibleScenarios.length} Evidence-Supported European EV Operating &amp; Tax Cost Scenarios across ${familyCount} Model Families (${escape(COST_SCOPE_NOTE)} · AT &amp; DE draft statutory packs, 5y / 15,000 km yr)</summary><p class="muted" style="margin-top:8px">Calculated dynamically by <code>scripts/tco_engine.py</code> with <code>scenario_registration_date=2026-01-15</code>. Scope: <strong>${escape(COST_SCOPE_NOTE)}</strong> — vehicle purchase price, depreciation, and financing are excluded, so this is not a complete ownership TCO figure. Filter by explicit market (AT or DE) or tick up to 3 checkboxes to compare operating + tax costs below.</p><div class="km-buttons no-print" id="tco-market-filter" role="group" aria-label="TCO scenario market filter">${renderMarketFilterButtons(normMarket, visibleScenarios)}</div><div class="table-scroll" style="overflow-x:auto"><table class="tco-table"><thead><tr><th class="no-print">Compare</th><th>#</th><th>Market</th><th>Configuration</th><th class="num">List Price (Ref.)</th><th class="num">5y Tax</th><th class="num">5y Energy</th><th class="num">Maint/Ins/Tyre/Insp</th><th class="num">5y Op. + Tax (excl. dep./fin.)</th><th class="num">Monthly Op. + Tax</th><th>Energy Basis</th><th>Pack</th></tr></thead><tbody>${body}</tbody></table></div></details>`;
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

function renderComparatorSection(scenarios, ownerInternal = false) {
  const visibleScenarios = filterVisibleScenarios(scenarios, null, ownerInternal);
  if (!visibleScenarios.length) return "";
  const json = JSON.stringify(visibleScenarios).replace(/</g, "\\u003c");
  return `<section class="tco-panel comparator" id="tco-comparator" role="region" aria-label="Side-by-Side EV Operating & Tax Cost Comparator"><h2>Side-by-Side EV Operating &amp; Tax Cost Comparator</h2><p class="muted">Compare up to 3 scenario-verified EVs on 5-year operating + statutory tax costs only (energy, motor tax, maintenance, insurance, tyres, inspection). Purchase price, depreciation, and financing are excluded — not a complete ownership TCO figure. Mileage presets scale energy and tyres; any mileage other than 15,000 km/yr or a custom electricity tariff is flagged USER_ASSUMPTION.</p><div class="km-buttons no-print" id="tco-mileage" role="group" aria-label="Annual mileage presets">${renderMileageButtons(15000)}</div><div class="tariff-controls no-print" id="tco-tariff" role="group" aria-label="Electricity tariff adjustment">${renderTariffControls(null)}</div><div class="no-print"><button type="button" id="tco-clear-selection" class="clear-selection" disabled>Clear selection</button></div><div id="tco-comparator-body">${renderComparatorHtml(buildTcoComparison(visibleScenarios, [], 15000))}</div></section><script type="application/json" id="tco-scenario-data">${json}</script><script type="module">${comparatorClientScript}</script>`;
}

function sanitizeRowForPublic(row, ownerInternal = false) {
  if (ownerInternal || !Array.isArray(row?.fields)) return row;
  const visibleMarkets = new Set(filterVisibleScenarios(row.tcoScenarios, null, false).map(s => s.market));
  const fields = row.fields
    .filter(([label]) => {
      const m = /^5-Year EV Operating \+ Tax \((AT|DE),/.exec(String(label ?? ""));
      return !m || visibleMarkets.has(m[1]);
    })
    .map(([label, val]) => {
      if (label === "TCO readiness" && !visibleMarkets.size) {
        return [label, String(val ?? "").replace(/\s*\(Scenario #[^)]*\)/g, "").trim()];
      }
      return [label, val];
    });
  return { ...row, fields };
}

function renderCatalogueCard(row, open, ownerInternal = false) {
  const safeRow = sanitizeRowForPublic(row, ownerInternal);
  return `<details class="card" data-entry-id="${escape(safeRow.id)}"${open ? " open" : ""}><summary><strong>${renderCardCompareControls(safeRow, ownerInternal)}${escape(safeRow.name)}</strong><span>${escape(safeRow.status)}</span></summary><dl class="details">${safeRow.fields.length ? safeRow.fields.map(([label, value]) => `<div><dt>${escape(label)}</dt><dd>${escape(value)}</dd></div>`).join("") : "<div><dt>Specifications</dt><dd>Not available in this record</dd></div>"}</dl>${safeRow.auditFields?.length ? `<details class="audit"><summary>Provenance, conflicts &amp; safeguards (${safeRow.auditFields.length})</summary><dl>${safeRow.auditFields.map(([label, value]) => `<div><dt>${escape(label)}</dt><dd>${escape(value)}</dd></div>`).join("")}</dl></details>` : ""}</details>`;
}

const CATALOGUE_PAGE_SIZE = 120;

export function page(data, url, options = {}) {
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

  const ownerInternal = data?.ownerInternal === true && options?.allowOwnerInternal === true;
  const pageScenarios = filterVisibleScenarios(data.tcoScenarios, null, ownerInternal);
  const scenarioCountDisplay = Array.isArray(data.tcoScenarios) && data.tcoScenarios.length > 0
    ? pageScenarios.length
    : (data.counts?.tco_scenario_count ?? "UNKNOWN");
  let sections;
  if (sort !== "default") {
    // A global sort renders a flat list so the ordering is truly catalogue-wide
    // (null prices/power last) instead of being regrouped under make headings.
    sections = visible.map(row => renderCatalogueCard(row, openCards, ownerInternal)).join("");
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
        const cards = items.map(row => renderCatalogueCard(row, openCards, ownerInternal)).join("");
        return `<h3 class="model-head">${escape(modName)} <small class="muted">(${items.length})</small></h3>${cards}`;
      }).join("");
      return `<section><h2 class="make">${escape(brand)} <small class="muted">(${brandTotal})</small></h2>${modelBlocks}</section>`;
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
  const scopeNote = ownerInternal
    ? "Local owner-internal preview (includes LOCAL_ONLY receipts, CH/EU #314, DE #315/#316 staged SQLite lookup; do not publish externally)."
    : "Sanitized PUBLIC_ONLY export: S024 retracted issues, D-02 quarantined values, LOCAL_ONLY records, and non-allowlisted restricted national codes are excluded.";

  const quickPills = [
    ["All Records", buildUrl({}), !make && !segment && !tcoFilter && !q],
    [`European Commercial (${segCounts["European commercial"] ?? "—"})`, buildUrl({ segment: "European commercial" }), segment === "European commercial"],
    [`Historical Research (${segCounts["Historical research"] ?? "—"})`, buildUrl({ segment: "Historical research" }), segment === "Historical research"],
    [`Non-European Research (${segCounts["Non-European research"] ?? "—"})`, buildUrl({ segment: "Non-European research" }), segment === "Non-European research"],
    [`${scenarioCountDisplay} EV Op. + Tax Scenarios`, buildUrl({ tco: "scenario" }), tcoFilter === "scenario"],
    [`TCO Ready (${c.tco_ready_count ?? 0})`, buildUrl({ tco: "ready", segment: "European commercial" }), tcoFilter === "ready"],
    ["Tesla", buildUrl({ make: "Tesla", segment: "European commercial" }), make === "Tesla"],
    ["BYD", buildUrl({ make: "BYD", segment: "European commercial" }), make === "BYD"],
    ["XPeng", buildUrl({ make: "XPeng", segment: "European commercial" }), make === "XPeng"],
    ["EXEED (CN)", buildUrl({ make: "EXEED", segment: "Non-European research" }), make === "EXEED"],
  ].map(([label, href, active]) => `<a class="pill${active ? " active" : ""}" href="${href}" role="button" aria-pressed="${active}">${escape(label)}</a>`).join("");

  const tcoFilterLabels = { scenario: "EV operating + tax scenarios", ready: "TCO Ready (AT / DE)", "near-ready": "Near TCO-Ready", missing: "EU missing statutory fields", research: "Research Only (not TCO-ready)" };
  const activeFilters = [
    ["Search", q], ["Make", make], ["Segment", segment], ["Powertrain", powertrain],
    ["TCO readiness", tcoFilter ? tcoFilterLabels[tcoFilter] ?? tcoFilter : ""], ["Record type", category],
  ].filter(([, value]) => value);
  const emptyState = `<div class="empty-state" role="status"><h2>No matching vehicles</h2><p>${activeFilters.length ? "No records match the active filters:" : "No records are available in this view."}</p>${activeFilters.length ? `<ul>${activeFilters.map(([name, value]) => `<li><strong>${escape(name)}:</strong> ${escape(value)}</li>`).join("")}</ul>` : ""}<a href="/" id="reset-filters" class="reset-filters">Reset all filters</a></div>`;

  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex,nofollow"><title>CarAutopsy - Consolidated vehicle database</title><style>${css}</style></head><body><header><span class="brand">CarAutopsy</span><span class="tagline">Evidence-Backed European Vehicle Inventory &amp; TCO Readiness</span><a href="/workspace" style="color:#b8d4cc">Financial Workspace →</a></header><main><h1>Consolidated vehicle database</h1><p class="muted">Backed by consolidated inventory across MOTOR ATLAS, canonical catalogue, approximate candidates, ${c.nexus_eligible_issues} eligible NEXUS issues, and ${(c.sqlite_table_counts?.identifier_observations ?? 0).toLocaleString("en-US")} staged national/EU identifier observations.</p><p class="note">Missing fields are never invented or coerced to zero. European commercial stock is separated from Historical and Non-European research records. ${scopeNote}</p><nav class="pills no-print" aria-label="Quick filters">${quickPills}</nav><form class="filters no-print" action="/" method="get" aria-label="Inventory filters"><label>Search / Code<input name="q" value="${escape(q)}" placeholder="Tesla, XPeng, AXK103, 1CO101, TSN:ABK."></label><label>Segment<select name="segment"><option value="">All segments</option>${segments.map(x => option(x, segment)).join("")}</select></label><label>Manufacturer<select name="make"><option value="">All manufacturers</option>${makes.map(x => option(x, make)).join("")}</select></label><label>Powertrain<select name="powertrain"><option value="">All powertrains</option>${powertrains.map(x => option(x, powertrain)).join("")}</select></label><label>TCO Readiness<select name="tco"><option value="">All readiness</option>${option("scenario", tcoFilter, `${scenarioCountDisplay} EV Operating & Tax Scenarios`)}${option("ready", tcoFilter, "TCO Ready (AT / DE)")}${option("near-ready", tcoFilter, `Near TCO-Ready (${c.tco_near_ready_count ?? 0})`)}${option("missing", tcoFilter, "EU Missing Statutory Fields")}${option("research", tcoFilter, "Research Only (not TCO-ready)")}</select></label><label>Record type<select name="category"><option value="">All record types</option>${categories.map(x => option(x, category)).join("")}</select></label><label>Sort<select name="sort">${option("default", sort, "Default (make & model)")}${option("price_asc", sort, "Price (low to high)")}${option("power_desc", sort, "Power (high to low)")}${option("completeness_desc", sort, "Field coverage (high to low)")}</select></label><button type="submit">Apply</button></form><p class="muted">${c.distinct_manufacturers} manufacturers · ${c.unique_configurations} configurations (avg field coverage ${c.average_completeness_score}%) · ${c.configs_with_price} with price · ${c.configs_with_power} with power · ${c.configs_with_battery} with battery · ${c.tco_ready_count ?? 0} statutory TCO-ready (${c.tco_near_ready_count ?? 0} near-ready) · FIRST100 families: ${c.first100_families_with_configs ?? "UNKNOWN"} of ${c.first100_families_total ?? "UNKNOWN"} populated, ${c.family_gaps ?? "UNKNOWN"} unpopulated gaps</p>${renderTcoScenariosPanel(pageScenarios, tcoFilter === "scenario", "", ownerInternal)}${renderComparatorSection(pageScenarios, ownerInternal)}<p class="result">${rows.length} matching records${showing}${resetLink}</p><section id="catalogue" role="region" aria-label="Vehicle catalogue">${sections || emptyState}</section>${pagination}</main></body></html>`;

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
    res.setHeader("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; script-src 'self' 'unsafe-inline'; connect-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'");
    const url = new URL(req.url ?? "/", "http://127.0.0.1");
    if (url.pathname.startsWith("/engine/")) {
      if (!["GET", "HEAD", "POST"].includes(req.method)) { res.writeHead(405, { Allow: "GET, HEAD, POST" }); res.end(); return; }
      proxyEngine(req, res, url);
      return;
    }
    if (req.method !== "GET" && req.method !== "HEAD") { res.writeHead(405, { Allow: "GET, HEAD" }); res.end(); return; }
    if (url.pathname === "/favicon.ico") { res.writeHead(204); res.end(); return; }
    if (url.pathname === "/tco-compare.mjs" || url.pathname === "/financial-workspace.mjs") {
      res.setHeader("Content-Type", "text/javascript; charset=utf-8");
      res.writeHead(200);
      res.end(req.method === "HEAD" ? "" : await readFile(new URL(url.pathname === "/tco-compare.mjs" ? "./tco-compare.mjs" : "./financial-workspace.mjs", import.meta.url), "utf8"));
      return;
    }
    if (url.pathname === "/workspace") {
      res.setHeader("Content-Type", "text/html; charset=utf-8");
      res.writeHead(200);
      res.end(req.method === "HEAD" ? "" : renderWorkspacePage());
      return;
    }
    if (url.pathname !== "/") { res.writeHead(302, { Location: "/" }); res.end(); return; }
    res.setHeader("Content-Type", "text/html; charset=utf-8");
    try { const data = await loadInventory(ROOT, { allowOwnerInternal: false }); res.end(req.method === "HEAD" ? "" : page(data, url, { allowOwnerInternal: false })); }
    catch (error) { console.error("Inventory load failed:", error); res.statusCode = 503; res.end("<!doctype html><h1>Vehicle inventory could not be loaded</h1><p>Check the local terminal for the missing or invalid source file.</p>"); }
  });
  server.on("error", error => { console.error(error.message); process.exitCode = 1; });
  server.listen(port, "127.0.0.1", () => console.log("CarAutopsy inventory: http://127.0.0.1:" + port + "/"));
}
