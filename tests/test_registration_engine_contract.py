"""Direct engine and readiness calls follow the one date contract (D2)."""
import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from tco_engine import calculate_tco, load_country_config  # noqa: E402
from validate_tco_readiness import validate_variant_readiness  # noqa: E402

RECORD = ROOT / "catalog/variants/renault.5.etech.52kwh-150.json"


class EngineRegistrationContractTests(unittest.TestCase):
    def setUp(self):
        import json
        self.model = json.loads(RECORD.read_text(encoding="utf-8"))
        # Test the date contract, not the separate field-provenance gate.
        for key in ("field_provenance", "verification_status", "tco_ready", "price_verification"):
            self.model.pop(key, None)
        self.observed = copy.deepcopy(self.model)
        self.observed["registration"] = {"record_level": "instance", "first_registration_date": "2023-06-01"}
        self.packs = load_country_config(ROOT, "AT")

    def calc(self, record, **kwargs):
        return calculate_tco(record, *self.packs, allow_draft=True, country="AT", **kwargs)

    def test_model_date_is_never_used(self):
        before = copy.deepcopy(self.model)
        with self.assertRaisesRegex(ValueError, "first_registration_date"):
            self.calc(self.model)
        result = self.calc(self.model, scenario_registration_date="2026-09-01")
        self.assertEqual(result["first_registration_date"], "2026-09-01")
        self.assertEqual(self.model, before)
        self.assertIn("registration.first_registration_date", validate_variant_readiness(self.model))

    def test_used_instance_and_hypothetical_dates(self):
        used = self.calc(self.observed, ownership_start="2026-12-09")
        self.assertEqual((used["first_registration_date"], used["ownership_start"]), ("2023-06-01", "2026-12-09"))
        with self.assertRaisesRegex(ValueError, "conflicts"):
            self.calc(self.observed, scenario_registration_date="2026-09-01")
        result = self.calc(self.observed, scenario_registration_date="2026-09-01", hypothetical_registration=True)
        self.assertEqual(result["first_registration_date_source"], "scenario")


if __name__ == "__main__":
    unittest.main()
