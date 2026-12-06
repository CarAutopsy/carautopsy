import { ENGINE_URL } from "../../../lib/engine";
import Link from "next/link";

export const dynamic = "force-dynamic";

export default async function VehicleDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  let data: { record?: Record<string, unknown>; adapter?: { accepted?: boolean; missing_mandatory_inputs?: string[]; approximate_fields?: string[] } } | null = null;
  try {
    const res = await fetch(`${ENGINE_URL}/vehicles/${encodeURIComponent(id)}`, { cache: "no-store" });
    if (res.ok) data = await res.json();
  } catch {
    data = null;
  }
  const record = (data?.record || {}) as Record<string, unknown>;
  const identity = (record.identity || {}) as Record<string, unknown>;
  const offers = Array.isArray(record.offers) ? record.offers : [];
  const offer = offers[0] as Record<string, unknown> | undefined;

  return (
    <main id="main-content" className="container page-stack">
      <header className="page-heading">
        <p className="eyebrow">Vehicle specification</p>
        <h1>{String(identity.make || "")} {String(identity.model || "")} {String(identity.variant_name || identity.variant || "")}</h1>
        <p className="muted">{id}</p>
      </header>
      {!data && <p className="notice warning">Vehicle not found or engine unavailable.</p>}
      {data && (
        <>
          <section className="card">
            <h2>Identity</h2>
            <dl className="report-grid">
              <div><dt>Powertrain</dt><dd>{String(identity.powertrain || "UNKNOWN")}</dd></div>
              <div><dt>Vehicle class</dt><dd>{String(identity.vehicle_class || "UNKNOWN")}</dd></div>
              <div><dt>Body style</dt><dd>{String(identity.body_style || "UNKNOWN")}</dd></div>
              <div><dt>Model years</dt><dd>{String(identity.model_year_from || "UNKNOWN")}{identity.model_year_to ? `-${identity.model_year_to}` : ""}</dd></div>
              <div><dt>Calculation status</dt><dd>{data.adapter?.accepted ? "READY" : "MISSING FIELDS"}</dd></div>
            </dl>
            {!data.adapter?.accepted && (
              <p className="muted small">Missing: {(data.adapter?.missing_mandatory_inputs || []).join(", ")}</p>
            )}
          </section>
          <section className="card">
            <h2>Price evidence</h2>
            {offer ? (
              <dl className="report-grid">
                <div><dt>Purchase price excl. VAT</dt><dd>{String(offer.purchase_price_excl_vat_eur ?? "UNKNOWN")} EUR</dd></div>
                <div><dt>List price</dt><dd>{offer.list_price_minor ? `${Number(offer.list_price_minor) / 100} EUR` : "UNKNOWN"}</dd></div>
                <div><dt>Price tier</dt><dd>{String(offer.price_tier || record.price_tier || "UNKNOWN")}</dd></div>
                <div><dt>Source</dt><dd>{String(offer.source_url || "UNKNOWN")}</dd></div>
              </dl>
            ) : (
              <p className="muted">No offer available.</p>
            )}
          </section>
          <div className="actions">
            <Link className="button button-primary" href={`/calculator/personal`}>Calculate ownership</Link>
            <Link className="button button-secondary" href={`/compare?v=${encodeURIComponent(id)}`}>Compare</Link>
            <Link className="button button-secondary" href={`/reports?v=${encodeURIComponent(id)}`}>Report</Link>
          </div>
        </>
      )}
    </main>
  );
}
