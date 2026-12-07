import Link from "next/link";
import { BarList } from "../../components/Ui";
import { getVehicleDetail, runScenario } from "../../lib/engine";

export const dynamic = "force-dynamic";

type Entry = {
  id: string;
  make: string;
  model: string;
  variantName: string;
  powertrain: string;
  accepted: boolean;
  restricted: boolean;
  tco: Record<string, unknown> | null;
  failed: boolean;
};

function text(value: unknown, fallback: string): string {
  return typeof value === "string" ? value : fallback;
}

// Numeric TCO is fetched only for calculation-ready records. Research-only
// and restricted records are listed without numbers — engine authorization,
// not UI convenience, decides what may be calculated.
async function loadEntry(id: string): Promise<Entry> {
  try {
    const detail = await getVehicleDetail(id);
    const record = (detail.record ?? {}) as Record<string, unknown>;
    const identity = (record.identity ?? {}) as Record<string, unknown>;
    const accepted = detail.adapter?.accepted === true;
    const restricted = record.restricted === true;
    let tco: Record<string, unknown> | null = null;
    if (accepted) {
      try {
        const scenario = await runScenario({ variant_id: id, annual_km: 15000, years: 5 });
        tco = (scenario.tco ?? null) as Record<string, unknown> | null;
      } catch {
        tco = null;
      }
    }
    return {
      id,
      make: text(identity.make, "UNKNOWN"),
      model: text(identity.model, "UNKNOWN"),
      variantName: text(identity.variant_name, ""),
      powertrain: text(identity.powertrain, "UNKNOWN"),
      accepted,
      restricted,
      tco,
      failed: false,
    };
  } catch {
    return { id, make: "UNKNOWN", model: "UNKNOWN", variantName: "", powertrain: "UNKNOWN", accepted: false, restricted: false, tco: null, failed: true };
  }
}

export default async function ComparePage({ searchParams }: { searchParams: Promise<{ v?: string | string[] }> }) {
  const params = await searchParams;
  const ids = (Array.isArray(params.v) ? params.v.join(",") : params.v || "")
    .split(",")
    .map((value) => value.trim())
    .filter(Boolean)
    .slice(0, 6);
  const chosen = await Promise.all(ids.map(loadEntry));

  function statusOf(entry: Entry): string {
    if (entry.failed) return "UNAVAILABLE";
    if (entry.accepted) return entry.tco ? "READY" : "UNAVAILABLE";
    if (entry.restricted) return "RESTRICTED";
    return "RESEARCH ONLY";
  }

  return (
    <main id="main-content" className="container page-stack">
      <header className="page-heading">
        <p className="eyebrow">Vehicle comparison</p>
        <h1>Cost comparison</h1>
        <p className="muted">Engine-backed TCO at 15,000 km/year over 5 years. Research-only and restricted records are listed without numbers.</p>
      </header>
      {chosen.length === 0 && <p className="muted">Select variants from the catalogue.</p>}
      {chosen.length > 0 && (
        <section className="table-wrap">
          <table className="data-table">
            <caption className="sr-only">Vehicle comparison</caption>
            <thead>
              <tr>
                <th scope="col">Vehicle</th>
                <th scope="col">Powertrain</th>
                <th scope="col">5-year TCO</th>
                <th scope="col">Monthly</th>
                <th scope="col">Status</th>
              </tr>
            </thead>
            <tbody>
              {chosen.map((entry) => (
                <tr key={entry.id}>
                  <th scope="row">
                    {entry.make} {entry.model} {entry.variantName}
                    <span className="vehicle-id">{entry.id}</span>
                  </th>
                  <td>{entry.powertrain}</td>
                  <td className="numeric">{entry.tco ? `${Number(entry.tco.total_5y_eur).toFixed(2)} EUR` : "—"}</td>
                  <td className="numeric">{entry.tco ? `${Number(entry.tco.monthly_eur).toFixed(2)} EUR` : "—"}</td>
                  <td>{statusOf(entry)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
      {chosen.some((entry) => entry.tco) && (
        <div className="two-column">
          <section className="card">
            <h2>Monthly cost</h2>
            <BarList items={chosen.filter((entry) => entry.tco).map((entry) => ({
              label: `${entry.make} ${entry.model}`,
              value: Number((entry.tco as Record<string, unknown>).monthly_eur),
              display: `${Number((entry.tco as Record<string, unknown>).monthly_eur).toFixed(2)} EUR`,
            }))} />
          </section>
          <section className="card">
            <h2>Cost per 100 km</h2>
            <BarList items={chosen.filter((entry) => entry.tco).map((entry) => {
              const tco = entry.tco as Record<string, unknown>;
              const inputs = (tco.inputs ?? {}) as { annual_km?: number; years?: number };
              const total = Number(tco.total_5y_eur);
              const km = Number(inputs.annual_km) * Number(inputs.years);
              const per100 = km > 0 ? total / (km / 100) : 0;
              return { label: `${entry.make} ${entry.model}`, value: per100, display: `${per100.toFixed(2)} EUR` };
            })} />
          </section>
        </div>
      )}
      <div className="actions">
        <Link className="button button-secondary" href="/catalogue">Back to catalogue</Link>
        <Link className="button button-primary" href={`/reports?v=${ids.map(encodeURIComponent).join(",")}`}>Open printable report</Link>
      </div>
    </main>
  );
}
