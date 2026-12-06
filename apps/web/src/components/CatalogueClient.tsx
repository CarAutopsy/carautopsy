"use client";

import { useEffect, useMemo, useState } from "react";
import type { EngineVehicle } from "../lib/engine";

type Coverage = {
  catalog_variant_count?: number;
  ledger_count: number;
  accepted_count: number;
  rejected_count: number;
  country_pack_status: string;
};

export default function CatalogueClient() {
  const [items, setItems] = useState<EngineVehicle[]>([]);
  const [coverage, setCoverage] = useState<Coverage | null>(null);
  const [query, setQuery] = useState("");
  const [make, setMake] = useState("");
  const [model, setModel] = useState("");
  const [year, setYear] = useState("");
  const [powertrain, setPowertrain] = useState("");
  const [bodyStyle, setBodyStyle] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState<string[]>([]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    Promise.all([
      fetch(`/api/vehicles?q=${encodeURIComponent(query)}&make=${encodeURIComponent(make)}&model=${encodeURIComponent(model)}&year=${encodeURIComponent(year)}&powertrain=${encodeURIComponent(powertrain)}&body_style=${encodeURIComponent(bodyStyle)}`).then((r) => r.json()),
      fetch("/api/coverage").then((r) => r.json()),
    ])
      .then(([vehicles, cov]) => {
        if (!active) return;
        setItems(vehicles.items || []);
        setCoverage(cov);
        setError(vehicles.error || cov.error || null);
      })
      .catch((e) => active && setError(String(e)))
      .finally(() => active && setLoading(false));
    return () => {
      active = false;
    };
  }, [query, make, model, year, powertrain, bodyStyle]);

  const makes = useMemo(() => Array.from(new Set(items.map((i) => i.make).filter(Boolean))) as string[], [items]);

  function toggle(id: string) {
    setSelected((current) =>
      current.includes(id) ? current.filter((value) => value !== id) : [...current, id].slice(0, 4),
    );
  }

  return (
    <main id="main-content" className="container page-stack">
      <header className="page-heading">
        <p className="eyebrow">Vehicle catalogue</p>
        <h1>Canonical variants from the CarAutopsy ledger.</h1>
        <p className="muted">
          {coverage
            ? `${coverage.catalog_variant_count ?? coverage.ledger_count} catalog variants; ${coverage.accepted_count} calculation-ready; country pack ${coverage.country_pack_status}.`
            : "Loading coverage..."}
        </p>
      </header>
      <div className="notice">
        Illustrative local build. Published vehicle figures are evidence-gated; missing fields remain UNKNOWN and are never replaced with zero.
      </div>
      {error && <div className="notice warning">{error}</div>}
      <section className="card filter-grid">
        <label>
          Search
          <input
            className="input"
            data-testid="catalogue-search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Tesla, Model 3, Highland"
          />
        </label>
        <label>
          Make
          <select className="input" value={make} onChange={(e) => setMake(e.target.value)}>
            <option value="">All</option>
            {makes.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </select>
        </label>
        <label>
          Model
          <input className="input" value={model} onChange={(e) => setModel(e.target.value)} />
        </label>
        <label>
          Model year
          <input className="input" value={year} onChange={(e) => setYear(e.target.value)} />
        </label>
        <label>
          Powertrain
          <select className="input" value={powertrain} onChange={(e) => setPowertrain(e.target.value)}>
            <option value="">All</option>
            <option value="bev">BEV</option>
            <option value="ice_petrol">Petrol</option>
            <option value="ice_diesel">Diesel</option>
            <option value="hev">Hybrid</option>
            <option value="phev">Plug-in hybrid</option>
          </select>
        </label>
        <label>
          Body style
          <select className="input" value={bodyStyle} onChange={(e) => setBodyStyle(e.target.value)}>
            <option value="">All</option>
            <option value="hatchback">Hatchback</option>
            <option value="sedan">Sedan</option>
            <option value="suv">SUV</option>
            <option value="mpv">MPV</option>
          </select>
        </label>
      </section>
      {loading && <p className="muted">Loading variants...</p>}
      {items.some((item) => item.accepted) && (
        <section className="vehicle-card-grid">
          {items.filter((item) => item.accepted).map((item) => (
            <a key={item.variant_id} className="vehicle-card" href={`/vehicles/${encodeURIComponent(item.variant_id)}`}>
              <div className="vehicle-card-photo" aria-hidden="true">Photo pending rights clearance</div>
              <div className="vehicle-card-body">
                <h3>{item.make} {item.model}</h3>
                <p className="muted small">{item.variant_name}</p>
                <p className="muted small">{item.powertrain} · {item.body_style} · {item.price_tier}</p>
              </div>
            </a>
          ))}
        </section>
      )}
      <section className="table-wrap">
        <table className="data-table">
          <caption className="sr-only">Canonical vehicle variants</caption>
          <thead>
            <tr>
              <th scope="col">Variant</th>
              <th scope="col">Powertrain</th>
              <th scope="col">Years</th>
              <th scope="col">Price tier</th>
              <th scope="col">Calculation</th>
              <th scope="col">Compare</th>
            </tr>
          </thead>
          <tbody>
            {items.map((item) => (
              <tr key={item.variant_id}>
                <th scope="row">
                  <a href={`/vehicles/${encodeURIComponent(item.variant_id)}`}>{item.make} {item.model} {item.variant_name || ""}</a>
                  <span className="vehicle-id">{item.variant_id}</span>
                </th>
                <td>{item.powertrain || "UNKNOWN"}</td>
                <td>{item.model_year_from || "UNKNOWN"}{item.model_year_to ? `-${item.model_year_to}` : ""}</td>
                <td>{item.price_tier || "UNKNOWN"}</td>
                <td>
                  {item.accepted ? "READY" : item.quarantined ? "QUARANTINED" : "MISSING FIELDS"}
                  {!item.accepted && item.missing_mandatory_inputs.length > 0 && (
                    <span className="vehicle-id">{item.missing_mandatory_inputs.join(", ")}</span>
                  )}
                </td>
                <td>
                  <button
                    type="button"
                    className="button button-secondary"
                    onClick={() => toggle(item.variant_id)}
                    disabled={!item.accepted}
                  >
                    {selected.includes(item.variant_id) ? "Selected" : "Compare"}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      {selected.length > 0 && (
        <div className="actions">
          <a className="button button-primary" href={`/compare?v=${selected.map(encodeURIComponent).join(",")}`}>
            Compare selected ({selected.length})
          </a>
          <a className="button button-secondary" href={`/reports?v=${selected.map(encodeURIComponent).join(",")}`}>
            Open printable report
          </a>
        </div>
      )}
    </main>
  );
}
