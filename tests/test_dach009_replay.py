"""Tests for the DACH-009 replay (research-only execution over the pinned engine)."""
import copy
from datetime import date
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import dach009_replay as replay

AS_OF = date(2026, 12, 16)
ENGINE_ROOT = os.environ.get("CARAUTOPSY_ENGINE_ROOT")
ENGINE_AVAILABLE = bool(ENGINE_ROOT) and (Path(ENGINE_ROOT) / "scripts" / "tco_engine.py").is_file()


def sample_config(config_id="test.brand.model.variant.bev", specs=None):
    return {
        "config_id": config_id,
        "make": "TestBrand",
        "model": "TestModel",
        "variant": "TestVariant",
        "powertrain": "BEV",
        "confidence": "research",
        "specs": specs if specs is not None else {
            "at_own_weight_kg": 1800.0,
            "gross_vehicle_weight_kg": 2200.0,
            "electric_continuous_power_kw": 150.0,
            "electric_peak_power_kw": 200.0,
            "wltp_consumption_kwh_100km": 18.0,
            "measured_consumption_kwh_100km": None,
            "wltp_co2_g_km": 0.0,
            "battery_gross_kwh": 82.0,
            "battery_usable_kwh": 77.0,
        },
        "spec_provenance": {"gross_vehicle_weight_kg": "atlas:test"},
        "market_observations": [],
    }


def sample_row(market="AT", cohort="STRICT", source_market="AT", price=40000,
               origin="verified_local", ca_id="ca.test0001", config_id="test.brand.model.variant.bev"):
    return {
        "ca_id": ca_id, "config_id": config_id, "market": market, "cohort": cohort,
        "price_origin": origin, "source_market": source_market, "source_date": "2026-11",
        "price_eur": price, "indicative_only": origin in ("bdp_foreign_reference", "historical_price"),
        "official_local_price": origin == "verified_local", "customer_price_required": False,
    }


def readiness_row(config_id="c1", market="AT", ca_id="ca.1", strict=False, month=False,
                  technical=True, future=False, blocking=()):
    return {"config_id": config_id, "market": market, "ca_id": ca_id,
            "strict_ready": strict, "month_eligible": month, "technical_ready": technical,
            "future_hold": future, "blocking_reasons": list(blocking)}


def pricing_row(config_id="c1", market="AT", ca_id="ca.1", origin="verified_local",
                price=40000, source_market="AT", source_date="2026-11",
                indicative=False, official=True, blocking=()):
    return {"config_id": config_id, "market": market, "ca_id": ca_id,
            "price_origin": origin, "price_eur": price, "source_market": source_market,
            "source_date": source_date, "indicative_only": indicative,
            "official_local_price": official, "customer_price_required": False,
            "blocking_reasons": list(blocking)}


def selection_data(readiness, pricing, pairs):
    return {
        "census": {"pairs": pairs},
        "readiness": readiness,
        "pricing": pricing,
    }


def census_pair(config_id="c1", market="AT", ca_id="ca.1"):
    return {"section": "new", "target_market": market, "config_id": config_id, "ca_id": ca_id}


