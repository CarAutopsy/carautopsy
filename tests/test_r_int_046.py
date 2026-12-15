"""R-INT-046: price and spec fixes from the 2026-12-15 copied-price audit.

replace - the copied AT price is superseded and the own trim price of the config named in
the provenance becomes a new AT observation (source/provenance copied, label "R-INT-046:
own trim price"); relabel - the copied AT price keeps its value but its basis becomes
"ab_model" (a model-level starting price that is never a prefill basis), applied after the
BDP step so a config whose only AT price is the BDP copy (DS N°4/N°7) is relabelled too;
drop - the copied AT price is superseded with the audit reason, so the config can fall back
to the closest-market BDP. Rows whose config is not BEV are skipped. The spec fixes clear
implausible values with needs_research, correct the KGM Actyon powertrain and flag the
Enyaq 60 weight pair without changing it.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import consolidate_vehicle_inventory as cvi  # noqa: E402
from shadow_gateway import Gateway  # noqa: E402
from shadow_pack import list_price_basis  # noqa: E402


def obs(value, basis, market="AT", date="2026-12", **extra):
    o = {"market": market, "currency": "EUR", "price_value": value, "price_basis": basis,
         "price_date": date, "kind": "list_price_observation", "source_id": "test"}
    o.update(extra)
    return o


def row(config_id, action, current, proposed="", basis="", provenance="", reason=""):
    return {"config_id": config_id, "action": action, "current_price": str(current),
            "proposed_price": str(proposed), "proposed_basis": basis,
            "provenance": provenance, "reason": reason}


def config(cid, observations, powertrain="BEV", **extra):
    c = {"config_id": cid, "powertrain": powertrain, "specs": {},
         "market_observations": list(observations)}
    c.update(extra)
    return c


def run(rows, configs, with_bdp=True):
    """Full R-INT-046 pipeline order: replace/drop/specs -> BDP -> relabel."""
    inventory = {"configurations": configs, "summary": {}}
    original = cvi._r_int_046_rows
    cvi._r_int_046_rows = lambda: list(rows)
    try:
        cvi.r_int_046_integrate(inventory)
        if with_bdp:
            cvi.r_int_045_integrate(inventory)
        cvi.r_int_046_relabel(inventory)
    finally:
        cvi._r_int_046_rows = original
    return inventory


def prefill(c):
    return Gateway.price_refs({"observations": c["market_observations"]}, "AT")["prefill"]


class ReplaceTests(unittest.TestCase):
    def test_copied_price_is_superseded_by_own_trim_price(self):
        target = config("skoda.elroq.85x.bev", [obs(37780.0, "ab", source_id="R-INT-033")])
        source = config("skoda.elroq.bev-220-kw-299-ps-allrad-85x.awd.bev", [
            obs(49220.0, "uvp_gross", source_id="R-INT-024", source_ids=["R-INT-024"],
                date="2026-12", vat_status="brutto_incl_vat", note="from Selection 85x, 2026-12")])
        rows = [row("skoda.elroq.85x.bev", "replace", 37780.0, 49220.0, "uvp_gross",
                    provenance="PROPOSED own AT: config=skoda.elroq.bev-220-kw-299-ps-allrad-"
                               "85x.awd.bev; AT 49220.0 EUR; basis=uvp_gross || CURRENT: ...")]
        inv = run(rows, [target, source])
        old, new = target["market_observations"]
        self.assertEqual(old["price_basis"], "superseded:ab")
        self.assertEqual(old["superseded_by"], "R-INT-046")
        self.assertEqual((new["price_value"], new["price_basis"]), (49220.0, "uvp_gross"))
        self.assertTrue(new["note"].startswith("R-INT-046: own trim price"))
        self.assertIn("from Selection 85x, 2026-12", new["note"])
        self.assertEqual(new["source_id"], "R-INT-024")  # source/provenance copied
        self.assertEqual(new["source_ids"], ["R-INT-024", "R-INT-046"])
        self.assertEqual(new["price_date"], "2026-12")
        self.assertEqual(prefill(target), 49220.0)
        self.assertEqual(inv["summary"]["r_int_046"]["replaced"], 1)

    def test_replace_without_matching_at_price_is_unmatched(self):
        target = config("a.b.bev", [obs(30000.0, "ab")])
        inv = run([row("a.b.bev", "replace", 99999.0, 40000.0, "list")], [target])
        self.assertEqual(len(target["market_observations"]), 1)
        self.assertEqual(inv["summary"]["r_int_046"]["unmatched"], 1)


class DropTests(unittest.TestCase):
    def test_dropped_price_is_superseded_with_reason_and_falls_back_to_bdp(self):
        c = config("ford.explorer-ev.my27-75.premium-standard-range-58-kwh-rwd-140-kw."
                   "my2027.bev",
                   [obs(41200.0, "ab", date="2025-09-01"),
                    obs(46100.0, "oem_list_price_brutto_eur", market="DE", date="2026-11-20")])
        rows = [row(c["config_id"], "drop", 41200.0, reason="copied base Style starting price")]
        run(rows, [c])
        dropped = c["market_observations"][0]
        self.assertEqual(dropped["price_basis"], "superseded:ab")
        self.assertEqual(dropped["superseded_by"], "R-INT-046")
        self.assertIn("R-INT-046 drop: copied base Style starting price", dropped["note"])
        bdp = [m for m in c["market_observations"] if m["price_basis"] == "bdp"]
        self.assertEqual(len(bdp), 1)
        self.assertEqual((bdp[0]["price_value"], bdp[0]["source_market"]), (46100.0, "DE"))
        self.assertEqual(prefill(c), 46100.0)

    def test_keep_rows_change_nothing(self):
        c = config("a.b.bev", [obs(50000.0, "uvp_gross")])
        run([row("a.b.bev", "keep", 50000.0)], [c])
        self.assertEqual(len(c["market_observations"]), 1)
        self.assertEqual(c["market_observations"][0]["price_basis"], "uvp_gross")


class RelabelTests(unittest.TestCase):
    def test_copied_at_price_becomes_ab_model(self):
        c = config("ford.explorer-ev.my27-25.style-standard-range-58-kwh-rwd-140-kw."
                   "my2027.bev", [obs(41200.0, "ab")])
        inv = run([row(c["config_id"], "relabel", 41200.0, 41200.0, "ab_model")], [c])
        m = c["market_observations"][0]
        self.assertEqual(m["price_basis"], "ab_model")
        self.assertEqual(m["price_value"], 41200.0)
        self.assertIn("R-INT-046 relabel", m["note"])
        self.assertEqual(inv["summary"]["r_int_046"]["relabelled"], 1)
        self.assertIsNone(prefill(c))

    def test_bdp_copy_is_relabelled_when_no_at_price_existed_before(self):
        # DS N°4/N°7 case: the only AT observation is the one the BDP step just copied from
        # the model-level DE price; the relabel pass (after BDP) must catch it.
        c = config("ds-automobiles.ds-n-4.e-tense-motorleistung-nicht-ausgewiesen.fwd.bev",
                   [obs(39430.0, "UPE inkl. 19% MwSt. (ab-Trim-Preise)", market="DE",
                        date="2026-10-04")])
        run([row(c["config_id"], "relabel", 39430.0, 39430.0, "ab_model")], [c])
        bases = sorted(m["price_basis"] for m in c["market_observations"])
        self.assertEqual(bases, ["UPE inkl. 19% MwSt. (ab-Trim-Preise)", "ab_model"])
        at = [m for m in c["market_observations"] if m["market"] == "AT"][0]
        self.assertEqual(at["price_basis"], "ab_model")
        self.assertIsNone(prefill(c))

    def test_ab_model_is_never_a_prefill_basis(self):
        self.assertIsNone(list_price_basis("ab_model"))
        ref = Gateway.price_refs({"observations": [obs(41200.0, "ab_model")]}, "AT")
        self.assertIsNone(ref["prefill"])

    def test_ab_model_blocks_no_bdp_recompute_of_other_prices(self):
        # the relabelled value stays untouched when the pipeline runs again on it
        c = config("a.b.bev", [obs(41200.0, "ab_model")])
        run([], [c], with_bdp=True)
        self.assertEqual([m["price_basis"] for m in c["market_observations"]], ["ab_model"])


class SkipRuleTests(unittest.TestCase):
    def test_non_bev_and_ice_rows_are_skipped(self):
        ice_suffix = config("a.b.c.ice", [obs(10000.0, "ab")], powertrain="BEV")
        hybrid = config("a.b.c.ice-petrol", [obs(25690.0, "ab")], powertrain="ICE Petrol")
        rows = [row("a.b.c.ice", "drop", 10000.0, reason="x"),
                row("a.b.c.ice-petrol", "replace", 25690.0, 27490.0, "ab",
                    provenance="PROPOSED own AT: config=a.b.c.ice-petrol; AT 27490.0 EUR; "
                               "basis=ab || CURRENT: ..."),
                row("missing.config.bev", "drop", 1.0, reason="x")]
        inv = run(rows, [ice_suffix, hybrid])
        self.assertEqual(ice_suffix["market_observations"][0]["price_basis"], "ab")
        self.assertEqual(len(hybrid["market_observations"]), 1)
        self.assertEqual(inv["summary"]["r_int_046"]["skipped_non_bev"], 3)

    def test_real_csv_schema(self):
        rows = cvi._r_int_046_rows()
        self.assertTrue(rows)
        for r in rows:
            self.assertIn(r["action"], ("replace", "relabel", "drop", "keep"))
            float(r["current_price"])


class SpecFixTests(unittest.TestCase):
    def test_implausible_values_are_cleared_with_needs_research(self):
        x5 = config("bmw.x5.i-60-xdrive-g65-bev.awd.my2027.bev", [],
                    specs={"battery_usable_kwh": 141.2},
                    spec_provenance={"battery_usable_kwh": "src"},
                    spec_confidence={"battery_usable_kwh": "high"})
        ix = config("bmw.ix.xdrive45-300-kw-408-ps-bev-94-8-kwh-netto-awd-1-gang-facelift.bev",
                    [], specs={"wltp_consumption_kwh_100km": 58.9})
        inv = run([], [x5, ix])
        self.assertIsNone(x5["specs"]["battery_usable_kwh"])
        self.assertNotIn("battery_usable_kwh", x5["spec_provenance"])
        self.assertIn("battery_usable_kwh", x5["needs_research_fields"])
        self.assertIsNone(ix["specs"]["wltp_consumption_kwh_100km"])
        self.assertIn("wltp_consumption_kwh_100km", ix["needs_research_fields"])
        self.assertEqual(inv["summary"]["r_int_046"]["specs_cleared"], 2)

    def test_wrong_value_is_not_cleared(self):
        x5 = config("bmw.x5.i-60-xdrive-g65-bev.awd.my2027.bev", [],
                    specs={"battery_usable_kwh": 100.0})
        run([], [x5])
        self.assertEqual(x5["specs"]["battery_usable_kwh"], 100.0)

    def test_kgm_actyon_powertrain_becomes_hev(self):
        kgm = config("kgm.actyon.standard.suv-5-door.bev", [],
                     specs={"battery_gross_kwh": 1.83})
        run([], [kgm])
        self.assertEqual(kgm["powertrain"], "HEV")
        self.assertTrue(any("powertrain corrected BEV->HEV" in f for f in kgm["evidence_flags"]))
        self.assertEqual(kgm["specs"]["battery_gross_kwh"], 1.83)

    def test_enyaq_weights_are_flagged_but_unchanged(self):
        enyaq = config("skoda.enyaq.facelift-2025.60.rwd.suv.my2025.bev", [],
                       specs={"at_own_weight_kg": 2275.0, "gross_vehicle_weight_kg": 2504.0})
        run([], [enyaq])
        self.assertEqual(enyaq["specs"]["at_own_weight_kg"], 2275.0)
        self.assertEqual(enyaq["specs"]["gross_vehicle_weight_kg"], 2504.0)
        self.assertIn("at_own_weight_kg", enyaq["needs_research_fields"])
        self.assertIn("gross_vehicle_weight_kg", enyaq["needs_research_fields"])


if __name__ == "__main__":
    unittest.main()
