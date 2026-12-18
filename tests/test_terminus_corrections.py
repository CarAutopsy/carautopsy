"""B018 guardrail probes for the TERMINUS correction rule engine.

Disposable, synthetic fixtures: they pin the fail-closed and idempotent
behaviour of scripts/terminus_corrections.py, not vehicle data.
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from terminus_corrections import CorrectionError, apply_terminus_corrections  # noqa: E402


def base_cfg(cid="example.one.bev", **over):
    cfg = {"config_id": cid, "specs": {"electric_peak_power_kw": 150.0}, "notes": ["native"]}
    cfg.update(over)
    return cfg


def rules(*items):
    return {"schema_version": 1, "rules": list(items)}


PATCH = {
    "rule_id": "T-PATCH", "kind": "patch_config", "config_id": "example.one.bev",
    "set": {"specs": {"electric_peak_power_kw": 160.0}}, "unset": ["notes"],
    "expect": {"fields": {
        "specs": {"state": "present", "value": {"electric_peak_power_kw": 150.0}},
        "notes": {"state": "present", "value": ["native"]},
    }},
}
ADD = {"rule_id": "T-ADD", "kind": "add_config", "config_id": "example.new.bev",
       "config": base_cfg("example.new.bev"), "expect": {"presence": "absent", "fields": {}}}
REMOVE = {"rule_id": "T-REMOVE", "kind": "remove_config", "config_id": "example.old.bev",
          "expect": {"presence": "present", "fields": {}}}
ASSERT_PATCH = {
    "rule_id": "T-ASSERT", "kind": "patch_assertion", "config_id": "example.one.bev",
    "assertion_index": 1,
    "set": {"source_url": "https://example.test/doc.pdf", "basis": "OEM_TECHNICAL_DATA"},
    "unset": [],
    "expect": {"fields": {
        "source_url": {"state": "absent"},
        "basis": {"state": "present", "value": "WLTP"},
    }},
}


def assertions_cfg():
    return base_cfg(spec_assertions=[
        {"field": "wltp_range_km", "value": 400.0, "basis": "WLTP"},
        {"field": "wltp_consumption_kwh_100km", "value": 15.0, "basis": "WLTP"},
    ])


class CorrectionGuardrailProbes(unittest.TestCase):
    def run_rules(self, configs, doc):
        return apply_terminus_corrections(configs, doc)

    def test_probe01_missing_patch_target_fails_closed(self):
        with self.assertRaises(CorrectionError) as err:
            self.run_rules([base_cfg("other.bev")], rules(PATCH))
        self.assertIn("patch target missing", str(err.exception))

    def test_probe02_duplicate_addition_conflict(self):
        existing = base_cfg("example.new.bev", specs={"electric_peak_power_kw": 1.0})
        with self.assertRaises(CorrectionError) as err:
            self.run_rules([existing], rules(ADD))
        self.assertIn("duplicate addition conflict", str(err.exception))
        # Identical re-addition is an idempotent no-op.
        out, stats = self.run_rules([base_cfg("example.new.bev")], rules(ADD))
        self.assertEqual(stats["add_config_already_applied"], 1)

    def test_probe03_unexpected_existing_value_fails_closed(self):
        cfg = base_cfg()
        cfg["specs"]["electric_peak_power_kw"] = 999.0  # independently corrected upstream
        with self.assertRaises(CorrectionError) as err:
            self.run_rules([cfg], rules(PATCH))
        self.assertIn("unexpected existing value", str(err.exception))

    def test_probe04_unknown_removal_target_is_safe_noop(self):
        out, stats = self.run_rules([base_cfg()], rules(REMOVE))
        self.assertEqual([c["config_id"] for c in out], ["example.one.bev"])
        self.assertEqual(stats["remove_config_already_absent"], 1)
        # But a present target is removed exactly once.
        out, stats = self.run_rules([base_cfg(), base_cfg("example.old.bev")], rules(REMOVE))
        self.assertEqual(stats["remove_config"], 1)
        self.assertNotIn("example.old.bev", [c["config_id"] for c in out])

    def test_probe05_modified_source_row_fails_closed(self):
        cfg = base_cfg()
        cfg["notes"] = ["changed upstream"]
        with self.assertRaises(CorrectionError):
            self.run_rules([cfg], rules(PATCH))

    def test_probe06_reordered_input_is_deterministic(self):
        configs = [base_cfg(), base_cfg("example.old.bev"), base_cfg("zeta.bev")]
        doc = rules(ADD, PATCH, REMOVE)
        out_a, _ = self.run_rules(copy.deepcopy(configs), doc)
        out_b, _ = self.run_rules(list(reversed(copy.deepcopy(configs))), doc)
        key = lambda rows: sorted((c["config_id"], repr(sorted(c.items()))) for c in rows)
        self.assertEqual(key(out_a), key(out_b))

    def test_probe07_repeated_application_is_idempotent(self):
        doc = rules(ADD, PATCH, REMOVE)
        configs = [base_cfg(), base_cfg("example.old.bev")]
        once, _ = self.run_rules(copy.deepcopy(configs), doc)
        twice, stats = self.run_rules(copy.deepcopy(once), doc)
        self.assertEqual(once, twice)
        self.assertEqual(stats["add_config"], 0)
        self.assertEqual(stats["remove_config"], 0)

    def test_probe08_unexpected_canonical_identity_change_fails_closed(self):
        renamed = base_cfg("example.one-renamed.bev")
        with self.assertRaises(CorrectionError) as err:
            self.run_rules([renamed], rules(PATCH))
        self.assertIn("patch target missing", str(err.exception))

    def test_probe09_unexpected_statutory_price_market_source_changes_fail_closed(self):
        # A guarded patch rejects independently corrected upstream values in
        # every evidence dimension: statutory spec, price offer, market scope
        # and source reference.
        native = dict(base_cfg(specs={"electric_peak_power_kw": 150.0},
                               market_observations=[{"market": "AT", "price_value": 38000.0, "source_id": "s"}],
                               applicable_markets=["AT"], provenance=["sheet"]))
        desired = {"specs": {"electric_peak_power_kw": 160.0},
                   "market_observations": [{"market": "AT", "price_value": 39000.0, "source_id": "s"}],
                   "applicable_markets": ["AT", "DE"], "provenance": ["sheet", "extra"]}
        rule = {"rule_id": "T-MULTI", "kind": "patch_config", "config_id": "example.one.bev",
                "set": desired, "unset": [],
                "expect": {"fields": {k: {"state": "present", "value": native[k]} for k in desired}}}
        self.run_rules([native], rules(rule))  # baseline applies cleanly
        mutations = {
            "statutory_spec": lambda c: c["specs"].__setitem__("electric_peak_power_kw", 999.0),
            "price_offer": lambda c: c["market_observations"][0].__setitem__("price_value", 1.0),
            "market_scope": lambda c: c.__setitem__("applicable_markets", ["DE"]),
            "source_reference": lambda c: c.__setitem__("provenance", ["changed-source"]),
        }
        for name, mutate in mutations.items():
            cfg = copy.deepcopy(native)
            mutate(cfg)
            with self.subTest(dimension=name), self.assertRaises(CorrectionError):
                self.run_rules([cfg], rules(rule))

    def test_probe10_assertion_patch_targets_one_index_only(self):
        cfg = assertions_cfg()
        sibling = copy.deepcopy(cfg["spec_assertions"][0])
        out, stats = self.run_rules([cfg], rules(ASSERT_PATCH))
        rows = out[0]["spec_assertions"]
        self.assertEqual(rows[0], sibling)  # sibling assertion untouched
        self.assertEqual(rows[1]["source_url"], "https://example.test/doc.pdf")
        self.assertEqual(rows[1]["basis"], "OEM_TECHNICAL_DATA")
        self.assertEqual(stats["patch_assertion"], 1)
        # Idempotent: re-application is a no-op.
        out2, stats2 = self.run_rules(out, rules(ASSERT_PATCH))
        self.assertEqual(out2, out)
        self.assertEqual(stats2["patch_fields_already_applied"], 2)

    def test_probe11_assertion_patch_fails_closed(self):
        cfg = assertions_cfg()
        cfg["spec_assertions"][1]["basis"] = "ADAC_TEST"  # independent upstream change
        with self.assertRaises(CorrectionError):
            self.run_rules([cfg], rules(ASSERT_PATCH))
        cfg = assertions_cfg()
        cfg["spec_assertions"][1]["source_url"] = "https://other.test/doc.pdf"  # expected absent
        with self.assertRaises(CorrectionError):
            self.run_rules([cfg], rules(ASSERT_PATCH))
        with self.assertRaises(CorrectionError) as err:
            self.run_rules([assertions_cfg()], rules(dict(ASSERT_PATCH, assertion_index=9)))
        self.assertIn("assertion index out of range", str(err.exception))
        with self.assertRaises(CorrectionError) as err:
            self.run_rules([base_cfg("other.bev")], rules(ASSERT_PATCH))
        self.assertIn("assertion patch target config missing", str(err.exception))

    def test_probe12_at_eigengewicht_needs_statutory_source_and_contextual_locator(self):
        import json
        import re

        statutory = {"COC", "REGISTRATION", "STATUTORY", "AUTHORITY"}
        bare_number = re.compile(r"[-+]?\d+(?:[.,]\d+)?")

        def check(where, patch):
            self.assertIn(patch.get("source_kind"), statutory, where)
            self.assertNotEqual(patch.get("source_document_sha256_verified_in"), "TERMINUS-B023", where)
            locators = patch.get("source_locator") or []
            if isinstance(locators, dict):
                locators = [locators]
            for locator in locators:
                token = str(locator.get("token") or "")
                contextual = locator.get("offset") is not None or locator.get("snippet")
                self.assertFalse(bare_number.fullmatch(token) and not contextual,
                                 f"{where}: bare-number locator token {token!r}")

        inventory = json.loads((ROOT / "data/inventory/consolidated_vehicle_inventory.json").read_text(encoding="utf-8"))
        for cfg in inventory["configurations"]:
            for index, assertion in enumerate(cfg.get("spec_assertions") or []):
                if assertion.get("basis") == "AT_EIGENGEWICHT":
                    check(f"{cfg['config_id']}[{index}]", assertion)
        doc = json.loads((ROOT / "data/inventory/terminus_builder_corrections.json").read_text(encoding="utf-8"))
        for rule in doc["rules"]:
            patch = rule.get("set") or {}
            if patch.get("basis") == "AT_EIGENGEWICHT":
                check(rule.get("rule_id"), patch)

    def test_probe13_b023_provenance_only_on_document_verified_non_review(self):
        import json

        inventory = json.loads((ROOT / "data/inventory/consolidated_vehicle_inventory.json").read_text(encoding="utf-8"))
        configs = {c["config_id"]: c for c in inventory["configurations"]}
        recovery = json.loads(
            (ROOT / "data/research/terminus_b023/assertion_317_recovery.json").read_text(encoding="utf-8"))
        doc = json.loads((ROOT / "data/inventory/terminus_builder_corrections.json").read_text(encoding="utf-8"))
        targets = {(r["config_id"], r["assertion_index"]): r for r in doc["rules"]
                   if r.get("kind") == "patch_assertion"}
        for rec in recovery["assertions"]:
            key = (rec["canonical_id"], rec["assertion_index_in_row"])
            rule = targets.get(key)
            assertion = configs[key[0]]["spec_assertions"][key[1]]
            label = f"{key[0]}[{key[1]}] {rec['verification_level']}"
            allowed = rec["document_verified"] and rec["verification_level"] != "DOCUMENT_TOKEN_MATCH_REVIEW_REQUIRED"
            if allowed:
                self.assertIsNotNone(rule, label)
                self.assertIn("source_url", rule["set"], label)
                continue
            self.assertNotEqual(assertion.get("source_document_sha256_verified_in"), "TERMINUS-B023", label)
            if rec["verification_level"] == "DOCUMENT_TOKEN_MATCH_REVIEW_REQUIRED":
                if rule is not None:
                    self.assertEqual(rule["set"], {"terminus_b023_staging": "DOCUMENT_TOKEN_MATCH_REVIEW_REQUIRED"}, label)
            else:
                self.assertIsNone(rule, label)

    def test_full_ruleset_has_preconditions_for_every_rule(self):
        import json

        doc = json.loads((ROOT / "data/inventory/terminus_builder_corrections.json").read_text(encoding="utf-8"))
        self.assertGreater(len(doc["rules"]), 0)
        for rule in doc["rules"]:
            self.assertIn("expect", rule, rule.get("rule_id"))
            self.assertTrue(rule.get("source"), rule.get("rule_id"))


if __name__ == "__main__":
    unittest.main()
