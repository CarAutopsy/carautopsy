import HandbookPage from "../../../../src/app/handbook/page";
import { EstimatedBadge } from "../../../../src/components/EstimatedBadge";

export default function BadgeFixture() {
  return (
    <>
      <EstimatedBadge tier="E1_CROSS_MARKET" basis="Synthetic test example" />
      <HandbookPage />
    </>
  );
}
