"""Regression tests for R-INT-030 (fixes for the Kilo review of e254042c, PR #380).

1. scripts/shadow_verify.py must compare the GATEWAY-REPORTED inventory digest with the
   INVENTORY pin (the local repo DB hash is kept in addition, never instead), so a wrong
   inventory served by the gateway/web fails the verification.
2. scripts/consolidate_vehicle_inventory.py derives at_own_weight_kg from curb_weight_kg
   only as the DIN Leergewicht (without driver) when the curb value's own source
   label/provenance explicitly says so; otherwise it is EU running order and own =
   curb - 75 (unknown label: confidence inferred, never "verified"). Verified own
   weights are never touched.
3. The duplicated R-INT-020 post-processing block and the duplicated market_status
   assignments are gone, and the console summary prints the final configuration count.
"""
from __future__ import annotations

import io
import json
import sys
import unittest
import unittest.mock
import urllib.error
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INV_PATH = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import consolidate_vehicle_inventory as cvi  # noqa: E402
import shadow_verify  # noqa: E402


class OwnWeightRule(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inv = json.loads(INV_PATH.read_text(encoding="utf-8"))
        cls.by_id = {c["config_id"]: c for c in cls.inv["configurations"]}

    def test_abarth_500e_cabrio_own_weight_is_curb_minus_75(self):
        """The reviewed row: own 1360 == curb 1360 with a DIN basis was wrong. Its curb
        provenance (atlas packet id) does not say DIN/ohne Fahrer/Eigengewicht, so the
        derived own weight must be 1360 - 75 = 1285 on the EU running-order basis."""
        c = self.by_id["abarth.500e.cabrio-elettrica-42-2-kwh.bev"]
        specs, prov = c["specs"], c["spec_provenance"]
        self.assertEqual(specs["curb_weight_kg"], 1360.0)
        self.assertEqual(cvi._own_weight_from_curb(specs["curb_weight_kg"], prov.get("curb_weight_kg"))[0], 1285.0)
        self.assertEqual(specs["at_own_weight_kg"], 1285.0)
        self.assertNotEqual(specs["at_own_weight_kg"], specs["curb_weight_kg"])
        self.assertEqual(prov["at_own_weight_kg"], "derived:eu_running_order_minus_75:curb_weight")
        self.assertEqual(c["spec_confidence"]["at_own_weight_kg"], "inferred")
        self.assertIn("at_own_weight_kg", c.get("needs_research_fields", []))

    def test_din_labelled_curb_stays_equal(self):
        """A curb value whose own source label explicitly says DIN / ohne Fahrer /
        Eigengewicht is already the driver-less kerb weight, so own = curb."""
        for label in ("DIN 70020 Leergewicht", "Leergewicht ohne Fahrer", "Eigengewicht",
                      "without-driver", "without driver", "DIN"):
            value, prov, conf = cvi._own_weight_from_curb(1847.0, label)
            self.assertEqual(value, 1847.0, label)
            self.assertEqual(prov, "derived:din_leergewicht_without_driver:curb_weight", label)
            self.assertEqual(conf, "derived", label)

    def test_non_din_and_unknown_labels_are_minus_75(self):
        """EU / fahrbereit / inkl. Fahrer / ADAC Leergewicht include the 75 kg driver:
        own = curb - 75 with the EU running-order basis (known label: derived)."""
        for label in ("Leergewicht (EU)", "Leergewicht EU", "fahrbereit", "inkl. Fahrer",
                      "ADAC: Leergewicht/Zuladung", "running order"):
            value, prov, conf = cvi._own_weight_from_curb(1360.0, label)
            self.assertEqual(value, 1285.0, label)
            self.assertEqual(prov, "derived:eu_running_order_minus_75:curb_weight", label)
            self.assertEqual(conf, "derived", label)
        # unknown label: same value and basis, but confidence stays "inferred"
        value, prov, conf = cvi._own_weight_from_curb(1360.0, None)
        self.assertEqual((value, prov, conf), (1285.0, "derived:eu_running_order_minus_75:curb_weight", "inferred"))
        # a source id that merely CONTAINS "din" (fiat pandina) is not a DIN statement
        value, _, conf = cvi._own_weight_from_curb(1360.0, "atlas:b004.json:fiat-pandina-at-cross")
        self.assertEqual((value, conf), (1285.0, "inferred"))

    def test_ledger_follows_the_rule_everywhere(self):
        """Every derived own weight in the rebuilt ledger matches its curb label: DIN
        label -> own == curb on the DIN basis; anything else -> own == curb - 75 on the
        EU basis, confidence derived only with a known non-DIN mass label. Verified own
        weights are never derived, so they are never touched."""
        checked = 0
        rule_bases = ("derived:din_leergewicht_without_driver:curb_weight",
                      "derived:eu_running_order_minus_75:curb_weight")
        for c in self.inv["configurations"]:
            specs, prov = c.get("specs") or {}, c.get("spec_provenance") or {}
            own, curb = specs.get("at_own_weight_kg"), specs.get("curb_weight_kg")
            basis = prov.get("at_own_weight_kg")
            if basis not in rule_bases or own is None or curb is None:
                continue  # other derived/inferred provenances (R-INT-022/024 prefills, siblings) are out of scope
            self.assertIn("at_own_weight_kg", c.get("needs_research_fields") or [], c["config_id"])
            label = str(prov.get("curb_weight_kg") or "").lower().replace("-", " ").replace("_", " ")
            if basis == rule_bases[0]:
                self.assertTrue(cvi._DIN_CURB_LABEL_RE.search(label), c["config_id"])
                self.assertEqual(own, curb, c["config_id"])
            else:
                self.assertFalse(cvi._DIN_CURB_LABEL_RE.search(label), c["config_id"])
                self.assertEqual(own, round(float(curb) - 75.0, 1), c["config_id"])
                expected_conf = "derived" if cvi._RUNNING_ORDER_CURB_LABEL_RE.search(label) else "inferred"
                self.assertEqual((c.get("spec_confidence") or {}).get("at_own_weight_kg"), expected_conf, c["config_id"])
            checked += 1
        self.assertGreater(checked, 0)

    def test_no_din_basis_without_a_din_label(self):
        """The reviewed bug: own = curb recorded with the DIN basis while the curb label
        does not say DIN. No such row may exist in the rebuilt ledger."""
        for c in self.inv["configurations"]:
            prov = c.get("spec_provenance") or {}
            if prov.get("at_own_weight_kg") != "derived:din_leergewicht_without_driver:curb_weight":
                continue
            label = str(prov.get("curb_weight_kg") or "").lower().replace("-", " ").replace("_", " ")
            self.assertTrue(cvi._DIN_CURB_LABEL_RE.search(label), c["config_id"])

class DedupAndSummary(unittest.TestCase):
    def test_r_int_020_block_is_no_longer_duplicated(self):
        src = (ROOT / "scripts/consolidate_vehicle_inventory.py").read_text(encoding="utf-8")
        self.assertEqual(src.count("# R-INT-020 post-processing: hybrid/ICE research"), 1)

    def test_market_status_assignment_is_no_longer_duplicated(self):
        src = (ROOT / "scripts/consolidate_vehicle_inventory.py").read_text(encoding="utf-8").replace("\r\n", "\n")
        # the verbatim back-to-back duplication flagged by the review is gone
        self.assertEqual(src.count(
            '_cfg["market_status"] = "used_market_only"\n'
            '        _cfg["market_status_reason"] = "model discontinued; no current new price"\n'
            '        _cfg["market_status"]'), 0)
        # one assignment pair in the R-INT-021 generic block, one in the R-INT-019 block
        self.assertEqual(src.count('_cfg["market_status_reason"] = "model discontinued; no current new price"'), 2)

    def test_console_summary_prints_the_final_count(self):
        src = (ROOT / "scripts/consolidate_vehicle_inventory.py").read_text(encoding="utf-8")
        self.assertIn("Consolidated {len(inventory['configurations'])} unique configurations", src)
        self.assertNotIn("Consolidated {len(configs_list)} unique configurations", src)


class ShadowVerifyGatewayDigest(unittest.TestCase):
    """Unit-level: the gateway-reported inventory digest must be compared with the pin."""

    @staticmethod
    def _fake_stack(wrong_digest):
        tesla = [{"make": "Tesla", "in_master": True, "inventory_config_id": "tesla.model-y.juniper.standard-rwd.bev",
                  "ca_id": "ca-test"} for _ in range(26)]
        consistency = [{"ok": True}] * 9

        def fake_get(url):
            if url.endswith("/health"):
                return {"kind": "SHADOW GATEWAY", "status": "ok",
                        "engine": {"engine_commit": shadow_verify.PIN, "engine_version": "0.5.0",
                                   "catalog_revision": "r", "country_pack_status": "ok"},
                        "inventory_sha256": wrong_digest}
            return {"items": tesla}

        def fake_post(url, body):
            if body.get("acknowledged_uncertain_inputs") is False:
                raise urllib.error.HTTPError(url, 422, "acknowledgement required", None, None)
            return {"finance": {"completeTotalEur": 30464.04, "monthlyEur": 634.67, "eurPerKm": 0.51},
                    "consistency": consistency, "receipt": {"label": "NOT VERIFIED - user assumption"}}

        return fake_get, fake_post

    def test_fails_when_gateway_digest_differs_from_the_pin(self):
        wrong = "f" * 64
        self.assertNotEqual(wrong, shadow_verify.INVENTORY)
        fake_get, fake_post = self._fake_stack(wrong)
        out = io.StringIO()
        with unittest.mock.patch.object(shadow_verify, "get", fake_get), \
                unittest.mock.patch.object(shadow_verify, "post", fake_post), \
                redirect_stdout(out):
            code = shadow_verify.main([])
        text = out.getvalue()
        self.assertEqual(code, 1)
        self.assertIn("FAIL inventory digest matches", text)
        self.assertIn("RESULT FAILED", text)
        # the local-file check is kept in addition (never instead of the gateway check)
        self.assertIn("local repo DB digest matches", text)

    def test_passes_when_gateway_digest_matches_the_pin(self):
        fake_get, fake_post = self._fake_stack(shadow_verify.INVENTORY)
        out = io.StringIO()
        with unittest.mock.patch.object(shadow_verify, "get", fake_get), \
                unittest.mock.patch.object(shadow_verify, "post", fake_post), \
                redirect_stdout(out):
            code = shadow_verify.main([])
        text = out.getvalue()
        self.assertEqual(code, 0, text)
        self.assertIn("PASS inventory digest matches", text)
        self.assertIn("RESULT ALL CHECKS PASSED", text)


if __name__ == "__main__":
    unittest.main()
