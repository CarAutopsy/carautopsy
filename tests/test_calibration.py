import unittest
from unittest.mock import patch

from apps.api import engine_service as api
from scripts.shadow_gateway import Gateway, Refused
import test_tco_engine as fixtures


class Calibration(unittest.TestCase):
    def setUp(self):
        self.v = fixtures.TcoConfigTests().vehicle('bev')

    def scenario(self, **args):
        adapted = dict(accepted=True, tco_input=self.v, mapped_fields=[], approximate_fields=[], provenance={})
        with patch.object(api, '_variant_by_id', return_value=self.v), patch.object(api, '_adapted', return_value=adapted):
            return api._calculate_scenario({'variant_id': 'test', 'country': 'AT', **args})['tco']

    def test_distance(self):
        for annual in (10000, 15000, 25000):
            for years in (3, 5):
                t = self.scenario(annual_km=annual, years=years)
                op = round(t['total_5y_eur'] * 100)
                result = api._finance(dict(type='cash', annual_km=annual, horizon_months=years*12,
                                           cash_price_cents=2400000, resale_cents=1200000, operating_cents=op))
                km = annual * years
                self.assertEqual(result['vehicle']['cost_per_100km_cents'], round((op+1200000)*100/km))
                self.assertEqual(t['operating_eur_per_km'], op/100/km)

    def test_effective_date(self):
        self.v['registration']['first_registration_date'] = '2023-01-01'
        for start, months in [('2024-01-01', 0), ('2025-01-01', 9), ('2025-04-01', 12), ('2026-01-01', 12)]:
            t = self.scenario(ownership_start=start, years=1)
            self.assertEqual(t['motor_tax_horizon_eur'], months * 12.75)

    def test_tariff(self):
        self.assertEqual(self.scenario(electricity_tariff=.35)['cost_provenance']['energy'], 'USER_ASSUMPTION')
        self.assertEqual(self.scenario()['cost_provenance']['energy'], 'UNSOURCED_DEFAULT')

    def test_rate(self):
        with self.assertRaises(Refused):
            Gateway.finance({'type': 'loan'})
        for rate in (None, '', 'bad', False, -0.001, float('inf'), 1001):
            with self.assertRaises(Refused):
                Gateway.finance({'type': 'loan', 'rate_pct': rate})
        self.assertEqual(Gateway.finance({'type': 'loan', 'rate_pct': 0})['nominal_rate_bp'], 0)
        self.assertEqual(Gateway.finance(None)['type'], 'cash')
