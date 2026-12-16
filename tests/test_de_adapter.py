"""Germany (DE) adapter: known-answer vectors V01-V28 from CarAutopsy #211.

Every expected value is hand-checkable from the retained statute text in
docs/evidence/de-tax-pack/retained-20261203/ (see the retrieval register).
"""
import copy
import hashlib
import re
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

from engine import provenance as prov  # noqa: E402
from engine.countries import get_adapter, supported_countries  # noqa: E402
from engine.countries import de  # noqa: E402
from tco_engine import calculate_tco, load_country_config  # noqa: E402

EVIDENCE = ROOT / "docs" / "evidence" / "de-tax-pack" / "retained-20261203"


def car(pt="ice_petrol", ccm=1498, co2=128, first="2026-03-01", mass=2000, vehicle_class="M1"):
    v = {
        "variant_id": "de-test",
        "identity": {"make": "T", "model": "C", "powertrain": pt, "vehicle_class": vehicle_class},
        "registration": {"record_level": "instance", "first_registration_date": first},
        "performance": {"power_w": 100000},
        "dimensions": {"max_permissible_mass_kg": mass},
        "emissions": {"co2_wltp_gpkm": co2},
        "extensions": {"engine_displacement_cm3": ccm, "fuel_consumption_l_100km": {"real_world": 6}},
        "offers": [{"list_price_minor": 3000000}],
    }
    if pt == "bev":
        v["energy"] = {"consumption_wh_km": {"real_world": 180}}
        v["emissions"]["co2_wltp_gpkm"] = 0
    return v


