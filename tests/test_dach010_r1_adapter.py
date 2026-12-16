"""DACH-010-R1 regression tests: research operating adapter mode.

Covers the opt-in research mode in the standard adapter (default strict
unchanged), WLTP fallback disclosure, market-specific BEV requirements,
owner-decision diagnostics, and the full 148-pair bridge replay. Engine
integration runs only against a pinned engine checkout supplied via
CARAUTOPSY_ENGINE_ROOT (same convention as test_rosetta_engine_bridge).
"""
import copy
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import rosetta_engine_bridge as bridge  # noqa: E402
import tco_adapter as ta  # noqa: E402

AS_OF = "2026-12-16"
ENGINE_ROOT = os.environ.get("CARAUTOPSY_ENGINE_ROOT")
ENGINE_AVAILABLE = bool(ENGINE_ROOT) and (Path(ENGINE_ROOT) / "scripts" / "tco_engine.py").is_file()

VERIFIED_PATHS = (
    "variant_id", "identity.powertrain", "identity.vehicle_class",
    "identity.make", "identity.model",
    "registration.first_registration_date", "dimensions.max_permissible_mass_kg",
    "dimensions.own_weight_kg", "performance.electric_motor_continuous_power_w",
    "emissions.co2_wltp_gpkm", "energy.consumption_wh_km.real_world",
    "energy.consumption_wh_km.wltp_combined", "offers.0.country",
    "offers.0.currency", "offers.0.list_price_minor",
    "offers.0.purchase_price_excl_vat_eur",
)
# Deliberately no annotation for provenance.confidence: optional metadata.


def bev_record(real=200.0, wltp=180.0, continuous=150000.0, max_mass=2200.0,
               offers=None, provenance_status=None):
    """A minimal evidence-backed BEV catalogue record (verified annotations)."""
    record = {
        "variant_id": "test.bev.r1",
        "identity": {"powertrain": "bev", "vehicle_class": "M1",
                     "make": "Test", "model": "Bev"},
        "registration": {"first_registration_date": "2026-01-01"},
        "dimensions": {"own_weight_kg": 1800.0},
        "performance": {},
        "emissions": {"co2_wltp_gpkm": 0.0},
        "energy": {"consumption_wh_km": {}},
        "offers": offers if offers is not None else [
            {"country": "AT", "currency": "EUR", "list_price_minor": 4000000}],
        "provenance": {"confidence": "research"},
        "field_provenance": {
            path: {"status": "verified", "source_url": "https://example.test/spec",
                   "source_date": "2026-01-01"}
            for path in VERIFIED_PATHS
        },
    }
    if max_mass is not None:
        record["dimensions"]["max_permissible_mass_kg"] = max_mass
    if continuous is not None:
        record["performance"]["electric_motor_continuous_power_w"] = continuous
    if real is not None:
        record["energy"]["consumption_wh_km"]["real_world"] = real
    if wltp is not None:
        record["energy"]["consumption_wh_km"]["wltp_combined"] = wltp
    for path, annotation in (provenance_status or {}).items():
        record["field_provenance"][path] = annotation
    return record


def sample_config(specs=None):
    base_specs = {
        "at_own_weight_kg": 1800.0,
        "gross_vehicle_weight_kg": 2200.0,
        "electric_continuous_power_kw": 150.0,
        "electric_peak_power_kw": 200.0,
        "wltp_consumption_kwh_100km": 18.0,
        "measured_consumption_kwh_100km": 20.0,
        "wltp_co2_g_km": 0.0,
    }
    if specs:
        base_specs.update(specs)

    def basis(quote):
        return {"class": "primary", "source_rank": "official",
                "url": "https://example.test/spec.pdf", "quote": quote,
                "label": "test", "market": "AT", "date": "2026-12"}

    basis_fields = {
        "at_own_weight_kg": basis("1800"), "gross_vehicle_weight_kg": basis("2200"),
        "electric_continuous_power_kw": basis("150"),
        "wltp_consumption_kwh_100km": basis("18,0"),
        "measured_consumption_kwh_100km": basis("20,0"),
        "wltp_co2_g_km": basis("0"),
    }
    return {
        "config_id": "test.brand.model.variant.bev",
        "make": "TestBrand", "model": "TestModel", "variant": "TestVariant",
        "powertrain": "BEV", "confidence": "research",
        "specs": base_specs,
        "spec_basis": basis_fields,
        "spec_confidence": {field: "secondary" for field in basis_fields},
        "spec_provenance": {field: f"R-TEST:primary:{basis_fields[field]['url']}"
                            for field in basis_fields},
        "spec_assertions": [{"field": field, "value": base_specs.get(field),
                             "source_kind": "RESEARCH PACKET",
                             "source_id": f"R-TEST:{field}"} for field in basis_fields],
        "provenance": ["R-TEST:b1:TestBrand:TestModel:TestVariant"],
        "source_kinds": ["RESEARCH PACKET"],
        "source_evidence": "R-TEST; https://example.test/spec.pdf",
        "market_observations": [
            {"market": "AT", "currency": "EUR", "price_value": 40000.0,
             "price_date": "2026-11", "price_basis": "list",
             "vat_status": "brutto_incl_vat",
             "source_url": "https://example.test/at-price.pdf", "source_id": "R-TEST"},
            {"market": "DE", "currency": "EUR", "price_value": 45000.0,
             "price_date": "2026-11-20", "price_basis": "list",
             "vat_status": "brutto_incl_vat",
             "source_url": "https://example.test/de-price.pdf", "source_id": "R-TEST"},
        ],
    }


