"""OPERATION PRICE ATLAS targeted tests (B006)."""
from __future__ import annotations

import copy
import hashlib
import json
import re
import shutil
import sqlite3
import sys
import tempfile
import unittest
from decimal import Decimal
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
            self.assertEqual(check["original_artifact_available"], artifact.exists())
            if artifact.exists():
                self.assertEqual(hashlib.sha256(artifact.read_bytes()).hexdigest(), source["sha256"])
                self.assertEqual(check["verification"], "source_artifact+extracted_text")
                self.assertTrue(check["extracted_text_verified"])
            else:
                extracted = ROOT / source["extracted_text_path"]
                self.assertEqual(hashlib.sha256(extracted.read_bytes()).hexdigest(),
                                 source["extracted_text_sha256"])
                self.assertEqual(check["verification"], "extracted_text")
                self.assertTrue(check["extracted_text_verified"])
            self.assertEqual(hashlib.sha256((ROOT / source["extracted_text_path"]).read_bytes()).hexdigest(),
                             source["extracted_text_sha256"])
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


class DachReadinessTests(unittest.TestCase):
    """ROSETTA DACH-001: price-date readiness renamed; real AT/DE CHRONOS inputs."""

    @classmethod
    def setUpClass(cls):
        cls.inventory = atlas.load_inventory()
        cls.evidence = json.loads(atlas.EVIDENCE.read_text(encoding="utf-8"))
        cls.census = atlas.build_census(cls.inventory, evidence=cls.evidence)
        cls.readiness = atlas.build_dach_readiness(cls.inventory, cls.census)

    def rows(self, market):
        return [r for r in self.readiness["configurations"] if r["market"] == market]

    def test_metric_is_renamed_with_a_backward_compatible_alias(self):
        summary = self.census["summary"]
        self.assertEqual(summary["price_date_ready_configurations"], 81)
        self.assertEqual(summary["calculation_ready_configurations"], summary["price_date_ready_configurations"])
        self.assertIn("Price-date-ready configurations (AT)", atlas.dashboard_markdown(self.census))
        self.assertNotIn("Calculation-ready", atlas.dashboard_markdown(self.census))

    def test_every_new_configuration_is_accounted_for_per_market(self):
        self.assertEqual(len(self.rows("AT")), 416)
        self.assertEqual(len(self.rows("DE")), 196)
        keys = [(r["config_id"], r["market"]) for r in self.readiness["configurations"]]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual({r["market"] for r in self.readiness["configurations"]}, {"AT", "DE"})

    def test_at_price_date_baseline_and_its_missing_mandatory_inputs(self):
        s = self.readiness["summary"]["AT"]
        self.assertEqual(s["new_configurations"], 416)
        self.assertEqual(s["price_date_ready"], 81)
        missing = s["missing_mandatory_inputs_among_price_date_ready"]
        self.assertEqual(missing["performance.electric_motor_continuous_power_w"], 52)
        self.assertEqual(missing["dimensions.own_weight_kg"], 12)
        self.assertEqual(missing["energy.consumption_wh_km"], 15)
        self.assertEqual(s["tco_ready_among_price_date_ready"], 29)
        # DE uses the German Kraftfahrzeugsteuer inputs and its own price baseline.
        d = self.readiness["summary"]["DE"]
        self.assertEqual(d["new_configurations"], 196)
        self.assertEqual(d["price_date_ready"], 12)
        self.assertEqual(d["tco_ready"], 12)

    def test_row_contract_and_blockers(self):
        required = {"ca_id", "config_id", "market", "price_ready", "technical_ready",
                    "tco_ready", "missing_fields", "blocking_reasons"}
        for row in self.readiness["configurations"]:
            self.assertEqual(set(row), required)
            self.assertEqual(row["technical_ready"], not row["missing_fields"])
            self.assertEqual(row["tco_ready"], row["price_ready"] and row["technical_ready"])
            for field in row["missing_fields"]:
                self.assertIn(f"{atlas.DACH_BLOCKER_MISSING}:{field}", row["blocking_reasons"])
            if not row["price_ready"]:
                self.assertTrue(any(r.startswith((atlas.DACH_BLOCKER_PRICE, atlas.DACH_BLOCKER_PRICE_DATE))
                                    for r in row["blocking_reasons"]))

    def test_committed_readiness_artifact_matches_a_fresh_build(self):
        committed = json.loads((atlas.OUT_DIR / "dach_readiness.json").read_text(encoding="utf-8"))
        fresh = json.loads(json.dumps(self.readiness, ensure_ascii=False))
        self.assertEqual(committed, fresh)

    @staticmethod
    def _cfg(specs, market="AT"):
        cfg = one_config(market=market, value=50000, date="2026-09-30", basis="uvp_gross",
                         source_id="R-INT-DACH")
        cfg["specs"] = specs
        return cfg

    def test_each_missing_mandatory_input_blocks_technical_readiness(self):
        full = {"electric_continuous_power_kw": 150, "at_own_weight_kg": 1800,
                "gross_vehicle_weight_kg": 2300, "wltp_consumption_kwh_100km": 15}
        inventory = {"configurations": [self._cfg(dict(full))]}
        row = atlas.build_dach_readiness(inventory, atlas.build_census(inventory, registry={}))["configurations"][0]
        self.assertTrue((row["price_ready"], row["technical_ready"], row["tco_ready"]))
        for field, path in (("electric_continuous_power_kw", "performance.electric_motor_continuous_power_w"),
                            ("at_own_weight_kg", "dimensions.own_weight_kg"),
                            ("gross_vehicle_weight_kg", "dimensions.max_permissible_mass_kg"),
                            ("wltp_consumption_kwh_100km", "energy.consumption_wh_km")):
            specs = dict(full)
            specs[field] = None
            inventory = {"configurations": [self._cfg(specs)]}
            row = atlas.build_dach_readiness(inventory, atlas.build_census(inventory, registry={}))["configurations"][0]
            self.assertFalse(row["technical_ready"], field)
            self.assertFalse(row["tco_ready"], field)
            self.assertIn(path, row["missing_fields"])
            self.assertIn(f"{atlas.DACH_BLOCKER_MISSING}:{path}", row["blocking_reasons"])

    def test_measured_consumption_also_satisfies_the_energy_input(self):
        specs = {"electric_continuous_power_kw": 150, "at_own_weight_kg": 1800,
                 "gross_vehicle_weight_kg": 2300, "measured_consumption_kwh_100km": 16}
        inventory = {"configurations": [self._cfg(specs)]}
        row = atlas.build_dach_readiness(inventory, atlas.build_census(inventory, registry={}))["configurations"][0]
        self.assertNotIn("energy.consumption_wh_km", row["missing_fields"])
        self.assertTrue(row["technical_ready"])

    def test_de_uses_german_requirements_not_at_only_inputs(self):
        specs = {"gross_vehicle_weight_kg": 2300, "wltp_consumption_kwh_100km": 15,
                 "electric_continuous_power_kw": None, "at_own_weight_kg": None}
        inventory = {"configurations": [self._cfg(specs, market="DE")]}
        rows = {r["market"]: r for r in
                atlas.build_dach_readiness(inventory, atlas.build_census(inventory, registry={}))["configurations"]}
        self.assertTrue(rows["DE"]["technical_ready"])
        self.assertFalse(rows["AT"]["technical_ready"])
        specs["gross_vehicle_weight_kg"] = None
        inventory = {"configurations": [self._cfg(specs, market="DE")]}
        rows = {r["market"]: r for r in
                atlas.build_dach_readiness(inventory, atlas.build_census(inventory, registry={}))["configurations"]}
        self.assertFalse(rows["DE"]["technical_ready"])
        self.assertIn("dimensions.max_permissible_mass_kg", rows["DE"]["missing_fields"])

    def test_incomplete_price_date_blocks_price_readiness_and_inventory_is_unchanged(self):
        cfg = one_config(market="AT", value=50000, date="2026-09", basis="uvp_gross", source_id="SRC-MONTH-ONLY")
        inventory = {"configurations": [cfg]}
        before = copy.deepcopy(inventory)
        row = atlas.build_dach_readiness(inventory, atlas.build_census(inventory, registry={}))["configurations"][0]
        self.assertFalse(row["price_ready"])
        self.assertTrue(any(r.startswith(atlas.DACH_BLOCKER_PRICE_DATE) for r in row["blocking_reasons"]))
        self.assertEqual(inventory, before)


