import http from "node:http";
import { readFile } from "node:fs/promises";
import { pathToFileURL } from "node:url";
import { loadInventory, filterRows, sortRows, CATALOGUE_SORT_KEYS, filterVisibleScenarios, lookupExactNationalCode, ROOT } from "./ledger-data.mjs";
import { COST_SCOPE_NOTE, renderComparatorHtml, renderMileageButtons, renderMarketFilterButtons, renderTariffControls, scenarioKey } from "./tco-compare.mjs";
import { engineComparison } from "./compare-api.mjs";
import { renderWorkspacePage } from "./financial-workspace.mjs";
import { renderAppHeader, APP_SHELL_CSS, APP_SHELL_SCRIPT } from "./app-shell.mjs";
import { buildSelectorIndex, buildDiscoverySelectorIndex, getMakeOptions } from "./vehicle-selector.mjs";
import { SUPPORTED_LOCALES, LOCALE_LABELS, resolveLocale, t } from "./i18n.mjs";
import { THEME_CSS, THEMES, THEME_LABELS, THEME_STORAGE_KEY } from "./themes.mjs";

// Same-origin bridge to the authoritative Python engine. The workspace never
// calculates statutory/financial figures itself; it forwards to this service.
export const ENGINE_BASE = process.env.CARAUTOPSY_ENGINE_URL || "http://127.0.0.1:8000";
console.error("ENGINE_BASE is", ENGINE_BASE);

