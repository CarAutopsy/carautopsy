"""PRESSROOM-A: report-result schema, validator and assembler (P01-P04 plus mode gates).

Offline, synthetic data only.
"""
from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine.report import validate as V  # noqa: E402
from engine.report.assemble import (  # noqa: E402
    ReportRejected,
    cost_per_100km_cents,
    euros_to_cents,
    finalize,
    vehicle_from_tco,
)

LABEL = V.ILLUSTRATIVE_LABEL
COMMIT = "5a3952c" + "0" * 33

TCO_RESULT = {  # synthetic calculate_tco-shaped output (float euros, 2 dp)
    "variant_id": "SYN-0001", "make": "Synthetic", "model": "Example", "variant_name": "Test 1",
    "nova_eur": 0.0, "motor_tax_horizon_eur": 0.0, "energy_5y_eur": 3557.25,
    "maintenance_5y_eur": 1872.33, "insurance_5y_eur": 3229.95, "tyres_5y_eur": 749.1,
    "inspection_5y_eur": 0.0, "total_5y_eur": 9408.63,
}


def _input(name, value=1, *, required=True, cls="SYNTHETIC", status="NOT_APPLICABLE", origin="synthetic",
           kind="quantity", unit=None, value_status=None):
    if unit is None:
        unit = {"money": "cents", "quantity": "km"}.get(kind)
    if value_status is None:
        value_status = "present" if value is not None else "missing"
    return {"name": name, "kind": kind, "value": value, "value_status": value_status, "unit": unit,
            "required": required, "origin": origin, "provenance_class": cls,
            "evidence_ref": None, "evidence_status": status}


def base(mode="SYNTHETIC_SCENARIO", km=75000, **vehicle_kw):
    vehicles = []
    if mode != "BLOCKED":
        vehicles = [vehicle_from_tco(TCO_RESULT, vehicle_id="v1", mode=mode, horizon_km=km, **vehicle_kw)]
    return {
        "generated_at": "2026-12-05T00:00:00Z",
        "mode": mode,
        "mode_reasons": ["synthetic test fixture"],
        "verdict": {"status": "BLOCKED" if mode == "BLOCKED" else "NOT_RUN",
                    "reason": "unit test", "expected_cents": None, "actual_cents": None},
        "audience": "personal",
        "engine": {"commit": COMMIT, "version": "0.5.0"},
        "currency": "EUR",
        "geography": {"country": "AT", "region_code": None},
        "horizon": {"months": 60, "km": km},
        "gates": {"field_provenance_gate": "ABSENT", "country_pack_status": "draft",
                  "engine_readiness": "NOT_RUN"},
        "inputs": [_input("annual_km", None if mode == "BLOCKED" else 15000,
                          value_status="withheld" if mode == "BLOCKED" else None,
                          **({"cls": "SOURCE_PUBLISHED", "origin": "source_benchmark"}
                             if mode == "SOURCE_BENCHMARK" else
                             {"cls": "USER_ASSUMPTION", "origin": "user"}
                             if mode == "CONDITIONAL_SCENARIO" else {}))],
        "country_pack_digest": None,
        "source_snapshots": [{"ref": "OEAMTC-2026-03-ROW-02", "snapshot_date": "2026-03-01"}]
        if mode == "SOURCE_BENCHMARK" else [],
        "vehicles": vehicles,
        "limitations": ["synthetic"],
        "missing_inputs": [],
        "evidence": [],
        "labels": [LABEL, "SYNTHETIC", "NOT_FOR_PUBLICATION"],
    }


BENCH = {"source_ref": "OEAMTC-2026-03-ROW-02", "source_date": "2026-03-01",
         "verdict": {"status": "PASS", "reason": "reconciled", "expected_cents": 4125312,
                     "actual_cents": 4125312}}


def rehash(report):
    """Re-seal a mutated report so only the rule under test fails."""
    report["input_sha256"] = V.input_hash(report["inputs"])
    report["content_sha256"] = V.content_hash(report)
    report["report_id"] = V.report_id_for(report["content_sha256"])
    return report