class SelectionTests(unittest.TestCase):
    def test_future_hold_is_excluded_even_when_strict(self):
        data = selection_data([readiness_row(strict=True, future=True)],
                              [pricing_row()], [census_pair()])
        selected, checks = replay.select_pairs(data, AS_OF)
        self.assertEqual(selected, [])
        self.assertEqual(checks["excluded"]["future_dated_hold"], 1)

    def test_duplicate_keys_are_refused(self):
        data = selection_data([readiness_row()],
                              [pricing_row(), pricing_row(price=41000)],
                              [census_pair()])
        with self.assertRaises(replay.ReplayError) as ctx:
            replay.select_pairs(data, AS_OF)
        self.assertIn("DUPLICATE_KEY", str(ctx.exception))

    def test_duplicate_census_keys_are_refused(self):
        data = selection_data([readiness_row()], [pricing_row()],
                              [census_pair(), census_pair()])
        with self.assertRaises(replay.ReplayError) as ctx:
            replay.select_pairs(data, AS_OF)
        self.assertIn("DUPLICATE_CENSUS_KEY", str(ctx.exception))

    def test_ca_id_mismatch_is_reported_and_not_selected(self):
        data = selection_data([readiness_row(ca_id="ca.other")],
                              [pricing_row()], [census_pair()])
        selected, checks = replay.select_pairs(data, AS_OF)
        self.assertEqual(selected, [])
        self.assertEqual(len(checks["ca_id_mismatches"]), 1)
        self.assertEqual(checks["excluded"]["ca_id_mismatch"], 1)

    def test_strict_and_month_are_disjoint_and_ordered(self):
        data = selection_data(
            [readiness_row(config_id="c1", strict=True),
             readiness_row(config_id="c2", month=True),
             readiness_row(config_id="c3", market="DE", ca_id="ca.3", month=True)],
            [pricing_row(config_id="c1"),
             pricing_row(config_id="c2"),
             pricing_row(config_id="c3", market="DE", ca_id="ca.3", source_market="DE")],
            [census_pair(config_id="c1"), census_pair(config_id="c2"),
             census_pair(config_id="c3", market="DE", ca_id="ca.3")])
        selected, _ = replay.select_pairs(data, AS_OF)
        self.assertEqual([(r["market"], r["config_id"], r["cohort"]) for r in selected],
                         [("AT", "c1", "STRICT"), ("AT", "c2", "MONTH"), ("DE", "c3", "MONTH")])
        self.assertEqual(len({(r["config_id"], r["market"]) for r in selected}), 3)


class MappingTests(unittest.TestCase):
    def test_missing_at_continuous_power_blocks(self):
        config = sample_config(specs={**sample_config()["specs"], "electric_continuous_power_kw": None})
        case = replay.build_engine_case(config, sample_row(), "2026-12-16")
        self.assertEqual(case["missing_required"],
                         ["performance.electric_motor_continuous_power_w"])

    def test_peak_power_is_never_substituted(self):
        config = sample_config(specs={**sample_config()["specs"], "electric_continuous_power_kw": None})
        record, mapping, rejected = replay.build_catalogue_record(config)
        self.assertIsNone(replay._get(record, "performance.electric_motor_continuous_power_w"))
        self.assertNotIn("performance.electric_motor_continuous_power_w",
                         [entry["engine_path"] for entry in mapping])

    def test_missing_de_mass_blocks(self):
        config = sample_config(specs={**sample_config()["specs"], "gross_vehicle_weight_kg": None})
        case = replay.build_engine_case(config, sample_row(market="DE", source_market="DE"), "2026-12-16")
        self.assertEqual(case["missing_required"], ["dimensions.max_permissible_mass_kg"])

    def test_de_does_not_require_continuous_power(self):
        config = sample_config(specs={**sample_config()["specs"], "electric_continuous_power_kw": None})
        case = replay.build_engine_case(config, sample_row(market="DE", source_market="DE"), "2026-12-16")
        self.assertEqual(case["missing_required"], [])

    def test_unit_conversions_are_explicit(self):
        record, mapping, _ = replay.build_catalogue_record(sample_config())
        self.assertEqual(replay._get(record, "performance.electric_motor_continuous_power_w"), 150000.0)
        self.assertEqual(replay._get(record, "energy.consumption_wh_km.wltp_combined"), 180.0)
        by_path = {entry["engine_path"]: entry for entry in mapping}
        self.assertEqual(by_path["performance.electric_motor_continuous_power_w"]["conversion"], "kw_to_w")
        self.assertEqual(by_path["energy.consumption_wh_km.wltp_combined"]["conversion"], "kwh_100km_to_wh_km")

    def test_battery_and_peak_power_are_not_mapped(self):
        record, mapping, _ = replay.build_catalogue_record(sample_config())
        paths = [entry["engine_path"] for entry in mapping]
        self.assertFalse(any("battery" in path for path in paths))
        self.assertNotIn("performance.power_w", paths)
        self.assertNotIn("battery", replay._canonical(record))

    def test_measured_consumption_is_real_world_not_wltp(self):
        specs = {**sample_config()["specs"], "measured_consumption_kwh_100km": 20.0}
        record, _, _ = replay.build_catalogue_record(sample_config(specs=specs))
        self.assertEqual(replay._get(record, "energy.consumption_wh_km.real_world"), 200.0)
        self.assertEqual(replay._get(record, "energy.consumption_wh_km.wltp_combined"), 180.0)

    def test_observed_registration_date_is_preserved(self):
        config = {**sample_config(), "registration": {"first_registration_date": "2024-05-02"}}
        case = replay.build_engine_case(config, sample_row(), "2026-12-16")
        self.assertEqual(case["described_registration_date"], "2024-05-02")
        self.assertIsNone(case["scenario_registration_date"])

    def test_no_offers_are_invented_from_gross_prices(self):
        record, _, _ = replay.build_catalogue_record(sample_config())
        self.assertNotIn("offers", record)


