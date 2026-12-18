"""Admission boundary tests using synthetic vehicles and the physical public snapshot."""
from copy import deepcopy
import datetime as dt
import json
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import ledger_admission as gate

TODAY = dt.date(2026, 12, 17)
EMPTY = {"configurations": []}


def candidate(markets=("DE",)):
    s = dict(electric_peak_power_kw=150, electric_continuous_power_kw=70, battery_usable_kwh=64,
             curb_weight_kg=1800, gross_vehicle_weight_kg=2240, wltp_consumption_kwh_100km=16.5)
    if "AT" in markets:
        s["at_own_weight_kg"] = 1710
    facts = []
    for field, value in s.items():
        facts.append(dict(field=field, value=value, source_kind="OEM", value_status="VERIFIED",
                          source_market="AT" if field=="at_own_weight_kg" else "EU",
                          source_id="sheet", source_url="https://example.org/specs",
                          basis="AT_EIGENGEWICHT" if field=="at_own_weight_kg" else "30_MIN"))
    offers = [dict(market=m, source_market=m, source_url="https://example.org/"+m, source_id=m,
                   currency="EUR", price_value=42000, price_basis="uvp_gross", price_date="2026-03-01",
                   source_kind="OEM", value_status="VERIFIED") for m in markets]
    return dict(config_id="example.one.bev", make="Example", make_slug="example", model="One",
                model_slug="one", variant="64 kWh", generation="I", model_year=2026, trim="Plus",
                powertrain="BEV", vehicle_class="M1", drivetrain="RWD", body_style="SUV",
                identity_status="RESOLVED_CONFIGURATION", applicable_markets=list(markets),
                specs=s, spec_assertions=facts, spec_provenance=dict.fromkeys(s,"sheet"),
                market_observations=offers, conflicts=[], quarantine_notices=[], provenance=["sheet"])


def receipt(row):
    return {row["config_id"]: dict(sha256=gate.digest(row), decision="APPROVED",
            markets=row["applicable_markets"], reviewer="test fixture")}


def check(row, reviews=None, old=EMPTY):
    return gate.check_delta(old, {"configurations":[row]}, receipt(row) if reviews is None else reviews, TODAY)


