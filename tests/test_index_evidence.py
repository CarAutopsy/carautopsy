"""WO-1d A3: artifacts and receipt proposals against the pinned CHRONOS gate.

Needs a checkout of CHRONOS #354 at the pinned head: CARAUTOPSY_CHRONOS_ROOT=<path>.
"""
import copy
import json
import os
import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from index_fixtures import AS_OF, IDENTITY, SOURCE, assertion, config, index_db, insert, master, offer
import build_canonical_index as exporter  # noqa: E402
import trident_trial  # noqa: E402
import index_evidence as evidence  # noqa: E402

ROOT = os.environ.get("CARAUTOPSY_CHRONOS_ROOT")
BASES = {"dimensions.own_weight_kg": ("1800", "at_statutory_eigengewicht_kg"),
         "dimensions.max_permissible_mass_kg": ("2300", "gvw"),
         "performance.electric_motor_continuous_power_w": ("100000", "homologated_30_min_w"),
         "energy.consumption_wh_km.real_world": ("170", "real_world"), "emissions.co2_wltp_gpkm": ("0", "wltp")}


@unittest.skipUnless(ROOT and (Path(ROOT) / "engine" / "field_provenance.py").is_file(), "pinned CHRONOS tree not provided")
class Evidence(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.gate = evidence.load_gate(Path(ROOT))
        self.art = self.tmp / "art"
        (self.art / "synthetic").mkdir(parents=True)
        (self.art / "synthetic" / "a.txt").write_text("synthetic source", encoding="utf-8")
        self.master = master(self.tmp)
        self.base = Path(ROOT) / "data" / "research" / "RETRACTED_EVIDENCE_MANIFEST.json"

    def vehicle(self, variant="rwd", fields=BASES, market="AT"):
        ca_id = index_db.mint(self.master)
        conn = index_db.connect(self.master)
        try:
            config(conn, ca_id, variant)
            row = dict(conn.execute("SELECT * FROM vehicle_config WHERE ca_id = ?", (ca_id,)).fetchone())
            for name, column in IDENTITY:
                if row[column] is not None:
                    assertion(conn, ca_id, f"identity.{name}", row[column])
            offer(conn, ca_id, market=market, valid_from_basis="observation_date", availability="unknown")
            if conn.execute("SELECT 1 FROM evidence_artifacts").fetchone() is None:
                evidence.register_artifact(conn, self.art, "synthetic/a.txt", edition="e1", captured_utc="2026-12-11",
                                           rights_status="open", local_only=False)
            identity = evidence.identity_of(self.master, ca_id)
            entries = {}
            for number, (path, (value, basis)) in enumerate(fields.items()):
                kind = exporter.FIELDS[path]
                entries |= evidence.bind_field(
                    conn, self.gate, ca_id=ca_id, market=market, field_path=path, value=kind(float(value)),
                    identity=identity, artifact_ref="synthetic/a.txt", locator=f"p{number}", measurement_basis=basis,
                    receipt_id=f"test-{ca_id}-{number}", source_licence="CC0 1.0", source_url=SOURCE)
            entries |= evidence.bind_field(
                conn, self.gate, ca_id=ca_id, market=market, field_path="offers.0.list_price_minor", value=4000000,
                identity=identity, artifact_ref="synthetic/a.txt", locator="price", measurement_basis="list_price",
                receipt_id=f"test-{ca_id}-price", source_licence="CC0 1.0", source_url=SOURCE)
        finally:
            conn.close()
        return ca_id, entries

    def record(self, ca_id, market="AT"):
        out = self.tmp / "out"
        exporter.build_v21(self.master, out, mode="public", as_of=AS_OF)
        path = exporter.index_publish.load(out) / "variants" / market / f"{ca_id}.json"
        return json.loads(path.read_text(encoding="utf-8"))

    def findings(self, record, entries, market="AT", register_entries=None):
        register = evidence.register_with(self.base, entries if register_entries is None else register_entries,
                                          self.tmp / "register.json", synthetic_pad=True)
        return evidence.gate_findings(self.gate, record, market, register, self.art)

    def test_the_unpadded_pinned_register_refuses_everything(self):
        """Finding: at the pinned head the repository register itself is incomplete."""
        ca_id, entries = self.vehicle()
        register = evidence.register_with(self.base, entries, self.tmp / "raw.json")
        findings = evidence.gate_findings(self.gate, self.record(ca_id), "AT", register, self.art)
        self.assertEqual(len(findings), 6)

    def test_pinned_gate_only(self):
        other = self.tmp / "other" / "engine"
        other.mkdir(parents=True)
        (other / "field_provenance.py").write_text("# not the pinned gate\n")
        with self.assertRaisesRegex(evidence.EvidenceError, "pinned"):
            evidence.load_gate(self.tmp / "other")

    def test_complete_bound_record_passes_the_chronos_gate(self):
        ca_id, entries = self.vehicle()
        record = self.record(ca_id)
        self.assertEqual(self.findings(record, entries), [])
        self.assertTrue(all(k in record["field_provenance"]["dimensions.own_weight_kg"] for k in exporter.BINDING))
        self.findings(record, entries)

    def test_without_a_reviewer_receipt_the_gate_refuses(self):
        ca_id, entries = self.vehicle()
        findings = self.findings(self.record(ca_id), entries, register_entries={})
        self.assertEqual(len(findings), 6)  # five statutory fields and the price

    def test_the_gate_refuses_what_changed_after_binding(self):
        ca_id, entries = self.vehicle()
        record = self.record(ca_id)
        changed = copy.deepcopy(record)
        changed["dimensions"]["own_weight_kg"] = 1700
        self.assertEqual(len(self.findings(changed, entries)), 1)
        other_identity = copy.deepcopy(record)
        other_identity["identity"]["trim"] = "other"
        self.assertTrue(self.findings(other_identity, entries))
        (self.art / "synthetic" / "a.txt").write_text("tampered", encoding="utf-8")
        self.assertTrue(self.findings(record, entries))

    def test_a_binding_is_market_specific(self):
        ca_id, entries = self.vehicle(market="AT")
        record = self.record(ca_id)
        self.assertTrue(self.findings(record, entries, market="DE"))

    def test_the_master_refuses_unregistered_or_mismatching_artifacts(self):
        ca_id, _ = self.vehicle()
        conn = index_db.connect(self.master)
        base = dict(ca_id=ca_id, field_name="energy.battery_usable_wh", value_text="1", status="approximate",
                    confidence="estimated", is_selected=0)
        for change in (dict(artifact_ref="synthetic/none.txt", artifact_sha256="a" * 64, edition="e1"),
                       dict(artifact_ref="synthetic/a.txt", artifact_sha256="a" * 64, edition="e1"),
                       dict(artifact_ref="synthetic/a.txt", artifact_sha256=None, edition="e2"),
                       dict(artifact_ref=None, artifact_sha256="a" * 64)):
            with self.assertRaisesRegex(sqlite3.IntegrityError, "unregistered"):
                insert(conn, "source_assertions", **{**base, **change})
        with self.assertRaises(sqlite3.IntegrityError):
            conn.execute("DELETE FROM evidence_artifacts")
        for ref in ("/etc/passwd", "../x", "a\\b"):
            with self.assertRaises(sqlite3.IntegrityError):
                insert(conn, "evidence_artifacts", artifact_ref=ref, sha256="a" * 64, edition="e", captured_utc="x")
        with self.assertRaisesRegex(evidence.EvidenceError, "inside"):
            evidence.register_artifact(conn, self.art, "../outside", edition="e", captured_utc="x")


    def selector_flag(self, ca_id, entries, *, market="AT", register_entries=None, register_edit=None, map_identity=True):
        """Build the selector, which itself reruns the pinned gate, and read the flag."""
        conn = index_db.connect(self.master, readonly=True)
        mapped = conn.execute("SELECT 1 FROM snapshot_refs WHERE ca_id = ?", (ca_id,)).fetchone()
        conn.close()
        if map_identity and not mapped:
            trident_trial._synthetic_reviewed_mapping(self.master, ca_id)
        register = evidence.register_with(self.base, entries if register_entries is None else register_entries,
                                          self.tmp / "register.json", synthetic_pad=True)
        if register_edit:
            register_edit(register)
        path = self.tmp / "sel.sqlite3"
        exporter.build_synthetic_selector_index(self.master, path, as_of=AS_OF, chronos_root=Path(ROOT),
                                                register_path=register, artifact_root=self.art)
        conn = sqlite3.connect(path)
        try:
            self.assertEqual(conn.execute("SELECT DISTINCT verified_eligible FROM selector").fetchall(), [(0,)])  # never real
            return conn.execute("SELECT passed FROM synthetic_gate_result WHERE ca_id = ? AND market = ?",
                                (ca_id, market)).fetchone()[0]
        finally:
            conn.close()  # a later rebuild replaces this file; Windows refuses replacing an open one

    def test_verified_flag_follows_the_gate_run_by_the_selector(self):
        ca_id, entries = self.vehicle()
        self.assertEqual(self.selector_flag(ca_id, entries), 1)

    def test_no_receipt_means_no_verification_whatever_the_caller_supplies(self):
        ca_id, entries = self.vehicle()
        self.assertEqual(self.selector_flag(ca_id, entries, register_entries={}), 0)

    def test_a_forged_or_stale_report_cannot_raise_the_flag(self):
        ca_id, entries = self.vehicle()
        register = evidence.register_with(self.base, entries, self.tmp / "register.json", synthetic_pad=True)
        report = evidence.issue_verdict(self.gate, self.master, ca_id, "AT", chronos_root=Path(ROOT),
                                        register_path=register, artifact_root=self.art, as_of=AS_OF)
        self.assertEqual(report["findings"], [])
        trident_trial._synthetic_reviewed_mapping(self.master, ca_id)
        path = self.tmp / "sel.sqlite3"
        with self.assertRaises(TypeError):
            exporter.build_selector_index(self.master, path, as_of=AS_OF, verdicts={(ca_id, "AT"): report})
        with self.assertRaises(TypeError):  # the real path takes no register or artifact root at all
            exporter.build_selector_index(self.master, path, as_of=AS_OF, chronos_root=Path(ROOT),
                                          register_path=register, artifact_root=self.art)
        self.assertEqual(self.selector_flag(ca_id, entries, register_entries={}), 0)  # same report, no receipts

    def test_changed_world_is_seen_because_the_gate_reruns(self):
        ca_id, entries = self.vehicle()
        self.assertEqual(self.selector_flag(ca_id, entries), 1)
        def new_retraction(register):  # a retraction of this very artifact appears in the register
            data = json.loads(register.read_text())
            digest = exporter.record_artifacts(self.record(ca_id))[0]
            data["retracted"][0]["artifact_sha256"].append(digest)
            data["retracted"][0]["source_ids"].append("S999-NEW")
            register.write_text(json.dumps(data))
        self.assertEqual(self.selector_flag(ca_id, entries, register_edit=new_retraction), 0)
        (self.art / "synthetic" / "a.txt").write_text("changed", encoding="utf-8")
        self.assertEqual(self.selector_flag(ca_id, entries), 0)

    def test_a_changed_record_is_refused_by_the_gate(self):
        ca_id, entries = self.vehicle()
        conn = index_db.connect(self.master)
        conn.execute("UPDATE market_offer SET list_price_gross_minor = 3900000 WHERE ca_id = ?", (ca_id,))
        conn.close()
        self.assertEqual(self.selector_flag(ca_id, entries), 0)

    def test_the_selector_refuses_a_tree_that_is_not_the_pin(self):
        ca_id, entries = self.vehicle()
        with self.assertRaisesRegex(evidence.EvidenceError, "HOLD"):
            exporter.build_selector_index(self.master, self.tmp / "s.sqlite3", as_of=AS_OF, chronos_root=self.tmp)

    def real(self, name="real.sqlite3"):
        path = self.tmp / name
        exporter.build_selector_index(self.master, path, as_of=AS_OF, chronos_root=Path(ROOT))
        return path

    def test_forged_register_and_matching_artifact_never_verify_on_the_real_path(self):
        """Genuine pinned CHRONOS code, a fabricated acceptance register and a matching artifact."""
        ca_id, entries = self.vehicle()
        trident_trial._synthetic_reviewed_mapping(self.master, ca_id)
        # the forgery passes the genuine gate as a labelled synthetic fixture...
        self.assertEqual(self.selector_flag(ca_id, entries), 1)
        # ...but the real path binds to the pin's own tracked register, which holds no such receipts
        conn = sqlite3.connect(self.real())
        self.assertEqual(conn.execute("SELECT DISTINCT verified_eligible FROM selector").fetchall(), [(0,)])
        self.assertEqual(conn.execute("SELECT kind FROM projection").fetchone()[0], "real")
        # the artifact tree and the forged register stay outside the pin
        self.assertFalse((Path(ROOT) / "data" / "sources" / "synthetic").exists())

    def test_the_synthetic_gate_cannot_use_the_real_register(self):
        from chronos_gate import SyntheticGate
        with self.assertRaisesRegex(evidence.EvidenceError, "real register"):
            SyntheticGate(Path(ROOT), self.base, self.art)

    def test_a_synthetic_projection_is_marked_and_never_consumed_as_real(self):
        ca_id, entries = self.vehicle()
        self.selector_flag(ca_id, entries)
        synthetic = self.tmp / "sel.sqlite3"
        self.assertEqual(sqlite3.connect(synthetic).execute("SELECT kind FROM projection").fetchone()[0],
                         "SYNTHETIC_TEST_ONLY")
        with self.assertRaisesRegex(ValueError, "not a real"):
            exporter.current_selector_row(self.master, synthetic, ca_id, "AT", as_of=AS_OF, chronos_root=Path(ROOT))

    def test_a_stale_real_projection_is_refused_at_consumption(self):
        ca_id, entries = self.vehicle()
        trident_trial._synthetic_reviewed_mapping(self.master, ca_id)
        path = self.real()
        row = exporter.current_selector_row(self.master, path, ca_id, "AT", as_of=AS_OF, chronos_root=Path(ROOT))
        self.assertEqual(row["ca_id"], ca_id)
        conn = index_db.connect(self.master)
        conn.execute("UPDATE market_offer SET list_price_gross_minor = 3900000 WHERE ca_id = ?", (ca_id,))
        conn.close()
        with self.assertRaisesRegex(ValueError, "stale"):
            exporter.current_selector_row(self.master, path, ca_id, "AT", as_of=AS_OF, chronos_root=Path(ROOT))

    def test_no_reviewed_mapping_no_verification(self):
        ca_id, entries = self.vehicle()
        self.assertEqual(self.selector_flag(ca_id, entries, map_identity=False), 0)

    def test_register_copies_never_land_in_the_repository_or_pad_real_receipts(self):
        _, entries = self.vehicle()
        with self.assertRaisesRegex(evidence.EvidenceError, "temporary directory"):
            evidence.register_with(self.base, entries, Path(ROOT) / "data" / "research" / "copy.json")
        with self.assertRaisesRegex(evidence.EvidenceError, "temporary directory"):
            evidence.register_with(self.base, entries, self.base)
        with self.assertRaisesRegex(evidence.EvidenceError, "synthetic receipts only"):
            evidence.register_with(self.base, {"real-receipt-1": {"claim_sha256": "0" * 64, "dependency_ids": []}},
                                   self.tmp / "x.json", synthetic_pad=True)

    def test_a_register_outside_the_temp_directory_is_refused(self):
        _, entries = self.vehicle()
        # Pin the temp dir to a dedicated child so the denied sibling path is
        # outside it regardless of the developer's real TMPDIR/home layout.
        fake_temp = self.tmp / "faketemp"; fake_temp.mkdir()
        denied = self.tmp / "denied-register.json"
        with mock.patch.object(tempfile, "gettempdir", return_value=str(fake_temp)):
            with self.assertRaisesRegex(evidence.EvidenceError, "temporary directory"):
                evidence.register_with(self.base, entries, denied)
        self.assertFalse(denied.exists())

    def test_a_binding_cannot_be_rewritten_after_insert(self):
        ca_id, _ = self.vehicle()
        conn = index_db.connect(self.master)
        for column, value in (("artifact_ref", "synthetic/other.txt"), ("artifact_sha256", "b" * 64), ("edition", "e9"),
                              ("rights_status", "open"), ("local_only", 0), ("source_licence", "CC0 1.0")):
            with self.assertRaisesRegex(sqlite3.IntegrityError, "immutable|exceed"):
                conn.execute(f"UPDATE source_assertions SET {column} = ? WHERE ca_id = ? AND artifact_ref IS NOT NULL",
                             (value, ca_id))
        conn.close()

    def test_proposals_are_labelled_and_never_written_to_the_repository_register(self):
        ca_id, entries = self.vehicle()
        proposal = evidence.write_proposal(self.tmp / "proposal.json", entries)
        self.assertIn("Not accepted", json.loads(proposal.read_text())["notice"])
        repository = json.loads(self.base.read_text())
        self.assertEqual(repository["accepted_fields"], {})


if __name__ == "__main__":
    unittest.main()
