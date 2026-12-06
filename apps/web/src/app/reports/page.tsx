import Image from "next/image";
import Link from "next/link";
import { PrintButton } from "../../components/PrintButton";
import { Notice } from "../../components/Ui";
import { businessEstimate } from "../../lib/business";
import { estimateOwnership } from "../estimate/ownership.mjs";
import { DATA_NOTICE, loadSiteData } from "../../lib/site";
import { evidenceBadge, formatEur, fuelOf, recalculate, vehicleLabel } from "../../lib/vehicle";

export const dynamic = "force-dynamic";

function first(value: string | string[] | undefined): string {
  return Array.isArray(value) ? value[0] ?? "" : value ?? "";
}

const money = (cents: number) => new Intl.NumberFormat("de-AT", {
  style: "currency", currency: "EUR", minimumFractionDigits: 2, maximumFractionDigits: 2,
}).format(cents / 100);

export default async function ReportsPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const params = await searchParams;
  const mode = first(params.mode) || "vehicles";
  const { vehicles, baseline, warnings, synthetic } = await loadSiteData();
  let error = "";
  let personal: ReturnType<typeof estimateOwnership> | null = null;
  let business: ReturnType<typeof businessEstimate> | null = null;
  let selected = [] as typeof vehicles;

  if (mode === "personal") {
    try {
      personal = estimateOwnership({
        purchase: first(params.purchase), resale: first(params.resale), running: first(params.running),
        finance: first(params.finance), years: first(params.years), annualKm: first(params.annualKm),
      });
    } catch (problem) {
      error = problem instanceof Error ? problem.message : "Invalid personal scenario.";
    }
  } else if (mode === "business") {
    try {
      business = businessEstimate({
        purchase: first(params.purchase), resale: first(params.resale), running: first(params.running),
        finance: first(params.finance), years: first(params.years), annualKm: first(params.annualKm),
        vatRatePct: first(params.vatRatePct), deductiblePct: first(params.deductiblePct), taxRatePct: first(params.taxRatePct),
      });
    } catch (problem) {
      error = problem instanceof Error ? problem.message : "Invalid business scenario.";
    }
  } else {
    const requested = first(params.v).split(",").map((value) => value.trim()).filter(Boolean);
    selected = requested
      .map((id) => vehicles.find((vehicle) => vehicle.variant_id === id))
      .filter((vehicle): vehicle is typeof vehicles[number] => Boolean(vehicle))
      .slice(0, 4);
    if (selected.length === 0) selected = vehicles.slice(0, 2);
  }

  const assumption = {
    annualKm: baseline.annualKm, years: baseline.years, electricity: baseline.electricity,
    petrol: baseline.petrol, diesel: baseline.diesel, purchaseDeltaPct: 0,
    depreciationPctPerYear: 0, usedCarAgeYears: 3, usedCarKm: 45000, unexpectedMaintenanceEur: 0,
  };
  const rows = selected.map((vehicle) => recalculate(vehicle, assumption, baseline));
  const generated = new Date().toLocaleString("de-AT", { dateStyle: "medium", timeStyle: "short" });

  return (
    <main id="main-content" className="container page-stack">
      <div className="actions no-print">
        <Link className="button button-secondary" href="/catalogue">Back to catalogue</Link>
        <PrintButton />
      </div>
      {warnings.length > 0 && <Notice tone="warning">{warnings.map((warning) => <p key={warning}>{warning}</p>)}</Notice>}
      {error ? <Notice tone="warning">{error}</Notice> : null}

      <article className="report" data-testid="print-report">
        <header className="report-header">
          <div className="report-brand">
            <Image src="/brand/logo_squircle_mint_org_v2_1000px.png" alt="CarAutopsy" width={92} height={92} unoptimized priority />
            <div>
              <p className="eyebrow">CarAutopsy report</p>
              <h1>{mode === "personal" ? "Personal ownership cost" : mode === "business" ? "Business ownership cost" : "Vehicle comparison"}</h1>
              <p className="muted">Prepared {generated}</p>
            </div>
          </div>
          <div className="report-meta">
            <p><strong>Status</strong> Illustrative local report</p>
            <p><strong>Currency</strong> EUR</p>
            <p><strong>Source</strong> Published CarAutopsy artifact</p>
          </div>
        </header>

        <Notice>{DATA_NOTICE}</Notice>

        {personal && (
          <>
            <section className="report-section">
              <h2>Scenario assumptions</h2>
              <dl className="report-grid">
                <div><dt>Ownership years</dt><dd>{personal.years}</dd></div>
                <div><dt>Annual distance</dt><dd>{first(params.annualKm)} km</dd></div>
                <div><dt>Total distance</dt><dd>{personal.distance.toLocaleString("de-AT")} km</dd></div>
              </dl>
            </section>
            <section className="report-section">
              <h2>Net ownership cost</h2>
              <div className="metric-grid">
                <div className="metric-card"><p className="metric-label">Total</p><p className="metric-value">{money(personal.total)}</p></div>
                <div className="metric-card"><p className="metric-label">Monthly</p><p className="metric-value">{money(personal.monthly)}</p></div>
                <div className="metric-card"><p className="metric-label">Per km</p><p className="metric-value">{personal.perKm === null ? "N/A" : money(personal.perKm)}</p></div>
              </div>
              <table className="data-table report-table">
                <caption className="sr-only">Personal ownership cost breakdown</caption>
                <tbody>
                  {[
                    ["All-in acquisition", personal.purchase], ["Less: net resale", -personal.resale],
                    ["Purchase less resale", personal.depreciation], ["Running costs", personal.running],
                    ["Financing interest and fees", personal.finance], ["Net ownership cost", personal.total],
                  ].map(([label, value]) => <tr key={label}><th scope="row">{label}</th><td className="numeric">{money(Number(value))}</td></tr>)}
                </tbody>
              </table>
              <p className="muted small">USER ASSUMPTIONS — NOT VERIFIED. No vehicle catalogue data, statutory rate, tax advice or financing quote is included in this scenario.</p>
            </section>
          </>
        )}

        {business && (
          <section className="report-section">
            <h2>Business cost summary</h2>
            <div className="metric-grid">
              <div className="metric-card"><p className="metric-label">Net business cost</p><p className="metric-value">{money(business.businessTotal)}</p></div>
              <div className="metric-card"><p className="metric-label">Monthly</p><p className="metric-value">{money(business.businessMonthly)}</p></div>
              <div className="metric-card"><p className="metric-label">Per km</p><p className="metric-value">{business.businessPerKm === null ? "N/A" : money(business.businessPerKm)}</p></div>
            </div>
            <table className="data-table report-table">
              <caption className="sr-only">Business ownership cost breakdown</caption>
              <tbody>
                {[
                  ["Base ownership cost", business.total], ["Illustrative VAT recovery", -business.vatRecoverable],
                  ["Illustrative tax shield", -business.taxShield], ["Business net cost", business.businessTotal],
                ].map(([label, value]) => <tr key={label}><th scope="row">{label}</th><td className="numeric">{money(Number(value))}</td></tr>)}
              </tbody>
            </table>
            <p className="muted small">ILLUSTRATIVE BUSINESS ASSUMPTIONS. VAT rate {business.vatRatePct}%, deductible share {business.deductiblePct}%, tax rate {business.taxRatePct}%. Confirm tax treatment with an accountant.</p>
          </section>
        )}

        {!personal && !business && (
          <section className="report-section">
            <h2>Selected vehicles</h2>
            <div className="table-wrap">
              <table className="data-table report-table">
                <caption className="sr-only">Vehicle comparison report</caption>
                <thead><tr><th scope="col">Vehicle</th><th scope="col">Fuel</th><th scope="col">5-year cost</th><th scope="col">Monthly</th><th scope="col">Evidence</th></tr></thead>
                <tbody>
                  {rows.map((row) => (
                    <tr key={row.variant_id}>
                      <th scope="row">{vehicleLabel(row)}<span className="vehicle-id">{row.variant_id}</span></th>
                      <td>{fuelOf(row)}</td>
                      <td className="numeric">{formatEur(row.total_adjusted_eur)}</td>
                      <td className="numeric">{formatEur(row.monthly_adjusted_eur)}</td>
                      <td>{evidenceBadge(row, synthetic)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="muted small">Baseline assumptions: {baseline.annualKm.toLocaleString("de-AT")} km/year over {baseline.years} years. Operating and statutory costs only; no depreciation or financing quote is implied.</p>
            <div className="table-wrap">
              <table className="data-table report-table">
                <caption className="sr-only">Cost components for the selected vehicles</caption>
                <thead>
                  <tr>
                    <th scope="col">Component</th>
                    {rows.map((row) => <th scope="col" key={row.variant_id}>{vehicleLabel(row)}</th>)}
                  </tr>
                </thead>
                <tbody>
                  {([
                    ["NoVA / one-off tax", (row: typeof rows[number]) => row.nova_eur],
                    ["Motor tax over period", (row: typeof rows[number]) => row.motor_tax_monthly_eur * 12 * baseline.years],
                    ["Energy", (row: typeof rows[number]) => row.energy_5y_eur],
                    ["Maintenance", (row: typeof rows[number]) => row.maintenance_5y_eur],
                    ["Insurance proxy", (row: typeof rows[number]) => row.insurance_5y_eur],
                    ["Tyres + inspection", (row: typeof rows[number]) => row.tyres_5y_eur + row.inspection_5y_eur],
                    ["Total", (row: typeof rows[number]) => row.total_adjusted_eur],
                  ] as const).map(([label, value]) => (
                    <tr key={label}>
                      <th scope="row">{label}</th>
                      {rows.map((row) => <td key={row.variant_id} className="numeric">{formatEur(value(row))}</td>)}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        )}

        <footer className="report-footer">
          <Image src="/brand/logo_squircle_gray_org_v2_512px.png" alt="CarAutopsy monochrome mark" width={44} height={44} unoptimized />
          <p>CarAutopsy · carautopsy.com · Local illustrative report · Not financial, tax or legal advice.</p>
        </footer>
      </article>
    </main>
  );
}