class DateTests(unittest.TestCase):
    def test_incomplete_or_invalid_dates_are_refused(self):
        for value in (None, "", "2026", "2026-13", "2026-00", "not-a-date", "2026-1"):
            with self.subTest(value=value):
                valid, precision = replay.validate_source_date(value)
                self.assertFalse(valid)
                self.assertEqual(precision, "UNKNOWN")

    def test_month_and_day_dates_are_accepted_with_precision(self):
        self.assertEqual(replay.validate_source_date("2026-11"), (True, "MONTH"))
        self.assertEqual(replay.validate_source_date("2026-11-05"), (True, "DAY"))


class ProvenanceTests(unittest.TestCase):
    def test_wrong_country_offer_is_a_market_leak(self):
        row = sample_row(cohort="MONTH", source_market="DE")
        self.assertTrue(replay.price_provenance_flags(row)["market_leak"])

    def test_bdp_is_disclosed_but_flagged_when_relabelled(self):
        disclosed = sample_row(cohort="bdp_foreign_reference", source_market="DE",
                               origin="bdp_foreign_reference")
        flags = replay.price_provenance_flags(disclosed)
        self.assertFalse(flags["market_leak"])
        self.assertTrue(flags["bdp_disclosed"])
        relabelled = {**disclosed, "source_market": "AT"}
        self.assertTrue(replay.price_provenance_flags(relabelled)["market_leak"])
        not_indicative = {**disclosed, "indicative_only": False}
        self.assertTrue(replay.price_provenance_flags(not_indicative)["market_leak"])

    def test_local_row_with_foreign_source_is_a_leak(self):
        self.assertTrue(replay.price_provenance_flags(sample_row(source_market="DE"))["market_leak"])
        self.assertFalse(replay.price_provenance_flags(sample_row())["market_leak"])


class OwnershipTests(unittest.TestCase):
    def test_missing_ownership_inputs_block(self):
        de = replay.ownership_plan("DE", "DE", 45000)
        self.assertFalse(de["eligible"])
        self.assertIn("AT/EUR", de["reason"])
        foreign = replay.ownership_plan("AT", "DE", 40000)
        self.assertFalse(foreign["eligible"])
        self.assertIn("must not be relabelled", foreign["reason"])
        no_price = replay.ownership_plan("AT", "AT", None)
        self.assertFalse(no_price["eligible"])

    def test_local_at_price_enables_ownership_scenario(self):
        plan = replay.ownership_plan("AT", "AT", 40000)
        self.assertTrue(plan["eligible"])
        self.assertEqual(plan["acquisition_price_eur"], 40000.0)


class ArithmeticTests(unittest.TestCase):
    def result(self, **overrides):
        base = {
            "nova_eur": 0.0, "motor_tax_horizon_eur": 2151.0, "energy_5y_eur": 3633.75,
            "maintenance_5y_eur": 750, "insurance_5y_eur": 4500, "tyres_5y_eur": 2000.0,
            "inspection_5y_eur": 94.0, "total_5y_eur": 13128.75, "monthly_eur": 218.81,
            "operating_eur_per_km": 0.17505,
        }
        base.update(overrides)
        return base

    def test_receipt_arithmetic_reconciles(self):
        metrics = replay.receipt_metrics(self.result())
        self.assertEqual(metrics["total_cents"], 1312875)
        self.assertEqual(sum(metrics["components_cents"].values()), metrics["total_cents"])
        self.assertEqual(metrics["components_delta_cents"], 0)
        self.assertLessEqual(abs(metrics["monthly_delta_cents"]), 1)
        self.assertLessEqual(abs(metrics["per_km_delta_eur"]), 1e-9)

    def test_component_delta_is_reported_not_hidden(self):
        metrics = replay.receipt_metrics(self.result(maintenance_5y_eur=755))
        self.assertEqual(metrics["components_delta_cents"], 500)

    def test_cents_use_half_up_rounding(self):
        self.assertEqual(replay._cents(1.005), 101)
        self.assertEqual(replay._cents(2.675), 268)

    def test_nonfinite_results_are_never_successes(self):
        for value in (float("nan"), float("inf"), None, "12"):
            with self.subTest(value=value):
                self.assertTrue(replay.nonfinite_components(self.result(energy_5y_eur=value)))
        self.assertEqual(replay.nonfinite_components(self.result()), [])


