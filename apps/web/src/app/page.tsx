import Image from "next/image";
import Link from "next/link";
import { ENGINE_URL } from "../lib/engine";

export const dynamic = "force-dynamic";

async function loadCoverage() {
  try {
    const res = await fetch(`${ENGINE_URL}/coverage`, { cache: "no-store" });
    if (!res.ok) return null;
    return res.json();
  } catch {
    return null;
  }
}

export default async function HomePage() {
  const coverage = await loadCoverage();
  return (
    <main id="main-content" className="container page-stack">
      <section className="hero">
        <div className="hero-copy">
          <p className="eyebrow">CarAutopsy</p>
          <h1>Automotive financial intelligence, backed by the CarAutopsy engine.</h1>
          <p className="muted">
            Search canonical vehicle variants, run the existing TCO, finance and reporting engine,
            and export PRESSROOM reports. Missing data stays UNKNOWN; no figure is fabricated.
          </p>
          <div className="actions">
            <Link className="button button-primary" href="/catalogue">Search vehicles</Link>
            <Link className="button button-secondary" href="/calculator/personal">Personal scenario</Link>
            <Link className="button button-secondary" href="/reports">Generate report</Link>
          </div>
        </div>
        <div className="hero-mark">
          <Image src="/brand/logo_squircle_mint_org_v2_600px.png" alt="CarAutopsy" width={220} height={220} unoptimized />
        </div>
      </section>

      <section className="metric-grid">
        <div className="metric-card">
          <p className="metric-label">Catalog variants</p>
          <p className="metric-value">{coverage?.catalog_variant_count ?? "UNKNOWN"}</p>
        </div>
        <div className="metric-card">
          <p className="metric-label">Calculation-ready</p>
          <p className="metric-value">{coverage?.accepted_count ?? "UNKNOWN"}</p>
        </div>
        <div className="metric-card">
          <p className="metric-label">Country pack</p>
          <p className="metric-value">{coverage?.country_pack_status ?? "UNKNOWN"}</p>
        </div>
        <div className="metric-card">
          <p className="metric-label">Engine version</p>
          <p className="metric-value">{coverage?.engine_version ?? "UNKNOWN"}</p>
        </div>
      </section>

      <section className="card">
        <h2>Primary journey</h2>
        <ol className="journey">
          <li>Select country and location.</li>
          <li>Select personal, business or fleet usage.</li>
          <li>Search and select vehicle variants.</li>
          <li>Choose annual mileage and ownership duration.</li>
          <li>Choose new or used vehicle.</li>
          <li>Choose cash, financing or leasing.</li>
          <li>Select charging and energy preferences where relevant.</li>
          <li>Generate complete engine-backed financial analysis.</li>
          <li>Compare alternatives.</li>
          <li>Export the PRESSROOM financial report.</li>
        </ol>
      </section>

      <div className="notice">
        Illustrative local build. Vehicle figures are evidence-gated and may be low-confidence.
        Business and tax figures are user assumptions, not statutory advice.
      </div>
    </main>
  );
}
