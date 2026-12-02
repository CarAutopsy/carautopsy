"""Reconcile the AT motorbezogene Versicherungssteuer (VersStG 1953 § 6) with the pack.

Covers evidence items E05/E06 (BEV M1 power and weight tiers) and E22 (ICE/PHEV
deductions). Every statutory number is parsed from the committed RIS text
(work order CA-ATTAX-EVIDENCE-20261202-E), pinned by the register SHA-256 over
LF-normalised text. None is typed in by hand.
"""
import hashlib
import re
import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_at_statute_reconciliation import EVIDENCE, lf_text, one  # noqa: E402

VERSSTG = {
    "NOR40268817": ("CA-ATTAX-E/VERSSTG-1953-P6-NOR40268817.txt",
                    "622c6e92b31f55112fe4ad62b6e8602dcefdc020b61a4dea862c1764729223eb"),  # 2025-04-01..2026-12-31
    "NOR40273612": ("CA-ATTAX-E/VERSSTG-1953-P6-NOR40273612.txt",
                    "50c12225e62333580c316dd7fdd9f66a79ef27ccf67f65f1cdae7137f13b1131"),  # from 2027-01-01
}


def _eur(text):
    return float(text.replace(",", "."))


def versstg_m1(text):
    return text[text.index("2. Ziffer 2 für Kraftfahrzeuge der Klasse M1"):text.index("d) Litera d anderem Antrieb")]


def _tiers(part, unit):
    first = one(rf"für die ersten (\d+) {unit} (\d+,\d+) Euro", part, f"first {unit}")
    nxt = one(rf"für die nächsten (\d+) {unit} (\d+,\d+) Euro", part, f"next {unit}")
    rest = one(rf"darüber hinausgehenden {unit} (\d+,\d+) Euro", part, f"rest {unit}")
    upper = int(first[0])
    return [(upper, _eur(first[1])), (upper + int(nxt[0]), _eur(nxt[1])), (None, _eur(rest))]


def parse_versstg_m1(text):
    z2 = versstg_m1(text)
    bev = z2[z2.index("a) Litera a rein elektrischem Antrieb"):z2.index("b) Litera b anderem Antrieb")]
    lit_c = z2[z2.index("c) Litera c anderem Antrieb"):]
    kw_part, kg_part = bev.split("sowie je Kilogramm", 1)
    bev_rules = {
        "power_deduction_kw": int(one(r"um (\d+) Kilowatt verringerten Leistung des Elektromotors", kw_part, "kW deduction")),
        "power_minimum_kw": int(one(r"mindestens (\d+) Kilowatt anzusetzen", kw_part, "kW minimum")),
        "power_tiers": _tiers(kw_part, "Kilowatt"),
        "weight_deduction_kg": int(one(r"um (\d+) Kilogramm verringerten Eigengewichts", kg_part, "kg deduction")),
        "weight_minimum_kg": int(one(r"mindestens (\d+) Kilogramm anzusetzen", kg_part, "kg minimum")),
        "weight_tiers": _tiers(kg_part, "Kilogramm"),
    }
    rate_kw = _eur(one(r"(\d+,\d+) Euro je Kilowatt der um einen Abzugsbetrag gemäß sublit\. cc", lit_c, "kW rate"))
    rate_g = _eur(one(r"(\d+,\d+) Euro je Gramm des um einen Abzugsbetrag gemäß sublit\. cc", lit_c, "g rate"))
    minimum = one(r"mindestens (\d+) Kilowatt und mindestens (\d+) Gramm pro Kilometer", lit_c, "lit c minimum")
    tables = re.findall(
        r"in (?:Kilowatt|Gramm pro Kilometer) ((?:20\d\d )+)((?:\d+ )+)ausgehend von einem Abzugsbetrag von (\d+) "
        r"Gramm pro Kilometer wird der Abzugsbetrag ab 1\. Jänner (\d{4}) weiter jährlich um den Wert (\d+)", lit_c)
    if len(tables) != 3:
        raise AssertionError(f"expected 3 deduction tables (kW, CO2, weighted CO2), found {len(tables)}")
    schedules = []
    for years, values, last_value, cont_year, step in tables:
        ys, vs = [int(y) for y in years.split()], [int(v) for v in values.split()]
        if len(ys) != len(vs) or vs[-1] != int(last_value) or int(cont_year) != ys[-1] + 1:
            raise AssertionError("deduction table is not internally consistent")
        schedule = dict(zip(ys, vs))
        for year in range(int(cont_year), 2041):
            schedule[year] = schedule[year - 1] - int(step)
        schedules.append(schedule)
    kw, co2, weighted = schedules
    return bev_rules, {"rate_kw": rate_kw, "rate_g": rate_g, "minimum_kw": int(minimum[0]),
                       "minimum_gpkm": int(minimum[1]), "kw": kw, "co2": co2, "weighted": weighted}