class IsolationTests(unittest.TestCase):
    def test_case_building_does_not_mutate_inventory_config(self):
        config = sample_config()
        before = json.dumps(config, sort_keys=True)
        replay.build_engine_case(config, sample_row(), "2026-12-16")
        self.assertEqual(json.dumps(config, sort_keys=True), before)

    def test_two_cases_from_one_config_are_independent(self):
        config = sample_config()
        first = replay.build_engine_case(config, sample_row(), "2026-12-16")
        second = replay.build_engine_case(config, sample_row(market="DE", source_market="DE"), "2026-12-16")
        first["minimal_input"]["dimensions"]["own_weight_kg"] = 1.0
        self.assertEqual(second["minimal_input"]["dimensions"]["own_weight_kg"], 1800.0)
        self.assertEqual(config["specs"]["at_own_weight_kg"], 1800.0)


@unittest.skipUnless(ENGINE_AVAILABLE, "CARAUTOPSY_ENGINE_ROOT is not set to a pinned engine checkout")
class EngineIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine_root = ENGINE_ROOT
        at = replay.build_engine_case(sample_config(config_id="test.at.integration.bev"),
                                      sample_row(), "2026-12-16")
        de = replay.build_engine_case(
            sample_config(config_id="test.de.integration.bev"),
            sample_row(market="DE", cohort="STRICT", source_market="DE", price=45000,
                       ca_id="ca.test0002", config_id="test.de.integration.bev"), "2026-12-16")
        cls.cases = [at, de]

    def test_real_engine_runs_at_and_de(self):
        out = replay.run_engine_cases(self.engine_root, self.cases)
        self.assertEqual(len(out["receipts"]), 2)
        for receipt in out["receipts"]:
            with self.subTest(key=receipt["key"]):
                self.assertEqual(receipt["status"], "OK", receipt["reason"])
                self.assertTrue(receipt["engine_called"])
                result = receipt["result"]
                self.assertTrue(result["country_pack"].startswith(receipt["market"] + "@"))
                self.assertEqual(result["currency"], "EUR")
                self.assertEqual(result["inputs"], {"annual_km": 15000, "years": 5})
                self.assertEqual(result["first_registration_date_source"], "scenario")
                self.assertFalse(replay.nonfinite_components(result))
                canonical = json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
                self.assertEqual(receipt["result_sha256"],
                                 hashlib.sha256(canonical.encode("utf-8")).hexdigest())

    def test_repeated_runs_are_isolated_and_identical(self):
        first = replay.run_engine_cases(self.engine_root, self.cases)
        second = replay.run_engine_cases(self.engine_root, self.cases)
        self.assertEqual([r["result_sha256"] for r in first["receipts"]],
                         [r["result_sha256"] for r in second["receipts"]])
        self.assertEqual(first["env"]["module_paths"], second["env"]["module_paths"])

    def test_module_paths_resolve_inside_pinned_tree(self):
        out = replay.run_engine_cases(self.engine_root, self.cases[:1])
        paths = out["env"]["module_paths"]
        self.assertTrue(paths)
        for name, path in paths.items():
            with self.subTest(module=name):
                self.assertFalse(Path(path).is_absolute())
                self.assertTrue((Path(self.engine_root) / path).is_file())

    def test_one_engine_failure_does_not_hide_the_other_case(self):
        broken = copy.deepcopy(self.cases[0])
        broken["key"] = "AT|broken|ca.broken"
        broken["minimal_input"]["dimensions"]["max_permissible_mass_kg"] = 99999.0
        out = replay.run_engine_cases(self.engine_root, [broken, self.cases[1]])
        statuses = {r["key"]: r["status"] for r in out["receipts"]}
        self.assertEqual(statuses["AT|broken|ca.broken"], "ERROR")
        self.assertEqual(statuses[self.cases[1]["key"]], "OK")


if __name__ == "__main__":
    unittest.main()
