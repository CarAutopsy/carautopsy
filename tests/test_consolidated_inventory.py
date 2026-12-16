"""Independent SQLite + JSON acceptance tests for CarAutopsy consolidated vehicle database (F01-F08).

Dual-mode: every test runs against both OWNER_INTERNAL_ALL_SCOPES and PUBLIC_ONLY
inventories. Owner-internal bulk/local assertions are guarded; PUBLIC_ONLY runs
additionally enforce strict isolation (no bulk #314/#315/#316, no LOCAL_ONLY
#294-#296, no EUROTAX_RESTRICTED rows). PublicOnlySanitizedBranchTests replays the
full suite against the sanitized PUBLIC_ONLY branch inventory in a temp directory
without touching data/inventory/*.
"""
from __future__ import annotations

import json
import re
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))
import merge_model_identity  # noqa: E402
DB_PATH = ROOT / "data/inventory/carautopsy.db"
INV_JSON_PATH = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
NEXUS_JSON_PATH = ROOT / "data/inventory/nexus_public_observations.json"

PUBLIC_ONLY_REF = "audit/rosetta-public-only"
BULK_ISSUES = (314, 315, 316)
LOCAL_ISSUES = (294, 295, 296)
RESTRICTED_ISSUES = BULK_ISSUES + LOCAL_ISSUES
ROSETTA_SYSTEMS = {"AT_NATCODE", "CH_TG", "DE_HSN_TSN", "DE_KBA_HHN_PARTIAL", "EU_TYPE_APPROVAL_TVV"}


class ConsolidatedInventoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.inv_dir = ROOT / "data/inventory"
        cls.db_path = cls.inv_dir / "carautopsy.db"
        cls.inv_json_path = cls.inv_dir / "consolidated_vehicle_inventory.json"
        cls.nexus_json_path = cls.inv_dir / "nexus_public_observations.json"
        cls.inv = json.loads(cls.inv_json_path.read_text(encoding="utf-8"))
        cls.nexus = json.loads(cls.nexus_json_path.read_text(encoding="utf-8"))
        cls.conn = sqlite3.connect(str(cls.db_path))
        cls.conn.row_factory = sqlite3.Row

    @classmethod
    def tearDownClass(cls) -> None:
        cls.conn.close()

    @property
    def is_owner_internal(self) -> bool:
        return self.inv.get("nexus_scope") == "OWNER_INTERNAL_ALL_SCOPES"

    def _restricted_obs_count(self) -> int:
        return self.conn.execute(
            "SELECT COUNT(*) FROM identifier_observations"
            " WHERE source_scope = 'LOCAL_ONLY' OR rights_status = 'EUROTAX_RESTRICTED'"
            f" OR source_issue IN ({','.join('?' for _ in RESTRICTED_ISSUES)})",
            RESTRICTED_ISSUES,
        ).fetchone()[0]

    def _restricted_link_count(self) -> int:
        return self.conn.execute(
            """
            SELECT COUNT(*) FROM configuration_identifier_links l
            JOIN identifier_observations o ON o.observation_id = l.observation_id
            WHERE o.source_scope = 'LOCAL_ONLY' OR o.rights_status = 'EUROTAX_RESTRICTED'
               OR o.source_issue IN ({})
            """.format(",".join("?" for _ in RESTRICTED_ISSUES)),
            RESTRICTED_ISSUES,
        ).fetchone()[0]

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
        self.assertIsNotNone(self.conn.execute("SELECT 1 FROM configurations WHERE config_id='tesla.model-3.highland.standard-rwd.bev'").fetchone())
        self.assertIsNotNone(self.conn.execute("SELECT 1 FROM configurations WHERE config_id='tesla.model-3.pre-highland.standard-range-plus.rwd.bev'").fetchone())
        # One car, one ID: the yearless generationless observation folds into the Highland car it does not contradict
        row = self.conn.execute("SELECT identity_status, model_year, model_year_from, model_year_to, merged_from_json FROM configurations WHERE config_id='tesla.model-3.highland.standard-rwd.bev'").fetchone()
        self.assertEqual(row["identity_status"], "RESOLVED_CONFIGURATION")
        self.assertIsNone(row["model_year"])
        self.assertEqual((row["model_year_from"], row["model_year_to"]), (2023, None))
        self.assertIn("tesla.model-3.standard-rwd.bev", json.loads(row["merged_from_json"]))
        self.assertIsNone(self.conn.execute("SELECT 1 FROM configurations WHERE config_id LIKE 'tesla.%.my20%'").fetchone())
        # Hardware revisions stay separate cars with adjacent spans (pre-Juniper 82 vs 79 kWh)
        spans = dict(((r[0]), (r[1], r[2])) for r in self.conn.execute("SELECT config_id, model_year_from, model_year_to FROM configurations WHERE config_id LIKE 'tesla.model-y.pre-juniper.long-range-awd%'"))
        self.assertEqual(spans, {'tesla.model-y.pre-juniper.long-range-awd.2021-2023.bev': (2021, 2023), 'tesla.model-y.pre-juniper.long-range-awd.bev': (2024, 2025)})
        # R01: Model Y Pre-Juniper 2021 and 2024 do not collide
        self.assertIsNotNone(self.conn.execute("SELECT 1 FROM configurations WHERE config_id='tesla.model-y.pre-juniper.standard-rwd.2021-2023.bev'").fetchone())
        self.assertIsNotNone(self.conn.execute("SELECT 1 FROM configurations WHERE config_id='tesla.model-y.pre-juniper.standard-rwd.bev'").fetchone())

    def test_f01b_one_car_one_id_for_merged_makes(self) -> None:
        # BYD, XPeng, OMODA and JAECOO: per-year ids are gone, nothing folds across makes, and a car's span
        # comes only from years its own rows state (undated cars keep NULL, never a guessed span).
        for mk in ("BYD", "XPENG", "OMODA", "JAECOO"):
            rows = self.conn.execute("SELECT * FROM configurations WHERE upper(make)=?", (mk,)).fetchall()
            self.assertTrue(rows, mk)
            for r in rows:
                self.assertNotRegex(r["config_id"], r"\.my20\d\d\.", r["config_id"])
                if r["model_year"] is not None:
                    # R-INT-036 (owner pilot rule 2026-12-14): a labelled, derived current
                    # model year is allowed; a stated (non-derived) year is not
                    if not hasattr(self, "_r036"):
                        inv = json.loads((Path(__file__).resolve().parents[1] / "data/inventory/consolidated_vehicle_inventory.json").read_text(encoding="utf-8"))
                        self._r036 = {c["config_id"]: c.get("model_year_provenance") for c in inv["configurations"]}
                    prov = str(self._r036.get(r["config_id"]) or "")
                    self.assertTrue(prov.startswith("derived:R-INT-036") or prov.startswith("derived:R-INT-037"), r["config_id"])
                for old in json.loads(r["merged_from_json"] or "[]"):
                    self.assertTrue(old.startswith(r["config_id"].split(".")[0] + "."), (old, r["config_id"]))
                    m = re.search(r"\.my(\d{4})\.", old)
                    if m:
                        self.assertEqual(int(m.group(1)), r["model_year_from"], old)
                        continue
                    # Owner decision 2026-12-12: a yearless legacy id may be folded only when its
                    # hardware matches the kept car (merge_model_identity HARDWARE_COLS rule).
                    # Post-fold evidence: every hardware assertion moved onto the kept row must
                    # agree with the kept canonical value within HARDWARE_TOLERANCE; a hardware
                    # mismatch would have kept the rows separate configurations.
                    for col in merge_model_identity.HARDWARE_COLS:
                        vals = [v for (v,) in self.conn.execute(
                            "SELECT value_num FROM spec_assertions WHERE config_id=? AND field_name=?",
                            (r["config_id"], col))]
                        kept = r[col]
                        if kept is None:
                            self.assertEqual(vals, [], (old, r["config_id"], col))
                        for v in vals:
                            self.assertLessEqual(
                                abs(v - kept), merge_model_identity.HARDWARE_TOLERANCE * max(abs(v), abs(kept)),
                                (old, r["config_id"], col))
        # JAECOO 5 BEV comfort line (R-INT-037 folded jaecoo.5.bev.bev into it) states FWD.
        self.assertEqual(self.conn.execute("SELECT drivetrain FROM configurations WHERE config_id='jaecoo.5.bev-comfort-line.fwd.bev'").fetchone()["drivetrain"], "FWD")

    def test_f02_tesla_model3_eigengewicht_not_conflated_with_adac_curb(self) -> None:
        row = self.conn.execute(
            "SELECT at_own_weight_kg, curb_weight_kg FROM configurations WHERE config_id='tesla.model-3.highland.standard-rwd.bev'"
        ).fetchone()
        self.assertIsNotNone(row)
        # R-INT-030: the derived own weight is the EU running order (curb - 75), never the
        # unverified Eigengewicht; the ADAC curb value itself stays untouched.
        self.assertEqual(row["at_own_weight_kg"], 1772.0)
        self.assertEqual(row["curb_weight_kg"], 1847.0)

    def test_f06_atto2_active_leergewicht_stays_curb_not_eigengewicht(self) -> None:
        # #148 submitted the ÖAMTC/BYD-brochure EU Leergewicht 1570 kg as eigengewicht_kg; the
        # ingestion correction (F06) keeps it as curb only, AT statutory own weight stays NULL.
        row = self.conn.execute(
            "SELECT at_own_weight_kg, curb_weight_kg FROM configurations WHERE config_id='byd.atto-2.active.bev'"
        ).fetchone()
        self.assertIsNotNone(row)
        # Pilot mode (R-INT-025) + R-INT-030: derived from curb as the EU running order
        # (curb - 75, confidence inferred - the curb label does not say DIN); the
        # ÖAMTC/EU Leergewicht itself is never promoted into the AT statutory own weight.
        self.assertEqual(row["at_own_weight_kg"], 1495.0)
        self.assertEqual(row["curb_weight_kg"], 1570.0)
        import fetch_public_nexus_observations as fpn
        rec = {"make": "BYD", "model": "Atto 2", "variant": "Active", "powertrain": "BEV", "eigengewicht_kg": 1570}
        out148 = fpn.extract_record(dict(rec), 148, {}, 0)
        self.assertEqual(out148[0]["specs"]["at_own_weight_kg"], None)
        self.assertEqual(out148[0]["specs"]["curb_weight_kg"], 1570.0)
        out999 = fpn.extract_record(dict(rec), 999, {}, 0)
        self.assertEqual(out999[0]["specs"]["at_own_weight_kg"], 1570.0)

    def test_f07_drivetrain_prose_normalized_or_left_blocked(self) -> None:
        import consolidate_vehicle_inventory as cvi
        cases = {
            "Frontantrieb": "FWD", "Vorderradantrieb": "FWD", "Vorderraeder": "FWD", "front": "FWD",
            "Heckantrieb": "RWD", "Hinterradantrieb": "RWD", "heck": "RWD", "sDrive": "RWD",
            "Allradantrieb": "AWD", "Allrad (quattro)": "AWD", "Allrad (xDrive)": "AWD", "4x4": "AWD",
            "AWD (Allrad; front induction + rear PMSM)": "AWD", "RWD (Heck)": "RWD", "RWD (EREV)": "RWD",
            "RWD (Heckantrieb, merged Std+Long)": "RWD",
            "AWD (Allrad value centered at 424 between Perf(378) and Ultra(454) = merged Perf+Ultra cell covering both)": "AWD",
            "FWD / AWD": None, "RWD / AWD": None, "FWD (E) / AWD (SE ALL4)": None,
            "some unknown prose": None, None: None, "": None,
        }
        for raw, want in cases.items():
            self.assertEqual(cvi.normalize_drivetrain(raw), want, raw)
        vals = {v for (v,) in self.conn.execute("SELECT DISTINCT drivetrain FROM configurations")}
        self.assertTrue(vals <= {None, "FWD", "RWD", "AWD"}, vals)

    def test_f08_yearless_fold_requires_hardware_match(self) -> None:
        import merge_model_identity as mmi
        def row(cid, year, battery):
            return {"config_id": cid, "make_slug": "byd", "model_slug": "x", "generation": None,
                    "variant": "Active", "trim": None, "model_year": year, "model_year_from": None,
                    "model_year_to": None, "drivetrain": "FWD", "body_style": None,
                    "specs": {**{k: None for k in mmi.SPEC_COLS}, "battery_gross_kwh": battery, "electric_peak_power_kw": 150.0},
                    "merged_from": [], "spec_assertions": [], "conflicts": [], "market_observations": [],
                    "quarantine_notices": [], "evidence_flags": [], "provenance": [], "source_kinds": [],
                    "spec_provenance": {}}
        dated = row("byd.x.active.fwd.my2025.bev", 2025, 60.0)
        same = row("byd.x.active.bev", None, 60.0)
        other = row("byd.x.active.other.my2026.bev", 2026, 75.0)
        out, _ = mmi.merge_configs([dated, same, other], "byd")
        self.assertEqual(len(out), 2)
        folded = [c for c in out if "byd.x.active.bev" in c["merged_from"]]
        self.assertEqual(len(folded), 1)
        self.assertEqual(folded[0]["specs"]["battery_gross_kwh"], 60.0)
        self.assertEqual(folded[0]["specs"]["electric_peak_power_kw"], 150.0)
        sep = [c for c in out if c["specs"]["battery_gross_kwh"] == 75.0]
        self.assertEqual(len(sep), 1)
        self.assertNotIn("byd.x.active.bev", sep[0]["merged_from"])

    def test_f09_tang_flagship_alias_and_atto2_standard_identity_note(self) -> None:
        tang = [r[0] for r in self.conn.execute("SELECT config_id FROM configurations WHERE make='BYD' AND model='Tang'")]
        self.assertEqual(tang, ["byd.tang.standard.bev"])
        row = self.conn.execute(
            "SELECT trim, drivetrain, curb_weight_kg, electric_peak_power_kw FROM configurations WHERE config_id='byd.tang.standard.bev'"
        ).fetchone()
        self.assertEqual(row["trim"], "Flagship")
        self.assertEqual(row["drivetrain"], "AWD")
        self.assertEqual(row["curb_weight_kg"], 2630.0)
        self.assertEqual(row["electric_peak_power_kw"], 380.0)
        inv = json.loads(self.inv_json_path.read_text(encoding="utf-8"))
        cfg = {c["config_id"]: c for c in inv["configurations"]}
        self.assertTrue(any("Flagship" in f for f in cfg["byd.tang.standard.bev"]["evidence_flags"]))
        std = cfg["byd.atto-2.standard.bev"]
        self.assertTrue(any("no primary source for a Standard trim" in f for f in std["evidence_flags"]))
        # was None (trim identity left blocked); R-INT-044 (owner decision 2026-12-15) sets
        # FWD on every byd.atto-2.* config from the official BYD source
        self.assertEqual(std["drivetrain"], "FWD")
        self.assertEqual(std["drivetrain_provenance"],
                         "official:R-INT-044:https://www.byd.com/sg/car/atto2")

    def test_f03_model_y_standard_rwd_does_not_inherit_max_range_consumption(self) -> None:
        for cid in ("tesla.model-y.juniper.standard-rwd.bev",):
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

    def test_f06_and_f07_scope_consistency_and_s024_isolation(self) -> None:
        self.assertIn(self.nexus["scope"], ("PUBLIC_ONLY", "OWNER_INTERNAL_ALL_SCOPES"))
        self.assertEqual(self.inv.get("nexus_scope"), self.nexus["scope"])
        self.assertEqual(self.inv["safeguards"]["local_only_excluded"], self.nexus["scope"] == "PUBLIC_ONLY")
        self.assertGreater(self.nexus["eligible_issues_count"], self.nexus["issues_contributing_observations"])

        if self.nexus["scope"] == "PUBLIC_ONLY":
            raw_nexus = self.nexus_json_path.read_text(encoding="utf-8")
            raw_inv = self.inv_json_path.read_text(encoding="utf-8")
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

        json_link_count = sum(len(c.get("identifiers", [])) for c in self.inv["configurations"])
        db_link_count = self.conn.execute("SELECT COUNT(*) FROM configuration_identifier_links").fetchone()[0]
        if self.is_owner_internal:
            self.assertGreater(db_link_count, 0)
        self.assertEqual(db_link_count, json_link_count)

        systems = {r[0] for r in self.conn.execute("SELECT DISTINCT system FROM identifier_observations")}
        eurotax_links = self.conn.execute(
            "SELECT COUNT(*) FROM configuration_identifier_links WHERE system = 'AT_NATCODE' AND rights_status = 'EUROTAX_RESTRICTED'"
        ).fetchone()[0]

        if self.is_owner_internal:
            self.assertGreaterEqual(db_obs_count, 208000)
            self.assertEqual(db_obs_count, self.inv["summary"]["rosetta_identifiers"]["sqlite_staged_observations"])
            self.assertGreaterEqual(len(json_obs), 2000)
            self.assertEqual(systems, ROSETTA_SYSTEMS)

            # Leading-zero string preservation (e.g. "0603" and bulk "0001/096" never stripped)
            hsn_rows = self.conn.execute(
                "SELECT raw_code, code_parts_json FROM identifier_observations WHERE system = 'DE_HSN_TSN' AND raw_code IN ('0603/CKV', '0001/096')"
            ).fetchall()
            self.assertGreaterEqual(len(hsn_rows), 2)
            for raw_code, parts_json in hsn_rows:
                self.assertTrue(raw_code.startswith(("0603/", "0001/")))
                parts = json.loads(parts_json)
                self.assertEqual(parts.get("hsn"), raw_code.split("/")[0])

            # Rights metadata (e.g. EUROTAX_RESTRICTED) preserved in owner-internal observations and links
            self.assertGreater(eurotax_links, 0)
        else:
            # Strict PUBLIC_ONLY isolation: only allowlisted public rows staged, zero bulk/local/restricted material
            import consolidate_vehicle_inventory as cvi

            self.assertIs(self.inv["safeguards"]["local_only_excluded"], True)
            ri = self.inv["summary"]["rosetta_identifiers"]
            staged = ri.get("sqlite_staged_observations", ri.get("exported_observations"))
            self.assertEqual(db_obs_count, staged)
            # PUBLIC_ONLY exports are unfiltered: SQLite staging and JSON export are identical
            self.assertEqual(db_obs_count, len(json_obs))
            self.assertGreaterEqual(db_obs_count, 0)
            self.assertTrue(systems.issubset(ROSETTA_SYSTEMS))
            self.assertNotIn("DE_KBA_HHN_PARTIAL", systems)
            self.assertNotIn("CH_TG", systems)
            self.assertEqual(self._restricted_obs_count(), 0)
            self.assertEqual(self._restricted_link_count(), 0)
            self.assertEqual(eurotax_links, 0)
            self.assertEqual(
                self.conn.execute(
                    "SELECT COUNT(*) FROM identifier_observations WHERE public_export_allowed != 1 OR source_scope != 'PUBLIC_ONLY'"
                ).fetchone()[0],
                0,
            )
            bad_rights_db = self.conn.execute(
                "SELECT COUNT(*) FROM identifier_observations WHERE rights_status NOT IN ({})".format(
                    ",".join("?" for _ in cvi.PUBLIC_EXPORT_RIGHTS_ALLOWLIST)
                ),
                tuple(sorted(cvi.PUBLIC_EXPORT_RIGHTS_ALLOWLIST)),
            ).fetchone()[0]
            self.assertEqual(bad_rights_db, 0)
            for row in json_obs:
                self.assertTrue(cvi.is_public_export_allowed(row.get("rights_status"), row.get("source_scope")))
                self.assertNotIn(row.get("source_issue"), RESTRICTED_ISSUES)
            for cfg in self.inv["configurations"]:
                for ident in cfg.get("identifiers", []):
                    self.assertIs(ident["public_export_allowed"], True)
                    self.assertIn(ident["rights_status"], cvi.PUBLIC_EXPORT_RIGHTS_ALLOWLIST)

            # Leading-zero preservation still holds for any public DE_HSN_TSN rows; otherwise
            # verify the parser keeps leading zeros and never defaults to an exportable license.
            if "DE_HSN_TSN" in systems:
                hsn_rows = self.conn.execute(
                    "SELECT raw_code, code_parts_json FROM identifier_observations WHERE system = 'DE_HSN_TSN' AND raw_code LIKE '0603%'"
                ).fetchall()
                self.assertGreater(len(hsn_rows), 0)
                for raw_code, parts_json in hsn_rows:
                    self.assertTrue(raw_code.startswith("0603"))
                    self.assertEqual(json.loads(parts_json).get("hsn"), "0603")
            else:
                import extract_rosetta_identifiers as eri

                parsed_293 = eri.parse_issue_293('```json\n{"date":"2026-12-07","candidates":[{"hsn":"0603","tsn":"CKV","make":"Volkswagen","family":"ID.3"}]}\n```')
                self.assertEqual(parsed_293[0]["raw_code"], "0603/CKV")
                self.assertEqual(parsed_293[0]["code_parts"]["hsn"], "0603")
                self.assertFalse(cvi.is_public_export_allowed(parsed_293[0]["rights_status"], parsed_293[0]["source_scope"]))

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
        if self.is_owner_internal:
            self.assertGreater(len(link_statuses), 0)

    def test_rosetta_rights_and_stratified_crosscheck(self):
        """EUROTAX_RESTRICTED rows are never public_export_allowed, and >=50% cross-check has 0 conflicts."""
        bad_public_flags = self.conn.execute(
            "SELECT COUNT(*) FROM identifier_observations WHERE rights_status = 'EUROTAX_RESTRICTED' AND public_export_allowed != 0"
        ).fetchone()[0]
        self.assertEqual(bad_public_flags, 0)
        if not self.is_owner_internal:
            leaked_obs = self.conn.execute(
                "SELECT COUNT(*) FROM identifier_observations WHERE rights_status = 'EUROTAX_RESTRICTED'"
            ).fetchone()[0]
            leaked_links = self.conn.execute(
                "SELECT COUNT(*) FROM configuration_identifier_links WHERE rights_status = 'EUROTAX_RESTRICTED'"
            ).fetchone()[0]
            self.assertEqual(leaked_obs, 0)
            self.assertEqual(leaked_links, 0)

        sample_path = self.inv_dir / "rosetta_crosscheck_sample.json"
        results_path = self.inv_dir / "rosetta_crosscheck_results.jsonl"
        self.assertTrue(sample_path.exists())
        self.assertTrue(results_path.exists())
        sample_doc = json.loads(sample_path.read_text(encoding="utf-8"))
        self.assertGreaterEqual(sample_doc["sample_size"], 75)
        for st in sample_doc["strata"]:
            self.assertGreaterEqual(st["sampled"], (st["total"] + 1) // 2)
        results = [json.loads(line) for line in results_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        conflicts = [r for r in results if r["verdict"] != "MATCH"]
        self.assertEqual(conflicts, [])

    def test_rosetta_bulk_314_315_and_local_294_296_enrichment(self):
        """#314 CH non-M1 stay unlinked, #315 DE unknown class stay staged, #294-#296 enrich safely."""
        # Heuristic matching remains strictly provisional (0 unauthorized EXACT_CONFIGURATION) in both modes
        exact_cnt = self.conn.execute(
            "SELECT COUNT(*) FROM configuration_identifier_links WHERE match_status = 'EXACT_CONFIGURATION'"
        ).fetchone()[0]
        self.assertEqual(exact_cnt, 0)
        non_m1_links = self.conn.execute(
            """
            SELECT COUNT(*) FROM configuration_identifier_links l
            JOIN identifier_observations o ON o.observation_id = l.observation_id
            WHERE o.identity_match_status = 'NON_M1_EXCLUDED'
            """
        ).fetchone()[0]
        self.assertEqual(non_m1_links, 0)

        if self.is_owner_internal:
            non_m1_count = self.conn.execute(
                "SELECT COUNT(*) FROM identifier_observations WHERE country = 'CH' AND identity_match_status = 'NON_M1_EXCLUDED'"
            ).fetchone()[0]
            self.assertEqual(non_m1_count, 9)

            # Reconciliation report & local enrichment metrics
            recon_path = self.inv_dir / "rosetta_294_296_reconciliation.json"
            self.assertTrue(recon_path.exists())
            recon = json.loads(recon_path.read_text(encoding="utf-8"))
            self.assertEqual(recon["counts"]["total_records"], 45)
            self.assertGreater(recon["counts"]["field_disagreements"], 0)
            enr = self.inv["summary"]["rosetta_identifiers"]["local_294_296_enrichment"]
            self.assertGreaterEqual(enr["configs_enriched"], 2)
            self.assertGreaterEqual(enr["newly_populated_specs_total"], 5)
        else:
            # PUBLIC_ONLY: bulk #314/#315/#316 and LOCAL_ONLY #294-#296 are never loaded
            non_m1_count = self.conn.execute(
                "SELECT COUNT(*) FROM identifier_observations WHERE country = 'CH' AND identity_match_status = 'NON_M1_EXCLUDED'"
            ).fetchone()[0]
            self.assertEqual(non_m1_count, 0)
            self.assertEqual(self._restricted_obs_count(), 0)
            self.assertEqual(self._restricted_link_count(), 0)
            enr = self.inv["summary"]["rosetta_identifiers"].get("local_294_296_enrichment") or {}
            self.assertEqual(enr.get("configs_enriched", 0), 0)
            self.assertEqual(enr.get("newly_populated_specs_total", 0), 0)

    def test_rosetta_r_int_007_bulk_316_318_and_xpeng_chery_eu274(self):
        """PR #316 isolated TSN, PR #318 provenance gate, #297/#298 XPeng/Chery, and EU 274->152."""
        ademe_contaminated = sum(
            1
            for c in self.inv["configurations"]
            if "ADEME_PROVENANCE_GATE_UNVERIFIED" in c.get("evidence_flags", [])
            or any(str(p).startswith("PR318-ADEME:") for p in c.get("provenance", []))
        )
        self.assertEqual(ademe_contaminated, 0)

        if self.is_owner_internal:
            hhn_rows = self.conn.execute(
                """
                SELECT COUNT(*),
                       SUM(CASE WHEN json_extract(code_parts_json, '$.hsn') IS NULL THEN 1 ELSE 0 END),
                       SUM(CASE WHEN json_extract(code_parts_json, '$.partial_pair') = 1 THEN 1 ELSE 0 END)
                FROM identifier_observations
                WHERE system = 'DE_KBA_HHN_PARTIAL'
                """
            ).fetchone()
            self.assertEqual(
                self.inv["summary"]["rosetta_identifiers"]["bulk_corpora_meta"]["pr_316"]["rows_loaded"],
                18422,
            )
            self.assertEqual(hhn_rows[0], 18126)
            self.assertEqual(hhn_rows[1], hhn_rows[0])
            self.assertEqual(hhn_rows[2], hhn_rows[0])

            ademe = self.inv["summary"]["rosetta_identifiers"]["ademe_318_enrichment"]
            self.assertEqual(ademe["records_loaded"], 3604)
            self.assertIs(ademe["provenance_gate"]["verified_retrieval_available"], False)
            self.assertIs(ademe["quarantined"], True)
            self.assertEqual(ademe["matched_existing_configs"], 0)
            self.assertEqual(ademe["body_styles_populated"], 0)

            audit_path = self.inv_dir / "rosetta_297_298_audit.json"
            self.assertTrue(audit_path.exists())
            audit_doc = json.loads(audit_path.read_text(encoding="utf-8"))
            audits = {a["issue"]: a for a in audit_doc["audits"]}
            self.assertTrue(audits[297]["inner_json_digest_match"])
            self.assertTrue(any("Commit: (pending)" in d for d in audits[297].get("provenance_defects", [])))
            self.assertIn("declared_provider", audits[297])
            self.assertTrue(audits[298]["sha256_verified"])
            self.assertEqual(audits[298]["conflicts_count"], 3)

            xc_path = self.inv_dir / "rosetta_xpeng_chery_report.json"
            self.assertTrue(xc_path.exists())
            xc = json.loads(xc_path.read_text(encoding="utf-8"))
            self.assertEqual(xc["before_baseline_bb5e23e"]["XPeng"], 19)
            self.assertEqual(xc["after_r_int_007"]["XPeng"], 17)
            self.assertEqual(xc["after_r_int_007"]["Chery"], 8)
            self.assertEqual(xc["after_r_int_007"]["Omoda"], 4)
            self.assertGreaterEqual(xc["chery_298_enrichment"]["configs_enriched"], 7)
            self.assertGreaterEqual(xc["chery_298_enrichment"]["cn_prices_added"], 2)
            tiggo4_ids = {c["config_id"] for c in xc["configurations"]}
            self.assertIn("chery.tiggo-4.hybrid-csh.hev", tiggo4_ids)
            self.assertIn("chery.tiggo-4.hybrid-comfort-unique.hev", tiggo4_ids)

            eu_path = self.inv_dir / "rosetta_eu_274_reconciliation.json"
            self.assertTrue(eu_path.exists())
            eu = json.loads(eu_path.read_text(encoding="utf-8"))
            self.assertEqual(eu["pr_314_standalone_eu_input_rows"], 274)
            self.assertEqual(eu["accounting_check_sum"], 274)
            self.assertEqual(eu["previous_r_int_006_staged_eu_total"], 152)
        else:
            # PUBLIC_ONLY: bulk #316/#318 corpora and the EU #314 reconciliation never load
            self.assertEqual(
                self.conn.execute("SELECT COUNT(*) FROM identifier_observations WHERE system = 'DE_KBA_HHN_PARTIAL'").fetchone()[0],
                0,
            )
            self.assertEqual(
                self.conn.execute(
                    "SELECT COUNT(*) FROM identifier_observations WHERE source_issue IN (314, 316, 318)"
                ).fetchone()[0],
                0,
            )
            ri = self.inv["summary"]["rosetta_identifiers"]
            self.assertEqual(ri.get("bulk_corpora_meta") or {}, {})
            ademe = ri.get("ademe_318_enrichment") or {}
            self.assertEqual(ademe.get("records_loaded", 0), 0)
            self.assertEqual(ademe.get("matched_existing_configs", 0), 0)
            self.assertEqual(ademe.get("body_styles_populated", 0), 0)

    def test_rosetta_r_int_008_xpeng_chery_and_repairs(self):
        """R-INT-008: XPENG B002 / #299 / #300, #314 33 XPENG CH_TG, lossless sub-TVV, ADEME & Chery repairs."""
        # No provisional rated_power promoted to electric_continuous_power_kw and no German kerb mapped to at_own_weight_kg
        for c in self.inv["configurations"]:
            if c["make_slug"] == "xpeng" and any(str(p).startswith("NEXUS-301:") for p in c["provenance"]):
                self.assertIsNone(c["specs"]["electric_continuous_power_kw"], c["config_id"])
                # Pilot mode (R-INT-025): AT own weight may be filled from curb as a derived
                # value (confidence != verified, needs_research=True); verified value stays null.
                _aow = c["specs"].get("at_own_weight_kg")
                if _aow is not None:
                    self.assertNotEqual(c.get("spec_confidence", {}).get("at_own_weight_kg"), "verified", c["config_id"])
                    self.assertIn("at_own_weight_kg", c.get("needs_research_fields") or [], c["config_id"])

        # No Swiss TAS max_net_power_kw or running-order mass promoted into canonical Chery/OMODA/JAECOO specs
        swiss_promoted_cnt = self.conn.execute(
            """
            SELECT COUNT(*) FROM spec_assertions
            WHERE field_name IN ('combustion_power_kw', 'curb_weight_kg')
              AND (source_id LIKE 'NEXUS-298:%' OR source_id LIKE 'NEXUS-299:%')
            """
        ).fetchone()[0]
        self.assertEqual(swiss_promoted_cnt, 0)

        if self.is_owner_internal:
            audit8 = json.loads((self.inv_dir / "rosetta_r_int_008_audit.json").read_text(encoding="utf-8"))
            self.assertTrue(audit8["all_nexus_sha256_verified"])
            self.assertEqual(audit8["pr_314_xpeng_reproduction"]["head_xpeng_count"], 33)
            self.assertTrue(audit8["pr_314_xpeng_reproduction"]["identical_across_head_and_primary"])
            self.assertEqual(
                [e["source"] for e in audit8["xpeng_b002_audit"]["narrative_only_editions"]],
                ["p7plus-de-2026-02"],
            )

            # XPENG boundary rules: original P7 != P7+, historical G9 != facelift G9, L03 EREV != L03 BEV
            p7_orig = [c for c in self.inv["configurations"] if c["make_slug"] == "xpeng" and c["model_slug"] == "p7"]
            p7_plus = [c for c in self.inv["configurations"] if c["make_slug"] == "xpeng" and c["model_slug"] == "p7-plus"]
            self.assertEqual(len(p7_orig), 3)
            self.assertEqual(len(p7_plus), 3)

            g9_hist = [c for c in self.inv["configurations"] if c["make_slug"] == "xpeng" and c["model_slug"] == "g9" and c.get("generation") == "Oct 2025 Historical"]
            g9_new = [c for c in self.inv["configurations"] if c["make_slug"] == "xpeng" and c["model_slug"] == "g9" and c.get("generation") == "Oct 2026 Facelift"]
            self.assertEqual(len(g9_hist), 3)
            self.assertEqual(len(g9_new), 3)

            l03_erev = [c for c in self.inv["configurations"] if c["make_slug"] == "xpeng" and c["model_slug"] == "l03" and c.get("powertrain") == "EREV"]
            l03_bev = [c for c in self.inv["configurations"] if c["make_slug"] == "xpeng" and c["model_slug"] == "l03" and c.get("powertrain") == "BEV"]
            self.assertEqual(len(l03_erev), 1)
            self.assertEqual(len(l03_bev), 4)

            swiss_raw_cnt = self.conn.execute(
                """
                SELECT COUNT(*) FROM spec_assertions
                WHERE field_name IN ('swiss_tas_max_net_power_kw', 'swiss_tas_running_order_mass_kg')
                """
            ).fetchone()[0]
            self.assertGreaterEqual(swiss_raw_cnt, 20)

            # Lossless EU sub-TVV restoration (all 203 distinct PR #314 sub-TVVs kept)
            eu_doc = json.loads((self.inv_dir / "rosetta_eu_274_reconciliation.json").read_text(encoding="utf-8"))
            self.assertEqual(eu_doc["distinct_sub_tvv_restored"], 65)
            self.assertEqual(eu_doc["unique_pr_314_sub_tvv_rows"], 203)
            pr314_eu_db = self.conn.execute(
                "SELECT COUNT(*) FROM identifier_observations WHERE country = 'EU' AND source_issue = 314"
            ).fetchone()[0]
            self.assertGreaterEqual(pr314_eu_db, 120)

            # EXEED #300 + OMODA/JAECOO #299 (10 CH_TG + 8 lossless-deduped EU_TYPE_APPROVAL_TVV) + XPeng 33 CH_TG staged in SQLite
            exeed_cfgs = [c for c in self.inv["configurations"] if c["make_slug"] == "exeed"]
            self.assertEqual(len(exeed_cfgs), 11)
            xpeng_ch_cnt = self.conn.execute(
                "SELECT COUNT(*) FROM identifier_observations WHERE system = 'CH_TG' AND LOWER(make) LIKE '%xpeng%'"
            ).fetchone()[0]
            self.assertEqual(xpeng_ch_cnt, 33)
            nx299_by_sys = dict(
                self.conn.execute(
                    "SELECT system, COUNT(*) FROM identifier_observations WHERE source_issue = 299 GROUP BY system"
                ).fetchall()
            )
            self.assertEqual(nx299_by_sys, {"CH_TG": 10, "EU_TYPE_APPROVAL_TVV": 8})
        else:
            # PUBLIC_ONLY: #299/#300/#301 identifier observations and bulk CH_TG rows never load
            self.assertEqual(
                self.conn.execute(
                    "SELECT COUNT(*) FROM identifier_observations WHERE source_issue IN (299, 300, 301)"
                ).fetchone()[0],
                0,
            )
            self.assertEqual(
                self.conn.execute(
                    "SELECT COUNT(*) FROM identifier_observations WHERE system = 'CH_TG' AND LOWER(make) LIKE '%xpeng%'"
                ).fetchone()[0],
                0,
            )
            nx299_by_sys = dict(
                self.conn.execute(
                    "SELECT system, COUNT(*) FROM identifier_observations WHERE source_issue = 299 GROUP BY system"
                ).fetchall()
            )
            self.assertEqual(nx299_by_sys, {})

    def test_f02_rights_allowlist_fails_closed(self):
        """F02 adversarial regression: unapproved directory/register/third-party/missing rights always fail closed."""
        import consolidate_vehicle_inventory as cvi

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
            "ASTRA_TAS_OPEN_DATA_VERIFY_TERMS",
        ):
            self.assertFalse(cvi.is_public_export_allowed(bad_rights, "PUBLIC_ONLY"), f"{bad_rights!r} must fail closed")
        self.assertFalse(cvi.is_public_export_allowed("CC BY 4.0", "LOCAL_ONLY"))
        self.assertFalse(cvi.is_public_export_allowed("CC BY 4.0", None))
        for good_rights in ("CC BY 4.0", "CC BY 4.0 (EEA type-approval microdata)", "CC0 1.0", "DL_DE_BY_2_0"):
            self.assertTrue(cvi.is_public_export_allowed(good_rights, "PUBLIC_ONLY"))

        ri = self.inv["summary"]["rosetta_identifiers"]
        staged = ri.get("sqlite_staged_observations", ri.get("exported_observations"))
        self.assertEqual(ri["public_export_withheld_rows"], ri["total_observations"] - staged)
        if self.is_owner_internal:
            self.assertEqual(ri["public_export_withheld_rows"], 0)
        else:
            self.assertGreater(ri["public_export_withheld_rows"], 0)
            for row in self.inv.get("identifier_observations", []):
                self.assertTrue(cvi.is_public_export_allowed(row.get("rights_status"), row.get("source_scope")))
            bad_db = self.conn.execute(
                "SELECT COUNT(*) FROM identifier_observations WHERE rights_status NOT IN ({}) OR public_export_allowed != 1".format(
                    ",".join("?" for _ in cvi.PUBLIC_EXPORT_RIGHTS_ALLOWLIST)
                ),
                tuple(sorted(cvi.PUBLIC_EXPORT_RIGHTS_ALLOWLIST)),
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
                # R-INT-007 signature: (sqlite_obs, json_obs, summary) 3-tuple
                sqlite_obs, json_obs, summary = cvi.link_rosetta_identifiers(configs, {}, public_only_export=True)
            finally:
                cvi.ROSETTA_OBS_PATH = orig_path

        self.assertEqual(len(sqlite_obs), 3)
        self.assertEqual([o["observation_id"] for o in json_obs], [o["observation_id"] for o in sqlite_obs])
        self.assertEqual(len(sqlite_obs[0]["candidate_config_ids"]), 8)
        self.assertEqual(sqlite_obs[0]["identity_match_status"], "AMBIGUOUS")
        self.assertEqual(sqlite_obs[1]["identity_match_status"], "FAMILY_CANDIDATE")
        self.assertEqual(sqlite_obs[2]["identity_match_status"], "EXACT_CONFIGURATION")
        self.assertEqual(summary["max_candidates_per_observation"], 8)


class PublicOnlySanitizedBranchTests(ConsolidatedInventoryTests):
    """Replay the full suite against the sanitized PUBLIC_ONLY branch inventory in a temp dir.

    Extracts data/inventory/* from the local audit/rosetta-public-only ref via
    git show; the working tree's data/inventory/* is never touched.
    """

    @classmethod
    def setUpClass(cls) -> None:
        probe = subprocess.run(
            ["git", "rev-parse", "--verify", "--quiet", f"{PUBLIC_ONLY_REF}^{{commit}}"],
            cwd=ROOT, capture_output=True, text=True,
        )
        if probe.returncode != 0:
            raise unittest.SkipTest(f"{PUBLIC_ONLY_REF} ref not available locally")
        cls._tmp = tempfile.TemporaryDirectory(prefix="carautopsy_public_only_")
        cls.inv_dir = Path(cls._tmp.name)
        listing = subprocess.run(
            ["git", "ls-tree", "-r", "--name-only", PUBLIC_ONLY_REF, "data/inventory"],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True,
        ).stdout.split()
        for rel in listing:
            blob = subprocess.run(
                ["git", "show", f"{PUBLIC_ONLY_REF}:{rel}"],
                cwd=ROOT, capture_output=True, check=True,
            ).stdout
            (cls.inv_dir / Path(rel).name).write_bytes(blob)
        cls.db_path = cls.inv_dir / "carautopsy.db"
        cls.inv_json_path = cls.inv_dir / "consolidated_vehicle_inventory.json"
        cls.nexus_json_path = cls.inv_dir / "nexus_public_observations.json"
        cls.inv = json.loads(cls.inv_json_path.read_text(encoding="utf-8"))
        cls.nexus = json.loads(cls.nexus_json_path.read_text(encoding="utf-8"))
        cls.conn = sqlite3.connect(str(cls.db_path))
        cls.conn.row_factory = sqlite3.Row

    @classmethod
    def tearDownClass(cls) -> None:
        cls.conn.close()
        cls._tmp.cleanup()

    @unittest.skip("the frozen snapshot predates model_year_from/merged_from; f01/f02 below still check its identities")
    def test_f01b_one_car_one_id_for_merged_makes(self) -> None: ...

    # The frozen audit/rosetta-public-only snapshot predates one-car-one-ID, so f01/f02 assert identity
    # isolation against that snapshot's own per-year ids instead of the merged ones.
    # Generation isolation of the merged ledger is covered by ConsolidatedInventoryTests itself.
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
            "SELECT at_own_weight_kg, curb_weight_kg FROM configurations WHERE config_id='tesla.model-3.highland.standard-rwd.bev'"
        ).fetchone()
        self.assertIsNotNone(row)
        # R-INT-030: the derived own weight is the EU running order (curb - 75), never the
        # unverified Eigengewicht; the ADAC curb value itself stays untouched.
        self.assertEqual(row["at_own_weight_kg"], 1772.0)
        self.assertEqual(row["curb_weight_kg"], 1847.0)


if __name__ == "__main__":
    unittest.main()
