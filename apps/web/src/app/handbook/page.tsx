import Link from "next/link";

export default function HandbookPage() {
  return (
    <main className="mx-auto max-w-4xl px-4 py-10 text-slate-900">
      <h1 className="text-3xl font-bold tracking-tight">CarAutopsy Handbook &amp; Help</h1>
      <p className="mt-2 text-slate-600">
        Evidence-first vehicle identity, Austrian/German statutory calculations, badges, and terms.
      </p>

      <nav aria-label="Handbook sections" className="mt-6 flex flex-wrap gap-3 text-sm">
        <a href="#about" className="rounded bg-slate-100 px-3 py-1 hover:bg-slate-200">About</a>
        <a href="#calculations" className="rounded bg-slate-100 px-3 py-1 hover:bg-slate-200">Calculations</a>
        <a href="#badges" className="rounded bg-slate-100 px-3 py-1 hover:bg-slate-200">Badges &amp; Warnings</a>
        <a href="#freshness" className="rounded bg-slate-100 px-3 py-1 hover:bg-slate-200">Data Freshness</a>
        <a href="#exports" className="rounded bg-slate-100 px-3 py-1 hover:bg-slate-200">Exports &amp; API</a>
        <a href="#submit" className="rounded bg-slate-100 px-3 py-1 hover:bg-slate-200">Report a Price List</a>
        <a href="#terms" className="rounded bg-slate-100 px-3 py-1 hover:bg-slate-200">Terms &amp; Conditions</a>
      </nav>

      <section id="about" className="mt-10 space-y-2">
        <h2 className="text-xl font-semibold">1. About CarAutopsy</h2>
        <p className="text-sm leading-relaxed text-slate-700">
          CarAutopsy is an evidence-first vehicle specification and Total Cost of Ownership (TCO)
          ledger focused on Austrian (AT) and German (DE) statutory compliance. Every statutory
          figure is traced to an official OEM price list, Certificate of Conformity (CoC), ADAC,
          ÖAMTC, or Eurotax source.
        </p>
      </section>

      <section id="calculations" className="mt-10 space-y-3">
        <h2 className="text-xl font-semibold">2. Calculations &amp; Methodology</h2>
        <div className="rounded-lg border border-slate-200 bg-slate-50 p-4 text-sm text-slate-800">
          <p className="font-semibold">Worked AT vs. DE Statutory Example</p>
          <ul className="mt-2 list-disc space-y-1 pl-5">
            <li>
              <strong>Austrian KFG Eigengewicht:</strong> EU curb weight (<em>Leergewicht</em>,
              which includes a 75 kg driver) minus <strong>75 kg</strong>. Only applied when the
              source is confirmed as EU curb weight.
            </li>
            <li>
              <strong>30-Minute Continuous Power (Nennleistung):</strong> Required for Austrian{" "}
              <em>motorbezogene Versicherungssteuer</em>. Peak kW is never substituted.
            </li>
            <li>
              <strong>Statutory Firewall:</strong> If any required input is missing or{" "}
              <code>ESTIMATED</code>, statutory tax packs and verified TCO are withheld.
            </li>
          </ul>
        </div>
      </section>

      <section id="badges" className="mt-10 space-y-3">
        <h2 className="text-xl font-semibold">3. Badges &amp; Warnings Guide</h2>
        <ul className="space-y-2 text-sm text-slate-700">
          <li>
            <strong>VERIFIED:</strong> Backed by primary OEM, ADAC, ÖAMTC, or Eurotax evidence.
          </li>
          <li>
            <strong>~ Est. (E1 / E2 / E3):</strong> Best-effort display estimate only. Never
            promotes a vehicle to <code>TCO_READY_AT_AND_DE</code> and excluded from statutory
            guarantees.
          </li>
          <li>
            <strong>DE-only:</strong> Confirmed not officially distributed in Austria.
          </li>
          <li>
            <strong>BLOCKED:</strong> Missing required statutory inputs; cannot be computed
            without fabrication.
          </li>
        </ul>
      </section>

      <section id="freshness" className="mt-10 space-y-2">
        <h2 className="text-xl font-semibold">4. Data Freshness &amp; Changelog</h2>
        <p className="text-sm text-slate-700">
          Current inventory baseline: <strong>v24+</strong>. E3 press/dealer estimates are
          flagged stale after 90 days; E1/E2 estimates invalidate immediately when their source
          observations change.
        </p>
      </section>

      <section id="exports" className="mt-10 space-y-2">
        <h2 className="text-xl font-semibold">5. Export &amp; API Contract</h2>
        <p className="text-sm text-slate-700">
          All CSV/JSON discovery exports include a paired <code>value_status</code> column (
          <code>VERIFIED</code> vs. <code>ESTIMATED</code>) so downstream spreadsheets never drop
          the distinction. Statutory exports unconditionally reject <code>ESTIMATED</code> rows.
        </p>
      </section>

      <section id="submit" className="mt-10 space-y-2">
        <h2 className="text-xl font-semibold">6. Report an Official Price List</h2>
        <p className="text-sm text-slate-700">
          Have an official OEM PDF or CoC that upgrades an <code>~ Est.</code> or{" "}
          <code>BLOCKED</code> row?{" "}
          <Link
            href="https://github.com/CarAutopsy/carautopsy/issues/new"
            className="font-semibold text-sky-700 underline"
          >
            Submit a source on GitHub
          </Link>
          .
        </p>
      </section>

      <section id="terms" className="mt-10 space-y-2">
        <h2 className="text-xl font-semibold">7. Terms &amp; Conditions</h2>
        <p className="text-sm text-slate-700">
          CarAutopsy provides informational calculations based on documented sources and is not
          tax, legal, or financial advice. Estimated figures carry no statutory guarantee.
        </p>
      </section>
    </main>
  );
}
