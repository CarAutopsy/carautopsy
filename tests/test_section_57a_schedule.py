"""KFG 1967 § 57a inspection schedule and cost provenance (issue #209).

Case ids A1-A11 and B1-B8 match the design packets on #209 and the audit
follow-ups on #211 (A10: leap-day end, A11: fail-closed refusals).
"""
import copy
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

from engine import provenance as prov  # noqa: E402
from engine.countries.at import anniversary, section_57a_due_dates  # noqa: E402
from tco_engine import calculate_tco, load_country_config, validate_config  # noqa: E402


TEST_SOURCE_ID = "test-market-57a"


def load_config_with_test_source():
    """Real packs plus a test-local declared source, so provenance-validator tests can
    cite a sourced MARKET_ESTIMATE entry. The shipped AT pack declares no such source."""
    t, d, i = load_country_config(ROOT)
    i = copy.deepcopy(i)
    i["sources"].append({"id": TEST_SOURCE_ID, "name": "Test-only source", "url": "https://www.example.test/57a",
                         "retrieved": "2026-11-09", "licence": "test"})
    i["provenance"]["defaults.average_cost_eur"] = {"class": "MARKET_ESTIMATE", "source_id": TEST_SOURCE_ID,
                                                   "observed": "2026-11-09"}
    return t, d, i

INTERVALS = [3, 2, 1, 1, 1]


def due(first, start, years):
    first, start = date.fromisoformat(first), date.fromisoformat(start)
    return [d.isoformat() for d in section_57a_due_dates(first, start, anniversary(start, years), INTERVALS)]


class Section57aScheduleTests(unittest.TestCase):
    def test_a1_new_car_five_years_counts_one(self):
        self.assertEqual(due("2026-03-01", "2026-03-01", 5), ["2029-03-01"])

    def test_a2_first_due_date_on_end_boundary_is_excluded(self):
        self.assertEqual(due("2026-03-01", "2026-03-01", 3), [])

    def test_a3_used_car_bought_at_age_four(self):
        self.assertEqual(due("2022-06-15", "2026-06-15", 5),
                         ["2027-06-15", "2028-06-15", "2029-06-15", "2030-06-15"])

    def test_a4_older_car_is_annual(self):
        self.assertEqual(due("2015-01-10", "2026-02-01", 2), ["2027-01-10", "2028-01-10"])

    def test_a5_due_date_on_start_belongs_to_the_period(self):
        self.assertEqual(due("2023-04-20", "2026-04-20", 1), ["2026-04-20"])

    def test_a6_leap_day_anchor_falls_on_28_february(self):
        self.assertEqual(due("2024-02-29", "2024-02-29", 6), ["2027-02-28", "2029-02-28"])

    def test_a9_long_horizon(self):
        dates = due("2010-05-01", "2026-01-01", 10)
        self.assertEqual(len(dates), 10)
        self.assertEqual((dates[0], dates[-1]), ("2026-05-01", "2035-05-01"))

    def test_a10_leap_day_period_end_is_stated(self):
        # A 29 February start ends on 28 February six years later, so the
        # 2030-02-28 due date sits on the (excluded) end boundary.
        self.assertEqual(anniversary(date(2024, 2, 29), 6), date(2030, 2, 28))
        self.assertEqual(anniversary(date(2024, 2, 29), 4), date(2028, 2, 29))

    def test_a11_start_before_first_registration_refuses(self):
        with self.assertRaisesRegex(ValueError, "before first registration"):
            due("2026-03-01", "2026-01-01", 5)

    def test_empty_period_refuses(self):
        with self.assertRaisesRegex(ValueError, "empty ownership period"):
            section_57a_due_dates(date(2026, 1, 1), date(2026, 1, 1), date(2026, 1, 1), INTERVALS)


class EngineScheduleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t, cls.d, cls.i = load_country_config(ROOT)

    def vehicle(self, pt="bev", first="2026-03-01", vehicle_class="M1"):
        v = {
            "variant_id": "t", "identity": {"make": "T", "model": "C", "powertrain": pt,
                                            "vehicle_class": vehicle_class},
            "registration": {"record_level": "instance", "first_registration_date": first},
            "performance": {"power_w": 100000, "combustion_engine_power_w": 140000,
                            "electric_motor_continuous_power_w": 60000},
            "dimensions": {"own_weight_kg": 1450, "max_permissible_mass_kg": 2000},
            "emissions": {"co2_wltp_gpkm": 120, "co2_wltp_weighted_combined_gpkm": 30},
            "offers": [{"country": "AT", "currency": "EUR", "purchase_price_excl_vat_eur": 20000,
                        "list_price_minor": 2400000}],
        }
        if pt == "bev":
            v["energy"] = {"consumption_wh_km": {"real_world": 180}}
        else:
            v["extensions"] = {"fuel_consumption_l_100km": {"real_world": 6}}
        return v

    def calc(self, v, **kw):
        return calculate_tco(v, self.t, self.d, self.i, allow_draft=True, **kw)

    def test_new_car_cost_is_one_inspection_not_five(self):
        r = self.calc(self.vehicle())
        self.assertEqual(r["inspection_count"], 1)
        self.assertEqual(r["inspection_due_dates"], ["2029-03-01"])
        self.assertEqual(r["inspection_5y_eur"], 94)
        self.assertEqual(r["ownership_start"], "2026-03-01")

    def test_used_car_ownership_start_shifts_the_schedule(self):
        # The pack has no tax rules for 2022 registrations, so the used-car case is
        # exercised through the adapter seam with a 2026 vehicle bought two years later.
        r = self.calc(self.vehicle(first="2026-03-01"), ownership_start="2028-03-01")
        self.assertEqual(r["inspection_due_dates"],
                         ["2029-03-01", "2031-03-01", "2032-03-01"])
        self.assertEqual(r["inspection_5y_eur"], 282)

    def test_a7_missing_first_registration_refuses(self):
        v = self.vehicle()
        del v["registration"]
        with self.assertRaisesRegex(ValueError, "first_registration_date"):
            self.calc(v)

    def test_a8_non_m1_class_refuses(self):
        with self.assertRaisesRegex(ValueError, "vehicle class N1"):
            self.calc(self.vehicle(vehicle_class="N1"))

    def test_invalid_ownership_start_refuses(self):
        with self.assertRaisesRegex(ValueError, "ownership_start"):
            self.calc(self.vehicle(), ownership_start="not-a-date")

    def test_total_includes_scheduled_inspection_cost(self):
        r = self.calc(self.vehicle("ice_petrol"))
        parts = (r["nova_eur"] + r["motor_tax_monthly_eur"] * 60 + r["energy_5y_eur"]
                 + r["maintenance_5y_eur"] + r["insurance_5y_eur"] + r["tyres_5y_eur"]
                 + r["inspection_5y_eur"])
        self.assertAlmostEqual(r["total_5y_eur"], parts, delta=0.05)

    def test_integral_float_horizon_is_accepted_and_fractional_refused(self):
        # CodeRabbit #222: 5.0 passed validation but crashed date.replace.
        d = copy.deepcopy(self.d)
        d["horizon_years_default"] = 5.0
        validate_config(d, self.i)
        r = calculate_tco(self.vehicle(), self.t, d, self.i, allow_draft=True)
        self.assertEqual(r["inspection_due_dates"], ["2029-03-01"])
        d["horizon_years_default"] = 5.5
        with self.assertRaisesRegex(ValueError, "whole number of years"):
            validate_config(d, self.i)
        with self.assertRaisesRegex(ValueError, "whole number of years"):
            calculate_tco(self.vehicle(), self.t, d, self.i, allow_draft=True)

    def test_invalid_intervals_refuse(self):
        for bad in ([], [0], [3, -1], "3,2,1", [3, True]):
            with self.subTest(bad=bad):
                i = copy.deepcopy(self.i)
                i["rules"]["intervals_years"] = bad
                with self.assertRaisesRegex(ValueError, "intervals_years"):
                    validate_config(self.d, i)


class ProvenanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t, cls.d, cls.i = load_config_with_test_source()

    def test_b1_bev_insurance_is_unsourced(self):
        r = EngineScheduleTests.vehicle(self, "bev")
        out = calculate_tco(r, self.t, self.d, self.i, allow_draft=True)
        self.assertEqual(out["cost_provenance"]["insurance"], prov.UNSOURCED_DEFAULT)
        self.assertTrue(out["contains_unsourced"])

    def test_b2_missing_provenance_entry_refuses(self):
        d = copy.deepcopy(self.d)
        del d["provenance"]["fuel.petrol_eur_l"]
        with self.assertRaisesRegex(ValueError, "Missing provenance.*fuel.petrol_eur_l"):
            validate_config(d, self.i)
        d = copy.deepcopy(self.d)
        del d["provenance"]
        with self.assertRaisesRegex(ValueError, "Missing provenance block"):
            validate_config(d, self.i)

    def test_b3_sourced_class_without_source_refuses(self):
        for cls in (prov.STATUTORY, prov.MARKET_ESTIMATE):
            with self.subTest(cls=cls):
                d = copy.deepcopy(self.d)
                d["provenance"]["fuel.petrol_eur_l"] = {"class": cls, "source_id": None, "observed": None}
                with self.assertRaisesRegex(ValueError, "requires a source_id"):
                    validate_config(d, self.i)

    def test_b3_self_declared_verification_refuses(self):
        d = copy.deepcopy(self.d)
        d["provenance"]["fuel.petrol_eur_l"]["verified"] = True
        with self.assertRaisesRegex(ValueError, "self-declare verification"):
            validate_config(d, self.i)

    def test_unknown_class_source_or_field_refuses(self):
        cases = {
            "class": ({"class": "VERIFIED", "source_id": None, "observed": None}, "Invalid provenance class"),
            "source": ({"class": prov.MARKET_ESTIMATE, "source_id": "nowhere", "observed": "2026-01-01"},
                       "Unknown provenance source"),
            "date": ({"class": prov.MARKET_ESTIMATE, "source_id": "test-market-57a", "observed": "soon"},
                     "observed date"),
            "unsourced-with-source": ({"class": prov.UNSOURCED_DEFAULT, "source_id": "test-market-57a",
                                       "observed": None}, "must not name a source"),
        }
        for name, (entry, message) in cases.items():
            with self.subTest(name=name):
                i = copy.deepcopy(self.i)
                i["provenance"]["defaults.average_cost_eur"] = entry
                with self.assertRaisesRegex(ValueError, message):
                    validate_config(self.d, i)
        d = copy.deepcopy(self.d)
        d["provenance"]["fuel.lpg_eur_l"] = {"class": prov.UNSOURCED_DEFAULT, "source_id": None, "observed": None}
        with self.assertRaisesRegex(ValueError, "unknown Austria defaults fields"):
            validate_config(d, self.i)

    def test_sourced_class_requires_a_declared_source_even_without_a_sources_list(self):
        d = copy.deepcopy(self.d)
        d.pop("sources", None)
        d["provenance"]["fuel.petrol_eur_l"] = {"class": prov.MARKET_ESTIMATE, "source_id": "invented",
                                                "observed": "2026-12-01"}
        with self.assertRaisesRegex(ValueError, "Unknown provenance source 'invented'"):
            validate_config(d, self.i)

    def test_intervals_must_stay_statutory(self):
        i = copy.deepcopy(self.i)
        i["provenance"]["rules.intervals_years"] = {"class": prov.UNSOURCED_DEFAULT, "source_id": None,
                                                    "observed": None}
        with self.assertRaisesRegex(ValueError, "must be STATUTORY"):
            validate_config(self.d, i)

    def test_b5_inspection_is_unsourced_default_in_the_shipped_pack(self):
        t, d, i = load_country_config(ROOT)
        v = EngineScheduleTests.vehicle(self, "ice_petrol")
        out = calculate_tco(v, t, d, i, allow_draft=True)
        self.assertEqual(out["cost_provenance"]["inspection"], prov.UNSOURCED_DEFAULT)
        self.assertEqual(out["cost_provenance"]["nova"], prov.STATUTORY)
        self.assertEqual(out["cost_provenance"]["motor_tax"], prov.STATUTORY)

    def test_weakest_class_dominates(self):
        self.assertEqual(prov.weakest(prov.STATUTORY, prov.MARKET_ESTIMATE), prov.MARKET_ESTIMATE)
        self.assertEqual(prov.weakest(prov.STATUTORY, prov.UNSOURCED_DEFAULT), prov.UNSOURCED_DEFAULT)
        self.assertEqual(prov.weakest(prov.USER_ASSUMPTION, prov.MARKET_ESTIMATE), prov.USER_ASSUMPTION)



