"use client";

import { useEffect, useState } from "react";
import type { EngineVehicle } from "../lib/engine";

type Coverage = {
  catalog_variant_count?: number;
  ledger_count: number;
  accepted_count: number;
  rejected_count: number;
  country_pack_status: string;
};

const PAGE_SIZE = 24;

type Props = {
  initialMake?: string;
  initialModel?: string;
  initialPowertrain?: string;
  initialBodyStyle?: string;
};

export default function CatalogueClient({ initialMake = "", initialModel = "", initialPowertrain = "", initialBodyStyle = "" }: Props) {
  const [items, setItems] = useState<EngineVehicle[]>([]);
  const [facets, setFacets] = useState<{ makes: string[]; models: string[]; body_styles: string[]; powertrains: string[] }>({ makes: [], models: [], body_styles: [], powertrains: [] });
  const [coverage, setCoverage] = useState<Coverage | null>(null);
  const [query, setQuery] = useState("");
  const [make, setMake] = useState(initialMake);
  const [model, setModel] = useState(initialModel);
  const [year, setYear] = useState("");
  const [powertrain, setPowertrain] = useState(initialPowertrain);
  const [bodyStyle, setBodyStyle] = useState(initialBodyStyle);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState<string[]>([]);
  const [page, setPage] = useState(0);
  const [reloadToken, setReloadToken] = useState(0);
  const [total, setTotal] = useState(0);

  useEffect(() => {
    fetch(`/api/facets${make ? `?make=${encodeURIComponent(make)}` : ""}`)
      .then((r) => r.json())
      .then((data) => setFacets({ makes: data.makes || [], models: data.models || [], body_styles: data.body_styles || [], powertrains: data.powertrains || [] }))
      .catch(() => {});
  }, [make]);

  useEffect(() => {
    if (make && !facets.models.includes(model)) setModel("");
  }, [make, facets.models, model]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    const offset = page * PAGE_SIZE;
    Promise.all([
      fetch(`/api/vehicles?q=${encodeURIComponent(query)}&make=${encodeURIComponent(make)}&model=${encodeURIComponent(model)}&year=${encodeURIComponent(year)}&powertrain=${encodeURIComponent(powertrain)}&body_style=${encodeURIComponent(bodyStyle)}&limit=${PAGE_SIZE}&offset=${offset}`),
      fetch("/api/coverage"),
    ])
      .then(async ([vehiclesRes, covRes]) => {
        if (!active) return;
        if (!vehiclesRes.ok || !covRes.ok) {
          setError("Vehicle service unavailable. Please retry.");
          return;
        }
        const vehicles = await vehiclesRes.json();
        const cov = await covRes.json();
        setItems(vehicles.items || []);
        setTotal(vehicles.total || 0);
        setCoverage(cov);
        setError(vehicles.error || cov.error || null);
      })
      .catch((e) => active && setError(String(e)))
      .finally(() => active && setLoading(false));
    return () => {
      active = false;
    };
  }, [query, make, model, year, powertrain, bodyStyle, page, reloadToken]);

  const makes = facets.makes;
  const bodyStyles = facets.body_styles;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  function toggle(id: string) {
    setSelected((current) =>
      current.includes(id) ? current.filter((value) => value !== id) : [...current, id].slice(0, 6),
    );
  }

  return (
    <main id="main-content" className="container page-stack">
      <header className="page-heading">
        <p className="eyebrow">Vehicle catalogue</p>
        <h1>Search and compare vehicles.</h1>
        <p className="muted">Calculation-ready configurations are shown first. Research records remain separate and clearly labelled.</p>
      </header>
      <div className="notice">
        Illustrative local build. Published vehicle figures are evidence-gated; missing fields remain UNKNOWN and are never replaced with zero.
      </div>
      {error && (
        <div className="notice warning">
          {error}
          <div className="actions">
            <button type="button" className="button button-secondary" onClick={() => { setError(null); setReloadToken((t) => t + 1); }}>Retry</button>
          </div>
        </div>
      )}
      <section className="card filter-grid">
        <label>
          Search
          <input
            className="input"
            data-testid="catalogue-search"
            value={query}
            onChange={(e) => { setQuery(e.target.value); setPage(0); }}
            placeholder="Tesla, Model 3, Highland"
          />
        </label>
        <label>
          Make
          <select className="input" value={make} onChange={(e) => { setMake(e.target.value); setModel(""); setPage(0); }}>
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
          <select className="input" value={model} onChange={(e) => { setModel(e.target.value); setPage(0); }}>
            <option value="">All</option>
            {facets.models.map((value) => (
              <option key={value} value={value}>{value}</option>
            ))}
          </select>
        </label>
        <label>
          Model year
          <input className="input" value={year} onChange={(e) => { setYear(e.target.value); setPage(0); }} />
        </label>
        <label>
          Powertrain
          <select className="input" value={powertrain} onChange={(e) => { setPowertrain(e.target.value); setPage(0); }}>
            <option value="">All</option>
            {(facets.powertrains.length ? facets.powertrains : ["bev","ice_petrol","ice_diesel","hev","phev"]).map((value) => (
              <option key={value} value={value}>{value}</option>
            ))}
          </select>
        </label>
        <label>
          Body style
          <select className="input" value={bodyStyle} onChange={(e) => { setBodyStyle(e.target.value); setPage(0); }}>
            <option value="">All</option>
            {bodyStyles.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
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
                <p className="muted small">{item.powertrain} · {item.body_style}</p>
                <p className="muted small">{(() => { const o = (item.offers?.[0] || {}) as Record<string, unknown>; return o.list_price_minor ? `${(Number(o.list_price_minor) / 100).toLocaleString("de-AT")} EUR` : "Price unavailable"; })()}</p>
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
              <th scope="col">Price</th>
              <th scope="col">Status</th>
              <th scope="col">Compare</th>
            </tr>
          </thead>
          <tbody>
            {items.map((item) => (
              <tr key={item.variant_id}>
                <th scope="row">
                  <a href={`/vehicles/${encodeURIComponent(item.variant_id)}`}>{item.make} {item.model} {item.variant_name || ""}</a>
                </th>
                <td>{item.powertrain || "UNKNOWN"}</td>
                <td>{item.model_year_from || "UNKNOWN"}{item.model_year_to ? `-${item.model_year_to}` : ""}</td>
                <td>{(() => { const offer = (item.offers?.[0] || {}) as Record<string, unknown>; if (offer.list_price_minor) return `${(Number(offer.list_price_minor) / 100).toLocaleString("de-AT")} EUR`; if (offer.purchase_price_excl_vat_eur) return `${Number(offer.purchase_price_excl_vat_eur).toLocaleString("de-AT")} EUR net`; return "Unavailable"; })()}</td>
                <td>{item.accepted ? "Calculation-ready" : "Research only"}</td>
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
      <div className="pagination">
        <button type="button" className="button button-secondary" disabled={page === 0} onClick={() => setPage((p) => Math.max(0, p - 1))}>Previous</button>
        <span className="muted small">Page {page + 1} of {totalPages}</span>
        <button type="button" className="button button-secondary" disabled={page + 1 >= totalPages} onClick={() => setPage((p) => p + 1)}>Next</button>
      </div>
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
