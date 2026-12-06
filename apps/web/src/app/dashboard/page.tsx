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

export default async function DashboardPage() {
  const coverage = await loadCoverage();
  return (
    <main id="main-content" className="container page-stack">
      <header className="page-heading">
        <p className="eyebrow">Results dashboard</p>
        <h1>Ledger coverage and evidence.</h1>
        <p className="muted">Engine version {coverage?.engine_version ?? "UNKNOWN"}; country pack {coverage?.country_pack_status ?? "UNKNOWN"}.</p>
      </header>
      <div className="notice">
        Illustrative local build. Published vehicle figures are evidence-gated and may be low-confidence.
      </div>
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
      </section>
      <section className="card">
        <h2>Rejected variants and missing fields</h2>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th scope="col">Variant</th>
                <th scope="col">Missing mandatory inputs</th>
              </tr>
            </thead>
            <tbody>
              {(coverage?.rejected || []).slice(0, 50).map((item: { variant_id: string; missing_mandatory_inputs: string[] }) => (
                <tr key={item.variant_id}>
                  <th scope="row">{item.variant_id}</th>
                  <td>{item.missing_mandatory_inputs.join(", ") || "none"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </main>
  );
}
