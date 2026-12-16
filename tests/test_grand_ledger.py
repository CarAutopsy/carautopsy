from datetime import date

import unittest

from scripts import grand_ledger as ledger


AS_OF = date(2026, 12, 5)
SHA = "a" * 64


def assertion(**changes):
    row = {
        "configuration": "c", "market": "AT", "edition": "2026-01-01",
        "kind": "technical", "field": "usable_battery_kwh", "value": 55,
        "source_sha256": SHA, "observed_on": "2026-01-01", "scope": ledger.PUBLIC,
        "review_status": "COMPLETE", "decision_ref": "independent research review",
    }
    return row | changes


class GrandLedgerTests(unittest.TestCase):
    def test_real_baseline_has_separate_rank_and_catalogue_counts(self):
        result = ledger.build(ledger.ROOT, AS_OF)
        assert result["inventory"]["catalogue_total"] >= result["inventory"]["catalogue_m1_bev"] > 0
        assert result["coverage"]["identified_bev_family_candidates"] >= result["coverage"]["observed_m1_bev_families"]
        assert len(result["inventory"]["first100"]) == 2
        assert result["coverage"]["verified_configurations"] == result["coverage"]["tco_ready_configurations"] == 0
        assert result["rankings"]["FY2025"]["outstanding"] == list(range(1, 101))
        assert result["rankings"]["2026_YTD"]["window"] is None


    def test_identity_overlap_retains_raw_receipts_and_unbound_variants(self):
        row = {
            "source": "motor-atlas", "receipt": "shared", "scope": ledger.PUBLIC,
            "artifact_sha256": SHA, "content_sha256": SHA, "make": "VW", "model": "ID4 alias",
            "generation": "one", "configuration": "order-code", "year": 2025,
        }
        items = [row, row | {"receipt": "second"}, row | {"content_sha256": "b" * 64},
                 row | {"receipt": "unbound", "configuration": None, "content_sha256": "c" * 64}]
        aliases = {("volkswagen", "id4-alias"): "id-4"}
        result = ledger.projects(items, aliases)
        assert result == ledger.projects(reversed(items), aliases)
        families, configs, receipts, overlap = result
        assert len(families) == len(configs) == 1
        assert len(receipts) == 4
        assert overlap["exact_duplicate_observations"] == overlap["receipt_id_collisions"] == 1
        assert overlap["alias"] == 4
        assert sum(r["configuration_id"] is None for r in receipts.values()) == 1


    def test_market_edition_conflict_expiry_and_immutable_correction(self):
        first = assertion(expires_on="2026-12-05")
        other_market = assertion(market="DE", value=60)
        release = assertion(edition="2026-12-01", value=65)
        config = {"c": {}}
        original, fields, history = ledger.field_projection([first, other_market, release], config, AS_OF)
        assert sorted(row["status"] for row in fields) == ["LOCKED", "LOCKED", "SOURCE_EXPIRED"]
        assert history == []
        prior = next(row["id"] for row in original if row["value"] == 55)
        second = assertion(value=58, observed_on="2026-01-02")
        _, conflict, _ = ledger.field_projection([first, second], config, AS_OF)
        assert conflict[0]["status"] == "CONFLICT"
        correction = second | {"supersedes": prior, "reason": "correction"}
        originals, fields, history = ledger.field_projection([correction, first], config, AS_OF)
        assert len(originals) == 2 and fields[0]["status"] == "LOCKED"
        assert history[0]["from"] == prior
        with self.assertRaisesRegex(ValueError, "same field scope"):
            ledger.field_projection([first, correction | {"market": "DE"}], config, AS_OF)


    def test_private_evidence_does_not_change_public_gaps(self):
        baseline = ledger.build(ledger.ROOT, AS_OF)
        config = baseline["configurations"][0]["id"]
        public = assertion(configuration=config, field="peak_power_kw")
        private = assertion(configuration=config, scope="LOCAL_ONLY", value=999999)
        mixed = ledger.build(ledger.ROOT, AS_OF, {"fields": [public, private]})
        public_only = ledger.build(ledger.ROOT, AS_OF, {"fields": [public]})
        assert mixed["public_gap_manifest"] == public_only["public_gap_manifest"]
        field_names = {item["field"] for row in mixed["public_gap_manifest"] for item in row["market_gaps"]}
        assert "technical.peak_power_kw" not in field_names
        assert "technical.usable_battery_kwh" in field_names
        assert "999999" not in str(mixed["public_gap_manifest"])


    def test_documented_reopen_and_invalid_review_values(self):
        original = assertion()
        reopen = assertion(action="reopen", value=None, observed_on="2026-03-01",
                           supersedes=ledger.key("assertion", original), reason="statutory_change")
        _, fields, history = ledger.field_projection([original, reopen], {"c": {}}, AS_OF)
        assert fields[0]["status"] == "REOPENED" and history[0]["action"] == "reopen"
        with self.assertRaisesRegex(ValueError, "same field scope"):
            ledger.field_projection([original, reopen | {"reason": "research_again"}], {"c": {}}, AS_OF)
        with self.assertRaisesRegex(ValueError, "typed review"):
            ledger.field_projection([original | {"value": True}], {"c": {}}, AS_OF)


    def test_ranking_conflicts_and_scope(self):
        rows = [{"period": "FY2025", "region": ledger.EUROPE, "vehicle_class": "M1", "powertrain": "BEV",
                 "start": "2025-01-01", "end": "2025-12-31", "rank": 1, "family": "f",
                 "source_sha256": SHA, "decision_ref": "review"}]
        lookup = {"f": {}, "g": {}}
        assert ledger.ranking_projection(rows, lookup, AS_OF)["FY2025"]["established"] == [1]
        assert ledger.ranking_projection(
            rows + [rows[0] | {"family": "g"}], lookup, AS_OF,
        )["FY2025"]["established"] == []
        assert ledger.ranking_projection(
            rows + [rows[0] | {"rank": 2}], lookup, AS_OF,
        )["FY2025"]["established"] == []
        with self.assertRaisesRegex(ValueError, "M1 BEV"):
            ledger.ranking_projection([rows[0] | {"region": "DE"}], lookup, AS_OF)