class GermanTaxVectors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t, cls.d, cls.i = load_country_config(ROOT, "DE")

    def ice(self, fuel, ccm, co2):
        return de.ice_annual_tax(car(fuel, ccm, co2), self.t)

    def test_v01_to_v14_petrol_and_diesel(self):
        cases = {
            "V01": ("ice_petrol", 1498, 128, 98),   # 30 + 40 + 28.60 = 98.60
            "V02": ("ice_diesel", 1968, 135, 274),  # 190 + 40 + 44
            "V03": ("ice_petrol", 999, 95, 20),     # threshold: only grams "über 95"
            "V04": ("ice_petrol", 999, 96, 22),
            "V05": ("ice_petrol", 1500, 95, 30),    # exact multiple of 100 cm3
            "V06": ("ice_petrol", 1501, 95, 32),    # "oder einem Teil davon"
            "V07": ("ice_petrol", 1000, 115, 60),
            "V08": ("ice_petrol", 1000, 116, 62),   # 62.20 floored
            "V09": ("ice_petrol", 1998, 155, 174),
            "V10": ("ice_petrol", 2998, 175, 252),
            "V11": ("ice_petrol", 2998, 196, 324),
            "V12": ("ice_diesel", 1598, 110, 182),
            "V13": ("ice_diesel", 2993, 210, 605),
            "V14": ("ice_petrol", 999, 94, 20),
        }
        for vid, (fuel, ccm, co2, expected) in cases.items():
            with self.subTest(vid):
                self.assertEqual(self.ice(fuel, ccm, co2), expected)

    def test_v15_fractional_co2_refuses(self):
        with self.assertRaisesRegex(ValueError, "fractional CO2"):
            self.ice("ice_petrol", 1199, 120.5)

    def test_v16_to_v21_electric_weight_after_exemption(self):
        cases = {"V16": (1000, 28), "V17": (2000, 56), "V18": (2001, 62),
                 "V19": (2500, 74), "V20": (3000, 86), "V21": (3500, 105)}
        for vid, (mass, expected) in cases.items():
            with self.subTest(vid):
                self.assertEqual(de.electric_annual_tax(car("bev", mass=mass), self.t), expected)

    def test_halving_then_floor_order(self):
        # § 9 Abs. 2 reduces the Abs. 1 amount; § 11 Abs. 5 floors the tax due, so the
        # order is: tier sum, then -50 %, then one floor. 2,201 kg = 12 started units:
        # 10 x 11.25 + 2 x 12.02 = 136.54 -> 68.27 -> 68. With these rates both orders
        # happen to give the same euro, so this pins the value, not the order; the
        # order is fixed by the single floor at the end of electric_annual_tax.
        self.assertEqual(de.electric_annual_tax(car("bev", mass=2201), self.t), 68)

    def test_v22_to_v24_exemption_window(self):
        self.assertEqual(de.exemption_end(car("bev", first="2026-03-01"), self.t), date(2036, 1, 1))
        self.assertEqual(de.exemption_end(car("bev", first="2030-12-31"), self.t), date(2036, 1, 1))
        self.assertIsNone(de.exemption_end(car("bev", first="2031-01-01"), self.t))
        self.assertEqual(de.exemption_end(car("bev", first="2020-06-01"), self.t), date(2030, 6, 1))
        self.assertIsNone(de.exemption_end(car("bev", first="2011-05-17"), self.t))

    def test_v22_exempt_horizon_costs_nothing(self):
        v = car("bev", first="2026-03-01")
        self.assertEqual(de.tax_for_period(v, self.t, date(2026, 3, 1), date(2031, 3, 1)), 0)

    def test_exemption_ending_inside_the_horizon_is_pro_rata(self):
        # Registered 2020-06-01: exempt until 2030-06-01. Owned 2028-06-01 to 2033-06-01:
        # 2 exempt years, then 3 full years at the annual 56.
        v = car("bev", first="2020-06-01")
        self.assertEqual(de.tax_for_period(v, self.t, date(2028, 6, 1), date(2033, 6, 1)), 168)

    def test_pro_rata_follows_section_11_abs_4_and_5(self):
        # § 11 Abs. 4: each day is 1/365 of the Jahressteuer (1/366 if any day falls in a
        # leap year); Abs. 5: the payable amount is rounded down to whole euros.
        v = car()  # annual 98.60 unrounded, 98 payable
        p = lambda v, a, b: de.tax_for_period(v, self.t, a, b)  # noqa: E731
        # 183 days (end day not counted): 98.60 * 183 / 365 = 49.43 -> 49, not 49.13.
        self.assertEqual(p(v, date(2026, 7, 1), date(2026, 12, 31)), 49)
        # a full anniversary year is the Abs. 1 annual amount, floored: 98.60 -> 98.
        self.assertEqual(p(v, date(2026, 3, 1), date(2027, 3, 1)), 98)
        big = car(ccm=2998, co2=250)  # annual 540.00
        # a single day: 540 / 365 = 1.48 -> 1.
        self.assertEqual(p(big, date(2026, 7, 1), date(2026, 7, 2)), 1)
        # period in a non-leap year although its anniversary year contains 29 Feb 2028:
        # 540 * 184 / 365 = 272.2 -> 272 (a 1/366 denominator would give 271).
        self.assertEqual(p(big, date(2027, 3, 1), date(2027, 9, 1)), 272)
        # 365 days in the leap year 2028: 540 * 365 / 366 = 538.5 -> 538.
        self.assertEqual(p(big, date(2028, 1, 1), date(2028, 12, 31)), 538)

    def test_v25_ice_before_july_2009_refuses(self):
        with self.assertRaisesRegex(ValueError, "before 2009-07-01 is unsupported"):
            de.ice_annual_tax(car("ice_petrol", first="2009-06-30"), self.t)

    def test_unsupported_inputs_refuse(self):
        cases = {
            "hybrid": car("hev"),
            "plug-in hybrid": car("phev"),
            "class N1": car(vehicle_class="N1"),
            "no displacement": car(ccm=None),
            "zero displacement": car(ccm=0),
            "heavy BEV": car("bev", mass=3600),
        }
        for name, v in cases.items():
            with self.subTest(name), self.assertRaises(ValueError):
                de.annual_tax(v, self.t)

    def test_v26_to_v28_hu_schedule(self):
        adapter = get_adapter("DE")
        v = car(first="2026-03-01")
        hu = lambda start, end: [d.isoformat() for d in adapter.inspection_due_dates(  # noqa: E731
            v, self.i, date.fromisoformat(start), date.fromisoformat(end))]
        self.assertEqual(hu("2026-03-01", "2031-03-01"), ["2029-03-01"])                # V26
        self.assertEqual(hu("2026-03-01", "2031-04-01"), ["2029-03-01", "2031-03-01"])  # V27
        used = car(first="2022-05-01")
        self.assertEqual([d.isoformat() for d in adapter.inspection_due_dates(
            used, self.i, date(2026, 5, 1), date(2029, 5, 1))], ["2027-05-01"])          # V28

    def test_month_offset_clamps_to_month_end(self):
        adapter = get_adapter("DE")
        v = car(first="2026-01-31")
        self.assertEqual(adapter.inspection_due_dates(v, self.i, None, date(2031, 6, 1)),
                         [date(2029, 1, 31), date(2031, 1, 31)])
        from engine.countries._statutory import add_months
        self.assertEqual(add_months(date(2027, 1, 31), 1), date(2027, 2, 28))
        self.assertEqual(add_months(date(2026, 8, 31), 36), date(2029, 8, 31))


class GermanEngineIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t, cls.d, cls.i = load_country_config(ROOT, "DE")

    def calc(self, v, **kw):
        return calculate_tco(v, self.t, self.d, self.i, allow_draft=True, country="DE", **kw)

    def test_fractional_horizon_refused(self):
        from tco_engine import validate_config
        d = copy.deepcopy(self.d)
        d["horizon_years_default"] = 4.5
        with self.assertRaisesRegex(ValueError, "whole number of years"):
            validate_config(d, self.i, country="DE")

    def test_inspection_costs_must_be_finite_and_non_negative(self):
        for field in ("average_cost_eur", "reinspection_cost_eur"):
            for bad in (float("nan"), float("inf"), float("-inf"), -1, True, "15", None):
                with self.subTest(field=field, bad=bad):
                    i = copy.deepcopy(self.i)
                    i["defaults"][field] = bad
                    with self.assertRaisesRegex(ValueError, f"defaults.{field}"):
                        de.validate_config(self.d, i)
        de.validate_config(self.d, self.i)  # the shipped pack stays valid

    def test_draft_pack_refuses_without_allow_draft(self):
        with self.assertRaisesRegex(ValueError, "Germany tax pack is draft"):
            calculate_tco(car(), self.t, self.d, self.i, country="DE")

    def test_publication_refused(self):
        adapter = get_adapter("DE")
        with self.assertRaisesRegex(ValueError, "publication requires status 'verified'"):
            adapter.assert_publishable(self.t)
        verified = copy.deepcopy(self.t)
        verified["status"] = "verified"
        with self.assertRaisesRegex(ValueError, "one-off charges are unverified"):
            adapter.assert_publishable(verified)

    def test_petrol_result(self):
        r = self.calc(car())
        self.assertEqual(r["nova_eur"], 0)
        self.assertEqual(r["motor_tax_horizon_eur"], 490)  # 98 x 5 full years
        self.assertEqual(r["inspection_due_dates"], ["2029-03-01"])
        self.assertEqual(r["inspection_intervals_months"], [36, 24])
        self.assertNotIn("inspection_intervals_years", r)
        self.assertEqual(r["cost_provenance"]["nova"], prov.UNSOURCED_DEFAULT)
        self.assertEqual(r["cost_provenance"]["motor_tax"], prov.STATUTORY)
        self.assertEqual(r["cost_provenance"]["inspection"], prov.MARKET_ESTIMATE)
        self.assertEqual(r["cost_provenance"]["energy"], prov.MARKET_ESTIMATE)
        self.assertEqual(r["cost_provenance"]["insurance"], prov.UNSOURCED_DEFAULT)
        self.assertTrue(r["contains_unsourced"])
        parts = (r["nova_eur"] + r["motor_tax_horizon_eur"] + r["energy_5y_eur"] + r["maintenance_5y_eur"]
                 + r["insurance_5y_eur"] + r["tyres_5y_eur"] + r["inspection_5y_eur"])
        self.assertAlmostEqual(r["total_5y_eur"], parts, delta=0.05)

    def test_new_bev_pays_no_tax_in_horizon(self):
        r = self.calc(car("bev"))
        self.assertEqual(r["motor_tax_horizon_eur"], 0)
        self.assertEqual(r["motor_tax_monthly_eur"], round(56 / 12, 2))  # steady state after § 3d

    def test_austria_results_unchanged_by_the_period_hook(self):
        t, d, i = load_country_config(ROOT, "AT")
        v = car("ice_petrol", co2=180, first="2026-01-15")
        v["identity"]["vehicle_class"] = "M1"
        v["performance"] = {"power_w": 100000, "combustion_engine_power_w": 140000}
        v["dimensions"] = {"own_weight_kg": 1450, "max_permissible_mass_kg": 2000}
        v["offers"] = [{"country": "AT", "currency": "EUR", "purchase_price_excl_vat_eur": 20000,
                        "list_price_minor": 2400000}]
        r = calculate_tco(v, t, d, i, allow_draft=True)
        self.assertEqual(r["motor_tax_horizon_eur"], round(r["motor_tax_monthly_eur"] * 60, 2))
        self.assertEqual(r["cost_provenance"]["nova"], prov.STATUTORY)


