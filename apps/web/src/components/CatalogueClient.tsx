"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import type { EngineCoverage, EngineVehicle, EngineVehicleDetail } from "../lib/engine";
import {
  buildCatalogueParams,
  firstOfferPriceLabel,
  isCatalogueSort,
  isTcoReadinessFilter,
  marketPriceLabels,
  photoUrlFromDetail,
  queryAuthoritativeCatalogue,
  specStrip,
  summarizeCoverage,
  tcoReadinessBadge,
  vehicleMonogram,
  type CatalogueSort,
  type TcoReadinessFilter,
} from "../lib/inventory";
import { MarketPrices, SpecStrip, StatusPill, VehiclePhoto } from "./Ui";

const PAGE_SIZE = 24;

type Facets = { makes: string[]; models: string[]; body_styles: string[]; powertrains: string[] };

const EMPTY_FACETS: Facets = { makes: [], models: [], body_styles: [], powertrains: [] };

type FacetStatus = "loading" | "ready" | "unavailable";

type Props = {
  initialMake?: string;
  initialModel?: string;
  initialPowertrain?: string;
  initialBodyStyle?: string;
  initialQuery?: string;
  initialPage?: number;
  initialSort?: string;
  initialTcoReadiness?: string;
};

const SORT_OPTIONS: Array<{ value: CatalogueSort; label: string }> = [
  { value: "default", label: "Recommended (calculation-ready first)" },
  { value: "price_asc", label: "Price (lowest first)" },
  { value: "power_desc", label: "Power (highest first)" },
  { value: "completeness_desc", label: "Data completeness" },
];

const TCO_READINESS_OPTIONS: Array<{ value: TcoReadinessFilter; label: string }> = [
  { value: "all", label: "All vehicles" },
  { value: "ready", label: "TCO Calculation-Ready" },
  { value: "research", label: "Research Only" },
];

function statusLabel(item: EngineVehicle): string {
  if (item.accepted) return "Calculation-ready";
  if (item.quarantined) return "Quarantined";
  return "Research only";
}

