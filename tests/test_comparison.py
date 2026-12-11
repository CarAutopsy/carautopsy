import copy
import json
import sys
import unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

import tco_engine  # noqa: E402
from engine import comparison  # noqa: E402

STORED, REGISTERED, _ = comparison.load_scenarios()
AMBIGUOUS = "mercedes-benz.cla-250-elektrisch-mma-800v.standard.rwd.bev::DE"
INVENTORY = {item["config_id"]: item for item in json.loads(
    (ROOT / comparison.INVENTORY).read_text(encoding="utf-8"))["configurations"]}


class ComparisonTests(unittest.TestCase):
    def test_baseline_shows_the_stored_figures_unchanged(self):
        for key, stored in STORED.items():
            row = comparison.compare([key])["rows"][0]
            self.assertFalse(row["isUserAssumption"])
            for field in comparison.RESULT_FIELDS:
                self.assertEqual(row[field], stored[field], (key, field))

    def test_changed_assumptions_equal_a_direct_engine_run(self):
        for key, stored in STORED.items():
            if key == AMBIGUOUS:
                continue
            for km, tariff in ((10000, None), (20000, 0.45), (12345, 0.3), (None, 0.7)):
                row = comparison.compare([key], km, tariff)["rows"][0]
                taxes, defaults, inspections = tco_engine.load_country_config(ROOT, stored["market"])
                defaults = copy.deepcopy(defaults)
                if km:
                    defaults["annual_km_default"] = km
                if tariff:
                    defaults["electricity"]["default_tariff_eur_kwh"] = tariff
                direct = comparison._engine_run(stored, INVENTORY[stored["config_id"]], REGISTERED,
                                                taxes, defaults, inspections)
                self.assertIsNone(row["recomputeBlocked"])
                for field in comparison.RESULT_FIELDS:
                    self.assertEqual(row[field], direct[field], (key, km, tariff, field))

    def test_client_supplied_rows_and_unknown_ids_are_refused(self):
        forged = dict(next(iter(STORED.values())), total_5y_eur=1)
        for ids in ([forged], ["forged.vehicle::AT"], "not-a-list"):
            with self.assertRaises(ValueError):
                comparison.compare(ids)

    def test_unreproducible_scenario_is_not_recalculated_or_ranked(self):
        key, stored = next(iter(STORED.items()))
        row = comparison._row(dict(stored, total_5y_eur=stored["total_5y_eur"] + 1), REGISTERED,
                              INVENTORY[stored["config_id"]], 20000, None, ROOT)
        self.assertIn("does not reproduce", row["recomputeBlocked"])
        self.assertEqual(row["total_5y_eur"], stored["total_5y_eur"] + 1)

    def test_result_is_labelled_indicative(self):
        result = comparison.compare([next(iter(STORED))])
        self.assertIn("Indicative", result["evidenceLabel"])
        self.assertRegex(result["scenarioRevision"], "^[0-9a-f]{16}$")

    def test_conflicting_prices_keep_the_reference_and_block_recalculation_and_ranking(self):
        prices = {item["price_value"] for item in INVENTORY[STORED[AMBIGUOUS]["config_id"]]["market_observations"]
                  if item["market"] == "DE"}
        self.assertEqual(prices, {52872.0, 55869.0})
        other = next(key for key in STORED if key != AMBIGUOUS)
        for km, tariff in ((None, None), (20000, 0.45)):
            result = comparison.compare([AMBIGUOUS, other], km, tariff)
            row = result["rows"][0]
            self.assertIn("competing price observations", row["recomputeBlocked"])
            self.assertIn("ambiguous", row["provenanceBadge"])
            for field in comparison.RESULT_FIELDS:
                self.assertEqual(row[field], STORED[AMBIGUOUS][field], field)
            self.assertIsNone(result["summary"]["cheapestConfigId"])
            self.assertFalse(any(item["isLowestMonthly"] for item in result["rows"]))
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            taxes, defaults, inspections = tco_engine.load_country_config(ROOT, "DE")
            comparison._engine_run(STORED[AMBIGUOUS], INVENTORY[STORED[AMBIGUOUS]["config_id"]], REGISTERED,
                                   taxes, defaults, inspections)

    def test_rights_are_rechecked_before_disclosure(self):
        stored = STORED[AMBIGUOUS]
        for change in ({"source_kinds": []}, {"market_observations": []}):
            with self.assertRaisesRegex(ValueError, "not authorized"):
                comparison._authorize(stored, {**INVENTORY[stored["config_id"]], **change})

    def test_comparison_refuses_an_internal_row_even_if_it_is_listed(self):
        document = json.loads((ROOT / "data/inventory/ev_tco_scenarios_10.json").read_text(encoding="utf-8"))
        row = next(item for item in document["scenarios"] if item["visibility"] == "INTERNAL")
        key = f"{row['config_id']}::{row['market']}"
        with mock.patch.object(comparison, "load_scenarios", return_value=({key: row}, "2026-01-15", "x")):
            with self.assertRaisesRegex(ValueError, "not authorized"):
                comparison.compare([key])

    def test_stale_revision_is_refused(self):
        key = next(iter(STORED))
        current = comparison.compare([key])["scenarioRevision"]
        self.assertTrue(comparison.compare([key], expected_revision=current)["rows"])
        with self.assertRaisesRegex(ValueError, "stale scenario revision"):
            comparison.compare([key], expected_revision="0" * 16)


if __name__ == "__main__":
    unittest.main()
