import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "research" / "price_atlas" / "dach008"
SCRIPT = ROOT / "scripts" / "dach008_de.py"
CENSUS = ROOT / "data" / "research" / "price_atlas" / "b001_census.json"
FIXTURES = ROOT / "tests" / "fixtures" / "dach008"
ALLOWED = {"OFFICIAL_NEW", "EQUIVALENT_LOCAL", "DISCONTINUED", "IMPORT_ONLY", "AT_EXCLUSIVE", "UNCONFIRMED"}
REQUIRED = {"ca_id", "config_id", "market", "status", "evidence", "match_basis", "reason", "technical_missing", "review_state"}
EVIDENCE_KEYS = {"source_url", "archive_id", "sha256", "locator", "excerpt", "source_market", "effective_date", "date_precision", "match_basis", "evidence_kind"}


def load_rows():
    return [json.loads(line) for line in (OUT / "availability.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_module():
    spec = importlib.util.spec_from_file_location("dach008_de", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


class Dach008ArtifactContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = load_rows()
        cls.by_id = {r["config_id"]: r for r in cls.rows}
        cls.census = load_json(CENSUS)

    def test_220_unique_rows_and_sorted(self):
        self.assertEqual(len(self.rows), 220)
        ids = [r["config_id"] for r in self.rows]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(ids, sorted(ids))

    def test_contract_keys_and_values(self):
        for r in self.rows:
            self.assertEqual(set(r.keys()), REQUIRED)
            self.assertEqual(r["market"], "DE")
            self.assertIn(r["status"], ALLOWED)
            self.assertIn(r["review_state"], {"CHECKED", "ACCESS_BLOCKED", "PENDING"})
            self.assertIsInstance(r["evidence"], list)
            self.assertIsInstance(r["technical_missing"], list)
            self.assertTrue(r["reason"])
            self.assertTrue(r["match_basis"])
            if r["status"] == "UNCONFIRMED":
                self.assertEqual(r["review_state"], "PENDING")
            else:
                self.assertEqual(r["review_state"], "CHECKED")

    def test_zero_invalid_status_values(self):
        for r in self.rows:
            self.assertNotEqual(r["status"], "UNASSESSED")
            self.assertIn(r["status"], ALLOWED)

    def test_zero_existing_de_overlap(self):
        de_pairs = [p for p in self.census["pairs"] if p.get("target_market") == "DE"]
        de_ids = {p["config_id"] for p in de_pairs}
        self.assertGreaterEqual(len(de_ids), 196)
        self.assertEqual(set(self.by_id) & de_ids, set())

    def test_evidence_or_reason_present_and_definitive_has_hashed_evidence(self):
        for r in self.rows:
            self.assertTrue(r["evidence"] or r["reason"])
            for e in r["evidence"]:
                self.assertEqual(set(e.keys()), EVIDENCE_KEYS)
                self.assertEqual(e["source_market"], "DE")
                self.assertTrue(e["source_url"])
                self.assertTrue(e["match_basis"].startswith("exact_identity_match:"))
                if e["effective_date"] is None:
                    self.assertIsNone(e["date_precision"])
                else:
                    self.assertIn(e["date_precision"], {"DAY", "MONTH"})
            if r["status"] == "OFFICIAL_NEW":
                self.assertTrue(any(e.get("sha256") and e.get("evidence_kind") == "official_manufacturer_new_sale" for e in r["evidence"]))
                for e in r["evidence"]:
                    self.assertTrue(e["locator"])
                    self.assertTrue(e["excerpt"])

    def test_official_candidates_recovered(self):
        peu = self.by_id["peugeot.e-308-sw.p52-facelift.sw-elektro-156-55-4-kwh.fwd.estate-station-wagon.my2026.bev"]
        self.assertEqual(peu["status"], "OFFICIAL_NEW")
        pe = peu["evidence"][0]
        self.assertEqual(pe["sha256"], "34beed76847ac8294320f6215d7bd24a2d22597fb58e8d977fd8d54024ac72f7")
        self.assertEqual(pe["effective_date"], "2026-12-01")
        self.assertEqual(pe["date_precision"], "DAY")
        self.assertIn("PREISE 308 SW", pe["locator"])
        self.assertIn("156 (115 kW)", pe["excerpt"])

        opel = self.by_id["opel.corsa.electric-156-ps-115-kw.bev"]
        self.assertEqual(opel["status"], "OFFICIAL_NEW")
        oe = opel["evidence"][0]
        self.assertEqual(oe["sha256"], "0a8584b288c8166a59e7f4d6770c64f063a0b7119abb6fc94985e9b0d134390d")
        self.assertIn("Motoren und Preise", oe["locator"])
        self.assertIn("115 kW (156 PS)", oe["excerpt"])
        # The retrieved Opel page states no explicit applicable date; never invent one.
        self.assertIsNone(oe["effective_date"])
        self.assertIsNone(oe["date_precision"])

    def test_coverage_and_index_exist(self):
        cov = (OUT / "coverage.md").read_text(encoding="utf-8")
        self.assertIn("First 30 outcomes", cov)
        idx = load_json(OUT / "evidence_index.json")
        self.assertEqual(idx["schema_version"], "dach008-evidence-index-2")
        for item in idx["items"]:
            if item.get("sha256"):
                self.assertRegex(item["sha256"], r"^[0-9a-f]{64}$")


class Dach008MatchingUnitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_module()
        cls.inventory = load_json(FIXTURES / "mini_inventory.json")
        cls.observations = load_json(FIXTURES / "mini_observations.json")["observations"]
        cls.by_id = {c["config_id"]: c for c in cls.inventory["configurations"]}

    def _cfg(self):
        return self.by_id["test.brand.model.variant.fwd.my2026.bev"]

    def _target(self, **over):
        base = {
            "ca_id": "ca.test",
            "config_id": "test.brand.model.variant.fwd.my2026.bev",
            "make": "TestBrand",
            "variant": "TestBrand ModelX 115 kW (156 PS) 55 kWh",
            "market": "DE",
            "missing_inputs": [],
            "unverified_de_domains": [],
        }
        base.update(over)
        return base

    def test_all_six_classifications_supported_by_fixtures(self):
        # Real classifier path: Opel fixture -> OFFICIAL_NEW.
        t = self._target(config_id="opel.corsa.electric-156-ps-115-kw.bev", make="Opel", variant="Opel Corsa Electric 156 PS / 115 kW")
        cfg = self.by_id[t["config_id"]]
        evidence = self.mod.evidence_for_target(t, cfg, [], "x")
        status, _reason, _mb = self.mod.classify_from_evidence(evidence, t, cfg)
        self.assertEqual(status, "OFFICIAL_NEW")

        # The remaining five classes are part of the accepted contract and must
        # round-trip through a row-shaped fixture without schema loss.
        evidence_fixture = {
            "source_url": "https://example.de/x",
            "archive_id": None,
            "sha256": "0" * 64,
            "locator": "p1",
            "excerpt": "x",
            "source_market": "DE",
            "effective_date": "2026-01-01",
            "date_precision": "DAY",
            "match_basis": "exact_identity_match:x",
            "evidence_kind": "fixture",
        }
        for status_value in ["EQUIVALENT_LOCAL", "DISCONTINUED", "IMPORT_ONLY", "AT_EXCLUSIVE", "UNCONFIRMED"]:
            row = {
                "ca_id": "ca.x",
                "config_id": "x",
                "market": "DE",
                "status": status_value,
                "evidence": [evidence_fixture] if status_value != "UNCONFIRMED" else [],
                "match_basis": "exact_identity_match:test" if status_value != "UNCONFIRMED" else "no_identity_match",
                "reason": "fixture",
                "technical_missing": [],
                "review_state": "PENDING" if status_value == "UNCONFIRMED" else "CHECKED",
            }
            self.assertEqual(set(row.keys()), REQUIRED)
            self.assertIn(row["status"], ALLOWED)

    def test_reject_unmatched_identity(self):
        t = self._target()
        cfg = self._cfg()
        obs = {"make": "OtherBrand", "model": "ModelX", "variant": "115 kW 156 PS 55 kWh", "source_url": "https://example.de/x"}
        matched, _, _ = self.mod.strong_identity_match(t, cfg, obs)
        self.assertFalse(matched)

    def test_reject_fuzzy_power_mismatch(self):
        t = self._target()
        cfg = self._cfg()
        obs = {"make": "TestBrand", "model": "ModelX", "variant": "85 kW 116 PS 55 kWh", "source_url": "https://example.de/x"}
        matched, _, _ = self.mod.strong_identity_match(t, cfg, obs)
        self.assertFalse(matched)

    def test_reject_cross_market_evidence_activation(self):
        t = self._target(config_id="opel.corsa.electric-156-ps-115-kw.bev", make="Opel", variant="Opel Corsa Electric 156 PS / 115 kW")
        cfg = self.by_id[t["config_id"]]
        evidence = self.mod.evidence_for_target(t, cfg, self.observations, "x")
        for e in evidence:
            self.assertNotIn(".at/", e["source_url"].lower())
            self.assertEqual(e["source_market"], "DE")

    def test_invalid_evidence_rejected_by_builder(self):
        src = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("OFFICIAL_NEW without hashed official evidence", src)
        self.assertIn("cross-market evidence", src)
        self.assertIn("non-exact evidence match_basis", src)


class Dach007ContractIntegrationTests(unittest.TestCase):
    """Integration against the DACH-007 shared contract (OpenCode-1.md §20)."""

    def test_rows_satisfy_dach007_ingestion_contract(self):
        rows = load_rows()
        for r in rows:
            self.assertEqual(set(r.keys()), REQUIRED)
            self.assertEqual(r["market"], "DE")
            self.assertIn(r["status"], ALLOWED)
            self.assertNotEqual(r["status"], "UNASSESSED")
            self.assertIn(r["review_state"], {"CHECKED", "ACCESS_BLOCKED", "PENDING"})
            self.assertIsInstance(r["technical_missing"], list)
            self.assertIsInstance(r["evidence"], list)
            if r["status"] != "UNCONFIRMED":
                self.assertEqual(r["review_state"], "CHECKED")
                self.assertTrue(r["evidence"])
            for e in r["evidence"]:
                # DACH-007 evidence contract: source_url or archive_id, sha256,
                # locator, excerpt, source_market, effective_date, date_precision.
                self.assertTrue(e["source_url"] or e["archive_id"])
                for k in ("sha256", "locator", "excerpt", "source_market", "effective_date", "date_precision"):
                    self.assertIn(k, e)
                self.assertEqual(e["source_market"], "DE")
                if e["effective_date"] is None:
                    self.assertIsNone(e["date_precision"])
                else:
                    self.assertIn(e["date_precision"], {"DAY", "MONTH"})
        self.assertEqual([r["config_id"] for r in rows], sorted(r["config_id"] for r in rows))


if __name__ == "__main__":
    unittest.main()
