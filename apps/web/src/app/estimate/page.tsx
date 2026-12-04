"use client";

import Link from "next/link";
import { useState } from "react";
import type { FormEvent } from "react";
import { estimateOwnership } from "./ownership.mjs";

const fields = [
  { key: "purchase", label: "All-in purchase price (€)", help: "Include upfront taxes, registration and fees. Do not include interest.", mode: "decimal" },
  { key: "resale", label: "Expected net resale proceeds (€)", help: "Your own estimate after selling costs. Enter 0 if no proceeds are expected.", mode: "decimal" },
  { key: "running", label: "Annual running costs (€)", help: "Include energy, insurance, recurring taxes, maintenance, repairs, tyres and inspections.", mode: "decimal" },
  { key: "finance", label: "Total financing interest and lender fees (€)", help: "Over the whole ownership period. Exclude loan principal and repayments; enter 0 for cash.", mode: "decimal" },
  { key: "years", label: "Ownership years", help: "Whole years, from 1 to 30.", mode: "numeric" },
  { key: "annualKm", label: "Annual distance (km)", help: "Enter a whole number, or 0 if the vehicle is not driven.", mode: "numeric" },
] as const;

const blank = { purchase: "", resale: "", running: "", finance: "", years: "", annualKm: "" };
const format = (cents: number) => new Intl.NumberFormat("de-AT", {
  style: "currency", currency: "EUR", minimumFractionDigits: 2, maximumFractionDigits: 2,
}).format(cents / 100);

export default function EstimatePage() {
  const [values, setValues] = useState(blank);
  const [result, setResult] = useState<ReturnType<typeof estimateOwnership> | null>(null);
  const [error, setError] = useState("");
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
    <main id="main-content" className="mx-auto max-w-5xl space-y-6 p-6 md:p-12">
      <Link href="/" className="text-sm text-emerald-300 underline">CarAutopsy home</Link>
      <header className="space-y-2">
        <p className="text-sm font-semibold text-emerald-300">FIRST DRIVE · Manual scenario</p>
        <h1 className="text-3xl font-bold md:text-4xl">Ownership cost estimator</h1>
        <p className="text-neutral-300">Estimate your net cost from your own assumptions. This is separate from the verified vehicle explorer.</p>
      </header>
      <section className="rounded-lg border border-amber-700/60 bg-amber-950/30 p-4 text-sm text-amber-100">
        <strong>User assumptions — not verified.</strong> No vehicle data, tax rules, market valuation or financing quote is loaded. Results are hypothetical nominal costs, without inflation or discounting. Nothing is submitted or saved by this calculator.
      </section>
      <form onSubmit={calculate} className="grid gap-4 rounded-lg border border-neutral-800 bg-neutral-900 p-5 md:grid-cols-2">
        {fields.map((field) => (
          <label key={field.key} htmlFor={field.key} className="flex flex-col gap-2 text-sm">
            <span className="font-semibold">{field.label}</span>
            <input id={field.key} type="text" inputMode={field.mode} required maxLength={14}
              aria-describedby={field.key + "-help"}
              value={values[field.key]}
              onChange={(event) => {
                setValues((old) => ({ ...old, [field.key]: event.target.value }));
                setResult(null);
                setError("");
              }}
              className="rounded border border-neutral-600 bg-neutral-950 px-3 py-2 text-base focus:border-emerald-400 focus:outline-none"
            />
            <span id={field.key + "-help"} className="text-neutral-400">{field.help}</span>
          </label>
        ))}
        <p className="text-sm text-neutral-400 md:col-span-2">Use a decimal point or comma; do not enter thousands separators. Every field is required.</p>
        <button type="submit" className="rounded bg-emerald-700 px-4 py-3 font-semibold text-white hover:bg-emerald-600 md:col-span-2">Calculate ownership cost</button>
        {error && <p role="alert" className="text-red-300 md:col-span-2">{error}</p>}
      </form>
      {result && (
        <section aria-live="polite" className="space-y-4 rounded-lg border border-neutral-700 bg-neutral-900 p-5">
          <p className="text-sm font-semibold text-amber-200">USER ASSUMPTIONS · NOT VERIFIED</p>
          <div className="grid gap-4 sm:grid-cols-3">
            <div><p className="text-sm text-neutral-400">Net ownership cost · {result.years} years</p><p className="text-2xl font-bold">{format(result.total)}</p></div>
            <div><p className="text-sm text-neutral-400">Monthly equivalent</p><p className="text-2xl font-bold">{format(result.monthly)}</p></div>
            <div><p className="text-sm text-neutral-400">Cost per kilometre</p><p className="text-2xl font-bold">{result.perKm === null ? "N/A" : format(result.perKm)}</p></div>
          </div>
          <dl className="divide-y divide-neutral-700 text-sm">
            {[
              ["All-in acquisition", result.purchase],
              ["Less: net resale proceeds", -result.resale],
              ["Purchase less resale", result.depreciation],
              ["Running costs over period", result.running],
              ["Financing interest and fees", result.finance],
            ].map(([label, amount]) => (
              <div key={label} className="flex justify-between gap-4 py-2">
                <dt>{label}</dt><dd className="tabular-nums">{format(Number(amount))}</dd>
              </div>
            ))}
          </dl>
          <p className="text-sm text-neutral-400">Net ownership cost = purchase less resale + running costs + financing interest and fees. A negative result indicates a net gain under your assumptions. These are not verified CarAutopsy vehicle figures.</p>
        </section>
      )}
    </main>
  );
}