class GermanMarketSources(unittest.TestCase):
    """Pack figures must be derivable from the retained market evidence."""

    MARKET = ROOT / "docs" / "evidence" / "de-market-sources" / "retained-20261203"

    @classmethod
    def setUpClass(cls):
        cls.t, cls.d, cls.i = load_country_config(ROOT, "DE")

    def test_fuel_prices_match_weekly_oil_bulletin_extract(self):
        import csv
        with (self.MARKET / "wob-DE-prices-with-taxes-extract.csv").open(encoding="utf-8") as f:
            latest = next(csv.DictReader(f))
        self.assertEqual(latest["week_date"], "2026-11-30")
        self.assertEqual(self.d["fuel"]["petrol_eur_l"], float(latest["de_euro95_eur_per_1000l"]) / 1000)
        self.assertEqual(self.d["fuel"]["diesel_eur_l"], float(latest["de_diesel_eur_per_1000l"]) / 1000)
        self.assertEqual(self.d["provenance"]["fuel.petrol_eur_l"]["observed"], "2026-11-30")

    def test_electricity_matches_eurostat(self):
        import json
        data = json.loads((self.MARKET / "eurostat-nrg_pc_204-DE.json").read_text(encoding="utf-8"))
        dims = data["dimension"]
        self.assertEqual(list(dims["geo"]["category"]["index"]), ["DE"])
        self.assertEqual(list(dims["tax"]["category"]["index"]), ["I_TAX"])
        self.assertEqual(list(dims["nrg_cons"]["category"]["index"]), ["KWH2500-4999"])
        period = dims["time"]["category"]["index"]["2026-S1"]
        self.assertEqual(self.d["electricity"]["default_tariff_eur_kwh"], data["value"][str(period)])
        entry = self.d["provenance"]["electricity.default_tariff_eur_kwh"]
        self.assertEqual((entry["class"], entry["source_id"], entry["observed"]),
                         (prov.MARKET_ESTIMATE, "de-eurostat-nrg-pc-204", "2026-06-30"))

    def test_hu_fee_is_a_cited_market_estimate(self):
        self.assertEqual(self.i["defaults"]["average_cost_eur"], 166.90)
        entry = self.i["provenance"]["defaults.average_cost_eur"]
        self.assertEqual((entry["class"], entry["source_id"]), (prov.MARKET_ESTIMATE, "de-tuv-rheinland-hu-2026"))
        register = (self.MARKET / "retrieval-register.md").read_text(encoding="utf-8")
        self.assertIn("**166.90**", register)
        self.assertFalse(list(self.MARKET.glob("*.pdf")), "the TÜV price list must not be redistributed")

    def test_unsourced_fields_stay_unsourced(self):
        for path in ("insurance_proxy.bev_annual_eur", "insurance_proxy.ice_annual_eur",
                     "maintenance.bev_annual_eur", "maintenance.ice_annual_eur",
                     "tyres.average_cost_eur", "tyres.replacement_interval_km"):
            with self.subTest(path):
                self.assertEqual(self.d["provenance"][path]["class"], prov.UNSOURCED_DEFAULT)
        entry = self.i["provenance"]["defaults.reinspection_cost_eur"]
        self.assertEqual((entry["class"], entry["source_id"]), (prov.UNSOURCED_DEFAULT, None))

    def test_registered_hashes_match_retained_files(self):
        register = (self.MARKET / "retrieval-register.md").read_text(encoding="utf-8")
        eurostat = re.search(r"verbatim: `eurostat-nrg_pc_204-DE.json`", register)
        self.assertIsNotNone(eurostat)
        row = re.search(r"\| de-eurostat-nrg-pc-204 \|.*?`([0-9a-f]{64})`", register)
        self.assertIsNotNone(row, "register row for de-eurostat-nrg-pc-204 not found")
        self.assertEqual(hashlib.sha256((self.MARKET / "eurostat-nrg_pc_204-DE.json").read_bytes()).hexdigest(),
                         row.group(1))
        extract = re.search(r"wob-DE-prices-with-taxes-extract.csv` \(SHA-256 `([0-9a-f]{64})`", register)
        self.assertIsNotNone(extract, "register SHA-256 for the WOB extract not found")
        self.assertEqual(hashlib.sha256((self.MARKET / "wob-DE-prices-with-taxes-extract.csv").read_bytes())
                         .hexdigest(), extract.group(1))


