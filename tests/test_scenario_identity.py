"""Deterministic scenario identity tests (ROADWORTHY IV addendum C, Task 1)."""
from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "apps" / "api"))

import engine_service as es  # noqa: E402

VEHICLE = "renault.5.etech.52kwh-150"
BASE = {"scenario_registration_date": "2026-01-15", "variant_id": VEHICLE, "country": "AT", "annual_km": 15000, "years": 5}
CHANGES = (
    {"variant_id": "alfa-romeo.junior.elettrica"},
    {"country": "DE"},
    {"annual_km": 16000},
    {"years": 4},
    {"electricity_tariff": 0.41},
    {"scenario_registration_date": "2026-03-01"},
    {"ownership_start": "2027-01-01"},
)
FINANCE = {"type": "cash", "resale_cents": 1000000}


def scenario_id(payload):
    return es._calculate_scenario(payload)["scenario_id"]


def report_id(payload):
    return es._report(payload)["scenario_id"]


ENDPOINTS = (("scenario", scenario_id), ("report", report_id))


_REAL_LOOKUP = es._variant_by_id


def with_synthetic_german_offer(variant_id):
    """Test-only DE offer; the catalogue has none and is not modified."""
    record = copy.deepcopy(_REAL_LOOKUP(variant_id))
    if record is not None:
        record["offers"].append(dict(record["offers"][0], country="DE", market="DE"))
    return record


class ScenarioIdentityTests(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.object(es, "_variant_by_id", with_synthetic_german_offer)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_identical_effective_inputs_produce_identical_ids(self):
        defaults = es.country_config("AT")[1]
        implicit = {"variant_id": VEHICLE, "country": "AT", "scenario_registration_date": "2026-01-15"}
        explicit = dict(implicit, annual_km=defaults["annual_km_default"],
                        years=defaults["horizon_years_default"])
        for name, ident in ENDPOINTS:
            with self.subTest(endpoint=name):
                self.assertTrue(ident(BASE).startswith("SCN-"))
                self.assertEqual(ident(BASE), ident(dict(BASE)))
                self.assertEqual(ident(implicit), ident(explicit))

    def test_key_ordering_does_not_change_identity(self):
        reordered = dict(reversed(list(BASE.items())))
        for name, ident in ENDPOINTS:
            with self.subTest(endpoint=name):
                self.assertEqual(ident(BASE), ident(reordered))

    def test_changed_effective_inputs_change_identity(self):
        for name, ident in ENDPOINTS:
            for change in CHANGES:
                with self.subTest(endpoint=name, change=change):
                    self.assertNotEqual(ident(BASE), ident({**BASE, **change}))

    def test_additional_report_vehicle_changes_identity(self):
        two = {**BASE, "variant_ids": [VEHICLE, "alfa-romeo.junior.elettrica"]}
        self.assertNotEqual(report_id(BASE), report_id(two))

    def test_report_finance_terms_change_identity(self):
        first = {**BASE, "finance": FINANCE}
        second = {**BASE, "finance": dict(FINANCE, resale_cents=2000000)}
        self.assertNotEqual(report_id(first), report_id(second))

    def test_every_additional_report_vehicle_counts(self):
        second, third = "alfa-romeo.junior.elettrica", "bmw.ix1.xdrive30"
        ids = [report_id({**BASE, "variant_ids": [VEHICLE, other]}) for other in (second, third)]
        self.assertNotEqual(ids[0], ids[1])

    def test_equivalent_finance_terms_keep_identity(self):
        plain = {**BASE, "finance": FINANCE}
        restated = {**BASE, "finance": {"resale_cents": 1000000, "type": "CASH",
                                        "horizon_months": 60, "country": "AT", "discount_rate_bp": None}}
        self.assertEqual(report_id(plain), report_id(restated))
        self.assertNotEqual(report_id(plain), report_id(BASE))

    def test_scenario_and_report_agree_for_identical_effective_inputs(self):
        for change in ({},) + CHANGES:
            with self.subTest(change=change):
                self.assertEqual(scenario_id({**BASE, **change}), report_id({**BASE, **change}))


if __name__ == "__main__":
    unittest.main()
