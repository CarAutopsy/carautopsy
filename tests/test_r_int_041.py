"""R-INT-041: true Skoda duplicate folds and the Tesla Long Range peak-power error."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import consolidate_vehicle_inventory as cvi  # noqa: E402

ENYAQ85_SUV = "skoda.enyaq.85-suv.bev"
ENYAQ_RS_SUV = "skoda.enyaq.bev-250-kw-340-ps-2-elektromotoren-rs.bev"
COUPE_RS = "skoda.enyaq-coupe.bev-250-kw-340-ps-2-elektromotoren-rs.bev"

TESLA_PERFORMANCE = (
    "tesla.model-3.pre-highland.performance.awd.bev",
    "tesla.model-3.highland.performance.bev",
    "tesla.model-y.pre-juniper.performance.awd.bev",
    "tesla.model-y.juniper.performance.awd.bev",
)


def load():
    return json.loads((ROOT / "data/inventory/consolidated_vehicle_inventory.json").read_text(encoding="utf-8"))


class RInt041Folds(unittest.TestCase):
    def setUp(self):
        self.inv = load()
        self.by_id = {c["config_id"]: c for c in self.inv["configurations"]}

    def test_summary(self):
        self.assertEqual(self.inv["summary"]["r_int_041"],
                         {"present": True, "groups": 1, "folded": 1, "refused": 9,
                          "tesla_cleared": 2, "tesla_kept": 0})

    def test_every_survivor_has_merged_from(self):
        for keep_id, merged in cvi.R_INT_041_FOLDS:
            self.assertIn(keep_id, self.by_id, keep_id)
            self.assertNotIn(keep_id, self.by_id[keep_id].get("merged_from") or [])
            for old in merged:
                self.assertNotIn(old, self.by_id, old)
                self.assertIn(old, self.by_id[keep_id]["merged_from"], old)

    def test_no_suv_coupe_mix(self):
        for keep_id, merged in cvi.R_INT_041_FOLDS:
            bodies = {cvi._r_int_041_body(self.by_id[keep_id])}
            bodies |= {cvi._r_int_041_body({"config_id": old}) for old in merged}
            self.assertEqual(len(bodies), 1, "%s: %s" % (keep_id, bodies))
            self.assertEqual(len({cvi._r_int_041_body({"config_id": m})
                                  for m in self.by_id[keep_id]["merged_from"]}), 1, keep_id)
            self.assertEqual(cvi._r_int_041_body(self.by_id[keep_id]), bodies.pop())

    def test_no_selection_folded_into_non_selection(self):
        for keep_id, merged in cvi.R_INT_041_FOLDS:
            keep = self.by_id[keep_id]
            for old in merged:
                self.assertFalse(cvi._r_int_041_selection({"config_id": old}) and
                                 not cvi._r_int_041_selection(keep),
                                 "%s folded into %s" % (old, keep_id))

    def test_survivor_values_survived(self):
        self.assertEqual(self.by_id[ENYAQ85_SUV]["specs"]["electric_peak_power_kw"], 210.0)
        self.assertEqual(self.by_id[ENYAQ85_SUV]["specs"]["battery_usable_kwh"], 77.0)
        self.assertEqual(self.by_id[ENYAQ85_SUV]["drivetrain"], "RWD")
        # the refused pairs stay their own configurations: Selection trims, the price
        # conflicts, the Coupe rows and the R-INT-034 current-generation rows
        for cid in ("skoda.enyaq.85-selection-suv.bev", "skoda.enyaq.coup-85.bev",
                    "skoda.enyaq.coup-85-selection.bev",
                    "skoda.elroq.85.bev", "skoda.elroq.elroq-i-model-period-01-2025-04-2026.85-210-kw.bev",
                    "skoda.enyaq-coupe.bev-210-kw-286-ps-1-elektromotor-85.bev",
                    "skoda.enyaq.85x-selection-suv.bev",
                    "skoda.enyaq.gen2-facelift-2025.85.rwd.suv.my2026.bev",
                    ENYAQ_RS_SUV, COUPE_RS,
                    "skoda.enyaq.gen2-facelift-2025.rs.awd.suv.my2026.bev",
                    "skoda.enyaq-coupe.gen2-facelift-2025.rs.awd.suv.my2026.bev"):
            self.assertIn(cid, self.by_id, cid)
        # the R-INT-034 current-generation rows keep their own lineage: R-INT-041 folded
        # nothing into them
        for cid in ("skoda.enyaq.gen2-facelift-2025.85.rwd.suv.my2026.bev", ENYAQ_RS_SUV, COUPE_RS):
            for old in cvi.R_INT_041_FOLDS[0][1]:
                self.assertNotIn(old, self.by_id[cid].get("merged_from") or [], cid)


class RInt041Rules(unittest.TestCase):
    def test_refuses_price_gap(self):
        keep = {"config_id": "a.1.bev", "market_observations": [
            {"market": "AT", "price_value": 40000.0, "price_basis": "ab"}]}
        fold = {"config_id": "a.2.bev", "market_observations": [
            {"market": "AT", "price_value": 50000.0, "price_basis": "list"}]}
        self.assertIn("AT price", cvi._r_int_041_refusal(keep, fold))

    def test_refuses_selection_and_body(self):
        keep = {"config_id": "skoda.enyaq.85-suv.bev"}
        self.assertIn("Selection", cvi._r_int_041_refusal(keep, {"config_id": "skoda.enyaq.85-selection-suv.bev"}))
        self.assertIn("body", cvi._r_int_041_refusal(keep, {"config_id": "skoda.enyaq.coup-85.bev"}))

    def test_accepts_a_safe_pair(self):
        keep = {"config_id": "a.1.bev", "specs": {"battery_usable_kwh": 77.0,
                                                  "electric_peak_power_kw": 210.0},
                "drivetrain": "RWD",
                "market_observations": [{"market": "AT", "price_value": 44780.0, "price_basis": "ab"}]}
        fold = {"config_id": "a.2.bev", "specs": {"battery_usable_kwh": 77.0,
                                                  "electric_peak_power_kw": 210.0},
                "drivetrain": "RWD",
                "market_observations": [{"market": "AT", "price_value": 45000.0, "price_basis": "list"}]}
        self.assertIsNone(cvi._r_int_041_refusal(keep, fold))

    def test_refuses_other_hardware(self):
        keep = {"config_id": "a.1.bev", "specs": {"battery_usable_kwh": 77.0}, "drivetrain": "AWD"}
        fold = {"config_id": "a.2.bev", "specs": {"battery_usable_kwh": 58.0}, "drivetrain": "AWD"}
        self.assertIn("hardware", cvi._r_int_041_refusal(keep, fold))


class RInt041Tesla(unittest.TestCase):
    def setUp(self):
        self.inv = load()
        self.by_id = {c["config_id"]: c for c in self.inv["configurations"]}

    def test_performance_rows_unchanged(self):
        for cid in TESLA_PERFORMANCE:
            self.assertEqual(self.by_id[cid]["specs"]["electric_peak_power_kw"], 338.0, cid)
            self.assertNotIn("electric_peak_power_kw", self.by_id[cid].get("needs_research_fields") or [])

    def test_long_range_rows_cleared(self):
        for cid in cvi.R_INT_041_TESLA_LR:
            c = self.by_id[cid]
            self.assertIsNone(c["specs"]["electric_peak_power_kw"], cid)
            self.assertIn("electric_peak_power_kw", c["needs_research_fields"], cid)
            self.assertTrue(any(f.startswith("R-INT-041: peak power 338 kW cleared")
                                for f in c.get("evidence_flags") or []), cid)

    def test_highland_and_juniper_long_range_untouched(self):
        for cid in ("tesla.model-3.highland.long-range-awd.bev",
                    "tesla.model-y.juniper.long-range-awd.bev",
                    "tesla.model-y.pre-juniper.long-range-awd.bev"):
            self.assertIsNotNone(self.by_id[cid]["specs"]["electric_peak_power_kw"], cid)


if __name__ == "__main__":
    unittest.main()
