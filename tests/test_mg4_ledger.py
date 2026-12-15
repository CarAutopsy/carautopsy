"""Check the MG4 additions through the real ROSETTA loader before issuance."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import rosetta_master_load as loader  # noqa: E402


class MG4LedgerTest(unittest.TestCase):
    def test_supplement_cannot_retire_the_base(self):
        with self.assertRaisesRegex(loader.index_db.MasterError, "supplement"):
            loader.read_inventory(loader.INVENTORY.with_name("rosetta_additions.json"))

    def test_separate_models_and_prices(self):
        base = json.loads(loader.INVENTORY.read_bytes())["configurations"]
        inventory, snapshot = loader.read_inventory(loader.INVENTORY)
        self.assertEqual(inventory["configurations"][:len(base)], base)
        rows = loader.build_rows(inventory, snapshot)
        urban = [r for r in rows if r["model"] == "MG4 EV Urban"]
        self.assertEqual([r["ca_id"] for r in urban], ["ca.ddeef87408aa"])
        mg = [r for r in rows if r["make"] == "MG" and r["model"] == "MG4 EV"]
        self.assertEqual(len(mg), 3)
        self.assertEqual(len({r["config_id"] for r in mg}), 3)
        self.assertEqual({
            r["trim"]: (r["drivetrain"], int(r["at_price_eur"]), int(r["promo_at_price_eur"]),
                        float(r["wltp_kwh_100km"])) for r in mg
        }, {
            "Luxury": ("RWD", 38890, 34240, 17.6),
            "Trophy Extended Range": ("RWD", 42390, 37740, 16.1),
            "XPOWER": ("AWD", 44390, 39740, 19.0),
        })
        for row in mg:
            self.assertFalse(row["continuous_power_kw"])
            self.assertFalse(row["blocked_reason"])
            self.assertEqual(row["at_price_date"], "2026-02")