class SchemaTests(unittest.TestCase):
    def test_schema_file_is_valid_json_and_closed(self):
        schema = V.load_schema()
        self.assertFalse(schema["additionalProperties"])
        self.assertIn("unsupported keywords", V.schema_errors({}, {"type": "object", "foo": 1})[0])

    def test_p01_synthetic_report_validates(self):
        report = finalize(base())
        self.assertEqual(V.validate_report(report), [])
        self.assertEqual(report["ignition_mode"], "SYNTHETIC")

    def test_p01_unknown_keys_rejected(self):
        report = finalize(base())
        report["extra"] = 1
        self.assertTrue(any("unknown key 'extra'" in e for e in V.validate_report(report)))
        report = finalize(base())
        report["vehicles"][0]["totals"]["sneaky"] = 1
        self.assertTrue(any("unknown key 'sneaky'" in e for e in V.validate_report(rehash(report))))

    def test_money_must_be_integer_cents(self):
        for bad in (12.5, "1250", True):
            report = finalize(base())
            report["vehicles"][0]["engine_total_cents"] = bad
            self.assertTrue(V.validate_report(rehash(report)), bad)

    def test_currency_and_types(self):
        report = finalize(base())
        report["currency"] = "eur"
        self.assertTrue(V.validate_report(rehash(report)))


class HashTests(unittest.TestCase):
    def test_p02_canonical_bytes_stable_and_id_embeds_hash(self):
        a, b = finalize(base()), finalize(copy.deepcopy(base()))
        self.assertEqual(V.canonical_bytes(a), V.canonical_bytes(b))
        self.assertEqual(a["report_id"], "PRESSROOM-" + a["content_sha256"][:16])

    def test_p02_tamper_detected(self):
        report = finalize(base())
        report["vehicles"][0]["engine_total_cents"] += 1
        errors = V.validate_report(report)
        self.assertIn("content_sha256 does not match the canonical bytes", errors)
        report = finalize(base())
        report["inputs"][0]["value"] = 20000
        report["content_sha256"] = V.content_hash(report)
        report["report_id"] = V.report_id_for(report["content_sha256"])
        self.assertIn("input_sha256 does not match the inputs", V.validate_report(report))


class MoneyTests(unittest.TestCase):
    def test_p03_float_to_cents_once(self):
        self.assertEqual(euros_to_cents(749.1), 74910)
        self.assertEqual(euros_to_cents(0.3), 30)
        self.assertEqual(euros_to_cents(9408.63), 940863)
        for bad in (1.005, float("nan"), float("inf"), True, "x", [1]):
            with self.assertRaises(ValueError, msg=bad):
                euros_to_cents(bad)

    def test_p03_rounding_source_recorded_and_total_not_rederived(self):
        vehicle = finalize(base())["vehicles"][0]
        self.assertEqual(vehicle["rounding_source"], "engine_float_2dp")
        self.assertEqual(vehicle["engine_total_cents"], 940863)
        self.assertIsNone(vehicle["totals"]["cash_flow_cents"])
        self.assertIsNone(vehicle["totals"]["economic_cost_cents"])

    def test_p04_zero_distance_gives_null(self):
        self.assertIsNone(cost_per_100km_cents(940863, 0))
        report = finalize(base(km=0))
        self.assertIsNone(report["vehicles"][0]["cost_per_100km_cents"])
        report["vehicles"][0]["cost_per_100km_cents"] = 0
        self.assertTrue(any("null at zero km" in e for e in V.validate_report(rehash(report))))

    def test_p04_missing_input_listed_not_defaulted(self):
        report = base(mode="BLOCKED")
        report["inputs"].append(_input("energy_tariff", None, kind="money"))
        with self.assertRaises(ReportRejected) as ctx:
            finalize(report)
        self.assertTrue(any("missing_inputs must list" in e for e in ctx.exception.errors))
        report["missing_inputs"] = ["energy_tariff"]
        self.assertEqual(V.validate_report(finalize(report)), [])

    def test_missing_required_input_forces_blocked(self):
        report = base()
        report["inputs"].append(_input("energy_tariff", None, kind="money"))
        report["missing_inputs"] = ["energy_tariff"]
        with self.assertRaises(ReportRejected) as ctx:
            finalize(report)
        self.assertTrue(any("mode must be BLOCKED" in e for e in ctx.exception.errors))


