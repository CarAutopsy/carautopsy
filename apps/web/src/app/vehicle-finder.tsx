"use client";
// "Find a vehicle" window: filter by price, battery, efficiency and power, rank
// by energy cost per km and other measures, and load a vehicle with one click.
// The top three of the chosen ranking are marked as nominees.
import { useMemo, useRef, useState } from "react";
import { BrandLogo } from "../components/BrandName";
import { useWindows } from "./desktop";
import { type FinderItem, type FinderRow, type SortKey, findVehicles } from "../lib/finder";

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

async function estimateOne(item: FinderItem, market: string, scenario: FinderScenario): Promise<Full | string> {
  const price = item.markets?.[market]?.price?.prefill;
  const inputs: Record<string, number | null | undefined> = { gross_price_eur: price };
  for (const [k, src] of ENGINE_FIELDS) inputs[k] = item.values[src];
  const missing = Object.entries(inputs).filter(([, v]) => v == null).map(([k]) => k);
  if (missing.length) return `missing ${missing.join(", ")}`;
  const { finance, ...sc } = scenario;
  const res = await fetch("/api/shadow/estimate", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({
    ca_id: item.ca_id, market, inputs, acknowledged_uncertain_inputs: true,
    confirmed_fields: ["gross_price_eur", ...ENGINE_FIELDS.map(([k]) => k)], scenario: sc, finance }) });
  const body = await res.json();
  const f = body?.finance;
  if (!res.ok || typeof f?.eurPerKm !== "number") return String(body?.error ?? `engine refused (${res.status})`);
  return { perKm: f.eurPerKm, monthly: typeof f.monthlyEur === "number" ? f.monthlyEur : null, total: typeof f.completeTotalEur === "number" ? f.completeTotalEur : null };
}

const n = (s: string) => (s.trim() === "" ? null : Number(s.replace(",", ".")));
const fmt = (v: number | null, digits = 0, unit = "") => (v == null ? "–" : `${v.toLocaleString("de-AT", { maximumFractionDigits: digits, minimumFractionDigits: digits })}${unit}`);
const eur0 = (v: number | null) => (v == null ? "–" : v.toLocaleString("de-AT", { style: "currency", currency: "EUR", maximumFractionDigits: 0 }));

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

export function VehicleFinder({ items, market, tariff, scenario, onPick }: { items: FinderItem[]; market: string; tariff: string; scenario: FinderScenario; onPick: (item: FinderItem) => void }) {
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
      </div>
      <div className="finder-table-wrap">
        <table className="finder-table">
          <thead><tr><th aria-label="Rank" /><th>Vehicle</th><th>Full cost / km</th><th>Per month</th><th>Price</th><th>Battery</th><th>Consumption</th><th>Range (est.)</th><th>Energy / km</th><th>Energy / 100 km</th><th>Power</th></tr></thead>
          <tbody>
            {rows.slice(0, shown).map((r, i) => (
              <tr key={r.item.inventory_config_id} tabIndex={0} onClick={() => pick(r.item)} onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(r.item); } }} title="Load this vehicle into the calculator">
                <td className="medal">{i < 3 && ranked(r) ? MEDALS[i] : <span className="tag">{i + 1}</span>}</td>
                <td><span className="finder-name"><BrandLogo make={r.item.make} size={20} /> <b>{r.item.make} {r.item.model}</b> <span className="tag">{r.item.variant ?? ""}</span></span></td>
                <td data-testid="finder-full-cell">{r.fullPerKm != null ? <b>{r.fullPerKm.toFixed(2).replace(".", ",")} €</b> : current.errors[r.item.inventory_config_id] ? <span className="tag" title={current.errors[r.item.inventory_config_id]}>n/a</span> : "–"}</td>
                <td>{eur0(current.full[r.item.inventory_config_id]?.monthly ?? null)}</td>
                <td>{eur0(r.price)}</td>
                <td>{fmt(r.battery, 1, " kWh")}</td>
                <td>{fmt(r.consumption, 1)}</td>
                <td>{fmt(r.rangeKm, 0, " km")}</td>
                <td><b>{r.energyPerKm == null ? "–" : `${r.energyPerKm.toFixed(3).replace(".", ",")} €`}</b></td>
                <td>{r.energyPerKm == null ? "–" : `${(r.energyPerKm * 100).toFixed(2).replace(".", ",")} €`}</td>
                <td>{fmt(r.power, 0, " kW")}</td>
              </tr>
            ))}
            {!rows.length && <tr><td colSpan={11} className="tag">No vehicle matches these filters. Widen a range or reset the filters.</td></tr>}
          </tbody>
        </table>
      </div>
      {rows.length > shown && <button type="button" className="chip" onClick={() => setShown((s) => s + PAGE)}>Show {Math.min(PAGE, rows.length - shown)} more</button>}
    </div>
  );
}
