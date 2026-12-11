"""Cross-artifact end-to-end consistency tests for OPERATION ROSETTA R-INT-010 (Wave 3).

Verifies referential integrity across the whole R-INT-010 artifact chain in BOTH workspaces:

  * ``OWNER_INTERNAL_ALL_SCOPES`` - the working tree's ``data/inventory`` (full ledger),
  * ``PUBLIC_ONLY`` - a sanitized workspace materialized in a temp directory from the
    local sanitized website-PR branch (``feat/website-inventory-tco-integration``,
    falling back to ``audit/rosetta-public-only``), with the Wave 1/2 artifacts rebuilt
    there by the real pipeline builders (``first100_alias_reconciler`` +
    ``build_r_int_010_tco_suite``) exactly as the documented data-pipeline flow prescribes.

There are no hardcoded internal-only counts: every expectation is derived from the
workspace's own artifacts, so the same suite passes in either workspace. Assertions
that only make sense for one workspace are guarded by that workspace's own scope
marker (``nexus_scope``) or by artifact presence - never by hardcoded row counts.

Verified chain (per artifact):

  - every ``config_id`` in ``tco_readiness_matrix.json``, ``ev_tco_scenarios_10.json``,
    ``ev_tco_scenarios_expanded.json`` and ``tco_near_ready_queue.json`` exists in
    ``consolidated_vehicle_inventory.json`` AND in the SQLite ``configurations`` table;
  - matrix totals and segment/tier counts sum cleanly;
  - every scenario maps to a ready tier and the ``European commercial`` segment;
  - every ``first100_alias_reconciliation_report.json`` ``config_to_canonical_family``
    pointer resolves to a real configuration and to the deterministic alias rule;
  - ``rosetta_exact_lookup.py`` SQLite + JSON lookups agree for non-restricted sample
    queries, ``1JC201`` resolves cleanly for ``owner_internal=True`` whenever the
    workspace stages identifier observations, and non-allowlisted observations are
    hidden when ``owner_internal=False``.
"""

from __future__ import annotations

