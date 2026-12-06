import Image from "next/image";
import Link from "next/link";
import { loadSiteData, DATA_NOTICE } from "../lib/site";
import { evidenceBadge, formatEur, fuelOf, vehicleLabel } from "../lib/vehicle";
import { MetricCard, Notice } from "../components/Ui";

export const dynamic = "force-dynamic";

export default async function HomePage() {
  const { vehicles, warnings } = await loadSiteData();
  const sorted = [...vehicles].sort((a, b) => a.monthly_eur - b.monthly_eur);
  const lowest = sorted[0];
  const highest = sorted[sorted.length - 1];
  const average = vehicles.length
    ? vehicles.reduce((sum, vehicle) => sum + vehicle.monthly_eur, 0) / vehicles.length
    : null;

  return (
    <>
      <section className="hero">
        <div className="container hero-grid">
          <div className="hero-copy">
            <p className="eyebrow">Austrian vehicle ownership intelligence</p>
            <h1>Know the real cost before you buy.</h1>
            <p className="hero-lede">
              CarAutopsy turns vehicle data into transparent ownership-cost analysis: statutory costs,
              energy, maintenance, insurance, tyres, inspections and your own financing assumptions.
            </p>
            <div className="actions">
              <Link className="button button-primary" href="/catalogue">Explore the catalogue</Link>
              <Link className="button button-ghost" href="/calculator/personal">Open personal calculator</Link>
            </div>
            <p className="hero-note">Local preview · evidence-gated data · no public deployment</p>
          </div>
          <div className="hero-mark">
            <Image
              src="/brand/logo_squircle_mint_org_v2_600px.png"
              alt="CarAutopsy logo: a mint and charcoal vehicle inspection mark"
              width={300}
              height={300}
              priority
            />
          </div>
        </div>
      </section>

      <main id="main-content" className="container page-stack">
        {warnings.length > 0 && <Notice tone="warning">{warnings.map((warning) => <p key={warning}>{warning}</p>)}</Notice>}
        <Notice>{DATA_NOTICE}</Notice>

        <section className="metric-grid" aria-label="Catalogue overview">
          <MetricCard label="Published variants" value={String(vehicles.length)} detail="Evidence-gated records in the current artifact" />
          <MetricCard label="Lowest monthly" value={lowest ? formatEur(lowest.monthly_eur) : "UNKNOWN"} detail={lowest ? vehicleLabel(lowest) : "No records"} />
          <MetricCard label="Highest monthly" value={highest ? formatEur(highest.monthly_eur) : "UNKNOWN"} detail={highest ? vehicleLabel(highest) : "No records"} />
          <MetricCard label="Catalogue average" value={average === null ? "UNKNOWN" : formatEur(average)} detail="Operating + statutory costs only" />
        </section>

        <section className="split-section">
          <div>
            <p className="eyebrow">What you can do</p>
            <h2>A financial analysis workspace, not a showroom.</h2>
            <p className="muted">
              Compare vehicles on the same assumptions, model personal or business ownership, plan a small fleet,
              and produce an A4-ready report. Every estimate is labelled and every missing field stays UNKNOWN.
            </p>
          </div>
          <div className="feature-grid">
            {[
              ["Catalogue & search", "/catalogue", "Filter published variants and open a comparison."],
              ["Personal calculator", "/calculator/personal", "Use your purchase, resale and running assumptions."],
              ["Business calculator", "/calculator/business", "Illustrative VAT recovery and tax-shield treatment."],
              ["Fleet planning", "/fleet", "Scale selected vehicles and annual distance."],
              ["Results dashboard", "/dashboard", "See the portfolio and powertrain picture."],
              ["Printable reports", "/reports", "A4 HTML report with Print / Save as PDF."],
            ].map(([title, href, copy]) => (
              <Link key={href} href={href} className="feature-card">
                <strong>{title}</strong>
                <span>{copy}</span>
              </Link>
            ))}
          </div>
        </section>

        <section className="card">
          <div className="section-heading">
            <div>
              <p className="eyebrow">Current benchmark</p>
              <h2>Published vehicle snapshot</h2>
            </div>
            <Link className="text-link" href="/catalogue">View all vehicles →</Link>
          </div>
          <div className="table-wrap">
            <table className="data-table">
              <caption className="sr-only">Current published vehicle benchmark</caption>
              <thead>
                <tr><th scope="col">Vehicle</th><th scope="col">Fuel</th><th scope="col">5-year cost</th><th scope="col">Monthly</th><th scope="col">Evidence</th></tr>
              </thead>
              <tbody>
                {sorted.slice(0, 4).map((vehicle) => (
                  <tr key={vehicle.variant_id}>
                    <th scope="row">{vehicleLabel(vehicle)}<span className="vehicle-id">{vehicle.variant_id}</span></th>
                    <td>{fuelOf(vehicle)}</td>
                    <td className="numeric">{formatEur(vehicle.total_5y_eur)}</td>
                    <td className="numeric">{formatEur(vehicle.monthly_eur)}</td>
                    <td><span className="badge">{evidenceBadge(vehicle, false)}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className="callout">
          <div>
            <p className="eyebrow">Evidence first</p>
            <h2>No invented vehicle data.</h2>
            <p className="muted">
              Missing specifications stay UNKNOWN. Published figures come from the existing evidence-gated artifact.
              Calculator inputs are explicitly user assumptions, not verified quotations.
            </p>
          </div>
          <Link className="button button-primary" href="/about">How CarAutopsy works</Link>
        </section>
      </main>
    </>
  );
}
