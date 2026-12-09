"""Isolated Phase 5a contract probe; synthetic inputs, no publication.

Run explicitly from the repository root with:
    python tools/rosetta_phase5a/estimate_probe.py
Uses the existing engine service, not a second TCO implementation.
A red contract test is a blocking finding, not permission to change data.
"""
import copy
import hashlib
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "apps" / "api"))
import engine_service as es  # noqa: E402


def scenario():
    # Entirely synthetic, not a Tesla homologation or accepted catalogue record.
    return {
        "identity": {"make": "Synthetic", "model": "BEV", "variant_name": "RWD"},
        "country": "AT",
        "gross_price_eur": 42000,
        "own_weight_kg": 1900,
        "maximum_mass_kg": 2400,
        "continuous_power_kw": 110,
        "consumption_kwh_100km": 14.0,
        "registration_date": "2027-01-01",
        "annual_km": 15000,
        "years": 5,
        "electricity_tariff": 0.30,
        "finance": {"type": "cash", "acquisition_basis": "gross",
                    "resale_cents": 1800000, "fees_cents": 0},
    }


def catalogue_digest():
    # Detect accidental writes to tracked catalogue JSON, not a DB census.
    return {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (ROOT / "catalog" / "variants").rglob("*.json")}


class ManualEstimateContract(unittest.TestCase):
    def test_synthetic_cash_convergence_without_optional_specs(self):
        result = es._estimate_bev(scenario())
        tco, finance = result["tco"], result["finance"]
        self.assertIs(result["estimate"], True)
        self.assertIsNone(tco["variant_id"])
        self.assertEqual(tco["data_confidence"], "USER_ASSUMPTION")
        self.assertEqual(tco["first_registration_date_source"], "scenario")
        self.assertIsNone(tco["production_year"])
        self.assertEqual(tco["energy_5y_eur"], 3150.00)
        self.assertEqual(tco["list_price_eur"], 42000.00)
        operating = round(tco["total_5y_eur"] * 100)
        self.assertEqual(finance["totals"]["economic_cost_cents"], 2400000 + operating)
        self.assertEqual(finance["totals"]["cash_flow_cents"], 2400000 + operating)
        self.assertEqual(finance["horizon_months"], 60)

    def test_consumption_sensitivity(self):
        a, b = scenario(), scenario()
        b["consumption_kwh_100km"] = 13.4
        ra, rb = es._estimate_bev(a), es._estimate_bev(b)
        self.assertAlmostEqual(ra["tco"]["energy_5y_eur"] - rb["tco"]["energy_5y_eur"], 135.0, places=2)

    def test_missing_statutory_inputs_fail_closed(self):
        for field in ("own_weight_kg", "continuous_power_kw", "maximum_mass_kg",
                      "registration_date", "consumption_kwh_100km", "gross_price_eur"):
            with self.subTest(field=field):
                payload = scenario()
                del payload[field]
                with self.assertRaises(ValueError):
                    es._estimate_bev(payload)

    def test_invalid_values_rejected(self):
        for field, value in (("continuous_power_kw", True), ("own_weight_kg", 0),
                             ("consumption_kwh_100km", float("nan")),
                             ("gross_price_eur", -1), ("electricity_tariff", -0.01),
                             ("own_weight_kg", 2500), ("country", "ZZ")):
            with self.subTest(field=field, value=value):
                payload = scenario()
                payload[field] = value
                with self.assertRaises(ValueError):
                    es._estimate_bev(payload)

    def test_no_catalogue_mutation_and_repeatability(self):
        before = catalogue_digest()
        self.assertTrue(before, "catalogue not present")
        p = scenario()
        original = copy.deepcopy(p)
        first = es._estimate_bev(p)
        second = es._estimate_bev(p)
        self.assertEqual(p, original)
        self.assertEqual(first, second)
        self.assertEqual(catalogue_digest(), before)

    def test_finance_cannot_override_engine_cost_and_price(self):
        p = scenario()
        p["finance"].update(cash_price_cents=1, operating_cents=1,
                            horizon_months=12, tco_operating_cents=1,
                            variant_id="untrusted-id")
        result = es._estimate_bev(p)
        self.assertIsNone(result["tco"]["variant_id"])
        self.assertEqual(result["finance"]["horizon_months"], 60)
        self.assertEqual(result["finance"]["totals"]["economic_cost_cents"],
                         2400000 + round(result["tco"]["total_5y_eur"] * 100))

    def test_used_ownership_start_is_not_registration_date(self):
        # Known contract gap on pinned base: estimate path drops ownership_start.
        # Intentionally red until implemented or used mode explicitly rejected.
        p = scenario()
        p.update(registration_date="2023-06-01", ownership_start="2026-12-09")
        try:
            result = es._estimate_bev(p)
        except ValueError:
            return  # unsupported used estimate is allowed to fail closed
        self.assertEqual(result["tco"]["ownership_start"], "2026-12-09")
        self.assertEqual(result["tco"]["first_registration_date"], "2023-06-01")

    def test_boolean_horizon_inputs_rejected(self):
        # Known validation gap to verify on actual runtime.
        for field in ("years", "annual_km"):
            with self.subTest(field=field):
                p = scenario()
                p[field] = True
                with self.assertRaises(ValueError):
                    es._estimate_bev(p)


if __name__ == "__main__":
    unittest.main(verbosity=2)
