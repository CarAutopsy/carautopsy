"use client";

import { useEffect, useState } from "react";

type Vehicle = { variant_id: string; make: string | null; model: string | null; variant_name: string | null; accepted: boolean };

function money(value: number) {
  return new Intl.NumberFormat("de-AT", { style: "currency", currency: "EUR" }).format(value);
}

export default function BusinessCalculator() {
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [variantId, setVariantId] = useState("");
  const [annualKm, setAnnualKm] = useState("15000");
  const [years, setYears] = useState("5");
  const [vatRatePct, setVatRatePct] = useState("20");
  const [deductiblePct, setDeductiblePct] = useState("100");
  const [taxRatePct, setTaxRatePct] = useState("25");
  const [baseTotal, setBaseTotal] = useState<number | null>(null);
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
    setBaseTotal(null);
    try {
      const res = await fetch("/api/scenario", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ variant_id: variantId, annual_km: Number(annualKm), years: Number(years) }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "scenario failed");
      setBaseTotal(Number((data.tco as Record<string, unknown>).total_5y_eur));
    } catch (e) {
      setError(String(e));
    } finally {
      setLoading(false);
    }
  }

  const vatRate = Number(vatRatePct) / 100;
  const deductible = Number(deductiblePct) / 100;
  const taxRate = Number(taxRatePct) / 100;
  const vatRecoverable = baseTotal === null ? 0 : baseTotal * vatRate * deductible;
  const taxShield = baseTotal === null ? 0 : (baseTotal - vatRecoverable) * taxRate * deductible;
  const businessTotal = baseTotal === null ? 0 : baseTotal - vatRecoverable - taxShield;

  return (
    <main id="main-content" className="container page-stack">
      <header className="page-heading">
        <p className="eyebrow">Business calculator</p>
        <h1>Illustrative business ownership cost.</h1>
        <p className="muted">Base TCO comes from the engine; VAT and tax-shield figures are user assumptions.</p>
      </header>
      <form className="card form-grid" onSubmit={submit} data-testid="business-calculator">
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
          VAT rate %
          <input className="input" name="vatRatePct" value={vatRatePct} onChange={(e) => setVatRatePct(e.target.value)} />
        </label>
        <label>
          Deductible share %
          <input className="input" name="deductiblePct" value={deductiblePct} onChange={(e) => setDeductiblePct(e.target.value)} />
        </label>
        <label>
          Tax rate %
          <input className="input" name="taxRatePct" value={taxRatePct} onChange={(e) => setTaxRatePct(e.target.value)} />
        </label>
        <div className="actions">
          <button className="button button-primary" type="submit" disabled={loading || !variantId}>
            {loading ? "Calculating..." : "Calculate business cost"}
          </button>
        </div>
      </form>
      {error && <div className="notice warning">{error}</div>}
      {baseTotal !== null && (
        <section className="card">
          <h2>Net business cost</h2>
          <div className="metric-grid">
            <div className="metric-card">
              <p className="metric-label">Base TCO</p>
              <p className="metric-value">{money(baseTotal)}</p>
            </div>
            <div className="metric-card">
              <p className="metric-label">VAT recovery</p>
              <p className="metric-value">{money(vatRecoverable)}</p>
            </div>
            <div className="metric-card">
              <p className="metric-label">Tax shield</p>
              <p className="metric-value">{money(taxShield)}</p>
            </div>
            <div className="metric-card">
              <p className="metric-label">Net business cost</p>
              <p className="metric-value">{money(businessTotal)}</p>
            </div>
          </div>
          <p className="muted small">
            ILLUSTRATIVE BUSINESS ASSUMPTIONS. Confirm tax treatment with an accountant.
          </p>
        </section>
      )}
      {vehicles.length === 0 && <div className="notice">No calculation-ready variants are available in the current ledger.</div>}
    </main>
  );
}