class Admission(unittest.TestCase):
    def test_real_engine_and_market_isolation(self):
        for markets in [("AT",),("DE",),("AT","DE")]:
            row = candidate(markets)
            self.assertEqual(check(row), [row["config_id"]])
        row = candidate(("AT","DE"))
        row["market_observations"].pop()
        self.assertRaises(ValueError, check, row)

    def test_identity_and_non_numeric_fields(self):
        for field in gate.IDENTITY + ("model_year","vehicle_class","powertrain"):
            row = candidate()
            del row[field]
            with self.subTest(field=field):
                self.assertRaises(ValueError, check, row)
        for field in (*gate.TECH,"battery_usable_kwh","at_own_weight_kg"):
            for bad in [None,False,0,-1]:
                row = candidate(("AT",))
                row["specs"][field] = bad
                with self.subTest(field=field, value=bad):
                    self.assertRaises(ValueError, check, row)

    def test_holds_and_ambiguous_evidence(self):
        for field, value in [("quarantine_notices",["hold"]),("conflicts",["conflict"]),
                             ("identity_status","UNRESOLVED_OBSERVATION"),("evidence_flags",["ESTIMATED"])]:
            row = candidate()
            row[field] = value
            self.assertRaises(ValueError, check, row)
        for k,v in [("source_market","DE"),("basis","EU_MASS"),("value_status","ESTIMATED"),
                    ("value",1709),("source_url",""),("source_id","unrelated")]:
            row = candidate(("AT",))
            row["spec_assertions"][-1][k]=v
            self.assertRaises(ValueError, check, row)

    def test_list_price_dates_and_approved_bdp(self):
        for k,v in [("price_basis","promo"),("source_market","AT"),("value_status","ESTIMATED"),
                    ("price_value",True),("price_date","2027-01-01"),("valid_until","2026-04-01")]:
            row = candidate()
            row["market_observations"][0][k]=v
            self.assertRaises(ValueError, check, row)
        row=candidate()
        row["market_observations"][0].update(price_basis="bdp_gross",source_kind="BDP")
        self.assertRaises(ValueError, check, row)
        reviews=receipt(row)
        reviews[row["config_id"]]["bdp_approved"]=["DE"]
        self.assertTrue(check(row,reviews))

    def test_replay_duplicate_and_engine_failures(self):
        row=candidate()
        self.assertRaises(ValueError,check,row,{})
        stale=receipt(row)
        row["market_observations"][0]["price_value"]+=1
        self.assertRaises(ValueError,check,row,stale)
        for cid in [row["config_id"],"second.bev"]:
            current={"configurations":[row,dict(row,config_id=cid)]}
            self.assertRaises(ValueError,gate.check_delta,EMPTY,current,receipt(row),TODAY)
        with patch("tco_engine.calculate_tco", return_value=None):
            self.assertRaises(ValueError,check,row)

    def test_held_research_and_release(self):
        held=dict(candidate(),identity_status="UNRESOLVED_OBSERVATION")
        held.pop("applicable_markets")
        old={"configurations":[held]}
        self.assertEqual(check(dict(held,confidence="research"),{},old),[])
        self.assertRaises(ValueError,check,dict(held,identity_status="RESOLVED_CONFIGURATION"),{},old)
        self.assertRaises(ValueError,check,dict(held,research_visibility="PUBLIC"),{},old)
        self.assertRaises(ValueError,check,candidate(),{},old)
        self.assertTrue(check(candidate(),old=old))
        self.assertRaises(ValueError,check,candidate(),{},{"configurations":[candidate()]})

    def test_b002_stays_out_of_main_and_snapshot_is_relational(self):
        doc=json.loads(gate.LEDGER.read_text(encoding="utf-8"))
        rows=gate.indexed(doc)
        records=json.loads((gate.DATA/"research_europe_ii/ROSETTA-Europe-II-B002-Recovery.json").read_text(encoding="utf-8"))["records"]
        ids={r["config_id"] for r in records}
        gate.verify_snapshot(doc,ids)
        old={"configurations":[r for k,r in rows.items() if k not in ids]}
        # Test a frozen unresolved intake, even if a future batch resolves a member.
        incoming=[dict(rows[cid],identity_status="UNRESOLVED_OBSERVATION") for cid in ids]
        with self.assertRaises(ValueError) as err:
            gate.check_delta(old,{"configurations":old["configurations"]+incoming},{})
        for cid in ids:
            self.assertIn(cid,str(err.exception))

    def test_broken_relations_even_with_equal_config_counts(self):
        doc=json.loads(gate.LEDGER.read_text(encoding="utf-8"))
        cid="zeekr.7x.long-range.rwd.bev"
        with tempfile.TemporaryDirectory() as d:
            for sql in ["UPDATE configurations SET model_id='orphan' WHERE config_id=?",
                        "UPDATE spec_assertions SET value_num=value_num+1 WHERE config_id=?",
                        "UPDATE market_observations SET price_value=price_value+1 WHERE config_id=?"]:
                path=Path(d)/"test.db"
                shutil.copyfile(gate.DATA/"carautopsy.db",path)
                db=sqlite3.connect(path)
                db.execute("PRAGMA foreign_keys=OFF")
                self.assertGreater(db.execute(sql,(cid,)).rowcount,0)
                db.commit()
                db.close()
                self.assertRaises(ValueError,gate.verify_snapshot,doc,{cid},path)


