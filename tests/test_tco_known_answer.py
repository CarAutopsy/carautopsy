"""Numerical known-answer tests for the authoritative TCO engine and service.

unittest.TestCase (CI-compatible). Synthetic fixtures only. Every expected
total is pinned by hand from the country-pack constants below, never derived
from another engine call (PR #321 re-audit findings 1, 2, 3, 4, 5, 7, 8).
"""
import copy
import json
import sys
import threading
import unittest
import urllib.error
import urllib.request
from contextlib import contextmanager
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from tco_engine import calculate_tco, load_country_config, nova  # noqa: E402
from apps.api import engine_service as es  # noqa: E402

# Pack constants every expectation below is pinned against (hand-derived).
AT_TARIFF_EUR_KWH = 0.35        # country-packs/AT/defaults.yaml
AT_PETROL_EUR_L = 1.65
DE_TARIFF_EUR_KWH = 0.3618      # country-packs/DE/defaults.yaml
TYRE_INTERVAL_KM = 30000
TYRE_COST_EUR = 800.0
AT_INSPECTION_EUR = 94.00       # country-packs/AT/inspections.yaml
DE_INSPECTION_EUR = 166.90      # country-packs/DE/inspections.yaml


def _at_config():
    return load_country_config(ROOT, "AT")


def _de_config():
    return load_country_config(ROOT, "DE")


def _defaults(defaults, annual_km=15000, years=5, **extra):
    d = copy.deepcopy(defaults)
    d["annual_km_default"] = annual_km
    d["horizon_years_default"] = years
    d.update(extra)
    return d


def _bev_variant():
    return {
        "variant_id": "synthetic-bev-001",
        "identity": {"make": "Test", "model": "BEV", "variant_name": "Base", "powertrain": "bev", "vehicle_class": "M1"},
        "registration": {"record_level": "instance", "first_registration_date": "2026-01-15"},
        "energy": {"consumption_wh_km": {"wltp_combined": 150.0}},
        "emissions": {"co2_wltp_gpkm": 0},
        "dimensions": {"max_permissible_mass_kg": 2000, "own_weight_kg": 1800},
        "performance": {"power_w": 100000, "electric_motor_continuous_power_w": 100000, "combustion_engine_power_w": 80000},
        "extensions": {},
        "provenance": {"confidence": "low"},
        "offers": [{"country": "AT", "market": "AT", "currency": "EUR", "list_price_minor": 3500000, "purchase_price_excl_vat_eur": 30000}],
    }


def _ice_variant():
    return {
        "variant_id": "synthetic-ice-001",
        "identity": {"make": "Test", "model": "ICE", "variant_name": "Base", "powertrain": "ice_petrol", "vehicle_class": "M1"},
        "registration": {"record_level": "instance", "first_registration_date": "2026-01-15"},
        "extensions": {"fuel_consumption_l_100km": {"wltp_combined": 6.5}},
        "emissions": {"co2_wltp_gpkm": 120},
        "dimensions": {"max_permissible_mass_kg": 1800, "own_weight_kg": 1400},
        "performance": {"power_w": 100000, "combustion_engine_power_w": 100000},
        "energy": {},
        "provenance": {"confidence": "low"},
        "offers": [{"country": "AT", "market": "AT", "currency": "EUR", "list_price_minor": 3000000, "purchase_price_excl_vat_eur": 25000}],
    }


def _phev_variant():
    """PHEV with explicit electric-mode and charge-sustaining evidence."""
    return {
        "variant_id": "synthetic-phev-001",
        "identity": {"make": "Test", "model": "PHEV", "variant_name": "Base", "powertrain": "phev", "vehicle_class": "M1"},
        "registration": {"record_level": "instance", "first_registration_date": "2026-01-15"},
        "energy": {"consumption_wh_km": {"electric_mode": 180.0}},
        "emissions": {"co2_wltp_gpkm": 30, "co2_wltp_weighted_combined_gpkm": 30},
        "dimensions": {"max_permissible_mass_kg": 2000, "own_weight_kg": 1800},
        "performance": {"power_w": 100000, "electric_motor_continuous_power_w": 100000, "combustion_engine_power_w": 100000},
        "extensions": {"ignition_type": "spark", "fuel_consumption_l_100km": {"charge_sustaining": 5.0}},
        "provenance": {"confidence": "low"},
        "offers": [{"country": "AT", "market": "AT", "currency": "EUR", "list_price_minor": 3500000, "purchase_price_excl_vat_eur": 30000}],
    }


