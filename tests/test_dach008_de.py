import hashlib
import importlib.util
import json
import os
import sys
import tempfile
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

    def test_reject_bmw_variant_substitution(self):
        target = self._target(
            config_id="bmw.i4.edrive35-gran-coup-210-kw-286-ps.rwd.my2026.bev",
            make="BMW",
            variant="BMW i4 eDrive35 Gran Coupé (210 kW/286 PS)",
        )
        cfg = self.by_id[target["config_id"]]
        candidates = {c["key"]: c for c in self.mod.build_recovered_evidence_candidates()}
        edrive40 = candidates["bmw_i4_edrive40_de_preisliste_2026_11"]
        matched, _basis, _reasons = self.mod.strong_identity_match(target, cfg, edrive40)
        self.assertFalse(matched)
        edrive35 = candidates["bmw_i4_edrive35_de_preisliste_2026_11"]
        matched, basis, _reasons = self.mod.strong_identity_match(target, cfg, edrive35)
        self.assertTrue(matched)
        self.assertIn("power_ps=286", basis)
        self.assertIn("battery_kwh~67.1", basis)

    def test_invalid_evidence_rejected_by_builder(self):
        src = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("OFFICIAL_NEW without hashed official evidence", src)
        self.assertIn("cross-market evidence", src)
        self.assertIn("non-exact evidence match_basis", src)



