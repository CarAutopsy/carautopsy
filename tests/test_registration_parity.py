import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from engine import registration  # noqa: E402
from engine.temporal import year_group, year_groups  # noqa: E402
from tco_engine import _with_scenario_registration_date  # noqa: E402
from validate_tco_readiness import validate_variant_readiness  # noqa: E402

MODEL = {"registration": {"first_registration_date": "2020-01-01"}}
OBSERVED = {"registration": {"record_level": "instance", "first_registration_date": "2023-06-01"}}
BROKEN = {"registration": {"record_level": "instance", "first_registration_date": "June 2023"}}
# name, record, date, ownership start, hypothetical, expected date or None for a refusal
CASES = (
    ("new", MODEL, "2026-12-09", None, False, "2026-12-09"),
    ("used", MODEL, "2023-06-01", "2026-12-09", False, "2023-06-01"),
    ("observed", OBSERVED, None, "2026-12-09", False, "2023-06-01"),
    ("observed conflict", OBSERVED, "2026-01-01", None, False, None),
    ("hypothetical", OBSERVED, "2026-01-01", None, True, "2026-01-01"),
    ("flag type", OBSERVED, "2026-01-01", None, "yes", None),
    ("invalid instance date", BROKEN, None, None, False, None),
    ("ownership before registration", MODEL, "2026-01-01", "2025-01-01", False, None),
    ("not a date", MODEL, "2026-13-01", None, False, None),
)


def attempt(call):
    try:
        return call()
    except ValueError:
        return None


class ParityTests(unittest.TestCase):
    def test_engine_api_and_readiness_agree(self):
        for name, record, stated, start, hypothetical, expected in CASES:
            with self.subTest(name):
                api = attempt(lambda: registration.resolve(record, {
                    "scenario_registration_date": stated, "ownership_start": start,
                    "hypothetical_registration": hypothetical})["first_registration_date"])
                direct = attempt(lambda: (lambda out: out[1] or out[2])(
                    _with_scenario_registration_date(record, stated, hypothetical, start)))
                findings = validate_variant_readiness(
                    record, scenario_registration_date=stated, ownership_start=start,
                    hypothetical_registration=hypothetical)
                refused = any(item.startswith(("registration:", "scenario_registration_date")) for item in findings)
                self.assertEqual((api, direct, refused), (expected, expected, expected is None))

    def test_ownership_defaults_to_registration(self):
        self.assertEqual(registration.resolve(MODEL, {"scenario_registration_date": "2026-01-15"})
                         ["ownership_start"], "2026-01-15")


class ModelYearTests(unittest.TestCase):
    def test_model_year_is_not_production_evidence(self):
        identity = {"model_year_from": 2025, "model_year_to": 2026}
        today = date(2026, 12, 11)
        self.assertEqual(year_group(identity, 2025, today), "model_year")
        self.assertEqual(year_groups(identity, today), {"2025": "model_year", "2026": "model_year"})
        self.assertEqual(year_group(identity, 2027, today), "excluded")
        self.assertEqual(year_group({"production": {"from": "2025"}}, 2025, today), "possible")


if __name__ == "__main__":
    unittest.main()