class ModeTests(unittest.TestCase):
    def test_source_benchmark(self):
        report = finalize(base(mode="SOURCE_BENCHMARK", benchmark=BENCH))
        self.assertEqual(report["ignition_mode"], "SOURCE_BENCHMARK")
        with self.assertRaises(ReportRejected):
            finalize(base(mode="SOURCE_BENCHMARK"))  # benchmark block required

    def test_conditional_scenario(self):
        report = base(mode="CONDITIONAL_SCENARIO")
        report["inputs"] = [_input("annual_km", 15000, cls="USER_ASSUMPTION", origin="user")]
        report["labels"] = [LABEL]
        self.assertEqual(finalize(report)["ignition_mode"], "CONDITIONAL")

    def test_blocked_has_no_figures(self):
        report = finalize(base(mode="BLOCKED"))
        self.assertIsNone(report["ignition_mode"])
        report["vehicles"] = [vehicle_from_tco(TCO_RESULT, vehicle_id="v1", mode="SYNTHETIC_SCENARIO",
                                               horizon_km=75000)]
        self.assertTrue(any("must not contain vehicle figures" in e
                            for e in V.validate_report(rehash(report))))
        report = base(mode="BLOCKED")
        report["verdict"]["actual_cents"] = 1
        with self.assertRaises(ReportRejected):
            finalize(report)

    def test_p07_retracted_required_input_blocks(self):
        report = base(mode="CONDITIONAL_SCENARIO")
        report["inputs"] = [_input("list_price", 3000000, cls="MARKET_ESTIMATE", status="RETRACTED",
                                   origin="catalogue", kind="money")]
        with self.assertRaises(ReportRejected) as ctx:
            finalize(report)
        self.assertTrue(any("RETRACTED" in e for e in ctx.exception.errors))

    def test_p09_report_mode_is_weakest_vehicle_mode(self):
        report = base(mode="SOURCE_BENCHMARK", benchmark=BENCH)
        report["vehicles"].append(vehicle_from_tco(TCO_RESULT, vehicle_id="v2",
                                                   mode="SYNTHETIC_SCENARIO", horizon_km=75000))
        with self.assertRaises(ReportRejected) as ctx:
            finalize(report)
        self.assertTrue(any("weakest" in e for e in ctx.exception.errors))
        report["mode"] = "SYNTHETIC_SCENARIO"
        self.assertEqual(finalize(report)["mode"], "SYNTHETIC_SCENARIO")

    def test_ignition_mode_cannot_be_overridden(self):
        report = finalize(base())
        report["ignition_mode"] = "VERIFIED"
        self.assertIn("ignition_mode does not follow the #282 mapping", V.validate_report(rehash(report)))


class VerifiedGateTests(unittest.TestCase):
    """VERIFIED_ANALYSIS is unreachable on current main (P05, P08)."""

    def verified(self):
        report = base(mode="VERIFIED_ANALYSIS")
        report["gates"] = {"field_provenance_gate": "PASSED", "country_pack_status": "verified",
                           "engine_readiness": "PASSED"}
        report["inputs"] = [_input("annual_km", 15000, cls="STATUTORY", status="ACCEPTED",
                                   origin="country_pack")]
        report["labels"] = []
        return report

    def test_p05_verified_refused_on_current_main(self):
        with self.assertRaises(ReportRejected) as ctx:
            finalize(self.verified())
        text = " ".join(ctx.exception.errors)
        self.assertIn("verified path disabled", text)
        self.assertIn("field_provenance_gate_absent", text)
        self.assertIn("country pack AT is not verified", text)

    def test_current_packs_are_draft(self):
        self.assertEqual(V.pack_status(V.ROOT, "AT"), "draft")
        self.assertEqual(V.pack_status(V.ROOT, "DE"), "draft")
        self.assertEqual(V.pack_status(V.ROOT, "../x"), "unknown")

    def test_each_gate_is_checked_even_if_path_enabled(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "engine").mkdir()
            (root / "engine" / "field_provenance.py").write_text("", encoding="utf-8")
            (root / "country-packs" / "AT").mkdir(parents=True)
            (root / "country-packs" / "AT" / "manifest.yaml").write_text("status: verified\n", encoding="utf-8")
            good = self.verified()
            good["country_pack_digest"] = V.pack_digest(root, "AT")
            good = rehash(good)
            with mock.patch.object(V, "VERIFIED_PATH_ENABLED", True):
                self.assertTrue(V.verified_blockers(good, root))  # flag alone is not enough
            with mock.patch.object(V, "VERIFIED_PATH_ENABLED", True), \
                    mock.patch.object(V, "FIELD_PROVENANCE_GATE", lambda *a: True), \
                    mock.patch.object(V, "checkout_commit", lambda *a: COMMIT):
                self.assertEqual(V.verified_blockers(good, root), [])
                for key, value in (("country_pack_digest", "f" * 64), ("country_pack_digest", None),
                                   ("inputs", [])):
                    bad = copy.deepcopy(good)
                    bad[key] = value
                    self.assertTrue(V.verified_blockers(bad, root), key)
                bad = copy.deepcopy(good)
                bad["engine"]["commit"] = "1" * 40
                self.assertTrue(V.verified_blockers(bad, root))
                for path, value in ((("gates", "field_provenance_gate"), "ABSENT"),
                                    (("gates", "country_pack_status"), "draft"),
                                    (("gates", "engine_readiness"), "NOT_RUN")):
                    bad = copy.deepcopy(good)
                    bad[path[0]][path[1]] = value
                    self.assertTrue(V.verified_blockers(bad, root), path)
                for cls in sorted(V.NON_VERIFIABLE_CLASSES):
                    bad = copy.deepcopy(good)
                    bad["inputs"][0]["provenance_class"] = cls
                    self.assertTrue(V.verified_blockers(bad, root), cls)
                bad = copy.deepcopy(good)
                bad["inputs"][0]["evidence_status"] = "UNVERIFIED"
                self.assertTrue(V.verified_blockers(bad, root))
                (root / "engine" / "field_provenance.py").unlink()
                self.assertTrue(V.verified_blockers(good, root))

    def test_verified_vehicle_inside_weaker_report_refused(self):
        report = base(mode="SYNTHETIC_SCENARIO")
        report["vehicles"][0]["mode"] = "VERIFIED_ANALYSIS"
        with self.assertRaises(ReportRejected) as ctx:
            finalize(report)
        self.assertTrue(any("VERIFIED_ANALYSIS refused" in e for e in ctx.exception.errors))

    def test_p08_validator_fault_fails_closed(self):
        report = finalize(base())
        with mock.patch.object(V, "rule_errors", side_effect=RuntimeError("boom")):
            self.assertEqual(V.validate_report(report)[0][:16], "validator error:")
            with self.assertRaises(ReportRejected):
                finalize(base())


