import Link from "next/link";
import { Notice } from "../../components/Ui";

export const metadata = { title: "About" };

export default function AboutPage() {
  return (
    <main id="main-content" className="container page-stack">
      <header className="page-heading">
        <p className="eyebrow">About CarAutopsy</p>
        <h1>Evidence-gated ownership analysis.</h1>
        <p className="muted">CarAutopsy is a financial-analysis workspace for Austrian vehicle ownership. It is built to show what is known, what is estimated and what is missing.</p>
      </header>
      <Notice>This is a local preview. No public deployment, tracking or customer data collection is active.</Notice>
      <div className="two-column">
        <section className="card">
          <h2>What the numbers mean</h2>
          <p>Published figures come from the existing evidence-gated TCO artifact. They cover operating and statutory costs only and do not imply a financing quote or a resale guarantee.</p>
          <p>Calculator results are based on your explicit assumptions. They are labelled as user assumptions, not verified CarAutopsy vehicle figures.</p>
        </section>
        <section className="card">
          <h2>What we do not do</h2>
          <ul className="list">
            <li>We do not invent missing vehicle specifications or statutory rates.</li>
            <li>We do not treat a low-confidence record as verified.</li>
            <li>We do not provide tax, legal or investment advice.</li>
            <li>We do not publish unlicensed vehicle photography.</li>
          </ul>
        </section>
      </div>
      <section className="card">
        <h2>Built for decisions</h2>
        <p className="muted">Use the catalogue to inspect evidence, compare vehicles on identical assumptions, model personal or business ownership, plan a small fleet and print an A4 report.</p>
        <div className="actions">
          <Link className="button button-primary" href="/catalogue">Explore the catalogue</Link>
          <Link className="button button-secondary" href="/contact">Contact</Link>
        </div>
      </section>
    </main>
  );
}
