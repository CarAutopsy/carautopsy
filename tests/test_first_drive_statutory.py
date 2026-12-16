"""Synthetic Austrian FIRST DRIVE regressions against the shared TCO engine."""
import copy
from datetime import date, datetime
from pathlib import Path
import unittest

from engine.countries.at import motor_tax_for_period, section_57a_due_dates
from engine.tyres import parse_tyre_size
from scripts.tco_engine import calculate_tco, load_country_config


ROOT = Path(__file__).resolve().parents[1]


def vehicle(powertrain="bev", registered="2026-01-01", kw=150, kg=2000, co2=130, net=30000):
    return {
        "identity": {"powertrain": powertrain, "vehicle_class": "M1"},
        "registration": {"record_level": "instance", "first_registration_date": registered},
        "performance": {"power_w": 999999, "combustion_engine_power_w": kw * 1000,
                        "electric_motor_continuous_power_w": kw * 1000},
        "dimensions": {"own_weight_kg": kg, "max_permissible_mass_kg": 3500},
        "emissions": {"co2_wltp_gpkm": co2 if powertrain != "phev" else 999,
                      "co2_wltp_weighted_combined_gpkm": co2},
        "offers": [{"country": "AT", "currency": "EUR", "purchase_price_excl_vat_eur": net}],
        "energy": {"consumption_wh_km": {"wltp_combined": 180, "electric_mode": 180}},
        "extensions": {"fuel_consumption_l_100km": {"real_world": 6, "charge_sustaining": 6}},
    }


class FirstDriveStatutoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.taxes, cls.defaults, cls.inspections = load_country_config(ROOT)

    def run_engine(self, v, *, annual_km=15000, **kwargs):
        defaults = copy.deepcopy(self.defaults)
        defaults.update(horizon_years_default=1, annual_km_default=annual_km)
        defaults["electricity"]["default_tariff_eur_kwh"] = 0.18
        defaults.setdefault("phev_electric_share", 0.5)
        return calculate_tco(v, self.taxes, defaults, self.inspections, allow_draft=True, **kwargs)

    def period(self, v, start, end):
        return motor_tax_for_period(v, self.taxes, date.fromisoformat(start), date.fromisoformat(end))

    def test_power_kw_falls_back_to_powertrain_specific_power(self):
        for powertrain in ("bev", "ice_petrol"):
            with self.subTest(powertrain=powertrain):
                v = vehicle(powertrain)
                del v["performance"]["power_w"]
                self.assertEqual(self.run_engine(v)["power_kw"], 150.0)

    def test_fd_nova_commercial_rounding(self):
        # G09:REG-01..15; D08:REG-14/15; D09:A-01..07; D07:REG-17.
        cases = [
            (2026, 0, 40000, 0), (2026, 91, 30000, 0), (2026, 95, 25000, 0),
            (2026, 100, 30000, 250), (2026, 110, 30000, 850), (2026, 128, 30000, 1750),
            (2026, 128.5, 30000, 2050), (2026, 155, 30000, 3550),
            (2026, 156, 30000, 3630), (2026, 500, 50000, 67250),
            (2027, 88, 30000, 0), (2027, 128, 30000, 2050), (2027, 160, 30000, 4250),
            (2026, 130, 30000, 2050), (2026, 160, 30000, 4250),
            (2027, 130, 30000, 2050), (2028, 130, 30000, 2350), (2029, 130, 30000, 2650),
        ]
        for year, co2, net, expected in cases:
            with self.subTest(year=year, co2=co2, net=net):
                result = self.run_engine(vehicle("ice_petrol", f"{year}-01-01", co2=co2, net=net))
                self.assertEqual(result["nova_eur"], expected)

    def test_fd_nova_july_cutover_and_weighted_phev(self):
        for day in ("2024-12-31", "2025-06-30"):
            with self.subTest(day=day), self.assertRaisesRegex(ValueError, "NoVA rules unavailable"):
                self.run_engine(vehicle("ice_petrol", day))
        accepted = self.run_engine(vehicle("ice_petrol", "2025-07-01"))
        self.assertEqual(accepted["nova_eur"], 1750)
        self.assertEqual(self.run_engine(vehicle("phev", co2=55))["nova_eur"], 0)
        self.assertEqual(self.run_engine(vehicle())["nova_eur"], 0)

    def test_s021_corrected_nova_rounding_and_phev_classification(self):
        cases = [
            ("NR-08", "2026-01-01", 149, 3250),
            ("NR-09", "2026-01-01", 143, 2650),
            ("NR-10", "2026-01-01", 144, 2950),
            ("NR-11", "2026-01-01", 155, 3550),
            ("NR-12", "2026-01-01", 200, 9850),
            ("NR27-06", "2027-01-01", 141, 2950),
        ]
        for case, registered, co2, expected in cases:
            with self.subTest(case=case):
                result = self.run_engine(vehicle("ice_petrol", registered, co2=co2))
                self.assertEqual(result["nova_eur"], expected)
        self.assertEqual(self.run_engine(vehicle("phev", co2=55))["nova_eur"], 0)
        self.assertEqual(self.run_engine(vehicle("phev", co2=130))["nova_eur"], 2050)

    def test_s021_energy_uses_tariff_once_for_each_grid_measurement(self):
        defaults = copy.deepcopy(self.defaults)
        defaults["electricity"]["default_tariff_eur_kwh"] = 0.33
        defaults["annual_km_default"] = 15000
        defaults["horizon_years_default"] = 5
        for origin, consumption, expected in (
            ("wltp_combined", 153, 3786.75), ("real_world", 182, 4504.50),
            ("wltp_combined", 131, 3242.25), ("real_world", 164, 4059.00),
        ):
            with self.subTest(origin=origin, consumption=consumption):
                v = vehicle()
                v["energy"] = {"consumption_wh_km": {origin: consumption}, "consumption_boundary": "grid"}
                result = calculate_tco(v, self.taxes, defaults, self.inspections, allow_draft=True)
                self.assertEqual(result["energy_5y_eur"], expected)
                v["energy"]["charging_loss_fraction"] = 0.1
                with self.assertRaisesRegex(ValueError, "already includes charging losses"):
                    calculate_tco(v, self.taxes, defaults, self.inspections, allow_draft=True)

    def test_bundled_costs_keep_disjoint_lines_and_count_each_charge_once(self):
        v = vehicle(kw=40, kg=1000)
        separate = self.run_engine(v)
        bundled = self.run_engine(v, insurance_includes_motor_tax=True, maintenance_includes_tyres=True)
        self.assertEqual(bundled["motor_tax_horizon_eur"], 66.00)
        self.assertEqual(bundled["insurance_5y_eur"] + bundled["motor_tax_horizon_eur"],
                         separate["insurance_5y_eur"])
        self.assertEqual(bundled["maintenance_5y_eur"], separate["maintenance_5y_eur"])
        self.assertEqual(bundled["tyres_5y_eur"], 0)
        self.assertEqual(bundled["cost_provenance"]["tyres"], bundled["cost_provenance"]["maintenance"])
        expected = sum(bundled[key] for key in ("motor_tax_horizon_eur", "energy_5y_eur",
                                                "maintenance_5y_eur", "insurance_5y_eur", "inspection_5y_eur"))
        self.assertAlmostEqual(bundled["total_5y_eur"], expected)

    def test_bundled_premium_below_tax_and_non_boolean_flags_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "bundled premium is below"):
            self.run_engine(vehicle(kw=500, kg=3500), insurance_includes_motor_tax=True)
        for key in ("insurance_includes_motor_tax", "maintenance_includes_tyres"):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "flags must be booleans"):
                self.run_engine(vehicle(), **{key: "true"})

    def test_nova_prior_year_election_boundaries_and_transaction_kinds(self):
        for kind in ("domestic_delivery", "intra_eu_acquisition"):
            with self.subTest(kind=kind):
                v = vehicle("ice_petrol", registered="2026-01-01", co2=130, net=30000)
                v["offers"][0]["nova_transaction"] = {
                    "kind": kind,
                    "taxable_event_date": "2026-03-31",
                    "elect_prior_year": True,
                    "contract_date": "2025-11-30",
                    "contract_written": True,
                    "contract_irrevocable": True,
                }
                self.assertEqual(self.run_engine(v)["nova_eur"], 1750)


    def test_nova_prior_year_election_rejects_invalid_requests(self):
        base = {
            "kind": "domestic_delivery",
            "taxable_event_date": "2026-03-31",
            "elect_prior_year": True,
            "contract_date": "2025-11-30",
            "contract_written": True,
            "contract_irrevocable": True,
        }
        invalid = []
        for field, value in (
            ("contract_date", "2025-12-01"),
            ("taxable_event_date", "2026-04-01"),
            ("contract_date", None),
            ("contract_date", "not-a-date"),
            ("contract_date", "2024-11-30"),
            ("contract_written", False),
            ("contract_irrevocable", False),
            ("elect_prior_year", "true"),
            ("elect_prior_year", 1),
            ("kind", "import"),
            ("kind", []),
            ("taxable_event_date", "not-a-date"),
        ):
            item = dict(base)
            if value is None:
                item.pop(field)
            else:
                item[field] = value
            invalid.append(item)
        invalid.extend(({}, None, [], "invalid"))
        for transaction in invalid:
            with self.subTest(transaction=transaction):
                v = vehicle("ice_petrol", registered="2026-01-01", co2=130, net=30000)
                v["offers"][0]["nova_transaction"] = transaction
                with self.assertRaisesRegex(ValueError, "NoVA|nova_transaction|elect_prior_year"):
                    self.run_engine(v)

    def test_nova_explicit_event_date_and_legacy_fallback(self):
        for transaction, expected in (
            (
                {
                    "kind": "domestic_delivery",
                    "taxable_event_date": "2025-12-31",
                },
                1750,
            ),
            (
                {
                    "kind": "domestic_delivery",
                    "taxable_event_date": "2026-01-01",
                },
                2050,
            ),
            (None, 2050),
        ):
            with self.subTest(transaction=transaction):
                v = vehicle("ice_petrol", registered="2026-01-01", co2=130, net=30000)
                if transaction is not None:
                    v["offers"][0]["nova_transaction"] = transaction
                self.assertEqual(self.run_engine(v)["nova_eur"], expected)

    def test_nova_default_event_date_does_not_elect_prior_year(self):
        v = vehicle("ice_petrol", registered="2026-01-01", co2=130, net=30000)
        v["offers"][0]["nova_transaction"] = {
            "kind": "domestic_delivery",
            "taxable_event_date": "2026-03-31",
            "contract_date": "2025-11-30",
            "contract_written": True,
            "contract_irrevocable": True,
        }
        self.assertEqual(self.run_engine(v)["nova_eur"], 2050)
        v["offers"][0]["nova_transaction"]["elect_prior_year"] = False
        self.assertEqual(self.run_engine(v)["nova_eur"], 2050)

    def test_midyear_2025_election_boundaries_and_evidence(self):
        for kind in ("domestic_delivery", "intra_eu_acquisition"):
            for event_date, contract_date, should_pass in (
                ("2025-06-30", "2025-06-30", False),
                ("2025-07-01", "2025-06-30", True),
                ("2025-12-30", "2025-06-30", True),
                ("2025-12-31", "2025-06-30", False),
                ("2025-07-01", "2025-07-01", False),
                ("2026-01-01", "2025-06-30", False),
            ):
                with self.subTest(
                    kind=kind, event_date=event_date, contract_date=contract_date
                ):
                    v = vehicle("ice_petrol", registered="2025-12-30")
                    v["offers"][0]["nova_transaction"] = {
                        "kind": kind,
                        "taxable_event_date": event_date,
                        "contract_date": contract_date,
                        "contract_written": True,
                        "contract_irrevocable": True,
                        "elect_midyear_2025": True,
                    }
                    if should_pass:
                        self.assertEqual(self.run_engine(v)["nova_eur"], 1750)
                    else:
                        with self.assertRaisesRegex(ValueError, "Midyear 2025 NoVA election"):
                            self.run_engine(v)

            for evidence in (
                {},
                {"contract_written": True},
                {"contract_written": True, "contract_irrevocable": False},
                {"contract_written": 1, "contract_irrevocable": True},
            ):
                with self.subTest(kind=kind, evidence=evidence):
                    v = vehicle("ice_petrol", registered="2025-12-30")
                    v["offers"][0]["nova_transaction"] = {
                        "kind": kind,
                        "taxable_event_date": "2025-07-01",
                        "contract_date": "2025-06-30",
                        "elect_midyear_2025": True,
                        **evidence,
                    }
                    with self.assertRaisesRegex(ValueError, "Midyear 2025 NoVA election"):
                        self.run_engine(v)

    def test_midyear_election_flag_and_schedule_are_explicit(self):
        v = vehicle("ice_petrol", registered="2025-12-30")
        transaction = {
            "kind": "domestic_delivery",
            "taxable_event_date": "2025-07-01",
            "contract_date": "2025-06-30",
            "contract_written": True,
            "contract_irrevocable": True,
            "elect_midyear_2025": 1,
        }
        v["offers"][0]["nova_transaction"] = transaction
        with self.assertRaisesRegex(ValueError, "elect_midyear_2025 must be a bool"):
            self.run_engine(v)

        transaction["elect_midyear_2025"] = True
        transaction["elect_prior_year"] = True
        with self.assertRaisesRegex(ValueError, "NoVA elections are mutually exclusive"):
            self.run_engine(v)

        transaction.pop("elect_prior_year")
        taxes_without_midyear = copy.deepcopy(self.taxes)
        del taxes_without_midyear["nova"]["midyear_2025_prior_rules"]
        with self.assertRaisesRegex(ValueError, "Midyear 2025 NoVA rules unavailable"):
            calculate_tco(v, taxes_without_midyear, self.defaults, self.inspections, allow_draft=True)

        # The same eligible contract uses the ordinary tariff when the election is absent.
        del transaction["elect_midyear_2025"]
        result = calculate_tco(v, taxes_without_midyear, self.defaults, self.inspections, allow_draft=True)
        self.assertEqual(result["nova_eur"], 1750)

    def test_fd_ice_hev_minima_and_cohort(self):
        for powertrain in ("ice_petrol", "ice_diesel", "hev"):
            for kw, co2, expected in [(0, 0, 7.20), (68, 95, 10.08), (40, 121, 20.88),
                                      (64, 102, 7.20), (74, 121, 28.08),
                                      (140.4, 180.2, 119.52)]:
                with self.subTest(powertrain=powertrain, kw=kw, co2=co2):
                    result = self.run_engine(vehicle(powertrain, kw=kw, co2=co2))
                    self.assertEqual(result["motor_tax_monthly_eur"], expected)
        self.assertEqual(self.run_engine(vehicle("ice_petrol", "2027-01-01", kw=85, co2=122))
                         ["motor_tax_monthly_eur"], 39.60)

    def test_fd_phev_uses_combustion_power_weighted_co2_and_registration_year(self):
        for year, kw, co2, expected in [
            (2025, 112, 55, 68.40), (2026, 112, 55, 60.48), (2026, 110, 40, 48.24),
            (2026, 120, 30, 48.24), (2027, 120, 30, 48.96),
            (2028, 120, 30, 48.96), (2029, 120, 30, 49.68),
        ]:
            with self.subTest(year=year, kw=kw, co2=co2):
                v = vehicle("phev", f"{year}-07-01", kw=kw, co2=co2)
                result = self.run_engine(v, ownership_start="2030-01-01")
                self.assertEqual(result["motor_tax_monthly_eur"], expected)
                self.assertAlmostEqual(result["motor_tax_horizon_eur"], expected * 12)

    def test_fd_bev_minima_brackets_and_homologated_inputs(self):
        cases = [(40, 1000, 5.50), (50, 1100, 5.50), (55, 1100, 5.50),
                 (56, 1100, 5.75), (50, 1725, 19.75), (70, 1949, 30.22),
                 (89, 2125, 41.53), (153, 1979, 63.97), (100, 1800, 35.25),
                 (150, 2000, 63.25), (80, 1400, 16.25), (81, 1401, 16.63),
                 (105, 2100, 46.00), (106, 2101, 46.50)]
        for kw, kg, expected in cases:
            with self.subTest(kw=kw, kg=kg):
                v = vehicle(kw=kw, kg=kg)
                v["dimensions"]["kerb_weight_kg"] = kg + 500
                self.assertEqual(self.run_engine(v)["motor_tax_monthly_eur"], expected)
        self.assertEqual(self.run_engine(vehicle(kw=89, kg=2125))["motor_tax_horizon_eur"], 498.30)

    def test_fd_bev_effective_date_and_thirty_day_proration(self):
        v = vehicle(registered="2024-01-01")
        for start, end, expected in [
            ("2024-01-01", "2025-01-01", 0), ("2025-03-31", "2025-04-01", 0),
            ("2025-03-31", "2025-04-02", 2.11), ("2025-01-15", "2026-01-01", 569.25),
            ("2025-04-20", "2025-05-01", 23.19), ("2025-04-01", "2025-04-26", 52.71),
            ("2025-04-20", "2025-04-26", 12.65), ("2026-02-01", "2026-03-01", 63.25),
            ("2028-02-01", "2028-03-01", 63.25), ("2028-02-20", "2028-03-01", 23.19),
        ]:
            with self.subTest(start=start, end=end):
                self.assertEqual(self.period(v, start, end), expected)
        result = self.run_engine(v, ownership_start="2025-01-01")
        self.assertEqual(result["motor_tax_monthly_eur"], 0)
        self.assertEqual(result["motor_tax_horizon_eur"], 569.25)
        result = self.run_engine(v, ownership_start="2025-04-01")
        self.assertEqual(result["motor_tax_monthly_eur"], 63.25)
        self.assertEqual(result["motor_tax_horizon_eur"], 759)
        ice = vehicle("hev", kw=68, co2=95)
        self.assertEqual(self.period(ice, "2026-04-20", "2026-05-01"), 3.70)

    def test_fd_legacy_pickerl_period_boundaries(self):
        registration = date(2021, 5, 1)
        fifth_anniversary = date(2026, 5, 1)
        intervals = self.inspections["rules"]["intervals_years"]
        self.assertEqual(section_57a_due_dates(registration, registration, fifth_anniversary, intervals),
                         [date(2024, 5, 1)])
        self.assertEqual(section_57a_due_dates(registration, fifth_anniversary, date(2027, 5, 1), intervals),
                         [fifth_anniversary])

    def test_fd_grid_and_battery_measurement_boundaries(self):
        v = vehicle()
        self.assertEqual(self.run_engine(v)["energy_5y_eur"], 486)
        self.assertEqual(self.run_engine(v, annual_km=10000)["energy_5y_eur"], 324)
        v["energy"] = {"consumption_wh_km": {"real_world": 180}, "consumption_boundary": "battery"}
        for loss, expected in [(0, 486), (0.07, 522.58), (0.127, 556.70), (0.242, 641.16)]:
            with self.subTest(loss=loss):
                v["energy"]["charging_loss_fraction"] = loss
                self.assertEqual(self.run_engine(v)["energy_5y_eur"], expected)
        v["energy"] = {"consumption_wh_km": {"real_world": 200}, "consumption_boundary": "grid"}
        self.assertEqual(self.run_engine(v)["energy_5y_eur"], 540)
        for source, boundary, loss in [
            ("wltp_combined", "grid", 0.1), ("wltp_combined", "battery", 0.1),
            ("real_world", "unknown", 0.1), ("real_world", "battery", None),
            ("real_world", "battery", -0.1), ("real_world", "battery", 1),
            ("real_world", "battery", True), ("real_world", "battery", float("nan")),
        ]:
            with self.subTest(source=source, boundary=boundary, loss=loss):
                v["energy"] = {"consumption_wh_km": {source: 180}, "consumption_boundary": boundary,
                               "charging_loss_fraction": loss}
                with self.assertRaisesRegex(ValueError, "charging loss|measurement boundary"):
                    self.run_engine(v)

    def test_fd_tyre_service_description(self):
        self.assertEqual(parse_tyre_size("205/55 R16 91V"), (205, 55, 16, 91, "V"))
        self.assertEqual(parse_tyre_size("235/55R19 105W XL"), (235, 55, 19, 105, "W"))
        self.assertEqual(self.run_engine(vehicle(), tyre_size="205/55 R16 91V")["tyres_5y_eur"],
                         self.run_engine(vehicle())["tyres_5y_eur"])
        for bad in ("205/55/R16 91V", "205/55R1691V", "205/55 R16", "205/55 R16 91",
                    "205/55 R16 9V", "205/55 R16 91I", "205/55 R16 91V junk", 205):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "tyre size"):
                self.run_engine(vehicle(), tyre_size=bad)

    def test_fd_invalid_statutory_inputs(self):
        for group, field in [("performance", "electric_motor_continuous_power_w"),
                             ("dimensions", "own_weight_kg")]:
            for value in (None, True, -1, "150", float("inf")):
                with self.subTest(group=group, field=field, value=value):
                    v = vehicle()
                    v[group][field] = value
                    with self.assertRaises(ValueError):
                        self.run_engine(v)
        v = vehicle()
        with self.assertRaisesRegex(ValueError, "NoVA rules unavailable"):
            self.run_engine(vehicle("ice_petrol", "2020-09-30"))
        with self.assertRaisesRegex(ValueError, "Invalid motor-tax coverage period"):
            self.period(v, "2026-01-01", "2026-01-01")
        with self.assertRaisesRegex(ValueError, "Invalid motor-tax coverage period"):
            self.period(v, "2025-12-31", "2026-02-01")
        with self.assertRaisesRegex(ValueError, "coverage requires date"):
            motor_tax_for_period(v, self.taxes, datetime(2026, 1, 1), date(2026, 2, 1))


if __name__ == "__main__":
    unittest.main()
