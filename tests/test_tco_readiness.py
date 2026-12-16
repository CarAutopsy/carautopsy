import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from validate_tco_readiness import validate_variant_readiness, validate_catalog_readiness


def vehicle(powertrain="ice_petrol"):
    record = {
        "variant_id": "test.vehicle",
        "identity": {"powertrain": powertrain, "vehicle_class": "M1"},
        "registration": {"record_level": "instance", "first_registration_date": "2026-01-01"},
        "dimensions": {"max_permissible_mass_kg": 2000},
        "emissions": {"co2_wltp_gpkm": 150},
        "performance": {"combustion_engine_power_w": 100000},
        "extensions": {"fuel_consumption_l_100km": {"real_world": 6.0}},
        "offers": [{"country": "AT", "currency": "EUR", "purchase_price_excl_vat_eur": 20000}],
    }
    if powertrain == "bev":
        record["performance"] = {"electric_motor_continuous_power_w": 100000}
        record["dimensions"]["own_weight_kg"] = 1800
        record["energy"] = {"consumption_wh_km": {"real_world": 160}}
        record.pop("extensions")
        record.pop("offers")
        record["emissions"] = {"co2_wltp_gpkm": 0}
    if powertrain == "phev":
        record["emissions"]["co2_wltp_weighted_combined_gpkm"] = 30
    return record


