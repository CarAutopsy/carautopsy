"use client";

import { useEffect, useState } from "react";

type Vehicle = { variant_id: string; make: string | null; model: string | null; variant_name: string | null; accepted: boolean };

export default function PersonalCalculator() {
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [variantId, setVariantId] = useState("");
  const [annualKm, setAnnualKm] = useState("15000");
  const [years, setYears] = useState("5");
  const [ownershipStart, setOwnershipStart] = useState("");
  const [result, setResult] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    fetch("/api/vehicles?limit=200")
      .then((r) => r.json())
      .then((data) => {
        const accepted = (data.items || []).filter((v: Vehicle) => v.accepted);
        setVehicles(accepted);
        if (accepted.length) setVariantId(accepted[0].variant_id);
      })
      .catch(() => {});
  }, []);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const res = await fetch("/api/scenario", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          variant_id: variantId,
          annual_km: Number(annualKm),
          years: Number(years),
          ownership_start: ownershipStart || null,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "scenario failed");
      setResult(data);
    } catch (e) {
      setError(String(e));
    } finally {
      setLoading(false);
    }
  }

  const tco = result?.tco as Record<string, unknown> | undefined;

  return (
    <main id="main-content" className="container page-stack">
      <header className="page-heading">
        <p className="eyebrow">Personal calculator</p>
        <h1>Engine-backed ownership cost.</h1>
        <p className="muted">Select a calculation-ready variant and run the CarAutopsy TCO engine.</p>
      </header>
      <form className="card form-grid" onSubmit={submit} data-testid="personal-calculator">
        <label>
          Variant
          <select className="input" value={variantId} onChange={(e) => setVariantId(e.target.value)} required>
            {vehicles.map((v) => (
              <option key={v.variant_id} value={v.variant_id}>
                {v.make} {v.model} {v.variant_name || ""}
              </option>
            ))}
          </select>
        </label>
        <label>
          Annual km
          <input className="input" name="annualKm" value={annualKm} onChange={(e) => setAnnualKm(e.target.value)} />
        </label>
        <label>
          Years
          <input className="input" name="years" value={years} onChange={(e) => setYears(e.target.value)} />
        </label>
        <label>
          Ownership start (ISO date, optional)
          <input className="input" name="ownershipStart" value={ownershipStart} onChange={(e) => setOwnershipStart(e.target.value)} />
        </label>
        <div className="actions">
          <button className="button button-primary" type="submit" disabled={loading || !variantId}>
            {loading ? "Calculating..." : "Calculate ownership cost"}
          </button>
        </div>
      </form>
      {error && <div className="notice warning">{error}</div>}
      {tco && (
        <section className="card">
          <h2>Net ownership cost</h2>
          <div className="metric-grid">
            <div className="metric-card">
              <p className="metric-label">Total</p>
              <p className="metric-value">{String(tco.total_5y_eur)} EUR</p>
            </div>
            <div className="metric-card">
              <p className="metric-label">Monthly</p>
              <p className="metric-value">{String(tco.monthly_eur)} EUR</p>
            </div>
            <div className="metric-card">
              <p className="metric-label">Per 100 km</p>
              <p className="metric-value">{tco.total_5y_eur && tco.inputs ? String((Number(tco.total_5y_eur) / (Number((tco.inputs as { annual_km: number }).annual_km) * Number((tco.inputs as { years: number }).years) / 100)).toFixed(2)) : "UNKNOWN"} EUR</p>
            </div>
          </div>
          <p className="muted small">
            Engine version {String(result?.engine_version)}. Country pack {String(result?.country_pack_status)}.
          </p>
          <div className="actions">
            <a className="button button-primary" href={`/reports?v=${encodeURIComponent(variantId)}`}>Open printable report</a>
          </div>
        </section>
      )}
      {vehicles.length === 0 && <div className="notice">No calculation-ready variants are available in the current ledger.</div>}
    </main>
  );
}
