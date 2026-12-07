import Link from "next/link";
import { readLedgerFamilies } from "../../lib/ledger-server";
import { filterLedger } from "../../lib/ledger-browse.mjs";

export const dynamic = "force-dynamic";

export default async function CataloguePage({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const raw = await searchParams;
  const get = (key: string) => (Array.isArray(raw[key]) ? raw[key]?.[0] : raw[key]) || "";
  const q = get("q");
  const make = get("make");
  let families: Awaited<ReturnType<typeof readLedgerFamilies>>;
  try {
    families = await readLedgerFamilies();
  } catch {
    return (
      <main id="main-content" className="container page-stack">
        <h1>Browse vehicles</h1>
        <p className="notice warning" role="alert">The research inventory is unavailable. Please retry.</p>
        <Link href="/catalogue/configurations">Open existing configuration catalogue</Link>
      </main>
    );
  }
  const makes = [...new Set(families.map((row) => row.make))];
  const visible = filterLedger(families, q, make);
  const researched = visible.filter((row) => row.status === "researched");
  const planned = visible.filter((row) => row.status === "planned");
  return (
    <main id="main-content" className="container page-stack">
      <header className="page-heading">
        <p className="eyebrow">Vehicle catalogue</p>
        <h1>Browse vehicles</h1>
        <p className="muted">Search recorded model families. Research entries are not verified configurations or offers.</p>
      </header>
      <form className="card filter-grid" action="/catalogue" method="get">
        <label>Search<input className="input" name="q" data-testid="catalogue-search" defaultValue={q} placeholder="Tesla, BYD, Golf..." /></label>
        <label>Manufacturer<select className="input" name="make" defaultValue={make}>
          <option value="">All manufacturers</option>
          {makes.map((name) => <option key={name} value={name}>{name}</option>)}
        </select></label>
        <div className="actions"><button className="button button-primary" type="submit">Search</button><Link className="button button-secondary" href="/catalogue">Clear</Link></div>
      </form>
      <p className="muted" data-testid="ledger-count">{researched.length} researched model families · {planned.length} pending research</p>
      <p><Link href="/catalogue/configurations">Open existing configuration and comparison catalogue</Link></p>
      {visible.length === 0 && <p>No recorded model families match these filters.</p>}
      {researched.length > 0 && <section className="card">
        <h2>Researched models</h2>
        <div className="manufacturer-grid">
          {researched.map((row) => <div key={row.id} className="manufacturer-card" data-family-id={row.id}>
            <strong>{row.name}</strong>
            <span className="muted small">Research only</span>
            <Link href={`/catalogue/configurations?q=${encodeURIComponent(row.name.replace(/^VW /, "Volkswagen "))}`}>Search existing configurations</Link>
          </div>)}
        </div>
      </section>}
      {planned.length > 0 && <section className="card">
        <h2>Pending research</h2>
        <div className="manufacturer-grid">
          {planned.map((row) => <div key={row.id} className="manufacturer-card" data-family-id={row.id}><strong>{row.name}</strong><span className="muted small">Not researched yet</span></div>)}
        </div>
      </section>}
    </main>
  );
}
