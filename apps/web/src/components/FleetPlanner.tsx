"use client";

import { useCallback, useEffect, useState } from "react";
import { fetchAcceptedCards } from "../lib/acceptedClient";
import { BrandName } from "./BrandName";

type Vehicle = { id: string; make: string; model: string; variant: string };
type Row = Vehicle & { total: number | null; monthly: number | null; error?: string };

export default function FleetPlanner() {
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [listError, setListError] = useState<string | null>(null);
  const [selected, setSelected] = useState<string[]>([]);
  const [annualKm, setAnnualKm] = useState("15000");
  const [years, setYears] = useState("5");
  const [rows, setRows] = useState<Row[]>([]);
  const [loading, setLoading] = useState(false);

  const loadVehicles = useCallback(() => {
    setListError(null);
    fetchAcceptedCards()
      .then((cards) => setVehicles(cards.map((card) => ({
        id: card.variant_id,
        make: card.make,
        model: card.model,
        variant: card.variant_name,
      }))))
      .catch(() => setListError("Vehicle service is temporarily unavailable. Please retry."));
  }, []);

  useEffect(() => {
    loadVehicles();
  }, [loadVehicles]);

  function toggle(id: string) {
    setSelected((current) =>
      current.includes(id) ? current.filter((v) => v !== id) : [...current, id],
    );
  }

  async function run() {
    setLoading(true);
    const results = await Promise.all(
      selected.map(async (id) => {
        try {
          const res = await fetch("/api/scenario", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ variant_id: id, annual_km: Number(annualKm), years: Number(years) }),
          });
          const data = await res.json();
          if (!res.ok) throw new Error(data.error || "failed");
          const vehicle = vehicles.find((v) => v.id === id) ?? { id, make: id, model: "", variant: "" };
          return {
            ...vehicle,
            total: Number((data.tco as Record<string, unknown>).total_5y_eur),
            monthly: Number((data.tco as Record<string, unknown>).monthly_eur),
          };
        } catch (e) {
          const vehicle = vehicles.find((v) => v.id === id) ?? { id, make: id, model: "", variant: "" };
          return { ...vehicle, total: null, monthly: null, error: String(e) };
        }
      }),
    );
    setRows(results);
    setLoading(false);
  }

  return (
    <main id="main-content" className="container page-stack">
      <header className="page-heading">
        <p className="eyebrow">Fleet management</p>
        <h1>Engine-backed fleet analysis.</h1>
        <p className="muted">Select calculation-ready variants and run the TCO engine for each. Research-only records are never offered.</p>
      </header>
      {listError && (
        <div className="notice warning" role="alert">
          {listError}
          <div className="actions">
            <button type="button" className="button button-secondary" onClick={loadVehicles}>Retry</button>
          </div>
        </div>
      )}
      <section className="card">
        <div className="form-grid">
          <label>
            Annual km
            <input className="input" value={annualKm} onChange={(e) => setAnnualKm(e.target.value)} />
          </label>
          <label>
            Years
            <input className="input" value={years} onChange={(e) => setYears(e.target.value)} />
          </label>
        </div>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th scope="col">Variant</th>
                <th scope="col">Select</th>
              </tr>
            </thead>
            <tbody>
              {vehicles.map((v) => (
                <tr key={v.id}>
                  <th scope="row"><BrandName make={v.make} /> {v.model} {v.variant}</th>
                  <td>
                    <input type="checkbox" checked={selected.includes(v.id)} onChange={() => toggle(v.id)} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {vehicles.length === 0 && !listError && <p className="muted">No calculation-ready variants are available yet.</p>}
        <div className="actions">
          <button className="button button-primary" type="button" onClick={run} disabled={loading || selected.length === 0}>
            {loading ? "Calculating..." : "Run fleet analysis"}
          </button>
        </div>
      </section>
      {rows.length > 0 && (
        <section className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th scope="col">Variant</th>
                <th scope="col">5-year TCO</th>
                <th scope="col">Monthly</th>
                <th scope="col">Status</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.id}>
                  <th scope="row"><BrandName make={row.make} /> {row.model} {row.variant}</th>
                  <td className="numeric">{row.total === null ? "UNKNOWN" : `${row.total.toFixed(2)} EUR`}</td>
                  <td className="numeric">{row.monthly === null ? "UNKNOWN" : `${row.monthly.toFixed(2)} EUR`}</td>
                  <td>{row.error || "OK"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
    </main>
  );
}
