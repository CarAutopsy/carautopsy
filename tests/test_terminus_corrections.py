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

    def test_full_ruleset_has_preconditions_for_every_rule(self):
        import json

        doc = json.loads((ROOT / "data/inventory/terminus_builder_corrections.json").read_text(encoding="utf-8"))
        self.assertGreater(len(doc["rules"]), 0)
        for rule in doc["rules"]:
            self.assertIn("expect", rule, rule.get("rule_id"))
            self.assertTrue(rule.get("source"), rule.get("rule_id"))


if __name__ == "__main__":
    unittest.main()
