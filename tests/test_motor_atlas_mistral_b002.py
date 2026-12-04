"""Verify the B002 review corrections against the immutable research records."""

import json
import re
import unittest
from collections import defaultdict
from pathlib import Path


RESEARCH = Path(__file__).resolve().parents[1] / "data" / "research"


def load_b002(suffix):
    return json.loads(
        (RESEARCH / f"motor_atlas_mistral_b002_{suffix}.json").read_text(
            encoding="utf-8"
        )
    )


class B002ReviewCorrectionsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = {row["record_id"]: row for row in load_b002("20261203")}
        cls.mapping = load_b002("a11_mapping_v4")
        cls.corrections = {
            entry["correction_id"]: entry
            for entry in load_b002("review_corrections_r3_20261204")["corrections"]
        }

    def test_collision_report_covers_all_synthesized_identity_collisions(self):
        groups = defaultdict(list)
        market_keys = set()
        for record_id, record in self.records.items():
            identity = record["identity"]
            variant = f"{identity['trim']} {identity['powertrain_name']}"
            variant_slug = re.sub(r"[^a-z0-9]+", "-", variant.casefold()).strip("-")
            key = (
                identity["make"],
                identity["model"],
                identity["generation"],
                variant_slug,
                identity["model_year"],
            )
            groups[key].append(record_id)
            market_keys.add((*key, identity["market"]))
        self.assertEqual(len(market_keys), 25)
        expected = {key: set(ids) for key, ids in groups.items() if len(ids) > 1}
        self.assertEqual(len(expected), 6)

        reported = self.mapping["collision_report"]["groups"]
        self.assertEqual(len(reported), len(expected))
        actual = {}
        for group in reported:
            parts = group["a11_key_tuple"]
            key = tuple(
                parts[field]
                for field in ("make", "model", "generation", "variant_synth", "model_year")
            )
            actual[key] = set(group["record_ids"])
            self.assertEqual(group["status"], "CANDIDATE_IDENTITY_LINK_PENDING_EVIDENCE")
            self.assertEqual(
                set(group["markets"]),
                {self.records[record_id]["identity"]["market"] for record_id in actual[key]},
            )
        self.assertEqual(actual, expected)
        affected = self.corrections["B002-C09"]["record_ids"]
        self.assertEqual(len(affected), 12)
        self.assertEqual(set(affected), set().union(*expected.values()))

    def test_trim_group_counts_distinguish_market_scope(self):
        market_free = defaultdict(set)
        market_scoped = defaultdict(set)
        for record in self.records.values():
            identity = record["identity"]
            key = tuple(identity[field] for field in ("make", "model", "generation", "trim"))
            market_free[key].add(identity["powertrain_name"])
            market_scoped[(*key, identity["market"])].add(identity["powertrain_name"])
        self.assertEqual((len(market_free), sum(len(p) > 1 for p in market_free.values())), (12, 4))
        self.assertEqual((len(market_scoped), sum(len(p) > 1 for p in market_scoped.values())), (19, 5))

    def test_spring_journey_correction_keeps_only_the_acceleration_difference(self):
        at = self.records["spring-at-journey-electric-80"]
        de = self.records["spring-de-journey-electric-80"]
        self.assertEqual((de["wltp"]["range_km"], at["wltp"]["range_km"]), (250, 250))
        replacement = self.corrections["B002-C11"]["replacement"]
        for field, market, record in (("value_a", "DE", de), ("value_b", "AT", at)):
            seconds = record["powertrain"]["acceleration_0_50_kmh_s"]
            self.assertEqual(replacement[field], f"{market}: {seconds} s ({market}-SPRING-PL)")

    def test_pricing_corrections_match_the_extracted_fields(self):
        clio = self.records["clio-at-esprit-alpine-full-hybrid-160"]
        self.assertIsNone(clio["pricing"]["future_price"]["price_net_eur"])
        self.assertIsNone(clio["pricing"]["future_price"]["price_gross_eur"])
        missing = {item["field"] for item in clio["missing_fields"]}
        missing.update(item["field"] for item in self.corrections["B002-C12"]["missing_fields_add"])
        self.assertTrue(
            {"pricing.future_price.price_net_eur", "pricing.future_price.price_gross_eur"}
            <= missing
        )
        captur = self.records["captur-at-evolution-tce-115"]
        self.assertNotIn("future_price", captur["pricing"])
        self.assertEqual(
            self.corrections["B002-C13"]["replacement"],
            "Preistabelle NoVA 2026, Datenstand 02.11.2026",
        )
