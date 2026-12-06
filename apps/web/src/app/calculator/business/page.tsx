import { BusinessCalculator } from "../../../components/BusinessCalculator";
import { Notice } from "../../../components/Ui";
import { DATA_NOTICE } from "../../../lib/site";

export const dynamic = "force-static";

export default function BusinessCalculatorPage() {
  return (
    <main id="main-content" className="container page-stack">
      <header className="page-heading">
        <p className="eyebrow">Business ownership</p>
        <h1>Illustrative business cost analysis.</h1>
        <p className="muted">Add VAT recovery and deductibility assumptions to the same ownership arithmetic. Tax treatment must be confirmed by an accountant.</p>
      </header>
      <Notice>{DATA_NOTICE}</Notice>
      <Notice tone="warning">VAT and tax-shield figures are explicit user assumptions. CarAutopsy does not provide tax advice and does not claim statutory deductibility.</Notice>
      <BusinessCalculator />
    </main>
  );
}
