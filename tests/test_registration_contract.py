"""WO-1b registration-date contract (D2; AT-4 used vehicle, AT-5 trace)."""
import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "apps" / "api"))

import engine_service as es  # noqa: E402
from engine import registration  # noqa: E402

VARIANT = "renault.5.etech.52kwh-150"


def request(first, start=None, **extra):
    context = {"first_registration_date": first, "ownership_start": start or first,
               "basis": "customer_assumption"}
    return {"variant_id": VARIANT, "country": "AT", "registration_context": context, **extra}


class RegistrationContractTests(unittest.TestCase):
    def test_customer_date_governs_tax_and_inspection_without_touching_the_record(self):
        before = copy.deepcopy(es._variant_by_id(VARIANT))
        early = es._calculate_scenario(request("2024-02-15"))
        late = es._calculate_scenario(request("2026-09-15"))
        self.assertEqual(early["tco"]["first_registration_date"], "2024-02-15")
        self.assertEqual(late["tco"]["first_registration_date"], "2026-09-15")
        self.assertNotEqual(early["tco"]["inspection_due_dates"], late["tco"]["inspection_due_dates"])
        self.assertNotEqual(early["tco"]["motor_tax_horizon_eur"], late["tco"]["motor_tax_horizon_eur"])
        self.assertNotEqual(early["scenario_id"], late["scenario_id"])
        self.assertIsNone(late["tco"]["production_year"])
        self.assertEqual(es._variant_by_id(VARIANT), before)

    def test_used_vehicle_calculates_over_the_ownership_period(self):
        result = es._calculate_scenario(request("2023-06-01", "2026-12-09"))
        self.assertTrue(all(day >= "2026-12-09" for day in result["tco"]["inspection_due_dates"]))

    def test_a_catalogue_date_never_fills_a_missing_customer_date(self):
        for call in (es._calculate_scenario, es._report):
            with self.assertRaisesRegex(ValueError, "first_registration_date is required"):
                call({"variant_id": VARIANT, "country": "AT"})

    def test_invalid_contexts_fail_closed(self):
        record = es._variant_by_id(VARIANT)
        for payload in (request("2026-02-31"), request("2026-05-01", "2026-04-01"),
                        request("2026-05-01", scenario_registration_date="2026-01-01"),
                        {"registration_context": {"first_registration_date": "2026-05-01",
                                                  "basis": "observed_instance"}}):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                registration.resolve(record, payload)

    def test_observed_vehicle_conflicts_need_hypothetical_mode(self):
        record = {"registration": {"record_level": "instance", "first_registration_date": "2022-03-04"}}
        self.assertEqual(registration.resolve(record, {})["basis"], "observed_instance")
        context = {"first_registration_date": "2026-01-02", "basis": "customer_assumption"}
        with self.assertRaisesRegex(ValueError, "hypothetical"):
            registration.resolve(record, {"registration_context": context})
        allowed = registration.resolve(record, {"registration_context": {**context, "hypothetical": True}})
        self.assertEqual(allowed["first_registration_date"], "2026-01-02")


if __name__ == "__main__":
    unittest.main()
