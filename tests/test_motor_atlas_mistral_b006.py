"""Offline regression checks for the B006 research batch and its overlays."""

import hashlib
import json
import unittest
from collections import Counter, defaultdict
from pathlib import Path


RESEARCH = Path(__file__).resolve().parents[1] / "data" / "research"
PREFIX = "motor_atlas_mistral_b006"


class TestMotorAtlasMistralB006(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Digests and byte counts describe the repository's LF files.
        raw_path = RESEARCH / f"{PREFIX}_20261203.json"
        cls.raw_bytes = raw_path.read_bytes().replace(b"\r\n", b"\n")
        cls.addendum_bytes = (
            RESEARCH / f"{PREFIX}_correction_addendum_20261203.json"
        ).read_bytes().replace(b"\r\n", b"\n")
        cls.records = {row["record_id"]: row for row in json.loads(cls.raw_bytes)}
        cls.mappings = [
            json.loads((RESEARCH / f"{PREFIX}_a11_mapping_v{version}.json").read_bytes())
            for version in (1, 2)
        ]
        cls.addendum = json.loads(cls.addendum_bytes)
        cls.corrections = {item["correction_id"]: item for item in cls.addendum["corrections"]}

    def test_artifact_integrity(self):
        raw_digest = hashlib.sha256(self.raw_bytes).hexdigest()
        self.assertEqual(len(json.loads(self.raw_bytes)), len(self.records))
        for mapping in self.mappings:
            results = mapping["validation_results"]
            self.assertEqual(results["record_count"], len(self.records))
            self.assertEqual(results["json_bytes"], len(self.raw_bytes))
            self.assertEqual(results["sha256"], raw_digest)
        results = self.mappings[1]["validation_results"]
        self.assertEqual(
            results["correction_addendum_sha256"], hashlib.sha256(self.addendum_bytes).hexdigest()
        )
        self.assertTrue(self.addendum["preserves_raw"])
        self.assertEqual(self.addendum["base_dataset_sha256"], raw_digest)
        self.assertEqual(self.addendum["self_check"]["base_dataset_sha256"], raw_digest)
        self.assertEqual(len(self.addendum["corrections"]), len(self.corrections))
        self.assertEqual(results["corrections_count"], len(self.corrections))
        self.assertEqual(self.addendum["self_check"]["corrections_count"], len(self.corrections))

    def test_collision_ledger_covers_every_repeated_a11_key(self):
        by_key = defaultdict(set)
        for record_id, row in self.records.items():
            identity = row["identity"]
            key = tuple(identity[field] for field in ("make", "model", "generation", "trim", "model_year"))
            by_key[key].add(record_id)
        expected = Counter(frozenset(ids) for ids in by_key.values() if len(ids) > 1)

        for mapping in self.mappings:
            with self.subTest(mapping=mapping["mapping_id"]):
                groups = mapping["collision_report"]["groups"]
                actual = Counter(
                    frozenset(group["record_ids"]) for group in groups
                    if group["group_id"] != "B006-COLL-04"
                    and group["status"] == "CANDIDATE_IDENTITY_LINK_PENDING_EVIDENCE"
                )
                self.assertEqual(actual, expected)

    def test_reference_counts_and_conflict_coverage(self):
        raw_conflicts = [conflict for row in self.records.values() for conflict in row["conflicts"]]
        self.assertEqual(len(raw_conflicts), 9)
        self.assertEqual(len({conflict["conflict_id"] for conflict in raw_conflicts}), 4)
        self.assertTrue(all("record_id" not in conflict for conflict in raw_conflicts))

        groups = self.mappings[1]["collision_report"]["groups"]
        collision_refs = [record_id for group in groups for record_id in group["record_ids"]]
        overlay_refs = []
        overlay_conflicts = {}
        for item in self.corrections.values():
            refs = item["record_ids"]
            if refs != ["ALL_B006_RECORDS"]:
                overlay_refs.extend(refs)
            conflict = item["correction"].get("new_conflict")
            if conflict:
                overlay_conflicts[conflict["conflict_id"]] = (refs, conflict["status"])
        self.assertEqual(len(collision_refs), 39)
        self.assertEqual(len(overlay_refs), 14)
        self.assertLessEqual(set(collision_refs + overlay_refs), self.records.keys())
        self.assertEqual(len(overlay_conflicts), 3)
        summary = self.mappings[1]["validation_results"]["conflict_reference_check"]
        self.assertIn("39 explizite Record-ID-Referenzen in Kollisionsgruppen und 14 im Addendum", summary)
        self.assertIn("4 Konflikt-IDs an 9 Konfliktobjekten", summary)
        self.assertEqual(
            overlay_conflicts["B006-CONFLICT-MOKKA-GSE-BATTERY-BASIS"],
            (["opel-mokka-de-gse-281"], "OPEN"),
        )
        for record_id, row in self.records.items():
            if "siehe conflicts" in (row["powertrain"]["battery_note"] or ""):
                self.assertTrue(
                    row["conflicts"] or any(record_id in refs for refs, _ in overlay_conflicts.values()),
                    record_id,
                )

    def test_seven_seat_mass_conflict_preserves_both_configurations(self):
        overlay = self.corrections["B006-CORR-10"]
        self.assertEqual(
            set(overlay["record_ids"]),
            {"opel-frontera-de-1-2-di-turbo-100-start", "opel-frontera-de-1-2-di-turbo-100-ultimate"},
        )
        conflict = overlay["correction"]["new_conflict"]
        self.assertEqual(conflict["conflict_id"], "B006-CONFLICT-FRONTERA-7SEAT-MASS")
        self.assertEqual(conflict["status"], "OPEN")
        self.assertIn("1.890 kg", conflict["description"])
        self.assertIn("1.980 kg", conflict["description"])
        for record_id in overlay["record_ids"]:
            mass = self.records[record_id]["mass_measurements"]
            self.assertEqual(mass["measurement_note"], overlay["original_observation_preserved"]["measurement_note"])
            self.assertEqual(mass["curb_weight_kg"] + mass["payload_kg"], mass["gross_vehicle_weight_kg"])

    def test_power_arithmetic_overlays_preserve_raw_observations(self):
        astra = self.corrections["B006-CORR-08"]
        self.assertEqual(
            set(astra["record_ids"]),
            {"opel-astra-de-plug-in-hybrid-196-edition", "opel-astra-sports-tourer-de-plug-in-hybrid-196-edition"},
        )
        for record_id in astra["record_ids"]:
            powertrain = self.records[record_id]["powertrain"]
            note = powertrain["system_power_note"]
            component_sum = powertrain["combustion_engine"]["power_kW"] + powertrain["electric_motor"]["power_kW"]
            self.assertEqual(note, astra["original_observation_preserved"]["system_power_note"])
            self.assertEqual(astra["correction"]["to"], note.replace("(206 kW)", f"({component_sum} kW)"))
            self.assertEqual(powertrain["system_power_kW"], 144)

        frontera = self.corrections["B006-CORR-02"]
        for record_id in frontera["record_ids"]:
            motor = self.records[record_id]["powertrain"]["electric_motor"]
            ps = motor["continuous_power_30min_ps"]
            self.assertEqual((motor["continuous_power_30min_kW"], ps), (53, 77))
            converted = f"{ps * 0.7355:.2f}".replace(".", ",")
            self.assertIn(f"{converted} kW", frontera["correction"]["new_conflict"]["description"])

    def test_order_code_and_price_scope_match_raw(self):
        self.assertTrue(all(row["identity"]["order_code"] is None for row in self.records.values()))
        for mapping in self.mappings:
            fields = {item["research_field"]: item for item in mapping["field_mapping"]}
            self.assertEqual(fields["identity.order_code"]["a11_value"], "null")
            omissions = next(
                item["detail"] for item in mapping["missing_field_report"]
                if item["topic"] == "Nicht erfasste Preisspalten (Scope)"
            )
            for record_id, omitted_id, raw_note, mapped_amount in (
                ("opel-grandland-de-plug-in-hybrid-225-ultimate", "opel-grandland-de-plug-in-hybrid-225-start",
                 "START 42650", "42.650 EUR"),
                ("opel-frontera-de-electric-113-extended-edition", "opel-frontera-de-electric-113-extended-ultimate",
                 "ULTIMATE 36040", "36.040 EUR"),
            ):
                self.assertIn(raw_note, self.records[record_id]["pricing"]["price_note"])
                self.assertNotIn(omitted_id, self.records)
                self.assertIn(mapped_amount, omissions)

    def test_v2_classifications_agree_with_overlays(self):
        mapping = self.mappings[1]
        similarity = next(
            group for group in mapping["collision_report"]["groups"] if group["group_id"] == "B006-COLL-04"
        )
        status = "TECHNICAL_SIMILARITY_UNVERIFIED"
        self.assertEqual(similarity["status"], status)
        self.assertIn(f"B006-COLL-04 als {status}", " ".join(mapping["review_context"]["carries_forward"]))

        price_rule = next(
            item for item in mapping["field_mapping"] if item["research_field"] == "pricing.value_eur (DE)"
        )
        price_overlay = self.corrections["B006-CORR-01"]["correction"]["to"]
        self.assertEqual(price_overlay["precision"], "candidate_row_order")
        self.assertIs(price_overlay["is_exact_price"], False)
        self.assertIn("candidate_row_order, is_exact_price false", price_rule["rule"])
