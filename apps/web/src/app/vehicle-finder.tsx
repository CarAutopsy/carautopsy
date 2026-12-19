"use client";
// "Find a vehicle" window: filter by price, battery, efficiency and power, rank
// by energy cost per km and other measures, and load a vehicle with one click.
// The top three of the chosen ranking are marked as nominees.
import { useEffect, useMemo, useRef, useState } from "react";
import { BrandLogo } from "../components/BrandName";
import { formatEur } from "../lib/format";
import { useWindows } from "./desktop";
import { type FinderItem, type FinderRow, type SortKey, findVehicles } from "../lib/finder";
import { useLang } from "./lang";

const SORT_LABELS: Record<SortKey, string> = {
  full_per_km: "Full cost per km (lowest)",
  energy_per_km: "Energy cost per km (lowest)",
  price: "Price (lowest)",
  consumption: "Efficiency (lowest kWh/100 km)",
  battery: "Battery (largest)",
  range: "Estimated range (longest)",
  price_per_kwh: "Price per battery kWh (lowest)",
  power: "Power (highest)",
};
const MEDALS = ["🥇", "🥈", "🥉"];
const PAGE = 100;  // rows rendered before "Show more"; the table itself scrolls after about 10

/** The calculator's scenario, sent unchanged to the engine for every vehicle. */
export type FinderScenario = {
  registration_date: string; ownership_start: string; annual_km: string; years: string; electricity_tariff: string;
  finance: Record<string, unknown>;
};
type Full = { perKm: number; monthly: number | null; total: number | null };
const ENGINE_FIELDS = [["own_weight_kg", "at_own_weight_kg"], ["maximum_mass_kg", "gross_vehicle_weight_kg"], ["continuous_power_kw", "electric_continuous_power_kw"], ["consumption_kwh_100km", "wltp_consumption_kwh_100km"]] as const;

/** The part of the /api/shadow/estimate answer that the comparison shows. */
export type Estimate = {
  finance: { monthlyEur: number | null; eurPerKm: number | null; operatingTotalEur: number | null; operatingMonthlyEur: number | null; completeTotalEur: number | null; depreciationEur: number | null; interestEur: number | null; feesEur: number | null;
    acquisitionEur: number | null; residualEur: number | null; residualPct: number; financing: "cash" | "loan"; instalmentEur: number | null; downPaymentEur: number | null; instalmentCount: number; termMonths: number | null; settlementEur: number | null; instalmentsPaidInPeriod: number; nominalRatePct: number | null; cashShortfallEur: number | null };
  tco: Record<string, number | string | boolean>;
  period: { years: number; months: number; km_total: number; annual_km: number };
};

// One estimate request shared by the finder list and the comparison, so both use the same inputs and scenario.
async function requestEstimate(item: FinderItem, market: string, scenario: FinderScenario): Promise<Estimate | string> {
  const price = item.markets?.[market]?.price?.prefill;
  const inputs: Record<string, number | null | undefined> = { gross_price_eur: price };
  for (const [k, src] of ENGINE_FIELDS) inputs[k] = item.values[src];
  const missing = Object.entries(inputs).filter(([, v]) => v == null).map(([k]) => k);
  if (missing.length) return `missing ${missing.join(", ")}`;
  const { finance, ...sc } = scenario;
  let res: Response;
  try {
    res = await fetch("/api/shadow/estimate", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({
      ca_id: item.ca_id, market, inputs, acknowledged_uncertain_inputs: true,
      confirmed_fields: ["gross_price_eur", ...ENGINE_FIELDS.map(([k]) => k)], scenario: sc, finance }) });
  } catch {
    return "network failure";
  }
  let body: { finance?: Estimate["finance"]; error?: unknown; missing?: unknown } | null = null;
  try { body = await res.json(); } catch { /* handled as a refusal below */ }
  if (!res.ok || !body?.finance) {
    const base = String(body?.error ?? `engine refused (${res.status})`);
    return Array.isArray(body?.missing) && body.missing.length ? `${base}: missing ${body.missing.join(", ")}` : base;
  }
  return body as Estimate;
}

async function estimateOne(item: FinderItem, market: string, scenario: FinderScenario): Promise<Full | string> {
  const out = await requestEstimate(item, market, scenario);
  if (typeof out === "string") return out;
  const f = out.finance;
  if (typeof f.eurPerKm !== "number") return "engine refused (no cost per km)";
  return { perKm: f.eurPerKm, monthly: typeof f.monthlyEur === "number" ? f.monthlyEur : null, total: typeof f.completeTotalEur === "number" ? f.completeTotalEur : null };
}

