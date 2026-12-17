import Link from "next/link";
import { EstimatedBadge } from "../../components/EstimatedBadge";

export default function HandbookPage() {
  return (
    <main id="main-content" className="mx-auto max-w-4xl px-4 py-10 text-slate-900">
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
          ledger focused on Austrian (AT) and German (DE) statutory compliance. We check values against market-specific
          manufacturer documents, Certificates of Conformity (CoC) and ADAC records.
        </p>
      </section>

      <section id="calculations" className="mt-10 space-y-3">
        <h2 className="text-xl font-semibold">2. Calculations &amp; Methodology</h2>
        <div className="rounded-lg border border-slate-200 bg-slate-50 p-4 text-sm text-slate-800">
          <p className="font-semibold">Austrian vehicle data</p>
          <ul className="mt-2 list-disc space-y-1 pl-5">
            <li>
              <strong>Austrian KFG Eigengewicht:</strong> EU curb weight (<em>Leergewicht</em>,
              which includes a 75 kg driver) minus <strong>75 kg</strong>. Only applied when the
              source is confirmed as EU curb weight.
            </li>
            <li>
              <strong>30-Minute Continuous Power (Nennleistung):</strong> Required for Austrian{" "}
              <em>motorbezogene Versicherungssteuer</em>. Use the documented 30-minute
              rating (Nennleistung) for the exact variant. Peak motor power cannot substitute for it.
            </li>
            <li>
              <strong>Planned verification checks</strong> — Integration with readiness checks,
              tax packs and verified TCO is still in development. The planned checks will withhold
              a verified result if a required input is missing or estimated.
            </li>
          </ul>
        </div>
      </section>

      <section id="badges" className="mt-10 space-y-3">
        <h2 className="text-xl font-semibold">3. Badges &amp; Warnings Guide</h2>
        {process.env.CARAUTOPSY_HANDBOOK_SMOKE === "1" && (
          <EstimatedBadge tier="E1_CROSS_MARKET" basis="Synthetic test example" />
        )}
        <ul className="space-y-2 text-sm text-slate-700">
          <li>
            <strong>VERIFIED:</strong> The value has been checked against evidence for the
            specific field, vehicle variant and market. For Austrian own weight and 30-minute
            power, use a CoC, manufacturer documentation or an applicable ADAC record.
          </li>
          <li>
            <strong>~ Est. (planned)</strong> — A display estimate may use a VAT-adjusted price
            (E1), a comparable trim (E2) or a press or dealer source (E3). These values are
            ineligible as evidence for verified calculations.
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
          The estimation module sets a 90-day limit for E3 estimates. Automatic withdrawal
          of E1 and E2 estimates when their sources change is planned.
        </p>
      </section>

      <section id="exports" className="mt-10 space-y-2">
        <h2 className="text-xl font-semibold">5. Export &amp; API Contract</h2>
        <p className="text-sm text-slate-700">
          The planned discovery exports will pair each CSV value with a status column
          and include a <code>value_status</code> for each JSON field. Integration of these
          checks with statutory exports is pending.
        </p>
      </section>

      <section id="submit" className="mt-10 space-y-2">
        <h2 className="text-xl font-semibold">6. Report an Official Price List</h2>
        <p className="text-sm text-slate-700">
          Please share a link to a public manufacturer price list. Keep personal documents
          and vehicle identification numbers out of public issues.{" "}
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
