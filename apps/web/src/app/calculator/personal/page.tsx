import { Suspense } from "react";
import PersonalCalculator from "../../../components/PersonalCalculator";

export default function PersonalCalculatorPage() {
  return (
    <Suspense fallback={<p className="muted">Loading calculator...</p>}>
      <PersonalCalculator />
    </Suspense>
  );
}
