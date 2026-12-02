"""Reconcile the draft AT pack against the committed official statute texts.

Every statutory number used here is parsed from the committed RIS extract;
none is typed in by hand. The extracts are pinned by the SHA-256 values
recorded in their retrieval registers, computed over LF-normalised text so
that Windows autocrlf checkouts verify too.

Covers evidence items:
- E01/E02a: NoVA M1 schedule 2025-2029, from NoVAG 1991 § 6 Abs. 2 + Abs. 7.
- E09: § 57a KFG 1967 M1 inspection intervals and late window.
"""
import hashlib
import re
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "docs" / "evidence" / "at-tax-pack" / "owner-supplied"
NOVAG_P6 = EVIDENCE / "CA-ATTAX-D" / "NOVAG-1991-P6-2026-08-01.txt"
NOVAG_P6_SHA256 = "688222c9eca3a748f5824e542a0c08f2e516abbf7687ad140eff775290859d2e"  # CA-ATTAX-D register
KFG_P57A = EVIDENCE / "CA-ATTAX-B" / "KFG-1967-P57a.txt"

GERMAN_NUMBERS = {"zwei": 2, "drei": 3, "vier": 4, "fünf": 5, "sechs": 6}


def lf_text(path):
    return path.read_bytes().replace(b"\r\n", b"\n").decode("utf-8")


def one(pattern, text, label):
    """Exactly one distinct value must match; the RIS extract repeats each
    sentence for screen readers, so identical repeats are accepted."""
    values = {m if isinstance(m, str) else tuple(m) for m in re.findall(pattern, text)}
    if len(values) != 1:
        raise AssertionError(f"{label}: expected one distinct match for {pattern!r}, got {sorted(values)}")
    return values.pop()


def novag_paragraph(text, start, end):
    i, j = text.index(start), text.index(end)
    return text[i:j]


def parse_novag(text):
    abs2 = novag_paragraph(text, "Absatz 2, Für Kraftfahrzeuge gemäß § 2 Abs. 1 Z 3", "(Anm.: Abs. 3 aufgehoben")
    abs7 = novag_paragraph(text, "Absatz 7,", "(8) Absatz 8,")
    divisor_word = one(r"\(CO2-Abzugsbetrag\) g/km\) dividiert durch (\w+)\.", abs2, "divisor")
    base = {
        "co2_deduction_gkm": int(one(r"minus (\d+) \(CO2-Abzugsbetrag\)", abs2, "CO2 deduction")),
        "divisor": GERMAN_NUMBERS[divisor_word],
        "max_percentage": int(one(r"Höchststeuersatz beträgt (\d+)%", abs2, "max rate")),
        "malus_threshold_gkm": int(one(r"höheren CO2-Ausstoß als (\d+) g/km \(Malusgrenzwert\)", abs2, "malus threshold")),
        "malus_eur_per_gkm": int(one(r"um (\d+) Euro \(Malusbetrag\) je g/km", abs2, "malus amount")),
        "fixed_deduction_eur": int(one(r"Höhe von (\d+) Euro \(Abzugsbetrag\)", abs2, "fixed deduction")),
        "no_credit": "Die Berechnung kann zu keiner Steuergutschrift führen" in abs2,
        "rounding_to_full_percent": "auf volle Prozentsätze auf- bzw. abzurunden" in abs2,
    }
    first, last = one(r"Beginnend mit 1\. Jänner (\d{4}) und letztmalig mit 1\. Jänner (\d{4}) werden in Abs\. 2 jährlich",
                      abs7, "step window")
    steps = {
        "co2_deduction_gkm": -int(one(r"der CO2-Abzugsbetrag um den Wert (\d+) und", abs7, "CO2 step")),
        "malus_threshold_gkm": -int(one(r"der Malusgrenzwert um den Wert (\d+) abgesenkt", abs7, "malus threshold step")),
        "malus_eur_per_gkm": int(one(r"der Malusbetrag um den Wert (\d+) und", abs7, "malus amount step")),
        "max_percentage": int(one(r"der Höchststeuersatz um (\d+) Prozentpunkte erhöht", abs7, "max rate step")),
    }
    cont_year, cont_step = one(
        r"Die jährliche Absenkung des CO2-Abzugsbetrages gemäß Abs\. 2 wird ab 1\. Jänner (\d{4}) mit dem Wert (\d+) fortgesetzt",
        abs7, "continued CO2 step")
    return base, int(first), int(last), steps, int(cont_year), int(cont_step)