class Codex222RegressionTests(unittest.TestCase):
    """Regressions for the Codex CHANGES_REQUESTED findings at 8c6f52c on #222."""

    @classmethod
    def setUpClass(cls):
        cls.t, cls.d, cls.i = load_config_with_test_source()

    def vehicle(self):
        return EngineScheduleTests.vehicle(self, "bev", first="2026-06-17")

    def calc(self, i=None, d=None, **kw):
        return calculate_tco(self.vehicle(), self.t, d or self.d, i or self.i, allow_draft=True, **kw)

    def test_f1_statutory_intervals_must_match_section_57a_m1(self):
        for bad in ([1], [3], [3, 2], [2, 2, 1], [3, 2, 2], [3, 2, 1, 2]):
            i = copy.deepcopy(self.i)
            i["rules"]["intervals_years"] = bad
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "contradict KFG"):
                validate_config(self.d, i)
            with self.subTest(bad=bad, direct=True), self.assertRaisesRegex(ValueError, "contradict KFG"):
                self.calc(i=i)
        i = copy.deepcopy(self.i)
        i["rules"]["intervals_years"] = [3, 2, 1]
        validate_config(self.d, i)
        r = self.calc(i=i)
        self.assertEqual(r["inspection_due_dates"], ["2029-06-17"])

    def test_f2_direct_calculation_validates_provenance(self):
        for field in ("source_id", "observed"):
            i = copy.deepcopy(self.i)
            i["provenance"]["defaults.average_cost_eur"][field] = None
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.calc(i=i)
        i = copy.deepcopy(self.i)
        i["provenance"]["defaults.average_cost_eur"]["verified"] = True
        with self.assertRaisesRegex(ValueError, "self-declare"):
            self.calc(i=i)

    def test_f3_id_only_source_cannot_promote_price_to_statutory(self):
        i = copy.deepcopy(self.i)
        i["sources"].append({"id": "placeholder"})
        i["provenance"]["defaults.average_cost_eur"] = {
            "class": "STATUTORY", "source_id": "placeholder", "observed": "2026-11-09"}
        with self.assertRaisesRegex(ValueError, "Unknown provenance source"):
            validate_config(self.d, i)
        # Even a fully declared source cannot make a workshop price statutory.
        i["provenance"]["defaults.average_cost_eur"]["source_id"] = "at-kfg-57a"
        with self.assertRaisesRegex(ValueError, "may not be STATUTORY"):
            validate_config(self.d, i)
        with self.assertRaisesRegex(ValueError, "may not be STATUTORY"):
            self.calc(i=i)

    def test_f4_datetime_ownership_start_refuses_cleanly(self):
        from datetime import datetime
        with self.assertRaisesRegex(ValueError, "not a datetime"):
            self.calc(ownership_start=datetime(2026, 6, 17))
        self.assertEqual(self.calc(ownership_start=date(2026, 6, 17))["inspection_count"], 1)

    def test_f5_non_finite_inspection_price_refuses(self):
        for key in ("average_cost_eur", "reinspection_cost_eur"):
            for bad in (float("nan"), float("inf")):
                i = copy.deepcopy(self.i)
                i["defaults"][key] = bad
                with self.subTest(key=key, bad=bad), self.assertRaises(ValueError):
                    validate_config(self.d, i)
                with self.subTest(key=key, bad=bad, direct=True), self.assertRaises(ValueError):
                    self.calc(i=i)
        d = copy.deepcopy(self.d)
        d["maintenance"]["bev_annual_eur"] = float("nan")
        with self.assertRaises(ValueError):
            self.calc(d=d)


