import Image from "next/image";
import Link from "next/link";
import { ENGINE_URL } from "../lib/engine";

export const dynamic = "force-dynamic";

async function loadFeatured() {
  try {
    const res = await fetch(`${ENGINE_URL}/vehicles?limit=200`, { cache: "no-store" });
    if (!res.ok) return [];
    const data = await res.json();
    return (data.items || []).filter((v: { accepted: boolean }) => v.accepted).slice(0, 6);
  } catch {
    return [];
  }
}

export default async function HomePage() {
  const featured = await loadFeatured();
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
          {["Renault", "Kia", "Tesla", "Volkswagen"].map((make) => (
            <Link key={make} className="manufacturer-card" href={`/catalogue?make=${encodeURIComponent(make)}`}>
              <span>{make}</span>
            </Link>
          ))}
        </div>
      </section>

      <section className="card">
        <h2>Featured vehicles</h2>
        {featured.length === 0 ? (
          <p className="muted">No calculation-ready vehicles available yet.</p>
        ) : (
          <div className="vehicle-card-grid">
            {featured.map((v: { variant_id: string; make: string; model: string; variant_name: string; powertrain: string; body_style: string; price_tier: string }) => (
              <Link key={v.variant_id} className="vehicle-card" href={`/vehicles/${encodeURIComponent(v.variant_id)}`}>
                <div className="vehicle-card-photo" aria-hidden="true">Photo pending rights clearance</div>
                <div className="vehicle-card-body">
                  <h3>{v.make} {v.model}</h3>
                  <p className="muted small">{v.variant_name}</p>
                  <p className="muted small">{v.powertrain} · {v.body_style} · {v.price_tier}</p>
                </div>
              </Link>
            ))}
          </div>
        )}
      </section>

      <div className="notice">
        Illustrative local build. Vehicle figures are evidence-gated and may be low-confidence. Business and tax figures are user assumptions, not statutory advice.
      </div>
    </main>
  );
}