class TcoReadinessTests(unittest.TestCase):
    def test_2028_ice_uses_the_at_offer_for_nova_and_list_price(self):
        from tco_engine import calculate_tco, load_country_config
        taxes, defaults, inspections = load_country_config(ROOT)
        record = vehicle()
        record["registration"]["first_registration_date"] = "2028-01-01"
        for country, currency, minor in (("GB", "GBP", 1730000), ("DE", "EUR", 2380000),
                                         ("CH", "CHF", 2120000)):
            foreign = {"country": country, "currency": currency, "list_price_minor": minor,
                       "purchase_price_excl_vat_eur": 20000}
            for market_field in ("country", "market"):
                austrian = {market_field: "AT", "currency": "EUR", "list_price_minor": 3600000,
                            "purchase_price_excl_vat_eur": 30000}
                for offers in ([foreign, austrian], [austrian, foreign]):
                    with self.subTest(country=country, market_field=market_field, offers=offers):
                        record["offers"] = offers
                        self.assertEqual(validate_variant_readiness(record, taxes), [])
                        result = calculate_tco(record, taxes, defaults, inspections, allow_draft=True)
                        self.assertEqual(result["nova_eur"], 3550.0)
                        self.assertEqual(result["list_price_eur"], 36000.0)

    def test_2028_ice_refuses_missing_ambiguous_or_invalid_at_prices(self):
        from tco_engine import calculate_tco, load_country_config
        taxes, defaults, inspections = load_country_config(ROOT)
        record = vehicle()
        record["registration"]["first_registration_date"] = "2028-01-01"
        austrian = record["offers"][0]
        foreign = {**austrian, "country": "DE"}
        cases = (
            ([foreign], "AT/EUR"),
            ([{"purchase_price_excl_vat_eur": 20000}], "AT/EUR"),
            ([{**austrian, "currency": "CHF"}], "AT/EUR"),
            ([{**austrian, "market": "DE"}], "AT/EUR"),
            ([austrian, {**austrian, "purchase_price_excl_vat_eur": 30000}], "AT/EUR"),
            ([foreign, {**austrian, "purchase_price_excl_vat_eur": float("nan")}],
             "purchase_price_excl_vat_eur"),
            ([foreign, {**austrian, "list_price_minor": "3600000"}], "list_price_minor"),
        )
        for offers, message in cases:
            with self.subTest(offers=offers):
                record["offers"] = offers
                self.assertTrue(any(message in issue for issue in validate_variant_readiness(record, taxes)))
                with self.assertRaisesRegex(ValueError, message):
                    calculate_tco(record, taxes, defaults, inspections, allow_draft=True)

    def test_bev_without_at_offer_has_no_eur_list_price(self):
        from tco_engine import calculate_tco, load_country_config
        taxes, defaults, inspections = load_country_config(ROOT)
        record = vehicle("bev")
        record["offers"] = [{"country": "GB", "currency": "GBP", "list_price_minor": 1730000}]
        self.assertEqual(validate_variant_readiness(record, taxes), [])
        result = calculate_tco(record, taxes, defaults, inspections, allow_draft=True)
        self.assertEqual(result["nova_eur"], 0.0)
        self.assertIsNone(result["list_price_eur"])

    def test_complete_ice_record_is_ready(self):
        self.assertEqual(validate_variant_readiness(vehicle()), [])

    def test_nova_price_is_required_on_the_austrian_offer(self):
        record = vehicle()
        record["offers"] = [{"country": "DE", "currency": "EUR"},
                            {"country": "AT", "currency": "EUR", "purchase_price_excl_vat_eur": 20000}]
        self.assertEqual(validate_variant_readiness(record), [])
        record["offers"][0]["purchase_price_excl_vat_eur"] = record["offers"][1].pop("purchase_price_excl_vat_eur")
        self.assertTrue(any("AT/EUR offer purchase_price_excl_vat_eur" in issue
                            for issue in validate_variant_readiness(record)))

    def test_complete_bev_record_does_not_require_nova_price_or_combustion_power(self):
        self.assertEqual(validate_variant_readiness(vehicle("bev")), [])

    def test_phev_requires_weighted_co2(self):
        record = vehicle("phev")
        del record["emissions"]["co2_wltp_weighted_combined_gpkm"]
        self.assertIn("emissions.co2_wltp_weighted_combined_gpkm",
                      validate_variant_readiness(record))

    def test_missing_tax_inputs_are_reported_without_defaults(self):
        record = vehicle()
        del record["registration"]
        del record["performance"]["combustion_engine_power_w"]
        issues = validate_variant_readiness(record)
        self.assertIn("registration.first_registration_date", issues)
        self.assertIn("performance.combustion_engine_power_w", issues)

    def test_fcev_is_not_tco_supported_even_though_nova_exempt(self):
        record = vehicle()
        record["identity"]["powertrain"] = "fcev"
        issues = validate_variant_readiness(record)
        self.assertTrue(any(x.startswith("unsupported identity.powertrain") for x in issues))

    def test_unsupported_vehicle_class_and_powertrain_fail_readiness(self):
        record = vehicle()
        record["identity"]["vehicle_class"] = "N1"
        record["identity"]["powertrain"] = "unknown"
        issues = validate_variant_readiness(record)
        self.assertTrue(any(x.startswith("unsupported identity.vehicle_class") for x in issues))
        self.assertTrue(any(x.startswith("unsupported identity.powertrain") for x in issues))

    def test_catalog_reports_invalid_json_and_sparse_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "broken.json").write_text("{", encoding="utf-8")
            (root / "sparse.json").write_text(json.dumps({"variant_id": "sparse"}), encoding="utf-8")
            findings = validate_catalog_readiness(root)
        self.assertEqual(len(findings), 2)
        self.assertTrue(any("invalid JSON" in issue for f in findings for issue in f["issues"]))
        self.assertTrue(any("identity.powertrain" in issue for f in findings for issue in f["issues"]))

    def test_wltp_only_combustion_consumption_is_ready(self):
        record = vehicle()
        record["extensions"]["fuel_consumption_l_100km"] = {"wltp_combined": 8.0}
        self.assertEqual(validate_variant_readiness(record), [])

    def test_engine_mass_limit_boundary_is_enforced(self):
        record = vehicle()
        record["dimensions"]["max_permissible_mass_kg"] = 3500
        self.assertEqual(validate_variant_readiness(record), [])
        record["dimensions"]["max_permissible_mass_kg"] = 3500.1
        self.assertTrue(any("3500 kg" in issue for issue in validate_variant_readiness(record)))

    def test_malformed_nested_identity_is_reported_without_crashing(self):
        for identity in ("Honda", ["ice_petrol"], {"powertrain": ["ice_petrol"], "vehicle_class": "M1"}):
            record = vehicle()
            record["identity"] = identity
            issues = validate_variant_readiness(record)
            self.assertTrue(issues)

    def test_invalid_numeric_and_date_inputs_are_reported(self):
        record = vehicle()
        record["registration"]["first_registration_date"] = "not-a-date"
        record["dimensions"]["max_permissible_mass_kg"] = "2000"
        record["performance"]["combustion_engine_power_w"] = float("nan")
        record["extensions"]["fuel_consumption_l_100km"]["real_world"] = {"value": 6}
        issues = validate_variant_readiness(record)
        self.assertTrue(any("ISO date" in issue for issue in issues))
        self.assertTrue(any("max_permissible_mass_kg" in issue for issue in issues))
        self.assertTrue(any("combustion_engine_power_w" in issue for issue in issues))
        self.assertTrue(any("fuel_consumption" in issue for issue in issues))

    def test_tax_schedule_coverage_is_checked_when_tax_pack_is_supplied(self):
        from tco_engine import load_country_config
        taxes, _, _ = load_country_config(ROOT)
        record = vehicle()
        # 2030 has no ICE rule in the pack; 2028 has both (VersStG § 6 table, CA-ATTAX-E).
        record["registration"]["first_registration_date"] = "2030-01-01"
        self.assertTrue(any("Motor-tax ICE rules unavailable" in issue
                            for issue in validate_variant_readiness(record, taxes)))
        record["registration"]["first_registration_date"] = "2028-01-01"
        self.assertEqual(validate_variant_readiness(record, taxes), [])
        record["identity"]["powertrain"] = "phev"
        record["emissions"]["co2_wltp_weighted_combined_gpkm"] = 30
        self.assertEqual(validate_variant_readiness(record, taxes), [])

    def test_malformed_powertrain_with_tax_pack_does_not_abort_readiness(self):
        from tco_engine import load_country_config
        taxes, _, _ = load_country_config(ROOT)
        for malformed in (["ice_petrol"], {"type": "ice_petrol"}, None):
            record = vehicle()
            record["identity"]["powertrain"] = malformed
            issues = validate_variant_readiness(record, taxes)
            self.assertIn("identity.powertrain must be a string", issues)

    def test_own_weight_above_max_permissible_mass_fails_closed(self):
        # Shape of the 114 EEA records: running-order mass stored as the
        # maximum, WLTP test mass (larger) stored as the own weight.
        for powertrain in ("bev", "ice_petrol"):
            record = vehicle(powertrain)
            record["dimensions"] = {"max_permissible_mass_kg": 1745, "own_weight_kg": 1832}
            issues = validate_variant_readiness(record)
            self.assertTrue(
                any(i.startswith("dimensions.own_weight_kg exceeds dimensions.max_permissible_mass_kg")
                    for i in issues), (powertrain, issues))

    def test_consistent_mass_inputs_pass_including_equal_values(self):
        for own in (1800, 2000):
            record = vehicle("bev")
            record["dimensions"] = {"max_permissible_mass_kg": 2000, "own_weight_kg": own}
            self.assertEqual(validate_variant_readiness(record), [], own)

    def test_mass_invariant_does_not_invent_or_mask_missing_values(self):
        record = vehicle("bev")
        record["dimensions"] = {"max_permissible_mass_kg": 2000}
        issues = validate_variant_readiness(record)
        self.assertIn("dimensions.own_weight_kg", issues)
        self.assertFalse(any("exceeds dimensions.max_permissible_mass_kg" in i for i in issues))
        self.assertNotIn("own_weight_kg", record["dimensions"])

    def test_strict_cli_fails_but_advisory_cli_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "sparse.json").write_text(json.dumps({"variant_id": "sparse"}), encoding="utf-8")
            base = [sys.executable, str(ROOT / "scripts" / "validate_tco_readiness.py"),
                    "--catalog-dir", tmp]
            advisory = subprocess.run(base, capture_output=True, text=True, check=False)
            strict = subprocess.run(base + ["--strict"], capture_output=True, text=True, check=False)
        self.assertEqual(advisory.returncode, 0, advisory.stderr)
        self.assertIn("need input completion", advisory.stdout)
        self.assertEqual(strict.returncode, 1)

    def test_model_mode_separates_static_model_readiness_from_registration_date(self):
        record = vehicle("bev")
        del record["registration"]
        self.assertEqual(validate_variant_readiness(record), ["registration.first_registration_date"])
        self.assertEqual(validate_variant_readiness(record, mode="model"), [])

    def test_scenario_registration_date_enables_calculation_readiness_without_mutation(self):
        record = vehicle("ice_petrol")
        del record["registration"]
        snapshot = json.dumps(record, sort_keys=True)
        self.assertEqual(
            validate_variant_readiness(record, scenario_registration_date="2026-01-15"),
            [],
        )
        self.assertEqual(json.dumps(record, sort_keys=True), snapshot)

    def test_evidenced_registration_date_is_preserved_and_not_overridden(self):
        from tco_engine import load_country_config
        taxes, _, _ = load_country_config(ROOT)
        record = vehicle("ice_petrol")
        record["registration"]["first_registration_date"] = "2099-01-01"
        issues = validate_variant_readiness(
            record,
            taxes,
            scenario_registration_date="2026-01-15",
        )
        self.assertTrue(any("2099" in issue for issue in issues), issues)

    def test_dataset_year_proxy_is_never_accepted_as_registration_date(self):
        # EEA mappers (#227) record the reporting year only as a labelled proxy.
        record = vehicle("ice_petrol")
        record["registration"] = {"dataset_year_proxy": {
            "dataset_year": 2018, "basis": "EEA reporting (dataset) year",
            "is_first_registration_date": False}}
        self.assertEqual(validate_variant_readiness(record), ["registration.first_registration_date"])
        self.assertEqual(validate_variant_readiness(record, mode="model"), [])
        self.assertEqual(validate_variant_readiness(record, scenario_registration_date="2026-01-15"), [])

    def test_malformed_scenario_registration_date_fails_closed(self):
        record = vehicle("bev")
        del record["registration"]
        for bad in ("15.01.2026", "2026-01-15T00:00:00Z", "2026-01-15-extra", True):
            issues = validate_variant_readiness(record, scenario_registration_date=bad)
            self.assertIn("scenario_registration_date must be a valid ISO date", issues, bad)

    def test_cli_model_mode_and_scenario_registration_date(self):
        record = vehicle("bev")
        del record["registration"]
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "model.json").write_text(json.dumps(record), encoding="utf-8")
            script = str(ROOT / "scripts" / "validate_tco_readiness.py")
            model_run = subprocess.run(
                [sys.executable, script, "--catalog-dir", tmp, "--mode", "model", "--strict"],
                capture_output=True, text=True, check=False,
            )
            calc_run = subprocess.run(
                [sys.executable, script, "--catalog-dir", tmp,
                 "--scenario-registration-date", "2026-01-15", "--strict"],
                capture_output=True, text=True, check=False,
            )
        self.assertEqual(model_run.returncode, 0, model_run.stdout + model_run.stderr)
        self.assertEqual(calc_run.returncode, 0, calc_run.stdout + calc_run.stderr)


if __name__ == "__main__":
    unittest.main()