class Codex222SecondRoundTests(unittest.TestCase):
    """Regressions for Codex findings 2-4 at c22af19 on #222."""

    @classmethod
    def setUpClass(cls):
        cls.t, cls.d, cls.i = load_config_with_test_source()

    def vehicle(self, first="2026-10-19"):
        return EngineScheduleTests.vehicle(self, "bev", first=first)

    def calc(self, v=None, i=None, d=None):
        return calculate_tco(v or self.vehicle(), self.t, d or self.d, i or self.i, allow_draft=True)

    def test_r2_malformed_source_declaration_is_not_a_source(self):
        for src in ({"id": "review-bogus", "url": "n/a", "retrieved": "yesterday"},
                    {"id": "review-bogus", "url": "https://example.org/x", "retrieved": "yesterday"},
                    {"id": "review-bogus", "url": "n/a", "retrieved": "2026-11-09"}):
            i = copy.deepcopy(self.i)
            i["sources"].append(src)
            i["provenance"]["defaults.average_cost_eur"]["source_id"] = "review-bogus"
            with self.subTest(src=src), self.assertRaisesRegex(ValueError, "Unknown provenance source"):
                validate_config(self.d, i)
            with self.subTest(src=src, direct=True), self.assertRaises(ValueError):
                self.calc(i=i)

    def test_r2_statutory_intervals_must_cite_kfg(self):
        i = copy.deepcopy(self.i)
        i["provenance"]["rules.intervals_years"]["source_id"] = "test-market-57a"
        with self.assertRaisesRegex(ValueError, "retained KFG source"):
            validate_config(self.d, i)

    def test_r3_first_registration_with_trailing_junk_refuses(self):
        for raw in ("2026-10-19garbage", "2026-10-19Tnot-a-time", "2026-10-19 "):
            v = self.vehicle()
            v["registration"]["first_registration_date"] = raw
            with self.subTest(raw=raw), self.assertRaisesRegex(ValueError, "first_registration_date"):
                self.calc(v=v)
        for raw in ("2026-10-19T00:00:00", "2026-10-19T00:00:00Z"):
            v = self.vehicle()
            v["registration"]["first_registration_date"] = raw
            with self.subTest(raw=raw):
                self.assertEqual(self.calc(v=v)["first_registration_date"], "2026-10-19")

    def test_r4_overflowing_finite_price_refuses(self):
        i = copy.deepcopy(self.i)
        i["defaults"]["average_cost_eur"] = i["defaults"]["average_cost_max_eur"] = 1e308
        d = copy.deepcopy(self.d)
        d["horizon_years_default"] = 8
        with self.assertRaisesRegex(ValueError, "not finite"):
            self.calc(i=i, d=d)


class Codex222ThirdRoundTests(unittest.TestCase):
    """Regressions for Codex findings 2-4 at c244195 on #222."""

    @classmethod
    def setUpClass(cls):
        cls.t, cls.d, cls.i = load_config_with_test_source()

    def vehicle(self):
        return EngineScheduleTests.vehicle(self, "bev", first="2026-07-14")

    def calc(self, v=None, i=None):
        return calculate_tco(v or self.vehicle(), self.t, self.d, i or self.i, allow_draft=True)

    def test_hostless_url_is_not_a_source(self):
        for url in ("https:///no-host", "https://", "https://localhost/x", "ftp://example.org/x"):
            i = copy.deepcopy(self.i)
            i["sources"].append({"id": "probe", "url": url, "retrieved": "2026-07-14"})
            i["provenance"]["defaults.average_cost_eur"]["source_id"] = "probe"
            with self.subTest(url=url), self.assertRaisesRegex(ValueError, "Unknown provenance source"):
                validate_config(self.d, i)

    def test_kfg_source_must_point_at_ris(self):
        i = copy.deepcopy(self.i)
        next(s for s in i["sources"] if s["id"] == "at-kfg-57a")["url"] = "https://example.invalid/unrelated"
        with self.assertRaisesRegex(ValueError, "RIS law text"):
            validate_config(self.d, i)
        with self.assertRaisesRegex(ValueError, "RIS law text"):
            self.calc(i=i)

    def test_registration_separator_and_number_refused(self):
        for raw in ("2026-07-14x09:30:00", "2026-07-14 09:30:00", 20260714, "２０２６-07-14"):
            v = self.vehicle()
            v["registration"]["first_registration_date"] = raw
            with self.subTest(raw=raw), self.assertRaisesRegex(ValueError, "first_registration_date"):
                self.calc(v=v)
        v = self.vehicle()
        v["registration"]["first_registration_date"] = "2026-07-14T09:30:00+01:00"
        self.assertEqual(self.calc(v=v)["first_registration_date"], "2026-07-14")


