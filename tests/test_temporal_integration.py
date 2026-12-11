"""WO-1b AT-1 to AT-3: endpoint states, precision and freshness."""
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.temporal import year_applicability  # noqa: E402

TODAY = date(2026, 12, 11)
CLOSED = {"production": {"from": "2023-01", "to": "2025-06"}}


def open_from_2025(observed_at):
    return {"production": {"from": "2025-01", "end_status": "open_confirmed",
                           "observed_at": observed_at, "freshness_policy_version": "freshness-v1"}}


def matching(identity, years=(2022, 2023, 2024, 2025, 2026, 2027)):
    return [year for year in years if year_applicability(identity, year, TODAY) != "none"]


class TemporalIntegrationTests(unittest.TestCase):
    def test_closed_and_open_confirmed_spans(self):
        self.assertEqual(matching(CLOSED), [2023, 2024, 2025])
        self.assertEqual(matching(open_from_2025("2026-12-01")), [2025, 2026])

    def test_unknown_end_covers_only_the_start_year_as_possible(self):
        identity = {"model_year_from": 2024, "model_year_to": None}
        self.assertEqual(matching(identity), [2024])
        self.assertEqual(year_applicability(identity, 2024, TODAY), "possible")

    def test_stale_open_confirmation_is_not_open_ended(self):
        self.assertEqual(matching(open_from_2025("2025-01-15")), [2025])

    def test_missing_or_malformed_start_matches_nothing(self):
        for identity in ({}, {"model_year_to": 2025}, {"production": {"from": "2025-13"}}):
            self.assertEqual(matching(identity), [])


if __name__ == "__main__":
    unittest.main()