class LabelTests(unittest.TestCase):
    def test_illustrative_label_required_for_every_unverified_mode(self):
        for mode in ("SYNTHETIC_SCENARIO", "SOURCE_BENCHMARK", "CONDITIONAL_SCENARIO", "BLOCKED"):
            report = base(mode=mode, **({"benchmark": BENCH} if mode == "SOURCE_BENCHMARK" else {}))
            report["labels"] = ["SYNTHETIC", "NOT_FOR_PUBLICATION"]
            with self.assertRaises(ReportRejected, msg=mode) as ctx:
                finalize(report)
            self.assertTrue(any("NOT A BINDING QUOTATION" in e for e in ctx.exception.errors))

    def test_label_text_is_exact(self):
        self.assertEqual(LABEL, "ILLUSTRATIVE — NOT A BINDING QUOTATION")
        report = finalize(base())
        report["labels"] = ["ILLUSTRATIVE - NOT A BINDING QUOTATION", "SYNTHETIC", "NOT_FOR_PUBLICATION"]
        self.assertTrue(V.validate_report(rehash(report)))

    def test_synthetic_needs_synthetic_labels(self):
        report = base()
        report["labels"] = [LABEL]
        with self.assertRaises(ReportRejected):
            finalize(report)


class ReviewFollowUpTests(unittest.TestCase):
    def test_unsupported_schema_combinations_fail_closed(self):
        for node in ({"$ref": "#/$defs/x", "minimum": 0}, {"anyOf": [{}], "type": "string"},
                     {"type": "object", "additionalProperties": {"type": "string"}}):
            self.assertTrue(V.schema_errors({}, {**node, "$defs": {"x": {}}} if "$ref" in node else node))

    def test_float_bounds_checked(self):
        self.assertTrue(V.schema_errors(-0.5, {"type": "number", "minimum": 0}))

    def test_assumed_input_caps_source_benchmark(self):
        report = base(mode="SOURCE_BENCHMARK", benchmark=BENCH)
        report["inputs"] = [_input("annual_km", 15000, cls="USER_ASSUMPTION", origin="user")]
        with self.assertRaises(ReportRejected) as ctx:
            finalize(report)
        self.assertTrue(any("caps the report at CONDITIONAL_SCENARIO" in e for e in ctx.exception.errors))

    def test_duplicate_names_rejected(self):
        report = base()
        report["inputs"].append(_input("annual_km", 15000))
        with self.assertRaises(ReportRejected):
            finalize(report)
        report = base()
        report["vehicles"].append(copy.deepcopy(report["vehicles"][0]))
        with self.assertRaises(ReportRejected):
            finalize(report)