class GermanEvidenceIntegrity(unittest.TestCase):
    def test_registered_hashes_match_retained_html(self):
        register = (EVIDENCE / "retrieval-register.md").read_text(encoding="utf-8")
        rows = re.findall(r"\| `([^`]+\.html)` \| \S+ \| \S+ \| 200 \| `([0-9a-f]{64})`", register)
        self.assertEqual(len(rows), 7)
        for name, sha in rows:
            with self.subTest(name):
                self.assertEqual(hashlib.sha256((EVIDENCE / name).read_bytes()).hexdigest(), sha)

    def test_quoted_rates_appear_in_retained_text(self):
        p9 = (EVIDENCE / "KraftStG-P9.txt").read_text(encoding="utf-8")
        for phrase in ("oder einem Teil davon 2 Euro für Fremdzündungsmotoren und 9,50 Euro",
                       "über 95 g/km bis zu 115 g/km2,00 EUR", "über 195 g/km4,00 EUR",
                       "bis zu 2 000 kg11,25 EUR", "über 3 000 kg bis zu 3 500 kg12,78 EUR",
                       "ermäßigt sich um 50 vom Hundert"):
            with self.subTest(phrase):
                self.assertIn(phrase, p9)
        self.assertIn("auf volle Euro nach unten abzurunden",
                      (EVIDENCE / "KraftStG-P11.txt").read_text(encoding="utf-8"))
        self.assertIn("längstens jedoch bis zum 31. Dezember 2035",
                      (EVIDENCE / "KraftStG-P3d.txt").read_text(encoding="utf-8"))

    def test_g6_part2_quotes_appear_in_retained_text(self):
        p9 = (EVIDENCE / "KraftStG-P9.txt").read_text(encoding="utf-8")
        for phrase in ("bei erstmaliger Zulassung vom 1. Juli 2009 bis 31. Dezember 2020",
                       "zuzüglich jeweils 2 Euro für jedes Gramm Kohlendioxidemission",
                       "bis zum 31. Dezember 2011120 g/km", "ab dem 1. Januar 2012110 g/km",
                       "ab dem 1. Januar 201495 g/km"):
            with self.subTest(phrase):
                self.assertIn(phrase, p9)
        p18 = (EVIDENCE / "KraftStG-P18.txt").read_text(encoding="utf-8")
        for phrase in ("bei erstmaliger Zulassung vor dem 1. September 2018 in folgender Fassung",
                       "in der Fassung der Änderung durch die Verordnung (EU) Nr. 459/2012",
                       "im Zeitraum vom 1. Juli 2009 bis zum 3. Juni 2010 erstmals zugelassen"):
            with self.subTest(phrase):
                self.assertIn(phrase, p18)
        p10b = (EVIDENCE / "KraftStG-P10b.txt").read_text(encoding="utf-8")
        for phrase in ("bis zu 95 Gramm je Kilometer", "für fünf Jahre ab dem Tag der erstmaligen Zulassung",
                       "jährlich 30 Euro nicht erhoben", "vom 12. Juni 2020 bis zum 31. Dezember 2024",
                       "begrenzt auf die Jahressteuer nach § 9 Absatz 1 Nummer 2 Buchstabe c",
                       "spätestens am 31. Dezember 2025", "Buchstabe c Satz 2 entsprechend"):
            with self.subTest(phrase):
                self.assertIn(phrase, p10b)

    def test_germany_is_registered(self):
        self.assertEqual(supported_countries(), ("AT", "DE"))



def hybrid(pt, ignition, ccm, co2, first="2026-03-01"):
    v = car(pt, ccm=ccm, co2=co2, first=first)
    v["extensions"]["ignition_type"] = ignition
    if pt == "phev":
        v["emissions"] = {"co2_wltp_weighted_combined_gpkm": co2}
    return v


class GermanHybridTaxG6(unittest.TestCase):
    """G6 part 1: hybrids taxed by their combustion engine (§ 8 Nr. 1 lit. b, § 9 Abs. 1 Nr. 2 lit. c)."""

    @classmethod
    def setUpClass(cls):
        cls.t, cls.d, cls.i = load_country_config(ROOT, "DE")

    def test_hybrid_vectors(self):
        cases = [
            # (powertrain, ignition, cm3, CO2 g/km, expected EUR/year)
            ("phev", "spark", 1395, 32, 28.0),         # 14 x 2.00; CO2 below 95
            ("hev", "spark", 1798, 105, 56.0),         # 18 x 2.00 + 10 g x 2.00
            ("hev", "compression", 1995, 130, 263.0),  # 20 x 9.50 + 20 g x 2.00 + 15 g x 2.20
            ("phev", "compression", 1950, 40, 190.0),  # 20 x 9.50
            ("phev", "spark", 2998, 96, 62.0),         # 30 x 2.00 + 1 g x 2.00
        ]
        for pt, ignition, ccm, co2, expected in cases:
            with self.subTest(pt=pt, ignition=ignition, ccm=ccm, co2=co2):
                self.assertEqual(de.ice_annual_tax(hybrid(pt, ignition, ccm, co2), self.t), expected)
                self.assertEqual(de.annual_tax(hybrid(pt, ignition, ccm, co2), self.t), expected)

    def test_hybrid_equals_ice_with_same_engine_and_co2(self):
        self.assertEqual(de.ice_annual_tax(hybrid("hev", "spark", 1498, 128), self.t),
                         de.ice_annual_tax(car("ice_petrol", 1498, 128), self.t))
        self.assertEqual(de.ice_annual_tax(hybrid("hev", "compression", 1968, 118), self.t),
                         de.ice_annual_tax(car("ice_diesel", 1968, 118), self.t))

    def test_phev_uses_only_the_weighted_combined_value(self):
        v = hybrid("phev", "spark", 1395, 32)
        v["emissions"]["co2_wltp_gpkm"] = 180  # a charge-sustaining value must be ignored
        self.assertEqual(de.ice_annual_tax(v, self.t), 28.0)
        missing = hybrid("phev", "spark", 1395, 32)
        missing["emissions"] = {"co2_wltp_gpkm": 32}
        with self.assertRaisesRegex(ValueError, "co2_wltp_weighted_combined_gpkm"):
            de.ice_annual_tax(missing, self.t)

    def test_hybrid_refusals(self):
        no_ignition = hybrid("hev", "spark", 1498, 110)
        del no_ignition["extensions"]["ignition_type"]
        cases = {
            "missing ignition type": no_ignition,
            "unknown ignition type": hybrid("hev", "wankel", 1498, 110),
            "registered before July 2009": hybrid("phev", "spark", 1395, 32, first="2009-06-30"),
            "missing displacement": dict(hybrid("hev", "spark", 1498, 110),
                                         extensions={"ignition_type": "spark"}),
            "fractional CO2": hybrid("hev", "spark", 1498, 110.5),
            "fuel cell": car("fcev"),
        }
        for name, v in cases.items():
            with self.subTest(name), self.assertRaises(ValueError):
                de.annual_tax(v, self.t)

    def test_contradicting_ignition_on_ice_refuses(self):
        v = car("ice_petrol")
        v["extensions"]["ignition_type"] = "compression"
        with self.assertRaisesRegex(ValueError, "contradicts powertrain"):
            de.ice_annual_tax(v, self.t)
        v["extensions"]["ignition_type"] = "spark"
        self.assertEqual(de.ice_annual_tax(v, self.t), de.ice_annual_tax(car("ice_petrol"), self.t))

    def test_hybrids_get_no_electric_exemption(self):
        v = hybrid("phev", "spark", 1395, 32, first="2026-03-01")
        self.assertEqual(de.tax_for_period(v, self.t, date(2026, 3, 1), date(2031, 3, 1)), 140.0)

    def test_pack_records_the_hybrid_rule(self):
        hybrids = self.t["kraftstg"]["hybrids"]
        self.assertEqual(hybrids["powertrains"], ["hev", "phev"])
        self.assertEqual(self.t["kraftstg"]["co2_paths"]["wltp"]["phev"],
                         "emissions.co2_wltp_weighted_combined_gpkm")
        self.assertEqual(self.t["kraftstg"]["co2_paths"]["nedc"]["phev"],
                         "emissions.co2_nedc_weighted_combined_gpkm")
        self.assertEqual(self.t["status"], "draft")

    def test_adapter_reports_steady_state_monthly_for_hybrid(self):
        adapter = get_adapter("DE")
        self.assertEqual(adapter.recurring_tax_monthly(hybrid("hev", "spark", 1798, 105), self.t), round(56 / 12, 2))


