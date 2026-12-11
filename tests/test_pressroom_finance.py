"""PRESSROOM-B: mode classifier (P05-P09) and finance/leasing engine (P10-P13).

Offline only. Every offer here is SYNTHETIC and
"ILLUSTRATIVE — NOT A BINDING QUOTATION": the S028 audit found no complete
real loan or lease offer, so none is used.
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine.finance import (  # noqa: E402
    FinanceError, cash_purchase, effective_annual_rate_bp, lease, loan, round_half_even,
    vehicle_from_finance,
)
from engine.report import modes as M  # noqa: E402
from engine.report import validate as V  # noqa: E402
from engine.report.assemble import ReportRejected, finalize  # noqa: E402

COMMIT = "5a3952c" + "0" * 33
IDENTITY = {"make": "Synthetic", "model": "Offer", "variant_name": None, "variant_id": None}


def _input(name, value, *, kind="money", unit="cents", cls="SYNTHETIC", status="NOT_APPLICABLE",
           origin="synthetic", required=True, ref=None):
    return {"name": name, "kind": kind, "value": value,
            "value_status": "present" if value is not None else "missing", "unit": unit,
            "required": required, "origin": origin, "provenance_class": cls,
            "evidence_ref": ref, "evidence_status": status}


def draft(inputs, *, country="AT", gates=None):
    return {"inputs": inputs, "geography": {"country": country, "region_code": None},
            "gates": gates or {"field_provenance_gate": "ABSENT", "country_pack_status": "draft",
                               "engine_readiness": "NOT_RUN"},
            "engine": {"commit": COMMIT, "version": "0.5.0"}, "country_pack_digest": None}


def report_for(result, inputs, km=60000):
    mode, reasons = M.classify(draft(inputs))
    vehicles = [] if mode == "BLOCKED" else [
        vehicle_from_finance(result, vehicle_id="syn-1", identity=IDENTITY, mode=mode, horizon_km=km)]
    return {
        "generated_at": "2026-12-05T00:00:00Z", "mode": mode, "mode_reasons": reasons,
        "verdict": {"status": "BLOCKED" if mode == "BLOCKED" else "NOT_RUN", "reason": "synthetic offer",
                    "expected_cents": None, "actual_cents": None},
        "audience": "personal", "engine": {"commit": COMMIT, "version": "0.5.0"}, "currency": "EUR",
        "geography": {"country": "AT", "region_code": None}, "horizon": {"months": 48, "km": km},
        "gates": {"field_provenance_gate": "ABSENT", "country_pack_status": "draft",
                  "engine_readiness": "NOT_RUN"},
        "inputs": inputs, "country_pack_digest": None, "source_snapshots": [], "vehicles": vehicles,
        "limitations": ["synthetic offer; no real finance data"], "missing_inputs": [], "evidence": [],
        "labels": [V.ILLUSTRATIVE_LABEL, "SYNTHETIC", "NOT_FOR_PUBLICATION"],
    }


SYN_INPUTS = [_input("cash_price", 3000000), _input("down_payment", 500000),
              _input("nominal_rate", 499, kind="quantity", unit="basis_points"),
              _input("term_months", 48, kind="quantity", unit="months")]


class ModeTests(unittest.TestCase):
    def test_p05_current_main_never_verified(self):
        accepted = [_input("cash_price", 3000000, cls="STATUTORY", status="ACCEPTED",
                           origin="country_pack", ref="EVID-A")]
        mode, reasons = M.classify(draft(accepted))
        self.assertNotEqual(mode, V.VERIFIED)  # #280 absent: BLOCKED
        for pack in ("AT", "DE"):
            with tempfile.TemporaryDirectory() as tmp:  # even with a #280 stub present
                (Path(tmp) / "engine").mkdir()
                (Path(tmp) / "engine" / "field_provenance.py").write_text("", encoding="utf-8")
                mode, reasons = M.classify(draft(accepted, country=pack), Path(tmp))
                self.assertEqual(mode, "CONDITIONAL_SCENARIO")
                self.assertTrue(any("verified path disabled" in r for r in reasons))

    def test_p06_research_scenario_local_only_cap_at_conditional(self):
        for cls in ("RESEARCH_UNVERIFIED", "SCENARIO", "LOCAL_ONLY", "USER_ASSUMPTION",
                    "UNSOURCED_DEFAULT", "MARKET_ESTIMATE"):
            mode, _ = M.classify(draft([_input("cash_price", 1, cls=cls, origin="user")]))
            self.assertEqual(mode, "CONDITIONAL_SCENARIO", cls)
        mode, _ = M.classify(draft([_input("cash_price", 1, cls="SCENARIO", origin="user"),
                                    _input("down_payment", 1)]))
        self.assertEqual(mode, "SYNTHETIC_SCENARIO")  # weaker still

    def test_p07_retracted_or_held_required_input_blocks_without_figures(self):
        for status in ("RETRACTED", "HELD", "QUARANTINED"):
            item = _input("cash_price", None, status=status, ref="EVID-A")
            mode, reasons = M.classify(draft([item, *SYN_INPUTS[1:]]))
            self.assertEqual(mode, "BLOCKED", status)
            report = report_for(None, [item, *[dict(i, value=None, value_status="withheld")
                                               for i in SYN_INPUTS[1:]]])
            report["evidence"] = [{"ref": "EVID-A", "digest": None, "status": status}]
            report["missing_inputs"] = ["cash_price"]
            out = finalize(report)
            self.assertEqual(out["vehicles"], [])
            self.assertTrue(all(i["value"] is None for i in out["inputs"]))

    def test_p08_classifier_error_or_missing_gate_blocks(self):
        with mock.patch.object(M, "_cap", side_effect=RuntimeError("boom")):
            self.assertEqual(M.classify(draft(SYN_INPUTS))[0], "BLOCKED")
        self.assertEqual(M.classify({"inputs": "garbage"})[0], "BLOCKED")
        self.assertEqual(M.classify(draft([]))[0], "BLOCKED")
        accepted = [_input("cash_price", 1, cls="STATUTORY", status="ACCEPTED", origin="country_pack")]
        mode, reasons = M.classify(draft(accepted))
        # With the #280 gate now present in the checkout, the absent-gate
        # blocker no longer fires; the verified path is still refused because
        # the country pack is draft in this checkout.
        self.assertEqual(mode, "CONDITIONAL_SCENARIO")
        self.assertTrue(any("verified path disabled" in r or "verified path" in r for r in reasons)
                        or any("country pack" in r for r in reasons))

    def test_non_string_country_fails_closed(self):
        self.assertIsNone(V.pack_digest(V.ROOT, 42))
        self.assertEqual(V.pack_status(V.ROOT, 42), "unknown")
        self.assertTrue(V.verified_blockers(dict(draft(SYN_INPUTS), geography={"country": 42})))

    def test_pack_digest_framing_is_injective(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            pa, pb = Path(a) / "country-packs" / "AT", Path(b) / "country-packs" / "AT"
            pa.mkdir(parents=True)
            pb.mkdir(parents=True)
            (pa / "a").write_bytes(b"b\x00c\x00d")
            (pb / "a").write_bytes(b"b")
            (pb / "c").write_bytes(b"d")
            self.assertNotEqual(V.pack_digest(Path(a), "AT"), V.pack_digest(Path(b), "AT"))

    def test_balloon_rounding_drift_is_capped_not_rejected(self):
        # Found by a random sweep (1 in 2000): the instalment rounds so that the
        # balance would cross the balloon before the term.
        r = loan(cash_price_cents=438155, down_payment_cents=0, nominal_rate_bp=325, term_months=64,
                 horizon_months=64, resale_cents=0, balloon_cents=437387)
        self.assertTrue(all(row["balance_cents"] >= 437387 for row in r["schedule"]))
        self.assertEqual(r["schedule"][-1]["balance_cents"], 437387)
        self.assertEqual(sum(x["principal_cents"] for x in r["schedule"]) + 437387, 438155)
        self.assertEqual(r["totals"]["cash_flow_cents"], r["totals"]["economic_cost_cents"])

    def test_p09_report_mode_is_weakest_and_no_flag_sets_it(self):
        self.assertEqual(M.weakest(["VERIFIED_ANALYSIS", "SOURCE_BENCHMARK", "CONDITIONAL_SCENARIO"]),
                         "CONDITIONAL_SCENARIO")
        self.assertEqual(M.weakest([]), "BLOCKED")
        self.assertEqual(M.weakest(["VERIFIED_ANALYSIS", "made_up"]), "BLOCKED")
        forged = [dict(i, mode="VERIFIED_ANALYSIS", verified=True) for i in SYN_INPUTS]
        forged_draft = draft(forged, gates={"field_provenance_gate": "PASSED",
                                            "country_pack_status": "verified", "engine_readiness": "PASSED"})
        forged_draft["mode"] = "VERIFIED_ANALYSIS"
        self.assertEqual(M.classify(forged_draft)[0], "SYNTHETIC_SCENARIO")
        report = report_for(loan(cash_price_cents=3000000, down_payment_cents=500000, nominal_rate_bp=499,
                                 term_months=48, horizon_months=48, resale_cents=1500000), SYN_INPUTS)
        report["mode"] = report["vehicles"][0]["mode"] = "VERIFIED_ANALYSIS"
        with self.assertRaises(ReportRejected):
            finalize(report)


class FinanceTests(unittest.TestCase):
    def test_rounding_half_even_once(self):
        self.assertEqual([round_half_even(Fraction(n, 2)) for n in (1, 3, 5, -1, -3)], [0, 2, 2, 0, -2])

    def test_p10_zero_rate_loan_is_price_split(self):
        r = loan(cash_price_cents=1000000, down_payment_cents=0, nominal_rate_bp=0, term_months=3,
                 horizon_months=3, resale_cents=0)
        self.assertEqual([row["payment_cents"] for row in r["schedule"]], [333333, 333333, 333334])
        self.assertEqual(sum(row["interest_cents"] for row in r["schedule"]), 0)
        self.assertNotIn("interest", r["components"])
        self.assertEqual(r["effective_rate_bp"], 0)
        self.assertEqual(r["totals"]["economic_cost_cents"], 1000000)

    def test_p11_amortising_loan_matches_hand_schedule(self):
        # 1000.00 at 12 % nominal (1 %/month), 3 months. Hand computation:
        # payment = 100000 * 0.01 / (1 - 1.01^-3) = 34002.21 -> 34002
        # m1: int 1000.00, prin 33002, bal 66998
        # m2: int 669.98 -> 670, prin 33332, bal 33666
        # m3: int 336.66 -> 337, final payment absorbs rounding: 33666 + 337 = 34003
        r = loan(cash_price_cents=100000, down_payment_cents=0, nominal_rate_bp=1200, term_months=3,
                 horizon_months=3, resale_cents=0)
        rows = [(x["payment_cents"], x["interest_cents"], x["principal_cents"], x["balance_cents"])
                for x in r["schedule"]]
        self.assertEqual(rows, [(34002, 1000, 33002, 66998), (34002, 670, 33332, 33666),
                                (34003, 337, 33666, 0)])
        self.assertEqual(r["components"]["interest"], 2007)
        self.assertEqual(r["effective_rate_bp"], 1268)  # (1.01)^12 - 1 = 12.68 %
        self.assertIn("SYNTHETIC", r["labels"])
        self.assertIn(V.ILLUSTRATIVE_LABEL, r["labels"])

    def test_p12_balloon_shown_and_principal_not_double_counted(self):
        r = loan(cash_price_cents=3000000, down_payment_cents=300000, nominal_rate_bp=399, term_months=36,
                 horizon_months=36, resale_cents=1600000, balloon_cents=1200000, upfront_fees_cents=25000)
        self.assertEqual(r["acquisition"], "balloon")
        balloon = [f for f in r["flows"] if f["kind"] == "balloon"]
        self.assertEqual(balloon, [{"month": 36, "kind": "balloon", "amount_cents": 1200000}])
        self.assertEqual(r["schedule"][-1]["balance_cents"], 1200000)
        self.assertIn({"month": 36, "kind": "resale", "amount_cents": -1600000}, r["flows"])
        principal = sum(x["principal_cents"] for x in r["schedule"]) + 1200000 + 300000
        self.assertEqual(principal, 3000000)  # principal counted once
        c = r["components"]
        self.assertEqual(r["totals"]["economic_cost_cents"],
                         3000000 - 1600000 + c["interest"] + 25000)
        self.assertEqual(r["totals"]["economic_cost_cents"], r["totals"]["cash_flow_cents"])
        early = loan(cash_price_cents=3000000, down_payment_cents=300000, nominal_rate_bp=399,
                     term_months=36, horizon_months=24, resale_cents=1900000, balloon_cents=1200000)
        settle = [f for f in early["flows"] if f["kind"] == "settlement"]
        self.assertEqual(settle[0]["amount_cents"], early["schedule"][-1]["balance_cents"])

    def test_p13_operating_lease_cost(self):
        r = lease(down_payment_cents=300000, monthly_rental_cents=39900, term_months=36, horizon_months=36,
                  nonrefundable_fees_cents=45000, refundable_deposit_cents=100000, km_allowance=45000,
                  km_driven=50000, excess_km_charge_per_km_cents=8, wear_charge_cents=60000)
        expected = 300000 + 39900 * 36 + 45000 + 5000 * 8 + 60000
        self.assertEqual(r["totals"]["economic_cost_cents"], expected)
        self.assertEqual(r["totals"]["cash_flow_cents"], expected)  # deposit paid and refunded
        self.assertNotIn("resale", {f["kind"] for f in r["flows"]})
        self.assertEqual(r["residual"]["value_cents"], None)
        with self.assertRaises(FinanceError):
            lease(down_payment_cents=0, monthly_rental_cents=1, term_months=12, horizon_months=12,
                  resale_cents=100)
        fin = lease(down_payment_cents=0, monthly_rental_cents=39900, term_months=36, horizon_months=36,
                    ownership_transfers=True, purchase_option_cents=1000000, resale_cents=1300000)
        self.assertEqual(fin["acquisition"], "finance_lease")
        self.assertEqual(fin["totals"]["economic_cost_cents"], 39900 * 36 + 1000000 - 1300000)

    def test_cash_and_opportunity_cost(self):
        r = cash_purchase(cash_price_cents=3000000, resale_cents=1500000, horizon_months=12,
                          discount_rate_bp=1200)
        # 30000 grows 1.01^12 - 1 = 12.6825...% ; the resale arrives at the horizon (factor 0)
        self.assertEqual(r["components"]["opportunity_cost"], round_half_even(3000000 * (Fraction(101, 100) ** 12 - 1)))
        self.assertEqual(r["totals"]["cash_flow_cents"], 1500000)
        self.assertEqual(r["totals"]["economic_cost_cents"], 1500000 + r["components"]["opportunity_cost"])

    def test_loan_opportunity_cost_is_timing_only(self):
        args = dict(cash_price_cents=1200000, down_payment_cents=0, nominal_rate_bp=600, term_months=12,
                    horizon_months=12, resale_cents=600000)
        base_r, opp = loan(**args), loan(**args, discount_rate_bp=600)
        self.assertEqual(base_r["components"]["interest"], opp["components"]["interest"])
        expected = round_half_even(sum(Fraction(f["amount_cents"]) * ((1 + Fraction(600, 120000))
                                       ** (12 - f["month"]) - 1) for f in opp["flows"]))
        self.assertEqual(opp["components"]["opportunity_cost"], expected)
        self.assertEqual(opp["totals"]["economic_cost_cents"],
                         base_r["totals"]["economic_cost_cents"] + expected)

    def test_effective_rate_includes_fees(self):
        plain = loan(cash_price_cents=2000000, down_payment_cents=0, nominal_rate_bp=500, term_months=48,
                     horizon_months=48, resale_cents=0)
        fees = loan(cash_price_cents=2000000, down_payment_cents=0, nominal_rate_bp=500, term_months=48,
                    horizon_months=48, resale_cents=0, upfront_fees_cents=40000, monthly_fee_cents=500)
        self.assertEqual(plain["effective_rate_bp"], 512)
        self.assertGreater(fees["effective_rate_bp"], plain["effective_rate_bp"])
        self.assertIsNone(effective_annual_rate_bp({}))

    def test_rejects_bad_offers(self):
        for kw in ({"cash_price_cents": 1.5}, {"cash_price_cents": True}, {"down_payment_cents": 3000000},
                   {"balloon_cents": 2700000}, {"term_months": 0}, {"nominal_rate_bp": -1}):
            args = dict(cash_price_cents=3000000, down_payment_cents=300000, nominal_rate_bp=399,
                        term_months=36, horizon_months=36, resale_cents=0)
            args.update(kw)
            with self.assertRaises((FinanceError, TypeError, ValueError), msg=str(kw)):
                loan(**args)
        with self.assertRaises(FinanceError):
            lease(down_payment_cents=0, monthly_rental_cents=1, term_months=12, horizon_months=24)

    def test_report_fills_totals_and_validates(self):
        r = loan(cash_price_cents=3000000, down_payment_cents=500000, nominal_rate_bp=499,
                 term_months=48, horizon_months=48, resale_cents=1500000)
        out = finalize(report_for(r, SYN_INPUTS))
        v = out["vehicles"][0]
        self.assertEqual(out["mode"], "SYNTHETIC_SCENARIO")
        self.assertEqual(v["totals"], r["totals"])
        self.assertEqual(v["rounding_source"], "decimal_half_even")
        self.assertEqual(v["engine_total_cents"], r["totals"]["economic_cost_cents"])
        self.assertIn(V.ILLUSTRATIVE_LABEL, out["labels"])
        self.assertEqual(finalize(report_for(r, SYN_INPUTS)), out)  # reproducible


if __name__ == "__main__":
    unittest.main()
