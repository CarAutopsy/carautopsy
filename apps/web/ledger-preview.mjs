import http from "node:http";
import { loadInventory, filterRows, lookupExactNationalCode, ROOT } from "./ledger-data.mjs";
const args = process.argv.slice(2);
const portIndex = args.findIndex(a => a === "--port" || a === "-p");
const port = portIndex < 0 ? 3199 : Number(args[portIndex + 1]);
if (!Number.isInteger(port) || port < 1 || port > 65535) throw Error("Invalid port");
const escape = input => String(input ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const option = (value, selected, label = value) => `<option value="${escape(value)}"${value === selected ? " selected" : ""}>${escape(label)}</option>`;
const css = `*{box-sizing:border-box}body{margin:0;background:#f4f7f6;color:#172623;font:15px/1.5 system-ui,sans-serif}header{background:#142323;color:#fff;padding:18px max(20px,calc((100vw - 1220px)/2));display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}.brand{font-size:20px;font-weight:700}.tagline{font-size:13px;color:#b8d4cc}main{max-width:1220px;margin:auto;padding:24px 20px 60px}h1{font-size:clamp(26px,4vw,38px);margin:0 0 8px}p{margin:0 0 12px}.muted{color:#536762}.pills{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0}.pill{display:inline-block;padding:6px 12px;border-radius:999px;background:#fff;border:1px solid #b6cac3;text-decoration:none;font-size:13px;font-weight:600;color:#172623}.pill.active{background:#142323;border-color:#142323;color:#fff}.filters{display:grid;grid-template-columns:2fr 1fr 1fr 1fr 1fr 1fr auto;gap:10px;padding:16px;background:white;border:1px solid #d5e0dc;border-radius:12px;margin:16px 0}label{display:grid;gap:5px;font-weight:600;font-size:13px;min-width:0}input,select,button{font:inherit;border:1px solid #b6cac3;border-radius:6px;padding:9px;min-width:0;width:100%;background:#fff;color:#172623}button{background:#48b395;cursor:pointer;font-weight:700;align-self:end}a{color:#1b6a58}.tco-panel{background:#fff;border:1px solid #d5e0dc;border-radius:12px;padding:16px;margin:18px 0}.tco-panel summary{cursor:pointer;font-weight:700;font-size:16px}.tco-table{width:100%;border-collapse:collapse;margin-top:12px;font-size:13px}.tco-table th,.tco-table td{padding:8px 10px;border-bottom:1px solid #e6eeec;text-align:left}.tco-table th.num,.tco-table td.num{text-align:right}.make{margin:28px 0 8px;font-size:23px;border-bottom:2px solid #d5e0dc;padding-bottom:4px}.model-head{margin:16px 0 6px;font-size:16px;color:#245247}details.card{background:#fff;border:1px solid #d5e0dc;border-radius:8px;margin:7px 0;overflow:hidden}details.card>summary{cursor:pointer;padding:12px 15px;display:grid;grid-template-columns:minmax(0,1.4fr) minmax(0,1fr);gap:10px}summary::-webkit-details-marker{display:none}details.card>summary strong::before{content:"+ ";color:#287961}details.card[open]>summary strong::before{content:"− "}summary span{font-size:13px;color:#536762}.details{border-top:1px solid #e0e9e5;padding:12px 16px;display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px}dt{font-size:12px;color:#536762}dd{margin:0;font-weight:600;overflow-wrap:anywhere}.audit{border-top:1px dashed #d5e0dc;background:#f8fbfa;padding:8px 16px;font-size:12px;color:#536762}.audit summary{cursor:pointer;font-weight:600}.audit dl{margin:8px 0 0;display:grid;gap:6px}.audit dt{font-size:11px;color:#536762}.audit dd{font-weight:500}.note{padding:10px 12px;border-left:3px solid #48b395;background:#e8f4ef}.result{margin:16px 0;font-weight:650}@media(max-width:980px){.filters{grid-template-columns:1fr 1fr}}@media(max-width:700px){.filters{grid-template-columns:1fr}details.card>summary{grid-template-columns:1fr;gap:3px}.details{grid-template-columns:1fr 1fr}}`;

function buildUrl(paramsObj) {
  const sp = new URLSearchParams();
  for (const [k, v] of Object.entries(paramsObj)) {
    if (v) sp.set(k, v);
  }
  const qs = sp.toString();
  return qs ? `/?${qs}` : "/";
}

function renderTcoScenariosPanel(scenarios, isOpen) {
  if (!scenarios?.length) return "";
  const body = scenarios.map((s, idx) => {
    const opsOther = (s.maintenance_5y_eur + s.insurance_5y_eur + s.tyres_5y_eur + s.inspection_5y_eur).toFixed(2);
    return `<tr><td>${idx + 1}</td><td>${escape(s.market)}</td><td><a href="${buildUrl({ q: s.config_id })}">${escape(s.label)}</a></td><td class="num">€${Number(s.list_price_eur).toLocaleString("en-US")}</td><td class="num">€${Number(s.motor_tax_horizon_eur).toFixed(2)}</td><td class="num">€${Number(s.energy_5y_eur).toFixed(2)}</td><td class="num">€${Number(opsOther).toLocaleString("en-US")}</td><td class="num"><strong>€${Number(s.total_5y_eur).toLocaleString("en-US")}</strong></td><td class="num">€${Number(s.monthly_eur).toFixed(2)}</td><td>${escape(s.consumption_basis)} (${escape(s.consumption_kwh_100km)})</td><td>${escape(s.country_pack)}</td></tr>`;
  }).join("");
  return `<details class="tco-panel"${isOpen ? " open" : ""}><summary>First 10 Evidence-Supported European EV TCO Scenarios (AT &amp; DE draft statutory packs, 5y / 15,000 km yr)</summary><p class="muted" style="margin-top:8px">Calculated dynamically by <code>scripts/tco_engine.py</code> with <code>scenario_registration_date=2026-01-15</code>. No fabricated inputs; statutory depreciation omitted in v0.5.1 (totals show 5-year tax + operating cost excluding vehicle purchase price).</p><div style="overflow-x:auto"><table class="tco-table"><thead><tr><th>#</th><th>Market</th><th>Configuration</th><th class="num">List Price</th><th class="num">5y Tax</th><th class="num">5y Energy</th><th class="num">Maint/Ins/Tyre/Insp</th><th class="num">5y Op + Tax</th><th class="num">Monthly</th><th>Energy Basis</th><th>Pack</th></tr></thead><tbody>${body}</tbody></table></div></details>`;
}

function page(data, url) {
  const q = url.searchParams.get("q") ?? "";
  const make = url.searchParams.get("make") ?? "";
  const category = url.searchParams.get("category") ?? "";
  const segment = url.searchParams.get("segment") ?? "";
  const tcoFilter = url.searchParams.get("tco") ?? "";
  const powertrain = url.searchParams.get("powertrain") ?? "";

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

  const groupedByMake = new Map();
  for (const row of rows) {
    if (!groupedByMake.has(row.make)) groupedByMake.set(row.make, new Map());
    const byModel = groupedByMake.get(row.make);
    const modKey = row.model || row.name;
    if (!byModel.has(modKey)) byModel.set(modKey, []);
    byModel.get(modKey).push(row);
  }

  const sections = [...groupedByMake].map(([brand, byModel]) => {
    const brandTotal = [...byModel.values()].reduce((acc, arr) => acc + arr.length, 0);
    const modelBlocks = [...byModel].map(([modName, items]) => {
      const cards = items.map(row =>
        `<details class="card" data-entry-id="${escape(row.id)}"${rows.length <= 25 ? " open" : ""}><summary><strong>${escape(row.name)}</strong><span>${escape(row.status)}</span></summary><dl class="details">${row.fields.length ? row.fields.map(([label, value]) => `<div><dt>${escape(label)}</dt><dd>${escape(value)}</dd></div>`).join("") : "<div><dt>Specifications</dt><dd>Not available in this record</dd></div>"}</dl>${row.auditFields?.length ? `<details class="audit"><summary>Provenance, conflicts &amp; safeguards (${row.auditFields.length})</summary><dl>${row.auditFields.map(([label, value]) => `<div><dt>${escape(label)}</dt><dd>${escape(value)}</dd></div>`).join("")}</dl></details>` : ""}</details>`
      ).join("");
      return `<h3 class="model-head">${escape(modName)} <small class="muted">(${items.length})</small></h3>${cards}`;
    }).join("");
    return `<section><h2 class="make">${escape(brand)} <small class="muted">(${brandTotal})</small></h2>${modelBlocks}</section>`;
  }).join("");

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
    [`10 EV TCO Scenarios`, buildUrl({ tco: "scenario" }), tcoFilter === "scenario"],
    [`TCO Ready (${c.tco_ready_count ?? 0})`, buildUrl({ tco: "ready", segment: "European commercial" }), tcoFilter === "ready"],
    ["Tesla", buildUrl({ make: "Tesla", segment: "European commercial" }), make === "Tesla"],
    ["BYD", buildUrl({ make: "BYD", segment: "European commercial" }), make === "BYD"],
    ["XPeng", buildUrl({ make: "XPeng", segment: "European commercial" }), make === "XPeng"],
    ["EXEED (CN)", buildUrl({ make: "EXEED", segment: "Non-European research" }), make === "EXEED"],
  ].map(([label, href, active]) => `<a class="pill${active ? " active" : ""}" href="${href}">${escape(label)}</a>`).join("");

  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex,nofollow"><title>CarAutopsy — Consolidated vehicle database</title><style>${css}</style></head><body><header><span class="brand">CarAutopsy</span><span class="tagline">Evidence-Backed European Vehicle Inventory &amp; TCO Readiness</span></header><main><h1>Consolidated vehicle database</h1><p class="muted">Backed by consolidated inventory across MOTOR ATLAS, canonical catalogue, approximate candidates, ${c.nexus_eligible_issues} eligible NEXUS issues, and ${(c.sqlite_table_counts?.identifier_observations ?? 0).toLocaleString("en-US")} staged national/EU identifier observations.</p><p class="note">Missing fields are never invented or coerced to zero. European commercial stock is separated from Historical and Non-European research records. ${scopeNote}</p><div class="pills">${quickPills}</div><form class="filters" action="/" method="get"><label>Search / Code<input name="q" value="${escape(q)}" placeholder="Tesla, XPeng, AXK103, 1CO101, TSN:ABK…"></label><label>Segment<select name="segment"><option value="">All segments</option>${segments.map(x => option(x, segment)).join("")}</select></label><label>Manufacturer<select name="make"><option value="">All manufacturers</option>${makes.map(x => option(x, make)).join("")}</select></label><label>Powertrain<select name="powertrain"><option value="">All powertrains</option>${powertrains.map(x => option(x, powertrain)).join("")}</select></label><label>TCO Readiness<select name="tco"><option value="">All readiness</option>${option("scenario", tcoFilter, "10 EV TCO Scenarios")}${option("ready", tcoFilter, "TCO Ready (AT / DE)")}${option("missing", tcoFilter, "EU Missing Statutory Fields")}</select></label><label>Record type<select name="category"><option value="">All record types</option>${categories.map(x => option(x, category)).join("")}</select></label><button type="submit">Apply</button></form><p class="muted">${c.distinct_manufacturers} manufacturers · ${c.unique_configurations} configurations (avg field coverage ${c.average_completeness_score}%) · ${c.configs_with_price} with price · ${c.configs_with_power} with power · ${c.configs_with_battery} with battery · ${c.tco_ready_count ?? 0} statutory TCO-ready · ${c.family_gaps} unpopulated FIRST100 gaps</p>${renderTcoScenariosPanel(data.tcoScenarios, tcoFilter === "scenario")}<p class="result">${rows.length} matching records</p>${sections || "<p>No matching records.</p>"}</main></body></html>`;
}

const server = http.createServer(async (req, res) => {
  res.setHeader("Cache-Control", "no-store");
  res.setHeader("X-Content-Type-Options", "nosniff");
  res.setHeader("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'");
  if (req.method !== "GET" && req.method !== "HEAD") { res.writeHead(405, { Allow: "GET, HEAD" }); res.end(); return; }
  const url = new URL(req.url ?? "/", "http://127.0.0.1");
  if (url.pathname === "/favicon.ico") { res.writeHead(204); res.end(); return; }
  if (url.pathname !== "/") { res.writeHead(302, { Location: "/" }); res.end(); return; }
  res.setHeader("Content-Type", "text/html; charset=utf-8");
  try { const data = await loadInventory(); res.end(req.method === "HEAD" ? "" : page(data, url)); }
  catch (error) { console.error("Inventory load failed:", error); res.statusCode = 503; res.end("<!doctype html><h1>Vehicle inventory could not be loaded</h1><p>Check the local terminal for the missing or invalid source file.</p>"); }
});
server.on("error", error => { console.error(error.message); process.exitCode = 1; });
server.listen(port, "127.0.0.1", () => console.log("CarAutopsy inventory: http://127.0.0.1:" + port + "/"));
