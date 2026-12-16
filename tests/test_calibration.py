import unittest
from datetime import date
from unittest.mock import patch

from apps.api import engine_service as api
from engine.countries.at import prorated_motor_tax_eur, prorated_30_day_units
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
        # VersStG § 6 Abs. 5 / KfzBStR Rz 1696: 30-unit daily proration across 2025-04-01 onset.
        self.v['registration']['first_registration_date'] = '2023-01-01'
        for start, expected in [
            ('2024-01-01', 0.00),
            ('2025-01-01', 114.75),  # 270/30 * 12.75 (Apr..Dec)
            ('2025-01-15', 120.70),  # 284/30 * 12.75 (9 mo + 14 d)
            ('2025-03-15', 146.20),  # 344/30 * 12.75 (11 mo + 14 d)
            ('2025-04-01', 153.00),  # 12 full months
            ('2026-01-01', 153.00),  # 12 full months
            ('2026-01-15', 153.00),  # 12 full months post-onset
        ]:
            t = self.scenario(ownership_start=start, years=1)
            self.assertEqual(t['motor_tax_horizon_eur'], expected, f"start={start}")

    def test_rz_1696_proration_boundaries(self):
        # Direct statutory 30-unit boundary vectors (monthly rate EUR 12.75, half-open [start, end)).
        vectors = [
            ("onset_partial_2025_03_15_to_05_20", date(2025, 4, 1), date(2025, 5, 20), 49, 20.83),
            ("rz1696_start_day_20", date(2025, 4, 20), date(2025, 5, 1), 11, 4.68),
            ("rz1696_end_day_25", date(2025, 4, 1), date(2025, 4, 26), 25, 10.63),
            ("day_31_alone_zero_units", date(2025, 5, 31), date(2025, 6, 1), 0, 0.00),
            ("feb_non_leap_full_month", date(2026, 2, 1), date(2026, 3, 1), 30, 12.75),
            ("feb_non_leap_last_day", date(2026, 2, 28), date(2026, 3, 1), 3, 1.28),
            ("feb_leap_20_to_29", date(2028, 2, 20), date(2028, 3, 1), 11, 4.68),
            ("inside_one_month_20_to_25", date(2025, 5, 20), date(2025, 5, 26), 6, 2.55),
        ]
        for name, start, end, exp_units, exp_eur in vectors:
            with self.subTest(name=name):
                self.assertEqual(prorated_30_day_units(start, end), exp_units)
                self.assertEqual(prorated_motor_tax_eur(12.75, start, end), exp_eur)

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

    def test_boolean_tariff_rejected(self):
        with self.assertRaises((ValueError, TypeError)):
            self.scenario(electricity_tariff=True)
        with self.assertRaises((ValueError, TypeError)):
            self.scenario(electricity_tariff=False)
        # legitimate numeric inputs preserved
        t = self.scenario(electricity_tariff=0.35)
        self.assertEqual(t['cost_provenance']['energy'], 'USER_ASSUMPTION')

    def test_tariff_nonfinite_rejected_zero_preserved(self):
        for value in (float('nan'), float('inf'), float('-inf'), -0.35, 'bad'):
            with self.assertRaisesRegex(ValueError, 'electricity_tariff'):
                self.scenario(electricity_tariff=value)
        t = self.scenario(electricity_tariff=0, years=1)
        self.assertEqual(t['energy_5y_eur'], 0)
        self.assertEqual(t['cost_provenance']['energy'], 'USER_ASSUMPTION')

    def test_bool_years_and_share_rejected(self):
        with self.assertRaisesRegex(ValueError, 'years'):
            api._finance({'years': True})
        with self.assertRaisesRegex(ValueError, 'phev_electric_share'):
            self.scenario(phev_electric_share=True)
        with self.assertRaisesRegex(ValueError, 'discount_rate_bp'):
            api._finance(dict(type='cash', discount_rate_bp=True, cash_price_cents=2400000,
                              resale_cents=1200000, operating_cents=1))
        with self.assertRaisesRegex(ValueError, 'term_months'):
            api._finance(dict(type='loan', nominal_rate_bp=450, term_months=True, down_payment_cents=0,
                              cash_price_cents=2400000, resale_cents=1200000, operating_cents=1))

    def test_insurance_dates_not_silently_ignored_at_api(self):
        # Continuous insurance coverage is assumed for the ownership period;
        # unsupported insurance_start/insurance_end must be refused explicitly.
        with self.assertRaisesRegex(ValueError, 'insurance'):
            self.scenario(years=1, ownership_start='2026-01-01',
                          insurance_start='2026-04-20', insurance_end='2026-04-30')
        with self.assertRaisesRegex(ValueError, 'insurance'):
            api._finance(dict(type='cash', insurance_start='2026-04-20',
                              cash_price_cents=2400000, resale_cents=1200000, operating_cents=1))

    def test_full_year_motor_tax_is_153_not_153_43(self):
        # Post-onset anniversary year is 12 * 12.75 = EUR 153.00 (not 153.43);
        # pre-onset 2025-03-15 -> 2026-03-15 is 344/30 * 12.75 = EUR 146.20.
        self.v['registration']['first_registration_date'] = '2023-01-01'
        for start in ('2025-04-01', '2026-01-15'):
            t = self.scenario(ownership_start=start, years=1)
            self.assertEqual(t['motor_tax_horizon_eur'], 153.00)
            self.assertNotEqual(t['motor_tax_horizon_eur'], 153.43)
        self.assertEqual(self.scenario(ownership_start='2025-03-15', years=1)['motor_tax_horizon_eur'], 146.20)

    def test_bad_distance(self):
        for value in (0, -1, 10000.5, None, False, 'bad'):
            with self.assertRaisesRegex(ValueError, 'annual_km'):
                api._finance({'annual_km': value})

    def test_original_scenarios(self):
        for market, years, financed, tariff, operating, total in (
            ('AT', 3, False, .35, 764400, 1964400),
            ('AT', 5, False, .35, 1283400, 2483400),
            ('AT', 5, True, .35, 1283400, 2688078),
            ('DE', 5, False, .35, 1214190, 2414190),
            ('AT', 5, False, .30, 1215900, 2415900),
        ):
            self.v['offers'][0]['country'] = market
            t = self.scenario(country=market, years=years, annual_km=15000, electricity_tariff=tariff)
            self.assertEqual(t['cost_provenance']['energy'], 'USER_ASSUMPTION')
            self.assertEqual(t['motor_tax_horizon_eur'], 153 * years if market == 'AT' else 0)
            self.assertEqual(t['energy_5y_eur'], round(2700 * years * tariff, 2))
            self.assertEqual(round(t['total_5y_eur'] * 100), operating)
            terms = dict(type='loan', nominal_rate_bp=450, down_payment_cents=500000,
                         term_months=48, upfront_fees_cents=25000) if financed else dict(type='cash')
            f = api._finance(dict(terms, annual_km=15000, horizon_months=years*12,
                                  cash_price_cents=2400000, resale_cents=1200000, operating_cents=operating))['finance']
            self.assertEqual(f['components']['depreciation'], 1200000)
            self.assertEqual(f['totals']['economic_cost_cents'], total)
            self.assertEqual(f['totals']['cash_flow_cents'], total)
            self.assertEqual(total - operating, 1200000 + (179678 + 25000 if financed else 0))
        del self.v['performance']['electric_motor_continuous_power_w']
        with self.assertRaisesRegex(ValueError, 'electric_motor_continuous_power_w'):
            self.scenario(years=5, annual_km=15000, electricity_tariff=.35)