class Dach006BmwI4DatePrecisionTests(unittest.TestCase):
    """ROSETTA DACH-006: month-only evidence is never promoted to a day."""

    ARTIFACT = ROOT / "data/research/price_atlas/dach006_bmw_i4_at.jsonl"
    TARGETS = {
        "ca.93d433e8bd07": "bmw.i4.edrive35-gran-coup-210-kw-286-ps.rwd.my2026.bev",
        "ca.3e94b5f80d03": "bmw.i4.edrive40-gran-coup-250-kw-340-ps.rwd.my2026.bev",
        "ca.614661d3d44a": "bmw.i4.m60-xdrive-gran-coup-442-kw-601-ps-nachfolger-des-m50.awd.my2026.bev",
        "ca.60a6a176e605": "bmw.i4.xdrive40-gran-coup-295-kw-401-ps-blockzuordnung-aus-leistung-antrieb.awd.my2026.bev",
    }

    @classmethod
    def setUpClass(cls):
        cls.text = cls.ARTIFACT.read_text(encoding="utf-8")
        cls.records = [json.loads(line) for line in cls.text.splitlines() if line.strip()]

    def test_artifact_holds_exactly_the_four_targets(self):
        self.assertEqual(len(self.records), 4)
        self.assertEqual({r["ca_id"]: r["config_id"] for r in self.records}, self.TARGETS)
        self.assertEqual({r["market"] for r in self.records}, {"AT"})

    def test_month_precision_is_retained_and_never_converted_to_a_day(self):
        for record in self.records:
            self.assertEqual(record["existing_date"], "2026-11")
            self.assertIsNone(record["verified_effective_date"])
            self.assertEqual(record["date_precision"], "MONTH")
            self.assertEqual(record["status"], "MONTH_PRECISION_ONLY")
            self.assertNotEqual(record["verified_effective_date"], "2026-11-01")
        self.assertNotIn("2026-11-01", self.text)
        self.assertNotIn("VERIFIED", {r["status"] for r in self.records})

    def test_every_record_carries_explicit_source_evidence(self):
        for record in self.records:
            self.assertTrue(record["source_url"].startswith("https://www.bmw.at/"))
            self.assertRegex(record["source_sha256"], r"^[0-9a-f]{64}$")
            self.assertEqual(record["page"], 22)
            self.assertIn("Preisstand 11/2026", record["exact_excerpt"])

    def test_month_only_price_date_is_not_price_ready(self):
        cfg = one_config(market="AT", value=50000, date="2026-11", basis="uvp_gross", source_id="R-INT-MONTH")
        inventory = {"configurations": [cfg]}
        row = atlas.build_dach_readiness(inventory, atlas.build_census(inventory, registry={}))["configurations"][0]
        self.assertFalse(row["price_ready"])
        self.assertIn("price_effective_date_incomplete:2026-11", row["blocking_reasons"])

    def test_prices_specs_and_identities_of_the_four_records_are_unchanged(self):
        inventory = atlas.load_inventory()
        by_id = {c["config_id"]: c for c in inventory["configurations"]}
        for record in self.records:
            cfg = by_id[record["config_id"]]
            at = [o for o in cfg.get("market_observations") or [] if o.get("market") == "AT"]
            self.assertTrue(at)
            self.assertEqual(at[0]["price_date"], "2026-11")

    def test_readiness_counts_are_unchanged_by_this_artifact(self):
        inventory = atlas.load_inventory()
        evidence = json.loads(atlas.EVIDENCE.read_text(encoding="utf-8"))
        summary = atlas.build_dach_readiness(inventory, atlas.build_census(inventory, evidence=evidence))["summary"]
        self.assertEqual(summary["AT"]["tco_ready"], 29)
        self.assertEqual(summary["DE"]["tco_ready"], 12)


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


