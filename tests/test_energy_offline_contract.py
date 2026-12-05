"""Offline acceptance tests for the ENERGY SENTINEL contract. Synthetic fixtures only; sockets are disabled."""
import copy
import socket
import sys
import unittest
from datetime import date
from decimal import Decimal as D
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine.energy import model, report  # noqa: E402
from engine.energy.observation import ObservationError, normalize_observation, retail_price, convert_currency  # noqa: E402
from engine.energy.tariff import (build_tariff, local_day_hours, select_tariff, validate_hourly_profile,  # noqa: E402
                                  validate_tariff_set)

AS_OF = date(2026, 12, 5)
SHA = "a" * 64


def raw(**kw):
    base = {
        "provider_id": "SYNTH-PROVIDER", "dataset_id": "SYNTH-RETAIL-HOME", "source_uri": "synthetic://fixture/1",
        "artifact_sha256": SHA, "retrieved_utc": "2026-12-01T00:00:00Z",
        "interval_start_utc": "2027-01-01T00:00:00Z", "interval_end_utc": "2028-01-01T00:00:00Z",
        "original_timezone": "Europe/Vienna", "effective_from": "2027-01-01", "effective_to": "2027-12-31",
        "geography": {"country": "AT", "region": "AT-9", "granularity": "MUNICIPALITY"},
        "currency": "EUR", "original_unit": "EUR/kWh", "value": "0.25", "tax_basis": "GROSS",
        "price_layer": "RETAIL_OFFER", "license_evidence_id": "SYNTH-LIC-1", "license_valid_until": "2027-12-31",
        "license_approved": True, "allowed_purpose": "COMMERCIAL_REPORT", "attribution": "Synthetic Fixture Data",
        "freshness_max_age_days": 30, "data_kind": "SYNTHETIC",
    }
    base.update(kw)
    return base


def no_network(*a, **k):
    raise AssertionError("network access attempted")


class NoNetworkCase(unittest.TestCase):
    """Base class: every test in this module runs with outbound sockets disabled."""

    def setUp(self):
        self._c, self._gai = socket.socket.connect, socket.getaddrinfo
        socket.socket.connect = no_network
        socket.getaddrinfo = no_network

    def tearDown(self):
        socket.socket.connect, socket.getaddrinfo = self._c, self._gai


class ObservationTests(NoNetworkCase):

    def rej(self, code, **kw):
        with self.assertRaises(ObservationError) as cx:
            normalize_observation(raw(**kw), as_of=AS_OF)
        self.assertEqual(cx.exception.code, code)

    def test_valid_retail(self):
        o = normalize_observation(raw(), as_of=AS_OF)
        self.assertEqual(retail_price(o), D("0.25"))
        self.assertEqual(o.normalized_unit, "EUR/kWh")

    def test_mwh_to_kwh(self):
        o = normalize_observation(raw(original_unit="EUR/MWh", value="85.50", price_layer="WHOLESALE"), as_of=AS_OF)
        self.assertEqual(o.value, D("0.0855"))
        self.assertEqual(o.original_value, D("85.50"))

    def test_wholesale_not_retail(self):
        o = normalize_observation(raw(price_layer="WHOLESALE"), as_of=AS_OF)
        with self.assertRaises(ObservationError) as cx:
            retail_price(o)
        self.assertEqual(cx.exception.code, "WHOLESALE_AS_RETAIL")
        with self.assertRaises(ObservationError):
            build_tariff("T", o, valid_from=date(2027, 1, 1), valid_to=date(2027, 12, 31))

    def test_average_not_local_quote(self):
        o = normalize_observation(raw(price_layer="STATISTICAL_AVERAGE"), as_of=AS_OF)
        with self.assertRaises(ObservationError) as cx:
            retail_price(o)
        self.assertEqual(cx.exception.code, "AVERAGE_AS_LOCAL_QUOTE")

    def test_missing_license(self):
        self.rej("LICENSE_MISSING", license_evidence_id=None)

    def test_expired_license(self):
        self.rej("LICENSE_EXPIRED", license_valid_until="2026-12-04")

    def test_unapproved_license(self):
        self.rej("LICENSE_NOT_APPROVED", license_approved=False)

    def test_missing_attribution(self):
        self.rej("ATTRIBUTION_MISSING", attribution="")

    def test_missing_geography(self):
        self.rej("GEOGRAPHY_MISSING", geography=None)
        self.rej("GEOGRAPHY_MISSING", geography={"country": "AT"})

    def test_missing_or_invalid_currency(self):
        self.rej("CURRENCY_MISSING", currency=None)
        self.rej("CURRENCY_INVALID", currency="USD")
        self.rej("CURRENCY_UNIT_MISMATCH", currency="CHF")  # unit EUR/kWh

    def test_missing_unit(self):
        self.rej("MISSING_UNIT", original_unit=None)
        self.rej("MISSING_UNIT", original_unit="kWh")

    def test_stale(self):
        self.rej("STALE_PRICE", retrieved_utc="2026-10-01T00:00:00Z")

    def test_invalid_interval(self):
        self.rej("INVALID_INTERVAL", interval_start_utc="2028-01-01T00:00:00Z")
        self.rej("INVALID_INTERVAL", interval_start_utc="2027-01-01T00:00:00")  # no offset

    def test_float_rejected(self):
        self.rej("FLOAT_VALUE", value=0.25)

    def test_chf_stays_chf_and_fx_unsupported(self):
        o = normalize_observation(raw(currency="CHF", original_unit="CHF/kWh", value="0.30"), as_of=AS_OF)
        self.assertEqual((o.currency, o.normalized_unit), ("CHF", "CHF/kWh"))
        with self.assertRaises(ObservationError) as cx:
            convert_currency(o.value, "CHF", "EUR")
        self.assertEqual(cx.exception.code, "UNSUPPORTED_FX")
        self.rej("UNSUPPORTED_FX", currency="CHF", original_unit="CHF/kWh", fx={"rate": "1.05"})

    def test_negative_retail_rejected(self):
        self.rej("NEGATIVE_PRICE", value="-0.01")


def tariffs_fixture():
    home = normalize_observation(raw(), as_of=AS_OF)
    pub = normalize_observation(raw(dataset_id="SYNTH-RETAIL-PUBLIC", value="0.50"), as_of=AS_OF)
    v = dict(valid_from=date(2027, 1, 1), valid_to=date(2027, 12, 31), region="AT-9")
    th = build_tariff("HOME-T", home, [{"fee_id": "HOME-STANDING", "kind": "FIXED_MONTHLY", "amount": "5.00"}], product_scope="HOME", **v)
    tp = build_tariff("PUBLIC-T", pub, [{"fee_id": "PUB-SESSION", "kind": "SESSION", "amount": "1.00"}], product_scope="PUBLIC", **v)
    return [th, tp], [home, pub]