import json
import re
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
for _p in (str(ROOT), str(SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import first100_alias_reconciler as alias_reconciler  # noqa: E402
import build_r_int_010_tco_suite as tco_suite_builder  # noqa: E402
from rosetta_exact_lookup import (  # noqa: E402
    PUBLIC_EXPORT_RIGHTS_ALLOWLIST,
    lookup_national_code,
    normalize_lookup_query,
)

READY_TIERS = frozenset({"TCO_READY_AT", "TCO_READY_DE", "TCO_READY_AT_AND_DE"})
EURO_COMMERCIAL = "European commercial"
LINK_MATCH_STATUSES = {"EXACT_CONFIGURATION", "FAMILY_CANDIDATE", "AMBIGUOUS"}

#: Non-restricted sample queries spanning every identifier system.
SAMPLE_CODES = (
    "267620",  # AT_NATCODE
    "0603/CKV",  # DE_HSN_TSN (leading zero preserved)
    "1JC201",  # CH_TG (non-allowlisted rights -> hidden publicly)
    "1TD801",  # CH_TG standard form
    "AXK103",  # CH_TG AX* form
    "TSN:ABK",  # DE_KBA_HHN_PARTIAL explicit prefix
    "e9*2007/46*6537*00",  # EU_TYPE_APPROVAL_TVV
)

PUBLIC_ONLY_REFS = ("feat/website-inventory-tco-integration", "audit/rosetta-public-only")

OWNER_INTERNAL_ARTIFACTS = (
    "consolidated_vehicle_inventory.json",
    "carautopsy.db",
    "tco_readiness_matrix.json",
    "ev_tco_scenarios_10.json",
    "ev_tco_scenarios_expanded.json",
    "tco_near_ready_queue.json",
    "first100_alias_reconciliation_report.json",
    "first100_missing_41_assignments.json",
    "rosetta_r_int_010_digest.json",
)


class RInt010EndToEndTests(unittest.TestCase):
    """Cross-artifact referential integrity against one workspace."""

    maxDiff = None

    @classmethod
    def setUpClass(cls) -> None:
        cls.inv_dir = ROOT / "data/inventory"
        cls._load_workspace()

    @classmethod
    def _load_workspace(cls) -> None:
        cls.inv = json.loads(
            (cls.inv_dir / "consolidated_vehicle_inventory.json").read_text(encoding="utf-8")
        )
        cls.db_path = cls.inv_dir / "carautopsy.db"
        cls.conn = sqlite3.connect(str(cls.db_path))
        cls.conn.row_factory = sqlite3.Row
        cls.json_config_ids = {c["config_id"] for c in cls.inv["configurations"]}
        cls.db_config_ids = {r[0] for r in cls.conn.execute("SELECT config_id FROM configurations")}
        cls.is_owner_internal = cls.inv.get("nexus_scope") == "OWNER_INTERNAL_ALL_SCOPES"
        cls.obs_by_code: dict[str, list[dict]] = {}
        for obs in cls.inv.get("identifier_observations") or []:
            code = obs.get("raw_code")
            if code:
                cls.obs_by_code.setdefault(str(code), []).append(obs)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.conn.close()

    # ------------------------------------------------------------------ helpers
    def _artifact_path(self, name: str) -> Path | None:
        path = self.inv_dir / name
        return path if path.exists() else None

    def _require_artifact(self, name: str) -> Path:
        path = self._artifact_path(name)
        if path is None:
            raise unittest.SkipTest(f"{name} not present in this workspace ({self.inv_dir})")
        return path

    def _load_json(self, name: str) -> dict:
        return json.loads(self._require_artifact(name).read_text(encoding="utf-8"))

    def _matrix_by_id(self) -> dict[str, dict]:
        matrix = self._load_json("tco_readiness_matrix.json")
        return {entry["config_id"]: entry for entry in matrix["entries"]}

    # --------------------------------------------------- referential integrity
    def test_all_artifact_config_ids_exist_in_json_and_sqlite(self) -> None:
        matrix = self._load_json("tco_readiness_matrix.json")
        scenarios_10 = self._load_json("ev_tco_scenarios_10.json")
        references: list[tuple[str, list[str]]] = [
            ("tco_readiness_matrix.json", [e["config_id"] for e in matrix["entries"]]),
            ("ev_tco_scenarios_10.json", [s["config_id"] for s in scenarios_10["scenarios"]]),
        ]
        expanded = self._artifact_path("ev_tco_scenarios_expanded.json")
        if expanded is not None:
            doc = json.loads(expanded.read_text(encoding="utf-8"))
            references.append(("ev_tco_scenarios_expanded.json", [s["config_id"] for s in doc["scenarios"]]))
        queue_path = self._artifact_path("tco_near_ready_queue.json")
        if queue_path is not None:
            doc = json.loads(queue_path.read_text(encoding="utf-8"))
            references.append(("tco_near_ready_queue.json", [r["config_id"] for r in doc["entries"]]))

        for name, config_ids in references:
            with self.subTest(artifact=name):
                self.assertTrue(config_ids, f"{name} carries no config_ids")
                missing_json = sorted(set(config_ids) - self.json_config_ids)
                self.assertEqual(
                    missing_json,
                    [],
                    f"{name}: config_ids missing from consolidated_vehicle_inventory.json",
                )
                missing_db = sorted(set(config_ids) - self.db_config_ids)
                self.assertEqual(
                    missing_db,
                    [],
                    f"{name}: config_ids missing from SQLite configurations table",
                )

    def test_matrix_totals_and_segment_sums_close(self) -> None:
        matrix = self._load_json("tco_readiness_matrix.json")
        entries = matrix["entries"]
        total = matrix["total_configurations"]
        self.assertEqual(total, len(self.inv["configurations"]))
        self.assertEqual(total, len(entries))

        by_segment = Counter(e["segment"] for e in entries)
        by_tier = Counter(e["tier"] for e in entries)
        self.assertEqual(matrix["counts_by_segment"], dict(sorted(by_segment.items())))
        self.assertEqual(matrix["counts_by_tier"], dict(sorted(by_tier.items())))
        self.assertEqual(sum(matrix["counts_by_segment"].values()), total)
        self.assertEqual(sum(matrix["counts_by_tier"].values()), total)

        # TCO-ready tier totals are consistent with the per-powertrain ready summary.
        ready_entries = [e for e in entries if e["tier"] in READY_TIERS]
        self.assertEqual(
            sum(v for k, v in matrix["counts_by_tier"].items() if k in READY_TIERS),
            len(ready_entries),
        )
        self.assertEqual(
            matrix["tco_ready_by_powertrain"],
            dict(sorted(Counter(e["powertrain"] for e in ready_entries).items())),
        )

    def test_scenarios_map_to_ready_tier_and_european_commercial_segment(self) -> None:
        matrix_by_id = self._matrix_by_id()
        scenarios_10 = self._load_json("ev_tco_scenarios_10.json")
        expanded = self._load_json("ev_tco_scenarios_expanded.json")

        for source, scenarios in (
            ("ev_tco_scenarios_10.json", scenarios_10["scenarios"]),
            ("ev_tco_scenarios_expanded.json", expanded["scenarios"]),
        ):
            for scenario in scenarios:
                with self.subTest(source=source, config_id=scenario["config_id"], market=scenario.get("market")):
                    entry = matrix_by_id[scenario["config_id"]]
                    self.assertIn(entry["tier"], READY_TIERS)
                    self.assertEqual(entry["segment"], EURO_COMMERCIAL)

        # Expanded-suite extras: unique (config_id, market) pairs, tier + identity echo.
        pairs = [(s["config_id"], s["market"]) for s in expanded["scenarios"]]
        self.assertEqual(len(pairs), len(set(pairs)))
        self.assertEqual(expanded["scenarios_count"], len(expanded["scenarios"]))
        self.assertEqual(expanded["markets"], dict(sorted(Counter(m for _, m in pairs).items())))
        cfg_by_id = {c["config_id"]: c for c in self.inv["configurations"]}
        for scenario in expanded["scenarios"]:
            entry = matrix_by_id[scenario["config_id"]]
            self.assertEqual(scenario["readiness_tier"], entry["tier"])
            cfg = cfg_by_id[scenario["config_id"]]
            self.assertEqual(scenario["make"], cfg["make"])
            self.assertEqual(scenario["model"], cfg["model"])
            self.assertEqual(scenario["variant"], cfg["variant"])
        self.assertEqual(
            expanded["distinct_make_model_families"],
            len({(s["make"], s["model"]) for s in expanded["scenarios"]}),
        )
        self.assertEqual(
            expanded["distinct_make_model_family_list"],
            sorted({f"{s['make']} {s['model']}" for s in expanded["scenarios"]}),
        )

    def test_near_ready_queue_counts_close_and_points_into_matrix(self) -> None:
        queue = self._load_json("tco_near_ready_queue.json")
        rows = queue["entries"]
        counts = queue["counts"]
        self.assertEqual(counts["total_entries"], len(rows))
        one_field = [r for r in rows if r["missing_count"] == 1]
        two_field = [r for r in rows if r["missing_count"] == 2]
        self.assertEqual(len(one_field) + len(two_field), len(rows))
        self.assertEqual(counts["one_field_away"], len(one_field))
        self.assertEqual(counts["two_fields_away"], len(two_field))
        self.assertEqual(counts["by_missing_count"], {"1": len(one_field), "2": len(two_field)})
        self.assertEqual(counts["by_market"], dict(sorted(Counter(r["market"] for r in rows).items())))
        self.assertEqual(len(queue["at_near_ready"]) + len(queue["de_near_ready"]), len(rows))
        self.assertEqual(counts["by_market"]["AT"], len(queue["at_near_ready"]))
        self.assertEqual(counts["by_market"]["DE"], len(queue["de_near_ready"]))

        matrix_by_id = self._matrix_by_id()
        catalog_fields = {f["field"] for f in queue["missing_field_catalog"]}
        for row in rows:
            with self.subTest(config_id=row["config_id"], market=row["market"]):
                self.assertIn(row["config_id"], matrix_by_id)
                self.assertEqual(row["missing_count"], len(row["missing_fields"]))
                self.assertTrue(set(row["missing_fields"]) <= catalog_fields)
                self.assertEqual(row["tier"], matrix_by_id[row["config_id"]]["tier"])

    def test_alias_reconciliation_pointers_resolve_to_real_configs(self) -> None:
        report = self._load_json("first100_alias_reconciliation_report.json")
        cfg_by_id = {c["config_id"]: c for c in self.inv["configurations"]}
        pointer_map = report["config_to_canonical_family"]
        self.assertTrue(pointer_map)

        for config_id, family in pointer_map.items():
            with self.subTest(config_id=config_id):
                self.assertIn(config_id, self.json_config_ids)
                self.assertIn(config_id, self.db_config_ids)
                # The mapping is real: the deterministic alias rule re-derives it.
                self.assertEqual(alias_reconciler.canonical_family_for_config(cfg_by_id[config_id]), family)

        resolved = [f for f in report["families"] if f["status"] == alias_reconciler.STATUS_RESOLVED]
        unpopulated = [f for f in report["families"] if f["status"] == alias_reconciler.STATUS_UNPOPULATED]
        self.assertEqual(report["resolved_families_count"], len(resolved))
        self.assertEqual(report["unpopulated_families_count"], len(unpopulated))
        for family in unpopulated:
            self.assertEqual(family["reconciled_configs_count"], 0, family["canonical_family"])
        self.assertEqual(
            sum(f["reconciled_configs_count"] for f in resolved),
            len(pointer_map),
        )
        self.assertEqual(report["resolved_family_names"], sorted(f["canonical_family"] for f in resolved))

        # Remaining family gaps reconcile exactly against the consolidated
        # inventory's own gap ledger (workspace-agnostic arithmetic: in the
        # owner-internal workspace the aliases are already wired into the gap
        # ledger, while a sanitized workspace still lists the now-resolved
        # families among its gaps until its next consolidation).
        self.assertEqual(report["input_family_gaps_count"], len(self.inv["family_gaps"]))
        self.assertEqual(
            report["resolved_family_gaps_count"] + report["remaining_family_gaps_count"],
            report["input_family_gaps_count"],
        )
        self.assertEqual(len(report["remaining_family_gaps"]), report["remaining_family_gaps_count"])
        inv_gap_families = {g["canonical_family"] for g in self.inv["family_gaps"]}
        remaining_families = {g["canonical_family"] for g in report["remaining_family_gaps"]}
        self.assertTrue(remaining_families <= inv_gap_families)
        self.assertEqual(
            report["resolved_family_gaps_count"],
            len(inv_gap_families - remaining_families),
        )

        # When the 41-gap assignment manifest ships with the workspace, the report
        # must cover every OC-ALIAS-RECON family the manifest carries, and its
        # verification flag must equal the reconciler's own predicate (manifest
        # OC scope == the full 12-family rule scope; older sanitized workspaces
        # ship only a partial OC scope, so the flag is False there by design).
        manifest_path = self._artifact_path("first100_missing_41_assignments.json")
        if manifest_path is not None:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest_oc_families = sorted({
                str(r["canonical_family"])
                for r in (manifest.get("assignments") or [])
                if r.get("track") == alias_reconciler.TRACK_ID or r.get("assignee") == alias_reconciler.ASSIGNEE
            })
            self.assertTrue(manifest_oc_families)
            full_oc_scope = manifest_oc_families == sorted(alias_reconciler.ALIAS_FAMILY_RULES)
            self.assertIs(report["assignments_manifest_verified"], full_oc_scope)
            covered = set(report["resolved_family_names"]) | set(report["unpopulated_family_names"])
            self.assertTrue(set(manifest_oc_families) <= covered)

    def test_first100_summary_matches_family_gap_ledger(self) -> None:
        summary = self.inv["summary"]
        total = summary["first100_families_total"]
        with_configs = summary["first100_families_with_configs"]
        without_configs = summary["first100_families_without_configs"]
        self.assertEqual(total, with_configs + without_configs)
        self.assertEqual(without_configs, len(self.inv["family_gaps"]))



    # ------------------------------------------------------ isolation guarantees
    def test_expanded_scenario_visibility_isolation(self) -> None:
        expanded = self._load_json("ev_tco_scenarios_expanded.json")
        cfg_by_id = {c["config_id"]: c for c in self.inv["configurations"]}
        self.assertEqual(set(expanded["visibility_definition"]), {"INTERNAL", "PUBLIC_ONLY"})
        for scenario in expanded["scenarios"]:
            cfg = cfg_by_id[scenario["config_id"]]
            # Visibility is derived from per-field public authorization for the
            # scenario's market and offer, never hand-assigned.
            offer = tco_suite_builder.pick_eu_offer(cfg, scenario["market"])
            self.assertEqual(
                scenario["visibility"],
                tco_suite_builder.scenario_visibility(cfg, scenario["market"], offer),
                scenario["config_id"],
            )
            self.assertIn(scenario["visibility"], {"INTERNAL", "PUBLIC_ONLY"})
        self.assertEqual(
            expanded["visibility_counts"],
            dict(sorted(Counter(s["visibility"] for s in expanded["scenarios"]).items())),
        )

    def test_rosetta_exact_lookup_sqlite_json_consistency(self) -> None:
        for code in SAMPLE_CODES:
            with self.subTest(code=code):
                norm = normalize_lookup_query(code)
                self.assertEqual(norm["status"], "VALID", code)

                internal = lookup_national_code(code, db_path=self.db_path, owner_internal=True)
                self.assertEqual(internal["status"], "OK", code)
                self.assertIn(
                    internal["match_status"],
                    LINK_MATCH_STATUSES | {"UNMATCHED_STAGED", "NO_MATCH"},
                    code,
                )
                for candidate in internal["candidates"]:
                    self.assertIn(candidate["config_id"], self.json_config_ids, code)
                    self.assertIn(candidate["config_id"], self.db_config_ids, code)
                    self.assertIn(candidate["match_status"], LINK_MATCH_STATUSES, code)

                # JSON <-> SQLite agreement: every OBSERVED JSON observation carrying
                # this raw code is returned by the SQLite lookup (owner_internal=True).
                returned_ids = {c["provenance"]["observation_id"] for c in internal["candidates"]}
                returned_ids |= {u["observation_id"] for u in internal["unmatched"]}
                for obs in self.obs_by_code.get(code) or []:
                    if obs.get("status") == "OBSERVED":
                        self.assertIn(obs["observation_id"], returned_ids, code)

                # Fail-closed public view: only allowlisted PUBLIC_ONLY rows survive.
                public = lookup_national_code(code, db_path=self.db_path, owner_internal=False)
                self.assertEqual(public["status"], "OK", code)
                for candidate in public["candidates"]:
                    provenance = candidate["provenance"]
                    self.assertIn(provenance["rights_status"], PUBLIC_EXPORT_RIGHTS_ALLOWLIST, code)
                    self.assertEqual(provenance["source_scope"], "PUBLIC_ONLY", code)
                    self.assertTrue(provenance["public_export_allowed"], code)
                    self.assertIn(candidate["config_id"], self.json_config_ids, code)
                    self.assertIn(candidate["config_id"], self.db_config_ids, code)
                for row in public["unmatched"]:
                    self.assertIn(row["rights_status"], PUBLIC_EXPORT_RIGHTS_ALLOWLIST, code)
                    self.assertEqual(row["source_scope"], "PUBLIC_ONLY", code)
                    self.assertTrue(row["public_export_allowed"], code)

    def test_1jc201_resolves_cleanly_internally_and_hidden_publicly(self) -> None:
        observations = self.obs_by_code.get("1JC201") or []
        if not observations:
            # Sanitized PUBLIC_ONLY workspaces stage no CH_TG observations at all:
            # the code must then simply return a clean NO_MATCH, never an error.
            r = lookup_national_code("1JC201", db_path=self.db_path, owner_internal=True)
            self.assertEqual(r["status"], "OK")
            self.assertEqual(r["match_status"], "NO_MATCH")
            self.assertEqual(r["candidate_count"], 0)
            return

        # OWNER_INTERNAL_ALL_SCOPES: the JAECOO 8 CH_TG observation resolves cleanly.
        self.assertTrue(self.is_owner_internal)
        r = lookup_national_code("1JC201", db_path=self.db_path, owner_internal=True)
        self.assertEqual(r["status"], "OK")
        self.assertEqual(r["system"], "CH_TG")
        self.assertEqual(r["match_status"], "FAMILY_CANDIDATE")
        self.assertGreater(r["candidate_count"], 0)
        self.assertTrue(all(c["config_id"] in self.json_config_ids for c in r["candidates"]))
        self.assertTrue(all(c["config_id"] in self.db_config_ids for c in r["candidates"]))
        json_candidates = {cid for o in observations for cid in (o.get("candidate_config_ids") or [])}
        self.assertTrue(json_candidates <= set(r["matched_config_ids"]))

        # All staged 1JC201 observations are non-allowlisted -> hidden when not internal.
        non_allowlisted = [o for o in observations if o.get("rights_status") not in PUBLIC_EXPORT_RIGHTS_ALLOWLIST]
        if len(non_allowlisted) == len(observations):
            r_pub = lookup_national_code("1JC201", db_path=self.db_path, owner_internal=False)
            self.assertEqual(r_pub["candidate_count"], 0)
            self.assertEqual(r_pub["unmatched"], [])
            self.assertEqual(r_pub["matched_config_ids"], [])

    def test_workspace_scope_markers_and_public_isolation(self) -> None:
        scope = self.inv.get("nexus_scope")
        self.assertIn(scope, ("OWNER_INTERNAL_ALL_SCOPES", "PUBLIC_ONLY"))
        safeguards = self.inv["safeguards"]
        self.assertIs(safeguards["local_only_excluded"], scope == "PUBLIC_ONLY")

        if not self.is_owner_internal:
            # PUBLIC_ONLY: no LOCAL_ONLY / restricted material anywhere in the ledger.
            leaked = self.conn.execute(
                "SELECT COUNT(*) FROM identifier_observations"
                " WHERE source_scope = 'LOCAL_ONLY' OR rights_status = 'EUROTAX_RESTRICTED'"
            ).fetchone()[0]
            self.assertEqual(leaked, 0)
            bad_public = self.conn.execute(
                "SELECT COUNT(*) FROM identifier_observations"
                " WHERE public_export_allowed != 1 OR source_scope != 'PUBLIC_ONLY'"
            ).fetchone()[0]
            self.assertEqual(bad_public, 0)

            r_pub = lookup_national_code("1JC201", db_path=self.db_path, owner_internal=False)
            self.assertEqual(r_pub["candidate_count"], 0)

    def test_r_int_010_digest_packet_integrity(self) -> None:
        digest = self._load_json("rosetta_r_int_010_digest.json")
        self.assertEqual(digest["work_order"], "R-INT-010")
        self.assertEqual(digest["scope"], "PUBLIC_ONLY")
        verification = digest["verification"]
        self.assertTrue(verification["b003_source_manifest_structure_ok"])
        self.assertTrue(verification["mg_sources_structure_ok"])
        self.assertTrue(verification["expected_value_checks_all_ok"])
        self.assertTrue(verification["scope_scan_clean"])
        self.assertEqual(verification["g9l_variants_recorded"], len(digest["xpeng_g9l_variants"]))
        self.assertEqual(verification["mg_observations_recorded"], len(digest["mg_b001_observations"]))
        self.assertEqual(
            verification["b002_corrections_recorded"],
            len(digest["xpeng_b002_corrections"]["corrections"]),
        )
        self.assertTrue(digest["xpeng_b002_corrections"]["retraction_rdx_c05"])

        provenance = digest["source_provenance"]
        self.assertEqual(provenance["xpeng_b003"]["commit"], "c9a0615")
        self.assertEqual(provenance["mg_b001"]["commit"], "a9d9208")
        self.assertTrue(provenance["xpeng_b003"]["commit_meta"].startswith(provenance["xpeng_b003"]["commit"]))
        self.assertTrue(provenance["mg_b001"]["commit_meta"].startswith(provenance["mg_b001"]["commit"]))
        sha_re = re.compile(r"^[0-9a-f]{64}$")
        for lane in ("xpeng_b003", "mg_b001"):
            for pinned in provenance[lane]["files"]:
                self.assertRegex(pinned["sha256"], sha_re)
                self.assertGreater(pinned["bytes"], 0)

        collisions = digest["duplicate_collisions_preserved"]
        self.assertEqual(len(collisions["b002_b003_collisions"]), 5)
        self.assertEqual(len(collisions["document_anomalies"]), 4)
        self.assertEqual(len(digest["gaps_preserved"]), 9)
        self.assertEqual(len(digest["provisional_notices_preserved"]), 1)

    def test_r_int_010_artifact_set_and_interface_docs_present(self) -> None:
        if not self.is_owner_internal:
            self.skipTest("full R-INT-010 artifact set is owner-internal only")
        for name in OWNER_INTERNAL_ARTIFACTS:
            self.assertIsNotNone(self._artifact_path(name), name)
        for doc in (
            "docs/operations/r-int-009-opencode-interface.md",
            "docs/operations/r-int-009-sanitized-website-pr.md",
            "docs/operations/r-int-010-handover.md",
        ):
            self.assertTrue((ROOT / doc).exists(), doc)


class PublicOnlyWorkspaceTests(RInt010EndToEndTests):
    """Replay the full cross-artifact suite against the sanitized PUBLIC_ONLY workspace.

    The workspace is materialized in a temp directory from the local sanitized
    website-PR branch (never touching the working tree's data/inventory/*). The
    Wave 1/2 artifacts missing from that branch are rebuilt there by the real
    pipeline builders, so the identical, count-free assertions run for real.
    """

    @classmethod
    def setUpClass(cls) -> None:
        ref = None
        for candidate in PUBLIC_ONLY_REFS:
            probe = subprocess.run(
                ["git", "rev-parse", "--verify", "--quiet", f"{candidate}^{{commit}}"],
                cwd=str(ROOT), capture_output=True, text=True,
            )
            if probe.returncode == 0:
                ref = candidate
                break
        if ref is None:
            raise unittest.SkipTest("no sanitized PUBLIC_ONLY ref available locally")
        cls._tmp = tempfile.TemporaryDirectory(prefix="carautopsy_r010_public_only_")
        cls.inv_dir = Path(cls._tmp.name)
        listing = subprocess.run(
            ["git", "ls-tree", "-r", "--name-only", ref, "data/inventory"],
            cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", check=True,
        ).stdout.split()
        for rel in listing:
            blob = subprocess.run(
                ["git", "show", f"{ref}:{rel}"],
                cwd=str(ROOT), capture_output=True, check=True,
            ).stdout
            (cls.inv_dir / Path(rel).name).write_bytes(blob)
        cls._rebuild_pipeline_artifacts()
        cls._load_workspace()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.conn.close()
        cls._tmp.cleanup()

    @classmethod
    def _rebuild_pipeline_artifacts(cls) -> None:
        """Rebuild the R-INT-010 Wave 1/2 artifacts with the real pipeline builders.

        The committed R-INT-009 artifacts (readiness matrix, 10-scenario suite,
        41-gap assignments) are used as-is; the alias reconciliation report and the
        Wave 2 suite are rebuilt from them exactly as the documented flow prescribes.
        """
        inv_path = cls.inv_dir / "consolidated_vehicle_inventory.json"
        matrix_path = cls.inv_dir / "tco_readiness_matrix.json"
        assignments_path = cls.inv_dir / "first100_missing_41_assignments.json"
        if not (matrix_path.exists() and assignments_path.exists()):
            return  # older sanitized base: per-artifact tests skip cleanly
        inv = json.loads(inv_path.read_text(encoding="utf-8"))

        # Wave 1: deterministic FIRST100 OC-ALIAS-RECON alias reconciliation.
        alias_reconciler.build_alias_reconciliation_report(
            inventory_path=inv_path,
            assignments_path=assignments_path,
            out_json_path=cls.inv_dir / "first100_alias_reconciliation_report.json",
            out_md_path=cls.inv_dir / "first100_alias_reconciliation_report.md",
            write_files=True,
        )

        # Wave 2: expanded EV TCO suite + near-ready queue from the readiness matrix.
        matrix = json.loads(matrix_path.read_text(encoding="utf-8"))
        scen = tco_suite_builder.build_scenarios(matrix, inv)
        queue = tco_suite_builder.build_near_ready_queue(matrix)
        original_md_paths = (tco_suite_builder.OUT_SCENARIOS_MD, tco_suite_builder.OUT_QUEUE_MD)
        try:
            tco_suite_builder.OUT_SCENARIOS_MD = cls.inv_dir / "ev_tco_scenarios_expanded.md"
            tco_suite_builder.OUT_QUEUE_MD = cls.inv_dir / "tco_near_ready_queue.md"
            tco_suite_builder.write_markdown_outputs(scen, queue)
        finally:
            (tco_suite_builder.OUT_SCENARIOS_MD, tco_suite_builder.OUT_QUEUE_MD) = original_md_paths
        (cls.inv_dir / "ev_tco_scenarios_expanded.json").write_text(
            json.dumps(scen, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        (cls.inv_dir / "tco_near_ready_queue.json").write_text(
            json.dumps(queue, indent=2, ensure_ascii=False), encoding="utf-8"
        )


if __name__ == "__main__":
    unittest.main()

