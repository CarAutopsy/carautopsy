"""Regression tests for the ROSETTA -> standard catalogue adapter bridge (DACH-010)."""
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import rosetta_engine_bridge as bridge

AS_OF = "2026-12-16"
ENGINE_ROOT = os.environ.get("CARAUTOPSY_ENGINE_ROOT")
ENGINE_AVAILABLE = bool(ENGINE_ROOT) and (Path(ENGINE_ROOT) / "scripts" / "tco_engine.py").is_file()


def basis(url="https://example.test/spec.pdf", quote="value", date="2026-12", cls="primary", rank="official"):
    return {"class": cls, "source_rank": rank, "url": url, "quote": quote, "label": "test label",
            "market": "AT", "date": date}


def sample_config(specs=None, basis_fields=None, provenance=None, observations=None):
    specs = specs if specs is not None else {
        "at_own_weight_kg": 1800.0,
        "gross_vehicle_weight_kg": 2200.0,
        "electric_continuous_power_kw": 150.0,
        "electric_peak_power_kw": 200.0,
        "wltp_consumption_kwh_100km": 18.0,
        "measured_consumption_kwh_100km": 20.0,
        "wltp_co2_g_km": 0.0,
    }
    basis_fields = basis_fields if basis_fields is not None else {
        "at_own_weight_kg": basis(quote="1800"),
        "gross_vehicle_weight_kg": basis(quote="2200"),
        "electric_continuous_power_kw": basis(quote="150"),
        "wltp_consumption_kwh_100km": basis(quote="18,0"),
        "measured_consumption_kwh_100km": basis(quote="20,0"),
        "wltp_co2_g_km": basis(quote="0"),
    }
    return {
        "config_id": "test.brand.model.variant.bev",
        "make": "TestBrand", "model": "TestModel", "variant": "TestVariant",
        "powertrain": "BEV", "confidence": "research",
        "specs": specs,
        "spec_basis": basis_fields,
        "spec_confidence": {field: "secondary" for field in basis_fields},
        "spec_provenance": {field: f"R-TEST:primary:{basis_fields[field]['url']}"
                            for field in basis_fields if basis_fields[field].get("url")},
        "spec_assertions": [{"field": field, "value": specs.get(field), "source_kind": "RESEARCH PACKET",
                             "source_id": f"R-TEST:{field}"} for field in basis_fields],
        "provenance": provenance if provenance is not None else ["R-TEST:b1:TestBrand:TestModel:TestVariant"],
        "source_kinds": ["RESEARCH PACKET"] if provenance is None else [],
        "source_evidence": "R-TEST; https://example.test/spec.pdf",
        "market_observations": observations if observations is not None else [
            {"market": "AT", "currency": "EUR", "price_value": 40000.0, "price_date": "2026-11",
             "price_basis": "list", "vat_status": "brutto_incl_vat",
             "source_url": "https://example.test/at-price.pdf", "source_id": "R-TEST"},
            {"market": "DE", "currency": "EUR", "price_value": 45000.0, "price_date": "2026-11-20",
             "price_basis": "list", "vat_status": "brutto_incl_vat",
             "source_url": "https://example.test/de-price.pdf", "source_id": "R-TEST"},
        ],
    }


def sample_row(market="AT", cohort="STRICT", source_market="AT", price=40000.0,
               origin="verified_local", ca_id="ca.test0001",
               config_id="test.brand.model.variant.bev", source_date="2026-11"):
    return {"ca_id": ca_id, "config_id": config_id, "market": market, "cohort": cohort,
            "price_origin": origin, "source_market": source_market, "source_date": source_date,
            "price_eur": price, "official_local_price": origin == "verified_local",
            "indicative_only": origin in ("bdp_foreign_reference", "historical_price"),
            "customer_price_required": False}


def field_entry(built, path):
    return next(entry for entry in built["fields"] if entry["field"] == path)


