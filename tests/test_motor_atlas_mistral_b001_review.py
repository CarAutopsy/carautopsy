"""Offline consistency checks for the B001 review corrections."""

import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PREFIX = "data/research/motor_atlas_mistral_b001_"
DE_DUSTER = "duster-de-hybrid-155-journey"
DE_BIGSTER = "bigster-de-mild-hybrid-140-essential"
AT_BIGSTER = "bigster-at-hybrid-155-journey"
AT_JOGGER = "jogger-at-tce-110-expression-7-sitzer"
DE_SANDERO = "sandero-stepway-de-hybrid-155-extreme"
AT_SANDERO = "sandero-at-hybrid-155-stepway-extreme"


def load_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def corrections(addendum):
    return {entry["correction_id"]: entry for entry in addendum["corrections"]}


class B001ReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mapping = load_json(PREFIX + "a11_mapping_v3.json")
        context = cls.mapping["review_context"]
        r1, r2 = context["prior_addenda"]
        cls.r1 = corrections(load_json(r1))
        cls.r2 = corrections(load_json(r2))
        cls.r3 = load_json(context["corrections_addendum"])
        cls.r4 = load_json(context["follow_up_addendum"])
        cls.raw = {
            record["record_id"]: record
            for record in load_json(cls.r4["reviewed_artifact"]["file"])
        }

    def test_numeric_curb_mass_requires_norm_and_scalar(self):
        defined = set()
        eligible = set()
        for record_id, record in self.raw.items():
            mass = record["mass_measurements"]
            norm = {"AT": "2007/46/EG", "DE": "92/21/EWG"}[record["identity"]["market"]]
            if norm in (mass["curb_weight_definition"] or ""):
                defined.add(record_id)
                if type(mass["curb_weight_kg"]) in (int, float) and not mass.get("curb_weight_range_kg"):
                    eligible.add(record_id)

        self.assertEqual(self.raw.keys() - defined, {DE_DUSTER})
        self.assertEqual(self.raw.keys() - eligible, {DE_DUSTER, AT_JOGGER})
        self.assertEqual(self.raw[AT_JOGGER]["mass_measurements"]["curb_weight_range_kg"], [1304, 1317])
        self.assertEqual(corrections(self.r3)["B001-C08-R3"]["counts"], {
            "norm_referenced_curb_mass_definitions": len(defined),
            "numeric_a11_curb_masses": len(eligible),
        })

    def test_price_reread_count_matches_documented_bindings(self):
        prices = {record_id: record["pricing"]["value_eur"] for record_id, record in self.raw.items()}
        non_null = {record_id for record_id, price in prices.items() if price is not None}
        reread = set()
        for entry in self.r2["B001-C03-R2"]["evidence"]["bindings"]:
            record_id = entry["record_id"]
            match = re.search(r"Matches B001 pricing\.value_eur (\d+)", entry["binding"])
            if prices[record_id] is not None:
                self.assertIsNotNone(match, record_id)
                self.assertEqual(int(match[1]), prices[record_id])
                self.assertIn(self.raw[record_id]["provenance"]["field_provenance"]["pricing"]["source_ids"][0],
                              entry["binding"])
                reread.add(record_id)
            else:
                self.assertIsNone(match)

        c05 = self.r1["B001-C05"]
        for record_id, variant in (
            ("duster-at-mild-hybrid-140-expression", "Expression Mild Hybrid 140"),
            ("duster-at-hybrid-150-4x4-expression", "Expression Hybrid 150 4x4"),
        ):
            match = re.search(rf"{variant} ([\d.]+),00", c05["finding"])
            self.assertIsNotNone(match, record_id)
            self.assertIn(record_id, c05["record_ids"])
            self.assertEqual(int(match[1].replace(".", "")), prices[record_id])
            reread.add(record_id)

        self.assertEqual(non_null - reread, {DE_BIGSTER, AT_JOGGER})
        self.assertEqual(prices.keys() - non_null, {DE_SANDERO})
        self.assertEqual(corrections(self.r3)["B001-C07-R3"]["counts"], {
            "non_null_prices": len(non_null),
            "author_reported_matching_price_rereads": len(reread),
            "null_prices": len(prices) - len(non_null),
        })

    def test_bigster_system_output_uses_its_own_document(self):
        record = self.raw[DE_BIGSTER]
        self.assertEqual(record["powertrain"]["system_power_kW"], 103)
        provenance = record["provenance"]["field_provenance"]["powertrain"]
        caveat = next(c for c in self.r2["B001-C01-R2"]["caveats"] if "DE Bigster" in c)
        self.assertIn(f'{provenance["source_ids"][0]} {provenance["section"]}', caveat)
        self.assertNotIn("DE-DUSTER-PL", caveat)

    def test_cross_market_rpm_is_null_in_downstream_mapping(self):
        correction = corrections(self.r4)["B001-C10-R4"]
        self.assertEqual(correction["record_ids"], [AT_BIGSTER])
        override = correction["mapping_override"]
        path = "powertrain.combustion_engine.power_rpm_range"
        self.assertEqual(override, {"path": path, "value": None})
        self.assertEqual(self.raw[AT_BIGSTER]["powertrain"]["combustion_engine"]["power_rpm_range"], "5300-5750")
        self.assertIsNone(self.raw[AT_SANDERO]["powertrain"]["combustion_engine"]["power_rpm_range"])
        self.assertIn(correction["correction_id"], self.mapping["not_representable_in_a11"]["policy"])

    def test_effective_pricing_provenance_resolves_within_each_record(self):
        correction = corrections(self.r4)["B001-C11-R4"]
        self.assertEqual(correction["record_ids"], [DE_SANDERO])
        override = correction["mapping_override"]
        self.assertEqual(override["path"], "provenance.field_provenance.pricing")
        self.assertEqual(override["value"]["source_ids"], ["DE-SANDERO-STEPWAY-PL"])
        self.assertNotIn("AT-SANDERO-PL", override["value"]["section"])
        self.assertIsNone(self.raw[DE_SANDERO]["pricing"]["value_eur"])

        for record_id, record in self.raw.items():
            provenance = record["provenance"]
            pricing = provenance["field_provenance"]["pricing"]
            if record_id in correction["record_ids"]:
                pricing = override["value"]
            sources = {source["source_id"]: source for source in provenance["sources"]}
            for source_id in pricing["source_ids"]:
                with self.subTest(record_id=record_id, source_id=source_id):
                    self.assertIn(source_id, sources)
                    self.assertTrue(sources[source_id]["url"])
                    self.assertTrue(sources[source_id]["license_terms"])
                    self.assertTrue(provenance["retrieved_at"])

        transform = next(field["transform"] for field in self.mapping["field_mapping"]
                         if field["a11_field"].startswith("price.provenance.source_id"))
        self.assertIn(correction["correction_id"], transform)

    def test_sandero_link_is_candidate_with_separate_market_records(self):
        linked = self.mapping["linked_observations"]
        group, = linked["groups"]
        self.assertEqual(group["group_id"], "B001-LINK-01")
        self.assertEqual(group["status"], "CANDIDATE")
        self.assertEqual(set(group["record_ids"]), {DE_SANDERO, AT_SANDERO})
        for record_id, market in zip(group["record_ids"], group["markets"], strict=True):
            identity = self.raw[record_id]["identity"]
            self.assertEqual(identity["market"], market)
            self.assertIn(f"'{identity['trim']}'", group["note"])
            self.assertIn(f"'{identity['generation']}'", group["note"])
        self.assertIn("candidate", linked["summary"])
        self.assertIn("unresolved", group["note"])
        self.assertIn("candidate", self.mapping["duplicate_check_mapping"]["consequence"])
