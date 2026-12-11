"""A scenario registration date reaches every tax and inspection calculation (#228 x #223).

For a vehicle without an observed first-registration date, passing the date as
``scenario_registration_date`` must give exactly the costs, tax, horizon tax and
inspection schedule of the same vehicle with that date observed. Only the
date-provenance fields may differ.
"""
import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

from tco_engine import calculate_tco, load_country_config  # noqa: E402

PROVENANCE_ONLY = {"production_year", "first_registration_date_source", "scenario_registration_date"}


def vehicle(pt, first, country):
    v = {
        "variant_id": f"{country}-{pt}",
        "identity": {"make": "T", "model": "C", "powertrain": pt, "vehicle_class": "M1"},
        "registration": {"record_level": "instance", "first_registration_date": first},
        "performance": {"power_w": 100000, "combustion_engine_power_w": 140000,
                        "electric_motor_continuous_power_w": 60000},
        "dimensions": {"own_weight_kg": 1450, "max_permissible_mass_kg": 2000},
        "emissions": {"co2_wltp_gpkm": 128, "co2_wltp_weighted_combined_gpkm": 30},
        "extensions": {"engine_displacement_cm3": 1498, "fuel_consumption_l_100km": {"real_world": 6}},
        "offers": [{"country": country, "currency": "EUR", "purchase_price_excl_vat_eur": 20000,
                    "list_price_minor": 2400000}],
    }
    if pt == "bev":
        v["energy"] = {"consumption_wh_km": {"real_world": 180}}
        v["emissions"] = {"co2_wltp_gpkm": 0}
    if pt == "phev":
        # PHEV evidence (PR #321 re-audit finding 5): the engine refuses
        # generic WLTP combined figures for PHEV energy; explicit electric-mode
        # and charge-sustaining consumption values are the only supported
        # inputs, and the scenario must carry an explicit electric share.
        v["energy"] = {"consumption_wh_km": {"electric_mode": 180}}
        v["extensions"]["fuel_consumption_l_100km"]["charge_sustaining"] = 5.0
        v["extensions"]["ignition_type"] = "spark"
    return v


CASES = [
    # (country, powertrain, date, ownership_start)
    ("AT", "bev", "2026-01-15", None),
    ("AT", "ice_petrol", "2026-01-15", None),
    ("AT", "phev", "2026-01-15", None),
    ("DE", "bev", "2025-06-01", None),           # inside the § 3d exemption
    ("DE", "ice_petrol", "2026-03-01", None),
    ("DE", "ice_petrol", "2026-03-01", "2027-06-01"),
]


class ScenarioDatePropagation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packs = {c: load_country_config(ROOT, c) for c in ("AT", "DE")}

    def calc(self, country, v, **kw):
        t, d, i = self.packs[country]
        share = kw.pop("phev_electric_share", None)
        if share is not None:
            d = copy.deepcopy(d)
            d["phev_electric_share"] = share
        return calculate_tco(v, t, d, i, allow_draft=True, country=country, **kw)

    def scenario_kw(self, country, pt, start=None):
        """Keyword arguments for one case; PHEV scenarios carry an explicit share."""
        kw = {"ownership_start": start} if start else {}
        if pt == "phev":
            kw["phev_electric_share"] = 0.6
        return kw

    def test_scenario_only_equals_observed(self):
        for country, pt, first, start in CASES:
            with self.subTest(country=country, pt=pt, first=first, ownership_start=start):
                kw = self.scenario_kw(country, pt, start)
                observed = self.calc(country, vehicle(pt, first, country), **kw)
                bare = vehicle(pt, first, country)
                del bare["registration"]
                before = copy.deepcopy(bare)
                scenario = self.calc(country, bare, scenario_registration_date=first, **kw)
                self.assertEqual(bare, before)  # input not mutated
                self.assertEqual(scenario["first_registration_date_source"], "scenario")
                self.assertIsNone(scenario["production_year"])
                self.assertEqual(scenario["first_registration_date"], first)
                for key in observed.keys() - PROVENANCE_ONLY:
                    self.assertEqual(scenario[key], observed[key], key)

    def test_de_scenario_reaches_period_tax_and_hu(self):
        bev = vehicle("bev", None, "DE")
        del bev["registration"]
        r = self.calc("DE", bev, scenario_registration_date="2025-06-01")
        self.assertEqual(r["motor_tax_horizon_eur"], 0.0)  # whole horizon inside § 3d
        self.assertEqual(r["inspection_due_dates"][0], "2028-06-01")  # first HU after 36 months
        self.assertEqual(r["ownership_start"], "2025-06-01")

    def test_conflicting_scenario_date_is_refused_for_an_observed_vehicle(self):
        for country, pt, first, _ in CASES:
            with self.subTest(country=country, pt=pt):
                kw = self.scenario_kw(country, pt)
                plain = self.calc(country, vehicle(pt, first, country), **kw)
                self.assertEqual(plain["first_registration_date_source"], "observed")
                with self.assertRaisesRegex(ValueError, "conflicts with the observed vehicle"):
                    self.calc(country, vehicle(pt, first, country),
                              scenario_registration_date="2029-01-01", **kw)

    def test_no_date_refuses(self):
        for country in ("AT", "DE"):
            bare = vehicle("ice_petrol", None, country)
            del bare["registration"]
            with self.subTest(country), self.assertRaises(ValueError):
                self.calc(country, bare)


if __name__ == "__main__":
    unittest.main()
