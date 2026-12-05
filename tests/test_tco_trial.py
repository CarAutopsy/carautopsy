"""Tests for the offline TCO trial harness (scripts/tco_trial.py)."""
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
import tco_trial as tt  # noqa: E402

RESEARCH = {
    "records": [{
        "fuel": "Elektrisch (BEV)", "category": "M1", "continuous_kW": 150, "own_kg": 1850,
        "gvw_kg": 2300, "kwh_100km": 17.0, "curb_note": "range only",
    }]
}


def _git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def _input(path, value, transform=None):
    entry = {"status": "RESEARCH_UNVERIFIED", "source": "synth", "json_path": path, "source_value": value}
    if transform:
        entry["transform"] = transform
    return entry


def _car(car_id="synthetic-bev", drop=None):
    inputs = {
        "identity.powertrain": _input("records[0].fuel", "Elektrisch (BEV)",
                                      {"op": "enum", "map": {"Elektrisch (BEV)": "bev"}}),
        "identity.vehicle_class": _input("records[0].category", "M1"),
        "registration.first_registration_date": {"status": "SCENARIO", "value": "2026-12-05"},
        "performance.electric_motor_continuous_power_w": _input("records[0].continuous_kW", 150,
                                                                {"op": "scale", "factor": 1000}),
        "dimensions.own_weight_kg": _input("records[0].own_kg", 1850),
        "dimensions.max_permissible_mass_kg": _input("records[0].gvw_kg", 2300),
        "energy.consumption_wh_km.wltp_combined": _input("records[0].kwh_100km", 17.0,
                                                         {"op": "scale", "factor": 10}),
    }
    if drop:
        inputs[drop] = {"status": "MISSING", "reason": "synthetic gap",
                        "evidence": {"source": "synth", "json_path": "records[0].curb_note",
                                     "source_value": "range only"}}
    return {"car_id": car_id, "display_name": car_id, "make": "Synth", "model": "S", "trim": "T",
            "powertrain_family": "bev", "inputs": inputs}


class TrialRepo:
    """A throwaway git repo holding one committed research file and one pilot spec."""

    def __init__(self, cars, sha_override=None):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        _git(self.root, "init", "-q")
        research = self.root / "data/research/synth.json"
        research.parent.mkdir(parents=True)
        research.write_bytes(json.dumps(RESEARCH).encode())
        sha = sha_override or hashlib.sha256(research.read_bytes()).hexdigest()
        spec = {"trial_id": "TCO_TRIAL_TEST", "trial_date": "2026-12-05",
                "scenario": {"first_registration_date": "2026-12-05", "market": "AT"},
                "sources": {"synth": {"file": "data/research/synth.json", "blob_sha256": sha}},
                "cars": cars}
        self.spec = self.root / "data/trials/pilot_set_test.json"
        self.spec.parent.mkdir(parents=True)
        self.spec.write_bytes(json.dumps(spec).encode())
        _git(self.root, "add", "-A")
        _git(self.root, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "fixture")

    def files(self):
        return sorted(p.relative_to(self.root).as_posix() for p in self.root.rglob("*")
                      if p.is_file() and ".git" not in p.parts)

    def close(self):
        self._tmp.cleanup()


class HashVerificationTest(unittest.TestCase):
    def test_mismatched_blob_hash_fails_closed_and_writes_nothing(self):
        repo = TrialRepo([_car()], sha_override="0" * 64)
        try:
            before = repo.files()
            with self.assertRaises(tt.SourceHashMismatch):
                tt.build_report(repo.spec, repo.root, [("local", REPO)])
            rc = tt.main([str(repo.spec), "--repo", str(repo.root), "--engine-ref", f"local={REPO}"])
            self.assertEqual(rc, 2)
            self.assertEqual(repo.files(), before)
        finally:
            repo.close()

    def test_cited_value_must_match_blob(self):
        car = _car()
        car["inputs"]["dimensions.own_weight_kg"]["source_value"] = 1700
        repo = TrialRepo([car])
        try:
            with self.assertRaises(tt.CitationMismatch):
                tt.build_report(repo.spec, repo.root, [("local", REPO)])
        finally:
            repo.close()

    def test_uncommitted_source_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            _git(tmp, "init", "-q")
            spec = {"sources": {"x": {"file": "data/research/none.json", "blob_sha256": "0" * 64}}}
            with self.assertRaises(tt.SourceHashMismatch):
                tt.verify_sources(spec, tmp)


class MissingInputTest(unittest.TestCase):
    def test_missing_input_is_refused_never_zero(self):
        repo = TrialRepo([_car(drop="dimensions.own_weight_kg")])
        try:
            report = tt.build_report(repo.spec, repo.root, [("local", REPO)])
            summary = report["engines"]["local"]["cars"]["synthetic-bev"]
            self.assertEqual(summary["status"], "REFUSED")
            self.assertIn("own_weight_kg", summary["error"])
            self.assertNotIn("total_eur", summary)
            self.assertNotIn("lines", summary)
            self.assertIn("dimensions.own_weight_kg", report["cars"][0]["missing_inputs"])
        finally:
            repo.close()

    def test_missing_entry_with_value_is_rejected(self):
        car = _car(drop="dimensions.own_weight_kg")
        car["inputs"]["dimensions.own_weight_kg"]["value"] = 0
        with self.assertRaises(tt.TrialError):
            tt.assemble_vehicle(car, {"synth": RESEARCH})


