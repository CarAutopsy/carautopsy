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


    def verdict_selector(self, ca_id, entries, *, verdict=None, market="AT", mutate=None):
        """Issue a gate verdict, optionally change the world, then build the selector and read the flag."""
        conn = index_db.connect(self.master, readonly=True)
        mapped = conn.execute("SELECT 1 FROM snapshot_refs WHERE ca_id = ?", (ca_id,)).fetchone()
        conn.close()
        if not mapped:
            trident_trial._synthetic_reviewed_mapping(self.master, ca_id)
        register = evidence.register_with(self.base, entries, self.tmp / "register.json", synthetic_pad=True)
        gate_file = Path(ROOT) / "engine" / "field_provenance.py"
        verdict = verdict or evidence.issue_verdict(self.gate, self.master, ca_id, market, chronos_root=Path(ROOT),
                                                    register_path=register, artifact_root=self.art, as_of=AS_OF)
        if mutate:
            mutate(register)
        path = self.tmp / "sel.sqlite3"
        exporter.build_selector_index(self.master, path, as_of=AS_OF, verdicts={(ca_id, market): verdict},
                                      register_path=register, gate_path=gate_file, artifact_root=self.art)
        conn = sqlite3.connect(path)
        return verdict, conn.execute("SELECT verified_eligible FROM selector WHERE ca_id = ? AND market = ?",
                                     (ca_id, market)).fetchone()[0]

    def test_verified_flag_follows_an_actual_gate_verdict(self):
        ca_id, entries = self.vehicle()
        verdict, flag = self.verdict_selector(ca_id, entries)
        self.assertEqual((verdict["findings"], flag), ([], 1))

    def test_a_verdict_with_findings_never_verifies(self):
        ca_id, entries = self.vehicle()
        register = evidence.register_with(self.base, {}, self.tmp / "raw.json", synthetic_pad=True)
        verdict = evidence.issue_verdict(self.gate, self.master, ca_id, "AT", chronos_root=Path(ROOT),
                                         register_path=register, artifact_root=self.art, as_of=AS_OF)
        self.assertTrue(verdict["findings"])
        self.assertEqual(self.verdict_selector(ca_id, entries, verdict=verdict)[1], 0)

    def test_every_stale_binding_invalidates_the_verdict(self):
        ca_id, entries = self.vehicle()
        verdict, _ = self.verdict_selector(ca_id, entries)
        cases = {"record": {"record_sha256": "0" * 64}, "market": {"market": "DE"}, "mode": {"mode": "internal"},
                 "register": {"register_sha256": "0" * 64}, "gate": {"gate_sha256": "0" * 64},
                 "artifacts": {"artifact_sha256": ["0" * 64]}, "snapshot": {"snapshot_sha256": ["0" * 64]},
                 "ca_id": {"ca_id": "ca.999999999999"}, "findings": {"findings": ["x"]}, "kind": {"kind": "other"}}
        for name, change in cases.items():
            with self.subTest(name):
                self.assertEqual(self.verdict_selector(ca_id, entries, verdict={**verdict, **change})[1], 0)
        extra = {**verdict, "caller_says_verified": True}
        self.assertEqual(self.verdict_selector(ca_id, entries, verdict=extra)[1], 0)

    def test_changed_world_after_the_verdict_makes_it_stale(self):
        ca_id, entries = self.vehicle()
        verdict, _ = self.verdict_selector(ca_id, entries)
        # register changed (for example a new retraction): same verdict, different register bytes
        def new_retraction(register):
            data = json.loads(register.read_text())
            data["incident"] = 99
            register.write_text(json.dumps(data))
        self.assertEqual(self.verdict_selector(ca_id, entries, verdict=verdict, mutate=new_retraction)[1], 0)
        # artifact bytes changed
        (self.art / "synthetic" / "a.txt").write_text("changed", encoding="utf-8")
        self.assertEqual(self.verdict_selector(ca_id, entries, verdict=verdict)[1], 0)

    def test_a_changed_record_makes_the_verdict_stale(self):
        ca_id, entries = self.vehicle()
        verdict, _ = self.verdict_selector(ca_id, entries)
        conn = index_db.connect(self.master)
        conn.execute("UPDATE vehicle_config SET record_status = 'published' WHERE ca_id = ?", (ca_id,))
        conn.close()
        self.assertEqual(self.verdict_selector(ca_id, entries, verdict=verdict)[1], 0)

    def test_no_reviewed_mapping_no_verification(self):
        ca_id, entries = self.vehicle()
        register = evidence.register_with(self.base, entries, self.tmp / "register.json", synthetic_pad=True)
        verdict = evidence.issue_verdict(self.gate, self.master, ca_id, "AT", chronos_root=Path(ROOT),
                                         register_path=register, artifact_root=self.art, as_of=AS_OF)
        path = self.tmp / "sel.sqlite3"
        exporter.build_selector_index(self.master, path, as_of=AS_OF, verdicts={(ca_id, "AT"): verdict},
                                      register_path=register, gate_path=Path(ROOT) / "engine" / "field_provenance.py",
                                      artifact_root=self.art)
        self.assertEqual(sqlite3.connect(path).execute("SELECT verified_eligible FROM selector").fetchone()[0], 0)

    def test_register_copies_never_land_in_the_repository_or_pad_real_receipts(self):
        _, entries = self.vehicle()
        with self.assertRaisesRegex(evidence.EvidenceError, "inside the repository"):
            evidence.register_with(self.base, entries, Path(ROOT) / "data" / "research" / "copy.json")
        with self.assertRaisesRegex(evidence.EvidenceError, "inside the repository"):
            evidence.register_with(self.base, entries, self.base)
        with self.assertRaisesRegex(evidence.EvidenceError, "synthetic receipts only"):
            evidence.register_with(self.base, {"real-receipt-1": {"claim_sha256": "0" * 64, "dependency_ids": []}},
                                   self.tmp / "x.json", synthetic_pad=True)

    def test_proposals_are_labelled_and_never_written_to_the_repository_register(self):
        ca_id, entries = self.vehicle()
        proposal = evidence.write_proposal(self.tmp / "proposal.json", entries)
        self.assertIn("Not accepted", json.loads(proposal.read_text())["notice"])
        repository = json.loads(self.base.read_text())
        self.assertEqual(repository["accepted_fields"], {})


if __name__ == "__main__":
    unittest.main()