class TcoKnownAnswerTests(unittest.TestCase):
    """Engine-level known answers; every total is pinned by hand."""

    @classmethod
    def setUpClass(cls):
        cls.at = _at_config()
        cls.de = _de_config()

    def test_at_bev_cash_known_answer(self):
        taxes, defaults, inspections = self.at
        result = calculate_tco(_bev_variant(), taxes, _defaults(defaults), inspections,
                               allow_draft=True, country="AT")
        # NoVA-exempt BEV; motor tax 35.25 EUR/month (55 kW + 900 kg taxable);
        # energy 0.150 kWh/km * 15000 km * 0.35 EUR/kWh * 5 a; one § 57a inspection.
        self.assertEqual(result["nova_eur"], 0.0)
        self.assertAlmostEqual(result["motor_tax_horizon_eur"], 35.25 * 60, places=2)
        self.assertAlmostEqual(result["energy_5y_eur"], 0.150 * 15000 * AT_TARIFF_EUR_KWH * 5, places=2)
        self.assertAlmostEqual(result["maintenance_5y_eur"], 150 * 5, places=2)
        self.assertAlmostEqual(result["insurance_5y_eur"], 900 * 5, places=2)
        self.assertAlmostEqual(result["tyres_5y_eur"], 75000 / TYRE_INTERVAL_KM * TYRE_COST_EUR, places=2)
        self.assertAlmostEqual(result["inspection_5y_eur"], AT_INSPECTION_EUR, places=2)
        self.assertEqual(result["inspection_count"], 1)
        self.assertAlmostEqual(result["total_5y_eur"], 13396.50, places=2)
        self.assertEqual(result["monthly_eur"], round(result["total_5y_eur"] / 60, 2))

    def test_at_ice_nova_applied_exactly_once_on_tax_inclusive_gross_offer(self):
        taxes, defaults, inspections = self.at
        v = _ice_variant()
        # The offer is tax-inclusive gross (list 30,000) with a 25,000 net base.
        result = calculate_tco(v, taxes, _defaults(defaults), inspections, allow_draft=True, country="AT")
        # 2026 schedule: rate = half-up((120 - 91) / 5) = 6 %, no malus, minus 350.
        self.assertAlmostEqual(result["nova_eur"], 25000 * 0.06 - 350, places=2)
        self.assertAlmostEqual(result["nova_eur"], 1150.00, places=2)
        # NoVA must come from the VAT-exclusive base, never the gross list price.
        self.assertNotEqual(round(result["nova_eur"], 2), round(30000 * 0.06 - 350, 2))
        # The engine total contains NoVA exactly once and never the list price.
        components = (result["nova_eur"] + result["motor_tax_horizon_eur"] + result["energy_5y_eur"]
                      + result["maintenance_5y_eur"] + result["insurance_5y_eur"]
                      + result["tyres_5y_eur"] + result["inspection_5y_eur"])
        self.assertAlmostEqual(result["total_5y_eur"], components, places=2)
        self.assertAlmostEqual(result["total_5y_eur"], 21802.55, places=2)

    def test_nova_uses_net_base_regardless_of_gross_list_price(self):
        taxes, _, _ = self.at
        for list_minor in (3000000, 4000000, None):
            v = _ice_variant()
            v["offers"][0]["list_price_minor"] = list_minor
            self.assertAlmostEqual(nova(v, taxes), 1150.00, places=2, msg=f"list={list_minor}")

    def test_at_bev_nova_exempt_is_zero(self):
        taxes, _, _ = self.at
        self.assertAlmostEqual(nova(_bev_variant(), taxes), 0.0, places=2)

    def test_phev_fails_closed_without_share(self):
        taxes, defaults, inspections = self.at
        with self.assertRaises(ValueError) as ctx:
            calculate_tco(_phev_variant(), taxes, _defaults(defaults), inspections,
                          allow_draft=True, country="AT")
        self.assertIn("phev_electric_share", str(ctx.exception))

    def test_phev_generic_wltp_combined_is_not_mode_evidence(self):
        taxes, defaults, inspections = self.at
        v = _phev_variant()
        # A generic WLTP combined (or blended real-world) figure mixes
        # charge-depleting and charge-sustaining operation: it is neither
        # charge-sustaining fuel consumption nor electric-mode consumption.
        v["energy"] = {"consumption_wh_km": {"wltp_combined": 180.0, "real_world": 190.0}}
        v["extensions"]["fuel_consumption_l_100km"] = {"wltp_combined": 5.0, "real_world": 5.2}
        with self.assertRaises(ValueError) as ctx:
            calculate_tco(v, taxes, _defaults(defaults, phev_electric_share=0.6), inspections,
                          allow_draft=True, country="AT")
        self.assertIn("unsupported PHEV", str(ctx.exception))
        self.assertIn("charge-sustaining", str(ctx.exception))
        self.assertIn("electric-mode", str(ctx.exception))

    def test_phev_fails_closed_when_one_mode_value_is_missing(self):
        taxes, defaults, inspections = self.at
        electric_only = _phev_variant()
        electric_only["extensions"]["fuel_consumption_l_100km"] = {"wltp_combined": 5.0}
        with self.assertRaises(ValueError) as ctx:
            calculate_tco(electric_only, taxes, _defaults(defaults, phev_electric_share=0.6),
                          inspections, allow_draft=True, country="AT")
        self.assertIn("charge_sustaining", str(ctx.exception))

        fuel_only = _phev_variant()
        fuel_only["energy"] = {"consumption_wh_km": {"wltp_combined": 180.0}}
        with self.assertRaises(ValueError) as ctx:
            calculate_tco(fuel_only, taxes, _defaults(defaults, phev_electric_share=0.6),
                          inspections, allow_draft=True, country="AT")
        self.assertIn("electric_mode", str(ctx.exception))

    def test_phev_fails_closed_on_invalid_mode_values(self):
        taxes, defaults, inspections = self.at
        mutations = (
            lambda v: v["energy"]["consumption_wh_km"].update({"electric_mode": 0.0}),
            lambda v: v["extensions"]["fuel_consumption_l_100km"].update({"charge_sustaining": -1.0}),
            lambda v: v["energy"]["consumption_wh_km"].update({"electric_mode": float("nan")}),
            lambda v: v["extensions"]["fuel_consumption_l_100km"].update({"charge_sustaining": float("inf")}),
            lambda v: v["energy"]["consumption_wh_km"].update({"electric_mode": "180"}),
        )
        for mutation in mutations:
            v = _phev_variant()
            mutation(v)
            with self.subTest(energy=v["energy"], fuel=v["extensions"]["fuel_consumption_l_100km"]):
                with self.assertRaises(ValueError) as ctx:
                    calculate_tco(v, taxes, _defaults(defaults, phev_electric_share=0.6),
                                  inspections, allow_draft=True, country="AT")
                self.assertIn("unsupported PHEV", str(ctx.exception))

    def test_phev_share_bounds_fail_closed(self):
        taxes, defaults, inspections = self.at
        for share in (0.0, 1.0, 1.5, -0.1):
            with self.subTest(share=share):
                with self.assertRaises(ValueError):
                    calculate_tco(_phev_variant(), taxes, _defaults(defaults, phev_electric_share=share),
                                  inspections, allow_draft=True, country="AT")

    def test_phev_share_non_numeric_fails_closed(self):
        """The engine itself refuses numeric strings, bools and non-finite shares."""
        taxes, defaults, inspections = self.at
        for share in ("0.6", True, [0.6], float("nan"), float("inf")):
            with self.subTest(share=share):
                with self.assertRaises(ValueError) as ctx:
                    calculate_tco(_phev_variant(), taxes, _defaults(defaults, phev_electric_share=share),
                                  inspections, allow_draft=True, country="AT")
                self.assertIn("phev_electric_share must be numeric", str(ctx.exception))

    def test_phev_dual_energy_known_answer(self):
        taxes, defaults, inspections = self.at
        result = calculate_tco(_phev_variant(), taxes, _defaults(defaults, phev_electric_share=0.6),
                               inspections, allow_draft=True, country="AT")
        # Electric 60 %: 0.180 kWh/km * 9000 km * 0.35 EUR/kWh * 5 = 2835.00;
        # charge-sustaining 40 %: 5.0 l/100km * 6000 km * 1.65 EUR/l * 5 = 2475.00.
        expected_energy = (0.180 * 15000 * 0.6 * AT_TARIFF_EUR_KWH * 5
                           + 5.0 / 100 * 15000 * 0.4 * AT_PETROL_EUR_L * 5)
        self.assertAlmostEqual(result["energy_5y_eur"], expected_energy, places=2)
        self.assertAlmostEqual(result["energy_5y_eur"], 5310.00, places=2)
        # PHEV motor tax 2026: (100 kW - 59 + max(5, 30 - 24) g/km) * 0.72 = 33.84.
        self.assertAlmostEqual(result["motor_tax_horizon_eur"], 33.84 * 60, places=2)
        self.assertAlmostEqual(result["nova_eur"], 0.0, places=2)
        self.assertAlmostEqual(result["total_5y_eur"], 17184.40, places=2)

    def test_phev_energy_provenance_covers_both_fuels(self):
        taxes, defaults, inspections = self.at
        d = _defaults(defaults, phev_electric_share=0.6)
        # Promote only the electricity tariff to MARKET_ESTIMATE; petrol stays
        # unsourced. A PHEV burns both energies, so its energy line must stay
        # at the weakest class while a BEV on the same pack shows the promoted
        # class.
        d["provenance"]["electricity.default_tariff_eur_kwh"] = {
            "class": "MARKET_ESTIMATE", "source_id": "at-bmf-nova", "observed": "2026-01-01",
        }
        # The pack must declare the source the promoted class cites.
        d["sources"] = [{
            "id": "at-bmf-nova",
            "name": "BMF - NoVA tax rate",
            "url": "https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/normverbrauchsabgabe-uebersicht/nova-steuersatz/rechtslage_ab_1_juli_2025.html",
            "retrieved": "2026-01-01",
            "licence": "Public / Statutory",
        }]
        bev = calculate_tco(_bev_variant(), taxes, d, inspections, allow_draft=True, country="AT")
        phev = calculate_tco(_phev_variant(), taxes, d, inspections, allow_draft=True, country="AT")
        self.assertEqual(bev["cost_provenance"]["energy"], "MARKET_ESTIMATE")
        self.assertEqual(phev["cost_provenance"]["energy"], "UNSOURCED_DEFAULT")

    def test_de_bev_cash_known_answer(self):
        taxes, defaults, inspections = self.de
        v = _bev_variant()
        v["variant_id"] = "synthetic-de-bev-001"
        v["registration"] = {"record_level": "instance", "first_registration_date": "2025-06-01"}  # inside § 3d
        v["offers"] = [{"country": "DE", "market": "DE", "currency": "EUR",
                        "list_price_minor": 4000000, "purchase_price_excl_vat_eur": 34000}]
        result = calculate_tco(v, taxes, _defaults(defaults), inspections, allow_draft=True, country="DE")
        # Whole horizon inside the § 3d exemption; energy on the DE tariff.
        self.assertAlmostEqual(result["motor_tax_horizon_eur"], 0.0, places=2)
        self.assertAlmostEqual(result["energy_5y_eur"], 0.150 * 15000 * DE_TARIFF_EUR_KWH * 5, places=2)
        self.assertAlmostEqual(result["energy_5y_eur"], 4070.25, places=2)
        self.assertAlmostEqual(result["inspection_5y_eur"], DE_INSPECTION_EUR, places=2)
        self.assertEqual(result["inspection_count"], 1)
        self.assertAlmostEqual(result["total_5y_eur"], 11487.15, places=2)

    def test_missing_consumption_fails_closed(self):
        taxes, defaults, inspections = self.at
        v = _bev_variant()
        v["energy"] = {"consumption_wh_km": {"wltp_combined": 0}}
        with self.assertRaises(ValueError):
            calculate_tco(v, taxes, _defaults(defaults), inspections, allow_draft=True, country="AT")

    def test_invalid_annual_km_fails_closed(self):
        taxes, defaults, inspections = self.at
        with self.assertRaises(ValueError):
            calculate_tco(_bev_variant(), taxes, _defaults(defaults, annual_km=0), inspections,
                          allow_draft=True, country="AT")

    def test_custom_tariff(self):
        taxes, defaults, inspections = self.at
        d1 = _defaults(defaults, annual_km=10000, years=3)
        d1.setdefault("electricity", {})["default_tariff_eur_kwh"] = 0.25
        d2 = copy.deepcopy(d1)
        d2["electricity"]["default_tariff_eur_kwh"] = 0.50
        r1 = calculate_tco(_bev_variant(), taxes, d1, inspections, allow_draft=True, country="AT")
        r2 = calculate_tco(_bev_variant(), taxes, d2, inspections, allow_draft=True, country="AT")
        self.assertAlmostEqual(r2["energy_5y_eur"], 2 * r1["energy_5y_eur"], places=2)

    def test_missing_variant_returns_none(self):
        taxes, defaults, inspections = self.at
        v = _bev_variant()
        v["identity"]["powertrain"] = None
        result = calculate_tco(v, taxes, _defaults(defaults), inspections, allow_draft=True, country="AT")
        self.assertIsNone(result)

    def test_custom_registration_date(self):
        taxes, defaults, inspections = self.at
        r1 = calculate_tco(_bev_variant(), taxes, _defaults(defaults), inspections,
                           allow_draft=True, country="AT", ownership_start="2026-06-01")
        r2 = calculate_tco(_bev_variant(), taxes, _defaults(defaults), inspections,
                           allow_draft=True, country="AT", ownership_start="2026-09-01")
        self.assertIsNotNone(r1["first_registration_date"])
        self.assertIsNotNone(r2["first_registration_date"])


