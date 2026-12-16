// DACH-012 live ledger client. Presentation only: every financial figure is
// fetched fresh from the Python engine API (/api/ledger/calculate); this
// module never calculates TCO, depreciation or tax itself. Pure helpers are
// exported for node tests; DOM wiring runs only in a browser.
export function formatEUR(value) {
  if (value === null || value === undefined || value === "") return "—";
  const num = Number(value);
  if (!Number.isFinite(num)) return "—";
  return "€" + num.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export function formatNum(value, digits = 2) {
  if (value === null || value === undefined || value === "") return "—";
  const num = Number(value);
  if (!Number.isFinite(num)) return "—";
  return num.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

export function parsePairKey(key) {
  const parts = String(key || "").split("|");
  if (parts.length !== 3 || !parts.every(Boolean)) return null;
  return { market: parts[0], config_id: parts[1], ca_id: parts[2] };
}

// Build the API payload from raw form strings. Empty optional customer fields
// are omitted (never sent as null/NaN); the server validates everything again.
export function buildPayload(input) {
  const pair = parsePairKey(input.pairKey);
  if (!pair) return { error: "invalid pair key" };
  const payload = { ...pair, mode: input.mode };
  const num = (name, raw, required) => {
    if (raw === "" || raw === null || raw === undefined) {
      if (required) return { error: `${name} is required` };
      return undefined;
    }
    const value = Number(raw);
    if (!Number.isFinite(value) || typeof raw === "boolean") return { error: `${name} must be a finite number` };
    return value;
  };
  const annualKm = num("annual_km", input.annualKm, true);
  if (typeof annualKm === "object") return annualKm;
  payload.annual_km = annualKm;
  const years = num("years", input.years, true);
  if (typeof years === "object") return years;
  payload.years = years;
  const tariff = num("electricity_tariff_eur_kwh", input.tariff, true);
  if (typeof tariff === "object") return tariff;
  payload.electricity_tariff_eur_kwh = tariff;
  if (input.start) payload.ownership_start = String(input.start);
  const acq = num("customer_acquisition_price_eur", input.customerAcquisition, false);
  if (typeof acq === "object") return acq;
  if (acq !== undefined) payload.customer_acquisition_price_eur = acq;
  const resale = num("customer_resale_value_eur", input.customerResale, false);
  if (typeof resale === "object") return resale;
  if (resale !== undefined) payload.customer_resale_value_eur = resale;
  if (input.residualPct !== "" && input.residualPct !== null && input.residualPct !== undefined) {
    payload.residual_scenario_pct = Number(input.residualPct);
  }
  if (payload.customer_resale_value_eur !== undefined && payload.residual_scenario_pct !== undefined) {
    return { error: "send either a customer resale value or a residual scenario, not both" };
  }
  return { payload };
}

export function compareSelectionValid(keys) {
  return Array.isArray(keys) && keys.length >= 2 && keys.length <= 6;
}

if (typeof document !== "undefined") {
  const $ = id => document.getElementById(id);
  let calcSeq = 0;
  let calcController = null;
  let compareSeq = 0;
  let compareController = null;

  const showError = (box, text) => {
    const el = $(box);
    if (el) { el.textContent = text || ""; el.hidden = !text; }
  };

  function operatingRows(op) {
    if (!op) return "";
    const c = op.components_eur || {};
    const rows = [
      ["Electricity (5y)", c.electricity], ["Motor tax (horizon)", c.motor_tax],
      ["Insurance (5y)", c.insurance], ["Maintenance (5y)", c.maintenance],
      ["Tyres (5y)", c.tyres], ["Inspection (5y)", c.inspection],
      ["One-off tax included in operating total", c.one_off_tax],
      ["Operating total", op.total_eur], ["Monthly operating", op.monthly_eur],
      ["Operating per km", op.per_km_eur],
    ];
    return rows.map(([label, value]) => `<tr><th scope="row">${label}</th><td class="num">${label.includes("per km") ? formatNum(value, 4) : formatEUR(value)}</td></tr>`).join("");
  }

  function renderCalc(data) {
    const out = $("calc-results");
    if (!out) return;
    if (data.error) {
      out.innerHTML = "";
      showError("calc-error", `${data.error.code || "ERROR"}: ${data.error.message || data.error}`);
      return;
    }
    showError("calc-error", "");
    const own = data.ownership;
    const ownRows = own ? `
      <tr><th scope="row">Gross acquisition (${own.acquisition_basis})</th><td class="num">${formatEUR(own.acquisition_eur)}</td></tr>
      <tr><th scope="row">Estimated resale (${own.resale_basis})</th><td class="num">${formatEUR(own.resale_eur)}</td></tr>
      <tr><th scope="row">Depreciation (${own.depreciation_method})</th><td class="num">${formatEUR(own.depreciation_eur)}</td></tr>
      <tr><th scope="row">Running costs (one-off tax removed once if included)</th><td class="num">${formatEUR(own.running_costs_eur)}</td></tr>
      <tr><th scope="row">Ownership total</th><td class="num"><strong>${formatEUR(own.ownership_total_eur)}</strong></td></tr>
      <tr><th scope="row">Monthly ownership</th><td class="num">${formatEUR(own.monthly_ownership_eur)}</td></tr>
      <tr><th scope="row">Ownership per km</th><td class="num">${formatNum(own.per_km_ownership_eur, 4)}</td></tr>` : "";
    const blocked = data.status === "BLOCKED"
      ? `<p class="blocked-note" role="status"><strong>Ownership blocked — ${data.code}.</strong> ${data.reason}</p>` : "";
    const hypo = own && own.hypothetical_scenario
      ? `<p class="note">Hypothetical residual scenario — not a market forecast or verified valuation.</p>` : "";
    const pd = data.price_disclosure || {};
    const disclosures = `<p class="muted">Country pack ${data.operating?.country_pack || "—"} (draft, research only) · Engine ${data.engine?.version || "—"} @ ${(data.engine?.head || "").slice(0, 12)} · Ledger ${(data.engine?.ledger_head || "").slice(0, 12)} · Consumption: ${data.consumption?.basis || "—"} (${data.consumption?.evidence_quality || "—"}) · Ledger price ${formatEUR(pd.ledger_price_eur)} from ${pd.source_market || "—"} (${pd.price_origin || "—"}), date ${pd.price_date || "unknown"} (${pd.price_date_precision || "UNKNOWN"}) · Scope: ${data.scope || ""}</p>`;
    out.innerHTML = `${blocked}${hypo}<div class="table-scroll"><table class="tco-table" aria-label="Calculation result">
      ${operatingRows(data.operating)}${ownRows}</table></div>${disclosures}`;
  }

  async function submitCalc(mode, pairKey, extra = {}) {
    const form = $("calc-form");
    if (!form) return;
    const val = id => { const el = $(id); return el ? el.value.trim() : ""; };
    const built = buildPayload({
      pairKey, mode,
      annualKm: extra.annualKm ?? val("calc-annual-km"),
      years: extra.years ?? val("calc-years"),
      tariff: extra.tariff ?? val("calc-tariff"),
      start: val("calc-start"),
      customerAcquisition: extra.customerAcquisition ?? val("calc-customer-acquisition"),
      customerResale: extra.customerResale ?? val("calc-customer-resale"),
      residualPct: extra.residualPct ?? val("calc-residual-pct"),
    });
    if (built.error) { showError("calc-error", built.error); return; }
    const seq = ++calcSeq;
    if (calcController) calcController.abort();
    calcController = new AbortController();
    showError("calc-error", "");
    const results = $("calc-results");
    if (results) results.innerHTML = `<p class="muted" role="status">Calculating with the Python engine…</p>`;
    try {
      const res = await fetch("/api/ledger/calculate", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(built.payload), signal: calcController.signal,
      });
      const data = await res.json();
      if (seq !== calcSeq) return; // stale response: a newer request owns the panel
      renderCalc(data);
    } catch (err) {
      if (seq !== calcSeq || err.name === "AbortError") return;
      showError("calc-error", "Calculation request failed. Is the live ledger API running (npm run live)?");
      if (results) results.innerHTML = "";
    }
  }

  function selectedPairs() {
    return [...document.querySelectorAll(".ledger-compare-toggle:checked")]
      .map(box => box.dataset.pairKey).filter(Boolean);
  }

  function renderCompareInputs() {
    const wrap = $("compare-vehicle-inputs");
    if (!wrap) return;
    const keys = selectedPairs();
    wrap.innerHTML = keys.map(key => {
      const box = document.querySelector(`.ledger-compare-toggle[data-pair-key="${CSS.escape(key)}"]`);
      const label = box ? (box.dataset.label || key) : key;
      const price = box ? (box.dataset.price || "") : "";
      return `<div class="compare-vehicle"><strong>${label}</strong>
        <label>Acquisition €<input type="number" min="0" step="0.01" class="cmp-acq" data-pair-key="${key}" placeholder="${price ? `ledger ${price}` : "customer price"}"></label>
        <label>Resale €<input type="number" min="0" step="0.01" class="cmp-resale" data-pair-key="${key}" placeholder="customer / scenario"></label>
        <label>Scenario<select class="cmp-pct" data-pair-key="${key}"><option value="">—</option><option>30</option><option>40</option><option>50</option></select></label></div>`;
    }).join("");
    const status = $("compare-status");
    if (status) status.textContent = keys.length === 0 ? "" :
      `${keys.length} selected — common inputs apply to all; acquisition/resale stay per vehicle.`;
  }

  async function runComparison() {
    const keys = selectedPairs();
    const out = $("compare-results");
    if (!compareSelectionValid(keys)) {
      showError("compare-error", "Select 2–6 operating-eligible vehicles to compare.");
      return;
    }
    const val = id => { const el = $(id); return el ? el.value.trim() : ""; };
    const seq = ++compareSeq;
    if (compareController) compareController.abort();
    compareController = new AbortController();
    showError("compare-error", "");
    if (out) out.innerHTML = `<p class="muted" role="status">Calculating comparison with the Python engine…</p>`;
    const results = await Promise.all(keys.map(async key => {
      const acqEl = document.querySelector(`.cmp-acq[data-pair-key="${CSS.escape(key)}"]`);
      const resaleEl = document.querySelector(`.cmp-resale[data-pair-key="${CSS.escape(key)}"]`);
      const pctEl = document.querySelector(`.cmp-pct[data-pair-key="${CSS.escape(key)}"]`);
      const built = buildPayload({
        pairKey: key, mode: "ownership",
        annualKm: val("cmp-annual-km") || "15000", years: val("cmp-years") || "5",
        tariff: val("cmp-tariff") || "0.30", start: val("cmp-start") || "2026-12-16",
        customerAcquisition: acqEl ? acqEl.value.trim() : "",
        customerResale: resaleEl ? resaleEl.value.trim() : "",
        residualPct: pctEl ? pctEl.value : "",
      });
      if (built.error) return { key, error: built.error };
      try {
        const res = await fetch("/api/ledger/calculate", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify(built.payload), signal: compareController.signal,
        });
        return await res.json();
      } catch (err) {
        return { key, error: String(err) };
      }
    }));
    if (seq !== compareSeq) return; // stale comparison must not overwrite a newer one
    if (!out) return;
    const head = results.map(r => {
      const p = r.pair || {};
      return `<th scope="col">${p.make || ""} ${p.model || ""}<br>${p.market || key} · ${p.config_id || ""}</th>`;
    }).join("");
    const row = (label, fn) => `<tr><th scope="row">${label}</th>${results.map(fn).join("")}</tr>`;
    const cell = v => `<td class="num">${v}</td>`;
    const ownCell = r => r.ownership ? formatEUR(r.ownership.ownership_total_eur)
      : `<span class="blocked-note">Blocked — ${r.code || "error"}</span>`;
    out.innerHTML = `<p class="muted">Common mileage/duration/tariff applied to all. Incomplete ownership is never ranked as cheaper than complete ownership; no ranking is shown.</p>
      <div class="table-scroll"><table class="tco-table" aria-label="Vehicle comparison">
      <thead><tr><th scope="col">Component</th>${head}</tr></thead><tbody>
      ${row("Operating total", r => cell(r.operating ? formatEUR(r.operating.total_eur) : "—"))}
      ${row("Monthly operating", r => cell(r.operating ? formatEUR(r.operating.monthly_eur) : "—"))}
      ${row("Electricity", r => cell(r.operating ? formatEUR(r.operating.components_eur.electricity) : "—"))}
      ${row("Motor tax", r => cell(r.operating ? formatEUR(r.operating.components_eur.motor_tax) : "—"))}
      ${row("Insurance", r => cell(r.operating ? formatEUR(r.operating.components_eur.insurance) : "—"))}
      ${row("Maintenance", r => cell(r.operating ? formatEUR(r.operating.components_eur.maintenance) : "—"))}
      ${row("Tyres", r => cell(r.operating ? formatEUR(r.operating.components_eur.tyres) : "—"))}
      ${row("Inspection", r => cell(r.operating ? formatEUR(r.operating.components_eur.inspection) : "—"))}
      ${row("One-off tax", r => cell(r.operating ? formatEUR(r.operating.components_eur.one_off_tax) : "—"))}
      ${row("Country pack", r => cell(r.operating ? r.operating.country_pack : "—"))}
      ${row("Acquisition", r => cell(r.ownership ? formatEUR(r.ownership.acquisition_eur) : "—"))}
      ${row("Resale basis", r => cell(r.ownership ? r.ownership.resale_basis : (r.code || "—")))}
      ${row("Depreciation", r => cell(r.ownership ? formatEUR(r.ownership.depreciation_eur) : "—"))}
      ${row("Ownership total", r => cell(ownCell(r)))}
      ${row("Monthly ownership", r => cell(r.ownership ? formatEUR(r.ownership.monthly_ownership_eur) : "—"))}
      ${row("Ownership per km", r => cell(r.ownership ? formatNum(r.ownership.per_km_ownership_eur, 4) : "—"))}
      </tbody></table></div>`;
  }

  document.addEventListener("DOMContentLoaded", () => {
    const form = $("calc-form");
    if (form) {
      const pairKey = form.dataset.pairKey;
      $("calc-operating")?.addEventListener("click", () => submitCalc("operating", pairKey));
      $("calc-ownership")?.addEventListener("click", () => submitCalc("ownership", pairKey));
    }
    document.addEventListener("change", event => {
      const box = event.target.closest(".ledger-compare-toggle");
      if (!box) return;
      const keys = selectedPairs();
      if (keys.length > 6) {
        box.checked = false;
        showError("compare-error", "Comparison is limited to 6 vehicles.");
        return;
      }
      showError("compare-error", "");
      renderCompareInputs();
    });
    $("compare-run")?.addEventListener("click", () => { runComparison(); });
    const filters = $("ledger-filters");
    const countEl = $("ledger-count");
    if (filters && countEl) {
      let timer = null;
      const updateCount = () => {
        const params = new URLSearchParams(new FormData(filters));
        params.delete("calc");
        fetch(`/api/ledger/pairs?${params.toString()}`)
          .then(res => res.json())
          .then(data => {
            if (data.counts) countEl.textContent =
              `${data.counts.pairs} matching pairs · ${data.counts.groups_unique_ca_ids} vehicles · AT ${data.counts.AT} · DE ${data.counts.DE} · ${data.counts.operating} operating candidates`;
          }).catch(() => {});
      };
      filters.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(updateCount, 200); });
      filters.addEventListener("change", () => { clearTimeout(timer); timer = setTimeout(updateCount, 50); });
    }
  });
}

if (typeof window !== "undefined") {
  window.__dach012LedgerClient = true;
}
