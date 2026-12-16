"use client";
// "Find a vehicle" window: filter by price, battery, efficiency and power, rank
// by energy cost per km and other measures, and load a vehicle with one click.
// The top three of the chosen ranking are marked as nominees.
import { useMemo, useState } from "react";
import { BrandLogo } from "../components/BrandName";
import { type FinderItem, type FinderRow, type SortKey, findVehicles } from "../lib/finder";

const SORT_LABELS: Record<SortKey, string> = {
  energy_per_km: "Energy cost per km (lowest)",
  price: "Price (lowest)",
  consumption: "Efficiency (lowest kWh/100 km)",
  battery: "Battery (largest)",
  range: "Estimated range (longest)",
  price_per_kwh: "Price per battery kWh (lowest)",
  power: "Power (highest)",
};
const MEDALS = ["🥇", "🥈", "🥉"];
const PAGE = 25;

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

export function VehicleFinder({ items, market, tariff, onPick }: { items: FinderItem[]; market: string; tariff: string; onPick: (item: FinderItem) => void }) {
  const [pMin, setPMin] = useState(""); const [pMax, setPMax] = useState("");
  const [bMin, setBMin] = useState(""); const [bMax, setBMax] = useState("");
  const [cMin, setCMin] = useState(""); const [cMax, setCMax] = useState("");
  const [wMin, setWMin] = useState(""); const [wMax, setWMax] = useState("");
  const [sort, setSort] = useState<SortKey>("energy_per_km");
  const [onlyEstimable, setOnlyEstimable] = useState(true);
  const [shown, setShown] = useState(PAGE);

  const rows = useMemo(() => findVehicles(items, {
    market, tariff: n(tariff), sort, onlyEstimable,
    price: { min: n(pMin), max: n(pMax) }, battery: { min: n(bMin), max: n(bMax) },
    consumption: { min: n(cMin), max: n(cMax) }, power: { min: n(wMin), max: n(wMax) },
  }), [items, market, tariff, sort, onlyEstimable, pMin, pMax, bMin, bMax, cMin, cMax, wMin, wMax]);

  const reset = () => { for (const f of [setPMin, setPMax, setBMin, setBMax, setCMin, setCMax, setWMin, setWMax]) f(""); setShown(PAGE); };
  const ranked = (r: FinderRow) => r[({ energy_per_km: "energyPerKm", price: "price", consumption: "consumption", battery: "battery", range: "rangeKm", price_per_kwh: "pricePerKwh", power: "power" } as const)[sort]] != null;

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
      <div className="finder-table-wrap">
        <table className="finder-table">
          <thead><tr><th aria-label="Rank" /><th>Vehicle</th><th>Price</th><th>Battery</th><th>Consumption</th><th>Range (est.)</th><th>Energy / km</th><th>Energy / 100 km</th><th>Power</th></tr></thead>
          <tbody>
            {rows.slice(0, shown).map((r, i) => (
              <tr key={r.item.inventory_config_id} tabIndex={0} onClick={() => onPick(r.item)} onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onPick(r.item); } }} title="Load this vehicle into the calculator">
                <td className="medal">{i < 3 && ranked(r) ? MEDALS[i] : <span className="tag">{i + 1}</span>}</td>
                <td><span className="finder-name"><BrandLogo make={r.item.make} size={20} /> <b>{r.item.make} {r.item.model}</b> <span className="tag">{r.item.variant ?? ""}</span></span></td>
                <td>{eur0(r.price)}</td>
                <td>{fmt(r.battery, 1, " kWh")}</td>
                <td>{fmt(r.consumption, 1)}</td>
                <td>{fmt(r.rangeKm, 0, " km")}</td>
                <td><b>{r.energyPerKm == null ? "–" : `${r.energyPerKm.toFixed(3).replace(".", ",")} €`}</b></td>
                <td>{r.energyPerKm == null ? "–" : `${(r.energyPerKm * 100).toFixed(2).replace(".", ",")} €`}</td>
                <td>{fmt(r.power, 0, " kW")}</td>
              </tr>
            ))}
            {!rows.length && <tr><td colSpan={9} className="tag">No vehicle matches these filters. Widen a range or reset the filters.</td></tr>}
          </tbody>
        </table>
      </div>
      {rows.length > shown && <button type="button" className="chip" onClick={() => setShown((s) => s + PAGE)}>Show {Math.min(PAGE, rows.length - shown)} more</button>}
    </div>
  );
}
