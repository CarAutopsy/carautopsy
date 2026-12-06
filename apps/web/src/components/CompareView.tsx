import Link from "next/link";
import type { Baseline, Recalculated, Vehicle } from "../lib/vehicle";
import { evidenceBadge, formatEur, fuelOf, recalculate, vehicleLabel } from "../lib/vehicle";
import { BarList } from "./Ui";
import { PrintButton } from "./PrintButton";

export function CompareView({
  vehicles, selected, baseline, synthetic,
}: {
  vehicles: Vehicle[];
  selected: string[];
  baseline: Baseline;
  synthetic: boolean;
}) {
  const chosen = selected
    .map((id) => vehicles.find((vehicle) => vehicle.variant_id === id))
    .filter((vehicle): vehicle is Vehicle => Boolean(vehicle));
  if (chosen.length === 0) {
    return (
      <div className="card">
        <p className="empty-state">Choose at least one vehicle from the catalogue to compare.</p>
        <Link className="button button-primary" href="/catalogue">Open catalogue</Link>
      </div>
    );
  }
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
  const rows = chosen.map((vehicle) => recalculate(vehicle, assumption, baseline));
  return (
    <div className="stack">
      <div className="actions no-print">
        <Link className="button button-secondary" href="/catalogue">Change selection</Link>
        <Link className="button button-primary" href={`/reports?v=${encodeURIComponent(chosen.map((v) => v.variant_id).join(","))}`}>
          Open printable report
        </Link>
        <PrintButton />
      </div>

      <section className="card">
        <h2>Cost comparison</h2>
        <div className="table-wrap">
          <table className="data-table comparison-table">
            <caption className="sr-only">Side-by-side ownership cost comparison</caption>
            <thead>
              <tr>
                <th scope="col">Component</th>
                {rows.map((row: Recalculated) => <th scope="col" key={row.variant_id}>{vehicleLabel(row)}</th>)}
              </tr>
            </thead>
            <tbody>
              {([
                ["Purchase price", (row: Recalculated) => formatEur(row.purchase_eur)],
                ["NoVA / one-off tax", (row: Recalculated) => formatEur(row.nova_eur)],
                ["Motor tax over period", (row: Recalculated) => formatEur(row.motor_tax_monthly_eur * 12 * assumption.years)],
                ["Energy", (row: Recalculated) => formatEur(row.energy_5y_eur)],
                ["Maintenance", (row: Recalculated) => formatEur(row.maintenance_5y_eur)],
                ["Insurance proxy", (row: Recalculated) => formatEur(row.insurance_5y_eur)],
                ["Tyres + inspection", (row: Recalculated) => formatEur(row.tyres_5y_eur + row.inspection_5y_eur)],
                ["Total operating + statutory", (row: Recalculated) => formatEur(row.total_adjusted_eur)],
                ["Monthly equivalent", (row: Recalculated) => formatEur(row.monthly_adjusted_eur)],
                ["Fuel / powertrain", (row: Recalculated) => fuelOf(row)],
                ["Evidence", (row: Recalculated) => evidenceBadge(row, synthetic)],
              ] as const).map(([label, value]) => (
                <tr key={label}>
                  <th scope="row">{label}</th>
                  {rows.map((row: Recalculated) => <td key={row.variant_id} className={label === "Fuel / powertrain" || label === "Evidence" ? "" : "numeric"}>{value(row)}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="card">
        <h2>Relative monthly cost</h2>
        <BarList
          items={rows.map((row: Recalculated) => ({ label: vehicleLabel(row), value: row.monthly_adjusted_eur, display: formatEur(row.monthly_adjusted_eur) }))}
        />
        <p className="muted small">The comparison uses the published baseline assumptions for every selected vehicle. Open a calculator to apply your own fuel, distance and ownership assumptions.</p>
      </section>
    </div>
  );
}