def scenario(**kw):
    s = {
        "year": 2027, "country": "AT", "region": "AT-9", "currency": "EUR", "consumption_basis": "MAINS",
        "monthly_vehicle_kwh": ["100"] * 12, "premises_demand_kwh": ["100"] * 12,
        "pv_generation_kwh": ["0"] * 5 + ["150"] * 3 + ["0"] * 4,
        "vehicle_availability_kwh": ["50"] * 12, "charger_capacity_kwh": ["40"] * 12,
        "pv_export_opportunity_price": "0.08",
        "distribution": {"HOME": "0.8", "PUBLIC": "0.2"},
        "location_tariffs": {"HOME": "HOME", "PUBLIC": "PUBLIC", "WORK": "HOME"},
        "sessions_per_month": {"PUBLIC": 2},
    }
    s.update(kw)
    return s


class ModelTests(NoNetworkCase):
    def setUp(self):
        super().setUp()
        self.t, self.o = tariffs_fixture()

    def err(self, code, **kw):
        with self.assertRaises(ObservationError) as cx:
            model.build_canonical(scenario(**kw), self.t, self.o)
        self.assertEqual(cx.exception.code, code)

    def test_golden_monthly_and_annual(self):
        p = model.build_canonical(scenario(), self.t, self.o)
        m = p["monthly_energy_expenditure"]
        self.assertEqual(m[0]["total"], "37.00")
        self.assertEqual(m[0]["components"]["grid_energy"], "30.00")
        self.assertEqual(m[5]["total"], "30.20")  # solar 40 kWh at 0.08 opportunity cost
        self.assertEqual(m[5]["solar_kwh"], "40.000")
        self.assertEqual(p["annual_energy_expenditure"]["total"], "423.60")
        self.assertEqual(sum(D(r["total"]) for r in m), D("423.60"))

    def test_seasonal(self):
        s = model.build_canonical(scenario(), self.t, self.o)["seasonal_consumption"]
        self.assertEqual(s["SUMMER"]["mains_kwh"], "300.000")
        self.assertEqual(s["SUMMER"]["solar_kwh"], "120.000")
        self.assertEqual(s["WINTER"]["cost"], "111.00")
        self.assertEqual(sum(D(v["mains_kwh"]) for v in s.values()), D("1200.000"))

    def test_solar_not_ev_energy_before_premises(self):
        s = scenario(premises_demand_kwh=["200"] * 12)  # PV fully consumed by premises
        p = model.build_canonical(s, self.t, self.o)
        self.assertEqual(p["monthly_energy_expenditure"][5]["solar_kwh"], "0.000")

    def test_solar_bounds(self):
        s = scenario(vehicle_availability_kwh=["10"] * 12)
        self.assertEqual(model.build_canonical(s, self.t, self.o)["monthly_energy_expenditure"][5]["solar_kwh"], "10.000")
        s = scenario(charger_capacity_kwh=["5"] * 12)
        self.assertEqual(model.build_canonical(s, self.t, self.o)["monthly_energy_expenditure"][5]["solar_kwh"], "5.000")

    def test_solar_over_allocation_rejected(self):
        self.err("SOLAR_OVER_ALLOCATION", claimed_solar_kwh=["0"] * 5 + ["41"] * 3 + ["0"] * 4)

    def test_shares_must_sum_to_one(self):
        self.err("DISTRIBUTION_SUM", distribution={"HOME": "0.8", "PUBLIC": "0.3"})
        self.err("DISTRIBUTION_SUM", distribution={"HOME": "0.7", "PUBLIC": "0.2"})
        self.err("DISTRIBUTION_NEGATIVE", distribution={"HOME": "1.2", "PUBLIC": "-0.2"})

    def test_negative_demand(self):
        self.err("NEGATIVE_DEMAND", premises_demand_kwh=["-1"] + ["100"] * 11)
        self.err("NEGATIVE_DEMAND", monthly_vehicle_kwh=["-1"] + ["100"] * 11)

    def test_profile_length(self):
        self.err("PROFILE_LENGTH", monthly_vehicle_kwh=["100"] * 11)

    def test_charging_loss_once(self):
        self.err("DOUBLE_CHARGING_LOSS", charging_loss_factor="0.10")  # MAINS basis already inclusive
        self.err("LOSS_FACTOR_REQUIRED", consumption_basis="BATTERY")
        p = model.build_canonical(scenario(consumption_basis="BATTERY", charging_loss_factor="0.10",
                                           pv_generation_kwh=["0"] * 12), self.t, self.o)
        self.assertEqual(p["monthly_energy_expenditure"][0]["mains_kwh"], "110.000")
        self.assertEqual(p["monthly_energy_expenditure"][0]["components"]["grid_energy"], "33.00")

    def test_shared_fee_allocated_once(self):
        # two charging locations bound to the same tariff: its fixed fee is charged once, not per location
        s = scenario(distribution={"HOME": "0.5", "WORK": "0.5"}, location_tariffs={"HOME": "HOME", "WORK": "HOME"},
                     sessions_per_month={})
        c = model.build_canonical(s, self.t, self.o)["monthly_energy_expenditure"][0]["components"]
        self.assertEqual(c["fixed"], "5.00")

    def _two(self, home_fees, pub_fees, **kw):
        v = dict(valid_from=date(2027, 1, 1), valid_to=date(2027, 12, 31), region="AT-9")
        return [build_tariff("HOME-T", self.o[0], home_fees, product_scope="HOME", **v),
                build_tariff("PUBLIC-T", self.o[1], pub_fees, product_scope="PUBLIC", **v)]

    def test_fee_id_conflict_across_months(self):
        # one fee_id must mean one fee for the whole year, not just within a month
        f1 = [{"fee_id": "F", "kind": "FIXED_MONTHLY", "amount": "10.00"}]
        f2 = [{"fee_id": "F", "kind": "FIXED_MONTHLY", "amount": "15.00"}]
        h1 = build_tariff("HOME-H1", self.o[0], f1, product_scope="HOME", region="AT-9",
                          valid_from=date(2027, 1, 1), valid_to=date(2027, 6, 30))
        h2 = build_tariff("HOME-H2", self.o[0], f2, product_scope="HOME", region="AT-9",
                          valid_from=date(2027, 7, 1), valid_to=date(2027, 12, 31))
        pub = self._two([], [])[1]
        with self.assertRaises(ObservationError) as cx:
            model._monthly(scenario(sessions_per_month={}), [h1, h2, pub])
        self.assertEqual(cx.exception.code, "FEE_ID_CONFLICT")

    def test_same_fee_id_on_two_tariffs_charged_once(self):
        sub = {"fee_id": "EMSP-SUB", "kind": "SUBSCRIPTION_MONTHLY", "amount": "10.00"}
        t = self._two([sub], [sub])
        c = model.build_canonical(scenario(sessions_per_month={}), t, self.o)["monthly_energy_expenditure"][0]["components"]
        self.assertEqual(c["subscription"], "10.00")
        t = self._two([sub], [dict(sub, amount="12.00")])
        with self.assertRaises(ObservationError) as cx:
            model.build_canonical(scenario(sessions_per_month={}), t, self.o)
        self.assertEqual(cx.exception.code, "FEE_ID_CONFLICT")
        # distinct fee ids on two tariffs are both charged
        t = self._two([sub], [dict(sub, fee_id="OTHER")])
        c = model.build_canonical(scenario(sessions_per_month={}), t, self.o)["monthly_energy_expenditure"][0]["components"]
        self.assertEqual(c["subscription"], "20.00")

    def test_tariff_validity_bound_to_source_effective_window(self):
        half = normalize_observation(raw(effective_to="2027-06-30"), as_of=AS_OF)
        v = dict(valid_from=date(2027, 1, 1), valid_to=date(2027, 12, 31), region="AT-9")
        t = [build_tariff("HOME-T", half, [], product_scope="HOME", **v), self.t[1]]
        with self.assertRaises(ObservationError) as cx:
            model.build_canonical(scenario(), t, [half, self.o[1]])
        self.assertEqual(cx.exception.code, "TARIFF_OUTSIDE_SOURCE_WINDOW")
        open_ended = normalize_observation(raw(effective_to=None), as_of=AS_OF)
        t = [build_tariff("HOME-T", open_ended, [], product_scope="HOME", **v), self.t[1]]
        with self.assertRaises(ObservationError) as cx:
            model.build_canonical(scenario(), t, [open_ended, self.o[1]])
        self.assertEqual(cx.exception.code, "TARIFF_OUTSIDE_SOURCE_WINDOW")

    def test_public_monthly_expenditure_enforces_sources(self):
        from engine.energy.tariff import Tariff
        w = normalize_observation(raw(price_layer="WHOLESALE", original_unit="EUR/MWh", value="85.5"), as_of=AS_OF)
        mk = lambda tid, sc: Tariff(tid, "AT", "AT-9", "EUR", "GROSS", date(2027, 1, 1), date(2027, 12, 31), w.value, (),
                                   (f"{w.dataset_id}@{w.artifact_sha256}",), sc)
        with self.assertRaises(ObservationError) as cx:
            model.monthly_expenditure(scenario(), [mk("W1", "HOME"), mk("W2", "PUBLIC")], [w])
        self.assertEqual(cx.exception.code, "WHOLESALE_AS_RETAIL")
        with self.assertRaises(ObservationError) as cx:
            model.monthly_expenditure(scenario(), self.t, [self.o[0]])
        self.assertEqual(cx.exception.code, "TARIFF_SOURCE_MISSING")
        self.assertEqual(model.monthly_expenditure(scenario(), self.t, self.o)["annual_total"], D("423.60"))

    def test_solar_claim_without_home_share_rejected(self):
        self.err("SOLAR_OVER_ALLOCATION", distribution={"HOME": "0", "PUBLIC": "1"},
                 claimed_solar_kwh=["0"] * 5 + ["10"] * 3 + ["0"] * 4)
        self.err("SOLAR_OVER_ALLOCATION", distribution={"PUBLIC": "1"}, claimed_solar_kwh=["1"] * 12)
        p = model.build_canonical(scenario(distribution={"PUBLIC": "1"}, claimed_solar_kwh=["0"] * 12), self.t, self.o)
        self.assertEqual(p["monthly_energy_expenditure"][5]["solar_kwh"], "0.000")

    def test_missing_scenario_fields_typed(self):
        for f in ("currency", "country", "year", "location_tariffs"):
            s = scenario()
            del s[f]
            with self.assertRaises(ObservationError) as cx:
                model.build_canonical(s, self.t, self.o)
            self.assertEqual(cx.exception.code, "SCENARIO_FIELD_MISSING", f)
            with self.assertRaises(ObservationError) as cx:
                model.monthly_expenditure(s, self.t, self.o)
            self.assertEqual(cx.exception.code, "SCENARIO_FIELD_MISSING", f)

    def test_missing_billing_quantity_refused(self):
        self.err("BILLING_QUANTITY_MISSING", sessions_per_month={})  # PUBLIC tariff has a SESSION fee
        s = scenario()
        del s["sessions_per_month"]
        with self.assertRaises(ObservationError) as cx:
            model.build_canonical(s, self.t, self.o)
        self.assertEqual(cx.exception.code, "BILLING_QUANTITY_MISSING")
        # zero is a declared quantity, not a missing one
        p = model.build_canonical(scenario(sessions_per_month={"PUBLIC": 0}), self.t, self.o)
        self.assertEqual(p["monthly_energy_expenditure"][0]["components"]["session"], "0.00")
        self.err("NEGATIVE_DEMAND", sessions_per_month={"PUBLIC": -1})

    def test_duplicate_observation_key_rejected(self):
        dup = normalize_observation(raw(value="0.99"), as_of=AS_OF)  # same dataset_id@sha as self.o[0]
        with self.assertRaises(ObservationError) as cx:
            model.build_canonical(scenario(), self.t, self.o + [dup])
        self.assertEqual(cx.exception.code, "DUPLICATE_OBSERVATION")

    def test_fee_overlap_check_order_independent(self):
        a = {"fee_id": "A", "kind": "FIXED_MONTHLY", "amount": "1.00"}
        b = {"fee_id": "B", "kind": "SUBSCRIPTION_MONTHLY", "amount": "2.00"}
        v = dict(valid_from=date(2027, 1, 1), valid_to=date(2027, 12, 31), region="AT-9", product_scope="HOME")
        validate_tariff_set([build_tariff("X", self.o[0], [a, b], **v), build_tariff("Y", self.o[0], [b, a], **v)])
        with self.assertRaises(ObservationError) as cx:
            validate_tariff_set([build_tariff("X", self.o[0], [a, b], **v),
                                 build_tariff("Y", self.o[0], [dict(b, amount="3.00"), a], **v)])
        self.assertEqual(cx.exception.code, "OVERLAPPING_TARIFF")

    def test_mid_month_change_with_reused_tariff_id_rejected(self):
        v = dict(region="AT-9", product_scope="HOME")
        cheap = normalize_observation(raw(value="0.20", dataset_id="H2"), as_of=AS_OF)
        a = build_tariff("HOME-T", self.o[0], [], valid_from=date(2027, 1, 1), valid_to=date(2027, 3, 15), **v)
        b = build_tariff("HOME-T", cheap, [], valid_from=date(2027, 3, 16), valid_to=date(2027, 12, 31), **v)
        with self.assertRaises(ObservationError) as cx:
            model.build_canonical(scenario(distribution={"HOME": "1"}, sessions_per_month={}), [a, b, self.t[1]],
                                  self.o + [cheap])
        self.assertEqual(cx.exception.code, "TARIFF_CHANGE_IN_MONTH")
        # a coverage gap inside a month is also rejected, not priced at the first-day tariff
        a = build_tariff("HOME-T", self.o[0], [], valid_from=date(2027, 1, 1), valid_to=date(2027, 3, 10), **v)
        b = build_tariff("HOME-T", self.o[0], [], valid_from=date(2027, 3, 20), valid_to=date(2027, 12, 31), **v)
        with self.assertRaises(ObservationError) as cx:
            model.build_canonical(scenario(distribution={"HOME": "1"}, sessions_per_month={}), [a, b, self.t[1]], self.o)
        self.assertEqual(cx.exception.code, "TARIFF_CHANGE_IN_MONTH")
        # month-aligned change is fine
        cheap2 = normalize_observation(raw(value="0.20", dataset_id="H3"), as_of=AS_OF)
        a = build_tariff("HOME-T", self.o[0], [], valid_from=date(2027, 1, 1), valid_to=date(2027, 6, 30), **v)
        b = build_tariff("HOME-T2", cheap2, [], valid_from=date(2027, 7, 1), valid_to=date(2027, 12, 31), **v)
        p = model.build_canonical(scenario(distribution={"HOME": "1"}, sessions_per_month={}, pv_generation_kwh=["0"] * 12),
                                  [a, b, self.t[1]], self.o + [cheap2])
        self.assertEqual(p["monthly_energy_expenditure"][6]["components"]["grid_energy"], "20.00")

    def test_claimed_solar_not_carried_into_strategies(self):
        claim = ["0"] * 5 + ["40"] * 3 + ["0"] * 4
        strats = {"BASELINE": {"HOME": "0.8", "PUBLIC": "0.2"}, "MOSTLY_PUBLIC": {"HOME": "0.1", "PUBLIC": "0.9"},
                  "PUBLIC_ONLY": {"PUBLIC": "1"}}
        p = model.build_canonical(scenario(claimed_solar_kwh=claim), self.t, self.o, strategies=strats)
        by = {s["strategy_id"]: s for s in p["charging_strategy_comparison"]}
        self.assertEqual(set(by), set(strats))
        # MOSTLY_PUBLIC: home share 10 kWh/month bounds solar to 10, not the baseline's claimed 40
        ref = model.build_canonical(scenario(distribution=strats["MOSTLY_PUBLIC"]), self.t, self.o)
        self.assertEqual(by["MOSTLY_PUBLIC"]["annual_total"], ref["annual_energy_expenditure"]["total"])
        self.assertEqual(by["BASELINE"]["annual_total"], p["annual_energy_expenditure"]["total"])

    def test_fee_currency_and_sign_checked_on_hand_built_tariffs(self):
        from engine.energy.tariff import Fee, Tariff
        mk = lambda fee: Tariff("HOME-T", "AT", "AT-9", "EUR", "GROSS", date(2027, 1, 1), date(2027, 12, 31),
                                self.o[0].value, (fee,), self.t[0].observation_ids, "HOME")
        for fee, code in ((Fee("F", "FIXED_MONTHLY", D("1"), "CHF"), "CURRENCY_MISMATCH"),
                          (Fee("F", "FIXED_MONTHLY", D("-1"), "EUR"), "NEGATIVE_FEE")):
            with self.assertRaises(ObservationError) as cx:
                model.build_canonical(scenario(), [mk(fee), self.t[1]], self.o)
            self.assertEqual(cx.exception.code, code)
        neg = Tariff("HOME-T", "AT", "AT-9", "EUR", "GROSS", date(2027, 1, 1), date(2027, 12, 31), D("-0.10"), (),
                     self.t[0].observation_ids, "HOME")
        with self.assertRaises(ObservationError) as cx:
            model._monthly(scenario(), [neg, self.t[1]])
        self.assertEqual(cx.exception.code, "NEGATIVE_PRICE")

    def test_usage_fee_id_conflict(self):
        t = self._two([{"fee_id": "S", "kind": "SESSION", "amount": "1.00"}],
                      [{"fee_id": "S", "kind": "SESSION", "amount": "2.00"}])
        with self.assertRaises(ObservationError) as cx:
            model.build_canonical(scenario(sessions_per_month={"HOME": 1, "PUBLIC": 2}), t, self.o)
        self.assertEqual(cx.exception.code, "FEE_ID_CONFLICT")

    def test_unknown_solar_location_rejected(self):
        self.err("SOLAR_LOCATION_UNKNOWN", solar_location="HOMEE")

    def test_strategies_ranked_on_one_solar_basis(self):
        claim = ["0"] * 5 + ["20"] * 3 + ["0"] * 4  # below the 40 kWh bound
        p = model.build_canonical(scenario(claimed_solar_kwh=claim), self.t, self.o)
        unclaimed = model.build_canonical(scenario(), self.t, self.o)
        base = p["charging_strategy_comparison"][0]
        self.assertEqual(base["solar_basis"], "MODELLED_BOUND")
        self.assertEqual(base["annual_total"], unclaimed["annual_energy_expenditure"]["total"])
        self.assertNotEqual(p["annual_energy_expenditure"]["total"], unclaimed["annual_energy_expenditure"]["total"])
        self.assertEqual(p["inputs"]["headline_solar_basis"], "CLAIMED")

    def test_untraced_fees_block_verified(self):
        obs = [normalize_observation(raw(data_kind="OBSERVATION"), as_of=AS_OF),
               normalize_observation(raw(dataset_id="P", value="0.50", data_kind="OBSERVATION"), as_of=AS_OF)]
        v = dict(valid_from=date(2027, 1, 1), valid_to=date(2027, 12, 31), region="AT-9")
        t = [build_tariff("HOME-T", obs[0], [{"fee_id": "F", "kind": "FIXED_MONTHLY", "amount": "5"}], product_scope="HOME", **v),
             build_tariff("PUBLIC-T", obs[1], [], product_scope="PUBLIC", **v)]
        p = model.build_canonical(scenario(sessions_per_month={}), t, obs)
        self.assertIn("UNTRACED_FEES:HOME-T", p["source_completeness"]["missing"])
        self.assertNotEqual(p["report_status"], "VERIFIED_ELIGIBLE")
        with self.assertRaises(ObservationError):
            model.require_verified(p)

    def test_payload_inputs_and_order_independent_hash(self):
        p = model.build_canonical(scenario(), self.t, self.o)
        self.assertEqual(p["inputs"]["distribution"], {"HOME": "0.8", "PUBLIC": "0.2"})
        self.assertEqual(p["inputs"]["location_product_scopes"]["PUBLIC"], "PUBLIC")
        self.assertEqual(p["inputs"]["solar_location"], "HOME")
        self.assertEqual(p["monthly_energy_expenditure"][0]["applied_tariffs"], {"HOME": "HOME-T", "PUBLIC": "PUBLIC-T"})
        rev = model.build_canonical(scenario(), list(reversed(self.t)), list(reversed(self.o)))
        self.assertEqual(rev["integrity"]["sha256"], p["integrity"]["sha256"])

    def test_exact_total_is_private(self):
        self.assertFalse(hasattr(model, "monthly_exact_total"))

    def test_fee_kind_and_id_conflicts(self):
        from engine.energy.tariff import Fee, Tariff
        bad = Tariff("HOME-T", "AT", "AT-9", "EUR", "GROSS", date(2027, 1, 1), date(2027, 12, 31), self.o[0].value,
                     (Fee("X", "BOGUS", D("1"), "EUR"),), self.t[0].observation_ids, "HOME")
        with self.assertRaises(ObservationError) as cx:
            model.build_canonical(scenario(), [bad, self.t[1]], self.o)
        self.assertEqual(cx.exception.code, "FEE_KIND_INVALID")
        t = self._two([{"fee_id": "SAME", "kind": "FIXED_MONTHLY", "amount": "1.00"}],
                      [{"fee_id": "SAME", "kind": "SESSION", "amount": "1.00"}])
        with self.assertRaises(ObservationError) as cx:
            model.build_canonical(scenario(), t, self.o)
        self.assertEqual(cx.exception.code, "FEE_ID_CONFLICT")

    def test_hand_built_tariff_from_wholesale_is_rejected(self):
        from engine.energy.tariff import Tariff
        w = normalize_observation(raw(price_layer="WHOLESALE", original_unit="EUR/MWh", value="85.5"), as_of=AS_OF)
        mk = lambda tid, sc: Tariff(tid, "AT", "AT-9", "EUR", "GROSS", date(2027, 1, 1), date(2027, 12, 31), w.value, (),
                                   (f"{w.dataset_id}@{w.artifact_sha256}",), sc)
        with self.assertRaises(ObservationError) as cx:
            model.build_canonical(scenario(), [mk("W1", "HOME"), mk("W2", "PUBLIC")], [w])
        self.assertEqual(cx.exception.code, "WHOLESALE_AS_RETAIL")

    def test_tariff_without_supplied_observation_rejected(self):
        with self.assertRaises(ObservationError) as cx:
            model.build_canonical(scenario(), self.t, [self.o[0]])  # public tariff source missing
        self.assertEqual(cx.exception.code, "TARIFF_SOURCE_MISSING")

    def test_foreign_currency_observation_rejected(self):
        chf = normalize_observation(raw(currency="CHF", original_unit="CHF/kWh", value="0.30", dataset_id="CHF-SRC"), as_of=AS_OF)
        with self.assertRaises(ObservationError) as cx:
            model.build_canonical(scenario(), self.t, self.o + [chf])
        self.assertEqual(cx.exception.code, "CURRENCY_MISMATCH")

    def test_fee_kinds_separate(self):
        o = self.o
        fees = [{"fee_id": "A", "kind": "FIXED_MONTHLY", "amount": "1.00"},
                {"fee_id": "B", "kind": "SUBSCRIPTION_MONTHLY", "amount": "2.00"},
                {"fee_id": "C", "kind": "SESSION", "amount": "0.50"},
                {"fee_id": "D", "kind": "DEMAND_PER_KW_MONTH", "amount": "3.00"},
                {"fee_id": "E", "kind": "IDLE_PER_MINUTE", "amount": "0.10"}]
        v = dict(valid_from=date(2027, 1, 1), valid_to=date(2027, 12, 31), region="AT-9")
        th = build_tariff("HOME-T", o[0], fees, product_scope="HOME", **v)
        tp = build_tariff("PUBLIC-T", o[1], [], product_scope="PUBLIC", **v)
        s = scenario(sessions_per_month={"HOME": 4}, demand_kw={"HOME": 2}, idle_minutes_per_month={"HOME": 10})
        c = model.build_canonical(s, [th, tp], o)["monthly_energy_expenditure"][0]["components"]
        self.assertEqual((c["fixed"], c["subscription"], c["session"], c["demand"], c["idle"]),
                         ("1.00", "2.00", "2.00", "6.00", "1.00"))

    def test_tariff_validity_and_geography(self):
        t = self.t
        self.assertEqual(select_tariff([t[0]], day=date(2027, 6, 1), country="AT", region="AT-9").tariff_id, "HOME-T")
        with self.assertRaises(ObservationError) as cx:
            select_tariff([t[0]], day=date(2028, 1, 1), country="AT", region="AT-9")
        self.assertEqual(cx.exception.code, "NO_VALID_TARIFF")
        with self.assertRaises(ObservationError) as cx:
            select_tariff([t[0]], day=date(2027, 6, 1), country="DE", region=None)
        self.assertEqual(cx.exception.code, "NO_VALID_TARIFF")
        with self.assertRaises(ObservationError) as cx:
            select_tariff([t[0]], day=date(2027, 6, 1), country="AT", region="AT-3")
        self.assertEqual(cx.exception.code, "NO_VALID_TARIFF")

    def test_overlapping_conflicting_tariff(self):
        o = self.o
        v = dict(valid_from=date(2027, 1, 1), valid_to=date(2027, 12, 31), region="AT-9")
        a = build_tariff("A", o[0], [], **v)
        b = build_tariff("B", o[1], [], **v)
        with self.assertRaises(ObservationError) as cx:
            select_tariff([a, b], day=date(2027, 3, 1), country="AT", region="AT-9")
        self.assertEqual(cx.exception.code, "OVERLAPPING_TARIFF")

    def test_mixed_vat_basis(self):
        net = normalize_observation(raw(tax_basis="NET", value="0.20"), as_of=AS_OF)
        v = dict(valid_from=date(2028, 1, 1), valid_to=date(2028, 12, 31), region="AT-9")
        with self.assertRaises(ObservationError) as cx:
            validate_tariff_set([self.t[0], build_tariff("N", net, [], **v)])
        self.assertEqual(cx.exception.code, "MIXED_VAT_BASIS")

    def test_tariff_geography_binding_to_observation(self):
        with self.assertRaises(ObservationError) as cx:
            build_tariff("X", self.o[0], [], valid_from=date(2027, 1, 1), valid_to=date(2027, 12, 31), region="AT-3")
        self.assertEqual(cx.exception.code, "GEOGRAPHY_MISMATCH")

    def test_tariff_change_inside_month_rejected(self):
        o = self.o
        a = build_tariff("A", o[0], [], valid_from=date(2027, 1, 1), valid_to=date(2027, 6, 15), region="AT-9", product_scope="HOME")
        b = build_tariff("B", o[1], [], valid_from=date(2027, 6, 16), valid_to=date(2027, 12, 31), region="AT-9", product_scope="HOME")
        s = scenario(distribution={"HOME": "1"}, location_tariffs={"HOME": "HOME"})
        with self.assertRaises(ObservationError) as cx:
            model.build_canonical(s, [a, b], o)
        self.assertEqual(cx.exception.code, "TARIFF_CHANGE_IN_MONTH")

    def test_dst_hours(self):
        self.assertEqual(local_day_hours(date(2027, 3, 28), "Europe/Vienna"), 23)
        self.assertEqual(local_day_hours(date(2027, 10, 31), "Europe/Vienna"), 25)
        self.assertEqual(local_day_hours(date(2027, 6, 1), "Europe/Vienna"), 24)
        validate_hourly_profile([D(1)] * 23, date(2027, 3, 28), "Europe/Vienna")
        for bad_day, n in ((date(2027, 3, 28), 24), (date(2027, 10, 31), 24)):
            with self.assertRaises(ObservationError) as cx:
                validate_hourly_profile([D(1)] * n, bad_day, "Europe/Vienna")
            self.assertEqual(cx.exception.code, "DST_HOUR_COUNT")
        with self.assertRaises(ObservationError) as cx:
            validate_hourly_profile([D(-1)] + [D(1)] * 22, date(2027, 3, 28), "Europe/Vienna")
        self.assertEqual(cx.exception.code, "NEGATIVE_DEMAND")


