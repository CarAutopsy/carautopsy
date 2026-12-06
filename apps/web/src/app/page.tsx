import Image from "next/image";
import Link from "next/link";

export const dynamic = "force-dynamic";

const manufacturers = ["Renault", "Kia", "Tesla", "Volkswagen"];

export default function HomePage() {
  return (
    <main id="main-content" className="container page-stack">
      <section className="hero">
        <div className="hero-copy">
          <p className="eyebrow">CarAutopsy</p>
          <h1>Find the true cost of owning any car.</h1>
          <p className="muted">
            Search the catalogue, compare variants and run evidence-backed ownership-cost analysis for Austria.
          </p>
          <form className="search-row" action="/catalogue" method="get">
            <input className="input" name="q" placeholder="Search make, model or variant" aria-label="Search vehicles" />
            <button className="button button-primary" type="submit">Search</button>
          </form>
          <div className="actions">
            <Link className="button button-secondary" href="/catalogue">Browse catalogue</Link>
            <Link className="button button-secondary" href="/compare">Compare vehicles</Link>
          </div>
        </div>
        <div className="hero-mark">
          <Image src="/brand/logo_squircle_mint_org_v2_600px.png" alt="CarAutopsy" width={220} height={220} unoptimized priority />
        </div>
      </section>

      <section className="card">
        <h2>Browse by manufacturer</h2>
        <div className="manufacturer-grid">
          {manufacturers.map((make) => (
            <Link key={make} className="manufacturer-card" href={`/catalogue?make=${encodeURIComponent(make)}`}>
              <span>{make}</span>
            </Link>
          ))}
        </div>
      </section>

      <section className="card">
        <h2>Featured configurations</h2>
        <div className="featured-grid">
          <Link className="featured-card" href="/catalogue?powertrain=bev">Electric vehicles</Link>
          <Link className="featured-card" href="/catalogue?body_style=hatchback">Hatchbacks</Link>
          <Link className="featured-card" href="/catalogue?powertrain=ice_diesel">Diesel</Link>
          <Link className="featured-card" href="/catalogue?powertrain=ice_petrol">Petrol</Link>
        </div>
      </section>

      <div className="notice">
        Illustrative local build. Vehicle figures are evidence-gated and may be low-confidence. Business and tax figures are user assumptions, not statutory advice.
      </div>
    </main>
  );
}
