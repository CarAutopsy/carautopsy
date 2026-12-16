"""DACH-012 live ledger service tests (real adapter + real Python engine).

Builds the LiveLedger index from the vendored snapshot and exercises the
same calculate() path the HTTP API serves. Engine subprocess calls are kept
to a small subset here; the full 148-pair HTTP acceptance sweep lives in
scripts/dach012_acceptance_check.py.
"""
import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT, ROOT / "scripts", ROOT / "apps" / "api"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import live_ledger_service as svc  # noqa: E402

SNAPSHOT = ROOT / "apps" / "api" / "live_ledger" / "snapshot"


def _cents(value):
    return svc._cents(value)


class LiveLedgerIndexTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger = svc.LiveLedger(SNAPSHOT, ROOT)
        cls.r1 = {r["key"]: r for r in (
            json.loads(line) for line in (
                SNAPSHOT / "data/research/price_atlas/dach010_r1/adapter_results.jsonl"
            ).read_text(encoding="utf-8").splitlines() if line.strip())}

    def _first(self, **criteria):
        for pair in self.ledger.pairs:
            if all(pair.get(k) == v for k, v in criteria.items()):
                return pair
        self.fail(f"no pair matching {criteria}")

    def test_population_reconciles_612(self):
        counts = self.ledger.counts
        self.assertEqual(counts["pairs"], 612)
        self.assertEqual((counts["AT"], counts["DE"]), (416, 196))
        self.assertEqual(counts["unique_ca_ids"], 416)
        self.assertEqual(counts["operating_candidates"], 148)
        self.assertEqual((counts["operating_AT"], counts["operating_DE"]), (92, 56))
        self.assertEqual(self.ledger.ledger_head,
                         "443fed8fe8f33d35cfe00a02967b704bb8eab41e")

    def test_pairs_are_sanitised(self):
        payload = self.ledger.list_pairs({})
        self.assertEqual(payload["counts"]["pairs"], 612)
        self.assertEqual(payload["counts"]["groups_unique_ca_ids"], 416)
        self.assertTrue(all(p["publishable"] is False for p in payload["pairs"]))
        blob = json.dumps(payload["pairs"])
        self.assertNotIn("http://", blob)
        self.assertNotIn("https://", blob)
        self.assertNotIn(str(SNAPSHOT), blob)
        self.assertNotIn("spec_provenance", blob)
        self.assertNotIn("source_url", blob)
        allowed = {"key", "market", "config_id", "ca_id", "make", "model", "variant",
                   "commercial_version", "powertrain", "drivetrain", "battery_kwh",
                   "battery_basis", "price_eur", "price_date", "price_date_precision",
                   "price_origin", "source_market", "historical", "cohort",
                   "operating_available", "ownership_availability", "consumption_basis",
                   "consumption_evidence_quality", "missing_fields", "publishable"}
        for pair in payload["pairs"]:
            self.assertEqual(set(pair), allowed)

    def test_market_filter_counts(self):
        de = self.ledger.list_pairs({"market": "DE"})
        self.assertEqual(de["counts"]["pairs"], 196)
        self.assertEqual(de["counts"]["DE"], 196)
        with self.assertRaises(svc.ApiError):
            self.ledger.list_pairs({"market": "FR"})

    def test_measured_operating_matches_r1(self):
        pair = self._first(market="AT", consumption_basis="measured_real_world",
                           operating_available=True)
        self.assertEqual(pair["source_market"], "AT")
        status, payload = self.ledger.calculate({
            "config_id": pair["config_id"], "ca_id": pair["ca_id"],
            "market": "AT", "mode": "operating"})
        self.assertEqual(status, 200)
        self.assertEqual(payload["status"], "OK")
        self.assertEqual(_cents(payload["operating"]["total_eur"]),
                         int(self.r1[pair["key"]]["total_cents"]))
        self.assertEqual(payload["consumption"]["basis"], "measured_real_world")
        self.assertTrue(payload["operating"]["country_pack"].startswith("AT@"))
        self.assertIs(payload["publishable"], False)

    def test_wltp_fallback_operating_matches_r1(self):
        pair = self._first(market="DE", consumption_basis="wltp_combined_fallback",
                           operating_available=True)
        status, payload = self.ledger.calculate({
            "config_id": pair["config_id"], "ca_id": pair["ca_id"],
            "market": "DE", "mode": "operating"})
        self.assertEqual(status, 200)
        self.assertEqual(_cents(payload["operating"]["total_eur"]),
                         int(self.r1[pair["key"]]["total_cents"]))
        self.assertTrue(payload["operating"]["country_pack"].startswith("DE@"))

    def test_at_foreign_price_blocked_then_customer_price(self):
        pair = self._first(market="AT", ownership_availability=
                           "customer_acquisition_price_required")
        base = {"config_id": pair["config_id"], "ca_id": pair["ca_id"],
                "market": "AT", "mode": "ownership"}
        status, payload = self.ledger.calculate(base)
        self.assertEqual((status, payload["status"], payload["code"]),
                         (200, "BLOCKED", "CUSTOMER_ACQUISITION_PRICE_REQUIRED"))
        status, payload = self.ledger.calculate(
            {**base, "customer_acquisition_price_eur": 40000.0})
        self.assertEqual(payload["status"], "OK")
        self.assertEqual(payload["ownership"]["acquisition_basis"],
                         "customer_acquisition_price")

    def test_de_missing_resale_blocked_and_scenario_labelled(self):
        pair = self._first(market="DE", ownership_availability=
                           "customer_resale_value_required")
        base = {"config_id": pair["config_id"], "ca_id": pair["ca_id"],
                "market": "DE", "mode": "ownership"}
        status, payload = self.ledger.calculate(base)
        self.assertEqual((status, payload["status"], payload["code"]),
                         (200, "BLOCKED", "RESIDUAL_VALUE_REQUIRED"))
        status, payload = self.ledger.calculate({**base, "residual_scenario_pct": 40})
        self.assertEqual(payload["status"], "OK")
        self.assertTrue(payload["ownership"]["hypothetical_scenario"])
        self.assertEqual(payload["ownership"]["depreciation_method"],
                         "user_resale_hypothetical_scenario")
        self.assertEqual(payload["ownership"]["one_off_tax_eur"], 0.0)
        status, payload = self.ledger.calculate(
            {**base, "customer_resale_value_eur": 20000.0})
        self.assertEqual(payload["ownership"]["resale_basis"], "customer_resale_value")

    def test_de_historical_requires_customer_acquisition(self):
        pair = self._first(market="DE", historical=True, operating_available=True)
        base = {"config_id": pair["config_id"], "ca_id": pair["ca_id"],
                "market": "DE", "mode": "ownership"}
        status, payload = self.ledger.calculate(base)
        self.assertEqual(payload["code"], "CUSTOMER_ACQUISITION_PRICE_REQUIRED")
        status, payload = self.ledger.calculate({
            **base, "customer_acquisition_price_eur": float(pair["price_eur"]),
            "customer_resale_value_eur": 15000.0})
        self.assertEqual(payload["status"], "OK")
        self.assertEqual(payload["ownership"]["acquisition_basis"],
                         "customer_acquisition_price")

    def test_non_selected_pair_refused(self):
        pair = self._first(operating_available=False)
        with self.assertRaises(svc.ApiError) as ctx:
            self.ledger.calculate({"config_id": pair["config_id"], "ca_id": pair["ca_id"],
                                   "market": pair["market"], "mode": "operating"})
        self.assertEqual(ctx.exception.code, "CALCULATION_NOT_AVAILABLE")

    def test_invalid_inputs_refused(self):
        pair = self._first(market="AT", operating_available=True)
        base = {"config_id": pair["config_id"], "ca_id": pair["ca_id"],
                "market": "AT", "mode": "operating"}
        cases = [
            ({**base, "annual_km": True}, "INVALID_NUMERIC"),
            ({**base, "annual_km": -1}, "INVALID_NUMERIC"),
            ({**base, "annual_km": float("nan")}, "INVALID_NUMERIC"),
            ({**base, "electricity_tariff_eur_kwh": float("inf")}, "INVALID_NUMERIC"),
            ({**base, "years": 2.5}, "INVALID_NUMERIC"),
            ({**base, "ownership_start": "2026-13-40"}, "INVALID_DATE"),
            ({**base, "market": "FR"}, "UNSUPPORTED_MARKET"),
            ({**base, "consumption_wh_km": 180}, "UNKNOWN_FIELD"),
            ({**base, "config_id": "no.such"}, "IDENTITY_NOT_FOUND"),
            ({**base, "ca_id": "ca.wrong"}, "IDENTITY_MISMATCH"),
        ]
        for payload, code in cases:
            with self.subTest(code=code, payload={k: payload.get(k) for k in
                                                  ("annual_km", "years", "market")}):
                with self.assertRaises(svc.ApiError) as ctx:
                    self.ledger.calculate(copy.deepcopy(payload))
                self.assertEqual(ctx.exception.code, code)

    def test_deterministic_operating_replay(self):
        pair = self._first(market="DE", operating_available=True)
        payload_req = {"config_id": pair["config_id"], "ca_id": pair["ca_id"],
                       "market": "DE", "mode": "operating"}
        first = self.ledger.calculate(copy.deepcopy(payload_req))
        second = self.ledger.calculate(copy.deepcopy(payload_req))
        self.assertEqual(json.dumps(first, sort_keys=True),
                         json.dumps(second, sort_keys=True))


if __name__ == "__main__":
    unittest.main()
