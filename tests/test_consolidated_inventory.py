"""Independent SQLite + JSON acceptance tests for CarAutopsy consolidated vehicle database (F01-F08)."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))
DB_PATH = ROOT / "data/inventory/carautopsy.db"
INV_JSON_PATH = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
NEXUS_JSON_PATH = ROOT / "data/inventory/nexus_public_observations.json"


class ConsolidatedInventoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.inv = json.loads(INV_JSON_PATH.read_text(encoding="utf-8"))
        cls.nexus = json.loads(NEXUS_JSON_PATH.read_text(encoding="utf-8"))
        cls.conn = sqlite3.connect(str(DB_PATH))
        cls.conn.row_factory = sqlite3.Row

    @classmethod
    def tearDownClass(cls) -> None:
        cls.conn.close()

    def test_sqlite_structural_integrity_and_json_parity(self) -> None:
        integrity = self.conn.execute("PRAGMA integrity_check;").fetchone()[0]
        self.assertEqual(integrity, "ok")

        cfgs = self.inv["configurations"]
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM configurations").fetchone()[0], len(cfgs))
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM manufacturers").fetchone()[0], len({c["make_slug"] for c in cfgs}))
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM market_observations").fetchone()[0],
            sum(len(c["market_observations"]) for c in cfgs),
        )
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM conflicts").fetchone()[0],
            sum(len(c["conflicts"]) for c in cfgs),
        )
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM quarantine_notices").fetchone()[0],
            sum(len(c["quarantine_notices"]) for c in cfgs),
        )
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM family_gaps").fetchone()[0],
            len(self.inv["family_gaps"]),
        )

    def test_f01_unique_identities_and_generation_isolation(self) -> None:
        ids = [r[0] for r in self.conn.execute("SELECT config_id FROM configurations").fetchall()]
        self.assertEqual(len(ids), len(set(ids)))
        # Ensure Model 3 Highland and Pre-Highland remain distinct and unresolved observation is classified properly
        self.assertIsNotNone(self.conn.execute("SELECT 1 FROM configurations WHERE config_id='tesla.model-3.highland.standard-rwd.my2023.bev'").fetchone())
        self.assertIsNotNone(self.conn.execute("SELECT 1 FROM configurations WHERE config_id='tesla.model-3.pre-highland.standard-range-plus.rwd.my2021.bev'").fetchone())
        unres = self.conn.execute("SELECT identity_status FROM configurations WHERE config_id='tesla.model-3.standard-rwd.bev'").fetchone()
        self.assertIsNotNone(unres)
        self.assertEqual(unres["identity_status"], "UNRESOLVED_OBSERVATION")
        # R01: Model Y Pre-Juniper 2021 and 2024 do not collide
        self.assertIsNotNone(self.conn.execute("SELECT 1 FROM configurations WHERE config_id='tesla.model-y.pre-juniper.standard-rwd.my2021.bev'").fetchone())
        self.assertIsNotNone(self.conn.execute("SELECT 1 FROM configurations WHERE config_id='tesla.model-y.pre-juniper.standard-rwd.my2024.bev'").fetchone())

    def test_f02_tesla_model3_eigengewicht_not_conflated_with_adac_curb(self) -> None:
        row = self.conn.execute(
            "SELECT at_own_weight_kg, curb_weight_kg FROM configurations WHERE config_id='tesla.model-3.highland.standard-rwd.my2023.bev'"
        ).fetchone()
        self.assertIsNotNone(row)
        self.assertIsNone(row["at_own_weight_kg"])
        self.assertEqual(row["curb_weight_kg"], 1847.0)

    def test_f03_model_y_standard_rwd_does_not_inherit_max_range_consumption(self) -> None:
        for cid in ("tesla.model-y.juniper.standard-rwd.my2025.bev", "tesla.model-y.juniper.standard-rwd.bev"):
            row = self.conn.execute(
                "SELECT measured_consumption_kwh_100km FROM configurations WHERE config_id=?", (cid,)
            ).fetchone()
            self.assertIsNotNone(row, f"Missing {cid}")
            self.assertIsNone(row["measured_consumption_kwh_100km"])

    def test_r02_no_issue93_make_contamination_and_unique_obs_ids(self) -> None:
        obs = self.nexus["observations"]
        self.assertEqual(len({o["obs_id"] for o in obs}), len(obs))
        bad_peugeot = [
            o for o in obs
            if o.get("make") == "Peugeot" and any(k in str(o.get("variant", "")).lower() for k in ("grande panda", "corsa"))
        ]
        self.assertEqual(bad_peugeot, [])

    def test_r03_all_nexus_payload_digests_verified(self) -> None:
        self.assertEqual(self.nexus["digest_mismatch_issues"], [])
        self.assertEqual(self.nexus["digest_verified_issues"], self.nexus["eligible_issues_count"])

    def test_f04_no_electric_power_on_pure_ice_vehicles(self) -> None:
        bad = self.conn.execute(
            """
            SELECT config_id, powertrain, electric_peak_power_kw, electric_continuous_power_kw
            FROM configurations
            WHERE powertrain IN ('ICE Petrol', 'ICE Diesel', 'ICE')
              AND (electric_peak_power_kw IS NOT NULL OR electric_continuous_power_kw IS NOT NULL)
            """
        ).fetchall()
        self.assertEqual(len(bad), 0, f"Pure ICE vehicles have electric power populated: {[dict(r) for r in bad]}")

    def test_f06_and_f07_strict_public_only_and_s024_isolation(self) -> None:
        self.assertEqual(self.nexus["scope"], "PUBLIC_ONLY")
        self.assertFalse(self.nexus.get("owner_authorized_issues"))
        self.assertGreater(self.nexus["eligible_issues_count"], self.nexus["issues_contributing_observations"])

        raw_nexus = NEXUS_JSON_PATH.read_text(encoding="utf-8")
        raw_inv = INV_JSON_PATH.read_text(encoding="utf-8")
        for needle in ("LOCAL_ONLY", "282:", "#282"):
            self.assertEqual(raw_nexus.count(needle), 0, f"Found {needle} in nexus_public_observations.json")
            self.assertEqual(raw_inv.count(needle), 0, f"Found {needle} in consolidated_vehicle_inventory.json")

        for blocked in (213, 216, 218, 222, 223, 224):
            hits = self.conn.execute(
                "SELECT COUNT(*) FROM spec_assertions WHERE source_id LIKE ? OR source_id LIKE ?",
                (f"{blocked}:%", f"%#{blocked}%"),
            ).fetchone()[0]
            self.assertEqual(hits, 0, f"Blocked S024 issue {blocked} leaked into spec_assertions")

    def test_rosetta_sqlite_parity_fk_and_leading_zeros(self):
        """ROSETTA identifier tables pass SQLite FK/integrity, JSON parity, leading zeros, and rights."""
        self.assertEqual(self.conn.execute("PRAGMA integrity_check;").fetchone()[0], "ok")
        self.assertEqual(self.conn.execute("PRAGMA foreign_key_check;").fetchall(), [])

        json_obs = self.inv.get("identifier_observations", [])
        db_obs_count = self.conn.execute("SELECT COUNT(*) FROM identifier_observations").fetchone()[0]
        is_owner = self.inv.get("scope") == "RESEARCH_CONSOLIDATED_OWNER_INTERNAL"
        expected_min = 140 if is_owner else 80
        self.assertGreaterEqual(db_obs_count, expected_min)
        self.assertEqual(db_obs_count, len(json_obs))

        json_link_count = sum(len(c.get("identifiers", [])) for c in self.inv["configurations"])
        db_link_count = self.conn.execute("SELECT COUNT(*) FROM configuration_identifier_links").fetchone()[0]
        self.assertGreater(db_link_count, 0)
        self.assertEqual(db_link_count, json_link_count)

        systems = {r[0] for r in self.conn.execute("SELECT DISTINCT system FROM identifier_observations")}
        expected_systems = {"AT_NATCODE", "DE_HSN_TSN", "EU_TYPE_APPROVAL_TVV"} if is_owner else {"EU_TYPE_APPROVAL_TVV"}
        self.assertEqual(systems, expected_systems)

        # Leading-zero preservation checked directly from parser / DB (no implicit license default)
        if "DE_HSN_TSN" in systems:
            hsn_rows = self.conn.execute(
                "SELECT raw_code, code_parts_json FROM identifier_observations WHERE system = 'DE_HSN_TSN' AND raw_code LIKE '0603%'"
            ).fetchall()
            self.assertGreater(len(hsn_rows), 0)
            for raw_code, parts_json in hsn_rows:
                self.assertTrue(raw_code.startswith("0603"))
                parts = json.loads(parts_json)
                self.assertEqual(parts.get("hsn"), "0603")
        else:
            import extract_rosetta_identifiers as eri
            parsed_293 = eri.parse_issue_293('```json\n{"date":"2026-12-07","candidates":[{"hsn":"0603","tsn":"CKV","make":"Volkswagen","family":"ID.3"}]}\n```')
            self.assertEqual(parsed_293[0]["raw_code"], "0603/CKV")
            self.assertEqual(parsed_293[0]["code_parts"]["hsn"], "0603")
            self.assertIsNone(parsed_293[0]["rights_status"])

        # Rights metadata (e.g. EUROTAX_RESTRICTED) preserved locally and withheld in PUBLIC_ONLY exports
        eurotax_links = self.conn.execute(
            "SELECT COUNT(*) FROM configuration_identifier_links WHERE system = 'AT_NATCODE' AND rights_status = 'EUROTAX_RESTRICTED'"
        ).fetchone()[0]
        if self.inv.get("scope") == "RESEARCH_CONSOLIDATED_OWNER_INTERNAL":
            self.assertGreater(eurotax_links, 0)
        else:
            self.assertEqual(eurotax_links, 0)

    def test_rosetta_no_unsafe_links_on_exceptions_or_anchors(self):
        """0000/000, absent/unknown markers, and HSN-only anchors never join to configurations."""
        unsafe_status_links = self.conn.execute(
            """
            SELECT COUNT(*)
            FROM configuration_identifier_links l
            JOIN identifier_observations o ON o.observation_id = l.observation_id
            WHERE o.status != 'OBSERVED'
               OR o.raw_code IS NULL
               OR o.raw_code IN ('0', '0000', '0000/000')
               OR o.raw_code LIKE '0000/%'
            """
        ).fetchone()[0]
        self.assertEqual(unsafe_status_links, 0)

        hsn_anchor_links = self.conn.execute(
            """
            SELECT COUNT(*)
            FROM configuration_identifier_links l
            JOIN identifier_observations o ON o.observation_id = l.observation_id
            WHERE o.system = 'DE_HSN_TSN'
              AND (json_extract(o.code_parts_json, '$.tsn') IS NULL OR json_extract(o.code_parts_json, '$.tsn') = '')
            """
        ).fetchone()[0]
        self.assertEqual(hsn_anchor_links, 0)

        # Link match_status classification strictly within audited taxonomy
        link_statuses = {
            r[0] for r in self.conn.execute("SELECT DISTINCT match_status FROM configuration_identifier_links")
        }
        self.assertTrue(link_statuses.issubset({"EXACT_CONFIGURATION", "FAMILY_CANDIDATE", "AMBIGUOUS"}))
        self.assertGreater(len(link_statuses), 0)

    def test_rosetta_rights_and_stratified_crosscheck(self):
        """EUROTAX_RESTRICTED rows are never public_export_allowed, and >=50% cross-check has 0 conflicts."""
        bad_public_flags = self.conn.execute(
            "SELECT COUNT(*) FROM identifier_observations WHERE rights_status = 'EUROTAX_RESTRICTED' AND public_export_allowed != 0"
        ).fetchone()[0]
        self.assertEqual(bad_public_flags, 0)
        if self.inv.get("scope") != "RESEARCH_CONSOLIDATED_OWNER_INTERNAL":
            leaked_obs = self.conn.execute(
                "SELECT COUNT(*) FROM identifier_observations WHERE rights_status = 'EUROTAX_RESTRICTED'"
            ).fetchone()[0]
            leaked_links = self.conn.execute(
                "SELECT COUNT(*) FROM configuration_identifier_links WHERE rights_status = 'EUROTAX_RESTRICTED'"
            ).fetchone()[0]
            self.assertEqual(leaked_obs, 0)
            self.assertEqual(leaked_links, 0)

        sample_path = ROOT / "data/inventory/rosetta_crosscheck_sample.json"
        results_path = ROOT / "data/inventory/rosetta_crosscheck_results.jsonl"
        self.assertTrue(sample_path.exists())
        self.assertTrue(results_path.exists())
        sample_doc = json.loads(sample_path.read_text(encoding="utf-8"))
        self.assertGreaterEqual(sample_doc["sample_size"], 75)
        for st in sample_doc["strata"]:
            self.assertGreaterEqual(st["sampled"], (st["total"] + 1) // 2)
        results = [json.loads(line) for line in results_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        conflicts = [r for r in results if r["verdict"] != "MATCH"]
        self.assertEqual(conflicts, [])

    def test_f01_frozen_lane_validator_rejects_malformed_and_tampered_evidence(self):
        """F01 adversarial regression: unsampled stay PROVISIONAL, duplicate/foreign verdicts, same-agent, missing high-risk fail closed."""
        import extract_rosetta_identifiers as eri

        def _make_valid_lane(base: Path, rows: list[dict], lane: str = "opencode") -> tuple[Path, list[str], str]:
            auditor = eri.OPPOSITE_PEER_LANE[lane]
            lane_dir = base / lane
            obs_dir = lane_dir / "observations"
            peer_dir = base / auditor / "peer-check"
            obs_dir.mkdir(parents=True, exist_ok=True)
            peer_dir.mkdir(parents=True, exist_ok=True)
            shard = obs_dir / "ch-001.jsonl"
            shard.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
            shard_sha = hashlib.sha256(shard.read_bytes()).hexdigest()
            manifest_body = {
                "lane": lane,
                "frozen_commit": "a" * 40,
                "files": {"observations/ch-001.jsonl": shard_sha},
            }
            m_sha = eri.canonical_manifest_sha256(manifest_body)
            manifest_body["manifest_sha256"] = m_sha
            (lane_dir / "manifest.json").write_text(json.dumps(manifest_body), encoding="utf-8")
            req_ids = sorted(eri.compute_stratified_sample_ids(rows, m_sha) | {r["observation_id"] for r in rows if eri.is_high_risk_obs(r)})
            sample_doc = {
                "auditor_lane": auditor,
                "peer_lane": lane,
                "peer_frozen_commit": "a" * 40,
                "peer_manifest_sha256": m_sha,
                "sampled_ids": req_ids,
            }
            (peer_dir / "sample.json").write_text(json.dumps(sample_doc), encoding="utf-8")
            (peer_dir / "results.jsonl").write_text(
                "\n".join(json.dumps({"observation_id": oid, "verdict": "MATCH"}) for oid in req_ids) + "\n",
                encoding="utf-8",
            )
            return lane_dir, req_ids, m_sha

        sample_rows = [
            {
                "observation_id": f"CH-TEST-{i}",
                "country": "CH",
                "system": "CH_TARGA_TAS",
                "raw_code": f"1AA00{i}",
                "status": "OBSERVED",
                "make": "Skoda",
                "source_scope": "PUBLIC_ONLY",
                "rights_status": "CC BY 4.0",
            }
            for i in range(4)
        ] + [{
            "observation_id": "CH-HIGH-RISK",
            "country": "CH",
            "system": "CH_TARGA_TAS",
            "raw_code": "1ZZ999",
            "status": "OBSERVED",
            "identity_match_status": "AMBIGUOUS",
            "make": "Volkswagen",
            "source_scope": "PUBLIC_ONLY",
            "rights_status": "CC BY 4.0",
        }]

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # (a) Valid frozen lane loads, audits sampled/high-risk as PEER_MATCH, keeps unsampled as NOT_SAMPLED / PROVISIONAL
            lane_dir, req_ids, _ = _make_valid_lane(root / "ok", sample_rows)
            loaded, meta = eri.validate_and_load_frozen_lane(lane_dir, "opencode")
            self.assertEqual(len(loaded), 5)
            by_id = {r["observation_id"]: r for r in loaded}
            for oid, row in by_id.items():
                if oid in req_ids:
                    self.assertEqual(row["peer_verification_status"], "PEER_MATCH")
                else:
                    self.assertEqual(row["peer_verification_status"], "NOT_SAMPLED")
                    self.assertEqual(row["verification_tier"], "PROVISIONAL")
            self.assertGreater(meta["not_sampled_provisional_rows"], 0)

            # (b) CONFLICT disposition in peer-check/results.jsonl excludes failed row
            lane_c, req_c, _ = _make_valid_lane(root / "conflict", sample_rows)
            conflict_id = req_c[0]
            (root / "conflict" / "cline" / "peer-check" / "results.jsonl").write_text(
                "\n".join(
                    json.dumps({"observation_id": oid, "verdict": "CONFLICT" if oid == conflict_id else "MATCH"})
                    for oid in req_c
                ) + "\n",
                encoding="utf-8",
            )
            loaded_c, meta_c = eri.validate_and_load_frozen_lane(lane_c, "opencode")
            self.assertEqual(meta_c["rejected_peer_rows"], 1)
            self.assertNotIn(conflict_id, [r["observation_id"] for r in loaded_c])

            # (c) Duplicate verdict ID in results.jsonl rejected
            lane_dup, req_dup, _ = _make_valid_lane(root / "dup_verdict", sample_rows)
            (root / "dup_verdict" / "cline" / "peer-check" / "results.jsonl").write_text(
                "\n".join(json.dumps({"observation_id": oid, "verdict": "MATCH"}) for oid in req_dup + [req_dup[0]]) + "\n",
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                eri.validate_and_load_frozen_lane(lane_dup, "opencode")

            # (d) Foreign observation_id in results.jsonl rejected
            lane_for, req_for, _ = _make_valid_lane(root / "foreign_verdict", sample_rows)
            (root / "foreign_verdict" / "cline" / "peer-check" / "results.jsonl").write_text(
                "\n".join(json.dumps({"observation_id": oid, "verdict": "MATCH"}) for oid in req_for)
                + "\n" + json.dumps({"observation_id": "FOREIGN-999", "verdict": "MATCH"}) + "\n",
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                eri.validate_and_load_frozen_lane(lane_for, "opencode")

            # (e) Same-agent auditor_lane == peer_lane rejected
            lane_self, req_self, m_sha_self = _make_valid_lane(root / "self_audit", sample_rows)
            (root / "self_audit" / "cline" / "peer-check" / "sample.json").write_text(
                json.dumps({
                    "auditor_lane": "opencode",
                    "peer_lane": "opencode",
                    "peer_frozen_commit": "a" * 40,
                    "peer_manifest_sha256": m_sha_self,
                    "sampled_ids": req_self,
                }),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                eri.validate_and_load_frozen_lane(lane_self, "opencode")

            # (f) Missing verdict on a high-risk row fails closed
            lane_hr, _, m_sha_hr = _make_valid_lane(root / "missing_hr", sample_rows)
            non_hr_req = sorted(eri.compute_stratified_sample_ids(sample_rows, m_sha_hr) - {"CH-HIGH-RISK"})
            if len(non_hr_req) >= 3:
                (root / "missing_hr" / "cline" / "peer-check" / "results.jsonl").write_text(
                    "\n".join(json.dumps({"observation_id": oid, "verdict": "MATCH"}) for oid in non_hr_req) + "\n",
                    encoding="utf-8",
                )
                with self.assertRaises(ValueError):
                    eri.validate_and_load_frozen_lane(lane_hr, "opencode")

            # (g) Tampered shard bytes fail closed on SHA-256 check
            lane_t, _, _ = _make_valid_lane(root / "tamper", sample_rows)
            with open(lane_t / "observations" / "ch-001.jsonl", "a", encoding="utf-8") as fh:
                fh.write("{}\n")
            with self.assertRaises(ValueError):
                eri.validate_and_load_frozen_lane(lane_t, "opencode")

            # (h) Dummy non-empty results.jsonl without sample.json fails closed
            lane_d, _, _ = _make_valid_lane(root / "no_sample", sample_rows)
            (root / "no_sample" / "cline" / "peer-check" / "sample.json").unlink()
            with self.assertRaises(ValueError):
                eri.validate_and_load_frozen_lane(lane_d, "opencode")

    def test_f02_rights_allowlist_fails_closed(self):
        """F02 adversarial regression: unapproved directory/register/third-party/missing rights always fail closed."""
        import extract_rosetta_identifiers as eri

        for bad_rights in (
            None,
            "",
            "UNKNOWN",
            "EUROTAX_RESTRICTED",
            "THIRD_PARTY",
            "PUBLIC_LISTING",
            "PUBLIC_FORUM",
            "PUBLIC_SECONDARY_DIRECTORY",
            "DL_DE_BY_2_0_OR_PUBLIC_REGISTER",
            "ASTRA_OPEN_DATA_SWISS",
        ):
            self.assertFalse(eri.is_public_export_allowed(bad_rights, "PUBLIC_ONLY"), f"{bad_rights!r} must fail closed")
        self.assertFalse(eri.is_public_export_allowed("CC BY 4.0", "LOCAL_ONLY"))
        self.assertFalse(eri.is_public_export_allowed("CC BY 4.0", None))
        for good_rights in ("CC BY 4.0", "CC BY 4.0 (EEA type-approval microdata)", "CC0 1.0", "DL_DE_BY_2_0"):
            self.assertTrue(eri.is_public_export_allowed(good_rights, "PUBLIC_ONLY"))

        if self.inv.get("scope") != "RESEARCH_CONSOLIDATED_OWNER_INTERNAL":
            self.assertEqual(self.inv["summary"]["rosetta_identifiers"]["public_export_withheld_rows"], 69)
            for row in self.inv.get("identifier_observations", []):
                self.assertTrue(eri.is_public_export_allowed(row.get("rights_status"), row.get("source_scope")))
            bad_db = self.conn.execute(
                "SELECT COUNT(*) FROM identifier_observations WHERE rights_status NOT IN ({}) OR public_export_allowed != 1".format(
                    ",".join("?" for _ in eri.PUBLIC_EXPORT_RIGHTS_ALLOWLIST)
                ),
                tuple(sorted(eri.PUBLIC_EXPORT_RIGHTS_ALLOWLIST)),
            ).fetchone()[0]
            self.assertEqual(bad_db, 0)

    def test_f03_heuristic_links_never_exact_and_no_truncation(self):
        """F03 adversarial regression: self-declared exact_config_id cannot authorize EXACT_CONFIGURATION and >5 candidates stay intact."""
        import consolidate_vehicle_inventory as cvi

        # Verify actual consolidated DB/JSON has 0 EXACT_CONFIGURATION
        exact_rows = self.conn.execute(
            "SELECT COUNT(*) FROM configuration_identifier_links WHERE match_status = 'EXACT_CONFIGURATION'"
        ).fetchone()[0]
        self.assertEqual(exact_rows, 0)

        # Synthetic 8-way tied candidate test proving >5 candidates preserved & self-declared exact_config_id ignored
        configs = [
            {
                "config_id": f"skoda.octavia.trim-{i}",
                "make": "Skoda",
                "make_slug": "skoda",
                "model": "Octavia",
                "model_slug": "octavia",
                "generation": "NX",
                "variant": "1.5 TSI",
                "trim": f"Trim {i}",
                "drivetrain": "FWD",
                "powertrain": "ICE-Petrol",
                "specs": {"combustion_power_kw": 110.0},
            }
            for i in range(8)
        ] + [{
            "config_id": "skoda.fabia.style",
            "make": "Skoda",
            "make_slug": "skoda",
            "model": "Fabia",
            "model_slug": "fabia",
            "generation": "PJ",
            "variant": "1.0 TSI",
            "trim": "Style",
            "drivetrain": "FWD",
            "powertrain": "ICE-Petrol",
            "specs": {"combustion_power_kw": 81.0},
        }]
        synth_obs = [
            {
                "observation_id": "DE-SYNTH-OCT-8",
                "country": "DE",
                "system": "DE_HSN_TSN",
                "raw_code": "8004/ZZZ",
                "code_parts": {"hsn": "8004", "tsn": "ZZZ"},
                "status": "OBSERVED",
                "make": "Skoda",
                "model": "Octavia",
                "variant": "1.5 TSI 110 kW",
                "source_scope": "PUBLIC_ONLY",
                "rights_status": "DL_DE_BY_2_0",
                "identity_match_status": "CANDIDATE",
            },
            {
                "observation_id": "DE-SYNTH-SELF-EXACT",
                "country": "DE",
                "system": "DE_HSN_TSN",
                "raw_code": "8004/YYY",
                "code_parts": {"hsn": "8004", "tsn": "YYY"},
                "status": "OBSERVED",
                "make": "Skoda",
                "model": "Fabia",
                "variant": "1.0 TSI",
                "source_scope": "PUBLIC_ONLY",
                "rights_status": "DL_DE_BY_2_0",
                "identity_match_status": "CANDIDATE",
                "exact_config_id": "skoda.fabia.style",
                "peer_verification_status": "NOT_SAMPLED",
            },
            {
                "observation_id": "DE-SYNTH-ACCEPTED-EXACT",
                "country": "DE",
                "system": "DE_HSN_TSN",
                "raw_code": "8004/AAA",
                "code_parts": {"hsn": "8004", "tsn": "AAA"},
                "status": "OBSERVED",
                "make": "Skoda",
                "model": "Fabia",
                "variant": "1.0 TSI",
                "source_scope": "PUBLIC_ONLY",
                "rights_status": "DL_DE_BY_2_0",
                "identity_match_status": "CANDIDATE",
                "peer_verification_status": "PEER_MATCH",
                "independent_identity_acceptance": True,
                "accepted_config_id": "skoda.fabia.style",
            },
        ]
        with tempfile.TemporaryDirectory() as tmp:
            obs_file = Path(tmp) / "rosetta.json"
            obs_file.write_text(json.dumps({"identifier_observations": synth_obs}), encoding="utf-8")
            orig_path = cvi.ROSETTA_OBS_PATH
            try:
                cvi.ROSETTA_OBS_PATH = obs_file
                out_obs, summary = cvi.link_rosetta_identifiers(configs, {}, public_only_export=True)
            finally:
                cvi.ROSETTA_OBS_PATH = orig_path

        self.assertEqual(len(out_obs[0]["candidate_config_ids"]), 8)
        self.assertEqual(out_obs[0]["identity_match_status"], "AMBIGUOUS")
        self.assertEqual(out_obs[1]["identity_match_status"], "FAMILY_CANDIDATE")
        self.assertEqual(out_obs[2]["identity_match_status"], "EXACT_CONFIGURATION")
        self.assertEqual(summary["max_candidates_per_observation"], 8)


if __name__ == "__main__":
    unittest.main()
