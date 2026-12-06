"use client";

import { useEffect, useState } from "react";

type Vehicle = { variant_id: string; make: string | null; model: string | null; variant_name: string | null; accepted: boolean };
type Row = { id: string; total: number | null; monthly: number | null; error?: string };

export default function FleetPlanner() {
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [annualKm, setAnnualKm] = useState("15000");
  const [years, setYears] = useState("5");
  const [rows, setRows] = useState<Row[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    fetch("/api/vehicles?limit=200")
      .then((r) => r.json())
      .then((data) => setVehicles((data.items || []).filter((v: Vehicle) => v.accepted)))
      .catch(() => {});
  }, []);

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
          return { id, total: Number((data.tco as Record<string, unknown>).total_5y_eur), monthly: Number((data.tco as Record<string, unknown>).monthly_eur) };
        } catch (e) {
          return { id, total: null, monthly: null, error: String(e) };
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
        <p className="muted">Select calculation-ready variants and run the TCO engine for each.</p>
      </header>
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
                <tr key={v.variant_id}>
                  <th scope="row">{v.make} {v.model} {v.variant_name || ""}</th>
                  <td>
                    <input type="checkbox" checked={selected.includes(v.variant_id)} onChange={() => toggle(v.variant_id)} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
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
                  <th scope="row">{row.id}</th>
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
