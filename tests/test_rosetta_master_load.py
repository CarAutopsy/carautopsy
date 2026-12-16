"""ROSETTA master load: selection, labels, determinism and the v2.1 master load.

The tests never write to data/inventory/ and never touch the committed CSV path:
every database is created under a temporary directory.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import shutil
import sqlite3
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import index_db  # noqa: E402
import rosetta_master_load as loader  # noqa: E402


class Case(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = loader.INVENTORY.read_bytes()
        cls.inventory = json.loads(cls.raw.decode("utf-8"))
        cls.snapshot = hashlib.sha256(cls.raw).hexdigest()
        cls.rows = loader.build_rows(cls.inventory, cls.snapshot)

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def db_path(self, name: str = "master.sqlite3") -> Path:
        path = self.tmp / name
        index_db.provision_issuer_authority(path, scope="isolated_test")
        return path


class Selection(Case):
    def test_row_count_equals_selected_configs(self):
        expected = [item for item in self.inventory["configurations"]
                    if str(item.get("powertrain") or "").strip().upper() == "BEV"]
        self.assertEqual(len(self.rows), len(expected))
        self.assertEqual(len({row["config_id"] for row in self.rows}), len(expected))
        self.assertEqual(len({row["ca_id"] for row in self.rows}), len(self.rows))

    def test_only_electric_cars_each_with_its_section(self):
        records = {item["config_id"]: item for item in self.inventory["configurations"]}
        for row in self.rows:
            record = records[row["config_id"]]
            self.assertEqual(record["powertrain"].strip().upper(), "BEV")
            want = "used" if record.get("market_status") in loader.USED_MARKET_STATUS else "new"
            self.assertEqual(row["section"], want, row["config_id"])
        self.assertGreater(sum(1 for row in self.rows if row["section"] == "used"), 0)
        self.assertGreater(sum(1 for row in self.rows if row["section"] == "new"), 0)

    def test_no_used_row_has_a_current_at_list_price(self):
        """A used car's AT price is a historical price: it keeps its stated date and is never
        loaded as an offer, so it can never pass for a current list price."""
        for row in self.rows:
            if row["section"] != "used" or not row["at_price_eur"]:
                continue
            self.assertTrue(row["at_price_date"], f"{row['config_id']}: used AT price without a stated date")
        path = self.db_path("used-prices.sqlite3")
        loader.load_master(self.rows, path)
        conn = index_db.connect(path, readonly=True)
        try:
            used_ids = {row["ca_id"] for row in self.rows if row["section"] == "used"}
            loaded = {ca_id for ca_id, in conn.execute("SELECT ca_id FROM market_offer")}
            self.assertFalse(used_ids & loaded)
        finally:
            conn.close()

    def test_stable_ids_from_registry(self):
        self.assertFalse(hasattr(loader, "ca_id_for"))
        expected = {
            entry["current_config_id"]: entry["ca_id"]
            for entry in index_db._parse_registry_jsonl_rows(loader.DEFAULT_REGISTRY)
            if entry.get("current_config_id")
        }
        for row in self.rows:
            self.assertEqual(row["ca_id"], expected[row["config_id"]])
            self.assertTrue(row["ca_id"].startswith("ca."))
            self.assertEqual(row["ca_id"], row["ca_id"].lower())

    def test_csv_row_count_and_header(self):
        text = loader.csv_text(self.rows)
        parsed = list(csv.DictReader(io.StringIO(text)))
        self.assertEqual(list(parsed[0].keys()), loader.HEADER)
        self.assertEqual(len(parsed), len(self.rows))
        self.assertEqual(text.count("\n"), len(self.rows) + 1)


class Labels(Case):
    def test_every_non_empty_value_has_a_label(self):
        for row in self.rows:
            for column in loader.HEADER:
                if not column.endswith("_label"):
                    continue
                value_column = column[:-len("_label")]
                if row.get(value_column):
                    self.assertTrue(row.get(column), f"{row['config_id']}: {value_column} has no label")
                    self.assertNotEqual(row.get(column), "", f"{row['config_id']}: empty label")

    def test_labels_come_from_the_inventory(self):
        allowed = set()
        for record in self.inventory["configurations"]:
            allowed.add(str(record.get("confidence") or loader.UNLABELLED))
            allowed.add(str(record.get("model_year_confidence") or loader.UNLABELLED))
            allowed.update(str(value) for value in (record.get("spec_confidence") or {}).values())
            for observation in record.get("market_observations") or []:
                allowed.add(str(observation.get("confidence") or loader.UNLABELLED))
                # R-INT-045: a bdp price is labelled with its basis and source market ("bdp DE").
                if str(observation.get("price_basis") or "") == "bdp":
                    allowed.add(("bdp " + str(observation.get("source_market") or "")).strip())
        # Metadata recovered from sibling configurations carries the sibling's source label.
        allowed.update({"official", "secondary-official", "database"})
        for row in self.rows:
            for column in loader.HEADER:
                if column.endswith("_label") and row.get(column):
                    self.assertIn(row[column], allowed, f"{row['config_id']}: {column}")


class Determinism(Case):
    def test_build_rows_is_deterministic(self):
        again = loader.build_rows(self.inventory, self.snapshot)
        self.assertEqual(again, self.rows)

    def test_csv_is_byte_identical(self):
        first = loader.csv_text(loader.build_rows(self.inventory, self.snapshot))
        second = loader.csv_text(loader.build_rows(self.inventory, self.snapshot))
        self.assertEqual(first.encode("utf-8"), second.encode("utf-8"))

    def test_master_ids_are_stable_across_loads(self):
        ids = []
        for index in (1, 2):
            path = self.db_path(f"master{index}.sqlite3")
            stats = loader.load_master(self.rows, path)
            self.assertGreater(stats["loaded"], 0)
            conn = index_db.connect(path, readonly=True)
            try:
                ids.append([item[0] for item in conn.execute(
                    "SELECT ca_id FROM vehicle_config ORDER BY ca_id")])
            finally:
                conn.close()
        self.assertEqual(ids[0], ids[1])


class Master(Case):
    def test_every_schema_valid_row_is_loaded_once(self):
        path = self.db_path("master.sqlite3")
        stats = loader.load_master(self.rows, path)
        self.assertEqual(stats["rows"], len(self.rows))
        self.assertEqual(stats["loaded"] + stats["blocked"] + stats["already_loaded"], len(self.rows))
        self.assertEqual(stats["blocked"], sum(1 for row in self.rows if row["blocked_reason"]))
        conn = index_db.connect(path, readonly=True)
        try:
            count = conn.execute("SELECT COUNT(*) FROM vehicle_config").fetchone()[0]
            self.assertEqual(count, stats["loaded"])
            self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])
            missing = conn.execute(
                "SELECT COUNT(*) FROM vehicle_config WHERE drivetrain NOT IN ('RWD','FWD','AWD')"
                " OR powertrain <> 'bev'").fetchone()[0]
            self.assertEqual(missing, 0)
            with_offers = conn.execute("SELECT COUNT(DISTINCT ca_id) FROM market_offer").fetchone()[0]
            self.assertGreater(with_offers, 0)
            with_assertions = conn.execute(
                "SELECT COUNT(DISTINCT ca_id) FROM source_assertions").fetchone()[0]
            self.assertGreater(with_assertions, 0)
        finally:
            conn.close()

    def test_second_load_changes_nothing(self):
        path = self.db_path("master.sqlite3")
        loader.load_master(self.rows, path)
        conn = index_db.connect(path, readonly=True)
        try:
            before = conn.execute("SELECT COUNT(*) FROM vehicle_config").fetchone()[0]
        finally:
            conn.close()
        stats = loader.load_master(self.rows, path)
        self.assertEqual(stats["loaded"], 0)
        conn = index_db.connect(path, readonly=True)
        try:
            after = conn.execute("SELECT COUNT(*) FROM vehicle_config").fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(before, after)

    def test_refuses_the_research_ledger_as_a_master(self):
        with self.assertRaises(index_db.MasterError):
            index_db.connect(loader.INVENTORY.parent / "carautopsy.db")


class NoInventedValues(Case):
    """Absent ledger values get the schema's unknown marker and no source_assertion."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.loaded = {row["ca_id"]: row for row in cls.rows if not row["blocked_reason"]}

    def load(self, name="master.sqlite3"):
        path = self.db_path(name)
        loader.load_master(self.rows, path)
        return index_db.connect(path, readonly=True), path

    def test_identity_assertions_carry_their_own_label(self):
        conn, _ = self.load("labels.sqlite3")
        try:
            seen = 0
            for ca_id, field, limitation in conn.execute(
                    "SELECT ca_id, field_name, limitation FROM source_assertions"
                    " WHERE field_name LIKE 'identity.%'"):
                row = self.loaded[ca_id]
                expected = {
                    "make": row["make_label"],
                    "model": row["model_label"],
                    "generation": row["generation_label"],
                    "variant_slug": row["variant_label"],
                    "trim": row["trim_label"],
                    "powertrain": "",  # the ledger states no label for powertrain
                    "drivetrain": row["drivetrain_label"],
                }[field.split(".", 1)[1]]
                self.assertIn(f"inventory label {expected or loader.UNLABELLED};", limitation,
                              f"{ca_id} {field}")
                seen += 1
            self.assertGreater(seen, 0)
        finally:
            conn.close()

    def test_absent_identity_values_are_not_asserted(self):
        conn, _ = self.load("absent.sqlite3")
        try:
            for ca_id, field in conn.execute(
                    "SELECT ca_id, field_name FROM source_assertions"
                    " WHERE field_name LIKE 'identity.%'"):
                name = field.split(".", 1)[1]
                if name == "powertrain":
                    continue  # always stated: the selection requires BEV
                row = self.loaded[ca_id]
                stated = {"make": row["make"], "model": row["model"],
                          "generation": row["generation"], "variant_slug": row["variant"],
                          "trim": row["trim"], "drivetrain": row["drivetrain"]}[name]
                self.assertTrue(stated, f"{ca_id} {field}: asserted although the ledger states no value")
        finally:
            conn.close()

    def test_absent_fields_are_marked_unknown_not_borrowed(self):
        conn, _ = self.load("unknown.sqlite3")
        try:
            for ca_id, generation, trim_label, variant_slug, vehicle_class in conn.execute(
                    "SELECT ca_id, generation, trim_label, variant_slug, vehicle_class"
                    " FROM vehicle_config"):
                row = self.loaded[ca_id]
                self.assertEqual(generation, row["generation"] or "unknown")
                self.assertEqual(trim_label, row["trim"] or "unknown")
                self.assertNotEqual(trim_label, row["config_id"])
                self.assertEqual(variant_slug, loader._variant_slug_for(row))
                self.assertNotEqual(variant_slug, "base")
                self.assertEqual(vehicle_class, "unknown")  # never stated by the ledger
        finally:
            conn.close()