# Service-level fixtures: synthetic catalogue records with explicit
# field_provenance, registered into the running service for the duration of
# each test and always removed again.
_BASE_PROVENANCE_PATHS = (
    "variant_id",
    "identity.make", "identity.model", "identity.variant_name",
    "identity.powertrain", "identity.vehicle_class",
    "registration.first_registration_date",
    "dimensions.max_permissible_mass_kg", "dimensions.own_weight_kg",
    "performance.electric_motor_continuous_power_w", "performance.combustion_engine_power_w",
    "emissions.co2_wltp_gpkm",
    "energy.consumption_wh_km.real_world", "energy.consumption_wh_km.wltp_combined",
    "offers.0.purchase_price_excl_vat_eur", "offers.0.list_price_minor",
    "offers.0.country", "offers.0.currency",
    "provenance.confidence",
)


def _service_record(variant_id, country="AT", first="2026-01-15", list_price_minor=3500000,
                    net=30000.0, powertrain="bev", offers=None, extra_paths=(), **overrides):
    record = {
        "variant_id": variant_id,
        "identity": {"make": "Test", "model": "ServiceCar", "variant_name": "Base",
                     "powertrain": powertrain, "vehicle_class": "M1"},
        "registration": {"record_level": "instance", "first_registration_date": first},
        "performance": {"power_w": 100000, "electric_motor_continuous_power_w": 100000,
                        "combustion_engine_power_w": 100000},
        "dimensions": {"own_weight_kg": 1800, "max_permissible_mass_kg": 2000},
        "emissions": {"co2_wltp_gpkm": 0},
        "energy": {"consumption_wh_km": {"real_world": 150.0, "wltp_combined": 149.0}},
        "extensions": {},
        "provenance": {"confidence": "low"},
        "offers": offers if offers is not None else [
            {"country": country, "market": country, "currency": "EUR",
             "list_price_minor": list_price_minor, "purchase_price_excl_vat_eur": net},
        ],
        "field_provenance": {path: {"status": "verified"} for path in _BASE_PROVENANCE_PATHS + extra_paths},
    }
    record.update(copy.deepcopy(overrides))
    return record


