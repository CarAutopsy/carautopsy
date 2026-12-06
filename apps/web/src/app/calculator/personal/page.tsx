import Link from "next/link";
import { PersonalCalculator } from "../../../components/PersonalCalculator";
import { Notice } from "../../../components/Ui";
import { DATA_NOTICE, loadSiteData } from "../../../lib/site";
import { formatEur, vehicleLabel } from "../../../lib/vehicle";

export const dynamic = "force-dynamic";

export default async function PersonalCalculatorPage() {
  const { vehicles } = await loadSiteData();
  return (
    <main id="main-content" className="container page-stack">
      <header className="page-heading">
        <p className="eyebrow">Personal ownership</p>
        <h1>Model your own ownership cost.</h1>
        <p className="muted">Start from your own purchase, resale, running and financing assumptions. Nothing is saved or submitted.</p>
      </header>
      <Notice>{DATA_NOTICE}</Notice>
      <PersonalCalculator />
      <section className="card">
        <h2>Published benchmarks</h2>
        <p className="muted">Use these only as a starting point; they are not quotations and may not match your specification.</p>
        <ul className="benchmark-list">
          {vehicles.map((vehicle) => (
            <li key={vehicle.variant_id}>
              <span>{vehicleLabel(vehicle)}</span>
              <strong>{formatEur(vehicle.monthly_eur)}/month</strong>
              <span className="vehicle-id">{vehicle.variant_id}</span>
            </li>
          ))}
        </ul>
        <Link className="text-link" href="/catalogue">Inspect catalogue evidence →</Link>
      </section>
    </main>
  );
}
