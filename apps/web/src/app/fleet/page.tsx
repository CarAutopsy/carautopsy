import { FleetPlanner } from "../../components/FleetPlanner";
import { Notice } from "../../components/Ui";
import { DATA_NOTICE, loadSiteData } from "../../lib/site";

export const dynamic = "force-dynamic";

export default async function FleetPage() {
  const { vehicles, baseline, warnings } = await loadSiteData();
  return (
    <main id="main-content" className="container page-stack">
      <header className="page-heading">
        <p className="eyebrow">Fleet management</p>
        <h1>Plan a small fleet without spreadsheet drift.</h1>
        <p className="muted">Scale published vehicle costs by quantity and annual distance. Procurement, fleet discounts and resale timing remain outside the model.</p>
      </header>
      {warnings.length > 0 && <Notice tone="warning">{warnings.map((warning) => <p key={warning}>{warning}</p>)}</Notice>}
      <Notice>{DATA_NOTICE}</Notice>
      <FleetPlanner vehicles={vehicles} baseline={baseline} />
    </main>
  );
}