def legacy(pt="ice_petrol", ccm=1598, first="2011-06-01", nedc=None, wltp=None, ignition=None):
    """A Pkw carrying only the CO2 values given (plain or weighted combined for phev)."""
    v = car(pt, ccm=ccm, first=first)
    weighted = "_weighted_combined" if pt == "phev" else ""
    v["emissions"] = {}
    if nedc is not None:
        v["emissions"][f"co2_nedc{weighted}_gpkm"] = nedc
    if wltp is not None:
        v["emissions"][f"co2_wltp{weighted}_gpkm"] = wltp
    if ignition:
        v["extensions"]["ignition_type"] = ignition
    return v


class GermanHistoricalTaxG6(unittest.TestCase):
    """G6 part 2: § 9 Abs. 1 Nr. 2 lit. b (2009-07-01 to 2020-12-31), § 18 Abs. 5 and 11, § 10b."""

    @classmethod
    def setUpClass(cls):
        cls.t, cls.d, cls.i = load_country_config(ROOT, "DE")

    def tax(self, v):
        return de.annual_tax(v, self.t)

    def period(self, v, start, end):
        return de.tax_for_period(v, self.t, date.fromisoformat(start), date.fromisoformat(end))

    def test_threshold_cohort_boundaries(self):
        cases = [
            # (first registration, fuel, cm3, NEDC g/km, expected EUR/year)
            ("2010-06-04", "ice_petrol", 1598, 139, 70.0),   # 16 x 2 + (139-120) x 2
            ("2011-12-31", "ice_petrol", 1598, 139, 70.0),   # threshold 120
            ("2012-01-01", "ice_petrol", 1598, 139, 90.0),   # threshold 110: 32 + 29 x 2
            ("2013-12-31", "ice_diesel", 1968, 119, 208.0),  # 20 x 9.50 + (119-110) x 2
            ("2014-01-01", "ice_diesel", 1968, 119, 238.0),  # threshold 95: 190 + 24 x 2
            ("2016-03-01", "ice_petrol", 1598, 90, 32.0),    # below threshold: displacement only
            ("2018-08-31", "ice_petrol", 1498, 105, 50.0),   # last NEDC day: 30 + 10 x 2
        ]
        for first, pt, ccm, nedc, expected in cases:
            with self.subTest(first=first, pt=pt):
                self.assertEqual(self.tax(legacy(pt, ccm, first, nedc=nedc)), expected)

    def test_flat_rate_has_no_bands(self):
        # 200 g/km NEDC in 2015: 20 x 2 + 105 x 2 = 250 (lit. c bands would give more).
        self.assertEqual(self.tax(legacy("ice_petrol", 1998, "2015-05-05", nedc=200)), 250.0)

    def test_measurement_basis_switches_on_2018_09_01(self):
        self.assertEqual(de.measurement_basis(self.t, date(2018, 8, 31)), "nedc")
        self.assertEqual(de.measurement_basis(self.t, date(2018, 9, 1)), "wltp")
        self.assertEqual(de.measurement_basis(self.t, date(2021, 1, 1)), "wltp")
        # From 2018-09-01: WLTP, flat 2 EUR/g above 95: 15 x 2 + 33 x 2.
        self.assertEqual(self.tax(legacy("ice_petrol", 1498, "2018-09-01", wltp=128)), 96.0)
        self.assertEqual(self.tax(legacy("ice_petrol", 1498, "2020-12-31", wltp=128)), 96.0)
        # 2021-01-01: lit. c bands: 30 + 20 x 2.00 + 13 x 2.20 = 98.6 -> 98.
        self.assertEqual(self.tax(legacy("ice_petrol", 1498, "2021-01-01", wltp=128)), 98.0)

    def test_wrong_basis_is_never_substituted(self):
        cases = {
            "NEDC cohort with WLTP only": legacy(first="2018-08-31", wltp=128),
            "WLTP cohort with NEDC only": legacy(first="2018-09-01", nedc=110),
            "lit. c with NEDC only": legacy(first="2021-01-01", nedc=110),
        }
        for name, v in cases.items():
            with self.subTest(name), self.assertRaisesRegex(ValueError, "missing emissions.co2_"):
                self.tax(v)
        both = legacy(first="2018-08-31", nedc=105, wltp=128)
        self.assertEqual(self.tax(both), 52.0)  # 1598 cm3: 16 x 2 + (105-95) x 2; WLTP ignored

    def test_refused_registration_windows(self):
        for first, message in (("2009-06-30", "before 2009-07-01"), ("2009-07-01", "§ 18 Abs. 11"),
                               ("2010-06-03", "§ 18 Abs. 11"), ("2001-01-01", "before 2009-07-01")):
            with self.subTest(first), self.assertRaisesRegex(ValueError, message):
                self.tax(legacy(first=first, nedc=139))

    def test_fractional_nedc_refuses(self):
        with self.assertRaisesRegex(ValueError, "fractional CO2"):
            self.tax(legacy(first="2015-01-01", nedc=119.5))

    def test_historical_hybrids(self):
        self.assertEqual(self.tax(legacy("phev", 1395, "2017-05-01", nedc=42, ignition="spark")), 28.0)
        self.assertEqual(self.tax(legacy("hev", 1798, "2016-01-01", nedc=70, ignition="spark")), 36.0)
        no_weighted = legacy("phev", 1395, "2017-05-01", ignition="spark")
        no_weighted["emissions"] = {"co2_nedc_gpkm": 42}
        with self.assertRaisesRegex(ValueError, "co2_nedc_weighted_combined_gpkm"):
            self.tax(no_weighted)
        with self.assertRaisesRegex(ValueError, "ignition_type"):
            self.tax(legacy("hev", 1798, "2016-01-01", nedc=70))

    def test_certificate_v7_is_preferred_and_basis_checked(self):
        v = legacy(first="2016-03-01", nedc=139)
        self.assertEqual(self.tax(v), 120.0)  # 32 + 44 x 2
        v["registration"].update(certificate_co2_v7_gpkm=135, certificate_co2_v7_basis="nedc")
        self.assertEqual(self.tax(v), 112.0)  # 32 + 40 x 2
        for basis, message in ((None, "no unambiguous measurement basis"), ("combined", "no unambiguous"),
                               ("wltp", "requires nedc")):
            w = copy.deepcopy(v)
            w["registration"]["certificate_co2_v7_basis"] = basis
            with self.subTest(basis), self.assertRaisesRegex(ValueError, message):
                self.tax(w)
        modern = legacy(first="2021-02-01", wltp=128)
        modern["registration"].update(certificate_co2_v7_gpkm=120, certificate_co2_v7_basis="nedc")
        with self.assertRaisesRegex(ValueError, "requires wltp"):
            self.tax(modern)
        modern["registration"]["certificate_co2_v7_basis"] = "wltp"
        self.assertEqual(self.tax(modern), 83.0)  # 32 + 20 x 2.00 + 5 x 2.20

    # § 10b relief

    def test_relief_window_boundaries(self):
        # Diesel 1598 cm3, WLTP 94: lit. c 16 x 9.50 = 152; relief 30.
        eligible = legacy("ice_diesel", 1598, "2024-12-31", wltp=94)
        self.assertEqual(self.period(eligible, "2024-12-31", "2025-12-31"), 122.0)
        late = legacy("ice_diesel", 1598, "2025-01-01", wltp=94)
        self.assertIsNone(de.low_emission_relief(late, self.t))
        self.assertEqual(self.period(late, "2025-01-01", "2026-01-01"), 152.0)
        early = legacy("ice_petrol", 1498, "2020-06-11", wltp=95)
        self.assertIsNone(de.low_emission_relief(early, self.t))
        self.assertEqual(self.period(early, "2020-06-11", "2021-06-11"), 30.0)
        # 2020-06-12, taxed under lit. b (WLTP, threshold 95): 15 x 2 = 30, relief capped at 30.
        first_day = legacy("ice_petrol", 1498, "2020-06-12", wltp=95)
        self.assertEqual(de.low_emission_relief(first_day, self.t)[0], 30.0)
        self.assertEqual(self.period(first_day, "2020-06-12", "2021-06-12"), 0.0)

    def test_relief_needs_co2_at_most_95(self):
        v = legacy("ice_diesel", 1598, "2022-06-01", wltp=96)
        self.assertIsNone(de.low_emission_relief(v, self.t))
        self.assertEqual(self.period(v, "2022-06-01", "2023-06-01"), 154.0)

    def test_relief_capped_at_lit_c_tax(self):
        # Petrol 999 cm3, WLTP 95, 2021-03-01: lit. c 10 x 2 = 20 < 30, so 20 is relieved.
        v = legacy("ice_petrol", 999, "2021-03-01", wltp=95)
        self.assertEqual(de.low_emission_relief(v, self.t), (20.0, date(2021, 3, 1), date(2026, 1, 1)))
        self.assertEqual(self.period(v, "2021-03-01", "2025-03-01"), 0.0)

    def test_relief_ends_2025_12_31_at_the_latest(self):
        # 2022-06-01: five years would run to 2027-06-01; the relief stops at 2026-01-01.
        v = legacy("ice_diesel", 1598, "2022-06-01", wltp=94)
        self.assertEqual(de.low_emission_relief(v, self.t)[2], date(2026, 1, 1))
        # Years 1-3: floor(152 - 30) = 122 each. Year 4 (2025-06-01 to 2026-06-01, 365 days) has
        # 214 relieved days: floor((152 x 365 - 30 x 214) / 365) = floor(134.41) = 134
        # (§ 11 Abs. 5; was 134.41 before rounding to whole euros). Year 5: 152.
        self.assertEqual(self.period(v, "2022-06-01", "2027-06-01"), 3 * 122 + 134 + 152)
        self.assertEqual(self.period(v, "2026-01-01", "2027-01-01"), 152.0)

    def test_lit_b_part_year_relief_is_prorated_then_floored_once(self):
        # lit. b, 1998 cm3 petrol, WLTP 90: Jahressteuer 40.00, relief 30 until 2025-07-01.
        # 2025-04-01 to 2025-10-01 is 183 days, 91 of them relieved:
        # (40 x 183 - 30 x 91) / 365 = 12.58 -> 12 (prorating tax and relief separately and
        # flooring each would give 20 - 7 = 13).
        v = legacy("ice_petrol", 1998, "2020-07-01", wltp=90)
        self.assertEqual(de.annual_tax(v, self.t, exact=True), 40.0)
        self.assertEqual(self.period(v, "2025-04-01", "2025-10-01"), 12.0)

    def test_relief_runs_five_years_when_it_ends_earlier(self):
        v = legacy("ice_petrol", 1498, "2020-07-01", wltp=90)  # 30/yr, five years to 2025-07-01
        self.assertEqual(de.low_emission_relief(v, self.t)[2], date(2025, 7, 1))
        self.assertEqual(self.period(v, "2020-07-01", "2025-07-01"), 0.0)
        self.assertEqual(self.period(v, "2025-07-01", "2026-07-01"), 30.0)

    def test_relief_for_hybrids_and_not_for_bev(self):
        phev = legacy("phev", 1395, "2023-02-01", wltp=40, ignition="spark")  # lit. c 28
        self.assertEqual(de.low_emission_relief(phev, self.t)[0], 28.0)
        self.assertEqual(self.period(phev, "2023-02-01", "2024-02-01"), 0.0)
        self.assertIsNone(de.low_emission_relief(car("bev", first="2022-01-01"), self.t))

    def test_relief_uses_wltp_even_with_a_v7_basis_mismatch_refused(self):
        v = legacy("ice_petrol", 1498, "2022-01-01", wltp=90)
        v["registration"].update(certificate_co2_v7_gpkm=90, certificate_co2_v7_basis="nedc")
        with self.assertRaisesRegex(ValueError, "requires wltp"):
            self.period(v, "2022-01-01", "2023-01-01")

    def test_steady_state_monthly_ignores_the_temporary_relief(self):
        v = legacy("ice_diesel", 1598, "2022-06-01", wltp=94)
        self.assertEqual(get_adapter("DE").recurring_tax_monthly(v, self.t), round(152 / 12, 2))


if __name__ == "__main__":
    unittest.main()
