import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

import tco_engine  # noqa: E402
from engine import comparison  # noqa: E402

STORED, REGISTERED, REVISION = comparison.load_scenarios()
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
        self.assertEqual(result["scenarioRevision"], REVISION)


if __name__ == "__main__":
    unittest.main()