class MotorTaxStatuteReconciliation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.texts = {k: lf_text(EVIDENCE / path) for k, (path, _) in VERSSTG.items()}
        cls.taxes = yaml.safe_load((ROOT / "country-packs/AT/taxes.yaml").read_text(encoding="utf-8"))
        cls.motor = cls.taxes["motorbezogene_versicherungssteuer"]

    def test_evidence_files_match_retrieval_register(self):
        for key, (_, digest) in VERSSTG.items():
            with self.subTest(document=key):
                self.assertEqual(hashlib.sha256(self.texts[key].encode("utf-8")).hexdigest(), digest)

    def test_m1_rules_are_unchanged_from_2027(self):
        def normalise(s):
            return re.sub(r"\s+", " ", s)
        self.assertEqual(normalise(versstg_m1(self.texts["NOR40268817"])),
                         normalise(versstg_m1(self.texts["NOR40273612"])))

    def test_e05_e06_bev_power_and_weight_tiers(self):
        bev, _ = parse_versstg_m1(self.texts["NOR40268817"])
        pack = self.motor["bev_m1"]
        self.assertEqual(pack["effective_from"], "2025-04-01")
        self.assertEqual(pack["power"]["deduction_kw"], bev["power_deduction_kw"])
        self.assertEqual(pack["power"]["minimum_taxable_kw"], bev["power_minimum_kw"])
        self.assertEqual([(t.get("up_to_kw"), t["rate_eur_per_kw"]) for t in pack["power"]["tiers"]],
                         bev["power_tiers"])
        self.assertEqual(pack["weight"]["deduction_kg"], bev["weight_deduction_kg"])
        self.assertEqual(pack["weight"]["minimum_taxable_kg"], bev["weight_minimum_kg"])
        self.assertEqual([(t.get("up_to_kg"), t["rate_eur_per_kg"]) for t in pack["weight"]["tiers"]],
                         bev["weight_tiers"])

    def test_e22_ice_and_phev_deductions_by_first_registration_year(self):
        _, lit_c = parse_versstg_m1(self.texts["NOR40268817"])
        self.assertEqual(lit_c["rate_kw"], lit_c["rate_g"])
        for year, kinds in self.motor["annual_rules"].items():
            for kind, rule in kinds.items():
                with self.subTest(year=year, kind=kind):
                    co2_table = lit_c["weighted"] if kind == "phev" else lit_c["co2"]
                    self.assertEqual(rule["power_deduction_kw"], lit_c["kw"][year])
                    self.assertEqual(rule["co2_deduction_gpkm"], co2_table[year])
                    self.assertEqual(rule["rate_eur"], lit_c["rate_kw"])
                    self.assertEqual(rule["minimum_taxable_kw"], lit_c["minimum_kw"])
                    self.assertEqual(rule["minimum_taxable_gpkm"], lit_c["minimum_gpkm"])

    def test_pack_covers_ice_and_phev_for_the_same_registration_years(self):
        years = self.motor["annual_rules"]
        self.assertEqual({y for y, k in years.items() if "ice" in k}, {y for y, k in years.items() if "phev" in k})

    def test_rounding_rule_is_round_up(self):
        self.assertIn("Bruchteile von Kilogramm, Kilowatt oder Gramm pro Kilometer sind auf volle Kilogramm, "
                      "Kilowatt oder Gramm pro Kilometer aufzurunden", self.texts["NOR40268817"])

    @unittest.expectedFailure
    def test_engine_rounds_fractional_units_up(self):
        """Known defect: § 6 Abs. 10 requires kW, kg and g/km to be rounded up; the engine uses raw values.

        Remove ``expectedFailure`` once the AT adapter rounds up (after PR #202).
        """
        sys.path.insert(0, str(ROOT / "scripts"))
        from tco_engine import motor_monthly
        vehicle = {
            "identity": {"powertrain": "ice_diesel", "vehicle_class": "M1"},
            "registration": {"first_registration_date": "2026-03-01"},
            "performance": {"combustion_engine_power_w": 110_400},
            "dimensions": {"max_permissible_mass_kg": 2250},
            "emissions": {"co2_wltp_gpkm": 151.2},
        }
        # Rounded up: (111 - 59) + (152 - 97) = 107 units x EUR 0.72 = 77.04 per month.
        self.assertEqual(motor_monthly(vehicle, self.taxes), 77.04)


if __name__ == "__main__":
    unittest.main()
