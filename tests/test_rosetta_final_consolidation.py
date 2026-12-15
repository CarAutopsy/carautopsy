"""ROSETTA final consolidation: identity preserved, names clean, pricing policy enforced."""
import csv
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import rosetta_master_load as loader  # noqa: E402

IBIZA_CA = "ca.884aba792930"


def rows():
    with (ROOT / "data/master/rosetta_cars.csv").open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def registry():
    out = {}
    for line in (ROOT / "data/master/ca_id_registry.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            rec = json.loads(line)
            out.setdefault(rec.get("current_config_id"), rec)
    return out


def inventory():
    return loader.read_inventory(loader.INVENTORY)[0]


class Identity(unittest.TestCase):
    def test_every_active_id_is_unique_and_registered(self):
        data = rows()
        ids = [r["ca_id"] for r in data]
        # The base remains pinned. The three new trims must publish together.
        additions = {c["config_id"] for c in inventory()["configurations"]
                     if c.get("make") == "MG" and c.get("model") == "MG4 EV"}
        self.assertEqual(len(additions), 3)
        registered = additions.intersection(registry())
        self.assertIn(len(registered), (0, 3))
        self.assertEqual(len(data), 475 + len(registered))
        self.assertEqual({r["config_id"] for r in data} & additions, registered)
        self.assertEqual(len(set(ids)), len(ids))
        reg = registry()
        for r in data:
            self.assertEqual(reg[r["config_id"]]["ca_id"], r["ca_id"])

    def test_seat_ibiza_reclassified_without_losing_identity(self):
        cfg = next(c for c in inventory()["configurations"] if c.get("ca_id") == IBIZA_CA or
                   c["config_id"].startswith("seat.ibiza-entry-at-promo"))
        self.assertEqual(cfg["powertrain"], "ICE Petrol")
        self.assertEqual(cfg["model"], "Ibiza")
        self.assertTrue(any(rec["ca_id"] == IBIZA_CA for rec in registry().values()))
        self.assertNotIn(IBIZA_CA, {r["ca_id"] for r in rows()})

    def test_source_names_preserved(self):
        bev = [c for c in inventory()["configurations"] if c.get("powertrain") == "BEV"]
        self.assertTrue(all(c.get("source_names") for c in bev))


class Names(unittest.TestCase):
    def test_display_names_are_clean(self):
        for r in rows():
            for col in ("model", "variant", "trim"):
                v = r[col]
                self.assertNotIn(";", v, r["config_id"])
                self.assertNotIn("|", v, r["config_id"])
                self.assertEqual(v.count("("), v.count(")"), r["config_id"])


class Pricing(unittest.TestCase):
    def test_bdp_is_never_a_list_price(self):
        self.assertFalse(loader.is_list_price("bdp"))
        for r in rows():
            for m in ("at", "de", "it"):
                self.assertNotEqual(r[f"{m}_price_basis"], "bdp")

    def test_used_rows_carry_no_current_price(self):
        used = [r for r in rows() if r["section"] == "used"]
        self.assertEqual(len(used), 59)
        for r in used:
            for m in ("at", "de", "it"):
                self.assertEqual(r[f"{m}_price_eur"], "", r["config_id"])

    def test_pre_2025_only_vehicles_are_not_new(self):
        inv = {c["config_id"]: c for c in inventory()["configurations"]}
        for r in rows():
            if r["section"] == "new":
                self.assertFalse(loader.is_pre_2025_only(inv[r["config_id"]]), r["config_id"])

    def test_no_invented_italian_prices(self):
        self.assertTrue(all(r["it_price_eur"] == "" for r in rows()))


class Rebuild(unittest.TestCase):
    def test_csv_rebuild_is_deterministic(self):
        a = loader.csv_text(loader.build_rows(inventory(), "ab" * 32))
        b = loader.csv_text(loader.build_rows(inventory(), "ab" * 32))
        self.assertEqual(a, b)

    def test_registry_verifies(self):
        subprocess.run([sys.executable, str(ROOT / "scripts/fingerprint_registry.py"), "verify"],
                       cwd=ROOT, check=True, capture_output=True)


if __name__ == "__main__":
    unittest.main()
