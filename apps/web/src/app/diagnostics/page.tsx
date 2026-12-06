import { ENGINE_URL } from "../../lib/engine";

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

export default async function DiagnosticsPage() {
  const coverage = await loadCoverage();
  return (
    <main id="main-content" className="container page-stack">
      <header className="page-heading">
        <p className="eyebrow">Diagnostics</p>
        <h1>Data and engine status.</h1>
        <p className="muted">Internal engineering metrics. Not part of the customer experience.</p>
      </header>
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
          <p className="metric-label">Rejected</p>
          <p className="metric-value">{coverage?.rejected_count ?? "UNKNOWN"}</p>
        </div>
        <div className="metric-card">
          <p className="metric-label">Engine version</p>
          <p className="metric-value">{coverage?.engine_version ?? "UNKNOWN"}</p>
        </div>
        <div className="metric-card">
          <p className="metric-label">Country pack</p>
          <p className="metric-value">{coverage?.country_pack_status ?? "UNKNOWN"}</p>
        </div>
        <div className="metric-card">
          <p className="metric-label">Catalog revision</p>
          <p className="metric-value">{coverage?.catalog_revision ?? "UNKNOWN"}</p>
        </div>
      </section>
      <section className="card">
        <h2>Research coverage (FIRST100)</h2>
        <p className="muted">
          Families researched: {coverage?.research_coverage?.families_researched ?? "UNKNOWN"}; verified: {coverage?.research_coverage?.families_verified ?? "UNKNOWN"}; TCO-ready: {coverage?.research_coverage?.families_tco_ready ?? "UNKNOWN"}.
        </p>
      </section>
    </main>
  );
}