class StatedPrecisionOnly(Case):
    """A price date keeps its stated precision; as_of is never substituted."""

    INVENTORY = {
        "generated_at": "2026-12-01T00:00:00Z",
        "configurations": [{
            "config_id": "at.bev.test-car.1.rwd",
            "make": "Test", "model": "Car", "powertrain": "BEV", "drivetrain": "RWD",
            "confidence": "verified",
            "market_observations": [{
                "market": "AT", "currency": "EUR", "price_basis": "uvp", "price_value": 30000,
                "price_date": None, "source_id": "src-1", "confidence": "verified",
            }],
        }],
    }

    def load(self, price_date, name):
        inventory = json.loads(json.dumps(self.INVENTORY))
        inventory["configurations"][0]["market_observations"][0]["price_date"] = price_date
        rows = loader.build_rows(inventory, "ab" * 32)
        path = self.db_path(name)
        stats = loader.load_master(rows, path)
        conn = index_db.connect(path, readonly=True)
        offers = [tuple(item) for item in
                  conn.execute("SELECT valid_from, valid_from_basis FROM market_offer")]
        conn.close()
        return rows[0], stats, offers

    def test_month_precision_date_is_not_turned_into_a_day(self):
        row, stats, offers = self.load("2026-03", "month.sqlite3")
        self.assertEqual(row["at_price_date"], "2026-03")
        self.assertIsNone(row["at_price"]["valid_from"])
        self.assertEqual(offers, [])  # the schema stores no day, so no offer is invented
        self.assertEqual(stats["offers_without_stated_day"], 1)

    def test_missing_date_never_falls_back_to_as_of(self):
        for index, price_date in enumerate((None, "", "2026", "spring 2026")):
            row, stats, offers = self.load(price_date, f"missing{index}.sqlite3")
            self.assertEqual(offers, [])
            self.assertEqual(stats["offers_without_stated_day"], 1)

    def test_stated_day_is_kept_verbatim(self):
        row, stats, offers = self.load("2026-03-15", "day.sqlite3")
        self.assertEqual(row["at_price_date"], "2026-03-15")
        self.assertEqual(offers, [("2026-03-15", "stated")])
        self.assertEqual(stats["offers_without_stated_day"], 0)