def _at_service_bev(variant_id="service-at-bev-001", **kwargs):
    return _service_record(variant_id, **kwargs)


def _ice_service_record(variant_id="service-at-ice-001"):
    return _service_record(
        variant_id, list_price_minor=3000000, net=25000.0, powertrain="ice_petrol",
        extra_paths=("extensions.fuel_consumption_l_100km.real_world",),
        extensions={"fuel_consumption_l_100km": {"real_world": 6.5}},
        emissions={"co2_wltp_gpkm": 120},
    )


def _phev_service_paths():
    return (
        "emissions.co2_wltp_weighted_combined_gpkm",
        "energy.consumption_wh_km.electric_mode",
        "extensions.fuel_consumption_l_100km.real_world",
        "extensions.fuel_consumption_l_100km.charge_sustaining",
    )


def _phev_service_record(variant_id="service-at-phev-001", with_evidence_provenance=True):
    # The weighted-combined CO2 value is a tax input (kept annotated in both
    # variants); the electric-mode and charge-sustaining consumption values are
    # the dual-energy evidence whose provenance decides PHEV support.
    tax_path = ("emissions.co2_wltp_weighted_combined_gpkm",)
    fuel_path = ("extensions.fuel_consumption_l_100km.real_world",)
    paths = _phev_service_paths() if with_evidence_provenance else tax_path + fuel_path
    return _service_record(
        variant_id, powertrain="phev",
        extra_paths=paths,
        emissions={"co2_wltp_gpkm": 30, "co2_wltp_weighted_combined_gpkm": 30},
        energy={"consumption_wh_km": {"electric_mode": 180.0}},
        extensions={"ignition_type": "spark",
                    "fuel_consumption_l_100km": {"real_world": 5.2, "charge_sustaining": 5.0}},
    )


def _de_service_record(variant_id="service-de-bev-001"):
    """DE record whose FIRST offer is the AT market; the DE offer follows.

    The DE offer carries only a ``market`` tag to prove country-or-market
    matching end to end, and its provenance annotations live at its own index.
    """
    return _service_record(
        variant_id, country="DE", first="2025-06-01",
        offers=[
            {"country": "AT", "market": "AT", "currency": "EUR",
             "list_price_minor": 5000000, "purchase_price_excl_vat_eur": 42000.0},
            {"market": "DE", "currency": "EUR",
             "list_price_minor": 4000000, "purchase_price_excl_vat_eur": 34000.0},
        ],
        extra_paths=(
            "offers.1.purchase_price_excl_vat_eur",
            "offers.1.list_price_minor",
            "offers.1.country",
            "offers.1.currency",
        ),
    )


@contextmanager
def _registered(*records):
    added = list(records)
    for record in added:  # catalogue entries are model-level
        (record.get("registration") or {}).pop("record_level", None)
    es.VARIANTS.extend(added)
    try:
        yield added
    finally:
        for record in added:
            es.VARIANTS.remove(record)


class _HttpService:
    """The real stdlib HTTP service on an ephemeral port."""

    def __init__(self):
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), es.Handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    @property
    def url(self):
        host, port = self._server.server_address[:2]
        return f"http://{host}:{port}"

    def post(self, path, payload):
        if "variant_id" in payload:
            payload = {"scenario_registration_date": "2026-01-15", **payload}
        request = urllib.request.Request(
            self.url + path,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8")
            try:
                parsed = json.loads(body)
            except ValueError:
                parsed = {"error": body}
            return exc.code, parsed

    def stop(self):
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=10)


