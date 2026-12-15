"""OPERATION PRICE ATLAS targeted tests (B006)."""
from __future__ import annotations

import copy
import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import index_db  # noqa: E402
import price_atlas as atlas  # noqa: E402
import rosetta_master_load as loader  # noqa: E402


def observation(market="AT", value=50000, date="2026-09-30", basis="uvp_gross",
                source_id="R-INT-TEST", **extra):
    row = {
        "market": market, "currency": "EUR", "price_value": value,
        "price_date": date, "price_basis": basis, "source_id": source_id,
        "source_url": "https://example.test/price.pdf", "confidence": "official",
        "source_market": market,
    }
    row.update(extra)
    return row


def one_config(**obs_kwargs):
    return {
        "config_id": "test.make.model.trim.rwd.bev",
        "make": "TestMake", "model": "Model", "generation": "Gen1",
        "variant": "Trim", "trim": None, "model_year": 2026, "powertrain": "BEV",
        "drivetrain": "RWD", "market_status": None, "specs": {},
        "market_observations": [observation(**obs_kwargs)] if obs_kwargs else [],
    }


class CensusAndEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inventory = atlas.load_inventory()
        cls.evidence = json.loads(atlas.EVIDENCE.read_text(encoding="utf-8"))
        cls.registry = atlas.registry_lookup()

    def test_b001_census_covers_every_bev_and_market_pair_with_consistent_denominators(self):
        census = atlas.build_census(self.inventory, registry=self.registry, evidence=self.evidence)
        self.assertEqual(census["summary"]["canonical_configurations"], 475)
        self.assertEqual(census["summary"]["vehicle_market_pairs"], len(census["pairs"]))
        self.assertEqual(census["summary"]["at_market"]["vehicle_market_pairs"], 475)
        self.assertEqual(
            sum(1 for p in census["pairs"] if p["target_market"] == "AT" and p["config_id"]),
            475,
        )
        for pair in census["pairs"]:
            self.assertIn(pair["classification"], atlas.CLASSIFICATIONS)
            self.assertEqual(pair["classification"], pair["price_classification"])
            self.assertTrue(pair["ca_id"].startswith("ca."))
            self.assertFalse(pair["published_authorized"])
        self.assertEqual(census["summary"]["publication_authorized_configurations"], 0)

    def test_evidence_artifacts_and_prices_verify_without_promotional_substitution(self):
        accepted, source_checks = atlas._validate_evidence(self.evidence, self.inventory)
        self.assertEqual(len(source_checks), 6)
        self.assertEqual(len(accepted), 14)
        for check in source_checks:
            source = next(s for s in self.evidence["sources"] if s["source_id"] == check["source_id"])
            artifact = ROOT / source["artifact_path"]
            if artifact.exists():
                self.assertEqual(hashlib.sha256(artifact.read_bytes()).hexdigest(), source["sha256"])
                self.assertEqual(check["verification"], "source_artifact")
            else:
                extracted = ROOT / source["extracted_text_path"]
                self.assertEqual(hashlib.sha256(extracted.read_bytes()).hexdigest(),
                                 source["extracted_text_sha256"])
                self.assertEqual(check["verification"], "extracted_text")
        values = {item["observation"]["price_value_decimal"] for item in accepted}
        # BYD SEAL Design Listenpreis is 50,990; the conditional 39,990 Kaufpreis must not enter.
        self.assertIn("50990", values)
        self.assertNotIn("39990", values)
        for item in accepted:
            obs = item["observation"]
            self.assertEqual(obs["price_basis"], "uvp_gross_listenpreis")
            self.assertEqual(obs["kind"], "verified_local_list_price")
            self.assertNotIn("bonus", obs["price_basis"])
            self.assertFalse(obs["publication_authorized"])
            self.assertEqual(obs["source_market"], "AT")
            self.assertEqual(obs["currency"], "EUR")

    def test_idempotent_ingestion_and_identity_preservation(self):
        base = copy.deepcopy(self.inventory)
        for cfg in base["configurations"]:
            cfg["market_observations"] = [o for o in (cfg.get("market_observations") or [])
                                           if not str(o.get("observation_id") or "").startswith("pa-")]
        before_ids = {c["config_id"]: (self.registry.get(c["config_id"]) or {}).get("ca_id")
                      for c in base["configurations"]}
        first = atlas.apply_evidence(base, self.evidence, dry_run=True)
        self.assertEqual(first["added_observations"], 14)
        self.assertEqual(first["duplicates_rejected"], 0)
        # config_ids and permanent ca_ids remain unchanged
        after_ids = {c["config_id"]: (self.registry.get(c["config_id"]) or {}).get("ca_id")
                     for c in first["inventory"]["configurations"]}
        self.assertEqual(after_ids, before_ids)
        count_after_first = sum(len(c.get("market_observations") or [])
                                for c in first["inventory"]["configurations"])
        second = atlas.apply_evidence(first["inventory"], self.evidence, dry_run=True)
        self.assertEqual(second["added_observations"], 0)
        self.assertEqual(second["duplicates_rejected"], 14)
        reverse_ids = {c["config_id"]: (self.registry.get(c["config_id"]) or {}).get("ca_id")
                       for c in second["inventory"]["configurations"]}
        self.assertEqual(reverse_ids, before_ids)
        self.assertEqual(count_after_first,
                         sum(len(c.get("market_observations") or [])
                             for c in second["inventory"]["configurations"]))

    def test_artifact_evidence_beats_newer_placeholder_for_same_price(self):
        cfg = one_config(market="AT", value=50000, date="2026-12", basis="uvp_gross",
                         source_id="PLACEHOLDER-NO-URL", source_url="")
        cfg["market_observations"].append(observation(
            market="AT", value=50000, date="2026-10", basis="uvp_gross",
            source_id="R-INT-OFFICIAL", source_url="https://example.test/list.pdf",
            confidence="official", evidence_classification="official_manufacturer_price_list",
            source_artifact_sha256="a" * 64,
        ))
        census = atlas.build_census({"configurations": [cfg]}, registry={})
        pair = next(p for p in census["pairs"] if p["target_market"] == "AT")
        self.assertEqual(pair["classification"], atlas.VERIFIED_LOCAL_PRICE)
        self.assertEqual(pair["price_effective_date"], "2026-10")

    def test_committed_inventory_contains_verified_observations_and_parity(self):
        inv = self.inventory
        seal = next(c for c in inv["configurations"]
                    if c["config_id"] == "byd.seal.eu-2026.design-rwd-230-kw-82-5-kwh-lfp.bev")
        official = [o for o in seal["market_observations"]
                    if o.get("observation_id", "").startswith("pa-")]
        self.assertEqual(len(official), 1)
        self.assertEqual(official[0]["price_value_decimal"], "50990")
        self.assertEqual(official[0]["price_date"], "2026-09-30")
        self.assertEqual(official[0]["source_artifact_sha256"],
                         self.evidence["sources"][0]["sha256"])
        # Existing observations were preserved, not overwritten.
        self.assertGreaterEqual(len(seal["market_observations"]), 4)
        import sqlite3
        conn = sqlite3.connect(str(atlas.INVENTORY_DB))
        try:
            json_total = sum(len(c.get("market_observations") or []) for c in inv["configurations"])
            db_total = conn.execute("SELECT COUNT(*) FROM market_observations").fetchone()[0]
            self.assertEqual(db_total, json_total)
        finally:
            conn.close()