class EvidenceIntegrityRegressionTests(unittest.TestCase):
    """EO3-01: both original PDF and extracted text digests must pass."""

    EVIDENCE_FILES = ("b002a_evidence.json", "b002b_evidence.json", "b002c_evidence.json")

    @classmethod
    def setUpClass(cls):
        cls.inventory = atlas.load_inventory()
        cls.owner_inv_sha = hashlib.sha256(atlas.INVENTORY.read_bytes()).hexdigest()
        cls.owner_db_sha = hashlib.sha256(atlas.INVENTORY_DB.read_bytes()).hexdigest()
        cls.evidences = {
            name: json.loads((atlas.OUT_DIR / name).read_text(encoding="utf-8"))
            for name in cls.EVIDENCE_FILES
        }
        cls.fixture = Path(tempfile.mkdtemp(prefix="pa-evidence-fixture-"))
        cls.addClassCleanup(shutil.rmtree, cls.fixture, True)
        copied = set()
        for evidence in cls.evidences.values():
            for source in evidence["sources"]:
                for key in ("artifact_path", "extracted_text_path"):
                    rel = source.get(key)
                    if not rel or rel in copied:
                        continue
                    src = ROOT / rel
                    if not src.is_file():
                        # PDF binaries are not committed; CI has extracted texts only.
                        continue
                    dst = cls.fixture / rel
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, dst)
                    copied.add(rel)

    @classmethod
    def tearDownClass(cls):
        assert hashlib.sha256(atlas.INVENTORY.read_bytes()).hexdigest() == cls.owner_inv_sha, "inventory mutated"
        assert hashlib.sha256(atlas.INVENTORY_DB.read_bytes()).hexdigest() == cls.owner_db_sha, "owner SQLite mutated"

    @staticmethod
    def _price_tokens(evidence, sid):
        tokens = []
        for row in evidence.get("observations") or []:
            if row.get("source_id") != sid:
                continue
            dec = Decimal(str(row["price_value"]))
            value = format(dec.normalize(), "f")
            if "." in value:
                value = value.rstrip("0").rstrip(".")
            integer, _, fraction = value.partition(".")
            grouped_dot = f"{int(integer):,}".replace(",", ".")
            grouped_comma = f"{int(integer):,}"
            grouped_space = f"{int(integer):,}".replace(",", " ")
            variants = [value, grouped_dot, grouped_comma, grouped_space]
            if dec == dec.to_integral_value():
                variants += [f"{grouped_dot},00", f"{grouped_comma},00", f"{grouped_space},00",
                             f"{grouped_comma}.00", f"{grouped_dot}.00"]
            else:
                variants += [f"{grouped_dot},{fraction}", f"{grouped_comma}.{fraction}",
                             f"{grouped_space},{fraction}"]
            tokens.extend(sorted(set(variants), key=len, reverse=True))
        return tokens

    def _mutate_price_digit_bytes(self, data, evidence, sid):
        """Change one ASCII digit in a price in raw extracted bytes; no text decoding/normalization."""
        match = None
        for token in self._price_tokens(evidence, sid):
            needle = token.encode("ascii")
            start = data.find(needle)
            if start >= 0:
                match = (start, start + len(needle), needle)
                break
        if match is None:
            m = re.search(rb"\d[\d.,]{2,}\d", data) or re.search(rb"\d", data)
            self.assertIsNotNone(m, f"no numeric price token in extracted text for {sid}")
            match = (m.start(), m.end(), m.group(0))
        start, end, token = match
        digit_positions = [i for i, b in enumerate(token) if 48 <= b <= 57]
        self.assertTrue(digit_positions)
        pos = digit_positions[-1]
        replacement = ord("9") if token[pos] != ord("9") else ord("8")
        changed = token[:pos] + bytes([replacement]) + token[pos + 1:]
        self.assertNotEqual(changed, token)
        return data[:start] + changed + data[end:]

    def test_original_sources_acceptance_and_dual_digest_enforcement(self):
        counts = {}
        total = 0
        for name, evidence in self.evidences.items():
            accepted, checks = atlas._validate_evidence(evidence, self.inventory, root=self.fixture)
            counts[name] = len(checks)
            total += len(checks)
            for check in checks:
                source = next(s for s in evidence["sources"] if s["source_id"] == check["source_id"])
                if (self.fixture / source["artifact_path"]).is_file():
                    self.assertEqual(check["verification"], "source_artifact+extracted_text", check["source_id"])
                    self.assertTrue(check["original_artifact_available"], check["source_id"])
                else:
                    self.assertEqual(check["verification"], "extracted_text", check["source_id"])
                    self.assertFalse(check["original_artifact_available"], check["source_id"])
                self.assertTrue(check["extracted_text_verified"], check["source_id"])
            self.assertEqual(len(accepted), len(evidence["observations"]))
        self.assertEqual(counts["b002a_evidence.json"] + counts["b002b_evidence.json"], 13)
        self.assertEqual(counts["b002c_evidence.json"], 5)
        self.assertEqual(total, 18)

    def test_modified_price_digit_rejected_for_every_source_without_side_effects(self):
        tested_ab = 0
        tested_all = 0
        for name, evidence in self.evidences.items():
            for source in evidence["sources"]:
                sid = source["source_id"]
                extracted = self.fixture / source["extracted_text_path"]
                original = extracted.read_bytes()
                try:
                    mutated = self._mutate_price_digit_bytes(original, evidence, sid)
                    extracted.write_bytes(mutated)
                    self.assertNotEqual(extracted.read_bytes(), original)
                    inv_before = json.dumps(self.inventory, sort_keys=True, ensure_ascii=False)
                    db_before = hashlib.sha256(atlas.INVENTORY_DB.read_bytes()).hexdigest()
                    with self.assertRaises(ValueError) as ctx:
                        atlas._validate_evidence(evidence, self.inventory, root=self.fixture)
                    message = str(ctx.exception)
                    self.assertIn(sid, message)
                    self.assertIn("extracted_text", message)
                    with self.assertRaises(ValueError):
                        atlas.apply_evidence(self.inventory, evidence, dry_run=True, root=self.fixture)
                    self.assertEqual(json.dumps(self.inventory, sort_keys=True, ensure_ascii=False), inv_before)
                    self.assertEqual(hashlib.sha256(atlas.INVENTORY_DB.read_bytes()).hexdigest(), db_before)
                    tested_all += 1
                    if name in ("b002a_evidence.json", "b002b_evidence.json"):
                        tested_ab += 1
                finally:
                    extracted.write_bytes(original)
        self.assertEqual(tested_ab, 13)
        self.assertEqual(tested_all, 18)

    def test_negative_artifact_matrix_for_every_source(self):
        for name, evidence in self.evidences.items():
            for source in evidence["sources"]:
                sid = source["source_id"]
                pdf = self.fixture / source["artifact_path"]
                extracted = self.fixture / source["extracted_text_path"]
                has_pdf = pdf.is_file()
                pdf_original = pdf.read_bytes() if has_pdf else b""
                text_original = extracted.read_bytes()
                try:
                    # Invalid extraction is always rejected (valid PDF when present).
                    extracted.write_bytes(self._mutate_price_digit_bytes(text_original, evidence, sid))
                    with self.assertRaises(ValueError) as ctx:
                        atlas._validate_evidence(evidence, self.inventory, root=self.fixture)
                    self.assertIn(sid, str(ctx.exception))
                    self.assertIn("extracted_text", str(ctx.exception))
                    extracted.write_bytes(text_original)

                    if has_pdf:
                        # 1. Invalid PDF + valid extraction -> reject on original_pdf.
                        pdf.write_bytes(pdf_original[:-1] + bytes([pdf_original[-1] ^ 0xFF]))
                        with self.assertRaises(ValueError) as ctx:
                            atlas._validate_evidence(evidence, self.inventory, root=self.fixture)
                        self.assertIn(sid, str(ctx.exception))
                        self.assertIn("original_pdf", str(ctx.exception))
                        pdf.write_bytes(pdf_original)

                        # 3. Both invalid -> reject.
                        pdf.write_bytes(pdf_original[:-1] + bytes([pdf_original[-1] ^ 0xFF]))
                        extracted.write_bytes(self._mutate_price_digit_bytes(text_original, evidence, sid))
                        with self.assertRaises(ValueError) as ctx:
                            atlas._validate_evidence(evidence, self.inventory, root=self.fixture)
                        self.assertIn(sid, str(ctx.exception))
                        pdf.write_bytes(pdf_original)
                        extracted.write_bytes(text_original)

                        # 4. PDF present, declared extraction missing -> reject.
                        extracted.unlink()
                        with self.assertRaises(ValueError) as ctx:
                            atlas._validate_evidence(evidence, self.inventory, root=self.fixture)
                        self.assertIn(sid, str(ctx.exception))
                        self.assertIn("extracted_text", str(ctx.exception))
                        extracted.write_bytes(text_original)

                    # 5. Both unavailable -> reject.
                    if pdf.exists():
                        pdf.unlink()
                    extracted.unlink()
                    with self.assertRaises(ValueError) as ctx:
                        atlas._validate_evidence(evidence, self.inventory, root=self.fixture)
                    self.assertIn(sid, str(ctx.exception))
                    self.assertIn("unavailable", str(ctx.exception))
                    if has_pdf:
                        pdf.write_bytes(pdf_original)
                    extracted.write_bytes(text_original)

                    # 6. PDF absent, valid extraction -> permitted text-only fallback.
                    if pdf.exists():
                        pdf.unlink()
                    accepted, checks = atlas._validate_evidence(evidence, self.inventory, root=self.fixture)
                    check = next(c for c in checks if c["source_id"] == sid)
                    self.assertEqual(check["verification"], "extracted_text")
                    self.assertFalse(check["original_artifact_available"])
                    self.assertTrue(check["extracted_text_verified"])
                    self.assertTrue(any(item["observation"].get("source_artifact_available") is False
                                        for item in accepted
                                        if sid in item["observation"]["source_id"]))
                finally:
                    if has_pdf:
                        pdf.write_bytes(pdf_original)
                    extracted.write_bytes(text_original)

    def test_explicit_pdf_only_contract_is_supported_but_still_requires_pdf(self):
        evidence = copy.deepcopy(self.evidences["b002a_evidence.json"])
        source = evidence["sources"][0]
        sid = source["source_id"]
        if not (self.fixture / source["artifact_path"]).is_file():
            self.skipTest(f"original PDF unavailable in checkout for {sid}")
        evidence["sources"] = [source]
        evidence["observations"] = [o for o in evidence["observations"] if o["source_id"] == sid]
        source["pdf_only_evidence"] = True
        source.pop("extracted_text_path", None)
        source.pop("extracted_text_sha256", None)
        accepted, checks = atlas._validate_evidence(evidence, self.inventory, root=self.fixture)
        self.assertEqual(checks[0]["verification"], "source_artifact")
        self.assertTrue(checks[0]["original_artifact_available"])
        self.assertFalse(checks[0]["extracted_text_verified"])
        self.assertEqual(len(accepted), len(evidence["observations"]))
        pdf = self.fixture / source["artifact_path"]
        original = pdf.read_bytes()
        try:
            pdf.unlink()
            with self.assertRaises(ValueError) as ctx:
                atlas._validate_evidence(evidence, self.inventory, root=self.fixture)
            self.assertIn(sid, str(ctx.exception))
            self.assertIn("original_pdf", str(ctx.exception))
        finally:
            pdf.write_bytes(original)
        bad = copy.deepcopy(evidence)
        bad["sources"][0]["extracted_text_path"] = source.get("extracted_text_path") or "x.txt"
        with self.assertRaises(ValueError):
            atlas._validate_evidence(bad, self.inventory, root=self.fixture)


