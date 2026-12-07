import Link from "next/link";
import { readLedgerFamilies } from "../lib/ledger-server";
import { getAcceptedCards } from "../lib/engine";

export const dynamic = "force-dynamic";

export default async function HomePage() {
  const [ledgerResult, cardsResult] = await Promise.allSettled([readLedgerFamilies(), getAcceptedCards()]);
  const families = ledgerResult.status === "fulfilled" ? ledgerResult.value : null;
  const accepted = cardsResult.status === "fulfilled" ? cardsResult.value : null;
  const makes = families ? [...new Set(families.map((row) => row.make))] : [];

  return (
    <main id="main-content" className="container page-stack">
      <section className="hero-card">
        <div className="hero-grid">
          <div className="hero-copy">
            <p className="eyebrow">CarAutopsy</p>
            <h1>Find the true cost of owning a car.</h1>
            <p className="hero-lede">
              Search the catalogue, compare variants and run evidence-backed ownership-cost analysis for Austria.
            </p>
            <form className="search-row" action="/catalogue" method="get">
              <input className="input" name="q" placeholder="Search make, model or variant" aria-label="Search vehicles" />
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

          <section className="card">
            <h2>Calculation-ready vehicles</h2>
            {accepted === null ? (
              <p className="notice warning" role="alert">Vehicle data is temporarily unavailable.</p>
            ) : accepted.length === 0 ? (
              <p className="muted">No calculation-ready vehicles are available yet.</p>
            ) : (
              <div className="vehicle-card-grid">
                {accepted.map((card) => (
                  <Link key={card.variant_id} className="vehicle-card" href={`/vehicles/${encodeURIComponent(card.variant_id)}`}>
                    <div className="vehicle-card-photo" aria-hidden="true">Photo pending rights clearance</div>
                    <div className="vehicle-card-body">
                      <h3>{card.make} {card.model}</h3>
                      <p className="muted small">{card.variant_name}</p>
                      <p className="muted small">{card.powertrain} · {card.body_style}</p>
                      <p className="muted small">{card.price_label ?? "Price unavailable"}</p>
                    </div>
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

