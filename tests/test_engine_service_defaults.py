"""Financial workspace /defaults endpoint: pack baselines with provenance."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))

import engine_service as es  # noqa: E402


class DefaultsEndpointTests(unittest.TestCase):
    def test_at_defaults_match_pack_with_provenance(self):
        data = es._defaults("AT")
        self.assertEqual(data["country"], "AT")
        self.assertEqual(data["annual_km_default"], 15000)
        self.assertEqual(data["horizon_years_default"], 5)
        self.assertEqual(data["electricity_tariff_eur_kwh"], 0.35)
        self.assertEqual(data["electricity_tariff_provenance"], "UNSOURCED_DEFAULT")
        self.assertEqual(data["fuel_petrol_eur_l"], 1.65)
        self.assertEqual(data["fuel_diesel_eur_l"], 1.55)
        self.assertEqual(data["country_pack_status"], "draft")
        self.assertIn("AT@", data["country_pack"])
        self.assertEqual(data["engine_version"], es.ENGINE_VERSION)
        self.assertEqual(data["engine_commit"], es.ENGINE_COMMIT)

    def test_de_defaults_keep_market_estimate_provenance(self):
        data = es._defaults("de")
        self.assertEqual(data["country"], "DE")
        self.assertEqual(data["electricity_tariff_eur_kwh"], 0.3618)
        self.assertEqual(data["electricity_tariff_provenance"], "MARKET_ESTIMATE")

    def test_default_country_is_at(self):
        self.assertEqual(es._defaults(None)["country"], "AT")

    def test_unsupported_country_rejected(self):
        with self.assertRaises(ValueError):
            es._defaults("ZZ")


if __name__ == "__main__":
    unittest.main()