class ProvenanceRenderTest(unittest.TestCase):
    def test_owner_ruling_excerpt_and_caveat_reach_the_report(self):
        car = _car()
        car["inputs"]["identity.vehicle_class"].update(
            owner_ruling="OWNER_RULING_M1", excerpt='{"category": "M1"}')
        car["inputs"]["dimensions.own_weight_kg"]["caveat"] = "definition caveat: Norm nicht ausgewiesen"
        _, coverage = tt.assemble_vehicle(car, {"synth": RESEARCH})
        rows = {r["input"]: r for r in coverage}
        self.assertEqual(rows["identity.vehicle_class"]["owner_ruling"], "OWNER_RULING_M1")
        self.assertEqual(rows["identity.vehicle_class"]["excerpt"], '{"category": "M1"}')
        self.assertIn("Norm nicht ausgewiesen", rows["dimensions.own_weight_kg"]["caveat"])
        line = tt._provenance(rows["identity.vehicle_class"])
        self.assertIn("`OWNER_RULING_M1`", line)
        self.assertIn('excerpt `{"category": "M1"}`', line)
        self.assertIn("caveat: definition caveat", tt._provenance(rows["dimensions.own_weight_kg"]))
        self.assertEqual(tt._provenance({"input": "x"}), "")


class OutputBoundaryTest(unittest.TestCase):
    def test_paths_outside_trial_dirs_are_refused(self):
        for bad in ("catalog/x.json", "country-packs/AT/taxes.yaml", "tco-contract.json",
                    "apps/web/public/data/autopsies.json", "docs/trials/../../catalog/x.json",
                    "docs/trialsx/a.md", "../outside.md"):
            with self.assertRaises(tt.TrialError, msg=bad):
                tt.safe_output_path(REPO, bad)
        self.assertTrue(tt.safe_output_path(REPO, "docs/trials/a.md"))
        self.assertTrue(tt.safe_output_path(REPO, "data/trials/a.json"))

    def test_main_refuses_out_dir_outside_trials(self):
        repo = TrialRepo([_car()])
        try:
            before = repo.files()
            rc = tt.main([str(repo.spec), "--repo", str(repo.root), "--engine-ref", f"local={REPO}",
                          "--out-dir", "catalog"])
            self.assertEqual(rc, 2)
            self.assertEqual(repo.files(), before)
        finally:
            repo.close()


class EngineDirtyTest(unittest.TestCase):
    def test_untracked_file_marks_engine_dirty(self):
        repo = TrialRepo([_car()])
        try:
            self.assertFalse(tt.engine_dirty(repo.root))
            (repo.root / "engine_extra.py").write_text("x = 1", encoding="utf-8")
            self.assertTrue(tt.engine_dirty(repo.root))
        finally:
            repo.close()


class EndToEndTest(unittest.TestCase):
    def test_synthetic_fixture_runs_end_to_end(self):
        repo = TrialRepo([_car()])
        try:
            before = set(repo.files())
            rc = tt.main([str(repo.spec), "--repo", str(repo.root), "--engine-ref", f"a={REPO}",
                          "--engine-ref", f"b={REPO}"])
            self.assertEqual(rc, 0)
            new = set(repo.files()) - before
            self.assertEqual(new, {"docs/trials/TCO_TRIAL_TEST.md", "docs/trials/TCO_TRIAL_TEST.json"})
            report = json.loads((repo.root / "docs/trials/TCO_TRIAL_TEST.json").read_text(encoding="utf-8"))
            s = report["engines"]["a"]["cars"]["synthetic-bev"]
            self.assertEqual(s["status"], "RAN")
            self.assertGreater(s["total_eur"], 0)
            self.assertAlmostEqual(s["total_eur"], sum(line["eur"] for line in s["lines"]), places=1)
            self.assertAlmostEqual(s["per_km_eur"], s["total_eur"] / (s["years"] * s["annual_km"]), places=4)
            self.assertEqual(s["first_registration_date_source"], "scenario")
            for line in s["lines"]:
                self.assertEqual(line["labels"], ["TRIAL", "RESEARCH_UNVERIFIED", "NOT_FOR_PUBLICATION"])
            self.assertEqual(report["comparison"][0]["explanation"], "no line changed")
            md = (repo.root / "docs/trials/TCO_TRIAL_TEST.md").read_text(encoding="utf-8")
            self.assertIn("NOT_FOR_PUBLICATION", md)
        finally:
            repo.close()


if __name__ == "__main__":
    unittest.main()