def sample_row(market="AT", source_market="AT", price=40000.0, ca_id="ca.test0001",
               source_date="2026-11"):
    return {"ca_id": ca_id, "config_id": "test.brand.model.variant.bev",
            "market": market, "cohort": "STRICT", "price_origin": "verified_local",
            "source_market": source_market, "source_date": source_date,
            "price_eur": price, "official_local_price": True,
            "indicative_only": False, "customer_price_required": False}


class StrictDefaultTests(unittest.TestCase):
    def test_default_wltp_only_bev_is_rejected(self):
        result = ta.adapt_record(bev_record(real=None), "AT")
        self.assertFalse(result["accepted"])
        self.assertIsNone(result["tco_input"])
        self.assertIn("energy.consumption_wh_km.real_world",
                      result["missing_mandatory_inputs"])
        self.assertFalse(result["research_operating"])

    def test_default_de_missing_continuous_power_is_rejected(self):
        result = ta.adapt_record(bev_record(continuous=None), "DE")
        self.assertFalse(result["accepted"])
        self.assertIn("performance.electric_motor_continuous_power_w",
                      result["missing_mandatory_inputs"])

    def test_default_measured_bev_is_accepted(self):
        result = ta.adapt_record(bev_record(), "AT")
        self.assertTrue(result["accepted"])

    def test_existing_caller_positional_country_still_works(self):
        record = bev_record()
        snapshot = json.dumps(record, sort_keys=True)
        self.assertTrue(ta.adapt_record(record, "AT")["accepted"])
        self.assertTrue(ta.adapt_record(record)["accepted"])
        self.assertEqual(json.dumps(record, sort_keys=True), snapshot)


