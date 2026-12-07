import Link from "next/link";
import { readLedgerFamilies } from "../lib/ledger-server";

export const dynamic = "force-dynamic";

export default async function HomePage() {
  const families = await readLedgerFamilies().catch(() => null);
  const makes = families ? [...new Set(families.map((row) => row.make))] : [];

  return (
    <main id="main-content" className="container page-stack">
      <section className="hero-card">
        <div className="hero-grid">
          <div className="hero-copy">
            <p className="eyebrow">CarAutopsy</p>
            <h1>Find the true cost of owning a car.</h1>
            <p className="hero-lede">
              Browse our recorded vehicle models. Explore existing configurations when available.
            </p>
            <form className="search-row" action="/catalogue" method="get">
              <input className="input" name="q" placeholder="Search manufacturer or model" aria-label="Search vehicles" />
              <button className="button button-primary" type="submit">Search</button>
            </form>
          </div>
        </div>
      </section>

      <>
          <section className="card">
            <h2>Browse manufacturers</h2>
            {families === null ? (
              <p className="notice warning" role="alert">Manufacturer browsing is temporarily unavailable.</p>
            ) : makes.length === 0 ? (
              <p className="muted">No manufacturers are recorded in the research inventory yet.</p>
            ) : (
              <div className="manufacturer-grid">
                {makes.map((make) => (
                  <Link key={make} className="manufacturer-card" href={`/catalogue?make=${encodeURIComponent(make)}`}>
                    <span>{make}</span>
                  </Link>
                ))}
              </div>
            )}
          </section>

        </>

      <div className="notice">
        Illustrative local build. Vehicle figures are evidence-gated; missing data remains UNKNOWN and is never estimated. Coverage is limited to researched records and does not include every car.
      </div>
    </main>
  );
}