class UsedRowIsNeverAnOffer(Case):
    """A used-section price stays a dated reference: even a day-precise one is no offer."""

    INVENTORY = {
        "generated_at": "2026-12-01T00:00:00Z",
        "configurations": [{
            "config_id": "at.bev.test-car.1.rwd",
            "make": "Test", "model": "Car", "powertrain": "BEV", "drivetrain": "RWD",
            "confidence": "verified", "market_status": "historical",
            "market_observations": [{
                "market": "AT", "currency": "EUR", "price_basis": "uvp", "price_value": 30000,
                "price_date": "2019-03-01", "source_id": "src-1", "confidence": "verified",
            }],
        }],
    }

    def load(self, inventory, name):
        rows = loader.build_rows(inventory, "ab" * 32)
        path = self.db_path(name)
        stats = loader.load_master(rows, path)
        conn = index_db.connect(path, readonly=True)
        offers = [tuple(item) for item in
                  conn.execute("SELECT offer_kind, valid_from FROM market_offer")]
        conn.close()
        return rows[0], stats, offers

    def test_day_precise_used_price_loads_no_list_cash_offer(self):
        row, stats, offers = self.load(self.INVENTORY, "used.sqlite3")
        self.assertEqual(row["section"], "used")
        # Policy: a used row carries no current price; the dated price is a historical reference.
        self.assertIsNone(row["at_price"])
        self.assertEqual(row["historical_at_price_date"], "2019-03-01")  # the day is stated
        self.assertEqual(offers, [])
        # Not counted as a missing day either: the price is a reference, not an offer.
        self.assertEqual(stats["offers_without_stated_day"], 0)
        self.assertEqual(stats["loaded"], 1)

    def test_used_price_stays_visible_with_its_date(self):
        row, _, _ = self.load(self.INVENTORY, "used-csv.sqlite3")
        parsed = list(csv.DictReader(io.StringIO(loader.csv_text([row]))))[0]
        self.assertEqual(parsed["section"], "used")
        self.assertEqual((parsed["at_price_eur"], parsed["at_price_date"]), ("", ""))
        self.assertEqual((parsed["historical_at_price_eur"], parsed["historical_at_price_date"]),
                         ("30000", "2019-03-01"))

    def test_the_same_day_precise_price_on_a_new_row_is_an_offer(self):
        inventory = json.loads(json.dumps(self.INVENTORY))
        del inventory["configurations"][0]["market_status"]
        row, stats, offers = self.load(inventory, "new.sqlite3")
        self.assertEqual(row["section"], "new")
        self.assertEqual(offers, [("list_cash", "2019-03-01")])
        self.assertEqual(stats["offers_without_stated_day"], 0)