class ResearchConsumptionTests(unittest.TestCase):
    def test_measured_takes_precedence_over_wltp(self):
        result = ta.adapt_record(bev_record(real=200.0, wltp=180.0), "AT",
                                 research_operating=True)
        self.assertTrue(result["accepted"], result["missing_mandatory_inputs"])
        self.assertEqual(result["consumption_basis"], "measured_real_world")
        cons = result["tco_input"]["energy"]["consumption_wh_km"]
        self.assertEqual(cons["real_world"], 200.0)
        self.assertEqual(cons["wltp_combined"], 180.0)

    def test_wltp_fallback_works_in_research_mode(self):
        result = ta.adapt_record(bev_record(real=None, wltp=180.0), "AT",
                                 research_operating=True)
        self.assertTrue(result["accepted"], result["missing_mandatory_inputs"])
        self.assertEqual(result["consumption_basis"], "wltp_combined_fallback")
        self.assertEqual(result["consumption_evidence_quality"], "verified")
        self.assertNotIn("energy.consumption_wh_km.real_world",
                         result["missing_mandatory_inputs"])

    def test_wltp_never_becomes_measured_consumption(self):
        result = ta.adapt_record(bev_record(real=None, wltp=180.0), "DE",
                                 research_operating=True)
        self.assertTrue(result["accepted"])
        cons = result["tco_input"]["energy"]["consumption_wh_km"]
        self.assertNotIn("real_world", cons)
        self.assertEqual(cons["wltp_combined"], 180.0)
        self.assertNotIn("energy.consumption_wh_km.real_world",
                         result["mapped_fields"])
        self.assertIn("energy.consumption_wh_km.wltp_combined",
                      result["mapped_fields"])

    def test_wltp_without_evidence_does_not_fallback(self):
        record = bev_record(real=None, wltp=180.0)
        record["field_provenance"]["energy.consumption_wh_km.wltp_combined"] = {
            "status": "owner_decision_required"}
        result = ta.adapt_record(record, "AT", research_operating=True)
        self.assertFalse(result["accepted"])
        self.assertIsNone(result["consumption_basis"])

    def test_both_consumption_fields_missing_rejected(self):
        result = ta.adapt_record(bev_record(real=None, wltp=None), "AT",
                                 research_operating=True)
        self.assertFalse(result["accepted"])
        self.assertIn("energy.consumption_wh_km.real_world",
                      result["missing_mandatory_inputs"])
        self.assertIsNone(result["consumption_basis"])

    def test_invalid_consumption_values_fail(self):
        bad_values = [True, False, float("nan"), float("inf"), float("-inf"),
                      0, 0.0, -1, -200.0, "200"]
        for bad in bad_values:
            with self.subTest(field="real_world_only", value=repr(bad)):
                result = ta.adapt_record(bev_record(real=bad, wltp=None), "AT",
                                         research_operating=True)
                self.assertFalse(result["accepted"])
                self.assertIsNone(result["tco_input"])
            with self.subTest(field="wltp_fallback", value=repr(bad)):
                result = ta.adapt_record(bev_record(real=None, wltp=bad), "AT",
                                         research_operating=True)
                self.assertFalse(result["accepted"])
                self.assertIsNone(result["tco_input"])
            with self.subTest(field="invalid_real_not_masked_by_wltp", value=repr(bad)):
                result = ta.adapt_record(bev_record(real=bad, wltp=180.0), "AT",
                                         research_operating=True)
                self.assertFalse(result["accepted"])
                self.assertIsNone(result["consumption_basis"])


class MarketRequirementTests(unittest.TestCase):
    def test_at_missing_continuous_power_fails_in_research(self):
        result = ta.adapt_record(bev_record(continuous=None), "AT",
                                 research_operating=True)
        self.assertFalse(result["accepted"])
        self.assertIn("performance.electric_motor_continuous_power_w",
                      result["missing_mandatory_inputs"])

    def test_de_missing_continuous_power_passes_in_research(self):
        result = ta.adapt_record(bev_record(continuous=None), "DE",
                                 research_operating=True)
        self.assertTrue(result["accepted"], result["missing_mandatory_inputs"])
        self.assertNotIn("performance.electric_motor_continuous_power_w",
                         result["tco_input"].get("performance", {}))

    def test_de_missing_maximum_mass_fails_in_research(self):
        result = ta.adapt_record(bev_record(max_mass=None), "DE",
                                 research_operating=True)
        self.assertFalse(result["accepted"])
        self.assertIn("dimensions.max_permissible_mass_kg",
                      result["missing_mandatory_inputs"])

    def test_at_missing_maximum_mass_fails_in_research(self):
        result = ta.adapt_record(bev_record(max_mass=None), "AT",
                                 research_operating=True)
        self.assertFalse(result["accepted"])

    def test_unsupported_markets_fail_closed(self):
        for country in ("FR", "CH", "US"):
            with self.subTest(country=country):
                for kwargs in ({}, {"research_operating": True}):
                    result = ta.adapt_record(bev_record(), country, **kwargs)
                    self.assertFalse(result["accepted"])
                    self.assertIsNone(result["tco_input"])
                    self.assertTrue(result["unsupported_market"])
                    self.assertTrue(any("unsupported market" in failure
                                        for failure in result["validation_failures"]))

    def test_at_de_offer_isolation(self):
        offers = [
            {"country": "AT", "currency": "EUR", "list_price_minor": 4000000},
            {"country": "DE", "currency": "EUR", "list_price_minor": 4500000},
        ]
        at = ta.adapt_record(bev_record(offers=copy.deepcopy(offers)), "AT",
                             research_operating=True)
        de = ta.adapt_record(bev_record(offers=copy.deepcopy(offers)), "DE",
                             research_operating=True)
        self.assertTrue(at["accepted"] and de["accepted"])
        self.assertEqual(at["tco_input"]["offers"][0]["country"], "AT")
        self.assertEqual(at["tco_input"]["offers"][0]["list_price_minor"], 4000000)
        self.assertEqual(de["tco_input"]["offers"][0]["country"], "DE")
        self.assertEqual(de["tco_input"]["offers"][0]["list_price_minor"], 4500000)