class CodexFollowUpTests(unittest.TestCase):
    def test_duplicate_json_keys_rejected(self):
        with self.assertRaises(ValueError):
            V.loads_strict('{"mode": "VERIFIED_ANALYSIS", "mode": "BLOCKED"}')
        with self.assertRaises(ValueError):
            V.loads_strict('{"a": {"b": 1, "b": 2}}')
        with self.assertRaises(ValueError):
            V.loads_strict('{"a": NaN}')

    def test_blocked_report_carries_no_monetary_inputs(self):
        report = base(mode="BLOCKED")
        report["inputs"].append(_input("list_price", 3000000, kind="money"))
        with self.assertRaises(ReportRejected) as ctx:
            finalize(report)
        self.assertTrue(any("monetary input" in e for e in ctx.exception.errors))
        report["inputs"][-1].update(value=None, value_status="withheld")
        self.assertEqual(V.validate_report(finalize(report)), [])
        # A price disguised behind a currency unit is refused.
        for disguise in ({"kind": "quantity", "unit": "EUR", "value": 3000000, "value_status": "present"},
                         {"kind": "quantity", "unit": None, "value": 3000000, "value_status": "present"},
                         {"kind": "quantity", "unit": "km", "value": 3000000, "value_status": "present"},
                         {"kind": "text", "unit": "EUR", "value": "12.50", "value_status": "present"},
                         {"kind": "text", "unit": "eur", "value": "12.50", "value_status": "present"},
                         {"kind": "text", "unit": None, "value": "12.50", "value_status": "present"},
                         {"kind": "money", "unit": "EUR", "value": None, "value_status": "withheld"}):
            bad = copy.deepcopy(report)
            bad["inputs"][-1].update(disguise)
            with self.assertRaises(ReportRejected, msg=disguise):
                finalize(bad)

    def test_genuinely_missing_money_must_be_listed_even_when_blocked(self):
        report = base(mode="BLOCKED")
        report["inputs"].append(_input("list_price", None, kind="money"))
        with self.assertRaises(ReportRejected) as ctx:
            finalize(report)
        self.assertTrue(any("missing_inputs must list" in e for e in ctx.exception.errors))
        report["missing_inputs"] = ["list_price"]
        self.assertEqual(V.validate_report(finalize(report)), [])

    def test_withheld_only_for_money_in_blocked(self):
        report = base()
        report["inputs"].append(_input("list_price", None, kind="money", value_status="withheld",
                                       required=False))
        with self.assertRaises(ReportRejected):
            finalize(report)

    def test_monetary_inputs_are_integer_cents(self):
        for bad in (True, "12.50"):
            report = base()
            report["inputs"].append(_input("list_price", bad, required=False, kind="money"))
            with self.assertRaises(ReportRejected, msg=bad):
                finalize(report)

    def test_missing_inputs_must_be_null_valued(self):
        report = base()
        report["missing_inputs"] = ["annual_km"]
        with self.assertRaises(ReportRejected) as ctx:
            finalize(report)
        self.assertTrue(any("missing_inputs must list" in e for e in ctx.exception.errors))

    def test_unsupported_keyword_anywhere_in_schema_rejected(self):
        schema = {"anyOf": [{"type": "string"}, {"type": "integer", "multipleOf": 2}]}
        self.assertTrue(V.schema_errors("x", schema))
        schema = {"type": "object", "properties": {"absent": {"format": "date"}}}
        self.assertTrue(V.schema_errors({}, schema))
        schema = {"type": "array", "items": {"uniqueItems": True}}
        self.assertTrue(V.schema_errors([], schema))
        schema = {"anyOf": [{"type": "string"}, {"type": "object", "additionalProperties": {}}]}
        self.assertTrue(V.schema_errors("x", schema))
        for ref in ("https://example.invalid/schema", "#/$defs/nonexistent", None):
            schema = {"anyOf": [{"type": "string"}, {"$ref": ref}], "$defs": {}}
            self.assertTrue(V.schema_errors("x", schema), ref)
        self.assertEqual(V.schema_keyword_errors(V.load_schema()), [])

    def test_cents_conversion_exact_under_low_precision(self):
        import decimal
        with decimal.localcontext(decimal.Context(prec=3)):
            self.assertEqual(euros_to_cents("123456.78"), 12345678)
            with self.assertRaises(ValueError):
                euros_to_cents("123456.785")
        self.assertEqual(euros_to_cents("1" + "0" * 26), 10 ** 28)
        self.assertEqual(euros_to_cents("-12.30"), -1230)
        self.assertEqual(euros_to_cents("1." + "0" * 30), 100)
        self.assertEqual(euros_to_cents("0"), 0)
        self.assertEqual(euros_to_cents("0E+31"), 0)
        self.assertEqual(euros_to_cents("0." + "0" * 31), 0)
        for huge in ("1" * 1001, "1e1000000", "1" + "0" * 29, "1" + "0" * 40000):
            with self.assertRaises(ValueError, msg=huge[:12]):
                euros_to_cents(huge)