class ReloadCase(Case):
    """Shared harness: load the master once from the committed ledger, then reload mutations."""

    def setUp(self):
        super().setUp()
        self.path = self.db_path("master.sqlite3")
        loader.load_master(self.rows, self.path)

    def table_counts(self):
        conn = index_db.connect(self.path, readonly=True)
        try:
            tables = [item[0] for item in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")]
            return {table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                    for table in tables}
        finally:
            conn.close()

    def pick(self):
        """A new-section car with a stated drivetrain and one dated AT list price."""
        by_id = {record["config_id"]: record for record in self.inventory["configurations"]}
        for row in self.rows:
            price = row["at_price"]
            if not (row["section"] == "new" and row["drivetrain"] and price and price["valid_from"]):
                continue
            observations = [item for item in by_id[row["config_id"]].get("market_observations") or []
                            if item.get("market") == "AT" and not item.get("superseded_by")
                            and loader.is_list_price(item.get("price_basis"))]
            if len(observations) == 1:
                return row, observations[0]
        self.skipTest("no new-section car with one dated AT list price")

    def reload(self, mutate):
        """Write a changed copy of the inventory and its CSV, then reload the same master."""
        inventory = json.loads(json.dumps(self.inventory))
        mutate(inventory)
        source = self.tmp / "inventory.json"
        source.write_text(json.dumps(inventory), encoding="utf-8")
        raw = source.read_bytes()
        rows = loader.build_rows(json.loads(raw.decode("utf-8")), hashlib.sha256(raw).hexdigest())
        (self.tmp / "rosetta_cars.csv").write_text(loader.csv_text(rows), encoding="utf-8")
        return rows, loader.load_master(rows, self.path)

    def market_offers(self, ca_id, market="AT"):
        """Every offer row of one car and market, newest offer_id last."""
        conn = index_db.connect(self.path, readonly=True)
        try:
            return [tuple(item) for item in conn.execute(
                "SELECT offer_label, offer_kind, availability, list_price_gross_minor, valid_from"
                " FROM market_offer WHERE ca_id = ? AND market = ? ORDER BY offer_id",
                (ca_id, market))]
        finally:
            conn.close()

    def assert_inert_second_reload(self, mutate, stats_key="updated"):
        before, log = self.table_counts(), self.path.with_name(self.path.name + ".issuance")
        log_before = log.read_bytes()
        _, stats = self.reload(mutate)
        self.assertEqual(stats[stats_key], 0)
        self.assertEqual(self.table_counts(), before)
        self.assertEqual(log.read_bytes(), log_before)


class ReloadWritesOnlyWhatChanged(ReloadCase):
    """A reload keeps every ca_id, writes only what the ledger now states, and retires exits."""

    def test_a_changed_price_and_drivetrain_update_the_same_car_and_keep_history(self):
        row, observation = self.pick()
        later = (date.fromisoformat(observation["price_date"]) + timedelta(days=1)).isoformat()
        amount = float(row["at_price_eur"])
        new_amount = amount + 1000
        new_drive = "AWD" if row["drivetrain"] != "AWD" else "RWD"

        def mutate(inventory):
            record = next(item for item in inventory["configurations"]
                          if item["config_id"] == row["config_id"])
            record["drivetrain"] = new_drive
            for item in record["market_observations"]:
                if item.get("market") == "AT" and item.get("price_date") == observation["price_date"]:
                    item["price_value"], item["price_date"] = new_amount, later

        _, stats = self.reload(mutate)
        self.assertEqual(stats["loaded"], 0)  # no id reissued
        self.assertEqual(stats["retired"], 0)
        self.assertEqual(stats["updated"], 1)
        self.assertEqual(set(stats["updated_fields"]), {"drivetrain", "at_price_eur"})
        self.assertEqual(stats["unchanged"],
                         sum(1 for item in self.rows if not item["blocked_reason"]) - 1)
        conn = index_db.connect(self.path, readonly=True)
        try:
            drivetrain, = conn.execute("SELECT drivetrain FROM vehicle_config WHERE ca_id = ?",
                                       (row["ca_id"],)).fetchone()
            self.assertEqual(drivetrain, new_drive)  # the new value is visible
            history = [tuple(item) for item in conn.execute(
                "SELECT value_text, is_selected FROM source_assertions"
                " WHERE ca_id = ? AND field_name = 'identity.drivetrain' ORDER BY assertion_id",
                (row["ca_id"],))]
            self.assertEqual(history, [(row["drivetrain"], 0), (new_drive, 1)])
            offers = [tuple(item) for item in conn.execute(
                "SELECT list_price_gross_minor, valid_from FROM market_offer"
                " WHERE ca_id = ? AND market = 'AT' ORDER BY valid_from", (row["ca_id"],))]
            self.assertEqual(offers, [(round(amount * 100), observation["price_date"]),
                                      (round(new_amount * 100), later)])  # the old price stays
        finally:
            conn.close()

    def test_a_second_reload_of_the_change_writes_nothing(self):
        row, observation = self.pick()
        later = (date.fromisoformat(observation["price_date"]) + timedelta(days=1)).isoformat()
        new_amount = float(row["at_price_eur"]) + 1000
        new_drive = "AWD" if row["drivetrain"] != "AWD" else "RWD"

        def mutate(inventory):
            record = next(item for item in inventory["configurations"]
                          if item["config_id"] == row["config_id"])
            record["drivetrain"] = new_drive
            for item in record["market_observations"]:
                if item.get("market") == "AT" and item.get("price_date") == observation["price_date"]:
                    item["price_value"], item["price_date"] = new_amount, later

        self.reload(mutate)
        before = self.table_counts()
        log = self.path.with_name(self.path.name + ".issuance")
        log_before = log.read_bytes()
        _, stats = self.reload(mutate)
        self.assertEqual(stats["updated"], 0)
        self.assertEqual(stats["loaded"], 0)
        self.assertEqual(stats["retired"], 0)
        self.assertEqual(self.table_counts(), before)
        self.assertEqual(log.read_bytes(), log_before)

    def test_a_car_that_left_the_selection_is_retired_not_deleted(self):
        current = [row for row in self.rows if row["section"] == "new" and not row["blocked_reason"]]
        dropped, folded = current[0], current[1]

        def mutate(inventory):
            kept = []
            for record in inventory["configurations"]:
                if record["config_id"] == dropped["config_id"]:
                    continue  # folded into another row
                if record["config_id"] == folded["config_id"]:
                    record["powertrain"] = "PHEV"  # no longer a BEV
                kept.append(record)
            inventory["configurations"] = kept

        rows, stats = self.reload(mutate)
        self.assertEqual(stats["retired"], 2)
        self.assertEqual(stats["loaded"], 0)
        conn = index_db.connect(self.path, readonly=True)
        try:
            for ca_id in (dropped["ca_id"], folded["ca_id"]):
                lifecycle, retired_utc = conn.execute(
                    "SELECT lifecycle_status, retired_utc FROM vehicle_config WHERE ca_id = ?",
                    (ca_id,)).fetchone()
                self.assertEqual(lifecycle, "retired")
                self.assertTrue(retired_utc)
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM source_assertions"
                                              " WHERE ca_id = ?", (ca_id,)).fetchone()[0] > 0, True)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM vehicle_config").fetchone()[0],
                             sum(1 for row in self.rows if not row["blocked_reason"]))
        finally:
            conn.close()
        # A retired car is never reactivated, and the next reload writes nothing for it.
        _, again = self.reload(mutate)
        self.assertEqual(again["retired"], 0)

    def test_a_car_that_became_historical_keeps_its_price_as_history(self):
        row, _ = self.pick()

        def mutate(inventory):
            record = next(item for item in inventory["configurations"]
                          if item["config_id"] == row["config_id"])
            record["market_status"] = "historical"

        _, stats = self.reload(mutate)
        self.assertEqual(stats["retired"], 0)  # still selected, only in the used section
        self.assertEqual(stats["updated"], 1)
        self.assertIn("at_price_eur", stats["updated_fields"])
        conn = index_db.connect(self.path, readonly=True)
        try:
            kind, availability = conn.execute(
                "SELECT offer_kind, availability FROM market_offer WHERE ca_id = ? AND market = 'AT'",
                (row["ca_id"],)).fetchone()
            self.assertEqual((kind, availability), ("used_asking", "used_only"))
        finally:
            conn.close()


