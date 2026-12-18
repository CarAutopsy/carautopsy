"""Regression tests for the isolated FIRST TEN Austrian BEV demo adapter."""
import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import first_ten_demo as demo  # noqa: E402

TESLA_LR_AWD = "tesla.model-y.juniper.long-range-awd.my2025.bev"


def request(**overrides):
    payload = {
        "canonical_id": TESLA_LR_AWD,
        "market": "AT",
        "annual_km": 15000,
        "ownership_years": 5,
        "electricity_price_eur_kwh": 0.30,
    }
    payload.update(overrides)
    return payload


class FirstTenDemoTests(unittest.TestCase):
    def test_valid_request_uses_engine_outputs(self):
        result = demo.evaluate_request(request())
        self.assertTrue(result["demo_only"])
        self.assertEqual(result["calculation_status"], "OK")
        self.assertEqual(result["canonical_id"], TESLA_LR_AWD)
        self.assertEqual(result["market"], "AT")
        self.assertEqual(result["operating_cost_total"], 14913.6)
        self.assertEqual(result["ownership_cost_total"], 69903.6)
        self.assertEqual(result["monthly_cost"], 248.56)
        self.assertEqual(result["cost_per_km"], 0.2)
        self.assertEqual(result["missing_fields"], [])
        self.assertEqual(result["cost_breakdown"]["operating"]["total"], 14913.6)
        self.assertEqual(result["cost_breakdown"]["operating"]["motor_tax"], 4194.6)
        self.assertEqual(result["cost_breakdown"]["ownership"]["purchase_price"], 54990.0)
        self.assertEqual(result["input_provenance"]["annual_km"]["provenance"], "USER_OVERRIDE")
        self.assertEqual(result["input_provenance"]["electricity_price_eur_kwh"]["provenance"], "USER_OVERRIDE")
        self.assertEqual(result["input_provenance"]["purchase_price_eur"]["provenance"], "LEDGER_AT_OFFER")
        self.assertEqual(result["input_provenance"]["consumption_kwh_100km"]["provenance"], "LEDGER")
        self.assertTrue(any(w.startswith("DEMO_ONLY") for w in result["warnings"]))

    def test_explicit_overrides_are_labeled_and_used(self):
        baseline = demo.evaluate_request(request())
        overridden = demo.evaluate_request(request(
            consumption_kwh_100km=20.0,
            purchase_price_eur=60000.0,
        ))
        self.assertEqual(overridden["calculation_status"], "OK")
        self.assertEqual(overridden["input_provenance"]["consumption_kwh_100km"]["provenance"], "USER_OVERRIDE")
        self.assertEqual(overridden["input_provenance"]["purchase_price_eur"]["provenance"], "USER_OVERRIDE")
        self.assertGreater(overridden["operating_cost_total"], baseline["operating_cost_total"])
        self.assertEqual(overridden["cost_breakdown"]["ownership"]["purchase_price"], 60000.0)
        self.assertEqual(
            overridden["ownership_cost_total"],
            round(60000.0 + overridden["operating_cost_total"], 2),
        )

    def test_missing_fields_block_calculation(self):
        result = demo.evaluate_request(request(
            canonical_id="tesla.model-y.juniper.long-range-rwd.bev",
        ))
        self.assertEqual(result["calculation_status"], "BLOCKED")
        self.assertIsNone(result["operating_cost_total"])
        self.assertIsNone(result["ownership_cost_total"])
        self.assertIsNone(result["monthly_cost"])
        self.assertIsNone(result["cost_per_km"])
        self.assertIn("dimensions.max_permissible_mass_kg", result["missing_fields"])
        self.assertTrue(any("QUARANTINED" in w for w in result["warnings"]))
        self.assertTrue(any("NOT_AT_READY" in w for w in result["warnings"]))

    def test_missing_purchase_price_returns_operating_only(self):
        inventory = copy.deepcopy(demo._default_inventory())
        for cfg in inventory["configurations"]:
            if cfg.get("config_id") == TESLA_LR_AWD:
                cfg["market_observations"] = [
                    o for o in cfg.get("market_observations", [])
                    if str(o.get("market") or "").upper() != "AT"
                ]
                break
        result = demo.evaluate_request(request(), inventory=inventory)
        self.assertEqual(result["calculation_status"], "PARTIAL")
        self.assertIsNotNone(result["operating_cost_total"])
        self.assertIsNone(result["ownership_cost_total"])
        self.assertIn("purchase_price_eur", result["missing_fields"])
        self.assertTrue(any("OWNERSHIP_UNAVAILABLE" in w for w in result["warnings"]))

    def test_invalid_canonical_id_is_rejected(self):
        result = demo.evaluate_request(request(canonical_id="does.not.exist.bev"))
        self.assertEqual(result["calculation_status"], "BLOCKED")
        self.assertIsNone(result["operating_cost_total"])
        self.assertIsNone(result["ownership_cost_total"])
        self.assertTrue(any("UNKNOWN_CANONICAL_ID" in w for w in result["warnings"]))

    def test_prohibited_market_substitution_is_rejected(self):
        for market in ("DE", "GB", ""):
            with self.subTest(market=market):
                result = demo.evaluate_request(request(market=market))
                self.assertEqual(result["calculation_status"], "BLOCKED")
                self.assertIsNone(result["operating_cost_total"])
                self.assertIsNone(result["ownership_cost_total"])
                self.assertIsNone(result["monthly_cost"])
                self.assertIsNone(result["cost_per_km"])
                self.assertTrue(result["warnings"])
                self.assertTrue(
                    any("PROHIBITED_MARKET_SUBSTITUTION" in w or "INVALID_MARKET" in w
                        for w in result["warnings"])
                )

    def test_invalid_inputs_are_rejected(self):
        for overrides in (
            {"annual_km": 0},
            {"annual_km": -100},
            {"ownership_years": 2.5},
            {"electricity_price_eur_kwh": -0.1},
            {"consumption_kwh_100km": 0},
            {"purchase_price_eur": -1},
        ):
            with self.subTest(overrides=overrides):
                result = demo.evaluate_request(request(**overrides))
                self.assertEqual(result["calculation_status"], "BLOCKED")
                self.assertIsNone(result["operating_cost_total"])
                self.assertIsNone(result["ownership_cost_total"])
                self.assertTrue(any("INVALID_INPUT" in w for w in result["warnings"]))

    def test_cli_reads_json_from_stdin(self):
        import io
        from contextlib import redirect_stdout

        stream = io.StringIO()
        original = sys.stdin
        try:
            sys.stdin = io.StringIO(json.dumps(request()))
            with redirect_stdout(stream):
                code = demo.main()
        finally:
            sys.stdin = original
        self.assertEqual(code, 0)
        payload = json.loads(stream.getvalue())
        self.assertEqual(payload["calculation_status"], "OK")
        self.assertTrue(payload["demo_only"])


if __name__ == "__main__":
    unittest.main()