class UnitVocabularyTests(unittest.TestCase):
    def test_legitimate_units_accepted(self):
        report = base()
        report["inputs"] += [_input("vehicle_count", 3, unit="count", required=False),
                             _input("horizon_months", 60, unit="months", required=False),
                             _input("home_charging", True, kind="flag", required=False),
                             _input("region_label", "Wien", kind="text", required=False)]
        self.assertEqual(V.validate_report(finalize(report)), [])

    def test_rate_names_may_be_quantities(self):
        report = base()
        report["inputs"] += [_input("tax_rate", 2000, unit="basis_points", required=False),
                             _input("discount_rate", 300, unit="basis_points", required=False)]
        self.assertEqual(V.validate_report(finalize(report)), [])

    def test_schema_alone_types_money(self):
        schema = V.load_schema()
        for bad in (True, "12.50", 12.5):
            item = _input("list_price", bad, kind="money")
            node = {"$ref": "#/$defs/input", "$defs": schema["$defs"]}
            self.assertTrue(V.schema_errors(item, node), bad)
        item = _input("list_price", 1250, kind="money")
        self.assertEqual(V.schema_errors(item, {"$ref": "#/$defs/input", "$defs": schema["$defs"]}), [])

    def test_rate_exemption_needs_quantity_in_rate_units(self):
        report = base(mode="BLOCKED")
        report["inputs"].append(_input("rental_rate", "399 EUR/month", kind="text", required=False))
        with self.assertRaises(ReportRejected):
            finalize(report)
        report = base()
        for name, unit in (("rental_rate", "km"), ("rental_rate", "count"), ("list_price_cents_count", "count"),
                           ("list_price_cents_rate", "basis_points"), ("payment_eur_rate", "basis_points")):
            report = base()
            report["inputs"].append(_input(name, 39900, unit=unit, required=False))
            with self.assertRaises(ReportRejected, msg=(name, unit)):
                finalize(report)

    def test_nested_schema_resources_rejected(self):
        nested = {"$id": "inner", "$defs": {"n": {"type": "integer"}}, "$ref": "#/$defs/n"}
        schema = {"$defs": {"n": {"type": "string"}}, "type": "object",
                  "properties": {"x": nested}}
        self.assertTrue(V.schema_errors({"x": "s"}, schema))
        self.assertEqual(V.schema_keyword_errors(V.load_schema()), [])

    def test_free_text_unit_rejected(self):
        report = base()
        report["inputs"].append(_input("vehicle_count", 3, unit="RPM", required=False))
        with self.assertRaises(ReportRejected):
            finalize(report)