class TcoServiceKnownAnswerTests(unittest.TestCase):
    """Service-level known answers over the real HTTP endpoints."""

    # Independently pinned totals (AT pack, service BEV: list 35,000 gross,
    # net 30,000, 15,000 km/a, 5 years, real-world 150 Wh/km).
    AT_BEV_TOTAL_CENTS = 1339650          # 2115.00 tax + 3937.50 energy + 750 + 4500 + 2000 + 94.00
    AT_BEV_CASH_ECONOMIC_CENTS = 3039650  # depreciation (35000 - 18000) + operating
    DE_BEV_TOTAL_CENTS = 1148715          # 4070.25 energy + 750 + 4500 + 2000 + 166.90
    DE_BEV_CASH_ECONOMIC_CENTS = 3148715  # depreciation (40000 - 20000) + operating
    PHEV_TOTAL_CENTS = 1718440            # 2030.40 tax + 5310.00 energy + 2250 + 5500 + 2000 + 94.00
    PHEV_CASH_ECONOMIC_CENTS = 3218440    # depreciation (35000 - 20000) + operating
    ICE_TOTAL_CENTS = 2180255             # 1150.00 NoVA + 2764.80 tax + 8043.75 + 2250 + 5500 + 2000 + 94.00

    @classmethod
    def setUpClass(cls):
        cls.service = _HttpService()

    @classmethod
    def tearDownClass(cls):
        cls.service.stop()

    def _scenario(self, variant_id, country="AT", **params):
        payload = {"variant_id": variant_id, "country": country,
                   "annual_km": 15000, "years": 5}
        payload.update(params)
        status, body = self.service.post("/scenario", payload)
        self.assertEqual(status, 200, body)
        return body

    def _finance(self, payload):
        status, body = self.service.post("/finance", payload)
        self.assertEqual(status, 200, body)
        return body["finance"]

    def _report(self, payload):
        status, body = self.service.post("/report", payload)
        self.assertEqual(status, 200, body)
        return body

    def test_at_bev_cash_service_known_answer(self):
        with _registered(_at_service_bev()):
            scenario = self._scenario("service-at-bev-001")
            self.assertAlmostEqual(scenario["tco"]["total_5y_eur"], 13396.50, places=2)
            self.assertAlmostEqual(scenario["tco"]["list_price_eur"], 35000.00, places=2)
            self.assertAlmostEqual(scenario["tco"]["nova_eur"], 0.0, places=2)

            # Direct cash finance at the gross list price.
            finance = self._finance({
                "type": "cash", "variant_id": "service-at-bev-001", "country": "AT",
                "annual_km": 15000, "years": 5, "horizon_months": 60,
                "resale_cents": 1800000,
            })
            self.assertEqual(finance["components"]["depreciation"], 1700000)
            self.assertEqual(finance["components"]["operating"], self.AT_BEV_TOTAL_CENTS)
            self.assertEqual(finance["totals"]["economic_cost_cents"], self.AT_BEV_CASH_ECONOMIC_CENTS)
            self.assertEqual(finance["totals"]["cash_flow_cents"], self.AT_BEV_CASH_ECONOMIC_CENTS)

            # The report with the same cash scenario reproduces the finance totals.
            report = self._report({
                "variant_id": "service-at-bev-001", "country": "AT",
                "annual_km": 15000, "years": 5,
                "finance": {"type": "cash", "resale_cents": 1800000, "horizon_months": 60},
            })
            report_vehicle = report["report"]["vehicles"][0]
            self.assertEqual(report_vehicle["totals"]["economic_cost_cents"], self.AT_BEV_CASH_ECONOMIC_CENTS)
            self.assertEqual(report_vehicle["totals"]["cash_flow_cents"], self.AT_BEV_CASH_ECONOMIC_CENTS)
            self.assertEqual(report_vehicle["totals"], finance["totals"])

    def test_report_without_finance_never_labels_operating_subtotal_as_economic_cost(self):
        with _registered(_at_service_bev()):
            scenario = self._scenario("service-at-bev-001")
            report = self._report({
                "variant_id": "service-at-bev-001", "country": "AT",
                "annual_km": 15000, "years": 5,
            })
            vehicle = report["report"]["vehicles"][0]
            # The operating+tax subtotal stays in engine_total_cents and equals
            # the /scenario total; totals stay null because nothing models the
            # acquisition, financing or resale.
            self.assertEqual(vehicle["engine_total_cents"], self.AT_BEV_TOTAL_CENTS)
            self.assertEqual(vehicle["engine_total_cents"],
                             int(round(float(scenario["tco"]["total_5y_eur"]) * 100)))
            self.assertIsNone(vehicle["totals"]["economic_cost_cents"])
            self.assertIsNone(vehicle["totals"]["cash_flow_cents"])
            self.assertNotIn(1306995, vehicle["totals"].values())
            # The per-distance figure is derived from the engine total.
            self.assertEqual(vehicle["cost_per_100km_cents"], 1786)

    def test_report_scenario_finance_payload_equivalence_cash_and_loan(self):
        with _registered(_at_service_bev()):
            cash_direct = self._finance({
                "type": "cash", "variant_id": "service-at-bev-001", "country": "AT",
                "annual_km": 15000, "years": 5, "horizon_months": 60, "resale_cents": 1800000,
            })
            cash_report = self._report({
                "variant_id": "service-at-bev-001", "country": "AT",
                "annual_km": 15000, "years": 5,
                "finance": {"type": "cash", "resale_cents": 1800000, "horizon_months": 60},
            })
            self.assertEqual(cash_report["report"]["vehicles"][0]["totals"], cash_direct["totals"])
            self.assertEqual(cash_direct["totals"]["economic_cost_cents"], self.AT_BEV_CASH_ECONOMIC_CENTS)

            loan_direct = self._finance({
                "type": "loan", "variant_id": "service-at-bev-001", "country": "AT",
                "annual_km": 15000, "years": 5, "horizon_months": 60,
                "down_payment_cents": 1000000, "nominal_rate_bp": 0, "term_months": 60,
                "resale_cents": 1800000,
            })
            loan_report = self._report({
                "variant_id": "service-at-bev-001", "country": "AT",
                "annual_km": 15000, "years": 5,
                "finance": {"type": "loan", "down_payment_cents": 1000000,
                            "nominal_rate_bp": 0, "term_months": 60,
                            "resale_cents": 1800000, "horizon_months": 60},
            })
            self.assertEqual(loan_report["report"]["vehicles"][0]["totals"], loan_direct["totals"])
            self.assertEqual(loan_direct["totals"]["economic_cost_cents"], self.AT_BEV_CASH_ECONOMIC_CENTS)

    def test_de_offer_selection_and_exact_total(self):
        with _registered(_de_service_record()):
            # The AT offer comes first in the record; the DE calculation must
            # price the DE market offer (market tag only) and no other.
            scenario = self._scenario("service-de-bev-001", country="DE")
            self.assertAlmostEqual(scenario["tco"]["list_price_eur"], 40000.00, places=2)
            self.assertAlmostEqual(scenario["tco"]["total_5y_eur"], 11487.15, places=2)

            finance = self._finance({
                "type": "cash", "variant_id": "service-de-bev-001", "country": "DE",
                "annual_km": 15000, "years": 5, "horizon_months": 60, "resale_cents": 2000000,
            })
            self.assertEqual(finance["components"]["depreciation"], 2000000)
            self.assertEqual(finance["components"]["operating"], self.DE_BEV_TOTAL_CENTS)
            self.assertEqual(finance["totals"]["economic_cost_cents"], self.DE_BEV_CASH_ECONOMIC_CENTS)

            report = self._report({
                "variant_id": "service-de-bev-001", "country": "DE",
                "annual_km": 15000, "years": 5,
                "finance": {"type": "cash", "resale_cents": 2000000, "horizon_months": 60},
            })
            self.assertEqual(report["report"]["vehicles"][0]["totals"]["economic_cost_cents"],
                             self.DE_BEV_CASH_ECONOMIC_CENTS)

    def test_cash_vs_loan_vs_zero_interest_loan(self):
        with _registered(_at_service_bev()):
            base = {"variant_id": "service-at-bev-001", "country": "AT",
                    "annual_km": 15000, "years": 5, "horizon_months": 60,
                    "resale_cents": 1800000}
            cash = self._finance(dict(base, type="cash"))
            self.assertEqual(cash["totals"]["economic_cost_cents"], self.AT_BEV_CASH_ECONOMIC_CENTS)

            zero_interest = self._finance(dict(base, type="loan", down_payment_cents=1000000,
                                               nominal_rate_bp=0, term_months=60))
            # A 0 % loan costs the same economically: no interest, principal
            # repayments are the acquisition already counted in depreciation.
            self.assertEqual(zero_interest["totals"]["economic_cost_cents"], self.AT_BEV_CASH_ECONOMIC_CENTS)
            self.assertEqual(zero_interest["components"].get("interest", 0), 0)
            self.assertEqual(zero_interest["totals"]["cash_flow_cents"], self.AT_BEV_CASH_ECONOMIC_CENTS)
            self.assertEqual(zero_interest["acquisition"], "loan")
            self.assertEqual(cash["acquisition"], "cash")

            # Interest-bearing loan: 100,000 principal over 2 months at 12 %
            # nominal (1 %/month), payment 50751, interest 1000 + 502 = 1502.
            interest_loan = self._finance(dict(base, type="loan", down_payment_cents=3400000,
                                               nominal_rate_bp=1200, term_months=2))
            self.assertEqual(interest_loan["components"]["interest"], 1502)
            self.assertEqual(interest_loan["totals"]["economic_cost_cents"],
                             self.AT_BEV_CASH_ECONOMIC_CENTS + 1502)
            self.assertEqual(
                interest_loan["components"]["interest"],
                sum(row["interest_cents"] for row in interest_loan["schedule"]),
            )

    def test_nova_applied_exactly_once_across_acquisition_bases(self):
        with _registered(_ice_service_record()):
            scenario = self._scenario("service-at-ice-001")
            self.assertAlmostEqual(scenario["tco"]["nova_eur"], 1150.00, places=2)
            self.assertAlmostEqual(scenario["tco"]["total_5y_eur"], 21802.55, places=2)

            gross = self._finance({
                "type": "cash", "variant_id": "service-at-ice-001", "country": "AT",
                "annual_km": 15000, "years": 5, "horizon_months": 60, "resale_cents": 1200000,
                "acquisition_basis": "gross",
            })
            net = self._finance({
                "type": "cash", "variant_id": "service-at-ice-001", "country": "AT",
                "annual_km": 15000, "years": 5, "horizon_months": 60, "resale_cents": 1200000,
                "acquisition_basis": "net",
            })
            # The operating total carries NoVA exactly once for both bases.
            self.assertEqual(gross["components"]["operating"], self.ICE_TOTAL_CENTS)
            self.assertEqual(net["components"]["operating"], self.ICE_TOTAL_CENTS)
            # Basis only changes the acquisition price (gross list vs net base).
            self.assertEqual(gross["components"]["depreciation"], 3000000 - 1200000)
            self.assertEqual(net["components"]["depreciation"], 2500000 - 1200000)
            self.assertEqual(gross["totals"]["economic_cost_cents"], (3000000 - 1200000) + self.ICE_TOTAL_CENTS)
            self.assertEqual(net["totals"]["economic_cost_cents"], (2500000 - 1200000) + self.ICE_TOTAL_CENTS)

    def _no_net_offer_record(self, variant_id="service-no-net-001"):
        record = _at_service_bev(variant_id)
        record["offers"] = [{"country": "AT", "market": "AT", "currency": "EUR",
                             "list_price_minor": 3500000}]
        # Drop the net-price provenance entry: the field is absent.
        record["field_provenance"].pop("offers.0.purchase_price_excl_vat_eur", None)
        return record

    def test_missing_net_price_rejected(self):
        """Service-level fail-closed rejection: HTTP 422 with an error payload."""
        with _registered(self._no_net_offer_record()):
            status, body = self.service.post("/finance", {
                "type": "cash", "variant_id": "service-no-net-001", "country": "AT",
                "annual_km": 15000, "years": 5, "horizon_months": 60,
                "resale_cents": 1800000, "acquisition_basis": "net",
            })
            self.assertEqual(status, 422)
            self.assertIn("error", body)
            self.assertIn("net acquisition price", body["error"])
            # Every net-basis alias fails closed the same way.
            for basis in ("net_vat_eligible", "business_vat_eligible"):
                status, body = self.service.post("/finance", {
                    "type": "cash", "variant_id": "service-no-net-001", "country": "AT",
                    "annual_km": 15000, "years": 5, "horizon_months": 60,
                    "resale_cents": 1800000, "acquisition_basis": basis,
                })
                self.assertEqual(status, 422, body)
                self.assertIn("net acquisition price", body["error"])

    def test_gross_basis_does_not_require_net_price(self):
        with _registered(self._no_net_offer_record()):
            status, body = self.service.post("/finance", {
                "type": "cash", "variant_id": "service-no-net-001", "country": "AT",
                "annual_km": 15000, "years": 5, "horizon_months": 60,
                "resale_cents": 1800000,
            })
            self.assertEqual(status, 200, body)
            finance = body["finance"]
            # Default basis is gross: the VAT-inclusive list price drives the
            # acquisition and no net price is demanded.
            self.assertEqual(finance["components"]["depreciation"], 1700000)
            self.assertEqual(finance["totals"]["economic_cost_cents"], self.AT_BEV_CASH_ECONOMIC_CENTS)

    def test_acquisition_price_validation_rejects_bad_values(self):
        """Zero, negative, non-finite and malformed prices never reach money math."""
        with _registered(_at_service_bev()):
            base = {"type": "cash", "variant_id": "service-at-bev-001", "country": "AT",
                    "annual_km": 15000, "years": 5, "horizon_months": 60,
                    "resale_cents": 1800000}
            # Over HTTP every malformed price fails closed with 422 and an
            # error payload, whichever gate catches it first.
            for bad_net in (0, 0.0, -5, -0.01, float("inf"), "abc", True, [30000]):
                record = es._variant_by_id("service-at-bev-001")
                record["offers"][0]["purchase_price_excl_vat_eur"] = bad_net
                try:
                    status, body = self.service.post("/finance", dict(base, acquisition_basis="net"))
                    self.assertEqual(status, 422, (bad_net, body))
                    self.assertTrue(body.get("error"), bad_net)
                finally:
                    record["offers"][0]["purchase_price_excl_vat_eur"] = 30000.0
            for bad_gross in (0, -1, 3500000.5, float("inf"), "abc", True, [3500000]):
                record = es._variant_by_id("service-at-bev-001")
                record["offers"][0]["list_price_minor"] = bad_gross
                try:
                    status, body = self.service.post("/finance", dict(base, acquisition_basis="gross"))
                    self.assertEqual(status, 422, (bad_gross, body))
                    self.assertTrue(body.get("error"), bad_gross)
                finally:
                    record["offers"][0]["list_price_minor"] = 3500000

    def test_http_sub_cent_net_price_rejected_with_basis_specific_message(self):
        """A sub-cent net price passes the adapter gate, so the finance layer
        must refuse it over HTTP with basis-specific wording (PR #321
        approval observations 2 and 3)."""
        with _registered(_at_service_bev()):
            record = es._variant_by_id("service-at-bev-001")
            base = {"type": "cash", "variant_id": "service-at-bev-001", "country": "AT",
                    "annual_km": 15000, "years": 5, "horizon_months": 60,
                    "resale_cents": 1800000, "acquisition_basis": "net"}
            record["offers"][0]["purchase_price_excl_vat_eur"] = 30000.005
            try:
                status, body = self.service.post("/finance", base)
                self.assertEqual(status, 422, body)
                self.assertIn("net acquisition price", body["error"])
                self.assertIn("whole number of cents", body["error"])
            finally:
                record["offers"][0]["purchase_price_excl_vat_eur"] = 30000.0
            # A well-formed two-decimal net price is accepted to the exact cent.
            record["offers"][0]["purchase_price_excl_vat_eur"] = 29999.99
            try:
                status, body = self.service.post("/finance", base)
                self.assertEqual(status, 200, body)
                self.assertEqual(body["finance"]["components"]["depreciation"], 1199999)
            finally:
                record["offers"][0]["purchase_price_excl_vat_eur"] = 30000.0

    def test_finance_layer_rejects_bad_prices_with_basis_specific_messages(self):
        """The finance layer itself validates the basis price it selects."""
        record = _at_service_bev()
        original_adapted = es._adapted
        stub = {
            "accepted": True,
            "tco_input": _bev_variant(),
            "missing_mandatory_inputs": [],
            "mapped_fields": [],
            "approximate_fields": [],
            "provenance": [],
        }
        es._adapted = lambda rec, country=None: stub  # noqa: SLF001 - deliberate test double
        try:
            with _registered(record):
                base = {"type": "cash", "variant_id": record["variant_id"], "country": "AT",
                        "annual_km": 15000, "years": 5, "horizon_months": 60,
                        "resale_cents": 1800000, "scenario_registration_date": "2026-01-15"}
                for bad_net in (0, 0.0, -5, -0.01, 30000.005, "30000.005",
                                float("nan"), float("inf"), "abc", True, [30000], None):
                    record["offers"][0]["purchase_price_excl_vat_eur"] = bad_net
                    with self.subTest(basis="net", value=bad_net):
                        with self.assertRaises(ValueError) as ctx:
                            es._finance(dict(base, acquisition_basis="net"))
                        self.assertIn("net acquisition price", str(ctx.exception))
                record["offers"][0]["purchase_price_excl_vat_eur"] = 30000.0
                for bad_gross in (0, -1, 3500000.5, float("nan"), float("inf"), "abc", True, [3500000], None):
                    record["offers"][0]["list_price_minor"] = bad_gross
                    with self.subTest(basis="gross", value=bad_gross):
                        with self.assertRaises(ValueError) as ctx:
                            es._finance(dict(base, acquisition_basis="gross"))
                        self.assertIn("gross list price", str(ctx.exception))
                record["offers"][0]["list_price_minor"] = 3500000
                with self.assertRaises(ValueError) as ctx:
                    es._finance(dict(base, acquisition_basis="balloon"))
                self.assertIn("unsupported acquisition basis", str(ctx.exception))
        finally:
            es._adapted = original_adapted  # noqa: SLF001 - restore


    def test_finance_recalculation_preserves_report_scenario_parameters(self):
        with _registered(_at_service_bev()):
            # Tariff: the report's top-level tariff must flow into the finance
            # recalculation (0.60 EUR/kWh => energy 6750.00, total 16209.00).
            tariff_direct = self._finance({
                "type": "cash", "variant_id": "service-at-bev-001", "country": "AT",
                "annual_km": 15000, "years": 5, "horizon_months": 60,
                "resale_cents": 1800000, "electricity_tariff": 0.60,
            })
            self.assertEqual(tariff_direct["components"]["operating"], 1620900)
            tariff_report = self._report({
                "variant_id": "service-at-bev-001", "country": "AT",
                "annual_km": 15000, "years": 5, "electricity_tariff": 0.60,
                "finance": {"type": "cash", "resale_cents": 1800000, "horizon_months": 60},
            })
            self.assertEqual(tariff_report["report"]["vehicles"][0]["totals"],
                             tariff_direct["totals"])
            self.assertEqual(tariff_direct["totals"]["economic_cost_cents"], 3320900)

            # Ownership start: two § 57a inspections fall inside the shifted
            # window, so the operating total must reflect it in both endpoints.
            start_direct = self._finance({
                "type": "cash", "variant_id": "service-at-bev-001", "country": "AT",
                "annual_km": 15000, "years": 5, "horizon_months": 60,
                "resale_cents": 1800000, "ownership_start": "2026-06-01",
            })
            self.assertEqual(start_direct["components"]["operating"], 1349050)
            start_report = self._report({
                "variant_id": "service-at-bev-001", "country": "AT",
                "annual_km": 15000, "years": 5, "ownership_start": "2026-06-01",
                "finance": {"type": "cash", "resale_cents": 1800000, "horizon_months": 60},
            })
            self.assertEqual(start_report["report"]["vehicles"][0]["totals"],
                             start_direct["totals"])

            # Horizon: a 36-month finance horizon must bind the operating
            # total to 3 years instead of silently using the pack default.
            horizon_direct = self._finance({
                "type": "cash", "variant_id": "service-at-bev-001", "country": "AT",
                "annual_km": 15000, "horizon_months": 36, "resale_cents": 1800000,
            })
            self.assertEqual(horizon_direct["horizon_months"], 36)
            # 3 years: 1269.00 tax + 2362.50 energy + 450 maint + 2700 insurance
            # + 1200 tyres + 0 inspections (first § 57a due exactly at the end).
            self.assertEqual(horizon_direct["components"]["operating"], 798150)
            self.assertEqual(horizon_direct["totals"]["economic_cost_cents"],
                             (3500000 - 1800000) + 798150)

            # A conflicting explicit horizon is refused.
            status, body = self.service.post("/finance", {
                "type": "cash", "variant_id": "service-at-bev-001", "country": "AT",
                "annual_km": 15000, "years": 5, "horizon_months": 36,
                "resale_cents": 1800000,
            })
            self.assertEqual(status, 422, body)
            self.assertIn("conflicts", body["error"])

    def test_report_scenario_date_and_country_reach_finance(self):
        with _registered(_de_service_record(), _at_service_bev("service-at-bev-date")):
            # Country: a DE report must not reprice the AT offer in finance.
            de_report = self._report({
                "variant_id": "service-de-bev-001", "country": "DE",
                "annual_km": 15000, "years": 5,
                "finance": {"type": "cash", "resale_cents": 2000000, "horizon_months": 60},
            })
            self.assertEqual(de_report["report"]["vehicles"][0]["totals"]["economic_cost_cents"],
                             self.DE_BEV_CASH_ECONOMIC_CENTS)
            # Scenario registration date flows through both endpoints.
            date_direct = self._finance({
                "type": "cash", "variant_id": "service-at-bev-date", "country": "AT",
                "annual_km": 15000, "years": 5, "horizon_months": 60,
                "resale_cents": 1800000,
                "scenario_registration_date": "2026-01-15",
            })
            self.assertEqual(date_direct["components"]["operating"], self.AT_BEV_TOTAL_CENTS)
            date_report = self._report({
                "variant_id": "service-at-bev-date", "country": "AT",
                "annual_km": 15000, "years": 5,
                "scenario_registration_date": "2026-01-15",
                "finance": {"type": "cash", "resale_cents": 1800000, "horizon_months": 60},
            })
            self.assertEqual(date_report["report"]["vehicles"][0]["totals"], date_direct["totals"])

    def test_phev_unsupported_fails_closed_over_http(self):
        """A PHEV without provenance-backed mode evidence is blocked, not invented."""
        with _registered(_phev_service_record(with_evidence_provenance=False)):
            status, body = self.service.post("/scenario", {
                "variant_id": "service-at-phev-001", "country": "AT",
                "annual_km": 15000, "years": 5, "phev_electric_share": 0.6,
            })
            self.assertEqual(status, 422, body)
            self.assertIn("unsupported PHEV", body["error"])
            # ...and so is the finance recalculation that binds to it.
            status, body = self.service.post("/finance", {
                "type": "cash", "variant_id": "service-at-phev-001", "country": "AT",
                "annual_km": 15000, "horizon_months": 60, "resale_cents": 2000000,
                "phev_electric_share": 0.6,
            })
            self.assertEqual(status, 422, body)
            self.assertIn("unsupported PHEV", body["error"])

    def test_phev_supported_with_evidence_and_share(self):
        with _registered(_phev_service_record()):
            scenario = self._scenario("service-at-phev-001", phev_electric_share=0.6)
            self.assertAlmostEqual(scenario["tco"]["total_5y_eur"], 17184.40, places=2)
            self.assertAlmostEqual(scenario["tco"]["energy_5y_eur"], 5310.00, places=2)
            self.assertEqual(scenario["tco"]["cost_provenance"]["energy"], "UNSOURCED_DEFAULT")

            finance = self._finance({
                "type": "cash", "variant_id": "service-at-phev-001", "country": "AT",
                "annual_km": 15000, "years": 5, "horizon_months": 60,
                "resale_cents": 2000000, "phev_electric_share": 0.6,
            })
            self.assertEqual(finance["components"]["operating"], self.PHEV_TOTAL_CENTS)
            self.assertEqual(finance["totals"]["economic_cost_cents"], self.PHEV_CASH_ECONOMIC_CENTS)

            # The report propagates the PHEV share into the finance recalculation.
            report = self._report({
                "variant_id": "service-at-phev-001", "country": "AT",
                "annual_km": 15000, "years": 5, "phev_electric_share": 0.6,
                "finance": {"type": "cash", "resale_cents": 2000000, "horizon_months": 60},
            })
            self.assertEqual(report["report"]["vehicles"][0]["totals"]["economic_cost_cents"],
                             self.PHEV_CASH_ECONOMIC_CENTS)

    def test_cross_request_isolation_of_country_defaults(self):
        snapshot = {code: copy.deepcopy(es.country_config(code)) for code in ("AT", "DE")}
        with _registered(_at_service_bev()):
            low = self._scenario("service-at-bev-001", electricity_tariff=0.30)
            high = self._scenario("service-at-bev-001", electricity_tariff=0.60)
            # The same request with a different tariff must change the energy
            # line by exactly the tariff ratio and nothing else.
            self.assertAlmostEqual(low["tco"]["energy_5y_eur"] * 2,
                                   high["tco"]["energy_5y_eur"], places=2)
            self.assertAlmostEqual(low["tco"]["total_5y_eur"], 12834.00, places=2)
            self.assertAlmostEqual(high["tco"]["total_5y_eur"], 16209.00, places=2)
        # The cached country packs must be byte-identical to their snapshot.
        for code in ("AT", "DE"):
            self.assertEqual(es.country_config(code), snapshot[code], code)

    def test_parallel_and_sequential_requests_do_not_contaminate(self):
        with _registered(_at_service_bev()):
            cases = [
                (10000, 0.30), (20000, 0.50), (30000, 0.60), (5000, 0.25), (25000, 0.45),
            ]
            sequential = {}
            for km, tariff in cases:
                body = self._scenario("service-at-bev-001", annual_km=km, electricity_tariff=tariff)
                sequential[(km, tariff)] = body["tco"]

            results = {}
            errors = []

            def worker(tag, km, tariff):
                try:
                    status, body = self.service.post("/scenario", {
                        "variant_id": "service-at-bev-001", "country": "AT",
                        "annual_km": km, "years": 5, "electricity_tariff": tariff,
                    })
                    results[tag] = (status, body)
                except Exception as exc:  # pragma: no cover - surfaced below
                    errors.append(exc)

            threads = [threading.Thread(target=worker, args=(index, km, tariff))
                       for index, (km, tariff) in enumerate(cases)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(timeout=60)
            for thread in threads:
                self.assertFalse(thread.is_alive(), "worker thread did not finish")
            self.assertFalse(errors, errors)
            for index, (km, tariff) in enumerate(cases):
                status, body = results[index]
                self.assertEqual(status, 200, body)
                self.assertEqual(body["tco"], sequential[(km, tariff)])
            # Repeating sequentially afterwards gives the same numbers again.
            for km, tariff in cases:
                body = self._scenario("service-at-bev-001", annual_km=km, electricity_tariff=tariff)
                self.assertEqual(body["tco"], sequential[(km, tariff)])

    def test_finance_requires_operating_costs_without_variant(self):
        with self.assertRaises(ValueError):
            es._finance({"type": "cash", "cash_price_cents": 4000000,
                         "resale_cents": 1800000, "horizon_months": 60, "country": "AT"})

    def test_scenario_unknown_variant_fails_closed(self):
        with self.assertRaises(ValueError):
            es._calculate_scenario({"annual_km": 15000, "years": 5, "country": "AT"})


if __name__ == "__main__":
    unittest.main()
