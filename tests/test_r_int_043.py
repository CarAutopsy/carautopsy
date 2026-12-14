"""R-INT-043: 14 vetted AT list prices, gap only, through the R-INT-042 integration."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import consolidate_vehicle_inventory as cvi  # noqa: E402

FILLS = json.loads((ROOT / "data/inventory/r_int_043_research_fills.json").read_text(encoding="utf-8"))
TAG = "R-INT-043"


def load():
    return json.loads((ROOT / "data/inventory/consolidated_vehicle_inventory.json").read_text(encoding="utf-8"))


def _inv(configs):
    return {"configurations": configs, "summary": {}}


def _run(inv):
    return cvi.r_int_042_integrate(inv, "r_int_043_research_fills.json", TAG)


class RInt043Artifact(unittest.TestCase):
    def setUp(self):
        self.inv = load()
        self.by_id = {c["config_id"]: c for c in self.inv["configurations"]}
        for c in self.inv["configurations"]:
            for old in c.get("merged_from") or []:
                self.by_id.setdefault(old, c)

    def test_summary(self):
        s = self.inv["summary"]["r_int_043"]
        self.assertTrue(s["present"])
        self.assertEqual(s["at_price"], 14)
        self.assertNotIn("unknown_config", s)
        self.assertNotIn("skipped_old_generation", s)
        self.assertNotIn("drivetrain", s)

    def test_price_only_digest(self):
        self.assertEqual({r["field"] for r in FILLS}, {"at_list_price_eur"})

    def test_price_fills(self):
        n = 0
        for r in FILLS:
            n += 1
            c = self.by_id[r["config_id"]]
            obs = [m for m in c["market_observations"] if m.get("source_id") == TAG]
            self.assertEqual(len(obs), 1, r["config_id"])
            m = obs[0]
            self.assertEqual(m["price_value"], float(r["value"]))
            self.assertEqual(m["price_basis"], "ab")
            self.assertEqual(m["confidence"], "research")
            self.assertEqual(m["price_date"], r["source_date"][:10])
            self.assertEqual(m["market"], "AT")
            self.assertEqual(m["currency"], "EUR")
            self.assertEqual(m["source_url"], r["source_url"])
            self.assertIn("price", c["needs_research_fields"])
        self.assertEqual(n, 14)

    def test_no_existing_live_at_price_overwritten(self):
        from shadow_pack import list_price_basis as _lpb
        for r in FILLS:
            c = self.by_id[r["config_id"]]
            live = [m for m in c["market_observations"]
                    if m.get("market") == "AT" and m.get("price_value")
                    and not str(m.get("price_basis") or "").startswith("superseded")
                    and _lpb(m.get("price_basis")) is not None]
            # the research fill is the only live AT list price: every target config was a gap
            # (a non-list-price basis such as observed_gross does not count as live)
            self.assertEqual(len(live), 1, r["config_id"])
            self.assertEqual(live[0]["source_id"], TAG)

    def test_no_historical_config_touched(self):
        for r in FILLS:
            c = self.by_id[r["config_id"]]
            self.assertNotIn(c.get("market_status"), ("historical", "not_sold_new", "used_market_only"))


class RInt043Rules(unittest.TestCase):
    def test_gap_only_never_overwrites(self):
        inv = _inv([
            {"config_id": "smart.1.premium.bev",
             "market_observations": [{"market": "AT", "price_value": 44000.0, "price_basis": "ab"}]},
        ])
        stats = _run(inv)
        c = inv["configurations"][0]
        self.assertEqual(len(c["market_observations"]), 1)
        self.assertEqual(c["market_observations"][0]["price_value"], 44000.0)
        self.assertEqual(stats["price_present"], 1)
        self.assertNotIn("at_price", stats)

    def test_historical_skipped(self):
        inv = _inv([{"config_id": "opel.corsa.electric-long-range.bev", "market_status": "historical"},
                    {"config_id": "alpine.a290-gt-gt-performance-gts.standard.fwd.bev",
                     "market_status": "not_sold_new"},
                    {"config_id": "skoda.elroq.50.bev", "market_status": "used_market_only"}])
        stats = _run(inv)
        for c in inv["configurations"]:
            self.assertNotIn("market_observations", c)
        self.assertEqual(stats["skipped_old_generation"], 3)

    def test_merged_from_resolved_and_superseded_not_live(self):
        inv = _inv([
            {"config_id": "a.keep.bev",
             "merged_from": ["xpeng.l03-d03v.long-range.rwd.bev"],
             "market_observations": [{"market": "AT", "price_value": 9000.0,
                                      "price_basis": "superseded:old"}]},
        ])
        stats = _run(inv)
        c = inv["configurations"][0]
        self.assertEqual(stats["at_price"], 1)
        self.assertEqual(c["market_observations"][-1]["source_id"], TAG)
        self.assertEqual(c["market_observations"][-1]["price_value"], 39600.0)

    def test_unknown_config_counted(self):
        stats = _run(_inv([]))
        self.assertEqual(stats["unknown_config"], len(FILLS))


if __name__ == "__main__":
    unittest.main()