class OwnerDecisionDiagnosticTests(unittest.TestCase):
    def test_optional_metadata_reported_accurately_not_blocking(self):
        result = ta.adapt_record(bev_record(), "AT", research_operating=True)
        self.assertTrue(result["accepted"])
        # Legacy key keeps every owner_decision_required field.
        self.assertEqual(result["owner_decision_fields"], ["provenance.confidence"])
        # Split: blocking evidence vs optional-metadata diagnostics.
        self.assertEqual(result["blocking_owner_decision_fields"], [])
        self.assertEqual(result["optional_metadata_diagnostics"],
                         ["provenance.confidence"])
        self.assertEqual(result["non_blocking_owner_decision_fields"],
                         ["provenance.confidence"])
        # Dropped from the engine input (never mapped without evidence).
        self.assertNotIn("provenance", result["tco_input"])

    def test_required_field_owner_decision_is_blocking(self):
        record = bev_record(provenance_status={
            "performance.electric_motor_continuous_power_w":
                {"status": "owner_decision_required"}})
        result = ta.adapt_record(record, "AT", research_operating=True)
        self.assertFalse(result["accepted"])
        self.assertIn("performance.electric_motor_continuous_power_w",
                      result["blocking_owner_decision_fields"])
        self.assertIn("performance.electric_motor_continuous_power_w",
                      result["owner_decision_fields"])
        self.assertNotIn("performance.electric_motor_continuous_power_w",
                         result["optional_metadata_diagnostics"])
        self.assertIn("provenance.confidence",
                      result["optional_metadata_diagnostics"])


