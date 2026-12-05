"""Guard for the 2026-12-04 owner decision on the €15 re-inspection cost.

The owner accepted ``reinspection_cost_eur: 15.00`` as ``UNSOURCED_DEFAULT``
in both AT and DE (see
``docs/operations/AT_TAX_PACK_VERIFICATION_DECISION_2026-11-29.md``,
OWNER-DECISION AMENDMENT 2026-12-04, second amendment). These tests fail if
either country pack loses the ``UNSOURCED_DEFAULT`` provenance tag or changes
the ``15.00`` value, so the decision cannot silently regress.
"""
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


class ReinspectionCostDefaultGuard(unittest.TestCase):
    def _load(self, country):
        path = ROOT / "country-packs" / country / "inspections.yaml"
        self.assertTrue(path.exists(), f"{path} is missing")
        return yaml.safe_load(path.read_text(encoding="utf-8"))

    def _check(self, country):
        data = self._load(country)
        self.assertEqual(
            data["defaults"]["reinspection_cost_eur"],
            15.00,
            f"{country}: reinspection_cost_eur must stay 15.00 per the "
            "2026-12-04 owner decision",
        )
        provenance = data["provenance"]["defaults.reinspection_cost_eur"]
        self.assertEqual(
            provenance["class"],
            "UNSOURCED_DEFAULT",
            f"{country}: reinspection_cost_eur must stay tagged "
            "UNSOURCED_DEFAULT per the 2026-12-04 owner decision",
        )
        self.assertIsNone(provenance["source_id"])

    def test_at_reinspection_cost_is_unsourced_default_15(self):
        self._check("AT")

    def test_de_reinspection_cost_is_unsourced_default_15(self):
        self._check("DE")


if __name__ == "__main__":
    unittest.main()
