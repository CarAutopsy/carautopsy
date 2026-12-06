"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import type { FormEvent } from "react";
import { estimateOwnership } from "../app/estimate/ownership.mjs";

const fields = [
  { key: "purchase", label: "All-in purchase price (€)", help: "Include upfront taxes, registration and fees; exclude interest.", mode: "decimal" },
  { key: "resale", label: "Expected net resale proceeds (€)", help: "Your own estimate after selling costs; enter 0 if none.", mode: "decimal" },
  { key: "running", label: "Annual running costs (€)", help: "Energy, insurance, recurring taxes, maintenance, tyres and inspections.", mode: "decimal" },
  { key: "finance", label: "Total financing interest and fees (€)", help: "Over the whole period; exclude principal and repayments.", mode: "decimal" },
  { key: "years", label: "Ownership years", help: "Whole years, 1 to 30.", mode: "numeric" },
  { key: "annualKm", label: "Annual distance (km)", help: "Whole number; 0 if the vehicle is not driven.", mode: "numeric" },
] as const;

const blank = { purchase: "", resale: "", running: "", finance: "", years: "", annualKm: "" };
const money = (cents: number) => new Intl.NumberFormat("de-AT", {
  style: "currency", currency: "EUR", minimumFractionDigits: 2, maximumFractionDigits: 2,
}).format(cents / 100);

export function PersonalCalculator() {
  const [values, setValues] = useState(blank);
  const [result, setResult] = useState<ReturnType<typeof estimateOwnership> | null>(null);
  const [error, setError] = useState("");

  const reportHref = useMemo(() => {
    if (!result) return "/reports";
    const params = new URLSearchParams({ mode: "personal", ...values });
    return `/reports?${params.toString()}`;
  }, [result, values]);

  function calculate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    try {
      setResult(estimateOwnership(values));
      setError("");
    } catch (problem) {
      setResult(null);
      setError(problem instanceof Error ? problem.message : "Invalid scenario.");
    }
  }

  return (
    <div className="calculator-layout">
      <form onSubmit={calculate} className="card" data-testid="personal-calculator">
        <h2>Your assumptions</h2>
        <div className="form-grid">
          {fields.map((field) => (
            <label key={field.key} className="field">
              <span>{field.label}</span>
              <input
                id={field.key}
                name={field.key}
                type="text"
                inputMode={field.mode}
                required
                maxLength={14}
                aria-describedby={`${field.key}-help`}
                value={values[field.key]}
                onChange={(event) => {
                  setValues((old) => ({ ...old, [field.key]: event.target.value }));
                  setResult(null);
                  setError("");
                }}
              />
              <small id={`${field.key}-help`}>{field.help}</small>
            </label>
          ))}
        </div>
        <p className="muted small">Use a decimal point or comma. Do not enter thousands separators.</p>
        <button className="button button-primary" type="submit">Calculate ownership cost</button>
        {error ? <p role="alert" className="error">{error}</p> : null}
      </form>

      <section className="card" aria-live="polite">
        <h2>Result</h2>
        {result ? (
          <div className="stack">
            <p className="badge badge-user">USER ASSUMPTIONS — NOT VERIFIED</p>
            <div className="metric-grid">
              <div className="metric-card"><p className="metric-label">Net cost over {result.years} years</p><p className="metric-value">{money(result.total)}</p></div>
              <div className="metric-card"><p className="metric-label">Monthly equivalent</p><p className="metric-value">{money(result.monthly)}</p></div>
              <div className="metric-card"><p className="metric-label">Cost per kilometre</p><p className="metric-value">{result.perKm === null ? "N/A" : money(result.perKm)}</p></div>
            </div>
            <dl className="breakdown">
              {[
                ["All-in acquisition", result.purchase],
                ["Less: net resale proceeds", -result.resale],
                ["Purchase less resale", result.depreciation],
                ["Running costs over period", result.running],
                ["Financing interest and fees", result.finance],
              ].map(([label, amount]) => (
                <div key={label}><dt>{label}</dt><dd>{money(Number(amount))}</dd></div>
              ))}
            </dl>
            <div className="actions">
              <Link className="button button-primary" href={reportHref}>Open printable report</Link>
            </div>
          </div>
        ) : <p className="muted">Enter all assumptions and calculate to see the result.</p>}
      </section>
    </div>
  );
}