const n = (s: string) => (s.trim() === "" ? null : Number(s.replace(",", ".")));
const fmt = (v: number | null, digits = 0, unit = "") => (v == null ? "–" : `${v.toLocaleString("de-AT", { maximumFractionDigits: digits, minimumFractionDigits: digits })}${unit}`);

function Pair({ label, unit, min, max, setMin, setMax }: { label: string; unit: string; min: string; max: string; setMin: (v: string) => void; setMax: (v: string) => void }) {
  return (
    <fieldset className="finder-range">
      <legend>{label} <span className="tag">({unit})</span></legend>
      <input inputMode="decimal" placeholder="min" aria-label={`${label} minimum`} value={min} onChange={(e) => setMin(e.target.value)} />
      <span aria-hidden>–</span>
      <input inputMode="decimal" placeholder="max" aria-label={`${label} maximum`} value={max} onChange={(e) => setMax(e.target.value)} />
    </fieldset>
  );
}

export function VehicleFinder({ items, market, tariff, scenario, onPick, compareIds, onToggleCompare, onCompare }: { items: FinderItem[]; market: string; tariff: string; scenario: FinderScenario; onPick: (item: FinderItem) => void; compareIds: string[]; onToggleCompare: (id: string) => void; onCompare: () => void }) {
  const lang = useLang();
  const eur = (v: number | null, digits = 0) => formatEur(v, lang, digits);
  const [pMin, setPMin] = useState(""); const [pMax, setPMax] = useState("");
  const [bMin, setBMin] = useState(""); const [bMax, setBMax] = useState("");
  const [cMin, setCMin] = useState(""); const [cMax, setCMax] = useState("");
  const [wMin, setWMin] = useState(""); const [wMax, setWMax] = useState("");
  const [sort, setSort] = useState<SortKey>("energy_per_km");
  const [onlyEstimable, setOnlyEstimable] = useState(true);
  const [shown, setShown] = useState(PAGE);
  const { setMin } = useWindows();
  // Picking a vehicle loads it and tucks this window away (the dock or the yellow light brings it back).
  const pick = (item: FinderItem) => { onPick(item); setMin("finder", true); };
  // Engine results are valid only for the scenario they were calculated with.
  const scenarioKey = JSON.stringify({ market, scenario });
  const [fullBy, setFullBy] = useState<{ key: string; full: Record<string, Full>; errors: Record<string, string> }>({ key: "", full: {}, errors: {} });
  const [busy, setBusy] = useState<{ done: number; total: number } | null>(null);
  const run = useRef(0);
  const current = fullBy.key === scenarioKey ? fullBy : { key: scenarioKey, full: {}, errors: {} };
  const fullPerKm = useMemo(() => Object.fromEntries(Object.entries(current.full).map(([k, v]) => [k, v.perKm])), [current.full]);

  const rows = useMemo(() => findVehicles(items, {
    market, tariff: n(tariff), sort, onlyEstimable, full: fullPerKm,
    price: { min: n(pMin), max: n(pMax) }, battery: { min: n(bMin), max: n(bMax) },
    consumption: { min: n(cMin), max: n(cMax) }, power: { min: n(wMin), max: n(wMax) },
  }), [items, market, tariff, sort, onlyEstimable, pMin, pMax, bMin, bMax, cMin, cMax, wMin, wMax, fullPerKm]);

  // Calculate the full cost for every listed vehicle not yet done (filtered list, at most 60 at a time), 3 at once.
  const calculateFull = async () => {
    const mine = ++run.current;
    const key = scenarioKey;
    const todo = rows.filter((r) => r.item.in_master && !(r.item.inventory_config_id in current.full) && !(r.item.inventory_config_id in current.errors)).slice(0, 60).map((r) => r.item);
    if (!todo.length) return;
    let done = 0;
    setBusy({ done, total: todo.length });
    const queue = [...todo];
    const worker = async () => {
      for (let it = queue.shift(); it; it = queue.shift()) {
        const out = await estimateOne(it, market, scenario).catch(() => "network failure");
        if (mine !== run.current) return;
        const id = it.inventory_config_id;
        setFullBy((prev) => {
          const base = prev.key === key ? prev : { key, full: {}, errors: {} };
          return typeof out === "string" ? { ...base, errors: { ...base.errors, [id]: out } } : { ...base, full: { ...base.full, [id]: out } };
        });
        setBusy({ done: ++done, total: todo.length });
      }
    };
    await Promise.all([worker(), worker(), worker()]);
    if (mine === run.current) { setBusy(null); setSort("full_per_km"); }
  };
  const nFull = Object.keys(current.full).length;

  const reset = () => { for (const f of [setPMin, setPMax, setBMin, setBMax, setCMin, setCMax, setWMin, setWMax]) f(""); setShown(PAGE); };
  const ranked = (r: FinderRow) => r[({ full_per_km: "fullPerKm", energy_per_km: "energyPerKm", price: "price", consumption: "consumption", battery: "battery", range: "rangeKm", price_per_kwh: "pricePerKwh", power: "power" } as const)[sort]] != null;

  return (
    <div className="finder" data-testid="vehicle-finder">
      <p className="tag">Filter the {items.length} configurations by what matters to you. Prices are the {market} research reference prices; energy cost per km uses your electricity tariff ({tariff} EUR/kWh) and the WLTP consumption. Range is estimated from usable battery and WLTP consumption. All values are unverified research data.</p>
      <div className="finder-filters">
        <Pair label="Price" unit="EUR" min={pMin} max={pMax} setMin={setPMin} setMax={setPMax} />
        <Pair label="Battery" unit="kWh usable" min={bMin} max={bMax} setMin={setBMin} setMax={setBMax} />
        <Pair label="Consumption" unit="kWh/100 km" min={cMin} max={cMax} setMin={setCMin} setMax={setCMax} />
        <Pair label="Power" unit="kW peak" min={wMin} max={wMax} setMin={setWMin} setMax={setWMax} />
        <label>Rank by<select name="finder_sort" value={sort} onChange={(e) => setSort(e.target.value as SortKey)}>{(Object.keys(SORT_LABELS) as SortKey[]).map((k) => <option key={k} value={k}>{SORT_LABELS[k]}</option>)}</select></label>
      </div>
      <div className="finder-bar">
        <label className="ack"><input type="checkbox" checked={onlyEstimable} onChange={(e) => setOnlyEstimable(e.target.checked)} /> Only vehicles that can be calculated</label>
        <span className="tag" data-testid="finder-count">{rows.length} matching</span>
        <button type="button" className="chip" onClick={reset}>Reset filters</button>
      </div>
      <div className="finder-bar finder-full">
        <button type="button" className="primary" onClick={calculateFull} disabled={!!busy} data-testid="finder-full">{busy ? `Calculating ${busy.done} of ${busy.total}…` : "Calculate full cost per km"}</button>
        <span className="tag">Runs the engine for the listed vehicles (up to 60 at a time) with your scenario: {scenario.years} years, {scenario.annual_km} km a year, {String(scenario.finance.type)} purchase, {String(scenario.finance.residual_pct)}% residual. Includes depreciation, energy, insurance, maintenance, tyres, inspection and tax. {nFull ? `${nFull} calculated.` : ""}</span>
        {compareIds.length >= 2 && <button type="button" className="primary" onClick={onCompare} data-testid="compare-open">{`Compare (${compareIds.length})`}</button>}
      </div>
      <div className="finder-table-wrap">
        <table className="finder-table">
          <thead><tr><th aria-label="Rank" /><th>Vehicle</th><th>Full cost / km</th><th>Per month</th><th>Price</th><th>Battery</th><th>Consumption</th><th>Range (est.)</th><th>Energy / km</th><th>Energy / 100 km</th><th>Power</th><th>Compare</th></tr></thead>
          <tbody>
            {rows.slice(0, shown).map((r, i) => (
              <tr key={r.item.inventory_config_id} tabIndex={0} onClick={() => pick(r.item)} onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(r.item); } }} title="Load this vehicle into the calculator">
                <td className="medal">{i < 3 && ranked(r) ? MEDALS[i] : <span className="tag">{i + 1}</span>}</td>
                <td><span className="finder-name"><BrandLogo make={r.item.make} size={20} /> <b>{r.item.make} {r.item.model}</b> <span className="tag">{r.item.variant ?? ""}</span></span></td>
                <td data-testid="finder-full-cell">{r.fullPerKm != null ? <b>{eur(r.fullPerKm, 2)}</b> : current.errors[r.item.inventory_config_id] ? <span className="tag" title={current.errors[r.item.inventory_config_id]}>n/a</span> : "–"}</td>
                <td>{eur(current.full[r.item.inventory_config_id]?.monthly ?? null)}</td>
                <td>{eur(r.price)}</td>
                <td>{fmt(r.battery, 1, " kWh")}</td>
                <td>{fmt(r.consumption, 1)}</td>
                <td>{fmt(r.rangeKm, 0, " km")}</td>
                <td><b>{eur(r.energyPerKm, 3)}</b></td>
                <td>{eur(r.energyPerKm == null ? null : r.energyPerKm * 100, 2)}</td>
                <td>{fmt(r.power, 0, " kW")}</td>
                <td className="finder-compare-cell" onClick={(e) => e.stopPropagation()} onKeyDown={(e) => e.stopPropagation()}>
                  <input type="checkbox" data-testid="compare-check" aria-label={`Compare ${r.item.make} ${r.item.model}`} title={!compareIds.includes(r.item.inventory_config_id) && compareIds.length >= 3 ? "Select up to 3 vehicles to compare" : undefined}
                    checked={compareIds.includes(r.item.inventory_config_id)} disabled={!compareIds.includes(r.item.inventory_config_id) && compareIds.length >= 3}
                    onChange={() => onToggleCompare(r.item.inventory_config_id)} />
                </td>
              </tr>
            ))}
            {!rows.length && <tr><td colSpan={12} className="tag">No vehicle matches these filters. Widen a range or reset the filters.</td></tr>}
          </tbody>
        </table>
      </div>
      {rows.length > shown && <button type="button" className="chip" onClick={() => setShown((s) => s + PAGE)}>Show {Math.min(PAGE, rows.length - shown)} more</button>}
    </div>
  );
}

