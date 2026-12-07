"use client";

import { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { fetchAcceptedCards } from "../lib/acceptedClient";

type Option = { variant_id: string; label: string };

function money(value: number) {
  return new Intl.NumberFormat("de-AT", { style: "currency", currency: "EUR" }).format(value);
}

export default function PersonalCalculator() {
  const searchParams = useSearchParams();
  const requestedVariant = searchParams.get("variant") ?? "";
  const [options, setOptions] = useState<Option[]>([]);
  const [variantId, setVariantId] = useState("");
  const [requestedUnavailable, setRequestedUnavailable] = useState(false);
  const [annualKm, setAnnualKm] = useState("15000");
  const [years, setYears] = useState("5");
  const [electricityTariff, setElectricityTariff] = useState("0.35");
  const [ownershipStart, setOwnershipStart] = useState("");
  const [resaleValue, setResaleValue] = useState("15000");
  const [financeType, setFinanceType] = useState("cash");
  const [downPayment, setDownPayment] = useState("5000");
  const [rateBp, setRateBp] = useState("499");
  const [termMonths, setTermMonths] = useState("60");
  const [acquisitionBasis, setAcquisitionBasis] = useState("gross");
  const [operatingTco, setOperatingTco] = useState<number | null>(null);
  const [financeResult, setFinanceResult] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [listError, setListError] = useState<string | null>(null);

  const loadOptions = useCallback(() => {
    setListError(null);
    fetchAcceptedCards()
      .then((cards) => setOptions(cards.map((card) => ({
        variant_id: card.variant_id,
        label: `${card.make} ${card.model} ${card.variant_name}`.trim(),
      }))))
      .catch(() => setListError("Vehicle service is temporarily unavailable. Please retry."));
  }, []);

  useEffect(() => {
    loadOptions();
  }, [loadOptions]);

  // Only calculation-ready variants may be selected. A deep-linked variant
  // that is research-only or restricted is reported explicitly and never
  // calculated.
  useEffect(() => {
    if (options.length === 0) return;
    if (requestedVariant) {
      if (options.some((option) => option.variant_id === requestedVariant)) {
        setVariantId(requestedVariant);
        setRequestedUnavailable(false);
      } else {
        setRequestedUnavailable(true);
        setVariantId((current) => (options.some((option) => option.variant_id === current) ? current : options[0].variant_id));
      }
    } else {
      setVariantId((current) => (options.some((option) => option.variant_id === current) ? current : options[0].variant_id));
    }
  }, [options, requestedVariant]);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError(null);
    setOperatingTco(null);
    setFinanceResult(null);
    try {
      const scenarioRes = await fetch("/api/scenario", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          variant_id: variantId,
          annual_km: Number(annualKm),
          years: Number(years),
          ownership_start: ownershipStart || null,
          electricity_tariff: Number(electricityTariff),
        }),
      });
      const scenarioData = await scenarioRes.json();
      if (!scenarioRes.ok) throw new Error(scenarioData.error || "scenario failed");
      const tco = scenarioData.tco as Record<string, unknown>;
      const total = Number(tco.total_5y_eur);
      setOperatingTco(total);

      const financeBody: Record<string, unknown> = {
        type: financeType,
        variant_id: variantId,
        acquisition_basis: acquisitionBasis,
        annual_km: Number(annualKm),
        years: Number(years),
        resale_cents: Math.round(Number(resaleValue) * 100),
        horizon_months: Number(years) * 12,
        operating_cents: Math.round(total * 100),
      };
      if (financeType === "loan") {
        financeBody.down_payment_cents = Math.round(Number(downPayment) * 100);
        financeBody.nominal_rate_bp = Math.round(Number(rateBp));
        financeBody.term_months = Number(termMonths);
      }
      const financeRes = await fetch("/api/finance", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(financeBody),
      });
      const financeData = await financeRes.json();
      if (!financeRes.ok) throw new Error(financeData.error || "finance failed");
      setFinanceResult(financeData);
    } catch (e) {
      setError(String(e));
    } finally {
      setLoading(false);
    }
  }

  const finance = financeResult?.finance as Record<string, unknown> | undefined;
  const totals = finance?.totals as Record<string, number> | undefined;
  const economicCost = totals?.economic_cost_cents ? totals.economic_cost_cents / 100 : null;
  const monthlyEquivalent = economicCost === null ? null : economicCost / (Number(years) * 12);
  const costPerKm = economicCost === null ? null : economicCost / (Number(annualKm) * Number(years));

  return (
    <main id="main-content" className="container page-stack">
      <header className="page-heading">
        <p className="eyebrow">Personal calculator</p>
        <h1>Authoritative ownership cost.</h1>
        <p className="muted">Operating TCO comes from the engine; acquisition-inclusive economic cost uses the finance module.</p>
      </header>
      {listError && (
        <div className="notice warning" role="alert">
          {listError}
          <div className="actions">
            <button type="button" className="button button-secondary" onClick={loadOptions}>Retry</button>
          </div>
        </div>
      )}
      {requestedUnavailable && (
        <div className="notice warning" role="alert">
          The requested vehicle is not calculation-ready (research-only or restricted). Select an eligible vehicle below.
        </div>
      )}
      <form className="card form-grid" onSubmit={submit} data-testid="personal-calculator">
        <label>
          Variant
          <select className="input" value={variantId} onChange={(e) => setVariantId(e.target.value)} required>
            {options.map((option) => (
              <option key={option.variant_id} value={option.variant_id}>{option.label}</option>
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
          Electricity tariff (EUR/kWh)
          <input className="input" name="electricityTariff" value={electricityTariff} onChange={(e) => setElectricityTariff(e.target.value)} />
        </label>
        <label>
          Resale value (EUR)
          <input className="input" name="resaleValue" value={resaleValue} onChange={(e) => setResaleValue(e.target.value)} />
        </label>
        <label>
          Acquisition basis
          <select className="input" value={acquisitionBasis} onChange={(e) => setAcquisitionBasis(e.target.value)}>
            <option value="gross">Gross (private)</option>
            <option value="net">Net (business VAT eligible)</option>
          </select>
        </label>
        <label>
          Financing
          <select className="input" value={financeType} onChange={(e) => setFinanceType(e.target.value)}>
            <option value="cash">Cash</option>
            <option value="loan">Loan</option>
          </select>
        </label>
        {financeType === "loan" && (
          <>
            <label>
              Down payment (EUR)
              <input className="input" value={downPayment} onChange={(e) => setDownPayment(e.target.value)} />
            </label>
            <label>
              Nominal rate (basis points)
              <input className="input" value={rateBp} onChange={(e) => setRateBp(e.target.value)} />
            </label>
            <label>
              Term (months)
              <input className="input" value={termMonths} onChange={(e) => setTermMonths(e.target.value)} />
            </label>
          </>
        )}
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
      {operatingTco !== null && (
        <section className="card">
          <h2>Operating TCO (engine)</h2>
          <div className="metric-grid">
            <div className="metric-card">
              <p className="metric-label">Operating TCO</p>
              <p className="metric-value">{money(operatingTco)}</p>
            </div>
            <div className="metric-card">
              <p className="metric-label">Monthly operating</p>
              <p className="metric-value">{money(operatingTco / (Number(years) * 12))}</p>
            </div>
          </div>
        </section>
      )}
      {economicCost !== null && (
        <section className="card">
          <h2>Complete economic ownership cost (finance engine)</h2>
          <div className="metric-grid">
            <div className="metric-card">
              <p className="metric-label">Economic cost</p>
              <p className="metric-value">{money(economicCost)}</p>
            </div>
            <div className="metric-card">
              <p className="metric-label">Monthly equivalent</p>
              <p className="metric-value">{money(monthlyEquivalent as number)}</p>
            </div>
            <div className="metric-card">
              <p className="metric-label">Cost per km</p>
              <p className="metric-value">{money(costPerKm as number)}</p>
            </div>
          </div>
          <p className="muted small">
            Acquisition-inclusive economic ownership cost. Residual value and financing assumptions are explicit user inputs.
          </p>
        </section>
      )}
      {options.length === 0 && !listError && <div className="notice">No calculation-ready variants are available yet.</div>}
    </main>
  );
}