class EvidencePolicyTests(unittest.TestCase):
    def test_verified_individual_source_evidence_is_accepted(self):
        config = sample_config()
        config["spec_basis"]["gross_vehicle_weight_kg"] = basis(quote="2 200")
        config["spec_confidence"]["gross_vehicle_weight_kg"] = "verified"
        built = bridge.build_catalogue_record(config, "AT", sample_row())
        self.assertEqual(field_entry(built, "dimensions.max_permissible_mass_kg")["status"], "verified")
        adapted = bridge.adapt_case(config, sample_row())
        self.assertTrue(adapted["report"]["accepted"])

    def test_unsupported_provenance_is_rejected(self):
        config = sample_config(provenance=[], basis_fields={})
        config["source_kinds"] = []
        config["source_evidence"] = ""
        for field in ("at_own_weight_kg", "gross_vehicle_weight_kg", "electric_continuous_power_kw",
                      "wltp_consumption_kwh_100km", "measured_consumption_kwh_100km", "wltp_co2_g_km"):
            config["spec_provenance"].pop(field, None)
            config["spec_confidence"].pop(field, None)
        config["spec_assertions"] = []
        adapted = bridge.adapt_case(config, sample_row())
        entry = field_entry({"fields": adapted["fields"]}, "dimensions.own_weight_kg")
        self.assertEqual(entry["status"], "owner_decision_required")
        self.assertFalse(adapted["report"]["accepted"])
        self.assertIn("dimensions.own_weight_kg", adapted["report"]["missing_mandatory_inputs"])

    def test_missing_continuous_power_blocks_at(self):
        specs = sample_config()["specs"]
        specs["electric_continuous_power_kw"] = None
        adapted = bridge.adapt_case(sample_config(specs=specs), sample_row(market="AT"))
        self.assertFalse(adapted["report"]["accepted"])
        self.assertIn("performance.electric_motor_continuous_power_w",
                      adapted["report"]["missing_mandatory_inputs"])

    def test_missing_maximum_mass_blocks_de(self):
        specs = sample_config()["specs"]
        specs["gross_vehicle_weight_kg"] = None
        adapted = bridge.adapt_case(sample_config(specs=specs),
                                    sample_row(market="DE", source_market="DE", ca_id="ca.test0002"))
        self.assertFalse(adapted["report"]["accepted"])
        self.assertIn("dimensions.max_permissible_mass_kg",
                      adapted["report"]["missing_mandatory_inputs"])

    def test_peak_power_is_never_mapped(self):
        specs = sample_config()["specs"]
        specs["electric_continuous_power_kw"] = None
        built = bridge.build_catalogue_record(sample_config(specs=specs), "AT", sample_row())
        self.assertIsNone(bridge._get(built["record"], "performance.electric_motor_continuous_power_w"))
        self.assertNotIn("performance.power_w", [e["field"] for e in built["fields"]])

    def test_m1_assumption_is_never_verified(self):
        built = bridge.build_catalogue_record(sample_config(), "AT", sample_row())
        entry = field_entry(built, "identity.vehicle_class")
        self.assertEqual(entry["status"], "approximate")
        self.assertIn("not certified", entry["limitation"])
        self.assertNotEqual(entry["status"], "verified")


class MarketTests(unittest.TestCase):
    def test_foreign_price_cannot_become_official_at_price(self):
        observations = [{"market": "DE", "currency": "EUR", "price_value": 40000.0,
                         "price_date": "2026-11-20", "price_basis": "list",
                         "vat_status": "brutto_incl_vat", "source_url": "https://example.test/de.pdf",
                         "source_id": "R-TEST"}]
        built = bridge.build_catalogue_record(sample_config(observations=observations), "AT",
                                              sample_row(source_market="DE", cohort="bdp_foreign_reference",
                                                         origin="bdp_foreign_reference"))
        self.assertEqual(built["record"]["offers"], [])
        foreign = built["reference_price"]["foreign_reference"]
        self.assertIsNotNone(foreign)
        self.assertFalse(foreign["official_local_price"])
        self.assertIn("never an official AT price", foreign["limitation"])
        self.assertNotIn("offers.0.list_price_minor", built["record"]["field_provenance"])

    def test_no_cross_market_leakage(self):
        config = sample_config()
        at = bridge.build_catalogue_record(config, "AT", sample_row(market="AT", price=40000.0))
        de = bridge.build_catalogue_record(config, "DE", sample_row(market="DE", source_market="DE",
                                                                    price=45000.0, ca_id="ca.test0002",
                                                                    source_date="2026-11-20"))
        self.assertEqual(at["record"]["offers"][0]["country"], "AT")
        self.assertEqual(at["record"]["offers"][0]["list_price_minor"], 4000000)
        self.assertEqual(de["record"]["offers"][0]["country"], "DE")
        self.assertEqual(de["record"]["offers"][0]["list_price_minor"], 4500000)

    def test_month_precision_is_preserved(self):
        built = bridge.build_catalogue_record(sample_config(), "AT", sample_row(source_date="2026-11"))
        offer = built["record"]["offers"][0]
        self.assertEqual(offer["price_date"], "2026-11")
        self.assertEqual(built["record"]["field_provenance"]["offers.0.list_price_minor"]["source_date"],
                         "2026-11")
        self.assertEqual(bridge.d009.validate_source_date(offer["price_date"]), (True, "MONTH"))

    def test_no_local_observation_means_no_offer(self):
        built = bridge.build_catalogue_record(sample_config(observations=[]), "AT", sample_row())
        self.assertEqual(built["record"]["offers"], [])
        self.assertEqual(field_entry(built, "offers.0.list_price_minor")["status"], "unavailable")


