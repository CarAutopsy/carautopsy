import Link from "next/link";
import { BarList } from "../../components/Ui";
import { ENGINE_URL } from "../../lib/engine";

export const dynamic = "force-dynamic";

type VehicleResponse = { record?: { identity?: Record<string, unknown> }; adapter?: { accepted?: boolean; missing_mandatory_inputs?: string[] } };
type ScenarioResponse = { tco?: Record<string, unknown>; error?: string };

async function fetchVehicle(id: string) {
  try {
    const res = await fetch(`${ENGINE_URL}/vehicles/${encodeURIComponent(id)}`, { cache: "no-store" });
    if (!res.ok) return null;
    return (await res.json()) as VehicleResponse;
  } catch {
    return null;
  }
}

async function fetchScenario(id: string) {
  try {
    const res = await fetch(`${ENGINE_URL}/scenario`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ variant_id: id, annual_km: 15000, years: 5 }),
      cache: "no-store",
    });
    if (!res.ok) return null;
    return (await res.json()) as ScenarioResponse;
  } catch {
    return null;
  }
}

export default async function ComparePage({ searchParams }: { searchParams: Promise<{ v?: string | string[] }> }) {
  const params = await searchParams;
  const ids = (Array.isArray(params.v) ? params.v.join(",") : params.v || "")
    .split(",")
    .map((value) => value.trim())
    .filter(Boolean)
    .slice(0, 4);
  const chosen = await Promise.all(ids.map(async (id) => ({ id, vehicle: await fetchVehicle(id), scenario: await fetchScenario(id) })));

  return (
    <main id="main-content" className="container page-stack">
      <header className="page-heading">
        <p className="eyebrow">Vehicle comparison</p>
        <h1>Cost comparison</h1>
        <p className="muted">Engine-backed TCO at 15,000 km/year over 5 years. Missing data remains UNKNOWN.</p>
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
              {chosen.map(({ id, vehicle, scenario }) => {
                const identity = (vehicle?.record as { identity?: Record<string, unknown> } | undefined)?.identity || {};
                const tco = scenario?.tco as Record<string, unknown> | undefined;
                return (
                  <tr key={id}>
                    <th scope="row">
                      {String(identity.make || "")} {String(identity.model || "")} {String(identity.variant_name || "")}
                      <span className="vehicle-id">{id}</span>
                    </th>
                    <td>{String(identity.powertrain || "UNKNOWN")}</td>
                    <td className="numeric">{tco ? `${Number(tco.total_5y_eur).toFixed(2)} EUR` : "UNKNOWN"}</td>
                    <td className="numeric">{tco ? `${Number(tco.monthly_eur).toFixed(2)} EUR` : "UNKNOWN"}</td>
                    <td>{vehicle?.adapter?.accepted ? "READY" : "MISSING FIELDS"}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </section>
      )}
      {chosen.length > 0 && chosen.some((item) => item.scenario?.tco) && (
        <div className="two-column">
          <section className="card">
            <h2>Monthly cost</h2>
            <BarList items={chosen.filter((item) => item.scenario?.tco).map((item) => {
              const tco = item.scenario?.tco as Record<string, unknown>;
              const identity = (item.vehicle?.record as { identity?: Record<string, unknown> } | undefined)?.identity || {};
              return { label: `${identity.make || ""} ${identity.model || ""}`, value: Number(tco.monthly_eur), display: `${Number(tco.monthly_eur).toFixed(2)} EUR` };
            })} />
          </section>
          <section className="card">
            <h2>Cost per 100 km</h2>
            <BarList items={chosen.filter((item) => item.scenario?.tco).map((item) => {
              const tco = item.scenario?.tco as Record<string, unknown>;
              const identity = (item.vehicle?.record as { identity?: Record<string, unknown> } | undefined)?.identity || {};
              const total = Number(tco.total_5y_eur);
              const km = Number((tco.inputs as { annual_km: number }).annual_km) * Number((tco.inputs as { years: number }).years);
              const per100 = km > 0 ? total / (km / 100) : 0;
              return { label: `${identity.make || ""} ${identity.model || ""}`, value: per100, display: `${per100.toFixed(2)} EUR` };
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
