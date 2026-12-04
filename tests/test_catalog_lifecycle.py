"""Offline tests for deterministic, non-mutating catalog lifecycle planning."""
from __future__ import annotations

import copy
import json
import shutil
import socket
import sys
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts import catalog_lifecycle as lifecycle  # noqa: E402
from scripts import catalog_quality as quality  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures" / "catalog_lifecycle"
EVAL_TIME = "2026-12-03T12:00:00Z"


def load(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def quality_refresh_plan(records: list[dict]) -> list[dict]:
    """Build the existing catalog_quality refresh_plan for the fixtures."""
    now = datetime.fromisoformat(EVAL_TIME.replace("Z", "+00:00"))
    coverages, confidences, freshness = {}, {}, {}
    for record in records:
        variant_id = record["variant_id"]
        identity = quality.normalize_identity(record, variant_id)
        coverages[variant_id] = quality.coverage(record, identity)
        confidences[variant_id] = quality.confidence_tier(record)
        details, _ = quality.source_freshness(
            record, now, quality.DEFAULT_MAX_SOURCE_AGE_DAYS, variant_id
        )
        freshness[variant_id] = details
    return quality.refresh_plan(coverages, confidences, freshness)


class CatalogLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.records = load("catalog_records.json")
        self.changes = load("changes.json")

    def plan(self, **kwargs):
        return lifecycle.build_lifecycle_plan(
            self.records, self.changes, evaluation_time=EVAL_TIME, **kwargs
        )

    def change(self, plan: dict, change_id: str) -> dict:
        return next(item for item in plan["changes"] if item["change_id"] == change_id)

    def test_fixture_plan_is_deterministic(self):
        first = self.plan()
        second = self.plan()
        reordered = lifecycle.build_lifecycle_plan(
            list(reversed(self.records)), list(reversed(self.changes)), evaluation_time=EVAL_TIME
        )

        self.assertEqual(first, second)
        self.assertEqual(first, reordered)
        self.assertEqual(first["plan_sha256"], second["plan_sha256"])
        self.assertEqual(first["change_count"], 5)

    def test_all_change_types_have_dates_evidence_and_offline_flags(self):
        plan = self.plan()
        types = {item["change_type"] for item in plan["changes"]}

        self.assertEqual(types, set(lifecycle.CHANGE_TYPES))
        self.assertEqual(plan["schema_version"], lifecycle.SCHEMA_VERSION)
        for entry in plan["changes"]:
            with self.subTest(change_id=entry["change_id"]):
                self.assertRegex(entry["effective_date"], r"^\d{4}-\d{2}-\d{2}$")
                self.assertTrue(entry["evidence"])
                self.assertTrue(entry["affected_variant_ids"])
                self.assertTrue(all(ref["url"].startswith("https://") for ref in entry["evidence"]))
                self.assertFalse(entry["record_mutation"])
                self.assertFalse(entry["refresh_enabled"])
                self.assertFalse(entry["network_permitted"])
                self.assertFalse(entry["scheduling_enabled"])
                self.assertTrue(set(entry["refresh_priorities"]).issubset(entry["affected_variant_ids"]))

    def test_existing_refresh_plan_is_integrated_not_replaced(self):
        expected = quality_refresh_plan(self.records)
        plan = lifecycle.build_lifecycle_plan(
            self.records, self.changes, refresh_plan_entries=expected
        )

        self.assertTrue(expected)
        self.assertEqual(plan["refresh_plan"], expected)
        for entry in plan["refresh_plan"]:
            self.assertFalse(entry["refresh_enabled"])
            self.assertFalse(entry["network_permitted"])
        priced = self.change(plan, "A13-PRICE-005")
        priorities = {
            variant_id: entry["priority"]
            for entry in expected for variant_id in [entry["variant_id"]]
        }
        self.assertEqual(priced["refresh_priorities"], {
            variant_id: priorities[variant_id]
            for variant_id in priced["affected_variant_ids"]
        })

    def test_inputs_and_catalog_files_are_never_mutated(self):
        records_before = copy.deepcopy(self.records)
        changes_before = copy.deepcopy(self.changes)
        plan = self.plan()

        self.assertEqual(self.records, records_before)
        self.assertEqual(self.changes, changes_before)
        self.assertEqual(plan["catalog_mutations"], 0)
        self.assertEqual(plan["record_writes"], 0)
        self.assertEqual(plan["history_mutations"], 0)
        self.assertTrue(plan["immutable_history_preserved"])
        self.assertFalse(plan["refresh_execution_enabled"])
        self.assertFalse(plan["network_permitted"])
        self.assertFalse(plan["scheduling_enabled"])
        self.assertEqual(plan["gates"], dict(quality.GATES))

        tmp = ROOT / "tests" / "fixtures" / "_catalog_lifecycle_tmp"
        if tmp.exists():
            shutil.rmtree(tmp)
        tmp.mkdir(parents=True)
        try:
            paths = []
            for index, record in enumerate(self.records):
                path = tmp / f"variant-{index}.json"
                path.write_text(json.dumps(record, indent=2), encoding="utf-8")
                paths.append(path)
            before = {path.name: path.read_bytes() for path in paths}
            names_before = sorted(item.name for item in tmp.glob("*"))
            lifecycle.build_lifecycle_plan(
                [json.loads(path.read_text(encoding="utf-8")) for path in paths],
                self.changes,
                refresh_plan_entries=quality_refresh_plan(self.records),
            )
            self.assertEqual({path.name: path.read_bytes() for path in paths}, before)
            self.assertEqual(sorted(item.name for item in tmp.glob("*")), names_before)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_discontinued_is_plan_metadata_only(self):
        plan = self.plan()
        entry = self.change(plan, "A13-DIS-003")
        record = next(
            item for item in self.records if item["variant_id"] == "vw.tiguan.2026.tdi-150"
        )

        self.assertEqual(entry["change_type"], "discontinued")
        self.assertEqual(entry["production_end"], "2027-06-30")
        self.assertEqual(entry["model_year_to"], 2027)
        self.assertEqual(entry["affected_variant_ids"], ["vw.tiguan.2026.tdi-150"])
        self.assertNotIn("status", entry)
        self.assertEqual(record["status"], "current")

    def test_price_change_keeps_effective_date_and_price_tier_evidence(self):
        plan = self.plan()
        entry = self.change(plan, "A13-PRICE-005")
        price = entry["price"]

        self.assertEqual(price["effective_date"], "2027-04-01")
        self.assertEqual(price["price_tier"], "verified")
        self.assertEqual(price["previous_price_tier"], "verified")
        self.assertEqual(price["promotion_guard"], "pass")
        self.assertEqual(price["price_source_date"], "2026-11-30")
        self.assertEqual(price["price_value"], 39990.0)
        self.assertIn(price["price_source_url"], {ref["url"] for ref in entry["evidence"]})
        self.assertTrue(price["review_required"])
        self.assertEqual(
            lifecycle._digest({record["variant_id"]: record for record in self.records}),
            plan["catalog_sha256"],
        )

    def test_facelift_and_correction_use_new_immutable_variant_ids(self):
        plan = self.plan()
        existing = {record["variant_id"] for record in self.records}
        facelift = self.change(plan, "A13-FL-002")
        correction = self.change(plan, "A13-SPEC-004")

        self.assertFalse(set(facelift["new_variant_ids"]) & existing)
        self.assertEqual(facelift["predecessor_variant_ids"], ["tesla.model-3.highland.rwd-60"])
        self.assertEqual(facelift["facelift_phase"], "Highland-FL")
        self.assertFalse(set(correction["new_variant_ids"]) & existing)
        self.assertEqual(correction["predecessor_variant_ids"], ["vw.tiguan.2026.tdi-150"])
        self.assertEqual(correction["fields"], {"performance.power_w": 110000})

    def test_unknown_and_missing_fields_fail_closed(self):
        def with_change(target_id: str, **updates):
            changes = copy.deepcopy(self.changes)
            target = next(item for item in changes if item["change_id"] == target_id)
            target.update(updates)
            return changes

        def expect_error(label: str, records=None, changes=None, **kwargs):
            kwargs.setdefault("evaluation_time", EVAL_TIME)
            with self.subTest(case=label):
                with self.assertRaises(lifecycle.LifecycleError):
                    lifecycle.build_lifecycle_plan(
                        self.records if records is None else records,
                        self.changes if changes is None else changes,
                        **kwargs,
                    )

        expect_error("unknown change_type", changes=with_change(
            "A13-NEW-001", change_type="recall"
        ))
        expect_error("missing effective_date", changes=[
            {k: v for k, v in item.items() if k != "effective_date"}
            for item in with_change("A13-NEW-001")
        ])
        expect_error("unknown change field", changes=with_change("A13-NEW-001", note="guess"))
        expect_error("unknown evidence field", changes=with_change(
            "A13-NEW-001", evidence=[{
                "source_id": "s", "url": "https://example.invalid/s", "retrieved": "2026-12-01",
                "confidence": "official",
            }]
        ))
        expect_error("missing evidence url", changes=with_change(
            "A13-NEW-001", evidence=[{"source_id": "s", "retrieved": "2026-12-01"}]
        ))
        expect_error("non-http evidence", changes=with_change(
            "A13-NEW-001", evidence=[{
                "source_id": "s", "url": "ftp://example.invalid/s", "retrieved": "2026-12-01",
            }]
        ))
        expect_error("impossible date", changes=with_change("A13-NEW-001", effective_date="2027-02-30"))
        expect_error("duplicate variant IDs", changes=with_change(
            "A13-NEW-001", variant_ids=["a.new", "a.new"]
        ))
        expect_error("duplicate change_id", changes=with_change("A13-NEW-001", change_id="A13-FL-002"))
        expect_error("new_model collides with catalog", changes=with_change(
            "A13-NEW-001", variant_ids=["tesla.model-3.highland.rwd-60"]
        ))
        expect_error("unknown predecessor", changes=with_change(
            "A13-FL-002", predecessor_variant_ids=["does.not.exist"]
        ))
        expect_error("facelift overwrites record", changes=with_change(
            "A13-FL-002", variant_ids=["tesla.model-3.highland.rwd-60"]
        ))
        expect_error("unknown discontinued variant", changes=with_change(
            "A13-DIS-003", variant_ids=["does.not.exist"]
        ))
        expect_error("production end before effective date", changes=with_change(
            "A13-DIS-003", production_end="2027-01-01"
        ))
        expect_error("null specification value", changes=with_change(
            "A13-SPEC-004", fields={"performance.power_w": None}
        ))
        expect_error("invalid specification path", changes=with_change(
            "A13-SPEC-004", fields={"unknown": 1}
        ))
        expect_error("forbidden price promotion", changes=with_change(
            "A13-PRICE-005", previous_price_tier="approximate"
        ))
        expect_error("unknown price field", changes=with_change(
            "A13-PRICE-005", price=dict(self.changes[-1]["price"], invented=1)
        ))
        expect_error("price evidence mismatch", changes=with_change(
            "A13-PRICE-005", price=dict(
                self.changes[-1]["price"], price_source_url="https://example.invalid/other"
            )
        ))
        expect_error("record without variant_id", records=[
            {k: v for k, v in record.items() if k != "variant_id"} for record in self.records
        ])
        expect_error("duplicate catalog variant_id", records=self.records + [self.records[0]])
        expect_error("missing evaluation time", **{"evaluation_time": None})

        enabled = quality_refresh_plan(self.records)
        enabled[0]["refresh_enabled"] = True
        with self.subTest(case="enabled refresh plan rejected"):
            with self.assertRaises(lifecycle.LifecycleError):
                lifecycle.build_lifecycle_plan(
                    self.records, self.changes, refresh_plan_entries=enabled
                )

    def test_no_network_or_provider_calls(self):
        def forbidden(*_args, **_kwargs):
            raise AssertionError("network or provider call attempted")

        with patch.object(socket, "socket", forbidden), patch("requests.get", forbidden), \
                patch("requests.post", forbidden):
            plan = self.plan()

        self.assertEqual(plan["network_calls"], 0)
        self.assertEqual(plan["provider_calls"], 0)


if __name__ == "__main__":
    unittest.main()
