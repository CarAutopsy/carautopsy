#!/usr/bin/env python3
"""Tests for the R-OC DE HSN/TSN corpus and its reproducible extractor.

Part 1 (always runs): validates the committed corpus against the #310 contract —
schema, unique IDs, leading zeros, no null-TSN junk rows, shard bounds, and
manifest/coverage count parity. No raw artifact required.

Part 2 (runs only when the hash-pinned XLSX is available via ROSETTA_FZ6_XLSX):
re-extracts to a temp dir and asserts byte-identical reproduction of every
committed shard, the 61,294 clean count, and determinism across two runs.

Run:  python -m unittest test_extract_fz6 -v
"""
import glob
import hashlib
import json
import os
import tempfile
import unittest

import extract_fz6 as ex

LANE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OBS = os.path.join(LANE, "observations")
REQUIRED = ["observation_id", "country", "system", "code_components", "status",
            "identity", "source_ref", "source_scope", "rights_status",
            "candidate_config_ids", "identity_match_status", "evidence", "limitations"]
SHARD_MAX_BYTES = 5 * 1024 * 1024
SHARD_MAX_ROWS = 10000


def read_bytes(path):
    with open(path, "rb") as f:
        return f.read()


def load_corpus():
    rows = []
    for path in sorted(glob.glob(os.path.join(OBS, "*.jsonl"))):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
    return rows


class TestCommittedCorpus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = load_corpus()
        cls.manifest = json.load(open(os.path.join(LANE, "manifest.json"), encoding="utf-8"))
        cls.coverage = json.load(open(os.path.join(LANE, "coverage.json"), encoding="utf-8"))

    def test_schema_complete(self):
        for o in self.rows:
            for k in REQUIRED:
                self.assertIn(k, o, "missing %s in %s" % (k, o.get("observation_id")))

    def test_unique_observation_ids(self):
        ids = [o["observation_id"] for o in self.rows]
        self.assertEqual(len(ids), len(set(ids)))

    def test_no_null_tsn_junk(self):
        for o in self.rows:
            cc = o["code_components"]
            self.assertIsNotNone(cc["hsn"])
            self.assertIsNotNone(cc["tsn"], "null-TSN junk row: %s" % o["observation_id"])
            self.assertNotIn("Kraftfahrt-Bundesamt", cc["hsn"])
            self.assertNotIn("Inhaltsverzeichnis", cc["hsn"])

    def test_leading_zeros_preserved(self):
        self.assertTrue(any(o["code_components"]["hsn"] == "0001" for o in self.rows))
        self.assertTrue(any(o["code_components"]["tsn"] == "096" for o in self.rows))
        for o in self.rows:
            self.assertIsInstance(o["code_components"]["hsn"], str)
            self.assertIsInstance(o["code_components"]["tsn"], str)

    def test_shard_bounds(self):
        for path in sorted(glob.glob(os.path.join(OBS, "*.jsonl"))):
            self.assertLessEqual(os.path.getsize(path), SHARD_MAX_BYTES)
            with open(path, encoding="utf-8") as f:
                n = sum(1 for line in f if line.strip())
            self.assertLessEqual(n, SHARD_MAX_ROWS)

    def test_manifest_count_parity(self):
        n = len(self.rows)
        self.assertEqual(self.manifest["counts"]["DE_HSN_TSN_observations"], n)
        self.assertEqual(self.manifest["counts"]["total_observations"], n)
        self.assertEqual(self.manifest["by_country"]["DE"], n)
        self.assertEqual(self.coverage["by_country"]["DE"]["observations"], n)
        self.assertEqual(self.coverage["unmatched"], n)
        distinct_hsn = len({o["code_components"]["hsn"] for o in self.rows})
        self.assertEqual(self.manifest["counts"]["DE_distinct_hsn"], distinct_hsn)

    def test_manifest_file_hashes(self):
        for entry in self.manifest["files"]:
            path = os.path.join(LANE, entry["path"])
            blob = open(path, "rb").read()
            self.assertEqual(hashlib.sha256(blob).hexdigest(), entry["sha256"])
            self.assertEqual(sum(1 for l in blob.decode("utf-8").splitlines() if l.strip()),
                             entry["rows"])

    def test_no_private_scope(self):
        for o in self.rows:
            self.assertEqual(o["source_scope"], "PUBLIC")
            self.assertEqual(o["candidate_config_ids"], [])


@unittest.skipUnless(os.environ.get("ROSETTA_FZ6_XLSX"),
                     "set ROSETTA_FZ6_XLSX to the hash-pinned fz6_2024.xlsx to run extraction tests")
class TestExtractionReproducibility(unittest.TestCase):
    def test_reproduces_committed_shards(self):
        xlsx = os.environ["ROSETTA_FZ6_XLSX"]
        self.assertEqual(ex.sha256_file(xlsx), ex.EXPECTED_SHA256)
        with tempfile.TemporaryDirectory() as tmp:
            obs = list(ex.iter_observations(xlsx, ex.EXPECTED_SHA256))
            self.assertEqual(len(obs), 61294)
            shards = ex.write_corpus(obs, tmp)
            for entry in shards:
                a = open(os.path.join(tmp, entry["path"]), "rb").read()
                b = open(os.path.join(LANE, entry["path"]), "rb").read()
                self.assertEqual(a, b, "shard %s not reproduced" % entry["path"])

    def test_deterministic(self):
        xlsx = os.environ["ROSETTA_FZ6_XLSX"]
        obs = list(ex.iter_observations(xlsx, ex.EXPECTED_SHA256))
        with tempfile.TemporaryDirectory() as t1, tempfile.TemporaryDirectory() as t2:
            s1 = ex.write_corpus(obs, t1)
            s2 = ex.write_corpus(obs, t2)
            self.assertEqual(s1, s2)
            for e1, e2 in zip(s1, s2):
                self.assertEqual(open(os.path.join(t1, e1["path"]), "rb").read(),
                                 open(os.path.join(t2, e2["path"]), "rb").read())


if __name__ == "__main__":
    unittest.main()
