import Image from "next/image";
import Link from "next/link";
import { ENGINE_URL } from "../lib/engine";

export const dynamic = "force-dynamic";

async function loadFacets() {
  try {
    const res = await fetch(`${ENGINE_URL}/facets`, { cache: "no-store" });
    if (!res.ok) return { makes: [] as string[] };
    return res.json();
  } catch {
    return { makes: [] as string[] };
  }
}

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
  const facets = await loadFacets();
  const featured = await loadFeatured();
  const makes = facets.makes || [];

  return (
    <main id="main-content" className="container page-stack">
      <section className="hero-card">
        <div className="hero-grid">
          <div className="hero-copy">
            <p className="eyebrow">CarAutopsy</p>
            <h1>Find the true cost of owning any car.</h1>
            <p className="hero-lede">
              Search the catalogue, compare variants and run evidence-backed ownership-cost analysis for Austria.
            </p>
            <form className="search-row" action="/catalogue" method="get">
              <input className="input" name="q" placeholder="Search make, model or variant" aria-label="Search vehicles" />
              <button className="button button-primary" type="submit">Search</button>
            </form>
            <div className="manufacturer-grid">
              {makes.map((make: string) => (
                <Link key={make} className="manufacturer-card" href={`/catalogue?make=${encodeURIComponent(make)}`}>
                  <span>{make}</span>
                </Link>
              ))}
            </div>
          </div>
        </div>
      </section>

      <section className="card">
        <h2>Featured vehicles</h2>
        {featured.length === 0 ? (
          <p className="muted">No calculation-ready vehicles available yet.</p>
        ) : (
          <div className="vehicle-card-grid">
            {featured.map((v: { variant_id: string; make: string; model: string; variant_name: string; powertrain: string; body_style: string; offers?: Array<{ list_price_minor?: number; purchase_price_excl_vat_eur?: number }> }) => {
              const offer = v.offers?.[0];
              const price = offer?.list_price_minor ? `${(Number(offer.list_price_minor) / 100).toLocaleString("de-AT")} EUR` : offer?.purchase_price_excl_vat_eur ? `${Number(offer.purchase_price_excl_vat_eur).toLocaleString("de-AT")} EUR net` : "Price unavailable";
              return (
                <Link key={v.variant_id} className="vehicle-card" href={`/vehicles/${encodeURIComponent(v.variant_id)}`}>
                  <div className="vehicle-card-photo" aria-hidden="true">Photo pending rights clearance</div>
                  <div className="vehicle-card-body">
                    <h3>{v.make} {v.model}</h3>
                    <p className="muted small">{v.variant_name}</p>
                    <p className="muted small">{v.powertrain} · {v.body_style}</p>
                    <p className="muted small">{price}</p>
                  </div>
                </Link>
              );
            })}
          </div>
        )}
      </section>

      <div className="notice">
        Illustrative local build. Vehicle figures are evidence-gated and may be low-confidence. Business and tax figures are user assumptions, not statutory advice.
      </div>
    </main>
  );
}