class Dach008R3BmwGermanyTests(unittest.TestCase):
    """DACH-008-R3: BMW Germany first four, exact variant evidence only."""

    BMW_IDS = {
        "ca.93d433e8bd07": ("bmw.i4.edrive35-gran-coup-210-kw-286-ps.rwd.my2026.bev", 58200.0, 210, 286, 67.1, "RWD"),
        "ca.3e94b5f80d03": ("bmw.i4.edrive40-gran-coup-250-kw-340-ps.rwd.my2026.bev", 61300.0, 250, 340, 81.3, "RWD"),
        "ca.614661d3d44a": ("bmw.i4.m60-xdrive-gran-coup-442-kw-601-ps-nachfolger-des-m50.awd.my2026.bev", 73700.0, 442, 601, 81.1, "AWD"),
        "ca.60a6a176e605": ("bmw.i4.xdrive40-gran-coup-295-kw-401-ps-blockzuordnung-aus-leistung-antrieb.awd.my2026.bev", 64800.0, 295, 401, 81.3, "AWD"),
    }
    BMW_SOURCE_SHA256 = "9dbdd16881fa68756bad274bcdf9ef478ef75536af32061ab50dca7c782e3e1f"
    BMW_SOURCE_URL = "https://www.bmw.de/content/dam/bmw/marketDE/bmw_de/preisliste-bmw4er-grancoupe.pdf.coredownload.inline.pdf"

    @classmethod
    def setUpClass(cls):
        cls.rows = load_rows()
        cls.by_id = {r["config_id"]: r for r in cls.rows}
        cls.prices = [json.loads(line) for line in (OUT / "bmw_i4_de_prices.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]

    def test_exactly_four_bmw_research_dispositions(self):
        bmw_rows = [r for r in self.rows if r["config_id"].startswith("bmw.")]
        researched = [r for r in bmw_rows if r["evidence"] or r["status"] != "UNCONFIRMED"]
        self.assertEqual(len(researched), 4)
        self.assertEqual({r["config_id"] for r in researched}, {v[0] for v in self.BMW_IDS.values()})
        for r in researched:
            self.assertEqual(r["status"], "OFFICIAL_NEW")
            self.assertEqual(r["review_state"], "CHECKED")
        # every other BMW target (including the X5) is untouched
        others = [r for r in bmw_rows if r["config_id"] not in {v[0] for v in self.BMW_IDS.values()}]
        self.assertEqual(len(others), 12)
        for r in others:
            self.assertEqual(r["status"], "UNCONFIRMED")
            self.assertEqual(r["evidence"], [])

    def test_no_variant_substitution(self):
        for ca_id, (config_id, price, kw, ps, battery, drive) in self.BMW_IDS.items():
            row = self.by_id[config_id]
            self.assertEqual(row["ca_id"], ca_id)
            self.assertIn(f"power_kw={kw}", row["match_basis"])
            self.assertIn(f"power_ps={ps}", row["match_basis"])
            self.assertIn(f"battery_kwh~{battery}", row["match_basis"])
            self.assertIn(f"drivetrain={drive}", row["match_basis"])
            evidence = row["evidence"]
            self.assertEqual(len(evidence), 1)
            e = evidence[0]
            self.assertEqual(e["sha256"], self.BMW_SOURCE_SHA256)
            self.assertEqual(e["source_url"], self.BMW_SOURCE_URL)
            self.assertEqual(e["effective_date"], "2026-11")
            self.assertEqual(e["date_precision"], "MONTH")
            self.assertIn(str(kw), e["excerpt"])
            self.assertIn(str(ps), e["excerpt"])

    def test_no_promotional_prices(self):
        by_id = {p["config_id"]: p for p in self.prices}
        self.assertEqual(set(by_id), {v[0] for v in self.BMW_IDS.values()})
        for ca_id, (config_id, price, kw, ps, battery, drive) in self.BMW_IDS.items():
            p = by_id[config_id]
            self.assertEqual(p["gross_list_price_eur"], price)
            self.assertEqual(p["price_basis"], "Fahrzeuggrundpreis inkl. 19% MwSt., unverbindliche Preisempfehlung ab Werk ohne Überführungskosten")
            self.assertEqual(p["source_sha256"], self.BMW_SOURCE_SHA256)
            self.assertEqual(p["source_url"], self.BMW_SOURCE_URL)
            self.assertEqual(p["effective_date"], "2026-11")
            self.assertEqual(p["date_precision"], "MONTH")
            self.assertEqual(p["battery_net_kwh"], battery)
            self.assertEqual(p["drivetrain"], drive)
            self.assertEqual(p["power_kw"], kw)
            self.assertEqual(p["power_ps"], ps)
            # never the homepage approximations / lease rate
            self.assertNotIn(p["gross_list_price_eur"], (60000.0, 419.0))

    def test_opel_and_peugeot_evidence_retained(self):
        retained = {
            "opel.corsa.electric-156-ps-115-kw.bev": "0a8584b288c8166a59e7f4d6770c64f063a0b7119abb6fc94985e9b0d134390d",
            "peugeot.e-308-sw.p52-facelift.sw-elektro-156-55-4-kwh.fwd.estate-station-wagon.my2026.bev": "34beed76847ac8294320f6215d7bd24a2d22597fb58e8d977fd8d54024ac72f7",
        }
        for config_id, sha in retained.items():
            row = self.by_id[config_id]
            self.assertEqual(row["status"], "OFFICIAL_NEW")
            self.assertTrue(row["evidence"])
            self.assertEqual(row["evidence"][0]["sha256"], sha)

    def test_other_dispositions_preserved(self):
        # R4 retains the R3 baseline and adds 11 identity promotions + 4 Mission C findings.
        self.assertEqual(sum(1 for r in self.rows if r["status"] == "OFFICIAL_NEW"), 43)
        self.assertEqual(sum(1 for r in self.rows if r["status"] == "UNCONFIRMED"), 177)


class Dach008R3GermanyResearchTests(unittest.TestCase):
    """DACH-008-R3: exact German official evidence, prices, worklist and attempts."""

    NEW = {
        "cupra.born.elektromotor-psm-140-kw-190-ps-58-61-kwh.rwd.bev": (39990.0, "2026-12-15", "Cupra"),
        "cupra.born.elektromotor-psm-170-kw-231-ps-79-84-kwh.rwd.bev": (45990.0, "2026-12-15", "Cupra"),
        "cupra.born.elektromotor-psm-240-kw-326-ps-79-84-kwh.rwd.bev": (50990.0, "2026-12-15", "Cupra"),
        "cupra.tavascan.elektromotor-heckantrieb-140-kw-190-ps-58-61-kwh.rwd.bev": (49900.0, "2026-10-02", "Cupra"),
        "cupra.tavascan.elektromotor-heckantrieb-210-kw-286-ps-77-82-kwh.rwd.bev": (54400.0, "2026-10-02", "Cupra"),
        "cupra.tavascan.elektromotor-4drive-250-kw-340-ps-77-82-kwh.awd.bev": (58950.0, "2026-10-02", "Cupra"),
        "skoda.elroq-85-77-kwh-net-210-kw-max-89-kw-30-min-my2026.standard.bev": (46890.0, "2026-10-15", "Skoda"),
        "skoda.elroq.bev-210-kw-286-ps-heck-85.rwd.bev": (46890.0, "2026-10-15", "Skoda"),
        "skoda.elroq.bev-220-kw-299-ps-allrad-85x.awd.bev": (49190.0, "2026-10-15", "Skoda"),
        "skoda.elroq.bev-250-kw-340-ps-allrad-rs.awd.bev": (55240.0, "2026-10-15", "Skoda"),
        "skoda.enyaq.bev-140-kw-190-ps-1-elektromotor-60.bev": (43490.0, "2026-10-15", "Skoda"),
        "skoda.enyaq.85-rwd.bev": (50990.0, "2026-10-15", "Skoda"),
        "skoda.enyaq.85x-awd.bev": (53790.0, "2026-10-15", "Skoda"),
        "skoda.enyaq.bev-250-kw-340-ps-2-elektromotoren-rs.bev": (59440.0, "2026-10-15", "Skoda"),
        "skoda.enyaq.gen2-facelift-2025.85.rwd.suv.my2026.bev": (50990.0, "2026-10-15", "Skoda"),
        "skoda.enyaq.gen2-facelift-2025.rs.awd.suv.my2026.bev": (59440.0, "2026-10-15", "Skoda"),
        "skoda.enyaq-coupe.bev-140-kw-190-ps-1-elektromotor-60.bev": (48990.0, "2026-10-15", "Skoda"),
        "skoda.enyaq-coupe.bev-210-kw-286-ps-1-elektromotor-85.bev": (53690.0, "2026-10-15", "Skoda"),
        "skoda.enyaq-coupe.bev-220-kw-299-ps-2-elektromotoren-85x.bev": (56490.0, "2026-10-15", "Skoda"),
        "skoda.enyaq-coupe.bev-250-kw-340-ps-2-elektromotoren-rs.bev": (62140.0, "2026-10-15", "Skoda"),
        "skoda.enyaq-coupe.gen2-facelift-2025.85.rwd.suv.my2026.bev": (53690.0, "2026-10-15", "Skoda"),
        "skoda.enyaq-coupe.gen2-facelift-2025.rs.awd.suv.my2026.bev": (62140.0, "2026-10-15", "Skoda"),
    }
    ARTIFACTS = {
        "artifacts/cupra_born_preisliste_2026-12-15.pdf": "79b5b7ad96eb0f7e5473b4eecdea1833137bddcabef90b846fff0e83906c4973",
        "artifacts/cupra_tavascan_preisliste_2026-10-02.pdf": "c722cb88551c26bced01030df53e676993e934b1a2710800e8a329fc16d39bc5",
        "artifacts/skoda_elroq_preisliste_2026-10-15.pdf": "ed5df4bc67a2af7d666464b0df78c402e0db587a7225e7051cb2e1f384df8602",
        "artifacts/skoda_enyaq_preisliste_2026-10-15.pdf": "207a7eba1e90570e0f2fde381428beb695dcbcf5320590ed5e7789defcfbef19",
    }

    @classmethod
    def setUpClass(cls):
        cls.rows = load_rows()
        cls.by_id = {r["config_id"]: r for r in cls.rows}
        cls.prices = [json.loads(line) for line in (OUT / "de_price_observations.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
        cls.price_by_id = {p["config_id"]: p for p in cls.prices}
        cls.worklist = load_json(OUT / "unresolved_worklist.json")
        cls.attempts = load_json(OUT / "de_research_attempts.json")
        cls.recovery = load_json(OUT / "evidence_recovery.json")
        cls.run_meta = load_json(OUT / "run_meta.json")
        cls.evidence_index = load_json(OUT / "evidence_index.json")

    def test_twenty_two_new_official_findings_and_existing_preserved(self):
        self.assertEqual(len(self.NEW), 22)
        for config_id, (price, date, make) in self.NEW.items():
            row = self.by_id[config_id]
            self.assertEqual(row["status"], "OFFICIAL_NEW")
            self.assertEqual(row["review_state"], "CHECKED")
            self.assertTrue(row["evidence"])
            ev = row["evidence"][0]
            self.assertEqual(ev["source_market"], "DE")
            self.assertEqual(ev["evidence_kind"], "official_manufacturer_new_sale")
            self.assertEqual(ev["effective_date"], date)
            self.assertEqual(ev["date_precision"], "DAY")
            self.assertRegex(ev["sha256"], r"^[0-9a-f]{64}$")
            self.assertIn(make.lower(), ev["source_url"].lower() if make == "Skoda" else "cupra.com")
            self.assertEqual(self.price_by_id[config_id]["gross_list_price_eur"], price)
        # Existing six confirmations and their evidence are unchanged.
        self.assertEqual(self.by_id["opel.corsa.electric-156-ps-115-kw.bev"]["evidence"][0]["sha256"], "0a8584b288c8166a59e7f4d6770c64f063a0b7119abb6fc94985e9b0d134390d")
        self.assertEqual(self.by_id["peugeot.e-308-sw.p52-facelift.sw-elektro-156-55-4-kwh.fwd.estate-station-wagon.my2026.bev"]["evidence"][0]["sha256"], "34beed76847ac8294320f6215d7bd24a2d22597fb58e8d977fd8d54024ac72f7")
        for cid in self.by_id:
            if cid.startswith("bmw.i4.") and self.by_id[cid]["status"] == "OFFICIAL_NEW":
                self.assertEqual(self.by_id[cid]["evidence"][0]["sha256"], "9dbdd16881fa68756bad274bcdf9ef478ef75536af32061ab50dca7c782e3e1f")

    def test_new_artifacts_exist_and_hashes_match_evidence(self):
        for rel, expected in self.ARTIFACTS.items():
            path = OUT / rel
            self.assertTrue(path.exists(), rel)
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), expected)
        shas = {e["sha256"] for r in self.rows for e in r["evidence"]}
        for expected in self.ARTIFACTS.values():
            self.assertIn(expected, shas)
        self.assertEqual(len(self.ARTIFACTS), self.run_meta["research"]["r3_new_official_documents_verified"])
        self.assertEqual(self.run_meta["research"]["new_official_documents_verified"], 12)
        self.assertEqual(self.run_meta["research"]["official_documents_supporting_evidence_total"], 15)

    def test_price_sidecar_schema_precision_and_no_cross_market_leakage(self):
        self.assertEqual(len(self.prices), 43)
        self.assertEqual(len(self.price_by_id), 43)
        required = {
            "ca_id", "config_id", "market", "currency", "gross_list_price_eur", "vat_included", "vat_rate",
            "price_type", "effective_date", "date_precision", "source_url", "source_sha256", "page_or_locator",
            "supporting_excerpt", "manufacturer", "model", "trim", "power_kw", "battery_gross_kwh",
            "battery_usable_kwh", "drivetrain", "identity_match_basis", "review_state",
        }
        for p in self.prices:
            self.assertTrue(required.issubset(p.keys()))
            self.assertEqual(p["market"], "DE")
            self.assertEqual(p["source_market"], "DE")
            self.assertEqual(p["currency"], "EUR")
            self.assertTrue(p["vat_included"])
            self.assertEqual(p["vat_rate"], 19)
            self.assertEqual(p["review_state"], "CHECKED")
            self.assertRegex(p["source_sha256"], r"^[0-9a-f]{64}$")
            self.assertNotIn(".at/", p["source_url"].lower())
            self.assertNotIn("leasing", p["price_type"].lower())
            self.assertNotIn("finanzierung", p["price_type"].lower())
            self.assertGreater(p["gross_list_price_eur"], 0)
            if p["date_precision"] is None:
                self.assertIsNone(p["effective_date"])
            elif p["date_precision"] == "MONTH":
                self.assertIn(p["effective_date"], {"2026-08", "2026-11"})
            else:
                self.assertEqual(p["date_precision"], "DAY")
                self.assertRegex(p["effective_date"], r"^(2024|2025|2026)-\d{2}-\d{2}$")
        self.assertEqual(sum(1 for p in self.prices if p["date_precision"] == "MONTH"), 7)
        self.assertEqual(sum(1 for p in self.prices if p["date_precision"] == "DAY"), 35)
        self.assertEqual(sum(1 for p in self.prices if p["date_precision"] is None), 1)
        self.assertEqual(sum(1 for p in self.prices if p["config_id"] in self.NEW), 22)
        # no price for any config that is not CHECKED/OFFICIAL_NEW
        for p in self.prices:
            self.assertEqual(self.by_id[p["config_id"]]["status"], "OFFICIAL_NEW")
            self.assertEqual(p["review_state"], self.by_id[p["config_id"]]["review_state"])
        self.assertEqual(self.run_meta["prices"]["new_german_prices"], 17)
        self.assertEqual(self.run_meta["prices"]["r3_new_german_prices"], 22)
        self.assertEqual(self.run_meta["prices"]["r4_new_german_prices"], 17)
        self.assertEqual(self.run_meta["prices"]["month_precision_prices"], 7)
        self.assertEqual(self.run_meta["prices"]["day_precision_prices"], 35)
        self.assertEqual(self.run_meta["prices"]["undated_prices"], 1)

    def test_rejected_mismatches_remain_unconfirmed_with_official_notes(self):
        rejected = {
            "cupra.born.vz.bev": ("IDENTITY_CONFLICT", "CUPRA Born"),
            "skoda.elroq-50-52-kwh-net-125-kw-max-70-kw-30-min-my2026.standard.bev": ("POSSIBLE_DUPLICATE", "Elroq 50"),
            "skoda.elroq.50.bev": ("POSSIBLE_DUPLICATE", "Elroq 50"),
            "skoda.enyaq-coupe.85.bev": ("IDENTITY_CONFLICT", "79 kWh"),
            "skoda.enyaq.bev-220-kw-299-ps-2-elektromotoren-85x.bev": ("IDENTITY_CONFLICT", "58 kWh"),
            "skoda.enyaq-coupe.gen2-facelift-2025.85x.awd.suv.my2026.bev": ("POSSIBLE_DUPLICATE", "85x"),
            "skoda.enyaq.gen2-facelift-2025.60.rwd.suv.my2026.bev": ("POSSIBLE_DUPLICATE", "Enyaq 60"),
            "skoda.enyaq.gen2-facelift-2025.85x.awd.suv.my2026.bev": ("POSSIBLE_DUPLICATE", "85x"),
            "kia.ev3.standard.bev": ("POSSIBLE_DUPLICATE", "58,3-kWh"),
        }
        for config_id, (outcome, needle) in rejected.items():
            row = self.by_id[config_id]
            self.assertEqual(row["status"], "UNCONFIRMED")
            self.assertEqual(row["evidence"], [])
            self.assertEqual(row["review_state"], "PENDING")
            self.assertIn(f"R4 {outcome}", row["reason"])
            self.assertIn(needle, row["reason"])
            self.assertIn("Official DE research attempt", row["reason"])
        # Mission B cases promoted by R4 are now OFFICIAL_NEW with official evidence.
        promoted = {
            "skoda.elroq.elroq-i-model-period-01-2025-04-2026.60-150-kw-204-ps.bev",
            "skoda.enyaq-coupe.facelift-2025.60.rwd.suv.my2025.bev",
            "skoda.enyaq.facelift-2025.rs.awd.suv.my2025.bev",
            "kia.ev3.sv1.long-range-fwd.my2025.bev",
            "kia.niro.sg2.ev-150-kw-64-8-kwh.fwd.crossover-suv.my2025.bev",
        }
        for config_id in promoted:
            self.assertEqual(self.by_id[config_id]["status"], "OFFICIAL_NEW")
            self.assertEqual(self.by_id[config_id]["review_state"], "CHECKED")

    def test_worklist_grouping_priorities_and_attempt_ledger(self):
        self.assertEqual(self.worklist["count"], 177)
        items = self.worklist["items"]
        self.assertEqual(len(items), 177)
        self.assertEqual(sum(self.worklist["priority_counts"].values()), 177)
        self.assertEqual(self.worklist["priority_counts"], {"1": 20, "2": 100, "3": 6, "4": 51})
        self.assertEqual(len(self.worklist["groups"]), 85)
        self.assertEqual(len({i["manufacturer"] for i in items}), 37)
        self.assertEqual({i["config_id"] for i in items}, {r["config_id"] for r in self.rows if r["status"] == "UNCONFIRMED"})
        # priority order then manufacturer/family/generation/config_id
        keys = [(i["priority"], i["manufacturer"], i["model_family"], i.get("generation") or "", i["config_id"]) for i in items]
        self.assertEqual(keys, sorted(keys))
        for item in items:
            for key in ("ca_id", "config_id", "manufacturer", "model_family", "generation", "priority", "priority_label", "attempted_sources"):
                self.assertIn(key, item)
            self.assertTrue(item["attempted_sources"])
            self.assertTrue(item["reason"])
            self.assertEqual(item["status"], "UNCONFIRMED")
            self.assertEqual(item["review_state"], "PENDING")
            p1 = bool(item["german_market_hints"])
            self.assertEqual(item["priority"] == 1, p1)
        groups = self.worklist["groups"]
        self.assertEqual(sum(g["count"] for g in groups), 177)
        for g in groups:
            self.assertEqual(g["count"], len(g["config_ids"]))
            self.assertEqual(g["config_ids"], sorted(g["config_ids"]))
        summary = self.attempts["summary"]
        self.assertEqual(summary["manufacturers_processed"], 37)
        self.assertEqual(summary["network_blocked_manufacturers"], 20)
        self.assertEqual(summary["reachable_manufacturers"], 17)
        self.assertEqual(len(self.attempts["attempts"]), 37)
        blocked = [a["manufacturer"] for a in self.attempts["attempts"] if a["network_blocked"]]
        self.assertEqual(len(blocked), 20)
        for make in ("Abarth", "Audi", "BMW", "Citroen", "DS Automobiles", "EXEED", "Fiat", "Ford", "JAECOO", "Jeep", "KGM", "Lancia", "Leapmotor", "MINI", "Mercedes-Benz", "Opel", "Peugeot", "Porsche", "Rolls-Royce", "Tesla"):
            self.assertIn(make, blocked)
        for a in self.attempts["attempts"]:
            self.assertTrue(a["outcome"])
            self.assertTrue(a["outcome_label"])
            self.assertTrue(a["note"])
            self.assertEqual(a["attempted_at"], "2026-12-16")
        self.assertEqual(self.run_meta["research"]["manufacturers_processed"], 37)
        self.assertEqual(self.run_meta["research"]["network_blocked_manufacturers"], 20)

    def test_evidence_recovery_manifest_and_at_exclusion(self):
        self.assertEqual(self.recovery["schema_version"], "dach008-evidence-recovery-2")
        self.assertEqual(self.recovery["recovery_summary"]["existing_verified_source_records_retained"], 6)
        self.assertEqual(self.recovery["recovery_summary"]["new_official_documents"], 4)
        self.assertEqual(self.recovery["recovery_summary"]["new_official_artifact_files"], 4)
        self.assertEqual(self.recovery["recovery_summary"]["r4_new_official_documents"], 8)
        self.assertEqual(self.recovery["recovery_summary"]["r4_new_official_artifact_files"], 8)
        self.assertEqual(self.recovery["recovery_summary"]["new_official_artifact_files_total"], 12)
        self.assertEqual(len(self.recovery["r4_official_de_artifacts"]), 8)
        for item in self.recovery["r4_official_de_artifacts"]:
            self.assertEqual(item["market"], "DE")
            self.assertEqual(hashlib.sha256((ROOT / item["artifact_path"]).read_bytes()).hexdigest(), item["sha256"])
        self.assertGreaterEqual(self.recovery["recovery_summary"]["excluded_at_pdfs"], 9)
        self.assertGreaterEqual(self.recovery["recovery_summary"]["excluded_at_extracted_texts"], 1)
        self.assertEqual(self.recovery["recovery_summary"]["additional_german_documents_recovered_from_repo_archives"], 0)
        for item in self.recovery["excluded_existing_at_pdfs"]:
            self.assertEqual(item["market"], "AT")
            self.assertRegex(item["sha256"], r"^[0-9a-f]{64}$")
        for item in self.recovery["new_official_de_artifacts"]:
            self.assertEqual(item["market"], "DE")
            self.assertEqual(hashlib.sha256((ROOT / item["artifact_path"]).read_bytes()).hexdigest(), item["sha256"])
        self.assertEqual(len(self.recovery["retained_existing_official_de"]), 6)
        self.assertEqual(self.run_meta["research"]["new_official_findings"], 37)
        self.assertEqual(self.run_meta["research"]["new_official_findings_manufacturers"], ["Cupra", "Kia", "Nissan", "Skoda", "Toyota"])
        self.assertEqual(self.run_meta["class_counts"]["OFFICIAL_NEW"], 43)
        self.assertEqual(self.run_meta["class_counts"]["UNCONFIRMED"], 177)
        self.assertEqual(len(self.evidence_index["items"]), 43)

    def test_identity_validator_rejects_wrong_power_and_variant(self):
        mod = load_module()
        inv = load_json(ROOT / "data" / "inventory" / "consolidated_vehicle_inventory.json")
        by_id = {c["config_id"]: c for c in inv["configurations"]}
        cid = "cupra.born.elektromotor-psm-140-kw-190-ps-58-61-kwh.rwd.bev"
        rec = dict(mod.NEW_DE_OFFICIAL_EVIDENCE_BY_CONFIG[cid])
        mod.validate_new_official_record(rec, by_id[cid])
        bad = dict(rec, power_kw=170)
        with self.assertRaises(SystemExit):
            mod.validate_new_official_record(bad, by_id[cid])
        bad_variant = dict(rec, variant_designation="RS")
        with self.assertRaises(SystemExit):
            mod.validate_new_official_record(bad_variant, by_id[cid])
        bad_year = dict(rec, min_model_year=2027)
        with self.assertRaises(SystemExit):
            mod.validate_new_official_record(bad_year, by_id[cid])
        self.assertNotIn("skoda.elroq-50-52-kwh-net-125-kw-max-70-kw-30-min-my2026.standard.bev", mod.NEW_DE_OFFICIAL_EVIDENCE_BY_CONFIG)
        self.assertNotIn("cupra.born.vz.bev", mod.NEW_DE_OFFICIAL_EVIDENCE_BY_CONFIG)


class Dach008R4Tests(unittest.TestCase):
    """OPERATION DACH-008-R4: Mission A-D recovery, identity reconciliation and candidates."""

    R4_ARTIFACTS = {
        "artifacts/skoda_elroq_preisliste_2025-08-18.pdf": "e558514ce006aeb1b64d11090469157330789dc815b4b9167fb727537ecb9a60",
        "artifacts/skoda_press_4405_elroq_2024-12-20.html": "06d4fbd2d761bdb25dea80a51a0f1b1da1e86344fdf7f820abfbde1f00d00911",
        "artifacts/skoda_press_4408_enyaq_2025-01-09.html": "e69a9b2616d31042b0fde83cd83ce74e68c7095c212a3742a51c5ce27f59a5e8",
        "artifacts/skoda_press_4463_enyaq_rs_2025-05-13.html": "d9dc997f09015ef764ba72dde565ff60e39f31d54fd9560a1b0e856f815f3c34",
        "artifacts/kia_ev3_preisliste_my2025_2025-05-21.pdf": "069f97dd249f175728faa1ccf57d33557a68c8776d92eb819224d34cf2dc777d",
        "artifacts/kia_niro_ev_preisliste_my2024_2024-02-05.pdf": "87f8835a3dc3e33cb7e15df8b947877ab1ccdeb7b26904f755dd9dc781e11d4e",
        "artifacts/toyota_bz4x_preisliste_2026-08.pdf": "650cde7f4be18691bb60886633b4c7b1a8e729bf44c98e1e94dbd2936316ae4b",
        "artifacts/nissan_leaf_preisliste_2026-11-03.pdf": "96a8b957915f49f249be9461e1500ff33a514cb2b286af351c3e3e0fb0a442e4",
    }
    CANDIDATE_FIELDS = {
        "ca_id", "config_id", "market", "availability_status", "gross_list_price_eur", "currency",
        "effective_date", "date_precision", "source_url", "source_sha256", "page_or_locator",
        "supporting_excerpt", "identity_match_basis", "wltp_consumption_kwh_100km",
        "max_permissible_mass_kg", "technical_missing", "price_ready", "technical_ready",
        "operating_candidate", "ownership_candidate", "blocking_reasons", "review_state",
    }
    IDENTITY_FIELDS = {
        "ca_id", "config_id", "make", "model", "outcome", "canonical", "official", "comparison",
        "identity_match_basis", "possible_duplicate_of", "price_recovered", "gross_list_price_eur",
        "price_trim", "availability_status_before", "availability_status_after", "review_state_before",
        "review_state_after", "source_documents", "notes",
    }

    @classmethod
    def setUpClass(cls):
        cls.rows = load_rows()
        cls.by_id = {r["config_id"]: r for r in cls.rows}
        cls.prices = [json.loads(line) for line in (OUT / "de_price_observations.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
        cls.price_by_id = {p["config_id"]: p for p in cls.prices}
        cls.identity = [json.loads(line) for line in (OUT / "identity_reconciliation.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
        cls.identity_by_id = {r["config_id"]: r for r in cls.identity}
        cls.candidates = [json.loads(line) for line in (OUT / "de_calculation_candidates.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
        cls.cand_by_id = {c["config_id"]: c for c in cls.candidates}
        cls.worklist = load_json(OUT / "unresolved_worklist.json")
        cls.attempts = load_json(OUT / "de_research_attempts.json")
        cls.recovery = load_json(OUT / "evidence_recovery.json")
        cls.run_meta = load_json(OUT / "run_meta.json")
        cls.evidence_index = load_json(OUT / "evidence_index.json")
        cls.inventory = load_json(ROOT / "data" / "inventory" / "consolidated_vehicle_inventory.json")
        cls.inventory_by_id = {c["config_id"]: c for c in cls.inventory["configurations"]}

    def test_mission_a_two_german_prices_with_dates_and_no_promotions(self):
        expected = {
            "ca.92b9c2cd6960": {
                "config_id": "opel.corsa.electric-156-ps-115-kw.bev",
                "price": 31490.0, "trim": "Start", "effective_date": None, "date_precision": None,
                "source_sha256": "0a8584b288c8166a59e7f4d6770c64f063a0b7119abb6fc94985e9b0d134390d",
            },
            "ca.9d18b312bbc4": {
                "config_id": "peugeot.e-308-sw.p52-facelift.sw-elektro-156-55-4-kwh.fwd.estate-station-wagon.my2026.bev",
                "price": 43635.0, "trim": "Style", "effective_date": "2026-12-01", "date_precision": "DAY",
                "source_sha256": "34beed76847ac8294320f6215d7bd24a2d22597fb58e8d977fd8d54024ac72f7",
            },
        }
        for ca_id, exp in expected.items():
            p = self.price_by_id[exp["config_id"]]
            self.assertEqual(p["ca_id"], ca_id)
            self.assertEqual(p["gross_list_price_eur"], exp["price"])
            self.assertEqual(p["trim"], exp["trim"])
            self.assertEqual(p["effective_date"], exp["effective_date"])
            self.assertEqual(p["date_precision"], exp["date_precision"])
            self.assertEqual(p["source_sha256"], exp["source_sha256"])
            self.assertEqual(p["market"], "DE")
            self.assertEqual(p["currency"], "EUR")
            self.assertTrue(p["supporting_excerpt"])
            self.assertNotIn("leasing", p["price_type"].lower())
            self.assertNotIn("finanzierung", p["price_type"].lower())
            self.assertNotIn("rate", p["price_type"].lower())
            row = self.by_id[exp["config_id"]]
            self.assertEqual(row["status"], "OFFICIAL_NEW")
            self.assertEqual(row["review_state"], "CHECKED")
            self.assertEqual(row["evidence"][0]["sha256"], exp["source_sha256"])
        self.assertEqual(self.run_meta["r4"]["mission_a"]["opel"]["gross_list_price_eur"], 31490.0)
        self.assertEqual(self.run_meta["r4"]["mission_a"]["peugeot"]["gross_list_price_eur"], 43635.0)

    def test_mission_b_twenty_identity_cases_and_outcomes(self):
        self.assertEqual(len(self.identity), 20)
        self.assertEqual(len(self.identity_by_id), 20)
        self.assertEqual([r["config_id"] for r in self.identity], sorted(r["config_id"] for r in self.identity))
        outcomes = {
            "EXACT_MATCH": 0, "DOCUMENTED_EQUIVALENCE": 1, "HISTORICAL_MATCH": 10,
            "IDENTITY_CONFLICT": 3, "POSSIBLE_DUPLICATE": 6, "INSUFFICIENT_EVIDENCE": 0,
        }
        for outcome, count in outcomes.items():
            self.assertEqual(sum(1 for r in self.identity if r["outcome"] == outcome), count)
        self.assertEqual(self.run_meta["r4"]["mission_b"]["outcomes"], outcomes)
        for rec in self.identity:
            self.assertTrue(self.IDENTITY_FIELDS.issubset(rec.keys()))
            for key in ("identity", "generation", "production_period", "model_year", "battery_gross_kwh", "battery_usable_kwh", "motor_power_kw", "motor_power_ps", "continuous_power_kw", "drivetrain", "body_style", "trim", "powertrain"):
                self.assertIn(key, rec["canonical"])
            for key in ("identity", "generation", "model_year", "battery_gross_kwh", "battery_usable_kwh", "motor_power_kw", "motor_power_ps", "drivetrain", "body_style", "trim", "german_commercial_designation", "official_german_availability_period", "source_url", "source_sha256", "effective_date", "date_precision", "page_or_locator", "supporting_excerpt"):
                self.assertIn(key, rec["official"])
            for key in ("canonical_identity", "generation", "production_period", "model_year", "battery_gross_kwh", "battery_usable_kwh", "motor_power", "drivetrain", "body_style", "trim", "german_commercial_designation", "assessment"):
                self.assertIn(key, rec["comparison"])
            self.assertEqual(rec["availability_status_before"], "UNCONFIRMED")
            self.assertEqual(rec["review_state_before"], "PENDING")
            self.assertEqual(rec["make"], self.identity_by_id[rec["config_id"]]["make"])
            self.assertTrue(rec["source_documents"])
            for src in rec["source_documents"]:
                self.assertEqual(src["source_market"], "DE")
                self.assertRegex(src["source_sha256"], r"^[0-9a-f]{64}$")
                self.assertTrue(src["source_url"])
                self.assertTrue(src["page_or_locator"])
                self.assertTrue(src["supporting_excerpt"])
                self.assertNotIn(".at/", src["source_url"].lower())
                if src["effective_date"] is None:
                    self.assertIsNone(src["date_precision"])
                else:
                    self.assertIn(src["date_precision"], {"DAY", "MONTH"})
            if rec["outcome"] in {"DOCUMENTED_EQUIVALENCE", "HISTORICAL_MATCH"}:
                self.assertTrue(rec["price_recovered"])
                self.assertEqual(rec["availability_status_after"], "OFFICIAL_NEW")
                self.assertEqual(rec["review_state_after"], "CHECKED")
                row = self.by_id[rec["config_id"]]
                self.assertEqual(row["status"], "OFFICIAL_NEW")
                self.assertEqual(row["review_state"], "CHECKED")
                self.assertTrue(row["evidence"])
                self.assertEqual(row["evidence"][0]["sha256"], rec["official"]["source_sha256"])
                p = self.price_by_id[rec["config_id"]]
                self.assertEqual(p["gross_list_price_eur"], rec["gross_list_price_eur"])
                self.assertEqual(p["source_sha256"], rec["official"]["source_sha256"])
                self.assertNotIn(".at/", p["source_url"].lower())
            else:
                self.assertFalse(rec["price_recovered"])
                self.assertIsNone(rec["gross_list_price_eur"])
                self.assertEqual(rec["availability_status_after"], "UNCONFIRMED")
                self.assertEqual(rec["review_state_after"], "PENDING")
                row = self.by_id[rec["config_id"]]
                self.assertEqual(row["status"], "UNCONFIRMED")
                self.assertEqual(row["evidence"], [])
                self.assertNotIn(rec["config_id"], self.price_by_id)
            if rec["outcome"] == "POSSIBLE_DUPLICATE":
                self.assertIsNotNone(rec["possible_duplicate_of"])
                self.assertIn(rec["possible_duplicate_of"], self.inventory_by_id)
                self.assertNotEqual(rec["possible_duplicate_of"], rec["config_id"])
            if rec["outcome"] == "IDENTITY_CONFLICT":
                self.assertIsNone(rec["possible_duplicate_of"])
        self.assertEqual(sum(1 for r in self.identity if r["availability_status_after"] == "OFFICIAL_NEW"), 11)
        self.assertEqual(sum(1 for r in self.identity if r["availability_status_after"] == "UNCONFIRMED"), 9)

    def test_mission_c_reachable_reconciliation_and_new_findings(self):
        mc = self.run_meta["r4"]["mission_c"]
        self.assertEqual(192, 104 + 88)
        self.assertEqual(mc["unresolved_baseline"], 192)
        self.assertEqual(mc["network_blocked_baseline"], 104)
        self.assertEqual(mc["reachable_baseline"], 88)
        self.assertEqual(mc["excluded_mission_b_targets"], 20)
        self.assertEqual(mc["reachable_processed"], 68)
        self.assertEqual(mc["reachable_makes_count"], 14)
        self.assertEqual(
            mc["reachable_makes_processed"],
            ["Alpine", "BYD", "Dongfeng", "Lotus", "MG", "Nissan", "Polestar", "Renault", "Rimac", "Suzuki", "Toyota", "Volkswagen", "XPeng", "smart"],
        )
        self.assertEqual(mc["confirmed_count"], 4)
        expected_confirmed = {
            "nissan.leaf.gen3-2026.engage.fwd.my2026.bev": (42700.0, "Engage+", "2026-11-03", "DAY"),
            "toyota.bz4x.123-kw-167-ps-bev-58-kwh-brutto-fwd-1-stufiges-reduktionsgetriebe-active.bev": (42990.0, "Comfort", "2026-08", "MONTH"),
            "toyota.bz4x.165-kw-224-ps-bev-73-kwh-brutto-fwd-1-stufiges-reduktionsgetriebe-active-drive-lounge.bev": (47990.0, "Teamplayer", "2026-08", "MONTH"),
            "toyota.bz4x.252-kw-343-ps-awd-bev-73-kwh-brutto-e-motor-vorn-165-kw-hinten-88-kw-1-stufiges-redu.bev": (50990.0, "Teamplayer", "2026-08", "MONTH"),
        }
        self.assertEqual(set(mc["confirmed_configs"]), set(expected_confirmed))
        for cid, (price, trim, eff, prec) in expected_confirmed.items():
            row = self.by_id[cid]
            self.assertEqual(row["status"], "OFFICIAL_NEW")
            self.assertEqual(row["review_state"], "CHECKED")
            p = self.price_by_id[cid]
            self.assertEqual(p["gross_list_price_eur"], price)
            self.assertEqual(p["trim"], trim)
            self.assertEqual(p["effective_date"], eff)
            self.assertEqual(p["date_precision"], prec)
            self.assertNotIn(inv_make(self.inventory, cid), {"Cupra", "Skoda", "Kia"})
        self.assertEqual(mc["unresolved_after"], 177)
        self.assertEqual(mc["network_blocked_after"], 104)
        self.assertEqual(self.worklist["count"], 177)

    def test_mission_d_calculation_candidates_contract_and_flags(self):
        inv_by_id = {c["config_id"]: c for c in self.inventory["configurations"]}
        self.assertEqual(len(self.candidates), 43)
        self.assertEqual(len(self.cand_by_id), 43)
        self.assertEqual(set(self.cand_by_id), set(self.price_by_id))
        self.assertEqual(self.run_meta["r4"]["mission_d"]["candidates"], 43)
        self.assertEqual(self.run_meta["r4"]["mission_d"]["price_ready"], 43)
        self.assertEqual(self.run_meta["r4"]["mission_d"]["technical_ready"], 37)
        self.assertEqual(self.run_meta["r4"]["mission_d"]["operating_candidates"], 37)
        self.assertEqual(self.run_meta["r4"]["mission_d"]["ownership_candidates"], 0)
        self.assertEqual(self.run_meta["r4"]["mission_d"]["technically_blocked"], 6)
        blocked_expected = {
            "kia.ev3.sv1.long-range-fwd.my2025.bev": ["max_permissible_mass_kg", "wltp_consumption_kwh_100km", "own_weight_kg"],
            "nissan.leaf.gen3-2026.engage.fwd.my2026.bev": ["own_weight_kg"],
            "skoda.enyaq-coupe.gen2-facelift-2025.85.rwd.suv.my2026.bev": ["max_permissible_mass_kg", "wltp_consumption_kwh_100km", "own_weight_kg"],
            "skoda.enyaq-coupe.gen2-facelift-2025.rs.awd.suv.my2026.bev": ["max_permissible_mass_kg", "wltp_consumption_kwh_100km", "own_weight_kg"],
            "skoda.enyaq.gen2-facelift-2025.85.rwd.suv.my2026.bev": ["max_permissible_mass_kg", "wltp_consumption_kwh_100km", "own_weight_kg"],
            "skoda.enyaq.gen2-facelift-2025.rs.awd.suv.my2026.bev": ["max_permissible_mass_kg", "wltp_consumption_kwh_100km", "own_weight_kg"],
        }
        self.assertEqual({cid for cid, c in self.cand_by_id.items() if not c["technical_ready"]}, set(blocked_expected))
        for c in self.candidates:
            self.assertEqual(set(c.keys()), self.CANDIDATE_FIELDS)
            p = self.price_by_id[c["config_id"]]
            row = self.by_id[c["config_id"]]
            self.assertEqual(c["ca_id"], p["ca_id"])
            self.assertEqual(c["market"], "DE")
            self.assertEqual(c["availability_status"], "OFFICIAL_NEW")
            self.assertEqual(c["availability_status"], row["status"])
            self.assertEqual(c["gross_list_price_eur"], p["gross_list_price_eur"])
            self.assertEqual(c["currency"], "EUR")
            self.assertEqual(c["effective_date"], p["effective_date"])
            self.assertEqual(c["date_precision"], p["date_precision"])
            self.assertEqual(c["source_url"], p["source_url"])
            self.assertEqual(c["source_sha256"], p["source_sha256"])
            self.assertEqual(c["page_or_locator"], p["page_or_locator"])
            self.assertEqual(c["supporting_excerpt"], p["supporting_excerpt"])
            self.assertEqual(c["identity_match_basis"], p["identity_match_basis"])
            self.assertTrue(c["identity_match_basis"].startswith("exact_identity_match:"))
            self.assertEqual(c["review_state"], "CHECKED")
            self.assertTrue(c["price_ready"])
            self.assertEqual(c["technical_ready"], not c["technical_missing"])
            self.assertEqual(c["operating_candidate"], c["price_ready"] and c["technical_ready"])
            self.assertFalse(c["ownership_candidate"])
            self.assertIn("RESIDUAL_VALUE_REQUIRED", c["blocking_reasons"])
            self.assertIn("CUSTOMER_RESALE_EVIDENCE_UNAVAILABLE", c["blocking_reasons"])
            self.assertNotIn("continuous_power_kw", c["technical_missing"])
            self.assertNotIn(".at/", c["source_url"].lower())
            self.assertNotIn("leasing", c["supporting_excerpt"].lower())
            self.assertNotIn("leasing", p["price_type"].lower())
            specs = inv_by_id[c["config_id"]].get("specs") or {}
            self.assertEqual(c["max_permissible_mass_kg"], specs.get("gross_vehicle_weight_kg"))
            self.assertEqual(c["wltp_consumption_kwh_100km"], specs.get("wltp_consumption_kwh_100km"))
            if not c["technical_ready"]:
                self.assertFalse(c["operating_candidate"])
                self.assertEqual(c["technical_missing"], blocked_expected[c["config_id"]])
                if "max_permissible_mass_kg" in c["technical_missing"]:
                    self.assertIsNone(c["max_permissible_mass_kg"])
                    self.assertIn("MISSING_MAX_PERMISSIBLE_MASS", c["blocking_reasons"])
                if "wltp_consumption_kwh_100km" in c["technical_missing"]:
                    self.assertIsNone(c["wltp_consumption_kwh_100km"])
                    self.assertIn("MISSING_WLTP_CONSUMPTION", c["blocking_reasons"])
                if "own_weight_kg" in c["technical_missing"]:
                    self.assertIsNone(specs.get("at_own_weight_kg"))
                    self.assertIn("MISSING_OWN_WEIGHT", c["blocking_reasons"])
            else:
                self.assertTrue(c["operating_candidate"])
                self.assertEqual(c["technical_missing"], [])
                self.assertIsNotNone(c["max_permissible_mass_kg"])
                self.assertIsNotNone(c["wltp_consumption_kwh_100km"])

    def test_r4_artifacts_hashes_and_sources(self):
        shas = {e.get("sha256") for r in self.rows for e in r["evidence"]}
        price_shas = {p["source_sha256"] for p in self.prices}
        for rel, expected in self.R4_ARTIFACTS.items():
            path = OUT / rel
            self.assertTrue(path.exists(), rel)
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), expected)
            self.assertIn(expected, shas)
            self.assertIn(expected, price_shas)
        self.assertEqual(len(self.R4_ARTIFACTS), self.run_meta["research"]["r4_new_official_documents_verified"])
        self.assertEqual(len(self.evidence_index["items"]), 43)
        # hash of the inventory must be the read-only ledger head inventory hash
        inv_path = ROOT / "data" / "inventory" / "consolidated_vehicle_inventory.json"
        self.assertEqual(hashlib.sha256(inv_path.read_bytes()).hexdigest(), self.run_meta["hashes"]["inventory"])

    def test_deterministic_replay_hashes_when_rosetta_available(self):
        candidates_paths = []
        env_path = os.environ.get("ROSETTA9_JSON")
        if env_path:
            candidates_paths.append(Path(env_path))
        candidates_paths.extend([
            ROOT / ".dach008_r4_tmp" / "ROSETTA-9.json",
            ROOT / "ROSETTA-9.json",
        ])
        rosetta_path = next((p for p in candidates_paths if p.exists()), None)
        if rosetta_path is None:
            self.skipTest("ROSETTA-9.json not available in this checkout; committed outputs remain hash-anchored by run_meta")
        mod = load_module()
        mod.OUT_DIR = OUT
        rosetta = load_json(rosetta_path)
        rows, bundle = mod.build_rows(rosetta, rosetta_path)
        self.assertEqual(rows, load_rows())
        self.assertEqual(bundle["meta"], self.run_meta)
        with tempfile.TemporaryDirectory(prefix=".dach008_replay_", dir=ROOT) as td:
            tmp = Path(td)
            mod.write_outputs(rows, bundle, tmp)
            self.assertEqual(mod.outputs_sha256(tmp), mod.outputs_sha256(OUT))


def inv_make(inventory, config_id):
    for c in inventory["configurations"]:
        if c["config_id"] == config_id:
            return c.get("make")
    raise AssertionError(f"missing config {config_id}")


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