export function proxyEngine(req, res, url, engineBase = ENGINE_BASE) {
  const allowedGet = new Set(["/health", "/defaults", "/facets", "/vehicles"]);
  const allowedPost = new Set(["/scenario", "/report", "/finance", "/estimate-bev"]);
  const upstreamPath = url.pathname.slice("/engine".length) || "/";
  const isAllowedGet = req.method === "GET" && (allowedGet.has(upstreamPath) || upstreamPath.startsWith("/vehicles/"));
  const isAllowedPost = req.method === "POST" && allowedPost.has(upstreamPath);
  if (!isAllowedGet && !isAllowedPost) {
    res.writeHead(404, { "Content-Type": "application/json; charset=utf-8" });
    res.end(JSON.stringify({ error: "not found" }));
    return;
  }
  let target;
  try {
    target = new URL(engineBase);
  } catch {
    res.writeHead(500, { "Content-Type": "application/json; charset=utf-8" });
    res.end(JSON.stringify({ error: "CARAUTOPSY_ENGINE_URL is not a valid URL" }));
    return;
  }
  const path = upstreamPath + url.search;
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
      timeout: 10000,
    }, up => {
      res.writeHead(up.statusCode ?? 502, { "Content-Type": up.headers["content-type"] ?? "application/json; charset=utf-8" });
      up.pipe(res);
    });
    upstream.on("timeout", () => {
      upstream.destroy();
      if (!res.headersSent) res.writeHead(504, { "Content-Type": "application/json; charset=utf-8" });
      res.end(JSON.stringify({ error: "engine timeout" }));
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
const css = `${THEME_CSS}*{box-sizing:border-box}html,body{margin:0;background:var(--bg);color:var(--text);font:15px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}h1,h2,h3,.tco-panel summary{color:var(--text)}header{background:var(--header-bg);color:var(--header-text);padding:15px max(20px,calc((100vw - 1240px)/2));display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap;border-bottom:3px solid var(--header-accent)}.brand-wrap{display:flex;align-items:center;gap:12px}.brand{font-size:21px;font-weight:800;letter-spacing:-.02em}.tagline{font-size:13px;color:var(--header-muted)}.top-nav{display:flex;gap:10px;align-items:center;flex-wrap:wrap}.nav-link{display:inline-flex;align-items:center;padding:8px 14px;border-radius:8px;font-size:13px;font-weight:650;text-decoration:none;color:var(--header-text);background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.18)}.nav-link.active,.nav-link:hover{background:var(--header-accent);color:var(--accent-text);border-color:var(--header-accent)}.lang-switcher{display:inline-flex;background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.18);border-radius:8px;padding:2px;gap:2px}.lang-link{padding:6px 10px;border-radius:6px;font-size:12px;font-weight:700;color:var(--header-muted);text-decoration:none}.lang-link.active,.lang-link:hover{background:var(--surface);color:var(--text)}.theme-select{width:auto;padding:6px 10px;border-radius:8px;font-size:12px;font-weight:700;background:rgba(255,255,255,.12);color:var(--header-text);border:1px solid rgba(255,255,255,.22);cursor:pointer}.theme-select option{background:var(--surface);color:var(--text)}main{max-width:1240px;margin:auto;padding:22px 20px 64px}h1{font-size:clamp(24px,3.2vw,32px);letter-spacing:-.02em;margin:0 0 6px}p{margin:0 0 12px}.muted{color:var(--muted)}.selector-hero{background:var(--surface);border:1px solid var(--border);border-radius:14px;box-shadow:var(--shadow);overflow:hidden;margin:14px 0 18px}.hero-tabs{display:flex;flex-wrap:wrap;background:var(--surface-alt);border-bottom:1px solid var(--border-soft)}.hero-tab{flex:1 1 180px;background:transparent;border:none;border-bottom:3px solid transparent;border-radius:0;padding:13px 16px;font-size:14px;font-weight:700;color:var(--muted);cursor:pointer;text-align:center}.hero-tab.active{background:var(--surface);color:var(--text);border-bottom-color:var(--secondary)}.hero-body{padding:20px}.mode-bar{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-bottom:14px}.mode-group{display:inline-flex;background:var(--surface-alt);border:1px solid var(--border);border-radius:10px;padding:3px;gap:4px}.mode-btn{width:auto;padding:7px 14px;border-radius:7px;background:transparent;border:none;font-size:13px;font-weight:700;color:var(--muted);cursor:pointer}.mode-btn.active{background:var(--primary);color:var(--primary-text)}.mode-hint{font-size:12px;color:var(--muted)}.mode-hint.warn{color:#b45309;font-weight:600}.selector-steps{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:12px;align-items:end}.selector-step{display:grid;gap:6px;font-size:13px;font-weight:650;color:var(--text);min-width:0}.step-head{display:flex;align-items:center;gap:6px}.step-num{display:inline-flex;align-items:center;justify-content:center;width:20px;height:20px;border-radius:999px;background:var(--secondary);color:var(--secondary-text);font-size:11px;font-weight:800}.selector-actions{display:flex;flex-wrap:wrap;gap:12px;align-items:center;justify-content:space-between;margin-top:16px;padding-top:14px;border-top:1px solid var(--border-soft)}.selector-cta-group{display:flex;flex-wrap:wrap;gap:10px;align-items:center}.btn-hero-primary{width:auto;padding:11px 22px;border-radius:8px;background:var(--primary);color:var(--primary-text);border:1px solid var(--primary);font-size:14px;font-weight:700;cursor:pointer}.btn-hero-primary:disabled{opacity:.45;cursor:not-allowed}.btn-hero-secondary{display:inline-flex;align-items:center;padding:10px 18px;border-radius:8px;background:var(--secondary);color:var(--secondary-text);text-decoration:none;font-size:14px;font-weight:700}.sel-status{font-size:13px;color:var(--muted);font-weight:500}.recent-bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-top:12px;padding-top:12px;border-top:1px dashed var(--border-soft);font-size:12px}.recent-bar.is-empty{display:none}.recent-chip{width:auto;padding:5px 11px;border-radius:999px;background:var(--surface-alt);border:1px solid var(--border);color:var(--text);font-size:12px;font-weight:600;cursor:pointer}.recent-chip:hover{border-color:var(--primary);color:var(--primary)}.recent-clear{width:auto;padding:4px 9px;border-radius:6px;background:transparent;border:1px solid var(--border);color:var(--muted);font-size:11px;font-weight:600;cursor:pointer}.directory-drawer{background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:14px 18px;margin:14px 0}.directory-drawer>summary{cursor:pointer;font-weight:700;font-size:15px;color:var(--text)}.spotlight-bar{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:12px;background:var(--note-bg);border:1px solid var(--note-border);border-radius:12px;padding:14px 18px;margin:16px 0 8px}.spotlight-actions{display:flex;flex-wrap:wrap;gap:10px;align-items:center}.pills{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}.pill{display:inline-block;padding:6px 12px;border-radius:999px;background:var(--surface-alt);border:1px solid var(--border);text-decoration:none;font-size:13px;font-weight:600;color:var(--text)}.pill.active{background:var(--primary);border-color:var(--primary);color:var(--primary-text)}.filters{display:grid;grid-template-columns:2fr 1fr 1fr 1fr 1fr 1fr 1fr auto;gap:10px;padding:14px;background:var(--surface-alt);border:1px solid var(--border-soft);border-radius:10px;margin:12px 0}label{display:grid;gap:5px;font-weight:600;font-size:13px;min-width:0}input,select,button{font:inherit;border:1px solid var(--border);border-radius:8px;padding:9px 10px;min-width:0;width:100%;background:var(--surface);color:var(--text)}button{background:var(--accent);color:var(--accent-text);border-color:var(--accent);cursor:pointer;font-weight:700;align-self:end}a{color:var(--primary)}.tco-panel{background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:18px;margin:18px 0;box-shadow:var(--shadow)}.tco-panel summary{cursor:pointer;font-weight:700;font-size:16px}.tco-table{width:100%;border-collapse:collapse;margin-top:12px;font-size:13px}.tco-table th,.tco-table td{padding:9px 10px;border-bottom:1px solid var(--border-soft);text-align:left}.tco-table th.num,.tco-table td.num{text-align:right}.make{margin:28px 0 8px;font-size:22px;border-bottom:2px solid var(--border);padding-bottom:4px}.model-head{margin:16px 0 6px;font-size:16px;color:var(--secondary)}details.card{background:var(--surface);border:1px solid var(--border);border-radius:10px;margin:7px 0;overflow:hidden}details.card>summary{cursor:pointer;padding:12px 15px;display:grid;grid-template-columns:minmax(0,1.4fr) minmax(0,1fr);gap:10px}summary::-webkit-details-marker{display:none}details.card>summary strong::before{content:"+ ";color:var(--secondary)}details.card[open]>summary strong::before{content:"− "}summary span{font-size:13px;color:var(--muted)}.details{border-top:1px solid var(--border-soft);padding:12px 16px;display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px}dt{font-size:12px;color:var(--muted)}dd{margin:0;font-weight:600;overflow-wrap:anywhere}.audit{border-top:1px dashed var(--border);background:var(--surface-alt);padding:8px 16px;font-size:12px;color:var(--muted)}.audit summary{cursor:pointer;font-weight:600}.audit dl{margin:8px 0 0;display:grid;gap:6px}.audit dt{font-size:11px;color:var(--muted)}.audit dd{font-weight:500}.note{padding:11px 14px;border-left:4px solid var(--note-border);background:var(--note-bg);border-radius:0 8px 8px 0;font-size:13px;margin:10px 0}.result{margin:16px 0;font-weight:700}.comparator h2{margin:0 0 6px;font-size:18px}.km-buttons{display:flex;gap:8px;margin:10px 0;flex-wrap:wrap}.km-btn,.mkt-btn{width:auto;padding:7px 14px;border-radius:999px;background:var(--surface);border:1px solid var(--border);color:var(--text);font-weight:600;font-size:13px}.km-btn.active,.mkt-btn.active{background:var(--primary);color:var(--primary-text);border-color:var(--primary)}.is-hidden-market{display:none}.cmp-mkt{display:inline-flex;align-items:center;gap:2px;margin-right:6px;font-size:12px;font-weight:600;color:var(--secondary)}.badge-assumption{display:inline-block;background:#9a3412;color:#fff;border-radius:4px;padding:1px 6px;font-size:11px;font-weight:700}.badge-baseline{display:inline-block;background:var(--note-bg);color:var(--secondary);border-radius:4px;padding:1px 6px;font-size:11px;font-weight:600}.cmp-toggle{width:auto;margin-right:6px}.best{color:var(--secondary);font-weight:700}.table-scroll{overflow-x:auto;max-width:100%}a:focus-visible,button:focus-visible,input:focus-visible,select:focus-visible,summary:focus-visible{outline:3px solid var(--primary);outline-offset:2px}.empty-state{background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:20px;margin:16px 0}.empty-state h2{margin:0 0 8px;font-size:20px}.empty-state ul{margin:0 0 14px;padding-left:20px}.reset-filters{display:inline-block;font-weight:700;padding:8px 14px;border:1px solid var(--secondary);border-radius:6px;text-decoration:none}.cost-bar{display:flex;width:100%;max-width:260px;height:12px;border:1px solid var(--text);border-radius:3px;overflow:hidden;margin-top:6px;background:#fff}.cb-seg{display:block;height:100%;print-color-adjust:exact;-webkit-print-color-adjust:exact}.cb-tax{background:#9a3412}.cb-energy{background:#0f766e}.cb-tyres{background:#2563eb}.cb-other{background:#64748b}.cb-legend{display:flex;flex-wrap:wrap;gap:12px;font-size:12px;margin:8px 0 0}.cb-key{display:inline-block;width:10px;height:10px;border:1px solid var(--text);margin-right:4px;vertical-align:-1px}.tariff-controls{display:flex;gap:8px;align-items:end;flex-wrap:wrap;margin:10px 0}.tariff-btn{width:auto;padding:7px 14px;border-radius:999px;background:var(--surface);border:1px solid var(--border);color:var(--text);font-weight:600;font-size:13px}.tariff-btn.active{background:var(--primary);color:var(--primary-text);border-color:var(--primary)}.tariff-custom{max-width:170px}.clear-selection{width:auto;background:var(--surface);border:1px solid var(--secondary);color:var(--secondary);padding:7px 14px;border-radius:999px;font-weight:600;font-size:13px}.clear-selection:disabled{opacity:.5;cursor:default}.pagination{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin:14px 0;font-weight:600}.pagination a{padding:6px 12px;border:1px solid var(--secondary);border-radius:6px;text-decoration:none}.pagination .disabled{padding:6px 12px;border:1px solid var(--border);border-radius:6px;color:var(--muted)}.pagination .current{padding:6px 0}@media(max-width:980px){.selector-steps{grid-template-columns:1fr 1fr}.filters{grid-template-columns:1fr 1fr}}@media(max-width:768px){.selector-steps{grid-template-columns:1fr}.filters{grid-template-columns:1fr}.km-buttons{flex-direction:column;align-items:stretch}.km-btn{width:100%}.mkt-btn{width:100%}main{padding:16px 12px 48px}.pills{gap:6px}.pill{font-size:12px;padding:5px 10px}}@media(max-width:700px){.filters{grid-template-columns:1fr}details.card>summary{grid-template-columns:1fr;gap:3px}.details{grid-template-columns:1fr 1fr}}@media print{.no-print,.cmp-toggle{display:none!important}body{background:#fff;color:#000}header{background:#fff;color:#000;padding:10px 0;border-bottom:1px solid #000}.tagline{color:#333}main{max-width:none;padding:0}a{color:#000;text-decoration:none}.tco-panel,details.card{border:1px solid #999;break-inside:avoid}.table-scroll{overflow:visible}.tco-table{font-size:11px}.note{border-left:3px solid #000;background:#fff}.badge-assumption{background:#fff;color:#000;border:1px solid #000}.badge-baseline{background:#fff;color:#000;border:1px solid #666}.cost-bar{border:1px solid #000;background:#fff}.cb-seg{border:1px solid #000}.cb-key{border:1px solid #000}.cb-legend{color:#000}}`;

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

export function renderTcoScenariosPanel(scenarios, isOpen, activeMarket = "", ownerInternal = false) {
  const visibleScenarios = filterVisibleScenarios(scenarios, null, ownerInternal);
  if (!visibleScenarios.length) return "";
  const normMarket = String(activeMarket ?? "").trim().toUpperCase();
  const familyCount = new Set(visibleScenarios.map(s => `${s.make ?? ""} ${s.model ?? ""}`.trim())).size;
  const body = visibleScenarios.map((s, idx) => {
    const opsOther = [s.maintenance_5y_eur, s.insurance_5y_eur, s.tyres_5y_eur, s.inspection_5y_eur].map(value => "€" + Number(value).toFixed(2)).join(" / ");
    const hiddenCls = normMarket && String(s.market ?? "").toUpperCase() !== normMarket ? ` class="is-hidden-market"` : "";
    return `<tr${hiddenCls} data-market="${escape(s.market)}"><td class="no-print"><input type="checkbox" class="cmp-toggle" data-config-id="${escape(s.config_id)}" data-scenario-key="${escape(scenarioKey(s))}" aria-label="Compare ${escape(s.label)} (${escape(s.market)})"></td><td>${idx + 1}</td><td>${escape(s.market)}</td><td><a href="${buildUrl({ q: s.config_id })}">${escape(s.label)}</a></td><td class="num">€${Number(s.list_price_eur).toLocaleString("en-US")}</td><td class="num">€${Number(s.motor_tax_horizon_eur).toFixed(2)}</td><td class="num">€${Number(s.energy_5y_eur).toFixed(2)}</td><td class="num">${opsOther}</td><td class="num"><strong>€${Number(s.total_5y_eur).toLocaleString("en-US")}</strong></td><td class="num">€${Number(s.monthly_eur).toFixed(2)}</td><td>${escape(s.consumption_basis)} (${escape(s.consumption_kwh_100km)})</td><td>${escape(s.country_pack)}</td></tr>`;
  }).join("");
  return `<details class="tco-panel"${isOpen ? " open" : ""}><summary>First ${visibleScenarios.length} Evidence-Supported European EV Operating &amp; Tax Cost Scenarios across ${familyCount} Model Families (${escape(COST_SCOPE_NOTE)} · AT &amp; DE draft statutory packs, 5y / 15,000 km yr)</summary><p class="muted" style="margin-top:8px">Calculated dynamically by <code>scripts/tco_engine.py</code> with <code>scenario_registration_date=2026-01-15</code>. Scope: <strong>${escape(COST_SCOPE_NOTE)}</strong> — vehicle purchase price, depreciation, and financing are excluded, so this is not a complete ownership TCO figure. Filter by explicit market (AT or DE) or tick up to 3 checkboxes to compare operating + tax costs below.</p><div class="km-buttons no-print" id="tco-market-filter" role="group" aria-label="TCO scenario market filter">${renderMarketFilterButtons(normMarket, visibleScenarios)}</div><div class="table-scroll" style="overflow-x:auto"><table class="tco-table"><thead><tr><th class="no-print">Compare</th><th>#</th><th>Market</th><th>Configuration</th><th class="num">List Price (Ref.)</th><th class="num">5y Tax</th><th class="num">5y Energy</th><th class="num">Maint/Ins/Tyre/Insp</th><th class="num">5y Op. + Tax (excl. dep./fin.)</th><th class="num">Monthly Op. + Tax</th><th>Energy Basis</th><th>Pack</th></tr></thead><tbody>${body}</tbody></table></div></details>`;
}

// Inline browser module: no backticks or ${} inside so it embeds safely in the page template.
const comparatorClientScript = `
import { parseFilterHash, parseTcoMarketHash, parseTcoTariffHash, serializeFilterHash, renderComparatorHtml, renderMileageButtons, renderMarketFilterButtons } from "/tco-compare.mjs";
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
let comparisonRevision = 0;
let pinnedRevision = null;
const refreshComparison = async () => {
  const revision = ++comparisonRevision;
  if (!selected.length) { panel.innerHTML = renderComparatorHtml(null); return; }
  panel.innerHTML = '<p class="muted">Calculating…</p>';
  const query = new URLSearchParams({ ids: selected.join(","), km: String(km) });
  if (tariff !== null) query.set("tariff", String(tariff));
  try {
    if (pinnedRevision) query.set("rev", pinnedRevision);
    const response = await fetch("/api/compare?" + query);
    if (!response.ok) throw Object.assign(Error("unavailable"), { stale: response.status === 409 });
    const comparison = await response.json();
    pinnedRevision = pinnedRevision || comparison.scenarioRevision;
    if (revision === comparisonRevision) panel.innerHTML = renderComparatorHtml(comparison);
  } catch (error) {
    if (revision === comparisonRevision) panel.innerHTML = error.stale
      ? '<p class="note">Comparison unavailable: the scenario data changed. Reload the page.</p>'
      : '<p class="note">Comparison unavailable: the calculation engine did not respond.</p>';
  }
};
const render = () => {
  mileageWrap.innerHTML = renderMileageButtons(km);
  refreshComparison();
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

// Inline browser module for the 5-step Oponeo-style cascading vehicle selector.
// No backticks or ${} inside so it embeds safely in the page template.
const selectorClientScript = `
import { getMakeOptions, getModelOptions, getYearOptions, getTypeOptions, getEngineOptions, groupCommercialVersions, suppressMissingBodyShadows, getDiscoveryYearOptions, getHistoricalDiscoveryOptions, commercialVersionLabel, YEAR_UNSPECIFIED, TYPE_ALL } from "/vehicle-selector.mjs";
import { t, translateTypeLabel, resolveLocale } from "/i18n.mjs";
import { THEME_STORAGE_KEY, resolveTheme } from "/themes.mjs";
const records = JSON.parse(document.getElementById("vehicle-selector-data").textContent || "[]");
let locale = resolveLocale(document.documentElement.lang || "en");
const selMake = document.getElementById("sel-make");
const selModel = document.getElementById("sel-model");
const selYear = document.getElementById("sel-year");
const selGen = document.getElementById("sel-generation");
const selType = document.getElementById("sel-type");
const selEngine = document.getElementById("sel-engine");
const btnGo = document.getElementById("sel-go");
const linkWs = document.getElementById("sel-workspace");
const statusEl = document.getElementById("sel-summary");
const modeHintEl = document.getElementById("sel-mode-hint");
let mode = "new";
const fill = (select, placeholder, items, keepDisabled, omitSingleton = false) => {
  select.innerHTML = "";
  const first = document.createElement("option");
  first.value = "";
  first.textContent = placeholder;
  if (!omitSingleton || items.length !== 1) select.appendChild(first);
  for (const item of items) {
    const opt = document.createElement("option");
    opt.value = typeof item === "string" ? item : item.value;
    opt.textContent = typeof item === "string" ? item : item.label;
    select.appendChild(opt);
  }
  select.disabled = Boolean(keepDisabled || items.length === 0);
};
const populateMakes = preserveMake => {
  const { popular, all } = getMakeOptions(records, mode);
  selMake.innerHTML = "<option value=\\"\\">" + t(locale, "phMake") + "</option>";
  if (popular.length) {
    const og = document.createElement("optgroup");
    og.label = t(locale, "optgroupPopular");
    for (const m of popular) { const o = document.createElement("option"); o.value = m; o.textContent = m; og.appendChild(o); }
    selMake.appendChild(og);
  }
  const ogAll = document.createElement("optgroup");
  ogAll.label = t(locale, "optgroupAll");
  for (const m of all) { const o = document.createElement("option"); o.value = m; o.textContent = m; ogAll.appendChild(o); }
  selMake.appendChild(ogAll);
  if (preserveMake && all.includes(preserveMake)) selMake.value = preserveMake;
};
const selMarket = document.getElementById("sel-market");
const detailSelect = document.getElementById("sel-exact");
const detailWrap = document.getElementById("sel-exact-wrap");
let versionGroups = [];
const currentRecord = () => {
  const group = versionGroups[Number(selEngine.value)];
  if (selEngine.value === "" || !group) return null;
  if (group.records.some(r=>r.discoveryOnly)) return null;
  if (group.records.length === 1) return group.records[0];
  return group.records.find(r=>r.id===detailSelect.value) || null;
};
const updateStatus = () => {
  const rec = currentRecord();
  const group = selEngine.value === "" ? null : versionGroups[Number(selEngine.value)];
  const ready = Boolean(rec && selMarket.value);
  const calculable = Boolean(rec?.engineId && rec.canonical === true && rec.tcoReady === true && rec.markets.includes(selMarket.value));
  btnGo.disabled = !ready;
  btnGo.textContent = calculable ? "Calculate Ownership Cost" : "View Ownership Analysis";
  linkWs.hidden = true;
  statusEl.textContent = !rec ? (group ? "Choose the documented technical configuration below, or search using a national vehicle code." : "Select an exact vehicle.") : !selMarket.value ? "Choose the country of registration." : !calculable ? "Vehicle found. Open its ownership analysis to see missing calculation inputs." : rec.make + " " + rec.model + " — " + rec.engineLabel;
};
selMarket.addEventListener("change", updateStatus);
detailSelect.addEventListener("change", updateStatus);
const syncYears = () => {
  const m = selMake.value; const mod = selModel.value;
  const { years, hasUnspecified, possibleYears, modelYears } = getDiscoveryYearOptions(records, m, mod, mode);
  const items = years.map(y => ({ value: String(y), label: possibleYears.includes(y) ? y + " (possible match)" : modelYears.includes(y) ? y + " (model year)" : String(y) }));
  if (hasUnspecified) items.push({ value: YEAR_UNSPECIFIED, label: "Production year unknown" });
  fill(selYear, t(locale, "phYear"), items, !m || !mod);
  syncTypes();
};
const candidatesForYear = () => {
  const m=selMake.value, mod=selModel.value, yr=selYear.value;
  return getHistoricalDiscoveryOptions(records,m,mod,yr,mode);
};
const generationKey = r => r.generation || "__UNKNOWN__";
const bodyKey = r => r.bodyStyleKey || "__UNKNOWN__";
const syncTypes = () => {
  const generations = [...new Set(candidatesForYear().map(generationKey))].sort();
  fill(selGen,"Select generation",generations.map(v=>({value:v,label:v==="__UNKNOWN__"?"Unspecified":v})),!selYear.value || !generations.length,true);
  if(generations.length===1) selGen.value=generations[0];
  syncBodies();
};
const generationCandidates = () => suppressMissingBodyShadows(candidatesForYear().filter(r=>generationKey(r)===selGen.value));
const syncBodies = () => {
  const bodies=[...new Set(generationCandidates().map(bodyKey))].sort();
  fill(selType,"Select body type",bodies.map(v=>({value:v,label:v==="__UNKNOWN__"?"Body type not recorded":translateTypeLabel(locale,v,null,v)})),!selGen.value,true);
  if(bodies.length===1) selType.value=bodies[0];
  syncEngines();
};
const syncExact = () => {
  const group=selEngine.value===""?null:versionGroups[Number(selEngine.value)];
  const rows=group?.records||[];
  const ambiguous=rows.length>1 && !rows.some(r=>r.discoveryOnly);
  detailWrap.hidden=!ambiguous;
  const options=ambiguous ? rows.map((r,i)=>({value:r.id,label:[r.productionFrom || "Year not recorded",r.category || "Configuration",r.tcoReady ? "Engine-ready" : "Research only", "Record "+(i+1)].join(" · ")})) : [];
  fill(detailSelect,"Choose exact configuration",options,!ambiguous);
  updateStatus();
};
const syncEngines = () => {
  const matches=generationCandidates().filter(r=>bodyKey(r)===selType.value);
  versionGroups=groupCommercialVersions(matches);
  fill(selEngine,"Select vehicle version",versionGroups.map((g,i)=>({value:String(i),label:g.label+(g.records.some(r=>r.discoveryOnly)?" (reference only)":"")})),!selType.value,true);
  if(versionGroups.length===1) selEngine.value="0";
  syncExact();
};
selMake.addEventListener("change", () => {
  const models = getModelOptions(records, selMake.value, mode);
  versionGroups=[];
  detailWrap.hidden=true;
  fill(detailSelect,"Choose exact configuration",[],true);
  fill(selModel, t(locale, "phModel"), models, !selMake.value);
  fill(selYear, t(locale, "phYear"), [], true);
  fill(selGen, "Select generation", [], true);
  fill(selType, "Select body type", [], true);
  fill(selEngine, t(locale, "phEngine"), [], true);
  if (models.length === 1) { selModel.value = models[0]; syncYears(); } else { updateStatus(); }
});
selModel.addEventListener("change", syncYears);
selYear.addEventListener("change", syncTypes);
selGen.addEventListener("change", syncBodies);
selType.addEventListener("change", syncEngines);
selEngine.addEventListener("change", syncExact);
for (const btn of document.querySelectorAll(".mode-btn")) {
  btn.addEventListener("click", () => {
    mode = btn.dataset.mode === "used" ? "used" : "new";
    for (const b of document.querySelectorAll(".mode-btn")) {
      const on = b === btn;
      b.classList.toggle("active", on);
      b.setAttribute("aria-pressed", String(on));
    }
    if (mode === "used") {
      modeHintEl.textContent = t(locale, "modeHintUsed");
      modeHintEl.classList.add("warn");
    } else {
      modeHintEl.textContent = t(locale, "modeHintNew");
      modeHintEl.classList.remove("warn");
    }
    const prevMake = selMake.value;
    populateMakes(prevMake);
    selMake.dispatchEvent(new Event("change"));
  });
}
const LAST_KEY = "carautopsy_last_selection";
const RECENT_KEY = "carautopsy_recent_vehicles";
const recentBar = document.getElementById("sel-recent-bar");
const recentList = document.getElementById("sel-recent-list");
const recentClear = document.getElementById("sel-recent-clear");
const loadJsonStorage = key => { try { return JSON.parse(localStorage.getItem(key) || "null"); } catch { return null; } };
const saveJsonStorage = (key, val) => { try { localStorage.setItem(key, JSON.stringify(val)); } catch {} };
const persistCurrentState = () => {
  saveJsonStorage(LAST_KEY, { mode, make: selMake.value, model: selModel.value, year: selYear.value, type: selType.value, generation: selGen.value, engine: currentRecord()?.id || "", market:selMarket.value });
};
const pushRecentVehicle = rec => {
  if (!rec) return;
  const entry = {
    id: rec.id, make: rec.make, model: rec.model,
    year: selYear.value || String(rec.productionFrom || ""),
    type: selType.value, generation:selGen.value, market:selMarket.value,
    mode,
    label: rec.make + " " + rec.model + " — " + rec.engineLabel
  };
  const prev = Array.isArray(loadJsonStorage(RECENT_KEY)) ? loadJsonStorage(RECENT_KEY) : [];
  const next = [entry, ...prev.filter(x => x && x.id !== entry.id)].slice(0, 6);
  saveJsonStorage(RECENT_KEY, next);
  renderRecentChips();
};
const renderRecentChips = () => {
  if (!recentBar || !recentList) return;
  const list = Array.isArray(loadJsonStorage(RECENT_KEY)) ? loadJsonStorage(RECENT_KEY) : [];
  recentBar.classList.toggle("is-empty", list.length === 0);
  recentList.innerHTML = "";
  for (const item of list) {
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = "recent-chip";
    chip.textContent = commercialVersionLabel(item.label);
    chip.addEventListener("click", () => applySavedSelection(item));
    recentList.appendChild(chip);
  }
};
const applySavedSelection = st => {
  if (!st || typeof st !== "object") return;
  const targetMode = st.mode === "used" ? "used" : "new";
  if (mode !== targetMode) {
    mode = targetMode;
    for (const b of document.querySelectorAll(".mode-btn")) {
      const on = b.dataset.mode === mode;
      b.classList.toggle("active", on);
      b.setAttribute("aria-pressed", String(on));
    }
    modeHintEl.textContent = t(locale, mode === "used" ? "modeHintUsed" : "modeHintNew");
    modeHintEl.classList.toggle("warn", mode === "used");
    populateMakes("");
  }
  if (st.make) {
    selMake.value = st.make;
    const models = getModelOptions(records, selMake.value, mode);
    fill(selModel, t(locale, "phModel"), models, !selMake.value);
    if (st.model && models.includes(st.model)) {
      selModel.value = st.model;
      syncYears();
      if (st.year && [...selYear.options].some(o => o.value === String(st.year))) {
        selYear.value = String(st.year);
        syncTypes();
        if (st.generation && [...selGen.options].some(o=>o.value===st.generation)) { selGen.value=st.generation; syncBodies(); }
        if (st.type && [...selType.options].some(o=>o.value===st.type)) { selType.value=st.type; syncEngines(); }
        const id=st.engine||st.id;
        const index=versionGroups.findIndex(g=>g.records.some(r=>r.id===id));
        if(index>=0){selEngine.value=String(index);syncExact();if([...detailSelect.options].some(o=>o.value===id))detailSelect.value=id;}
        if(["AT","DE"].includes(st.market))selMarket.value=st.market;
      }
    }
  }
  updateStatus();
  persistCurrentState();
};
if (recentClear) {
  recentClear.addEventListener("click", () => { saveJsonStorage(RECENT_KEY, []); saveJsonStorage(LAST_KEY, null); renderRecentChips(); });
}
selMake.addEventListener("change", () => { persistCurrentState(); });
selModel.addEventListener("change", () => { persistCurrentState(); });
selYear.addEventListener("change", () => { persistCurrentState(); });
selGen.addEventListener("change", persistCurrentState);
selType.addEventListener("change", persistCurrentState);
selMarket.addEventListener("change", persistCurrentState);
detailSelect.addEventListener("change", persistCurrentState);
selEngine.addEventListener("change", () => {
  persistCurrentState();
  const rec = currentRecord();
  if (rec) pushRecentVehicle(rec);
});
btnGo.addEventListener("click", () => {
  const rec = currentRecord();
  if (btnGo.disabled || !rec || !selMarket.value) return;
  persistCurrentState();
  pushRecentVehicle(rec);
  const params = new URLSearchParams({market:selMarket.value,lang:locale});
  if(rec.engineId && rec.canonical && rec.tcoReady && rec.markets.includes(selMarket.value)) params.set("select",rec.engineId);
  else if(rec.ledgerId) params.set("ledger",rec.ledgerId);
  else if(rec.engineId) params.set("select",rec.engineId);
  else return;
  location.assign("/ownership?" + params.toString());
});
for (const tab of document.querySelectorAll(".hero-tab")) {
  tab.addEventListener("click", () => {
    for (const b of document.querySelectorAll(".hero-tab")) {
      const on = b === tab;
      b.classList.toggle("active", on);
      b.setAttribute("aria-selected", String(on));
    }
    if (tab.dataset.heroTab === "keyword") {
      const drawer = document.getElementById("directory-drawer");
      if (drawer) drawer.open = true;
      const qInput = document.querySelector("form.filters input[name=q]");
      if (qInput) { qInput.focus(); qInput.scrollIntoView({ behavior: "smooth", block: "center" }); }
    }
  });
}
renderRecentChips();
const urlParams = new URLSearchParams(location.search);
if (selMake.value) {
  selMake.dispatchEvent(new Event("change"));
} else if (!urlParams.get("q") && !urlParams.get("make")) {
  const savedSel = loadJsonStorage(LAST_KEY);
  if (savedSel && savedSel.make) applySavedSelection(savedSel);
  else updateStatus();
} else {
  updateStatus();
}
`;

function renderSelectorHero(data, preselectedMake = "", locale = "en") {
  const selectorRecords = buildDiscoverySelectorIndex(data.rows, data.selectorRecords ?? [])
    .map(r => ({ ...r, yearGroups: data.yearProjection?.[r.id] ?? r.yearGroups ?? {} }));
  const { popular, all } = getMakeOptions(selectorRecords, "new");
  const json = JSON.stringify(selectorRecords).replace(/</g, "\\u003c");
  const popOptions = popular.map(m => option(m, preselectedMake, m)).join("");
  const allOptions = all.map(m => option(m, preselectedMake && !popular.includes(preselectedMake) ? preselectedMake : "", m)).join("");
  const modeBar = `<div class="mode-bar"><div class="mode-group" role="group" aria-label="Vehicle age mode"><button type="button" class="mode-btn active" data-mode="new" aria-pressed="true">${escape(t(locale, "modeNew"))}</button><button type="button" class="mode-btn" data-mode="used" aria-pressed="false">${escape(t(locale, "modeUsed"))}</button></div><span id="sel-mode-hint" class="mode-hint">${escape(t(locale, "modeHintNew"))}</span></div>`;
  return `<section class="selector-hero no-print" aria-label="Cascading vehicle selector"><div class="hero-tabs" role="tablist"><button type="button" class="hero-tab active" data-hero-tab="vehicle" role="tab" aria-selected="true">${escape(t(locale, "tabVehicle"))}</button><button type="button" class="hero-tab" data-hero-tab="keyword" role="tab" aria-selected="false">${escape(t(locale, "tabKeyword"))}</button></div><div class="hero-body">${modeBar}<div class="selector-market"><label>Registration country<select id="sel-market"><option value="">Select registration country</option><option value="AT" selected>Austria (AT)</option><option value="DE">Germany (DE)</option></select></label></div><div class="selector-steps" style="grid-template-columns:repeat(auto-fit,minmax(150px,1fr))"><label class="selector-step"><span class="step-head"><span class="step-num">1</span>${escape(t(locale, "stepMake"))}</span><select id="sel-make"><option value="">${escape(t(locale, "phMake"))}</option>${popular.length ? `<optgroup label="${escape(t(locale, "optgroupPopular"))}">${popOptions}</optgroup>` : ""}<optgroup label="${escape(t(locale, "optgroupAll"))}">${allOptions}</optgroup></select></label><label class="selector-step"><span class="step-head"><span class="step-num">2</span>${escape(t(locale, "stepModel"))}</span><select id="sel-model" disabled><option value="">${escape(t(locale, "phModel"))}</option></select></label><label class="selector-step"><span class="step-head"><span class="step-num">3</span>${escape(t(locale, "stepYear"))}</span><select id="sel-year" disabled><option value="">${escape(t(locale, "phYear"))}</option></select></label><label class="selector-step"><span class="step-head"><span class="step-num">4</span>Generation</span><select id="sel-generation" disabled><option value="">Select generation</option></select></label><label class="selector-step"><span class="step-head"><span class="step-num">5</span>Body type</span><select id="sel-type" disabled><option value="">${escape(t(locale, "phType"))}</option></select></label><label class="selector-step"><span class="step-head"><span class="step-num">6</span>Vehicle version</span><select id="sel-engine" disabled><option value="">${escape(t(locale, "phEngine"))}</option></select></label></div><div id="sel-exact-wrap" hidden><label>Technical configuration<select id="sel-exact" disabled></select></label></div><div class="selector-actions"><span id="sel-summary" class="sel-status">Select an exact vehicle.</span><div class="selector-cta-group"><button type="button" id="sel-go" class="btn-hero-primary" disabled>Calculate Ownership Cost</button><span id="sel-workspace" hidden></span></div></div><div id="sel-recent-bar" class="recent-bar is-empty"><strong>${escape(t(locale, "recentLabel"))}</strong><span id="sel-recent-list" style="display:flex;flex-wrap:wrap;gap:6px"></span><button type="button" id="sel-recent-clear" class="recent-clear">${escape(t(locale, "clearHistory"))}</button></div></div><script type="application/json" id="vehicle-selector-data">${json}</script><script type="module">${selectorClientScript}</script></section>`;
}

function renderComparatorSection(scenarios, ownerInternal = false) {
  const visibleScenarios = filterVisibleScenarios(scenarios, null, ownerInternal);
  if (!visibleScenarios.length) return "";
  const json = JSON.stringify(visibleScenarios).replace(/</g, "\\u003c");
  return `<section class="tco-panel comparator" id="tco-comparator" role="region" aria-label="Side-by-Side EV Operating & Tax Cost Comparator"><h2>Side-by-Side EV Operating &amp; Tax Cost Comparator</h2><p class="muted">Compare up to 3 scenario-verified EVs on 5-year operating + statutory tax costs only (energy, motor tax, maintenance, insurance, tyres, inspection). Purchase price, depreciation, and financing are excluded — not a complete ownership TCO figure. Mileage presets scale energy and tyres; any mileage other than 15,000 km/yr or a custom electricity tariff is flagged USER_ASSUMPTION.</p><div class="km-buttons no-print" id="tco-mileage" role="group" aria-label="Annual mileage presets">${renderMileageButtons(15000)}</div><div class="tariff-controls no-print" id="tco-tariff" role="group" aria-label="Electricity tariff adjustment">${renderTariffControls(null)}</div><div class="no-print"><button type="button" id="tco-clear-selection" class="clear-selection" disabled>Clear selection</button></div><div id="tco-comparator-body">${renderComparatorHtml(null)}</div></section><script type="application/json" id="tco-scenario-data">${json}</script><script type="module">${comparatorClientScript}</script>`;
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
  return `<details class="card" data-entry-id="${escape(safeRow.id)}"${open ? " open" : ""}><summary><strong>${renderCardCompareControls(safeRow)}${escape(safeRow.name)}</strong><span>${escape(safeRow.status)}</span></summary><dl class="details">${safeRow.fields.length ? safeRow.fields.map(([label, value]) => `<div><dt>${escape(label)}</dt><dd>${escape(value)}</dd></div>`).join("") : "<div><dt>Specifications</dt><dd>Not available in this record</dd></div>"}</dl>${safeRow.auditFields?.length ? `<details class="audit"><summary>Provenance, conflicts &amp; safeguards (${safeRow.auditFields.length})</summary><dl>${safeRow.auditFields.map(([label, value]) => `<div><dt>${escape(label)}</dt><dd>${escape(value)}</dd></div>`).join("")}</dl></details>` : ""}</details>`;
}

const CATALOGUE_PAGE_SIZE = 120;

export function page(data, url, options = {}) {
  const ownerInternal = data?.ownerInternal === true && options?.allowOwnerInternal === true;
  const databaseView = url.pathname === "/database" || options?.databaseView === true;
  if (!databaseView) {
    const locale = resolveLocale(url.searchParams.get("lang"));
    const makeParam = url.searchParams.get("make") ?? "";
    const qParam = url.searchParams.get("q") ?? "";
    const calcRows = qParam ? filterRows(data.rows, qParam, makeParam, "", "", "", "") : [];
    const selectedRow = calcRows.length === 1 ? calcRows[0] : null;
    const spotlight = selectedRow
      ? `<section class="spotlight-bar no-print" aria-label="Selected vehicle summary"><div><strong>${escape(selectedRow.name)}</strong><br><span class="muted">${escape(selectedRow.status)}</span></div><div class="spotlight-actions"><span class="muted">Choose an exact engine configuration in the selector above.</span></div></section>`
      : "";
    const nav = `<nav class="top-nav no-print" aria-label="Primary navigation"><a href="/" class="nav-link active">Ownership Calculator</a><a href="/database" class="nav-link">Vehicle Database</a></nav>`;
    return `<!doctype html><html lang="${escape(locale)}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex,nofollow"><title>CarAutopsy - Ownership Cost Calculator</title><style>${css}${APP_SHELL_CSS}</style></head><body>${renderAppHeader(locale)}${APP_SHELL_SCRIPT}<main><h1>Ownership Cost Calculator</h1><p class="muted">Select a vehicle below, then calculate its full ownership cost. All financial results are computed by the authoritative engine.</p>${renderSelectorHero(data, makeParam, locale)}${spotlight}</main></body></html>`;
  }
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
  const codeLookup = q.trim() ? lookupExactNationalCode(q, ROOT, ownerInternal) : { unmatchedRows: [] };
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
    [`${c.tco_scenario_count ?? "UNKNOWN"} EV Op. + Tax Scenarios`, buildUrl({ tco: "scenario" }), tcoFilter === "scenario"],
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

  const locale = resolveLocale(url.searchParams.get("lang"));
  const langUrl = code => buildUrl({
    q, make, category, segment, tco: tcoFilter, powertrain,
    sort: sort !== "default" ? sort : "",
    page: pageNum > 1 ? String(pageNum) : "",
    lang: code === "en" ? "" : code,
  });
  const langSwitcher = `<div class="lang-switcher" role="group" aria-label="Region language">${SUPPORTED_LOCALES.map(code => `<a href="${langUrl(code)}" class="lang-link${code === locale ? " active" : ""}" data-lang="${code}">${escape(LOCALE_LABELS[code])}</a>`).join("")}</div>`;
  const themePicker = `<select id="theme-select" class="theme-select" aria-label="${escape(t(locale, "themeLabel"))}">${THEMES.map(name => `<option value="${escape(name)}">${escape(THEME_LABELS[name])}</option>`).join("")}</select>`;
  const isExactVehicleView = Boolean(q && rows.length === 1 && rows[0].id === q);
  const directoryDrawer = `<details class="directory-drawer no-print" id="directory-drawer"${filterActive && !isExactVehicleView ? " open" : ""}><summary>${escape(t(locale, "directorySummary"))} (${c.distinct_manufacturers} ${escape(t(locale, "kpiManufacturers").toLowerCase())} · ${Number(c.unique_configurations ?? 0).toLocaleString("en-US")} ${escape(t(locale, "kpiConfigurations").toLowerCase())} · ${c.tco_ready_count ?? 0} ${escape(t(locale, "kpiTcoReady"))})</summary><p class="muted" style="margin-top:10px">${c.distinct_manufacturers} manufacturers · ${c.unique_configurations} configurations (avg field coverage ${c.average_completeness_score}%) · ${c.configs_with_price} with price · ${c.configs_with_power} with power · ${c.configs_with_battery} with battery · ${c.tco_ready_count ?? 0} statutory TCO-ready (${c.tco_near_ready_count ?? 0} near-ready) · FIRST100 families: ${c.first100_families_with_configs ?? "UNKNOWN"} of ${c.first100_families_total ?? "UNKNOWN"} populated, ${c.family_gaps ?? "UNKNOWN"} unpopulated gaps</p><p class="note">Missing fields are never invented or coerced to zero. European commercial stock is separated from Historical and Non-European research records. ${scopeNote}</p><nav class="pills no-print" aria-label="Quick filters">${quickPills}</nav><form class="filters no-print" action="/" method="get" aria-label="Inventory filters"><label>Search / Code<input name="q" value="${escape(q)}" placeholder="Tesla, XPeng, AXK103, 1CO101, TSN:ABK…"></label><label>Segment<select name="segment"><option value="">All segments</option>${segments.map(x => option(x, segment)).join("")}</select></label><label>Manufacturer<select name="make"><option value="">All manufacturers</option>${makes.map(x => option(x, make)).join("")}</select></label><label>Powertrain<select name="powertrain"><option value="">All powertrains</option>${powertrains.map(x => option(x, powertrain)).join("")}</select></label><label>TCO Readiness<select name="tco"><option value="">All readiness</option>${option("scenario", tcoFilter, `${c.tco_scenario_count ?? "UNKNOWN"} EV Operating & Tax Scenarios`)}${option("ready", tcoFilter, "TCO Ready (AT / DE)")}${option("near-ready", tcoFilter, `Near TCO-Ready (${c.tco_near_ready_count ?? 0})`)}${option("missing", tcoFilter, "EU Missing Statutory Fields")}${option("research", tcoFilter, "Research Only (not TCO-ready)")}</select></label><label>Record type<select name="category"><option value="">All record types</option>${categories.map(x => option(x, category)).join("")}</select></label><label>Sort<select name="sort">${option("default", sort, "Default (make & model)")}${option("price_asc", sort, "Price (low to high)")}${option("power_desc", sort, "Power (high to low)")}${option("completeness_desc", sort, "Field coverage (high to low)")}</select></label><button type="submit">Apply</button></form></details>`;
  const spotlightBanner = isExactVehicleView
    ? `<section class="spotlight-bar no-print" aria-label="Selected vehicle summary"><div><strong>${escape(rows[0].name)}</strong><br><span class="muted">${escape(rows[0].status)}</span></div><div class="spotlight-actions"><a href="/?lang=${encodeURIComponent(locale)}" class="btn-hero-secondary">Select for ownership calculation</a><a href="${langUrl(locale)}" class="reset-filters">${escape(t(locale, "clearHistory"))}</a></div></section>`
    : "";
  const catalogueBlock = `<p class="result">${rows.length} matching records${showing}${resetLink}</p><section id="catalogue" role="region" aria-label="Vehicle catalogue">${sections || emptyState}</section>${pagination}`;
  const mainBody = isExactVehicleView
    ? `${renderSelectorHero(data, make, locale)}${spotlightBanner}${catalogueBlock}${directoryDrawer}${renderTcoScenariosPanel(data.tcoScenarios, tcoFilter === "scenario", "", ownerInternal)}${renderComparatorSection(data.tcoScenarios, ownerInternal)}`
    : `${renderSelectorHero(data, make, locale)}${directoryDrawer}${renderTcoScenariosPanel(data.tcoScenarios, tcoFilter === "scenario", "", ownerInternal)}${renderComparatorSection(data.tcoScenarios, ownerInternal)}${catalogueBlock}`;

  return `<!doctype html><html lang="${escape(locale)}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex,nofollow"><title>CarAutopsy — ${escape(t(locale, "pageTitle"))}</title><style>${css}${APP_SHELL_CSS}</style></head><body>${renderAppHeader(locale,"database")}${APP_SHELL_SCRIPT}<main><h1>${escape(t(locale, "pageTitle"))}</h1>${mainBody}</main></body></html>`;
}

// The engine decides which years each picker record covers. On failure every
// record stays "production year unknown".
async function fetchYearProjection(rows, selectorRows) {
  const records = buildDiscoverySelectorIndex(rows, selectorRows)
    .map(r => ({ id: r.id, model_year_from: r.productionFrom, model_year_to: r.productionTo }));
  try {
    const response = await fetch(ENGINE_BASE + "/year-projection", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ records }), signal: AbortSignal.timeout(10000) });
    if (!response.ok) throw Error("Engine year projection unavailable");
    return (await response.json()).projection;
  } catch (error) {
    console.error("Year projection unavailable:", error.message);
    return {};
  }
}

async function fetchCanonicalSelectorRows() {
  const rows = [], ids = new Set();
  let total = null;
  for (let offset = 0; offset < 100000; offset += 100) {
    const response = await fetch(ENGINE_BASE + "/vehicles?limit=100&offset=" + offset, {signal:AbortSignal.timeout(10000)});
    if (!response.ok) throw Error("Engine catalogue unavailable");
    const page = await response.json();
    if (!Number.isInteger(page.total) || page.total < 0 || !Array.isArray(page.items) || page.offset !== offset) throw Error("Invalid engine catalogue page");
    if (total === null) total = page.total;
    if (total !== page.total || page.items.length !== Math.min(100,total-offset)) throw Error("Incomplete engine catalogue");
    for (const item of page.items) {
      if (typeof item.variant_id !== "string" || ids.has(item.variant_id)) throw Error("Invalid or duplicate canonical identity");
      ids.add(item.variant_id); rows.push(item);
    }
    if (rows.length === total) return rows;
  }
  throw Error("Engine catalogue exceeded pagination bound");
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
    if (url.pathname === "/api/compare" && req.method === "GET") {
      res.setHeader("Content-Type", "application/json; charset=utf-8");
      try {
        const data = await loadInventory(ROOT, { allowOwnerInternal: false });
        res.end(JSON.stringify(await engineComparison(ENGINE_BASE, data.tcoScenarios, url.searchParams)));
      } catch (error) { console.error("Comparison failed:", error.message); res.statusCode = error.stale ? 409 : 503; res.end(JSON.stringify({ error: "comparison unavailable" })); }
      return;
    }
    if (url.pathname.startsWith("/engine/")) {
      if (!["GET", "HEAD", "POST"].includes(req.method)) { res.writeHead(405, { Allow: "GET, HEAD, POST" }); res.end(); return; }
      proxyEngine(req, res, url);
      return;
    }
    if (req.method !== "GET" && req.method !== "HEAD") { res.writeHead(405, { Allow: "GET, HEAD" }); res.end(); return; }
    if (url.pathname === "/favicon.ico") { res.writeHead(204); res.end(); return; }
    if (url.pathname === "/tco-compare.mjs" || url.pathname === "/financial-workspace.mjs" || url.pathname === "/vehicle-selector.mjs" || url.pathname === "/i18n.mjs" || url.pathname === "/themes.mjs" || url.pathname === "/app-shell.mjs") {
      const fileMap = {
        "/tco-compare.mjs": "./tco-compare.mjs",
        "/financial-workspace.mjs": "./financial-workspace.mjs",
        "/vehicle-selector.mjs": "./vehicle-selector.mjs",
        "/i18n.mjs": "./i18n.mjs",
        "/themes.mjs": "./themes.mjs",
        "/app-shell.mjs": "./app-shell.mjs",
      };
      res.setHeader("Content-Type", "text/javascript; charset=utf-8");
      res.writeHead(200);
      res.end(req.method === "HEAD" ? "" : await readFile(new URL(fileMap[url.pathname], import.meta.url), "utf8"));
      return;
    }
    if (url.pathname === "/api/vehicle-selector") {
      res.setHeader("Content-Type", "application/json; charset=utf-8");
      try {
        const data = await loadInventory(ROOT, { allowOwnerInternal: false });
        let rows = [];
        try { rows = await fetchCanonicalSelectorRows(); } catch (error) { console.error("Engine selector unavailable:", error.message); }
        const projection = await fetchYearProjection(data.rows, rows);
        const records = buildDiscoverySelectorIndex(data.rows, rows).map(r => ({ ...r, yearGroups: projection[r.id] ?? {} }));
        res.writeHead(200);
        res.end(req.method === "HEAD" ? "" : JSON.stringify({ count: records.length, total_configurations: data.counts.unique_configurations, engine_configurations: rows.length, records }));
      } catch (error) {
        console.error("Vehicle selector index failed:", error);
        res.writeHead(503);
        res.end(JSON.stringify({ error: "selector index unavailable" }));
      }
      return;
    }
    if (url.pathname === "/api/ownership-ledger") {
      res.setHeader("Content-Type","application/json; charset=utf-8");
      try {
        const id=url.searchParams.get("id"), market=url.searchParams.get("market");
        if (!id || !["AT","DE"].includes(market)) { res.writeHead(400); res.end(JSON.stringify({error:"Select a vehicle and registration country."})); return; }
        const data=await loadInventory(ROOT,{allowOwnerInternal:false});
        const row=data.rows.find(r=>r.id===id && r.category==="Vehicle configuration");
        if (!row) {res.writeHead(404);res.end(JSON.stringify({error:"Exact ledger configuration not found."}));return;}
        const fields=new Map(row.fields);
        const missing=[];
        if (!fields.get("Continuous electric power (30 min)") && String(row.powertrain).toLowerCase()==="bev") missing.push("Certified continuous motor power");
        if (market==="AT" && !fields.get("AT own weight (Eigengewicht)")) missing.push("Austrian statutory own weight");
        if (market==="DE" && !fields.get("Maximum permissible mass")) missing.push("Maximum permissible mass");
        if (!fields.get("Price ("+market+")")) missing.push("Market-specific acquisition offer");
        missing.push("Accepted exact engine configuration");
        const inputs=row.estimateInputs;
        let estimate=null;
        if(String(inputs?.powertrain).toLowerCase()==="bev") {
          const prices=inputs.prices.filter(p=>p.market===market && p.date).sort((a,b)=>String(b.date).localeCompare(String(a.date)));
          // Adapted in Batch 14: no hard-coded cross-edition specification fallback.
          // Only values recorded for this exact ledger configuration may be offered
          // as editable assumptions; anything absent remains a blocked input.
          estimate={gross_price_eur:prices[0]?.price??null, price_date:prices[0]?.date??null,
            own_weight_kg:inputs.ownWeight??inputs.curbWeight??null,
            maximum_mass_kg:inputs.maxMass??null,continuous_power_kw:inputs.continuousPower??null,
            consumption_kwh_100km:inputs.consumption??null,
            registration_date:new Date().toISOString().slice(0,10),
            note:"Editable scenario assumptions from this exact ledger record only, not verified registration values. Missing values block calculation; no other model, year, variant or market is substituted. German destination fees may be additional.",
            reference:null};
        }
        res.end(JSON.stringify({id:row.id,make:row.make,model:row.model,version:row.variant,market,missing,estimate,powertrain:String(row.powertrain).toLowerCase()}));
      } catch(error) {res.writeHead(503);res.end(JSON.stringify({error:"Vehicle ledger unavailable."}));}
      return;
    }
    if (url.pathname === "/workspace") {
      const select = url.searchParams.get("select");
      const market = url.searchParams.get("market");
      if (select) {
        const params = new URLSearchParams();
        params.set("select", select);
        if (market) params.set("market", market);
        if (url.searchParams.get("lang")) params.set("lang", resolveLocale(url.searchParams.get("lang")));
        res.writeHead(302, { Location: "/ownership?" + params.toString() });
        res.end();
        return;
      }
      res.writeHead(302, { Location: "/compare" });
      res.end();
      return;
    }
    if (url.pathname === "/ownership" || url.pathname === "/compare") {
      const single = url.pathname === "/ownership";
      res.setHeader("Content-Type", "text/html; charset=utf-8");
      res.writeHead(200);
      res.end(req.method === "HEAD" ? "" : renderWorkspacePage(single, resolveLocale(url.searchParams.get("lang"))));
      return;
    }
    if (url.pathname === "/database") {
      res.setHeader("Content-Type", "text/html; charset=utf-8");
      try { const data = await loadInventory(ROOT, { allowOwnerInternal: false }); try { data.selectorRecords = await fetchCanonicalSelectorRows(); } catch { data.selectorRecords = []; } data.yearProjection = await fetchYearProjection(data.rows, data.selectorRecords); res.end(req.method === "HEAD" ? "" : page(data, url, { allowOwnerInternal: false, databaseView: true })); }
      catch (error) { console.error("Inventory load failed:", error); res.statusCode = 503; res.end("<!doctype html><h1>Vehicle inventory could not be loaded</h1>"); }
      return;
    }
    if (url.pathname !== "/") { res.writeHead(302, { Location: "/" }); res.end(); return; }
    res.setHeader("Content-Type", "text/html; charset=utf-8");
    try {
      const data = await loadInventory(ROOT, { allowOwnerInternal: false });
      try { data.selectorRecords = await fetchCanonicalSelectorRows(); } catch (error) { data.selectorRecords = []; console.error("Engine selector unavailable:", error.message); }
      data.yearProjection = await fetchYearProjection(data.rows, data.selectorRecords);
      res.end(req.method === "HEAD" ? "" : page(data, url, { allowOwnerInternal: false }));
    } catch (error) { console.error("Inventory load failed:", error); res.statusCode = 503; res.end("<!doctype html><h1>Vehicle inventory could not be loaded</h1><p>Check the local terminal for the missing or invalid source file.</p>"); }
  });
  server.on("error", error => { console.error(error.message); process.exitCode = 1; });
  server.listen(port, "127.0.0.1", () => console.log("CarAutopsy inventory: http://127.0.0.1:" + port + "/"));
}