const numOrNull = (v: unknown): number | null => (typeof v === "number" && Number.isFinite(v) ? v : null);

/** The Financing row text, worded as in the single result. */
function financingText(r: Estimate, eur: (v: number | null | undefined) => string): string {
  const f = r.finance;
  if (f.financing === "cash") return "Cash purchase, no interest or fees";
  return `Loan: down payment ${eur(f.downPaymentEur)}, ${f.instalmentsPaidInPeriod} instalments of ${eur(f.instalmentEur)} paid during your ${r.period.months} months of ownership (loan term ${f.termMonths} months), interest paid ${eur(f.interestEur)}; nominal rate ${f.nominalRatePct}%${(f.settlementEur ?? 0) > 0 ? ((f.cashShortfallEur ?? 0) > 0 ? `; the remaining loan balance of ${eur(f.settlementEur)} exceeds the assumed sale proceeds of ${eur(f.residualEur)}: CASH SHORTFALL of ${eur(f.cashShortfallEur)} to pay when you sell` : `; the remaining loan balance of ${eur(f.settlementEur)} is settled from the sale proceeds and is repayment, not an extra cost`) : ""}`;
}

type CompareRow = {
  key: string;
  label: string;
  get: (r: Estimate) => number | null;
  cost: (r: Estimate) => number | null;
  text?: (r: Estimate, eur: (v: number | null | undefined) => string) => string;
};