class Codex222FourthRoundTests(unittest.TestCase):
    """Regressions for Codex findings 1-2 at a389251 on #222."""

    @classmethod
    def setUpClass(cls):
        cls.t, cls.d, cls.i = load_config_with_test_source()

    def with_kfg_url(self, url):
        i = copy.deepcopy(self.i)
        next(s for s in i["sources"] if s["id"] == "at-kfg-57a")["url"] = url
        return i

    def vehicle(self):
        return EngineScheduleTests.vehicle(self, "bev", first="2026-07-14")

    def test_other_ris_documents_refused(self):
        base = ("https://www.ris.bka.gv.at/NormDokument.wxe?Abfrage=Bundesnormen"
                "&Gesetzesnummer=10011384&Paragraf=")
        for url in (base + "57", base + "57b", base + "57a&Paragraf=58",
                    base.replace("10011384", "10011385") + "57a",
                    "https://www.ris.bka.gv.at/", "https://www.ris.bka.gv.at/eli/bgbl/1967/267/P57",
                    "https://ris.bka.gv.at/eli/bgbl/1967/267/P57a/NOR40279590?x=1",
                    "http://www.ris.bka.gv.at/eli/bgbl/1967/267/P57a/NOR40279590"):
            i = self.with_kfg_url(url)
            with self.subTest(url=url), self.assertRaisesRegex(ValueError, "RIS law text"):
                validate_config(self.d, i)
            with self.subTest(url=url, via="calculate_tco"), self.assertRaisesRegex(ValueError, "RIS law text"):
                calculate_tco(self.vehicle(), self.t, self.d, i, allow_draft=True)

    def test_retained_official_url_forms_accepted(self):
        for url in ("https://ris.bka.gv.at/eli/bgbl/1967/267/P57a/NOR40279590",
                    "https://www.ris.bka.gv.at/eli/bgbl/1967/267/P57a",
                    "https://www.ris.bka.gv.at/NormDokument.wxe?Abfrage=Bundesnormen&Gesetzesnummer="
                    "10011384&Artikel=&Paragraf=57a&Anlage=&Uebergangsrecht="):
            i = self.with_kfg_url(url)
            with self.subTest(url=url):
                validate_config(self.d, i)
                r = calculate_tco(self.vehicle(), self.t, self.d, i, allow_draft=True)
                self.assertEqual(r["cost_provenance"]["inspection"], "MARKET_ESTIMATE")

    def test_hostname_with_invalid_characters_is_not_a_source(self):
        for url in ("https://www.oe amtc.at/fahrzeug/begutachtung/", "https://www.oe_amtc.at/x",
                    "https://-oeamtc.at/x", "https://oeamtc..at/x", "https://[::1]/x"):
            i = copy.deepcopy(self.i)
            next(s for s in i["sources"] if s["id"] == "test-market-57a")["url"] = url
            with self.subTest(url=url), self.assertRaisesRegex(ValueError, "Unknown provenance source"):
                validate_config(self.d, i)
            with self.subTest(url=url, via="calculate_tco"), self.assertRaisesRegex(ValueError, "Unknown provenance source"):
                calculate_tco(self.vehicle(), self.t, self.d, i, allow_draft=True)