class ReloadRetiresAndSupersedesOffers(ReloadCase):
    """The master's offers always reflect the current ledger: a price the ledger no longer
    states leaves no active offer, and a same-day correction supersedes instead of
    overwriting, so the old value is never destroyed."""

    def test_a_removed_price_leaves_no_active_offer(self):
        row, _ = self.pick()

        def mutate(inventory):
            record = next(item for item in inventory["configurations"]
                          if item["config_id"] == row["config_id"])
            record["market_observations"] = [
                item for item in record.get("market_observations") or []
                if str(item.get("market") or "").upper() != "AT"]

        _, stats = self.reload(mutate)
        self.assertEqual(stats["updated"], 1)
        self.assertEqual(stats["updated_fields"], {"at_price_eur": 1})
        offers = self.market_offers(row["ca_id"])
        self.assertTrue(offers)
        for _label, kind, availability, amount, _day in offers:
            self.assertEqual((kind, availability), ("list_cash", "discontinued"))
            self.assertGreater(amount, 0)  # the value stays as evidence
        # The price is gone from the projection too, and a second reload writes nothing.
        self.assert_inert_second_reload(mutate)

    def test_a_price_that_lost_its_day_leaves_no_active_offer(self):
        row, observation = self.pick()

        def mutate(inventory):
            record = next(item for item in inventory["configurations"]
                          if item["config_id"] == row["config_id"])
            for item in record["market_observations"]:
                if item.get("market") == "AT" and item.get("price_date") == observation["price_date"]:
                    item["price_date"] = observation["price_date"][:7]  # month precision only

        _, stats = self.reload(mutate)
        self.assertEqual(stats["updated"], 1)
        self.assertEqual(stats["updated_fields"], {"at_price_eur": 1})
        self.assertEqual(stats["offers_without_stated_day"], 0)  # no new offer was invented
        offers = self.market_offers(row["ca_id"])
        self.assertTrue(offers)
        for _label, _kind, availability, amount, day in offers:
            self.assertEqual(availability, "discontinued")
            self.assertEqual(day, observation["price_date"])  # the closed row keeps its date
            self.assertEqual(amount, round(float(row["at_price_eur"]) * 100))
        self.assert_inert_second_reload(mutate)

    def test_a_same_day_correction_supersedes_and_keeps_the_old_value(self):
        row, observation = self.pick()
        old_amount = round(float(row["at_price_eur"]) * 100)
        new_amount = old_amount + 50000

        def mutate(inventory):
            record = next(item for item in inventory["configurations"]
                          if item["config_id"] == row["config_id"])
            for item in record["market_observations"]:
                if item.get("market") == "AT" and item.get("price_date") == observation["price_date"]:
                    item["price_value"] = new_amount / 100

        _, stats = self.reload(mutate)
        self.assertEqual(stats["updated"], 1)
        self.assertEqual(stats["updated_fields"], {"at_price_eur": 1})
        offers = self.market_offers(row["ca_id"])
        self.assertEqual(offers, [
            # the old offer: kept with its original value, closed, never overwritten
            ("list", "list_cash", "discontinued", old_amount, observation["price_date"]),
            # the correction: a new row on the same day under the schema's revision label
            ("list.rev2", "list_cash", "unknown", new_amount, observation["price_date"]),
        ])
        self.assert_inert_second_reload(mutate)

    def test_a_second_same_day_correction_adds_another_revision(self):
        row, observation = self.pick()
        old_amount = round(float(row["at_price_eur"]) * 100)

        def mutate(inventory, amount):
            record = next(item for item in inventory["configurations"]
                          if item["config_id"] == row["config_id"])
            for item in record["market_observations"]:
                if item.get("market") == "AT" and item.get("price_date") == observation["price_date"]:
                    item["price_value"] = amount / 100

        self.reload(lambda inventory: mutate(inventory, old_amount + 10000))
        self.reload(lambda inventory: mutate(inventory, old_amount + 20000))
        offers = self.market_offers(row["ca_id"])
        self.assertEqual([offer[0] for offer in offers], ["list", "list.rev2", "list.rev3"])
        self.assertEqual([offer[2] for offer in offers],
                         ["discontinued", "discontinued", "unknown"])
        self.assertEqual([offer[3] for offer in offers],
                         [old_amount, old_amount + 10000, old_amount + 20000])
        self.assertEqual({offer[4] for offer in offers}, {observation["price_date"]})
        self.assert_inert_second_reload(lambda inventory: mutate(inventory, old_amount + 20000))


class ReloadIsInert(Case):
    def test_reload_leaves_every_table_and_the_issuance_log_unchanged(self):
        path = self.db_path("master.sqlite3")
        loader.load_master(self.rows, path)
        log = path.with_name(path.name + ".issuance")

        def table_counts():
            conn = index_db.connect(path, readonly=True)
            try:
                tables = [item[0] for item in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                    " AND name NOT LIKE 'sqlite_%'")]
                return {table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                        for table in tables}
            finally:
                conn.close()

        before, log_before = table_counts(), log.read_bytes()
        stats = loader.load_master(self.rows, path)
        self.assertEqual(stats["loaded"], 0)
        self.assertEqual(table_counts(), before)
        self.assertEqual(log.read_bytes(), log_before)  # no unchanged high-water line appended


if __name__ == "__main__":
    unittest.main()