class QwenFollowUpTests(unittest.TestCase):
    def test_evidence_join(self):
        report = base()
        report["inputs"][0]["evidence_status"] = "ACCEPTED"
        with self.assertRaises(ReportRejected):
            finalize(report)  # ACCEPTED without a reference
        report["inputs"][0]["evidence_ref"] = "ev1"
        report["evidence"] = [{"ref": "ev1", "digest": "a" * 64, "status": "RETRACTED"}]
        with self.assertRaises(ReportRejected):
            finalize(report)  # claim contradicts evidence[]
        report["evidence"][0]["status"] = "ACCEPTED"
        self.assertEqual(V.validate_report(finalize(report)), [])
        report["evidence"][0]["digest"] = None
        with self.assertRaises(ReportRejected):
            finalize(report)  # ACCEPTED evidence needs a digest
        report = base()
        report["inputs"][0].update(evidence_ref="missing", evidence_status="UNVERIFIED")
        with self.assertRaises(ReportRejected):
            finalize(report)

    def test_blocked_text_without_figures_and_more_money_names(self):
        report = base(mode="BLOCKED")
        report["inputs"].append(_input("total", "9408.63 EUR", kind="text", required=False))
        with self.assertRaises(ReportRejected):
            finalize(report)
        report = base(mode="BLOCKED")
        report["inputs"].append(_input("note", "9408.63", kind="text", required=False))
        with self.assertRaises(ReportRejected):
            finalize(report)

    def test_trailing_newline_rejected_by_patterns(self):
        report = finalize(base())
        report["generated_at"] = "2026-12-05T00:00:00Z\n"
        self.assertTrue(V.validate_report(rehash(report)))

    def test_verdict_figures_consistent(self):
        bench = copy.deepcopy(BENCH)
        bench["verdict"]["actual_cents"] = 4125311
        with self.assertRaises(ReportRejected):
            finalize(base(mode="SOURCE_BENCHMARK", benchmark=bench))
        report = base()
        report["verdict"].update(expected_cents=1, actual_cents=1)
        with self.assertRaises(ReportRejected):
            finalize(report)  # NOT_RUN with figures

    def test_duplicate_status_line_is_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            pack = Path(tmp) / "country-packs" / "AT"
            pack.mkdir(parents=True)
            (pack / "manifest.yaml").write_text("status: verified\nstatus: draft\n", encoding="utf-8")
            self.assertEqual(V.pack_status(Path(tmp), "AT"), "unknown")

    def test_gates_cross_checked_in_every_mode(self):
        report = base()
        report["gates"]["country_pack_status"] = "verified"
        with self.assertRaises(ReportRejected):
            finalize(report)
        report = base()
        report["gates"]["field_provenance_gate"] = "PASSED"
        with self.assertRaises(ReportRejected):
            finalize(report)

    def test_negative_quantity_and_duplicates_rejected(self):
        report = base()
        report["inputs"][0]["value"] = -1
        with self.assertRaises(ReportRejected):
            finalize(report)
        report = base()
        report["labels"].append(LABEL)
        with self.assertRaises(ReportRejected):
            finalize(report)

    def test_rule_layer_rejects_float_cents_even_with_permissive_schema(self):
        report = finalize(base())
        report["vehicles"][0]["engine_total_cents"] = 12.5
        self.assertTrue(V.rule_errors(rehash(report)))
        with self.assertRaises(TypeError):
            V.validate_report(report, schema={"type": "object"})  # no schema override exists