class AdmissionProbesB015(unittest.TestCase):
    """13 TERMINUS B015 admission-bypass probes (not B002 identities)."""

    def held(self, **over):
        row = dict(candidate(), identity_status="UNRESOLVED_OBSERVATION")
        row.pop("applicable_markets")
        row.update(over)
        return row

    def test_probe01_unknown_powertrain_new_bev_refused(self):
        row = candidate()
        row["powertrain"] = "UNKNOWN"
        self.assertRaises(ValueError, check, row)

    def test_probe02_missing_powertrain_new_bev_refused(self):
        row = candidate()
        del row["powertrain"]
        self.assertRaises(ValueError, check, row)

    def test_probe03_unknown_powertrain_new_nonbev_held_skips(self):
        row = self.held()
        row["config_id"] = "example.one.unknown"
        row["powertrain"] = "UNKNOWN"
        self.assertEqual(check(row, {}, EMPTY), [])

    def test_probe04_changed_identity_on_held_refused(self):
        old = {"configurations": [self.held()]}
        changed = self.held(trim="Other Trim")
        self.assertRaises(ValueError, check, changed, {}, old)

    def test_probe05_changed_specs_on_held_allowed_enrichment(self):
        old_row = self.held()
        old = {"configurations": [old_row]}
        changed = deepcopy(old_row)
        changed["specs"]["gross_vehicle_weight_kg"] = 2300
        self.assertEqual(check(changed, {}, old), [])

    def test_probe06_changed_prices_on_held_allowed_enrichment(self):
        old_row = self.held()
        old = {"configurations": [old_row]}
        changed = deepcopy(old_row)
        changed["market_observations"][0]["price_value"] = 43000
        self.assertEqual(check(changed, {}, old), [])

    def test_probe07_bev_downgrade_refused(self):
        old = {"configurations": [candidate()]}
        downgraded = candidate()
        downgraded["powertrain"] = "ICE Petrol"
        downgraded.pop("applicable_markets")
        self.assertRaises(ValueError, check, downgraded, {}, old)

    def test_probe08_removed_market_scope_refused(self):
        old = {"configurations": [candidate()]}
        scoped_out = candidate()
        scoped_out.pop("applicable_markets")
        self.assertRaises(ValueError, check, scoped_out, {}, old)

    def test_probe09_stale_approval_digest_refused(self):
        row = candidate()
        stale = receipt(row)
        row["specs"]["gross_vehicle_weight_kg"] = 2300
        self.assertRaises(ValueError, check, row, stale)

    def test_probe10_legitimate_held_enrichment_not_admitted(self):
        old_row = self.held()
        old = {"configurations": [old_row]}
        changed = deepcopy(old_row)
        changed["specs"]["wltp_consumption_kwh_100km"] = 17.0
        changed["market_observations"][0]["price_date"] = "2026-04-01"
        # Enrichment may pass check_delta as held research but must not be
        # admitted: result is empty (not checked/admitted) and the row
        # still carries its unresolved-identity blocker.
        self.assertEqual(check(changed, {}, old), [])
        self.assertIn("UNRESOLVED_IDENTITY", gate.readiness_blockers(changed))

    def test_probe11_existing_nonbev_unchanged_skips(self):
        row = candidate()
        row["config_id"] = "example.one.ice"
        row["powertrain"] = "ICE Petrol"
        row.pop("applicable_markets")
        old = {"configurations": [deepcopy(row)]}
        self.assertEqual(check(row, {}, old), [])

    def test_probe12_nonbev_with_bev_id_refused(self):
        row = candidate()
        row["powertrain"] = "ICE Petrol"
        self.assertRaises(ValueError, check, row)

    def test_probe13_plus_trim_not_duplicate_of_plain(self):
        plain = candidate()
        plus = candidate()
        plus["config_id"] = "example.one-plus.bev"
        plus["trim"] = "Plus+"
        # Distinct trims (Pro vs Pro+) must not collide via the '+' key.
        doc = {"configurations": [plain, plus]}
        reviews = {**receipt(plain), **receipt(plus)}
        self.assertEqual(len(gate.check_delta(EMPTY, doc, reviews, TODAY)), 2)


if __name__ == "__main__":
    unittest.main()