class Codex222FifthRoundTests(unittest.TestCase):
    """Regressions for the Codex finding (and IPv4 note) at 0141d4b on #222."""

    @classmethod
    def setUpClass(cls):
        cls.t, cls.d, cls.i = load_config_with_test_source()

    def test_invalid_port_or_ip_literal_is_not_a_source(self):
        v = EngineScheduleTests.vehicle(self, "bev", first="2026-07-14")
        for url in ("https://www.oeamtc.at:443x/fahrzeug/begutachtung/",
                    "https://www.oeamtc.at:65536/fahrzeug/begutachtung/",
                    "https://www.oeamtc.at:0/fahrzeug/begutachtung/",
                    "https://www.oeamtc.at:/fahrzeug/begutachtung/",
                    "https://192.0.2.1/fahrzeug/begutachtung/"):
            i = copy.deepcopy(self.i)
            next(s for s in i["sources"] if s["id"] == "test-market-57a")["url"] = url
            with self.subTest(url=url), self.assertRaisesRegex(ValueError, "Unknown provenance source"):
                validate_config(self.d, i)
            with self.subTest(url=url, via="calculate_tco"), self.assertRaisesRegex(ValueError, "Unknown provenance source"):
                calculate_tco(v, self.t, self.d, i, allow_draft=True)

    def test_explicit_valid_port_still_accepted(self):
        i = copy.deepcopy(self.i)
        next(s for s in i["sources"] if s["id"] == "test-market-57a")["url"] = "https://www.oeamtc.at:443/fahrzeug/begutachtung/"
        validate_config(self.d, i)


class AtInspectionRangeTests(unittest.TestCase):
    """Owner decision (#123 intake): the § 57a price is an unverified research range, not a market price."""

    @classmethod
    def setUpClass(cls):
        cls.t, cls.d, cls.i = load_country_config(ROOT)

    def test_range_values(self):
        dflt = self.i["defaults"]
        self.assertEqual((dflt["average_cost_min_eur"], dflt["average_cost_eur"], dflt["average_cost_max_eur"]),
                         (60.30, 94.0, 157.32))

    def test_tag_is_unsourced_default_without_source_and_no_market_estimate(self):
        for path in ("defaults.average_cost_eur", "defaults.average_cost_min_eur", "defaults.average_cost_max_eur"):
            self.assertEqual(self.i["provenance"][path], {"class": "UNSOURCED_DEFAULT", "source_id": None,
                                                          "observed": None}, path)
        self.assertNotIn("MARKET_ESTIMATE", {e["class"] for e in self.i["provenance"].values()})

    def test_dead_oeamtc_and_arboe_sources_are_gone(self):
        text = " ".join(f"{s.get('id')} {s.get('url')}" for s in self.i["sources"]).lower()
        self.assertNotIn("oeamtc", text)
        self.assertNotIn("arboe", text)
        raw = (ROOT / "country-packs" / "AT" / "inspections.yaml").read_text(encoding="utf-8")
        self.assertNotIn("market estimate", raw.lower())
        self.assertIn("409cf365f3edca2b3d6b353f1724846165be4f35c51e551a4658e4f550e43e75", raw)
        self.assertIn("unverified", raw)

    def test_engine_uses_typical_and_exposes_min_max(self):
        v = EngineScheduleTests.vehicle(self, "ice_petrol")
        out = calculate_tco(v, self.t, self.d, self.i, allow_draft=True)
        self.assertEqual(out["inspection_unit_cost_eur"], 94.0)
        self.assertEqual(out["inspection_unit_cost_min_eur"], 60.30)
        self.assertEqual(out["inspection_unit_cost_max_eur"], 157.32)
        self.assertEqual(out["inspection_5y_eur"], 94.0 * out["inspection_count"])
        self.assertEqual(out["cost_provenance"]["inspection"], prov.UNSOURCED_DEFAULT)

    def test_range_order_is_validated(self):
        for key, value in (("average_cost_min_eur", 100.0), ("average_cost_max_eur", 90.0)):
            i = copy.deepcopy(self.i)
            i["defaults"][key] = value
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "average_cost_min_eur <="):
                validate_config(self.d, i)
        i = copy.deepcopy(self.i)
        del i["defaults"]["average_cost_max_eur"]
        with self.assertRaisesRegex(ValueError, "average_cost_max_eur"):
            validate_config(self.d, i)


class EntryPointPlacementTests(unittest.TestCase):
    """CodeRabbit (79897ab, minor): the __main__ guard must follow every test class,
    otherwise `python tests/test_section_57a_schedule.py` silently skips the classes below it."""
    def test_main_guard_is_last_top_level_statement(self):
        import ast
        tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
        last = tree.body[-1]
        self.assertIsInstance(last, ast.If)
        self.assertIn("__main__", ast.unparse(last.test))
        self.assertFalse(any(isinstance(n, ast.ClassDef) for n in tree.body[tree.body.index(last):]))


if __name__ == "__main__":
    unittest.main()
