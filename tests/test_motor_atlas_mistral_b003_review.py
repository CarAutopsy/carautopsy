import hashlib
import json
import re
import unittest
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path


RESEARCH = Path(__file__).resolve().parents[1] / "data" / "research"
STEM = "motor_atlas_mistral_b003"


class B003ReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = (RESEARCH / f"{STEM}_20261203.json").read_bytes().replace(b"\r\n", b"\n")
        cls.records = {row["record_id"]: row for row in json.loads(cls.raw)}
        cls.mapping = json.loads((RESEARCH / f"{STEM}_a11_mapping_v3.json").read_bytes())
        addendum = json.loads(
            (RESEARCH / f"{STEM}_review_corrections_round2_20261204.json").read_bytes()
        )
        cls.corrections = {row["correction_id"]: row for row in addendum["corrections"]}

    def test_census_matches_committed_raw(self):
        artifact = self.mapping["mapped_artifact"]
        selected = self.mapping["coverage_and_omissions"]["selected"]
        identities = [row["identity"] for row in self.records.values()]
        self.assertEqual(hashlib.sha256(self.raw).hexdigest(), artifact["sha256"])
        self.assertEqual(len(identities), artifact["record_count"])
        self.assertEqual(Counter(row["model"] for row in identities), selected["models"])
        self.assertEqual(Counter(row["market"] for row in identities),
                         {market: selected[market] for market in ("AT", "DE")})

    def test_candidate_links_match_a11_tuples(self):
        try:
            from scripts.automotive_research_intake import canonical_tuple
            from scripts.catalog_quality import slugify
        except ModuleNotFoundError as error:
            if error.name != "jsonschema":
                raise
            self.skipTest("jsonschema is unavailable")

        by_key = defaultdict(set)
        keys = {}
        for record_id, row in self.records.items():
            identity = row["identity"]
            variant = slugify(f"{identity['trim']} {identity['powertrain_name']}")
            keys[record_id] = canonical_tuple({"identity": {**identity, "trim": None, "variant": variant}})
            by_key[keys[record_id]].add(record_id)

        report = self.mapping["collision_report"]
        actual = {frozenset(ids) for ids in by_key.values() if len(ids) > 1}
        declared = set()
        for group in report["groups"]:
            ids = group["record_ids"]
            self.assertEqual(keys[ids[0]] == keys[ids[1]], group["a11_key_collision"])
            for record_id, market in zip(ids, group["markets"], strict=True):
                entry = (group["a11_key_tuple"] if group["a11_key_collision"]
                         else group["a11_key_tuples_by_market"][market])
                self.assertEqual(keys[record_id], (
                    slugify(entry["make"]), slugify(entry["model"]), slugify(entry["generation"]),
                    entry["variant_synth"], entry["model_year"],
                ))
            if group["a11_key_collision"]:
                declared.add(frozenset(ids))
        self.assertEqual(declared, actual)
        self.assertEqual(report["duplicate_tuple_count"], len(actual))

    def test_charging_overrides_cover_at_source_mismatches_and_de_hev(self):
        cross_market = set()
        for record_id, record in self.records.items():
            charging = record["powertrain"]["charging"] or {}
            sources = record["provenance"]["field_provenance"]["powertrain"]["source_ids"]
            if "DE-RAFALE-PAGE" in charging.get("charging_note", "") and "DE-RAFALE-PAGE" not in sources:
                cross_market.add(record_id)
        at = self.corrections["B003-C07"]
        self.assertEqual(cross_market, set(at["record_ids"]))
        self.assertEqual(at["overrides"], {"powertrain.charging.ac_onboard_kw": None})

        de = self.corrections["B003-C08"]
        record = self.records["rafale-de-techno-full-hybrid-200"]
        self.assertEqual(de["record_ids"], [record["record_id"]])
        self.assertEqual(record["powertrain"]["charging"]["ac_onboard_kw"], 7)
        self.assertEqual(de["overrides"], {"powertrain.charging": None})

    def test_future_prices_have_unconfirmed_source_columns(self):
        correction = self.corrections["B003-C09"]
        pricing = {key: row["pricing"] for key, row in self.records.items() if row["pricing"]["future_price"]}
        self.assertEqual(set(pricing), set(correction["record_ids"]))
        self.assertEqual(correction["evidence_status"], "AUTHOR_REPORTED_SOURCE_COLUMN_UNCONFIRMED")
        for record_id, prices in pricing.items():
            with self.subTest(record_id=record_id):
                excerpt = prices["supporting_excerpt"]
                net_text, rate = re.search(r"netto ([\d.,]+) EUR / NoVA (\d+)%", excerpt).groups()
                net = Decimal(net_text.replace(".", "").replace(",", "."))
                gross = Decimal(str(prices["value_eur"]))
                future = Decimal(str(prices["future_price"][0]["value_eur"]))
                self.assertNotIn("2027", excerpt)
                reconstructed = net * (Decimal("1.20") + Decimal(rate) / 100) - 350
                self.assertEqual(reconstructed.quantize(Decimal("0.01")), gross)
                self.assertEqual((gross + net / 100).quantize(Decimal("0.01")), future)

    def test_peak_power_rpm_is_excluded_from_torque_rpm(self):
        correction = self.corrections["B003-C10"]
        expected = {key for key, row in self.records.items() if row["identity"]["model"] in ("Megane", "Scenic")}
        self.assertEqual(set(correction["record_ids"]), expected)
        self.assertEqual(correction["overrides"], {"powertrain.electric_motor.torque_rpm_range": None})
        for record_id in expected:
            record = self.records[record_id]
            section = record["provenance"]["field_provenance"]["powertrain"]["section"]
            rpm = record["powertrain"]["electric_motor"]["torque_rpm_range"]
            self.assertIn(f"Spitzenleistung 160 kW (218 PS) bei {rpm}/min", section.replace(".", ""))

    def test_battery_note_is_present_and_only_module_count_is_pending(self):
        correction = self.corrections["B003-C11"]
        record = self.records["r4-at-evolution-electric-120"]
        field = "powertrain.battery_note"
        self.assertEqual(correction["record_ids"], [record["record_id"]])
        self.assertEqual(correction["disregard_missing_fields"], [field])
        self.assertTrue(record["powertrain"]["battery_note"])
        missing_reason = next(row["missing_reason"] for row in record["missing_fields"] if row["field"] == field)
        self.assertIn("Modulanzahl", missing_reason)


if __name__ == "__main__":
    unittest.main()