export default function CatalogueClient({
  initialMake = "",
  initialModel = "",
  initialPowertrain = "",
  initialBodyStyle = "",
  initialQuery = "",
  initialPage = 0,
  initialSort = "default",
  initialTcoReadiness = "all",
}: Props) {
  const [items, setItems] = useState<EngineVehicle[]>([]);
  const [facets, setFacets] = useState<Facets>(EMPTY_FACETS);
  const [facetStatus, setFacetStatus] = useState<FacetStatus>("loading");
  const [coverage, setCoverage] = useState<EngineCoverage | null>(null);
  const [query, setQuery] = useState(initialQuery);
  const [make, setMake] = useState(initialMake);
  const [model, setModel] = useState(initialModel);
  const [year, setYear] = useState("");
  const [powertrain, setPowertrain] = useState(initialPowertrain);
  const [bodyStyle, setBodyStyle] = useState(initialBodyStyle);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState<string[]>([]);
  const [page, setPage] = useState(initialPage > 0 ? initialPage : 0);
  const [total, setTotal] = useState(0);
  const [sort, setSort] = useState<CatalogueSort>(isCatalogueSort(initialSort) ? initialSort : "default");
  const [tcoReadiness, setTcoReadiness] = useState<TcoReadinessFilter>(
    isTcoReadinessFilter(initialTcoReadiness) ? initialTcoReadiness : "all",
  );
  const [details, setDetails] = useState<Record<string, EngineVehicleDetail>>({});

  const loadFacets = useCallback((signal: AbortSignal) => {
    setFacetStatus("loading");
    fetch(`/api/facets${make ? `?make=${encodeURIComponent(make)}` : ""}`, {
      signal,
      cache: "no-store",
    })
      .then((res) => {
        if (!res.ok) throw new Error(`facet request failed: ${res.status}`);
        return res.json() as Promise<Partial<Facets>>;
      })
      .then((data) => {
        setFacets({
          makes: Array.isArray(data.makes) ? data.makes : [],
          models: Array.isArray(data.models) ? data.models : [],
          body_styles: Array.isArray(data.body_styles) ? data.body_styles : [],
          powertrains: Array.isArray(data.powertrains) ? data.powertrains : [],
        });
        setFacetStatus("ready");
      })
      .catch(() => {
        if (signal.aborted) return;
        setFacets(EMPTY_FACETS);
        setFacetStatus("unavailable");
      });
  }, [make]);

  // Obsolete facet responses are rejected via AbortController so rapid
  // manufacturer switching can never apply stale model lists.
  useEffect(() => {
    const controller = new AbortController();
    loadFacets(controller.signal);
    return () => controller.abort();
  }, [loadFacets]);

  // A deep-linked model selection is preserved until facets for the selected
  // manufacturer have loaded successfully; only then may an invalid model be
  // cleared.
  useEffect(() => {
    if (facetStatus === "ready" && make && model && !facets.models.includes(model)) {
      setModel("");
    }
  }, [facetStatus, make, model, facets.models]);

  const loadVehicles = useCallback(
    (signal: AbortSignal) => {
      setLoading(true);
      const params = buildCatalogueParams({ q: query, make, model, year, powertrain, body_style: bodyStyle, page });
      params.set("limit", String(PAGE_SIZE));
      params.set("offset", String(page * PAGE_SIZE));
      const vehiclesPromise = fetch(`/api/vehicles?${params.toString()}`, { signal, cache: "no-store" });
      const coveragePromise = fetch("/api/coverage", { signal, cache: "no-store" });
      Promise.all([vehiclesPromise, coveragePromise])
        .then(async ([vehiclesRes, coverageRes]) => {
          if (!vehiclesRes.ok || !coverageRes.ok) {
            const status = !vehiclesRes.ok ? vehiclesRes.status : coverageRes.status;
            setError(
              status >= 500 || status === 0
                ? "Vehicle service is temporarily unavailable. Please retry."
                : `Vehicle service returned an error (${status}). Please retry.`,
            );
            return;
          }
          const [vehicles, coverageData] = (await Promise.all([
            vehiclesRes.json(),
            coverageRes.json(),
          ])) as [{ items?: EngineVehicle[]; total?: number; error?: string }, EngineCoverage];
          if (vehicles.error) {
            setError(vehicles.error);
            return;
          }
          setItems(Array.isArray(vehicles.items) ? vehicles.items : []);
          setTotal(typeof vehicles.total === "number" ? vehicles.total : 0);
          setCoverage(coverageData);
          setError(null);
        })
        .catch(() => {
          if (!signal.aborted) setError("Vehicle service is temporarily unavailable. Please retry.");
        })
        .finally(() => {
          if (!signal.aborted) setLoading(false);
        });
    },
    [query, make, model, year, powertrain, bodyStyle, page],
  );

  useEffect(() => {
    const controller = new AbortController();
    loadVehicles(controller.signal);
    return () => controller.abort();
  }, [loadVehicles]);

  // Spec/photo enrichment for calculation-ready cards. Failures degrade
  // silently to the list payload; a missing detail never blocks the card.
  useEffect(() => {
    const controller = new AbortController();
    const targets = items.filter((item) => item.accepted && !item.quarantined);
    if (targets.length === 0) return;
    Promise.all(
      targets.map(async (item) => {
        try {
          const res = await fetch(`/api/vehicles/${encodeURIComponent(item.variant_id)}`, {
            signal: controller.signal,
            cache: "no-store",
          });
          if (!res.ok) return null;
          return [item.variant_id, (await res.json()) as EngineVehicleDetail] as const;
        } catch {
          return null;
        }
      }),
    ).then((entries) => {
      if (controller.signal.aborted) return;
      const fetched = Object.fromEntries(entries.filter((entry) => entry !== null));
      if (Object.keys(fetched).length > 0) setDetails((current) => ({ ...current, ...fetched }));
    });
    return () => controller.abort();
  }, [items]);

  const buildUrl = useCallback(
    (pageOverride: number) => {
      const params = buildCatalogueParams({ q: query, make, model, year, powertrain, body_style: bodyStyle, page: pageOverride, sort, tcoReadiness });
      const qs = params.toString();
      return qs ? `/catalogue/configurations?${qs}` : "/catalogue/configurations";
    },
    [query, make, model, year, powertrain, bodyStyle, sort, tcoReadiness],
  );

  // Keep the address bar shareable; pagination pushes history so browser
  // back/forward moves between catalogue pages, and popstate restores the
  // full filter state.
  useEffect(() => {
    window.history.replaceState(null, "", buildUrl(page));
  }, [buildUrl, page]);

  useEffect(() => {
    function onPopState() {
      const params = new URLSearchParams(window.location.search);
      setQuery(params.get("q") ?? "");
      setMake(params.get("make") ?? "");
      setModel(params.get("model") ?? "");
      setYear(params.get("year") ?? "");
      setPowertrain(params.get("powertrain") ?? "");
      setBodyStyle(params.get("body_style") ?? "");
      const urlSort = params.get("sort");
      setSort(isCatalogueSort(urlSort) ? urlSort : "default");
      const urlReadiness = params.get("tcoReadiness");
      setTcoReadiness(isTcoReadinessFilter(urlReadiness) ? urlReadiness : "all");
      const parsed = Number.parseInt(params.get("page") ?? "0", 10);
      setPage(Number.isFinite(parsed) && parsed > 0 ? parsed : 0);
    }
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  function goToPage(next: number) {
    setPage(next);
    window.history.pushState(null, "", buildUrl(next));
  }

  function retryVehicles() {
    setError(null);
    loadVehicles(new AbortController().signal);
  }

  function retryFacets() {
    loadFacets(new AbortController().signal);
  }

  function resetFilters() {
    setQuery("");
    setMake("");
    setModel("");
    setYear("");
    setPowertrain("");
    setBodyStyle("");
    setSort("default");
    setTcoReadiness("all");
    setPage(0);
  }

  const counts = summarizeCoverage(coverage);
  // SSOT projection helper: filter + global sort across the full fetched
  // catalogue before pagination slicing. Missing metrics stay null (never 0).
  // The API already paginates; we apply the SSOT filter/sort deterministically
  // to the fetched set and avoid double-slicing (page handled by API offset).
  const catalogueProjection = queryAuthoritativeCatalogue(
    items,
    {
      query,
      make,
      market: "",
      readinessState: tcoReadiness,
      sortBy: sort,
      page: 0,
      pageSize: Math.max(items.length, PAGE_SIZE),
    },
    details,
  );
  const sortedItems = catalogueProjection.items;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const readinessLabel = TCO_READINESS_OPTIONS.find((option) => option.value === tcoReadiness)?.label ?? "All vehicles";
  const activeFilters = ([
    ["Search", query],
    ["Make", make],
    ["Model", model],
    ["Model year", year],
    ["Powertrain", powertrain],
    ["Body style", bodyStyle],
    ["TCO readiness", tcoReadiness === "all" ? "" : readinessLabel],
  ] as Array<[string, string]>).filter(([, value]) => value);

  function toggle(id: string) {
    setSelected((current) =>
      current.includes(id) ? current.filter((value) => value !== id) : [...current, id].slice(0, 6),
    );
  }

  return (
    <main id="main-content" className="container page-stack">
      <header className="page-heading">
        <p className="eyebrow">Vehicle catalogue</p>
        <h1>Search and compare configurations.</h1>
        <p><Link href="/catalogue">Browse research model families</Link></p>
        <p className="muted">Calculation-ready configurations are shown first. Research records remain separate and clearly labelled.</p>
      </header>
      <div className="notice">
        Illustrative local build. Published vehicle figures are evidence-gated; missing fields remain UNKNOWN and are never replaced with zero.
      </div>
      {error && (
        <div className="notice warning" role="alert">
          {error}
          <div className="actions">
            <button type="button" className="button button-secondary" onClick={retryVehicles}>Retry</button>
          </div>
        </div>
      )}
      {facetStatus === "unavailable" && (
        <div className="notice warning" role="alert">
          Manufacturer and model filters are temporarily unavailable.
          <div className="actions">
            <button type="button" className="button button-secondary" onClick={retryFacets}>Retry filters</button>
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
            {facets.makes.map((option) => (
              <option key={option} value={option}>{option}</option>
            ))}
          </select>
        </label>
        <label>
          Model
          <select className="input" value={model} onChange={(e) => { setModel(e.target.value); setPage(0); }}>
            <option value="">All</option>
            {facets.models.map((option) => (
              <option key={option} value={option}>{option}</option>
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
            {(facets.powertrains.length ? facets.powertrains : ["bev", "ice_petrol", "ice_diesel", "hev", "phev"]).map((option) => (
              <option key={option} value={option}>{option}</option>
            ))}
          </select>
        </label>
        <label>
          Body style
          <select className="input" value={bodyStyle} onChange={(e) => { setBodyStyle(e.target.value); setPage(0); }}>
            <option value="">All</option>
            {facets.body_styles.map((option) => (
              <option key={option} value={option}>{option}</option>
            ))}
          </select>
        </label>
        <label>
          TCO readiness
          <select
            className="input"
            data-testid="catalogue-tco-readiness"
            value={tcoReadiness}
            onChange={(e) => {
              if (isTcoReadinessFilter(e.target.value)) {
                setTcoReadiness(e.target.value);
                setPage(0);
              }
            }}
          >
            {TCO_READINESS_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>{option.label}</option>
            ))}
          </select>
        </label>
      </section>
      <div className="catalogue-toolbar">
        <label className="catalogue-sort">
          Sort by
          <select
            className="input"
            data-testid="catalogue-sort"
            value={sort}
            onChange={(e) => { if (isCatalogueSort(e.target.value)) setSort(e.target.value); }}
          >
            {SORT_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>{option.label}</option>
            ))}
          </select>
        </label>
        <button type="button" className="button button-secondary" data-testid="catalogue-reset-filters" onClick={resetFilters}>
          Reset filters
        </button>
      </div>
      <section className="card">
        <h2>Inventory status</h2>
        <p className="muted small">
          Calculation-ready configurations: {counts.calculationReady ?? "UNKNOWN"} · Canonical catalogue variants: {counts.catalogVariants ?? "UNKNOWN"} · Research families: {counts.familiesResearched ?? "UNKNOWN"} researched, {counts.familiesVerified ?? "UNKNOWN"} verified, {counts.familiesTcoReady ?? "UNKNOWN"} TCO-ready. These counts describe different populations and are never merged.
        </p>
      </section>
      {loading && <p className="muted">Loading variants...</p>}
      {!loading && !error && sortedItems.length === 0 && (
        <section className="card empty-state" role="status" data-testid="catalogue-empty-state">
          <h2>No matching vehicles</h2>
          {activeFilters.length > 0 ? (
            <>
              <p>No records on this page match the active filters:</p>
              <ul>
                {activeFilters.map(([name, value]) => (
                  <li key={name}><strong>{name}:</strong> {value}</li>
                ))}
              </ul>
            </>
          ) : (
            <p>No records are available in this view.</p>
          )}
          <div className="actions">
            <button type="button" className="button button-secondary" data-testid="catalogue-empty-reset" onClick={resetFilters}>
              Reset filters
            </button>
          </div>
        </section>
      )}
      {sortedItems.length > 0 && (
        <section className="vehicle-card-grid">
          {sortedItems.map((item) => {
            const badge = tcoReadinessBadge(item);
            const prices = marketPriceLabels(item.offers);
            const detail = details[item.variant_id];
            const chips = specStrip(detail?.record ?? { identity: { powertrain: item.powertrain } });
            const name = item.make && item.model ? `${item.make} ${item.model}` : "Vehicle";
            return (
              <a key={item.variant_id} className="vehicle-card" href={`/vehicles/${encodeURIComponent(item.variant_id)}`}>
                <VehiclePhoto
                  photoUrl={photoUrlFromDetail(detail)}
                  monogram={vehicleMonogram(item.make, item.model)}
                  alt={name}
                />
                <div className="vehicle-card-body">
                  <StatusPill label={badge.label} tone={badge.tone} />
                  <h3>{item.make && item.model ? name : `${item.make || "Vehicle"} — incomplete identity`}</h3>
                  <p className="muted small">{item.variant_name}</p>
                  <SpecStrip chips={chips} />
                  <MarketPrices at={prices.at} de={prices.de} fallback={firstOfferPriceLabel(item.offers)} />
                </div>
              </a>
            );
          })}
        </section>
      )}
      {sortedItems.length > 0 && (
      <section className="table-wrap" data-testid="catalogue-table">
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
            {sortedItems.map((item) => (
              <tr key={item.variant_id} data-variant-id={item.variant_id}>
                <th scope="row">
                  <a href={`/vehicles/${encodeURIComponent(item.variant_id)}`}>{item.make && item.model ? `${item.make} ${item.model} ${item.variant_name || ""}` : `${item.make || "Vehicle"} — incomplete identity`}</a>
                </th>
                <td>{item.powertrain || "UNKNOWN"}</td>
                <td>{item.model_year_from || "UNKNOWN"}{item.model_year_to ? `-${item.model_year_to}` : ""}</td>
                <td>{(() => { const offer = (item.offers?.[0] || {}) as Record<string, unknown>; if (offer.list_price_minor) return `${(Number(offer.list_price_minor) / 100).toLocaleString("de-AT")} EUR`; if (offer.purchase_price_excl_vat_eur) return `${Number(offer.purchase_price_excl_vat_eur).toLocaleString("de-AT")} EUR net`; return "Unavailable"; })()}</td>
                <td>{statusLabel(item)}</td>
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
      )}
      {sortedItems.length > 0 && (
      <div className="pagination">
        <button type="button" className="button button-secondary" disabled={page === 0} onClick={() => goToPage(Math.max(0, page - 1))}>Previous</button>
        <span className="muted small">Page {page + 1} of {totalPages}</span>
        <button type="button" className="button button-secondary" disabled={page + 1 >= totalPages} onClick={() => goToPage(page + 1)}>Next</button>
      </div>
      )}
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