def derive_nova_schedule(base, first, last, steps, cont_year, cont_step, until):
    """Values in force on 1 January of each year, by the statute's own rule.

    Abs. 2 states the values before the first stepped change; Abs. 7 applies
    the four annual steps from ``first`` to ``last`` inclusive, then continues
    only the CO2-deduction step from ``cont_year`` with no end date.
    """
    current = {k: base[k] for k in ("co2_deduction_gkm", "max_percentage", "malus_threshold_gkm",
                                     "malus_eur_per_gkm")}
    schedule = {}
    for year in range(first, until + 1):
        if year <= last:
            for key, delta in steps.items():
                current[key] += delta
        elif year >= cont_year:
            current["co2_deduction_gkm"] -= cont_step
        schedule[year] = dict(current, divisor=base["divisor"], fixed_deduction_eur=base["fixed_deduction_eur"])
    return schedule


class NovaStatuteReconciliation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = lf_text(NOVAG_P6)
        cls.taxes = yaml.safe_load((ROOT / "country-packs/AT/taxes.yaml").read_text(encoding="utf-8"))

    def test_evidence_file_matches_retrieval_register(self):
        self.assertEqual(hashlib.sha256(self.text.encode("utf-8")).hexdigest(), NOVAG_P6_SHA256)

    def test_statute_parses_to_the_known_structure(self):
        base, first, last, steps, cont_year, cont_step = parse_novag(self.text)
        self.assertTrue(base["no_credit"])
        self.assertTrue(base["rounding_to_full_percent"])
        self.assertLess(first, last)
        self.assertEqual(cont_year, last + 1)
        self.assertGreater(cont_step, 0)

    def test_pack_nova_rules_2025_2029_equal_statute_derivation(self):
        parsed = parse_novag(self.text)
        derived = derive_nova_schedule(*parsed, until=2029)
        pack = self.taxes["nova"]["annual_rules"]
        for year in range(2025, 2030):
            with self.subTest(year=year):
                rule = pack[year]
                for key, value in derived[year].items():
                    self.assertEqual(rule[key], value, f"{year} {key}")
                self.assertEqual(rule["min_percentage"], 0)  # "kann zu keiner Steuergutschrift führen"
                self.assertEqual(rule["rounding"], "commercial_half_up")


class InspectionStatuteReconciliation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = lf_text(KFG_P57A)
        cls.pack = yaml.safe_load((ROOT / "country-packs/AT/inspections.yaml").read_text(encoding="utf-8"))

    def test_m1_is_in_z3_with_3_2_then_annual_schedule(self):
        z3 = self.text[self.text.index("3. Ziffer 3 bei a)"):self.text.index("4. Ziffer 4 bei historischen")]
        self.assertIn("der Klasse M1, ausgenommen Taxis", z3)
        first, second, then = one(
            r"(\w+) Jahre nach der ersten Zulassung, (\w+) Jahre nach der ersten Begutachtung und (\w+) Jahr nach der zweiten und nach jeder weiteren Begutachtung",
            z3, "Z3 schedule")
        statute = [GERMAN_NUMBERS[first], GERMAN_NUMBERS[second]] + [1 if then == "ein" else None] * 3
        self.assertEqual(self.pack["rules"]["intervals_years"], statute)

    def test_late_window_is_four_months_after(self):
        months = one(r"bis zum Ablauf des (\w+)ten darauffolgenden Kalendermonates", self.text, "late window")
        self.assertEqual(self.pack["rules"]["grace_period_months"], GERMAN_NUMBERS[months])
        # Z 3 vehicles may be inspected from the start of the preceding calendar month only,
        # not four months early as the pack comment says (comment-only defect; value unaffected).
        self.assertIn("vom Beginn des dem vorgesehenen Zeitpunkt vorausgehenden Kalendermonates", self.text)


if __name__ == "__main__":
    unittest.main()