class PricingSemanticsTests(unittest.TestCase):
    def test_verified_local_price_takes_precedence_over_bdp_estimate(self):
        cfg = one_config(
            market="AT", value=50990, date="2026-09-30", basis="uvp_gross",
            source_id="R-INT-LOCAL",
        )
        cfg["market_observations"].append(observation(
            market="AT", value=48000, date=None, basis="bdp",
            kind="foreign_reference_estimate", source_market="DE", source_id="R-INT-BDP",
        ))
        inventory = {"configurations": [cfg]}
        census = atlas.build_census(inventory, registry={})
        pair = next(p for p in census["pairs"] if p["target_market"] == "AT")
        self.assertEqual(pair["classification"], atlas.VERIFIED_LOCAL_PRICE)
        rows = loader.build_rows(inventory, "ab" * 32, registry_path=None, master=None)
        row = rows[0]
        self.assertEqual(row["at_price_eur"], "50990")
        self.assertEqual(row["bdp_price_eur"], "")  # BDP never replaces a local list price

    def test_german_reference_cannot_masquerade_as_austrian_list_price(self):
        # A DE offer is a foreign reference for AT, even if its basis looks like a list price.
        cfg = one_config(
            market="AT", value=49000, date="2026-09-30", basis="uvp_gross",
            source_id="R-INT-DE-REF", source_market="DE",
        )
        cfg["market_observations"].append(observation(
            market="AT", value=49000, date=None, basis="bdp",
            kind="foreign_reference_estimate", source_market="DE", source_id="R-INT-BDP",
        ))
        self.assertIsNone(loader.newest_price(cfg["market_observations"], "AT"))
        rows = loader.build_rows({"configurations": [cfg]}, "ab" * 32, registry_path=None, master=None)
        self.assertEqual(rows[0]["at_price_eur"], "")
        self.assertEqual(rows[0]["bdp_price_eur"], "49000")
        self.assertEqual(rows[0]["bdp_source_market"], "DE")
        self.assertNotEqual(rows[0]["at_price_basis"], "bdp")

    def test_conditional_incentives_do_not_become_standard_prices(self):
        for basis in ("promo_cash", "aktionspreis", "bonus", "leasing", "financing", "finanzierung"):
            self.assertFalse(loader.is_list_price(basis), basis)
        for basis in ("uvp_gross", "uvp_gross_listenpreis", "listenpreis", "ab"):
            self.assertTrue(loader.is_list_price(basis), basis)
        promo_cfg = one_config(
            market="AT", value=28990, date="2026-12-05", basis="promo_cash",
            kind="promotional_observation", source_id="NEXUS-PROMO",
        )
        rows = loader.build_rows({"configurations": [promo_cfg]}, "ab" * 32,
                                 registry_path=None, master=None)
        self.assertEqual(rows[0]["at_price_eur"], "")
        self.assertEqual(rows[0]["promo_at_price_eur"], "28990")
        self.assertEqual(rows[0]["promo_at_price_basis"], "promo_cash")

    def test_historical_prices_cannot_masquerade_as_current_prices(self):
        cfg = one_config(
            market="AT", value=35000, date="2019-03-01", basis="historical",
            kind="historical", source_id="R-INT-HIST",
        )
        cfg["market_status"] = "historical"
        rows = loader.build_rows({"configurations": [cfg]}, "ab" * 32,
                                 registry_path=None, master=None)
        row = rows[0]
        self.assertEqual(row["section"], "used")
        self.assertEqual(row["at_price_eur"], "")
        self.assertEqual(row["historical_at_price_eur"], "35000")
        self.assertEqual(row["historical_at_price_date"], "2019-03-01")
        census = atlas.build_census({"configurations": [cfg]}, registry={})
        pair = next(p for p in census["pairs"] if p["target_market"] == "AT")
        self.assertEqual(pair["classification"], atlas.HISTORICAL_PRICE_ONLY)
        self.assertEqual(pair["bdp_eligibility"], atlas.BDP_INELIGIBLE)

    def test_currency_handling_is_reproducible_and_fails_closed(self):
        # No implicit conversion: a non-EUR observation cannot enter an EUR list slot.
        non_eur = one_config(
            market="AT", value=50000, date="2026-09-30", basis="uvp_gross",
            source_id="R-INT-CHF", currency="CHF",
        )
        self.assertIsNone(loader.newest_price(non_eur["market_observations"], "AT"))
        rows = loader.build_rows({"configurations": [non_eur]}, "ab" * 32,
                                 registry_path=None, master=None)
        self.assertEqual(rows[0]["at_price_eur"], "")

        # Evidence with a non-EUR source is refused fail-closed.
        evidence = {
            "sources": [{
                "source_id": "bad-chf", "url": "https://example.test/chf.pdf",
                "document_title": "Bad", "publisher": "Bad", "market": "AT",
                "publication_date": "2026-09-30", "effective_date": "2026-09-30",
                "retrieved_at": "2026-12-15T00:00:00Z", "artifact_path": "missing.pdf",
                "sha256": "0" * 64, "pdf_page": 1, "currency": "CHF",
                "tax_treatment": "unknown", "price_conditions": "none",
                "evidence_classification": "official_test",
            }],
            "observations": [],
        }
        with self.assertRaises(ValueError):
            atlas._validate_evidence(evidence, {"configurations": []})

    def test_conflicting_observations_remain_traceable(self):
        cfg = one_config(market="AT", value=39990, date="2026-12-01", basis="uvp_gross",
                         source_id="SRC-A")
        cfg["market_observations"].append(observation(
            market="AT", value=40990, date="2026-12-05", basis="uvp_gross", source_id="SRC-B",
        ))
        census = atlas.build_census({"configurations": [cfg]}, registry={})
        pair = next(p for p in census["pairs"] if p["target_market"] == "AT")
        self.assertEqual(pair["classification"], atlas.SOURCE_CONFLICT)
        values = {c["price_value"] for c in pair["conflict_observations"]}
        self.assertEqual(values, {"39990", "40990"})
        self.assertEqual({c["source_id"] for c in pair["conflict_observations"]}, {"SRC-A", "SRC-B"})

    def test_unsupported_prices_never_become_publication_authorized(self):
        cfg = one_config(market="AT", value=50000, date=None, basis="uvp_gross",
                         source_id="SRC-UNDATED")
        census = atlas.build_census({"configurations": [cfg]}, registry={})
        pair = next(p for p in census["pairs"] if p["target_market"] == "AT")
        self.assertEqual(pair["classification"], atlas.LOCAL_PRICE_INCOMPLETE)
        self.assertFalse(pair["published_authorized"])
        self.assertEqual(census["summary"]["publication_authorized_configurations"], 0)

    def test_selector_and_tco_master_receive_the_intended_pricing_record(self):
        raw = loader.INVENTORY.read_bytes()
        inventory = json.loads(raw.decode("utf-8"))
        rows = loader.build_rows(inventory, hashlib.sha256(raw).hexdigest(),
                                 registry_path=loader.DEFAULT_REGISTRY, master=None)
        seal = next(r for r in rows
                    if r["config_id"] == "byd.seal.eu-2026.design-rwd-230-kw-82-5-kwh-lfp.bev")
        self.assertEqual(seal["at_price_eur"], "50990")
        self.assertEqual(seal["at_price_date"], "2026-09-30")
        self.assertEqual(seal["at_price_basis"], "uvp_gross_listenpreis")
        self.assertIn("BYD_Preisliste_SEAL_MY26.pdf", seal["at_price_source"])
        promo = next(r for r in rows
                     if r["config_id"] == "mg.mgs5-ev.comfort-standard-range.bev")
        self.assertEqual(promo["at_price_eur"], "")
        self.assertEqual(promo["promo_at_price_eur"], "28990")

        tmp = Path(tempfile.mkdtemp(prefix="price-atlas-test-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        master = tmp / "master.sqlite3"
        index_db.provision_issuer_authority(master, scope="isolated_test")
        loader.load_master(rows, master, registry_path=loader.DEFAULT_REGISTRY)
        conn = index_db.connect(master, readonly=True)
        try:
            offer = conn.execute(
                "SELECT list_price_gross_minor, offer_kind, valid_from, source_url FROM market_offer "
                "WHERE ca_id=? AND market='AT' AND offer_kind='list_cash'",
                (seal["ca_id"],),
            ).fetchone()
            self.assertIsNotNone(offer)
            self.assertEqual(offer["list_price_gross_minor"], 5099000)
            self.assertEqual(offer["valid_from"], "2026-09-30")
            self.assertIn("BYD_Preisliste_SEAL_MY26.pdf", offer["source_url"])
            promo_offer = conn.execute(
                "SELECT 1 FROM market_offer WHERE ca_id=? AND market='AT' AND offer_kind='list_cash'",
                (promo["ca_id"],),
            ).fetchone()
            self.assertIsNone(promo_offer)
        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main()
