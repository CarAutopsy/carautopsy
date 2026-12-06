"use client";

import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import type { Vehicle } from "../lib/vehicle";
import { evidenceBadge, formatEur, fuelOf, vehicleLabel } from "../lib/vehicle";

export function CatalogueClient({ vehicles, synthetic }: { vehicles: Vehicle[]; synthetic: boolean }) {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [powertrain, setPowertrain] = useState("");
  const [fuel, setFuel] = useState("");
  const [selected, setSelected] = useState<string[]>([]);

  const powertrains = useMemo(() => Array.from(new Set(vehicles.map((v) => v.powertrain))).sort(), [vehicles]);
  const fuels = useMemo(() => Array.from(new Set(vehicles.map((v) => fuelOf(v)))).sort(), [vehicles]);
  const filtered = useMemo(() => vehicles.filter((vehicle) => {
    const haystack = `${vehicleLabel(vehicle)} ${vehicle.variant_id}`.toLowerCase();
    return (!query || haystack.includes(query.toLowerCase()))
      && (!powertrain || vehicle.powertrain === powertrain)
      && (!fuel || fuelOf(vehicle) === fuel);
  }), [vehicles, query, powertrain, fuel]);

  const toggle = (id: string) => {
    setSelected((previous) => previous.includes(id)
      ? previous.filter((item) => item !== id)
      : previous.length < 4 ? [...previous, id] : previous);
  };

  return (
    <section className="card" id="catalogue">
      <div className="filter-grid">
        <label className="field">
          <span>Search</span>
          <input
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Make, model, variant"
            data-testid="catalogue-search"
          />
        </label>
        <label className="field">
          <span>Powertrain</span>
          <select value={powertrain} onChange={(event) => setPowertrain(event.target.value)}>
            <option value="">All powertrains</option>
            {powertrains.map((value) => <option key={value} value={value}>{value}</option>)}
          </select>
        </label>
        <label className="field">
          <span>Fuel</span>
          <select value={fuel} onChange={(event) => setFuel(event.target.value)}>
            <option value="">All fuels</option>
            {fuels.map((value) => <option key={value} value={value}>{value}</option>)}
          </select>
        </label>
      </div>

      <div className="table-meta">
        <p><strong>{filtered.length}</strong> of {vehicles.length} variants shown. Select up to four to compare.</p>
        <button
          type="button"
          className="button button-primary"
          disabled={selected.length === 0}
          onClick={() => router.push(`/compare?v=${encodeURIComponent(selected.join(","))}`)}
        >
          Compare selected ({selected.length})
        </button>
      </div>

      {vehicles.length === 0 ? <p className="empty-state">No published vehicle records are available.</p> : (
        <div className="table-wrap">
          <table className="data-table">
            <caption className="sr-only">Vehicle catalogue with published ownership costs</caption>
            <thead>
              <tr>
                <th scope="col">Vehicle</th>
                <th scope="col">Powertrain</th>
                <th scope="col">List price</th>
                <th scope="col">5-year cost</th>
                <th scope="col">Monthly</th>
                <th scope="col">Evidence</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((vehicle) => (
                <tr key={vehicle.variant_id}>
                  <th scope="row">
                    <span className="vehicle-name">{vehicleLabel(vehicle)}</span>
                    <span className="vehicle-id">{vehicle.variant_id}</span>
                    <button
                      type="button"
                      className="compare-toggle"
                      aria-pressed={selected.includes(vehicle.variant_id)}
                      aria-label={`Compare ${vehicleLabel(vehicle)}`}
                      onClick={() => toggle(vehicle.variant_id)}
                    >
                      {selected.includes(vehicle.variant_id) ? "Selected" : "Compare"}
                    </button>
                  </th>
                  <td>{fuelOf(vehicle)}</td>
                  <td className="numeric">{formatEur(vehicle.list_price_eur)}</td>
                  <td className="numeric">{formatEur(vehicle.total_5y_eur)}</td>
                  <td className="numeric">{formatEur(vehicle.monthly_eur)}</td>
                  <td><span className="badge">{evidenceBadge(vehicle, synthetic)}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
