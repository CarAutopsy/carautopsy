import Link from "next/link";
import { CompareView } from "../../components/CompareView";
import { Notice } from "../../components/Ui";
import { DATA_NOTICE, loadSiteData } from "../../lib/site";

export const dynamic = "force-dynamic";

function first(value: string | string[] | undefined): string {
  return Array.isArray(value) ? value[0] ?? "" : value ?? "";
}

export default async function ComparePage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const params = await searchParams;
  const { vehicles, baseline, warnings, synthetic } = await loadSiteData();
  const requested = first(params.v).split(",").map((value) => value.trim()).filter(Boolean);
  const valid = requested.filter((id) => vehicles.some((vehicle) => vehicle.variant_id === id)).slice(0, 4);
  const selected = valid.length > 0 ? valid : vehicles.slice(0, 2).map((vehicle) => vehicle.variant_id);

  return (
    <main id="main-content" className="container page-stack">
      <header className="page-heading">
        <p className="eyebrow">Comparison</p>
        <h1>Put the numbers side by side.</h1>
        <p className="muted">The same baseline assumptions are applied to every selected vehicle. Open the catalogue to change the selection.</p>
      </header>
      {requested.length > 0 && valid.length !== requested.length && (
        <Notice tone="warning">Some requested vehicle IDs were not found in the published artifact and were ignored.</Notice>
      )}
      {valid.length === 0 && vehicles.length > 0 && (
        <Notice>No valid selection was supplied, so the first two published variants are shown as a preview.</Notice>
      )}
      {warnings.length > 0 && <Notice tone="warning">{warnings.map((warning) => <p key={warning}>{warning}</p>)}</Notice>}
      <Notice>{DATA_NOTICE}</Notice>
      <CompareView vehicles={vehicles} selected={selected} baseline={baseline} synthetic={synthetic} />
      <p className="muted small"><Link className="text-link" href="/catalogue">← Back to catalogue</Link></p>
    </main>
  );
}
