"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import type { FormEvent } from "react";
import { businessEstimate, type BusinessInput } from "../lib/business";

const blank: BusinessInput = {
  purchase: "", resale: "", running: "", finance: "", years: "", annualKm: "",
  vatRatePct: "20", deductiblePct: "100", taxRatePct: "25",
};

const money = (cents: number) => new Intl.NumberFormat("de-AT", {
  style: "currency", currency: "EUR", minimumFractionDigits: 2, maximumFractionDigits: 2,
}).format(cents / 100);

export function BusinessCalculator() {
  const [values, setValues] = useState(blank);
  const [result, setResult] = useState<ReturnType<typeof businessEstimate> | null>(null);
  const [error, setError] = useState("");

  const reportHref = useMemo(() => {
    if (!result) return "/reports";
    const params = new URLSearchParams({ mode: "business", ...values });
    return `/reports?${params.toString()}`;
  }, [result, values]);

  function calculate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    try {
      setResult(businessEstimate(values));
      setError("");
    } catch (problem) {
      setResult(null);
      setError(problem instanceof Error ? problem.message : "Invalid scenario.");
    }
  }

  return (
    <div className="calculator-layout">
      <form onSubmit={calculate} className="card" data-testid="business-calculator">
        <h2>Business assumptions</h2>
        <div className="form-grid">
          {([
            ["purchase", "All-in purchase price (€)", "Include upfront taxes and fees; exclude interest."],
            ["resale", "Expected net resale proceeds (€)", "Your estimate after selling costs."],
            ["running", "Annual running costs (€)", "Energy, insurance, taxes, maintenance, tyres and inspections."],
            ["finance", "Total financing interest and fees (€)", "Over the whole period; exclude principal."],
            ["years", "Ownership years", "Whole years, 1 to 30."],
            ["annualKm", "Annual distance (km)", "Whole number; 0 if not driven."],
            ["vatRatePct", "VAT rate (%)", "Illustrative rate used to estimate recoverable VAT."],
            ["deductiblePct", "Deductible share (%)", "Share of running and financing costs treated as deductible."],
            ["taxRatePct", "Tax rate (%)", "Illustrative tax rate applied to the deductible share."],
          ] as const).map(([key, label, help]) => (
            <label key={key} className="field">
              <span>{label}</span>
              <input
                name={key}
                type="text"
                inputMode={key.endsWith("Pct") ? "decimal" : key === "years" || key === "annualKm" ? "numeric" : "decimal"}
                required
                value={values[key]}
                onChange={(event) => {
                  setValues((old) => ({ ...old, [key]: event.target.value }));
                  setResult(null);
                  setError("");
                }}
              />
              <small>{help}</small>
            </label>
          ))}
        </div>
        <p className="muted small">VAT recovery and tax treatment are illustrative only. Confirm treatment with an accountant before business use.</p>
        <button className="button button-primary" type="submit">Calculate business cost</button>
        {error ? <p role="alert" className="error">{error}</p> : null}
      </form>

      <section className="card" aria-live="polite">
        <h2>Business result</h2>
        {result ? (
          <div className="stack">
            <p className="badge badge-user">ILLUSTRATIVE BUSINESS ASSUMPTIONS</p>
            <div className="metric-grid">
              <div className="metric-card"><p className="metric-label">Net business cost</p><p className="metric-value">{money(result.businessTotal)}</p></div>
              <div className="metric-card"><p className="metric-label">Monthly equivalent</p><p className="metric-value">{money(result.businessMonthly)}</p></div>
              <div className="metric-card"><p className="metric-label">Cost per kilometre</p><p className="metric-value">{result.businessPerKm === null ? "N/A" : money(result.businessPerKm)}</p></div>
            </div>
            <dl className="breakdown">
              {[
                ["Base ownership cost", result.total],
                ["Less: illustrative VAT recovery", -result.vatRecoverable],
                ["Less: illustrative tax shield", -result.taxShield],
                ["Business net cost", result.businessTotal],
              ].map(([label, amount]) => (
                <div key={label}><dt>{label}</dt><dd>{money(Number(amount))}</dd></div>
              ))}
            </dl>
            <p className="muted small">Tax shield illustration applies {result.deductiblePct}% deductibility at {result.taxRatePct}% to running and financing costs only.</p>
            <div className="actions">
              <Link className="button button-primary" href={reportHref}>Open printable report</Link>
            </div>
          </div>
        ) : <p className="muted">Enter all assumptions and calculate to see the business result.</p>}
      </section>
    </div>
  );
}