class ReportOutputTests(NoNetworkCase):
    FUEL = {"currency": "EUR", "annual_km": "12000", "fuel_l_per_100km": "6", "fuel_price_per_litre": "1.50"}
    STRATS = {"MOSTLY_HOME": {"HOME": "0.8", "PUBLIC": "0.2"}, "ALL_PUBLIC": {"HOME": "0", "PUBLIC": "1"},
              "ALL_HOME": {"HOME": "1", "PUBLIC": "0"}}

    def setUp(self):
        super().setUp()
        self.t, self.o = tariffs_fixture()
        self.p = model.build_canonical(scenario(), self.t, self.o, strategies=self.STRATS, fuel=self.FUEL, report_id="R-1")

    def test_strategy_comparison(self):
        s = self.p["charging_strategy_comparison"]
        self.assertEqual([x["strategy_id"] for x in s], ["ALL_HOME", "MOSTLY_HOME", "ALL_PUBLIC"])
        self.assertEqual(s[1]["annual_total"], "423.60")
        self.assertEqual([x["rank"] for x in s], [1, 2, 3])

    def test_fuel_and_electricity_sensitivity(self):
        f = {x["price_change"]: x for x in self.p["fuel_price_sensitivity"]}
        self.assertEqual(f["0"]["annual_fuel_cost"], "1080.00")
        self.assertEqual(f["0.10"]["annual_fuel_cost"], "1188.00")
        self.assertEqual(f["0"]["annual_difference_fuel_minus_electric"], "656.40")
        e = {x["price_change"]: x["annual_total"] for x in self.p["electricity_price_sensitivity"]}
        self.assertEqual(e["0"], "423.60")
        self.assertEqual(e["0.10"], "456.60")  # +10% of 330.00 energy cost; fees/solar opportunity unchanged
        self.assertEqual(e["-0.20"], "357.60")

    def test_break_even(self):
        be = self.p["break_even_electricity_price"]
        self.assertEqual((be["status"], be["price_per_kwh"]), ("OK", "0.913333"))
        # independent hand algebra: non-energy cost 93.60, grid kWh 1080, fuel 1080.00 => (1080.00-93.60)/1080
        self.assertEqual(str(((D("1080.00") - D("93.60")) / D("1080")).quantize(D("0.000001"))), "0.913333")
        # round trip of the REPORTED uniform price: non-energy cost + price * grid kWh reproduces fuel cost to the cent
        grid = sum(D(r["grid_kwh"]) for r in self.p["monthly_energy_expenditure"])
        a0 = model._monthly_exact_total(scenario(), self.t, D(0))
        self.assertEqual((a0 + D(be["price_per_kwh"]) * grid).quantize(D("0.01")), D("1080.00"))

    def test_break_even_not_achievable(self):
        p = model.build_canonical(scenario(), self.t, self.o, fuel={"currency": "EUR", "annual_km": "0", "fuel_l_per_100km": "6", "fuel_price_per_litre": "1.5"})
        self.assertEqual(p["break_even_electricity_price"]["status"], "NOT_ACHIEVABLE")

    def test_break_even_zero_price_is_achievable(self):
        # fuel cost equals the non-energy cost exactly (93.60): break-even price is 0, not NOT_ACHIEVABLE
        fuel = {"currency": "EUR", "annual_km": "1040", "fuel_l_per_100km": "6", "fuel_price_per_litre": "1.5"}
        be = model.build_canonical(scenario(), self.t, self.o, fuel=fuel)["break_even_electricity_price"]
        self.assertEqual((be["status"], be["price_per_kwh"]), ("OK", "0.000000"))

    def test_sources_carry_freshness_and_unit_metadata(self):
        src = self.p["source_completeness"]["sources"][0]
        self.assertEqual(src["retrieved_utc"], "2026-12-01T00:00:00+00:00")
        self.assertEqual(src["interval"], {"start_utc": "2027-01-01T00:00:00+00:00", "end_utc": "2028-01-01T00:00:00+00:00"})
        self.assertEqual(src["effective"], {"from": "2027-01-01", "to": "2027-12-31"})
        self.assertEqual((src["freshness_max_age_days"], src["original_unit"], src["geography"]["granularity"]),
                         (30, "EUR/kWh", "MUNICIPALITY"))
        self.assertIn("normalized_unit", src)

    def test_render_text_never_prints_none(self):
        p = model.build_canonical(scenario(), self.t, self.o,
                                  fuel={"currency": "EUR", "annual_km": "0", "fuel_l_per_100km": "6", "fuel_price_per_litre": "1.5"})
        txt = report.render_text(p)
        self.assertNotIn("None", txt)
        self.assertIn("n/a EUR/kWh [NOT_ACHIEVABLE]", txt)

    def test_zero_distance_fuel(self):
        p = model.build_canonical(scenario(), self.t, self.o, fuel={"currency": "EUR", "annual_km": "0", "fuel_l_per_100km": "6", "fuel_price_per_litre": "1.5"})
        self.assertEqual(p["fuel_comparator"]["annual_fuel_cost"], "0.00")

    def test_source_completeness_and_verified_block(self):
        c = self.p["source_completeness"]
        self.assertEqual(c["observation_count"], 2)
        self.assertFalse(c["verified_eligible"])
        self.assertIn("SYNTHETIC_INPUT", c["missing"])
        self.assertEqual(self.p["report_status"], "SYNTHETIC_ILLUSTRATIVE")
        with self.assertRaises(ObservationError) as cx:
            model.require_verified(self.p)
        self.assertEqual(cx.exception.code, "VERIFIED_REPORT_BLOCKED")
        blocked = model.build_canonical(scenario(verified_requested=True), self.t, self.o)
        self.assertEqual(blocked["report_status"], "BLOCKED_FOR_VERIFIED")

    def test_verified_eligible_when_all_observed(self):
        obs = [normalize_observation(raw(data_kind="OBSERVATION"), as_of=AS_OF),
               normalize_observation(raw(dataset_id="P", value="0.50", data_kind="OBSERVATION"), as_of=AS_OF)]
        v = dict(valid_from=date(2027, 1, 1), valid_to=date(2027, 12, 31), region="AT-9")
        t = [build_tariff("HOME-T", obs[0], [], product_scope="HOME", **v), build_tariff("PUBLIC-T", obs[1], [], product_scope="PUBLIC", **v)]
        p = model.build_canonical(scenario(pv_export_opportunity_price="0"), t, obs)
        model.require_verified(p)
        # an untraced PV export price or fuel comparator is a money input with no observation: never verified
        p2 = model.build_canonical(scenario(), t, obs)
        self.assertIn("UNTRACED_EXPORT_PRICE", p2["source_completeness"]["missing"])
        fuel = {"annual_km": 15000, "fuel_l_per_100km": "6", "fuel_price_per_litre": "1.6", "currency": "EUR"}
        p3 = model.build_canonical(scenario(pv_export_opportunity_price="0"), t, obs, fuel=fuel)
        self.assertIn("UNTRACED_FUEL_COMPARATOR", p3["source_completeness"]["missing"])
        self.assertNotEqual(p3["report_status"], "VERIFIED_ELIGIBLE")
        self.assertTrue(all(s["matches_headline_basis"] for s in p["charging_strategy_comparison"]))

    def test_license_expiring_inside_period_blocks_verified(self):
        obs = [normalize_observation(raw(data_kind="OBSERVATION", license_valid_until="2027-06-30"), as_of=AS_OF),
               normalize_observation(raw(dataset_id="P", value="0.50", data_kind="OBSERVATION"), as_of=AS_OF)]
        v = dict(valid_from=date(2027, 1, 1), valid_to=date(2027, 12, 31), region="AT-9")
        t = [build_tariff("HOME-T", obs[0], [], product_scope="HOME", **v), build_tariff("PUBLIC-T", obs[1], [], product_scope="PUBLIC", **v)]
        p = model.build_canonical(scenario(), t, obs)
        self.assertFalse(p["source_completeness"]["verified_eligible"])
        self.assertTrue(any(m.startswith("LICENSE_EXPIRES_BEFORE_PERIOD") for m in p["source_completeness"]["missing"]))
        with self.assertRaises(ObservationError):
            model.require_verified(p)

    def test_attribution_in_payload_and_exports(self):
        self.assertEqual(self.p["attribution"], ["Synthetic Fixture Data"])
        self.assertIn("Synthetic Fixture Data", report.render_text(self.p))
        self.assertIn("Synthetic Fixture Data", report.render_html(self.p))

    def test_renderer_does_not_recalculate(self):
        txt = report.render_text(self.p)
        self.assertIn("Annual total: 423.60 EUR", txt)
        self.assertIn("0.913333 EUR/kWh", txt)
        src = (ROOT / "engine" / "energy" / "report.py").read_text(encoding="utf-8")
        self.assertNotIn("from .model", src)
        self.assertNotIn("import model", src)
        self.assertNotIn("Decimal", src)
        import ast
        tree = ast.parse(src)
        is_str = lambda e: isinstance(e, ast.JoinedStr) or (isinstance(e, ast.Constant) and isinstance(e.value, str))
        self.assertFalse([n for n in ast.walk(tree) if isinstance(n, ast.AugAssign)], "renderer uses augmented assignment")
        for n in ast.walk(tree):
            if isinstance(n, ast.BinOp):
                # only string concatenation with a literal string operand; no numeric '+', no '%' formatting
                self.assertTrue(isinstance(n.op, ast.Add) and (is_str(n.left) or is_str(n.right)),
                                f"renderer arithmetic at line {n.lineno}")
        calls = {n.func.id for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
        self.assertFalse(calls & {"float", "int", "round", "sum", "min", "max", "abs"}, calls)
        # tampering is detected; the renderer never repairs numbers
        bad = copy.deepcopy(self.p)
        bad["annual_energy_expenditure"]["total"] = "1.00"
        with self.assertRaises(ValueError):
            report.render_text(bad)

    def test_pressroom_cent_export_is_exact_and_integrity_bound(self):
        from engine.energy import export
        b = export.energy_block(self.p)
        self.assertEqual(b["annual_total_cents"], 42360)
        self.assertEqual(sum(b["monthly_total_cents"]), b["annual_total_cents"])
        self.assertEqual(sum(b["annual_components_cents"].values()), b["annual_total_cents"])
        self.assertEqual(b["strategy_annual_cents"]["MOSTLY_HOME"], 42360)
        self.assertEqual(b["break_even_price_per_kwh"], "0.913333")
        bad = copy.deepcopy(self.p)
        bad["annual_energy_expenditure"]["total"] = "1.00"
        with self.assertRaises(ValueError):
            export.energy_block(bad)

    def test_reproducible(self):
        again = model.build_canonical(scenario(), self.t, self.o, strategies=self.STRATS, fuel=self.FUEL, report_id="R-1")
        self.assertEqual(again["integrity"]["sha256"], self.p["integrity"]["sha256"])
        self.assertEqual(model.canonical_hash(self.p), self.p["integrity"]["sha256"])

    def test_no_live_endpoints_or_keys_in_package(self):
        import ast
        allowed = {"__future__", "re", "json", "hashlib", "calendar", "dataclasses", "datetime", "decimal", "typing",
                   "zoneinfo", "html", "engine"}
        for f in (ROOT / "engine" / "energy").glob("*.py"):
            tree = ast.parse(f.read_text(encoding="utf-8"))
            for n in ast.walk(tree):
                mods = []
                if isinstance(n, ast.Import):
                    mods = [a.name.split(".")[0] for a in n.names]
                elif isinstance(n, ast.ImportFrom) and n.level == 0:
                    mods = [n.module.split(".")[0]]
                for m in mods:
                    self.assertIn(m, allowed, f"{f.name} imports {m}")
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
                    self.assertNotIn(n.func.id, {"__import__", "eval", "exec"}, f.name)
            low = f.read_text(encoding="utf-8").lower()
            for bad in ("apikey", "api_key", "http://", "https://"):
                self.assertNotIn(bad, low, f"{f.name} contains {bad}")

    def test_kwh_rows_reconcile(self):
        ex = model.monthly_expenditure(scenario(), self.t, self.o)["exact"]["months"]
        for r, e in zip(self.p["monthly_energy_expenditure"], ex):
            self.assertEqual(r["grid_kwh"], model.kq(e["kwh"]["grid"]))  # cost basis, rounded once
            self.assertLessEqual(abs(D(r["grid_kwh"]) + D(r["solar_kwh"]) - D(r["mains_kwh"])), D("0.001"))

    def test_kwh_rounded_once_from_exact(self):
        # 0.0004 kWh/month: rounding each month first would show 0.000 per season; summing exact gives 0.001
        s = scenario(monthly_vehicle_kwh=["0.0004"] * 12, pv_generation_kwh=["0"] * 12, distribution={"HOME": "1"},
                     sessions_per_month={})
        p = model.build_canonical(s, self.t, self.o)
        self.assertEqual(p["monthly_energy_expenditure"][0]["grid_kwh"], "0.000")
        self.assertEqual(p["seasonal_consumption"]["WINTER"]["grid_kwh"], "0.001")
        self.assertEqual(p["seasonal_consumption"]["WINTER"]["mains_kwh"], "0.001")
        self.assertEqual(p["charging_strategy_comparison"][0]["annual_grid_kwh"], "0.005")

    def test_fuel_currency_enforced(self):
        with self.assertRaises(ObservationError) as cx:
            model.build_canonical(scenario(), self.t, self.o, fuel=dict(self.FUEL, currency="CHF"))
        self.assertEqual(cx.exception.code, "CURRENCY_MISMATCH")
        with self.assertRaises(ObservationError) as cx:
            model.build_canonical(scenario(), self.t, self.o, fuel={k: v for k, v in self.FUEL.items() if k != "currency"})
        self.assertEqual(cx.exception.code, "CURRENCY_MISMATCH")  # absent currency never defaults to the scenario's

    def test_purpose_enforced_and_propagated(self):
        self.assertTrue(all("allowed_purpose" in s for s in self.p["source_completeness"]["sources"]))
        res = normalize_observation(raw(allowed_purpose="RESEARCH_ONLY", data_kind="OBSERVATION"), as_of=AS_OF)
        pub = normalize_observation(raw(dataset_id="P", value="0.50", data_kind="OBSERVATION"), as_of=AS_OF)
        v = dict(valid_from=date(2027, 1, 1), valid_to=date(2027, 12, 31), region="AT-9")
        t = [build_tariff("H", res, [], product_scope="HOME", **v), build_tariff("P", pub, [], product_scope="PUBLIC", **v)]
        with self.assertRaises(ObservationError) as cx:  # fail closed: no figures are produced at all
            model.build_canonical(scenario(), t, [res, pub])
        self.assertEqual(cx.exception.code, "PURPOSE_NOT_PERMITTED")
        with self.assertRaises(ObservationError) as cx:
            model.monthly_expenditure(scenario(), t, [res, pub])
        self.assertEqual(cx.exception.code, "PURPOSE_NOT_PERMITTED")
        with self.assertRaises(ObservationError):
            normalize_observation(raw(allowed_purpose="WHATEVER"), as_of=AS_OF)

    def test_same_utc_day_retrieval_accepted(self):
        o = normalize_observation(raw(retrieved_utc="2026-12-05T23:30:00Z"), as_of=AS_OF)
        self.assertEqual(o.retrieved_utc.day, 5)
        with self.assertRaises(ObservationError) as cx:
            normalize_observation(raw(retrieved_utc="2026-12-06T00:00:00Z"), as_of=AS_OF)
        self.assertEqual(cx.exception.code, "FUTURE_RETRIEVAL")
        with self.assertRaises(ObservationError) as cx:  # staleness counts calendar days
            normalize_observation(raw(retrieved_utc="2026-11-04T23:59:00Z"), as_of=AS_OF)
        self.assertEqual(cx.exception.code, "STALE_PRICE")
        normalize_observation(raw(retrieved_utc="2026-11-05T00:00:00Z"), as_of=AS_OF)

    def test_future_retrieval_rejected(self):
        with self.assertRaises(ObservationError) as cx:
            normalize_observation(raw(retrieved_utc="2027-06-01T00:00:00Z"), as_of=AS_OF)
        self.assertEqual(cx.exception.code, "FUTURE_RETRIEVAL")


if __name__ == "__main__":
    unittest.main()