class PipelineTests(unittest.TestCase):
    def test_duplicate_identity_is_rejected(self):
        rows = [sample_row(), sample_row()]
        with self.assertRaises(bridge.BridgeError) as ctx:
            bridge.unique_identities(rows)
        self.assertIn("DUPLICATE_IDENTITY", str(ctx.exception))

    def test_no_minimal_input_fallback(self):
        accepted = bridge.adapt_case(sample_config(), sample_row())
        rejected = bridge.adapt_case(sample_config(specs={**sample_config()["specs"],
                                                          "electric_continuous_power_kw": None}),
                                     sample_row())
        cases = bridge.engine_cases([accepted, rejected])
        self.assertEqual([case["key"] for case in cases], [bridge.key_of(sample_row())])
        tampered = {**accepted, "report": {**accepted["report"], "tco_input": None}}
        with self.assertRaises(bridge.BridgeError) as ctx:
            bridge.engine_cases([tampered])
        self.assertIn("MINIMAL_INPUT_FALLBACK_ATTEMPT", str(ctx.exception))

    def test_no_publication_authorization(self):
        source = Path(bridge.__file__).read_text(encoding="utf-8")
        for gate in ("assert_tax_pack_publishable(", "assert_publishable("):
            self.assertNotIn(gate, source)
        self.assertIn("allow_draft=True", bridge.RUNNER_CODE)
        self.assertIn('"publishable": False', source)

    def test_scenario_registration_is_separated_before_the_engine(self):
        adapted = bridge.adapt_case(sample_config(), sample_row())
        case = bridge.engine_case(adapted)
        self.assertEqual(case["scenario_registration_date"], AS_OF)
        self.assertNotIn("registration", case["vehicle"])
        self.assertEqual(adapted["scenario_field"], "registration.first_registration_date")

    def test_all_148_outcomes_accounted_for(self):
        data, selected, checks = bridge.load_population(ROOT, AS_OF)
        self.assertEqual(len(selected), 148)
        self.assertEqual(checks["input_pairs"], 612)
        adapted = [bridge.adapt_case(data["configurations"][row["config_id"]], row, AS_OF)
                   for row in selected]
        accepted = [item for item in adapted if item["report"]["accepted"]]
        rejected = [item for item in adapted if not item["report"]["accepted"]]
        self.assertEqual(len(accepted) + len(rejected), 148)
        self.assertEqual(len(accepted), 12)
        self.assertEqual(len(rejected), 136)
        self.assertEqual(len(bridge.engine_cases(adapted)), 12)
        self.assertEqual({item["row"]["market"] for item in accepted}, {"AT", "DE"})
        # DACH-010-R1: the same population under the explicitly opted-in
        # research operating mode accepts every pair (WLTP fallback disclosed,
        # DE continuous-power exemption); strict counts above are unchanged.
        research = [bridge.adapt_case(data["configurations"][row["config_id"]], row, AS_OF,
                                      research_operating=True)
                    for row in selected]
        self.assertEqual(sum(1 for i in research if i["report"]["accepted"]), 148)
        self.assertEqual(len(bridge.engine_cases(research)), 148)
        self.assertEqual(sum(1 for i in research
                             if i["report"]["consumption_basis"] == "measured_real_world"), 12)
        self.assertEqual(sum(1 for i in research
                             if i["report"]["consumption_basis"] == "wltp_combined_fallback"), 136)

    def test_deterministic_replay(self):
        data, selected, _ = bridge.load_population(ROOT, AS_OF)
        subset = selected[:40]
        first = [bridge.adapt_case(data["configurations"][row["config_id"]], row, AS_OF) for row in subset]
        second = [bridge.adapt_case(data["configurations"][row["config_id"]], row, AS_OF) for row in subset]
        digest = lambda items: bridge._sha256_bytes(bridge._canonical(  # noqa: E731
            [{"key": bridge.key_of(item["row"]), "accepted": item["report"]["accepted"],
              "fields": item["fields"], "record": item["record"]} for item in items]).encode("utf-8"))
        self.assertEqual(digest(first), digest(second))


@unittest.skipUnless(ENGINE_AVAILABLE, "CARAUTOPSY_ENGINE_ROOT is not set to a pinned engine checkout")
class EngineIntegrationTests(unittest.TestCase):
    def test_accepted_case_runs_in_the_pinned_engine_without_fallback(self):
        data, selected, _ = bridge.load_population(ROOT, AS_OF)
        adapted = None
        for row in selected:
            item = bridge.adapt_case(data["configurations"][row["config_id"]], row, AS_OF)
            if item["report"]["accepted"] and row["market"] == "AT":
                adapted = item
                break
        self.assertIsNotNone(adapted)
        case = bridge.engine_case(adapted)
        out = bridge.run_engine_cases(ENGINE_ROOT, [case])
        receipt = out["receipts"][0]
        self.assertEqual(receipt["status"], "OK", receipt["reason"])
        self.assertTrue(receipt["engine_called"])
        self.assertEqual(receipt["result"]["first_registration_date_source"], "scenario")
        self.assertTrue(receipt["result"]["country_pack"].startswith("AT@"))
        self.assertFalse(bridge.d009.nonfinite_components(receipt["result"]))
        again = bridge.run_engine_cases(ENGINE_ROOT, [case])
        self.assertEqual(receipt["result_sha256"], again["receipts"][0]["result_sha256"])


if __name__ == "__main__":
    unittest.main()
