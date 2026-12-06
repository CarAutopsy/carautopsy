import { CatalogueClient } from "../../components/CatalogueClient";
import { Notice } from "../../components/Ui";
import { DATA_NOTICE, loadSiteData } from "../../lib/site";

export const dynamic = "force-dynamic";

export default async function CataloguePage() {
  const { vehicles, warnings, synthetic } = await loadSiteData();
  return (
    <main id="main-content" className="container page-stack">
      <header className="page-heading">
        <p className="eyebrow">Vehicle catalogue</p>
        <h1>Find the right variant. See the whole cost.</h1>
        <p className="muted">Search published records, inspect evidence labels and select up to four vehicles for a side-by-side comparison.</p>
      </header>
      {warnings.length > 0 && <Notice tone="warning">{warnings.map((warning) => <p key={warning}>{warning}</p>)}</Notice>}
      <Notice>{DATA_NOTICE}</Notice>
      <CatalogueClient vehicles={vehicles} synthetic={synthetic} />
      <p className="muted small">Vehicle photography is intentionally absent from this local build. The catalogue is a financial analysis tool, not a vehicle showroom.</p>
    </main>
  );
}