/** "Compare vehicles": one column per marked vehicle, in the same rows and wording as "Your result". */
export function CompareVehicles({ items, market, scenario, ids }: { items: FinderItem[]; market: string; scenario: FinderScenario; ids: string[] }) {
  const lang = useLang();
  const eur = (v: number | null | undefined, digits = 2) => formatEur(v, lang, digits);
  const selected = useMemo(() => ids.map((id) => items.find((i) => i.inventory_config_id === id)).filter((i): i is FinderItem => !!i), [ids, items]);
  const key = JSON.stringify({ market, scenario, ids });
  const [state, setState] = useState<{ key: string; byId: Record<string, Estimate | string> }>({ key: "", byId: {} });

  useEffect(() => {
    let cancelled = false;
    const keyNow = key;
    setState({ key: keyNow, byId: {} });
    const acc: Record<string, Estimate | string> = {};
    for (const item of selected) {
      requestEstimate(item, market, scenario)
        .catch(() => "network failure")
        .then((out) => {
          if (cancelled) return;
          acc[item.inventory_config_id] = out;
          setState({ key: keyNow, byId: { ...acc } });
        });
    }
    return () => { cancelled = true; };
    // biome-ignore lint/correctness/useExhaustiveDependencies: key captures market, scenario and selected ids
  }, [key]);

  const current = state.key === key ? state.byId : {};
  const entries = selected.map((item) => {
    const raw = current[item.inventory_config_id];
    if (typeof raw === "string") return { item, result: null, error: raw, loading: false };
    if (raw) return { item, result: raw, error: null, loading: false };
    return { item, result: null, error: null, loading: true };
  });

  const rep = entries.find((e) => e.result)?.result;
  const years = rep?.period.years ?? scenario.years;
  const residualPct = rep?.finance.residualPct ?? scenario.finance.residual_pct;
  const tco = (r: Estimate, k: string) => numOrNull(r.tco?.[k]);
  const rows: CompareRow[] = [
    { key: "monthly", label: "Economic cost per month", get: (r) => numOrNull(r.finance.monthlyEur), cost: (r) => numOrNull(r.finance.monthlyEur) },
    { key: "perkm", label: "Cost per kilometre", get: (r) => numOrNull(r.finance.eurPerKm), cost: (r) => numOrNull(r.finance.eurPerKm) },
    { key: "total", label: "Total economic cost", get: (r) => numOrNull(r.finance.completeTotalEur), cost: (r) => numOrNull(r.finance.completeTotalEur) },
    { key: "purchase", label: "Purchase price", get: (r) => numOrNull(r.finance.acquisitionEur), cost: (r) => numOrNull(r.finance.acquisitionEur) },
    { key: "residual", label: `Residual value after ${years} years (${residualPct}% of the price)`, get: (r) => numOrNull(r.finance.residualEur), cost: (r) => numOrNull(r.finance.residualEur) },
    { key: "depreciation", label: "Depreciation (price minus residual value)", get: (r) => numOrNull(r.finance.depreciationEur), cost: (r) => numOrNull(r.finance.depreciationEur) },
    { key: "financing", label: "Financing", get: () => null, cost: (r) => numOrNull(r.finance.interestEur),
      text: (r, e) => (r.finance.financing === "cash" || r.finance.financing === "loan" ? financingText(r, e) : "") },
    { key: "electricity", label: "Electricity", get: (r) => tco(r, "energy_5y_eur"), cost: (r) => tco(r, "energy_5y_eur") },
    { key: "insurance", label: "Insurance", get: (r) => tco(r, "insurance_5y_eur"), cost: (r) => tco(r, "insurance_5y_eur") },
    { key: "maintenance", label: "Maintenance", get: (r) => tco(r, "maintenance_5y_eur"), cost: (r) => tco(r, "maintenance_5y_eur") },
    { key: "tyres", label: "Tyres", get: (r) => tco(r, "tyres_5y_eur"), cost: (r) => tco(r, "tyres_5y_eur") },
    { key: "inspection", label: "Inspection", get: (r) => tco(r, "inspection_5y_eur"), cost: (r) => tco(r, "inspection_5y_eur") },
    { key: "tax", label: "Motor-related tax", get: (r) => tco(r, "motor_tax_horizon_eur"), cost: (r) => tco(r, "motor_tax_horizon_eur") },
  ];

  const cheapestMetric = (r: Estimate) => numOrNull(r.finance.completeTotalEur) ?? numOrNull(r.finance.monthlyEur);
  const cheapest = entries.reduce<(typeof entries)[number] | null>((best, e) => {
    if (!e.result) return best;
    const v = cheapestMetric(e.result);
    if (v == null) return best;
    if (!best?.result) return e;
    const bv = cheapestMetric(best.result);
    return bv == null || v < bv ? e : best;
  }, null);

  return (
    <div className="compare" data-testid="compare-vehicles">
      <p className="tag">All vehicles use the scenario currently set on this page: {scenario.years} years, {scenario.annual_km} km a year, tariff {scenario.electricity_tariff} EUR/kWh, {String(scenario.finance.residual_pct)}% residual, {String(scenario.finance.type)} purchase.</p>
      <div className="compare-wrap">
        <table className="compare-table">
          <thead>
            <tr>
              <th scope="col" className="compare-corner"><span className="sr-only">Measure</span></th>
              {entries.map((e) => {
                const verified = !!e.item.markets?.[market]?.selector?.verified_eligible;
                return (
                  <th scope="col" key={e.item.inventory_config_id} className="compare-vehicle-col" data-testid={`compare-col-${e.item.inventory_config_id}`}>
                    <span className="compare-vehicle"><BrandLogo make={e.item.make} size={20} /> <b>{e.item.make} {e.item.model}</b> <span className="tag">{e.item.variant ?? ""}</span></span>
                    <span className="tag compare-label">{`verified: ${verified ? "yes" : "no"}`}</span>
                    <span className="tag compare-label">Illustrative estimate based on your assumptions. Not verified, not a quotation.</span>
                    {e.error && <span className="missing compare-label">{e.error}</span>}
                    {e.loading && <span className="tag compare-label">Loading comparison…</span>}
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => {
              const costs = entries.map((e) => (e.result ? row.cost(e.result) : null));
              const present = costs.filter((v): v is number => v != null);
              const best = present.length ? Math.min(...present) : null;
              return (
                <tr key={row.key} data-row={row.key}>
                  <th scope="row" className="compare-rowlabel">{row.label}</th>
                  {entries.map((e, i) => {
                    if (e.loading) return <td key={e.item.inventory_config_id} className="compare-cell">…</td>;
                    if (!e.result) return <td key={e.item.inventory_config_id} className="compare-cell"><span className="compare-missing">–</span> <span className="tag">no result</span></td>;
                    if (row.text) {
                      const t = row.text(e.result, (v) => eur(v));
                      if (!t) return <td key={e.item.inventory_config_id} className="compare-cell"><span className="compare-missing">–</span> <span className="tag">not in the engine result</span></td>;
                      const isBest = costs[i] != null && best != null && Math.abs((costs[i] as number) - best) < 1e-9;
                      return <td key={e.item.inventory_config_id} className={`compare-cell compare-text${isBest ? " compare-best" : ""}`} data-best={isBest ? "true" : undefined} title={isBest ? "Cheapest" : undefined}>{t}</td>;
                    }
                    const v = row.get(e.result);
                    if (v == null) return <td key={e.item.inventory_config_id} className="compare-cell"><span className="compare-missing">–</span> <span className="tag">not in the engine result</span></td>;
                    const isBest = best != null && Math.abs(v - best) < 1e-9;
                    return <td key={e.item.inventory_config_id} className={`compare-cell${isBest ? " compare-best" : ""}`} data-best={isBest ? "true" : undefined} title={isBest ? "Cheapest" : undefined}>{eur(v)}</td>;
                  })}
                </tr>
              );
            })}
          </tbody>
          <tfoot>
            <tr className="compare-diffrow">
              <th scope="row" className="compare-rowlabel">Difference from cheapest</th>
              {entries.map((e) => {
                if (e.loading) return <td key={e.item.inventory_config_id} className="compare-cell">…</td>;
                if (!e.result) return <td key={e.item.inventory_config_id} className="compare-cell">–</td>;
                if (cheapest?.item.inventory_config_id === e.item.inventory_config_id) return <td key={e.item.inventory_config_id} className="compare-cell compare-cheapest">Cheapest</td>;
                const c = cheapest?.result;
                if (!c) return <td key={e.item.inventory_config_id} className="compare-cell">–</td>;
                const dm = numOrNull(e.result.finance.monthlyEur) != null && numOrNull(c.finance.monthlyEur) != null
                  ? (e.result.finance.monthlyEur as number) - (c.finance.monthlyEur as number) : null;
                const dt = numOrNull(e.result.finance.completeTotalEur) != null && numOrNull(c.finance.completeTotalEur) != null
                  ? (e.result.finance.completeTotalEur as number) - (c.finance.completeTotalEur as number) : null;
                if (dm == null && dt == null) return <td key={e.item.inventory_config_id} className="compare-cell">– <span className="tag">not in the engine result</span></td>;
                const parts: string[] = [];
                if (dm != null) parts.push(`${dm >= 0 ? "+ " : ""}${eur(dm, 0)} / month`);
                if (dt != null) parts.push(`${dt >= 0 ? "+ " : ""}${eur(dt, 0)} total`);
                return <td key={e.item.inventory_config_id} className="compare-cell compare-delta">{parts.join(" · ")}</td>;
              })}
            </tr>
          </tfoot>
        </table>
      </div>
    </div>
  );
}
