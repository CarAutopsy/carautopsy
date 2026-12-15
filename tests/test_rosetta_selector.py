"""ROSETTA selector source: the same gateway, reading its car list from the ROSETTA master.

The engine is the stub from tests/test_shadow.py, so no CHRONOS checkout is needed. The tests build a
temporary ROSETTA master from the committed ledger and a temporary shadow pack, and never write to
data/inventory/ or to data/master/.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts")]

import index_db  # noqa: E402
import rosetta_master_load as loader  # noqa: E402
import shadow_gateway, shadow_pack  # noqa: E402
import test_shadow  # noqa: E402  (stub engine; its module-level setUpModule does not run here)
from test_shadow import _serve, http  # noqa: E402

TMP = MASTER = ROSETTA = SHADOW = SHADOW_WS = None


def setUpModule():
    global TMP, MASTER, ROSETTA, SHADOW, SHADOW_WS
    TMP = Path(tempfile.mkdtemp(prefix="rosetta-selector-test-"))
    raw = loader.INVENTORY.read_bytes()
    rows = loader.build_rows(json.loads(raw.decode("utf-8")), hashlib.sha256(raw).hexdigest())
    MASTER = TMP / "carautopsy_master.sqlite3"
    index_db.provision_issuer_authority(MASTER, scope="isolated_test")
    loader.load_master(rows, MASTER)
    test_shadow.STUB["mode"] = "ok"
    ROSETTA = shadow_gateway.RosettaGateway("http://127.0.0.1:1", csv_path=loader.CSV_PATH, master=MASTER,
                                            selector=TMP / "rosetta_selector.sqlite3", expected_commit="stub")
    SHADOW_WS = TMP / "shadow-base"
    shadow_pack.build(SHADOW_WS)
    SHADOW = shadow_gateway.Gateway(SHADOW_WS, "http://127.0.0.1:1", expected_commit="stub")


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


def accepted_ids():
    conn = sqlite3.connect(MASTER)
    try:
        return {row[0] for row in conn.execute("SELECT ca_id FROM vehicle_config")}
    finally:
        conn.close()


class Switch(unittest.TestCase):
    def test_default_source_is_the_unchanged_shadow_gateway(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop(shadow_gateway.SELECTOR_SOURCE_ENV, None)
            gateway = shadow_gateway.gateway_for(SHADOW_WS, "http://127.0.0.1:1", None, "stub")
            self.assertIs(type(gateway), shadow_gateway.Gateway)
            os.environ[shadow_gateway.SELECTOR_SOURCE_ENV] = "shadow"
            self.assertIs(type(shadow_gateway.gateway_for(SHADOW_WS, "http://127.0.0.1:1", None, "stub")),
                          shadow_gateway.Gateway)

    def test_environment_switch_selects_the_rosetta_gateway(self):
        calls = []
        with mock.patch.dict(os.environ, {shadow_gateway.SELECTOR_SOURCE_ENV: "rosetta"}, clear=False), \
                mock.patch.object(shadow_gateway, "RosettaGateway",
                                  side_effect=lambda *a, **k: calls.append((a, k)) or "rosetta"):
            self.assertEqual(shadow_gateway.gateway_for(SHADOW_WS, "http://127.0.0.1:1", None, "stub"), "rosetta")
        self.assertEqual(len(calls), 1)

    def test_unknown_source_is_refused(self):
        with self.assertRaises(SystemExit):
            shadow_gateway.gateway_for(SHADOW_WS, "http://127.0.0.1:1", None, "stub", "nonsense")


class Listing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = ROSETTA.listing()
        cls.accepted = accepted_ids()
        with loader.CSV_PATH.open(encoding="utf-8") as handle:
            cls.ca_ids = {row["config_id"]: row["ca_id"] for row in csv.DictReader(handle)}

    def test_one_item_per_accepted_ca_id(self):
        listed = [item["ca_id"] for item in self.items if item["ca_id"] and item.get("in_master")]
        self.assertEqual(len(listed), len(set(listed)))
        # Every accepted configuration is either listed itself or folded into the row that is listed.
        folded = {self.ca_ids[config] for config in ROSETTA.folded if self.ca_ids[config] in self.accepted}
        self.assertEqual(set(listed) | folded, self.accepted)
        self.assertFalse(set(listed) & folded)

    def test_no_duplicate_make_model_year_variant_drivetrain(self):
        keys = [(item["make"], item["model"], item["model_year_from"],
                 (item["variant"] or "").strip().lower(), (item["drivetrain"] or "").upper(),
                 item["section"])
                for item in self.items]
        self.assertEqual(len(keys), len(set(keys)))

    def test_refused_rows_are_listed_with_a_blocker(self):
        blocked = [item for item in self.items if not item["in_master"]]
        self.assertGreater(len(blocked), 0)
        for item in blocked:
            self.assertIsNotNone(item["ca_id"])
            self.assertIn("ROSETTA master", item["blocker"])
            self.assertIn("no drivetrain", item["blocker"])
        self.assertTrue(all(item["in_master"] for item in self.items if item not in blocked))

    def test_item_shape_is_the_shadow_shape(self):
        shadow_items = SHADOW.listing()
        self.assertGreater(len(shadow_items), 0)
        shadow_keys = {frozenset(item) for item in shadow_items}
        self.assertNotIn("section", shadow_items[0])  # the default shadow mode is unchanged
        # The shadow shapes plus the ROSETTA section (and a note on used items).
        for item in self.items:
            self.assertIn(item["section"], ("new", "used"))
            extra = ({"section"} | ({"note"} if item["section"] == "used" else set())
                     | ({"blocker"} if "blocker" in item else set()))
            self.assertIn(frozenset(item) - extra, shadow_keys)
            for market in ("AT", "DE"):
                self.assertIn(market, item["markets"])
            self.assertIn("markets", item)
            self.assertIn("values", item)

    def test_used_items_are_marked_and_have_no_current_at_list_price(self):
        used = [item for item in self.items if item["section"] == "used"]
        self.assertGreater(len(used), 0)
        for item in used:
            self.assertEqual(item["note"], shadow_gateway.RosettaGateway.used_note)
            # A historical price is a reference only: never a current-price prefill.
            self.assertIsNone(item["markets"]["AT"]["price"]["prefill"])
        for item in self.items:
            if item["section"] == "new":
                self.assertNotIn("note", item)

    def test_values_keep_their_labels_and_nothing_is_invented(self):
        with loader.CSV_PATH.open(encoding="utf-8") as handle:
            rows = {row["config_id"]: row for row in csv.DictReader(handle)}
        sides = {side["inventory_config_id"]: side for side in
                 list(ROSETTA.side["configs"].values()) + ROSETTA.side["omitted_no_drivetrain"]}
        for item in self.items:
            row = rows[item["inventory_config_id"]]
            side = sides[item["inventory_config_id"]]
            self.assertEqual(item["make"], side["make"])
            self.assertEqual(item["inventory_config_id"], row["config_id"])
            self.assertEqual(item["drivetrain"], row["drivetrain"] or None)
            self.assertEqual(item["ca_id"], side["ca_id"])
            # A stated weight is carried unchanged; a value the gateway derives is labelled as derived.
            if row["own_weight_kg"] and row["own_weight_basis"] == "at_own_weight_kg":
                self.assertEqual(item["values"]["at_own_weight_kg"], float(row["own_weight_kg"]))
                self.assertNotIn("at_own_weight_kg", item["derived"])
            elif row["own_weight_kg"]:
                self.assertEqual(item["values"]["curb_weight_kg"], float(row["own_weight_kg"]))
            self.assertEqual(item["values"]["gross_vehicle_weight_kg"],
                             float(row["max_mass_kg"]) if row["max_mass_kg"] else None)
            for key, label in (item.get("derived") or {}).items():
                self.assertIn("derived", label)
                self.assertIn("unverified", label)


class YearFields(unittest.TestCase):
    """A model year or evidenced span the inventory states reaches the /configs item
    with exactly the year fields shadow mode carries (model_year, model_year_from,
    model_year_to) — no 'Year not stated' for a car the ledger dates."""

    FIELDS = ("model_year", "model_year_from", "model_year_to")

    @classmethod
    def setUpClass(cls):
        cls.records = {item["config_id"]: item
                       for item in json.loads(loader.INVENTORY.read_bytes())["configurations"]}
        cls.shadow = {item["inventory_config_id"]: item for item in SHADOW.listing()}
        cls.items = ROSETTA.listing()

    def test_stated_years_match_the_shadow_item(self):
        stated = 0
        for item in self.items:
            record = self.records[item["inventory_config_id"]]
            if not any(record.get(field) is not None for field in self.FIELDS):
                continue
            stated += 1
            shadow_item = self.shadow.get(item["inventory_config_id"])
            for field in self.FIELDS:
                if shadow_item is not None:
                    self.assertEqual(item[field], shadow_item[field],
                                     f"{item['inventory_config_id']}: {field} differs from shadow mode")
                else:
                    self.assertEqual(item[field], record.get(field),
                                     f"{item['inventory_config_id']}: {field} lost from the inventory")
        self.assertGreater(stated, 0)

    def test_tesla_model_3_highland_span_is_carried(self):
        item = next(item for item in self.items
                    if item["inventory_config_id"] == "tesla.model-3.highland.long-range-awd.bev")
        self.assertEqual(item["model_year_from"], 2023)
        shadow_item = self.shadow["tesla.model-3.highland.long-range-awd.bev"]
        for field in self.FIELDS:
            self.assertEqual(item[field], shadow_item[field], field)


class UsedDayPrecisePriceIsNoSelectorPrice(unittest.TestCase):
    """A used row whose AT price states a day still reaches no list_cash offer and no prefill;
    the price stays visible as a historical reference."""

    INVENTORY = {
        "generated_at": "2026-12-01T00:00:00Z",
        "configurations": [{
            "config_id": "at.bev.test-car.1.rwd",
            "make": "Test", "model": "Car", "powertrain": "BEV", "drivetrain": "RWD",
            "confidence": "verified", "market_status": "used_market_only",
            "market_observations": [{
                "market": "AT", "currency": "EUR", "price_basis": "uvp", "price_value": 30000,
                "price_date": "2019-03-01", "source_id": "src-1", "confidence": "verified",
            }],
        }],
    }

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="rosetta-used-test-"))
        rows = loader.build_rows(cls.INVENTORY, "ab" * 32)
        cls.master = cls.tmp / "carautopsy_master.sqlite3"
        index_db.provision_issuer_authority(cls.master, scope="isolated_test")
        loader.load_master(rows, cls.master)
        cls.row = rows[0]
        cls.csv = cls.tmp / "rosetta_cars.csv"
        cls.csv.write_text(loader.csv_text(rows), encoding="utf-8", newline="\n")
        cls.selector = cls.tmp / "rosetta_selector.sqlite3"
        cls.gateway = shadow_gateway.RosettaGateway("http://127.0.0.1:1", csv_path=cls.csv, master=cls.master,
                                                    selector=cls.selector, expected_commit="stub")
        cls.items = cls.gateway.listing()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_no_offer_no_prefill_but_a_visible_reference(self):
        self.assertEqual(len(self.items), 1)
        item = self.items[0]
        self.assertEqual(item["ca_id"], self.row["ca_id"])
        self.assertEqual(item["section"], "used")
        self.assertEqual(item["note"], shadow_gateway.RosettaGateway.used_note)
        price = item["markets"]["AT"]["price"]
        self.assertIsNone(price["prefill"])
        self.assertEqual([r["value"] for r in price["references"]], [30000.0])
        self.assertIn("historical list price 30000 EUR from 2019-03", price["note"])
        conn = sqlite3.connect(self.master)
        try:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM market_offer").fetchone()[0], 0)
        finally:
            conn.close()
        conn = sqlite3.connect(self.selector)
        try:
            prices = [tuple(r) for r in conn.execute(
                "SELECT offer_id, price_minor FROM selector WHERE ca_id = ?", (self.row["ca_id"],))]
            self.assertTrue(all(price is None for _, price in prices), prices)
        finally:
            conn.close()


class Estimate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = _serve(test_shadow._Engine)
        cls.items = ROSETTA.listing()
        gateway = shadow_gateway.RosettaGateway(f"http://127.0.0.1:{cls.engine.server_port}",
                                                csv_path=loader.CSV_PATH, master=MASTER,
                                                selector=TMP / "estimate_selector.sqlite3", expected_commit="stub")
        cls.server = gateway.serve(0)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.engine.shutdown()

    def pick(self, make, model_prefix, market="AT"):
        for item in self.items:
            if (item["make"] == make and item["model"].startswith(model_prefix) and item["in_master"]
                    and item["markets"][market]["price"]["prefill"] is not None):
                return item
        self.fail(f"no estimate-ready {make} {model_prefix} item")

    def request(self, item, market="AT"):
        values = item["values"]
        inputs = {"gross_price_eur": item["markets"][market]["price"]["prefill"],
                  "own_weight_kg": values["at_own_weight_kg"] or 1800, "maximum_mass_kg": values["gross_vehicle_weight_kg"] or 2400,
                  "continuous_power_kw": values["electric_continuous_power_kw"] or 100,
                  "consumption_kwh_100km": values["wltp_consumption_kwh_100km"] or 15}
        return {"ca_id": item["ca_id"], "market": market, "inputs": inputs, "acknowledged_uncertain_inputs": True,
                "scenario": {"registration_date": "2026-12-15", "ownership_start": "2026-12-15",
                             "annual_km": 15000, "years": 4, "electricity_tariff": 0.30},
                "finance": {"type": "cash", "residual_pct": 50}}

    def check(self, make, model_prefix):
        item = self.pick(make, model_prefix)
        code, body = http(self.base, "/estimate", self.request(item))
        self.assertEqual(code, 200, body)
        self.assertTrue(all(check["ok"] for check in body["consistency"]))
        self.assertEqual(body["receipt"]["ca_id"], item["ca_id"])
        self.assertEqual(body["receipt"]["market"], "AT")
        self.assertIn("NOT VERIFIED", body["receipt"]["label"])

    def test_tesla_model_y_round_trip(self):
        self.check("Tesla", "Model Y")

    def test_volkswagen_id3_round_trip(self):
        self.check("Volkswagen", "ID.3")

    def test_blocked_item_is_not_estimable(self):
        blocked = next(item for item in self.items if not item["in_master"])
        code, body = http(self.base, "/estimate", dict(self.request(blocked), ca_id=None))
        self.assertEqual(code, 400)
        self.assertNotIn("tco", body)


if __name__ == "__main__":
    unittest.main()
