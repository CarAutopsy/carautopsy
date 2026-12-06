import Link from "next/link";
import { BarList, MetricCard, Notice } from "../../components/Ui";
import { DATA_NOTICE, loadSiteData } from "../../lib/site";
import { evidenceBadge, formatEur, fuelOf, recalculate, vehicleLabel } from "../../lib/vehicle";

export const dynamic = "force-dynamic";

export default async function DashboardPage() {
  const { vehicles, baseline, warnings } = await loadSiteData();
  const assumption = {
    annualKm: baseline.annualKm,
    years: baseline.years,
    electricity: baseline.electricity,
    petrol: baseline.petrol,
    diesel: baseline.diesel,
    purchaseDeltaPct: 0,
    depreciationPctPerYear: 0,
    usedCarAgeYears: 3,
    usedCarKm: 45000,
    unexpectedMaintenanceEur: 0,
  };
  const rows = vehicles.map((vehicle) => recalculate(vehicle, assumption, baseline));
  const sorted = [...rows].sort((a, b) => a.monthly_adjusted_eur - b.monthly_adjusted_eur);
  const average = rows.length ? rows.reduce((sum, row) => sum + row.monthly_adjusted_eur, 0) / rows.length : null;
  const groups = ["Electric", "Hybrid", "Petrol", "Diesel"].map((group) => {
    const members = rows.filter((row) => fuelOf(row) === group);
    return {
      label: group,
      value: members.length ? members.reduce((sum, row) => sum + row.monthly_adjusted_eur, 0) / members.length : 0,
      display: members.length ? formatEur(members.reduce((sum, row) => sum + row.monthly_adjusted_eur, 0) / members.length) : "UNKNOWN",
      count: members.length,
    };
  });

  return (
    <main id="main-content" className="container page-stack">
      <header className="page-heading">
        <p className="eyebrow">Results dashboard</p>
        <h1>The portfolio at a glance.</h1>
        <p className="muted">Published baseline assumptions: {baseline.annualKm.toLocaleString("de-AT")} km/year over {baseline.years} years.</p>
      </header>
      {warnings.length > 0 && <Notice tone="warning">{warnings.map((warning) => <p key={warning}>{warning}</p>)}</Notice>}
      <Notice>{DATA_NOTICE}</Notice>
      <section className="metric-grid">
        <MetricCard label="Variants analysed" value={String(rows.length)} detail="Current published artifact" />
        <MetricCard label="Average monthly" value={average === null ? "UNKNOWN" : formatEur(average)} detail="Operating + statutory costs" />
        <MetricCard label="Lowest monthly" value={sorted[0] ? formatEur(sorted[0].monthly_adjusted_eur) : "UNKNOWN"} detail={sorted[0] ? vehicleLabel(sorted[0]) : "No records"} />
        <MetricCard label="Highest monthly" value={sorted[sorted.length - 1] ? formatEur(sorted[sorted.length - 1].monthly_adjusted_eur) : "UNKNOWN"} detail={sorted[sorted.length - 1] ? vehicleLabel(sorted[sorted.length - 1]) : "No records"} />
      </section>

      <div className="two-column">
        <section className="card">
          <h2>Monthly cost by vehicle</h2>
          <BarList items={rows.map((row) => ({ label: vehicleLabel(row), value: row.monthly_adjusted_eur, display: formatEur(row.monthly_adjusted_eur) }))} />
        </section>
        <section className="card">
          <h2>Powertrain averages</h2>
          <BarList items={groups.map((group) => ({ label: `${group.label} (${group.count})`, value: group.value, display: group.display }))} />
          <p className="muted small">Averages are shown only where at least one published record exists.</p>
        </section>
      </div>

      <section className="card">
        <div className="section-heading">
          <h2>Evidence table</h2>
          <Link className="text-link" href="/reports">Open printable report →</Link>
        </div>
        <div className="table-wrap">
          <table className="data-table">
            <caption className="sr-only">Published vehicle evidence and cost summary</caption>
            <thead><tr><th scope="col">Vehicle</th><th scope="col">Fuel</th><th scope="col">5-year cost</th><th scope="col">Monthly</th><th scope="col">Confidence</th></tr></thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.variant_id}>
                  <th scope="row">{vehicleLabel(row)}<span className="vehicle-id">{row.variant_id}</span></th>
                  <td>{fuelOf(row)}</td>
                  <td className="numeric">{formatEur(row.total_adjusted_eur)}</td>
                  <td className="numeric">{formatEur(row.monthly_adjusted_eur)}</td>
                  <td><span className="badge">{evidenceBadge(row, false)}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </main>
  );
}