class BridgeResearchTests(unittest.TestCase):
    def test_rejected_records_never_reach_engine(self):
        accepted = bridge.adapt_case(sample_config(), sample_row(),
                                     research_operating=True)
        rejected = bridge.adapt_case(
            sample_config(specs={"electric_continuous_power_kw": None}),
            sample_row(), research_operating=True)
        self.assertTrue(accepted["report"]["accepted"])
        self.assertFalse(rejected["report"]["accepted"])
        self.assertIsNone(rejected["report"]["tco_input"])
        cases = bridge.engine_cases([accepted, rejected])
        self.assertEqual([case["key"] for case in cases], [bridge.key_of(sample_row())])
        tampered = {**accepted, "report": {**accepted["report"], "tco_input": None}}
        with self.assertRaises(bridge.BridgeError):
            bridge.engine_cases([tampered])

    def test_publication_remains_disabled(self):
        source = Path(bridge.__file__).read_text(encoding="utf-8")
        for gate in ("assert_tax_pack_publishable(", "assert_publishable("):
            self.assertNotIn(gate, source)
        self.assertIn("allow_draft=True", bridge.RUNNER_CODE)
        self.assertIn('"publishable": False', source)

    def test_all_148_keys_reconcile_strict_and_research(self):
        data, selected, checks = bridge.load_population(ROOT, AS_OF)
        self.assertEqual(len(selected), 148)
        self.assertEqual(checks["input_pairs"], 612)
        keys = {bridge.key_of(row) for row in selected}
        self.assertEqual(len(keys), 148)
        self.assertEqual(len({row["ca_id"] for row in selected}), 124)

        baseline = ROOT / "data/research/price_atlas/dach010/adapter_results.jsonl"
        baseline_keys = {json.loads(line)["key"]
                         for line in baseline.read_text(encoding="utf-8").splitlines() if line.strip()}
        self.assertEqual(keys, baseline_keys)
        dach009_keys = set()
        for line in (ROOT / "data/research/price_atlas/dach009/results.jsonl").read_text(
                encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                dach009_keys.add("|".join(str(row.get(f)) for f in
                                          ("market", "config_id", "ca_id")))
        self.assertEqual(keys, dach009_keys)

        strict = [bridge.adapt_case(data["configurations"][row["config_id"]], row, AS_OF)
                  for row in selected]
        research = [bridge.adapt_case(data["configurations"][row["config_id"]], row, AS_OF,
                                      research_operating=True) for row in selected]
        strict_accepted = [i for i in strict if i["report"]["accepted"]]
        research_accepted = [i for i in research if i["report"]["accepted"]]
        self.assertEqual(len(strict_accepted), 12)
        self.assertEqual({i["row"]["market"] for i in strict_accepted}, {"AT", "DE"})
        self.assertEqual(len(research_accepted), 148)
        self.assertEqual(sum(1 for i in research_accepted if i["row"]["market"] == "AT"), 92)
        self.assertEqual(sum(1 for i in research_accepted if i["row"]["market"] == "DE"), 56)
        self.assertEqual(len(bridge.engine_cases(research)), 148)
        measured = [i for i in research
                    if i["report"]["consumption_basis"] == "measured_real_world"]
        fallback = [i for i in research
                    if i["report"]["consumption_basis"] == "wltp_combined_fallback"]
        self.assertEqual(len(measured), 12)
        self.assertEqual(len(fallback), 136)
        for item in fallback:
            cons = item["report"]["tco_input"]["energy"]["consumption_wh_km"]
            self.assertNotIn("real_world", cons, item["row"])
            self.assertIn("wltp_combined", cons)
        # Optional-metadata diagnostic is present and classified, not erased.
        for item in research:
            self.assertEqual(item["report"]["owner_decision_fields"],
                             ["provenance.confidence"])
            self.assertEqual(item["report"]["blocking_owner_decision_fields"], [])
            self.assertEqual(item["report"]["optional_metadata_diagnostics"],
                             ["provenance.confidence"])

        census = bridge.build_census(research, research_operating=True)
        diag = census["owner_decision_diagnostics"]
        self.assertEqual(diag["optional_metadata"]["by_field"],
                         {"provenance.confidence": 148})
        self.assertEqual(diag["blocking"]["field_instances"], 0)
        self.assertEqual(
            census["fields"]["provenance.confidence"]["status"]
            ["owner_decision_required"], 148)

    def test_two_independent_runs_identical(self):
        data, selected, _ = bridge.load_population(ROOT, AS_OF)

        def digest(items):
            payload = [{"key": bridge.key_of(i["row"]), "accepted": i["report"]["accepted"],
                        "basis": i["report"]["consumption_basis"],
                        "record": i["record"], "report": i["report"]}
                       for i in items]
            return bridge._sha256_bytes(
                bridge._canonical(payload).encode("utf-8"))

        first = [bridge.adapt_case(data["configurations"][row["config_id"]], row, AS_OF,
                                   research_operating=True) for row in selected]
        second = [bridge.adapt_case(data["configurations"][row["config_id"]], row, AS_OF,
                                    research_operating=True) for row in selected]
        self.assertEqual(digest(first), digest(second))


@unittest.skipUnless(ENGINE_AVAILABLE,
                     "CARAUTOPSY_ENGINE_ROOT is not set to a pinned engine checkout")
class ResearchEngineIntegrationTests(unittest.TestCase):
    def test_de_wltp_fallback_without_continuous_power_runs_engine(self):
        config = sample_config(specs={"measured_consumption_kwh_100km": None,
                                      "electric_continuous_power_kw": None})
        row = sample_row(market="DE", source_market="DE", price=45000.0,
                         ca_id="ca.test0002", source_date="2026-11-20")
        adapted = bridge.adapt_case(config, row, research_operating=True)
        self.assertTrue(adapted["report"]["accepted"],
                        adapted["report"]["missing_mandatory_inputs"])
        self.assertEqual(adapted["report"]["consumption_basis"],
                         "wltp_combined_fallback")
        case = bridge.engine_case(adapted)
        cons = case["vehicle"]["energy"]["consumption_wh_km"]
        self.assertNotIn("real_world", cons)
        self.assertEqual(cons["wltp_combined"], 180.0)
        self.assertNotIn("electric_motor_continuous_power_w",
                         case["vehicle"].get("performance", {}))
        out = bridge.run_engine_cases(ENGINE_ROOT, [case])
        receipt = out["receipts"][0]
        self.assertEqual(receipt["status"], "OK", receipt["reason"])
        self.assertTrue(receipt["result"]["country_pack"].startswith("DE@"))
        self.assertFalse(bridge.d009.nonfinite_components(receipt["result"]))
        # DE ownership is not implemented: operating-only, blocked ownership.
        self.assertEqual(receipt["ownership"]["status"], "BLOCKED")

    def test_at_wltp_fallback_runs_engine(self):
        config = sample_config(specs={"measured_consumption_kwh_100km": None})
        adapted = bridge.adapt_case(config, sample_row(), research_operating=True)
        self.assertTrue(adapted["report"]["accepted"])
        case = bridge.engine_case(adapted)
        out = bridge.run_engine_cases(ENGINE_ROOT, [case])
        receipt = out["receipts"][0]
        self.assertEqual(receipt["status"], "OK", receipt["reason"])
        self.assertTrue(receipt["result"]["country_pack"].startswith("AT@"))


if __name__ == "__main__":
    unittest.main()