class SqliteParityAndReconciliationTests(unittest.TestCase):
    """EO3-02: JSON/SQLite provenance parity, safe reconciliation and read-only modes."""

    R5_IDS = (
        "renault.r5.evolution-120-ps-urban-range.fwd.my2026.bev",
        "renault.r5.techno-120-ps-urban-range.fwd.my2026.bev",
        "renault.r5.techno-150-ps-comfort-range.fwd.my2026.bev",
        "renault.r5.iconic-five-150-ps-comfort-range.fwd.my2026.bev",
        "renault.r5.roland-garros-150-ps-comfort-range.fwd.my2026.bev",
    )

    def setUp(self):
        self.inventory = atlas.load_inventory()
        self.tmp = Path(tempfile.mkdtemp(prefix="pa-sqlite-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def _copy_db(self):
        dst = self.tmp / "carautopsy.db"
        shutil.copy2(atlas.INVENTORY_DB, dst)
        return dst

    def _rows_by_id(self, db):
        conn = sqlite3.connect(str(db))
        conn.row_factory = sqlite3.Row
        try:
            return {r["id"]: dict(r) for r in conn.execute("SELECT * FROM market_observations ORDER BY id")}
        finally:
            conn.close()

    def test_real_database_has_zero_explained_mismatches_and_five_r5_source_markets(self):
        audit = atlas.audit_parity(self.inventory)
        self.assertEqual(audit["TOTAL_JSON_OBSERVATIONS"], audit["TOTAL_SQLITE_OBSERVATIONS"])
        self.assertEqual(audit["MISSING_SQLITE_ROWS"], 0)
        self.assertEqual(audit["UNEXPECTED_SQLITE_ROWS"], 0)
        self.assertEqual(audit["FIELD_MISMATCHES"], 0)
        self.assertEqual(audit["UNEXPLAINED_NULL_VALUES"], 0)
        self.assertEqual(audit["integrity_check"], "ok")
        self.assertEqual(audit["foreign_key_violations"], 0)
        conn = sqlite3.connect(f"file:{atlas.INVENTORY_DB.as_posix()}?mode=ro", uri=True)
        try:
            rows = conn.execute(
                "SELECT config_id, source_market FROM market_observations WHERE source_ids_json LIKE '%R-INT-031%' ORDER BY config_id"
            ).fetchall()
        finally:
            conn.close()
        self.assertEqual(len(rows), 5)
        self.assertEqual(sorted(r[0] for r in rows), sorted(self.R5_IDS))
        self.assertTrue(all(r[1] == "AT" for r in rows))
        self.assertEqual(len(atlas._validate_evidence(
            json.loads((atlas.OUT_DIR / "b002a_evidence.json").read_text(encoding="utf-8")), self.inventory)[0]), 14)

    def test_reconcile_repairs_only_five_renault_rows_and_is_idempotent(self):
        db = self._copy_db()
        conn = sqlite3.connect(str(db))
        try:
            ids = [r[0] for r in conn.execute(
                "SELECT id FROM market_observations WHERE config_id IN (%s) AND source_ids_json LIKE '%%R-INT-031%%'"
                % ",".join("?" for _ in self.R5_IDS), self.R5_IDS).fetchall()]
            self.assertEqual(len(ids), 5)
            conn.executemany("UPDATE market_observations SET source_market=NULL WHERE id=?", [(i,) for i in ids])
            conn.commit()
        finally:
            conn.close()
        before = self._rows_by_id(db)
        stats = atlas.reconcile_sqlite(self.inventory, db)
        self.assertEqual(stats["updated"], 5)
        self.assertEqual(stats["inserted"], 0)
        self.assertEqual(len(stats["updated_fields"]), 5)
        after = self._rows_by_id(db)
        self.assertEqual(len(after), len(before))
        changed_ids = {rid for rid in after if after[rid] != before[rid]}
        changed = {rid: (before[rid]["source_market"], after[rid]["source_market"]) for rid in sorted(changed_ids)}
        self.assertEqual(len(changed_ids), 5)
        self.assertTrue(all(b is None and a == "AT" for b, a in changed.values()), changed)
        self.assertTrue(all(rid in ids for rid in changed_ids))
        # No foreign-market/BDP source_market was modified.
        before_bdp = {rid: r for rid, r in before.items() if (r.get("price_basis") or "").lower() == "bdp"}
        after_bdp = {rid: after[rid] for rid in before_bdp}
        self.assertEqual(before_bdp, after_bdp)
        audit = atlas.audit_parity(self.inventory, db)
        self.assertEqual(audit["FIELD_MISMATCHES"], 0)
        self.assertEqual(audit["UNEXPLAINED_NULL_VALUES"], 0)
        self.assertEqual(audit["MISSING_SQLITE_ROWS"], 0)
        self.assertEqual(audit["UNEXPECTED_SQLITE_ROWS"], 0)
        self.assertEqual(audit["integrity_check"], "ok")
        self.assertEqual(audit["foreign_key_violations"], 0)
        again = atlas.reconcile_sqlite(self.inventory, db)
        self.assertEqual(again["inserted"], 0)
        self.assertEqual(again["updated"], 0)
        self.assertEqual(atlas.audit_parity(self.inventory, db)["FIELD_MISMATCHES"], 0)

    def test_ambiguous_collision_is_quarantined_not_blanket_updated(self):
        db = self._copy_db()
        target = self.R5_IDS[0]
        conn = sqlite3.connect(str(db))
        try:
            row = conn.execute(
                "SELECT * FROM market_observations WHERE config_id=? AND source_ids_json LIKE '%R-INT-031%'",
                (target,),
            ).fetchone()
            columns = [d[0] for d in conn.execute("SELECT * FROM market_observations LIMIT 0").description]
            rec = dict(zip(columns, row))
            conn.execute("UPDATE market_observations SET source_market=NULL WHERE id=?", (rec["id"],))
            placeholders = ",".join("?" for _ in columns if _ != "id")
            vals = [rec[c] for c in columns if c != "id"]
            vals[columns.index("source_market") - (1 if columns.index("source_market") > columns.index("id") else 0)] = None
            conn.execute(
                "INSERT INTO market_observations (%s) VALUES (%s)" % (
                    ",".join(c for c in columns if c != "id"), placeholders),
                vals,
            )
            conn.commit()
            dup_ids = [r[0] for r in conn.execute(
                "SELECT id FROM market_observations WHERE config_id=? AND source_ids_json LIKE '%R-INT-031%' ORDER BY id",
                (target,),
            ).fetchall()]
            self.assertEqual(len(dup_ids), 2)
        finally:
            conn.close()
        before = self._rows_by_id(db)
        stats = atlas.reconcile_sqlite(self.inventory, db)
        after = self._rows_by_id(db)
        for rid in dup_ids:
            self.assertEqual(before[rid]["source_market"], None)
            self.assertEqual(after[rid]["source_market"], None)
            self.assertEqual(before[rid], after[rid])
        collisions = [c for c in stats["ambiguous_collisions"] if c["config_id"] == target]
        self.assertTrue(collisions)
        self.assertEqual(sorted(collisions[0]["matched_row_ids"]), sorted(dup_ids))
        self.assertGreaterEqual(len(collisions[0]["matched_row_ids"]), 2)

    def test_dry_run_and_no_db_are_read_only_for_inventory_csv_and_sqlite(self):
        inv = self.tmp / "inventory.json"
        db = self._copy_db()
        csv = self.tmp / "rosetta.csv"
        out = self.tmp / "out"
        shutil.copy2(atlas.INVENTORY, inv)
        shutil.copy2(atlas.CSV, csv)
        hashes = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in (inv, db, csv, atlas.INVENTORY_DB)}
        evidence_a = atlas.OUT_DIR / "b002a_evidence.json"
        evidence_c = atlas.OUT_DIR / "b002c_evidence.json"
        self.assertEqual(atlas.main(["dry-run", "--inventory", str(inv), "--evidence", str(evidence_a),
                                     "--out-dir", str(out), "--db", str(db), "--csv", str(csv)]), 0)
        for p in hashes:
            self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(), hashes[p], str(p))
        self.assertTrue((out / "b005_dry_run_receipt.json").exists())
        self.assertEqual(atlas.main(["apply", "--inventory", str(inv), "--evidence", str(evidence_c),
                                     "--out-dir", str(out), "--db", str(db), "--csv", str(csv), "--no-db"]), 0)
        for p in hashes:
            self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(), hashes[p], str(p))
        # Pure apply_evidence(dry_run=False) without db_path cannot mutate any database.
        pure = atlas.apply_evidence(self.inventory, json.loads(evidence_c.read_text(encoding="utf-8")), dry_run=False)
        self.assertEqual(pure["added_observations"], 0)
        self.assertEqual(hashlib.sha256(atlas.INVENTORY_DB.read_bytes()).hexdigest(), hashes[atlas.INVENTORY_DB])
        self.assertEqual(hashlib.sha256(db.read_bytes()).hexdigest(), hashes[db])

    def test_apply_with_db_reconciles_and_second_apply_changes_zero_records(self):
        inv = self.tmp / "inventory.json"
        db = self._copy_db()
        csv = self.tmp / "rosetta.csv"
        out = self.tmp / "out"
        shutil.copy2(atlas.INVENTORY, inv)
        shutil.copy2(atlas.CSV, csv)
        conn = sqlite3.connect(str(db))
        try:
            conn.execute("UPDATE market_observations SET source_market=NULL "
                         "WHERE config_id IN (%s) AND source_ids_json LIKE '%%R-INT-031%%'"
                         % ",".join("?" for _ in self.R5_IDS), self.R5_IDS)
            conn.commit()
        finally:
            conn.close()
        evidence_a = atlas.OUT_DIR / "b002a_evidence.json"
        self.assertEqual(atlas.main(["apply", "--inventory", str(inv), "--evidence", str(evidence_a),
                                     "--out-dir", str(out), "--db", str(db), "--csv", str(csv)]), 0)
        rows_after_first = self._rows_by_id(db)
        self.assertEqual(atlas.audit_parity(self.inventory, db)["FIELD_MISMATCHES"], 0)
        self.assertEqual(atlas.main(["apply", "--inventory", str(inv), "--evidence", str(evidence_a),
                                     "--out-dir", str(out), "--db", str(db), "--csv", str(csv)]), 0)
        self.assertEqual(self._rows_by_id(db), rows_after_first)
        audit = atlas.audit_parity(self.inventory, db)
        self.assertEqual(audit["FIELD_MISMATCHES"], 0)
        self.assertEqual(audit["UNEXPLAINED_NULL_VALUES"], 0)
        self.assertEqual(audit["integrity_check"], "ok")
        self.assertEqual(audit["foreign_key_violations"], 0)
        receipt = json.loads((out / "b005_integration_receipt.json").read_text(encoding="utf-8"))
        self.assertEqual(receipt["added_observations"], 0)
        self.assertEqual(receipt["duplicates_rejected"], 14)
        self.assertEqual(receipt["sqlite_reconciliation"]["updated"], 0)
        self.assertEqual(receipt["sqlite_reconciliation"]["inserted"], 0)


if __name__ == "__main__":
    unittest.main()
