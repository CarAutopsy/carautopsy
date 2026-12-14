"""R-INT-042: vetted research fills (20 drivetrains, 7 AT list prices), gap only."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import consolidate_vehicle_inventory as cvi  # noqa: E402

FILLS = json.loads((ROOT / "data/inventory/r_int_042_research_fills.json").read_text(encoding="utf-8"))


def load():
    return json.loads((ROOT / "data/inventory/consolidated_vehicle_inventory.json").read_text(encoding="utf-8"))


def _inv(configs):
    return {"configurations": configs, "summary": {}}


class RInt042Artifact(unittest.TestCase):
    def setUp(self):
        self.inv = load()
        self.by_id = {c["config_id"]: c for c in self.inv["configurations"]}
        for c in self.inv["configurations"]:
            for old in c.get("merged_from") or []:
                self.by_id.setdefault(old, c)

    def test_summary(self):
        s = self.inv["summary"]["r_int_042"]
        self.assertTrue(s["present"])
        self.assertEqual(s["drivetrain"], 20)
        self.assertEqual(s["at_price"], 7)
        self.assertNotIn("unknown_config", s)
        self.assertNotIn("skipped_old_generation", s)

    def test_drivetrain_fills_labelled(self):
        for r in FILLS:
            if r["field"] != "drivetrain":
                continue
            c = self.by_id[r["config_id"]]
            self.assertEqual(c["drivetrain"], r["value"], r["config_id"])
            self.assertEqual(c["drivetrain_provenance"], "research:R-INT-042:" + r["source_url"])
            self.assertEqual(c["drivetrain_confidence"], r["source_type"])
            self.assertIn(c["drivetrain_confidence"], ("official", "database"))
            self.assertTrue(c["drivetrain_needs_research"])
            self.assertIn("drivetrain", c["needs_research_fields"])

    def test_price_fills(self):
        n = 0
        for r in FILLS:
            if r["field"] != "at_list_price_eur":
                continue
            n += 1
            c = self.by_id[r["config_id"]]
            obs = [m for m in c["market_observations"] if m.get("source_id") == "R-INT-042"]
            self.assertEqual(len(obs), 1, r["config_id"])
            m = obs[0]
            self.assertEqual(m["price_value"], float(r["value"]))
            self.assertEqual(m["price_basis"], "ab")
            self.assertEqual(m["confidence"], "research")
            self.assertEqual(m["price_date"], r["source_date"][:10])
            self.assertEqual(m["market"], "AT")
            self.assertIn("price", c["needs_research_fields"])
        self.assertEqual(n, 7)

    def test_no_historical_config_touched(self):
        for r in FILLS:
            c = self.by_id[r["config_id"]]
            self.assertNotIn(c.get("market_status"), ("historical", "not_sold_new", "used_market_only"))


class RInt042Rules(unittest.TestCase):
    def test_gap_only_never_overwrites(self):
        inv = _inv([
            {"config_id": "leapmotor.b10.life-56-2-kwh.bev", "drivetrain": "AWD",
             "market_observations": [{"market": "AT", "price_value": 10000.0, "price_basis": "ab"}]},
        ])
        stats = cvi.r_int_042_integrate(inv)
        c = inv["configurations"][0]
        self.assertEqual(c["drivetrain"], "AWD")
        self.assertEqual(len(c["market_observations"]), 1)
        self.assertEqual(stats["drivetrain_present"], 1)
        self.assertEqual(stats["price_present"], 1)
        self.assertNotIn("drivetrain", stats)
        self.assertNotIn("at_price", stats)

    def test_historical_skipped(self):
        inv = _inv([{"config_id": "smart.1.pro.bev", "market_status": "not_sold_new"},
                    {"config_id": "smart.1.pure.bev", "market_status": "historical"},
                    {"config_id": "lotus.emeya-600-emeya-900-my2025-2026.emeya-600-awd.bev",
                     "market_status": "used_market_only"}])
        stats = cvi.r_int_042_integrate(inv)
        for c in inv["configurations"]:
            self.assertNotIn("drivetrain", c)
            self.assertNotIn("market_observations", c)
        self.assertEqual(stats["skipped_old_generation"], 3)

    def test_merged_from_resolved_and_superseded_not_live(self):
        inv = _inv([
            {"config_id": "a.keep.bev",
             "merged_from": ["leapmotor.c10.life-pro-69-9-kwh.bev",
                             "lotus.emeya-600-emeya-900-my2025-2026.emeya-600-awd.bev"],
             "market_observations": [{"market": "AT", "price_value": 9000.0,
                                      "price_basis": "superseded:old"}]},
        ])
        stats = cvi.r_int_042_integrate(inv)
        c = inv["configurations"][0]
        self.assertEqual(c["drivetrain"], "RWD")
        self.assertEqual(stats["drivetrain"], 1)
        self.assertEqual(stats["at_price"], 1)
        self.assertEqual(c["market_observations"][-1]["source_id"], "R-INT-042")
        self.assertEqual(c["market_observations"][-1]["price_value"], 108890.0)


if __name__ == "__main__":
    unittest.main()