class FinalReviewTests(unittest.TestCase):
    def test_blocked_is_reasons_only(self):
        report = base(mode="BLOCKED")
        report["inputs"][0].update(value=15000, value_status="present")
        with self.assertRaises(ReportRejected):
            finalize(report)
        for text in ("Total: \u20ac9,408.63", "9408.63", "940863 cents", "EUR 12", "total 940863", "12 000"):
            report = base(mode="BLOCKED")
            report["verdict"]["reason"] = text
            with self.assertRaises(ReportRejected, msg=text):
                finalize(report)
        report = base(mode="BLOCKED")
        report["verdict"]["reason"] = "required input retracted under #280 on 2026-12-05"
        self.assertEqual(V.validate_report(finalize(report)), [])
        report = base(mode="BLOCKED")
        report["source_snapshots"] = [{"ref": "price list 940863", "snapshot_date": "2026-12-05"}]
        with self.assertRaises(ReportRejected):
            finalize(report)

    def test_cost_per_distance_cross_checked(self):
        report = finalize(base())
        report["vehicles"][0]["cost_per_100km_cents"] += 1
        self.assertTrue(any("does not match engine total" in e for e in V.validate_report(rehash(report))))

    def test_unregistered_or_mistyped_names_rejected(self):
        for item in (_input("msrp", "12.50", kind="text", required=False),
                     _input("msrp", True, kind="flag", required=False),
                     _input("list_price", 1250, unit="count", required=False),
                     _input("widget", 940863, unit="count", required=False)):
            report = base()
            report["inputs"].append(item)
            with self.assertRaises(ReportRejected, msg=item["name"]):
                finalize(report)

    def test_gate_is_invoked(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "engine").mkdir()
            (root / "engine" / "field_provenance.py").write_text("", encoding="utf-8")
            (root / "country-packs" / "AT").mkdir(parents=True)
            (root / "country-packs" / "AT" / "manifest.yaml").write_text("status: verified\n", encoding="utf-8")
            good = rehash(VerifiedGateTests.verified(None))
            def boom(_report):
                raise RuntimeError("x")
            for gate in (lambda r: False, lambda r: 1, boom):
                with mock.patch.object(V, "VERIFIED_PATH_ENABLED", True), \
                        mock.patch.object(V, "FIELD_PROVENANCE_GATE", gate):
                    self.assertTrue(V.verified_blockers(good, root))
            (root / "country-packs" / "AT" / "manifest.yaml").write_text("status: verified.draft\n", encoding="utf-8")
            self.assertEqual(V.pack_status(root, "AT"), "unknown")

    def test_keyword_shapes_checked(self):
        for schema in ({"required": ""}, {"enum": []}, {"minLength": -1}, {"pattern": "("},
                       {"type": 3}, {"minimum": True}):
            self.assertTrue(V.schema_errors({}, schema), schema)

    def test_cost_per_distance_exact_under_low_precision(self):
        import decimal
        with decimal.localcontext(decimal.Context(prec=2)):
            self.assertEqual(cost_per_100km_cents(149, 10000), 1)
            self.assertEqual(cost_per_100km_cents(10 ** 29, 7), (10 ** 31 * 2 + 7) // 14)
        self.assertEqual(cost_per_100km_cents(150, 10000), 2)  # 1.5 -> 2 (half-even)
        self.assertEqual(cost_per_100km_cents(250, 10000), 2)  # 2.5 -> 2 (half-even)

    def test_overflow_float_literal_rejected(self):
        with self.assertRaises(ValueError):
            V.loads_strict('{"a": 1e999}')


class SecondReviewerTests(unittest.TestCase):
    def test_blocked_text_has_no_digits(self):
        for text in ("budget is 900 euros", "total 500", "12 euros"):
            report = base(mode="BLOCKED")
            report["verdict"]["reason"] = text
            with self.assertRaises(ReportRejected, msg=text):
                finalize(report)

    def test_cost_check_not_opt_out(self):
        report = finalize(base())
        report["vehicles"][0]["rounding_source"] = "decimal_half_even"
        report["vehicles"][0]["cost_per_100km_cents"] = 1
        self.assertTrue(any("does not match" in e for e in V.validate_report(rehash(report))))
        report["vehicles"][0]["rounding_source"] = "source_published"
        self.assertTrue(any("benchmark citation" in e for e in V.validate_report(rehash(report))))

    def test_retracted_optional_value_dropped(self):
        report = base()
        report["inputs"].append({**_input("list_price", 3000000, kind="money", required=False,
                                          status="RETRACTED"), "evidence_ref": "ev9"})
        report["evidence"] = [{"ref": "ev9", "digest": None, "status": "RETRACTED"}]
        with self.assertRaises(ReportRejected):
            finalize(report)
        report["inputs"][-1].update(value=None, value_status="missing")
        report["missing_inputs"] = ["list_price"]
        self.assertEqual(V.validate_report(finalize(report)), [])

    def test_synthetic_inputs_cap_benchmark(self):
        report = base(mode="SOURCE_BENCHMARK", benchmark=BENCH)
        report["inputs"][0].update(provenance_class="SYNTHETIC", origin="synthetic")
        with self.assertRaises(ReportRejected) as ctx:
            finalize(report)
        self.assertTrue(any("caps the report at SYNTHETIC_SCENARIO" in e for e in ctx.exception.errors))

    def test_statutory_needs_authoritative_origin(self):
        report = base()
        report["inputs"][0].update(provenance_class="STATUTORY", origin="user")
        with self.assertRaises(ReportRejected):
            finalize(report)

    def test_benchmark_ref_must_be_snapshot(self):
        report = base(mode="SOURCE_BENCHMARK", benchmark=BENCH)
        report["source_snapshots"] = []
        with self.assertRaises(ReportRejected):
            finalize(report)

    def test_finalize_deep_copies_and_records_limitation(self):
        src = base()
        out = finalize(src)
        src["inputs"][0]["value"] = 1
        self.assertEqual(V.validate_report(out), [])
        from engine.report.assemble import ENGINE_TOTAL_LIMITATION
        self.assertIn(ENGINE_TOTAL_LIMITATION, out["limitations"])


class CliTests(unittest.TestCase):
    def test_cli_ok_and_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            good = Path(tmp) / "good.json"
            good.write_text(json.dumps(finalize(base()), ensure_ascii=False), encoding="utf-8")
            bad = Path(tmp) / "bad.json"
            bad.write_text("{}", encoding="utf-8")
            with mock.patch("sys.stdout"):
                self.assertEqual(V.main([str(good)]), 0)
                self.assertEqual(V.main([str(bad)]), 1)
                with mock.patch("sys.stderr"):
                    self.assertEqual(V.main([]), 2)


if __name__ == "__main__":
    unittest.main()
