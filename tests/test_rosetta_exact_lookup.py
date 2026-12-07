"""Acceptance tests for the deterministic ROSETTA exact national-code lookup module.

Covers Wave 2 requirements:

  * strict ``normalize_lookup_query`` rejection (blank / too-short / malformed / wildcard,
    substring Natcodes, missing HSN leading zeros, bare 3-letter tokens without ``TSN:``),
  * exact AT Natcode, DE HSN/TSN, CH_TG (``AX*`` and standard), and EU WVTA/TVV lookups,
  * explicit ``TSN:<code>`` vs bare 3-letter rejection on ``DE_KBA_HHN_PARTIAL``,
  * strict fail-closed rights gating when ``owner_internal=False``,
  * zero silent candidate truncation (including a synthetic >5-candidate fixture), and
  * clean behaviour when the SQLite database has zero identifier rows (``PUBLIC_ONLY``).
"""

from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from rosetta_exact_lookup import (  # noqa: E402
    PUBLIC_EXPORT_RIGHTS_ALLOWLIST,
    lookup_national_code,
    normalize_lookup_query,
)

DB_PATH = ROOT / "data/inventory/carautopsy.db"

# Minimal schema compatible with the columns read by ``lookup_national_code``.
_SYNTH_SCHEMA = """
CREATE TABLE identifier_observations (
    observation_id TEXT PRIMARY KEY,
    source_issue INTEGER,
    country TEXT,
    system TEXT,
    raw_code TEXT,
    status TEXT,
    make TEXT,
    model TEXT,
    generation TEXT,
    variant TEXT,
    model_year INTEGER,
    drivetrain TEXT,
    powertrain TEXT,
    source_id TEXT,
    source_url TEXT,
    document_date TEXT,
    source_scope TEXT,
    rights_status TEXT,
    public_export_allowed INTEGER,
    identity_match_status TEXT,
    evidence_note TEXT
);
CREATE TABLE configurations (
    config_id TEXT PRIMARY KEY,
    make TEXT,
    model TEXT,
    generation TEXT,
    variant TEXT,
    trim TEXT,
    model_year INTEGER,
    powertrain TEXT,
    drivetrain TEXT,
    body_style TEXT,
    completeness_score INTEGER,
    confidence TEXT,
    identity_status TEXT
);
CREATE TABLE configuration_identifier_links (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    config_id TEXT,
    observation_id TEXT,
    match_status TEXT
);
"""


def _insert_observation(conn: sqlite3.Connection, obs_id: str, **overrides: object) -> None:
    row = {
        "observation_id": obs_id,
        "source_issue": None,
        "country": "CH",
        "system": "CH_TG",
        "raw_code": "1XY999",
        "status": "OBSERVED",
        "make": "Make",
        "model": "Model",
        "generation": None,
        "variant": None,
        "model_year": None,
        "drivetrain": None,
        "powertrain": None,
        "source_id": "SYNTH",
        "source_url": None,
        "document_date": None,
        "source_scope": "PUBLIC_ONLY",
        "rights_status": "OGD-CH-ATTRIBUTION-REQUIRED",
        "public_export_allowed": 0,
        "identity_match_status": "AMBIGUOUS",
        "evidence_note": None,
    }
    row.update(overrides)
    cols = ", ".join(row.keys())
    marks = ", ".join("?" for _ in row)
    conn.execute(f"INSERT INTO identifier_observations ({cols}) VALUES ({marks})", list(row.values()))


def _insert_config(conn: sqlite3.Connection, config_id: str, **overrides: object) -> None:
    row = {
        "config_id": config_id,
        "make": "Make",
        "model": "Model",
        "generation": None,
        "variant": "Variant",
        "trim": None,
        "model_year": 2026,
        "powertrain": "BEV",
        "drivetrain": None,
        "body_style": None,
        "completeness_score": 100,
        "confidence": "canonical",
        "identity_status": "RESOLVED_CONFIGURATION",
    }
    row.update(overrides)
    cols = ", ".join(row.keys())
    marks = ", ".join("?" for _ in row)
    conn.execute(f"INSERT INTO configurations ({cols}) VALUES ({marks})", list(row.values()))


def _build_synthetic_db() -> tuple[tempfile.TemporaryDirectory, Path, sqlite3.Connection]:
    tmp = tempfile.TemporaryDirectory()
    path = Path(tmp.name) / "synthetic.db"
    conn = sqlite3.connect(str(path))
    conn.executescript(_SYNTH_SCHEMA)
    conn.commit()
    return tmp, path, conn


class NormalizeLookupQueryTests(unittest.TestCase):
    """Pure normalization behaviour (no database)."""

    def test_valid_queries(self) -> None:
        cases = [
            ("267620", "AT_NATCODE", "267620"),
            ("0603/CKV", "DE_HSN_TSN", "0603/CKV"),
            ("0001/096", "DE_HSN_TSN", "0001/096"),
            ("1TD801", "CH_TG", "1TD801"),
            ("AXK103", "CH_TG", "AXK103"),
            ("1CO101", "CH_TG", "1CO101"),
            ("1JC201", "CH_TG", "1JC201"),
            ("e9*2007/46*6537*00", "EU_TYPE_APPROVAL_TVV", "e9*2007/46*6537*00"),
            ("E1*2001/116*0220*44", "EU_TYPE_APPROVAL_TVV", "E1*2001/116*0220*44"),
            ("TSN:ABK", "DE_KBA_HHN_PARTIAL", "ABK"),
            ("tsn:abk", "DE_KBA_HHN_PARTIAL", "ABK"),
        ]
        for query, system, normalized in cases:
            with self.subTest(query=query):
                result = normalize_lookup_query(query)
                self.assertEqual(result["status"], "VALID", result)
                self.assertEqual(result["system"], system)
                self.assertEqual(result["normalized_code"], normalized)
                self.assertTrue(result["lookup_tokens"])

    def test_rejects_blank_too_short_and_malformed(self) -> None:
        for query in ("", "   ", None, "2676", "26", "a", "AB", "AB/CD/EF", "0603/CKVX", "0603/CK"):
            with self.subTest(query=query):
                result = normalize_lookup_query(query)  # type: ignore[arg-type]
                self.assertEqual(result["status"], "INVALID_QUERY", result)

    def test_rejects_wildcards(self) -> None:
        # SQL wildcard characters are always rejected with an explicit reason.
        for query in ("26%620", "2676_0", "2676?0"):
            with self.subTest(query=query):
                result = normalize_lookup_query(query)
                self.assertEqual(result["status"], "INVALID_QUERY", result)
                self.assertIn("wildcard", result.get("reason", ""))

        # '*' is only legal inside EU WVTA tokens; anywhere else it is rejected.
        for query in ("1TD80*", "*", "26*620"):
            with self.subTest(query=query):
                result = normalize_lookup_query(query)
                self.assertEqual(result["status"], "INVALID_QUERY", result)

    def test_at_natcode_exact_six_digits_with_leading_zero_preserved(self) -> None:
        # Exact six-digit Natcode is valid and its leading zeros are preserved verbatim.
        result = normalize_lookup_query("060123")
        self.assertEqual(result["status"], "VALID")
        self.assertEqual(result["normalized_code"], "060123")

        # Five-digit substrings are rejected, never matched partially.
        for bad in ("26762", "67620", "6762"):
            self.assertEqual(normalize_lookup_query(bad)["status"], "INVALID_QUERY", bad)

    def test_de_hsn_tsn_rejects_missing_leading_zero_and_substrings(self) -> None:
        # 603/CKV is a missing-leading-zero form of 0603/CKV and must be rejected.
        self.assertEqual(normalize_lookup_query("603/CKV")["status"], "INVALID_QUERY")
        self.assertEqual(normalize_lookup_query("0603/CKV")["status"], "VALID")

        # Partial substrings are rejected.
        self.assertEqual(normalize_lookup_query("0603/CK")["status"], "INVALID_QUERY")
        self.assertEqual(normalize_lookup_query("603/CKVX")["status"], "INVALID_QUERY")

    def test_bare_three_letter_rejected_without_tsn_prefix(self) -> None:
        for bad in ("BMW", "ABK"):
            result = normalize_lookup_query(bad)
            self.assertEqual(result["status"], "INVALID_QUERY", bad)
            self.assertIn("TSN", result.get("reason", ""))

        # The explicit TSN: prefix is required to reach DE_KBA_HHN_PARTIAL rows.
        result = normalize_lookup_query("TSN:ABK")
        self.assertEqual(result["status"], "VALID")
        self.assertEqual(result["system"], "DE_KBA_HHN_PARTIAL")

    def test_ch_tg_ax_and_standard_forms(self) -> None:
        self.assertEqual(normalize_lookup_query("AXK103")["system"], "CH_TG")
        self.assertEqual(normalize_lookup_query("1TD801")["system"], "CH_TG")
        self.assertEqual(normalize_lookup_query("1AA101")["system"], "CH_TG")


class LookupNationalCodeRealDbTests(unittest.TestCase):
    """Exact-code lookup against the consolidated SQLite database."""

    @classmethod
    def setUpClass(cls) -> None:
        if not DB_PATH.exists():
            raise unittest.SkipTest(f"{DB_PATH} not present")
        conn = sqlite3.connect(str(DB_PATH))
        try:
            obs_count = conn.execute("SELECT COUNT(*) FROM identifier_observations").fetchone()[0]
        finally:
            conn.close()
        if obs_count == 0:
            raise unittest.SkipTest("PUBLIC_ONLY DB intentionally has 0 staged identifier observations")

    def test_exact_at_natcode_internal_vs_rejected_substrings(self) -> None:
        result = lookup_national_code("267620", db_path=DB_PATH, owner_internal=True)
        self.assertEqual(result["status"], "OK")
        self.assertEqual(result["system"], "AT_NATCODE")
        self.assertEqual(result["match_status"], "AMBIGUOUS")
        self.assertEqual(result["candidate_count"], 3)
        self.assertEqual(len(result["candidates"]), 3)
        self.assertTrue(all(c["match_status"] == "AMBIGUOUS" for c in result["candidates"]))
        self.assertTrue(any(c["provenance"]["rights_status"] == "EUROTAX_RESTRICTED" for c in result["candidates"]))

        for bad in ("26762", "67620"):
            self.assertEqual(lookup_national_code(bad, db_path=DB_PATH)["status"], "INVALID_QUERY", bad)

    def test_de_hsn_tsn_leading_zero_exact(self) -> None:
        self.assertEqual(lookup_national_code("603/CKV", db_path=DB_PATH)["status"], "INVALID_QUERY")

        result = lookup_national_code("0603/CKV", db_path=DB_PATH, owner_internal=True)
        self.assertEqual(result["status"], "OK")
        self.assertEqual(result["system"], "DE_HSN_TSN")
        # 8 links preserved (no truncation), FAMILY_CANDIDATE present via the LOCAL_ONLY row.
        self.assertEqual(result["candidate_count"], 8)
        self.assertEqual(result["match_status"], "FAMILY_CANDIDATE")

    def test_explicit_tsn_vs_bare_three_letter(self) -> None:
        self.assertEqual(lookup_national_code("BMW", db_path=DB_PATH)["status"], "INVALID_QUERY")

        result = lookup_national_code("TSN:ABK", db_path=DB_PATH, owner_internal=True)
        self.assertEqual(result["status"], "OK")
        self.assertEqual(result["system"], "DE_KBA_HHN_PARTIAL")
        self.assertGreater(result["candidate_count"], 0)
        self.assertEqual(result["match_status"], "AMBIGUOUS")

    def test_ch_tg_matched_vs_unmatched_non_m1_and_de_unmatched(self) -> None:
        matched = {
            "1TD801": 12,
            "AXK103": 2,
            "1CO101": 6,
            "1JC201": 3,
        }
        for code, expected_count in matched.items():
            with self.subTest(code=code):
                result = lookup_national_code(code, db_path=DB_PATH, owner_internal=True)
                self.assertEqual(result["status"], "OK", code)
                self.assertEqual(result["system"], "CH_TG", code)
                self.assertEqual(result["candidate_count"], expected_count, code)
                self.assertGreater(result["candidate_count"], 0, code)

        # 1AA101 (non-M1 CH_TG) and 0001/096 (DE unmatched) are staged, not matched.
        for code in ("1AA101", "0001/096"):
            with self.subTest(code=code):
                result = lookup_national_code(code, db_path=DB_PATH, owner_internal=True)
                self.assertEqual(result["status"], "OK", code)
                self.assertEqual(result["candidate_count"], 0, code)
                self.assertEqual(result["match_status"], "UNMATCHED_STAGED", code)
                self.assertEqual(len(result["unmatched"]), 1, code)

    def test_eu_wvta_matched(self) -> None:
        result = lookup_national_code("e9*2007/46*6537*00", db_path=DB_PATH, owner_internal=True)
        self.assertEqual(result["status"], "OK")
        self.assertEqual(result["system"], "EU_TYPE_APPROVAL_TVV")
        self.assertEqual(result["match_status"], "FAMILY_CANDIDATE")
        self.assertGreater(result["candidate_count"], 0)

    def test_fail_closed_rights_gating_when_not_internal(self) -> None:
        # Restricted / non-allowlisted / LOCAL_ONLY rows must all be hidden.
        for code in ("267620", "0603/CKV", "1TD801", "AXK103", "1AA101", "0001/096"):
            with self.subTest(code=code):
                result = lookup_national_code(code, db_path=DB_PATH, owner_internal=False)
                self.assertEqual(result["status"], "OK", code)
                self.assertEqual(result["candidate_count"], 0, code)
                self.assertEqual(result["unmatched"], [], code)
                self.assertEqual(result["matched_config_ids"], [], code)

    def test_public_rows_still_visible_when_not_internal(self) -> None:
        # DL_DE_BY_2_0 (DE_KBA_HHN_PARTIAL) is in the allowlist and stays visible.
        tsn = lookup_national_code("TSN:ABK", db_path=DB_PATH, owner_internal=False)
        self.assertGreater(tsn["candidate_count"], 0)
        self.assertTrue(all(
            c["provenance"]["rights_status"] in PUBLIC_EXPORT_RIGHTS_ALLOWLIST
            for c in tsn["candidates"]
        ))
        self.assertTrue(all(c["provenance"]["source_scope"] != "LOCAL_ONLY" for c in tsn["candidates"]))

        # The allowlisted EU observation is visible; the non-allowlisted twin is not.
        eu = lookup_national_code("e9*2007/46*6537*00", db_path=DB_PATH, owner_internal=False)
        self.assertGreater(eu["candidate_count"], 0)
        self.assertTrue(all(
            c["provenance"]["rights_status"] in PUBLIC_EXPORT_RIGHTS_ALLOWLIST
            for c in eu["candidates"]
        ))

    def test_zero_truncation_on_real_db(self) -> None:
        # 1TD801 carries 12 candidate links; all 12 must be preserved (never sliced to 5).
        result = lookup_national_code("1TD801", db_path=DB_PATH, owner_internal=True)
        self.assertEqual(result["candidate_count"], 12)
        self.assertEqual(len(result["candidates"]), 12)
        self.assertEqual(len(result["matched_config_ids"]), 12)

    def test_cli_usage(self) -> None:
        script = ROOT / "scripts" / "rosetta_exact_lookup.py"
        proc = subprocess.run(
            [sys.executable, str(script), "--code", "AXK103", "--owner-internal"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            cwd=str(ROOT),
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        doc = json.loads(proc.stdout)
        self.assertEqual(doc["status"], "OK")
        self.assertGreater(doc["candidate_count"], 0)


class LookupNationalCodeSyntheticTests(unittest.TestCase):
    """Synthetic-database behaviour (zero truncation, empty DB, fail-closed)."""

    def test_zero_truncation_synthetic_more_than_five_candidates(self) -> None:
        tmp, path, conn = _build_synthetic_db()
        self.addCleanup(tmp.cleanup)
        try:
            _insert_observation(conn, "obs-many")
            for i in range(7):
                _insert_config(conn, f"cfg-{i}", make=f"Make{i}")
                conn.execute(
                    "INSERT INTO configuration_identifier_links (config_id, observation_id, match_status) VALUES (?, ?, ?)",
                    (f"cfg-{i}", "obs-many", "AMBIGUOUS"),
                )
            conn.commit()
        finally:
            conn.close()

        result = lookup_national_code("1XY999", db_path=path, owner_internal=True)
        self.assertEqual(result["status"], "OK")
        self.assertEqual(result["candidate_count"], 7)
        self.assertEqual(len(result["candidates"]), 7)
        self.assertEqual(len(result["matched_config_ids"]), 7)
        self.assertEqual(result["match_status"], "AMBIGUOUS")

    def test_empty_identifier_table_returns_clean_no_match(self) -> None:
        tmp, path, conn = _build_synthetic_db()
        self.addCleanup(tmp.cleanup)
        conn.close()  # zero identifier rows; nothing inserted

        result = lookup_national_code("AXK103", db_path=path, owner_internal=False)
        self.assertEqual(result["status"], "OK")
        self.assertEqual(result["match_status"], "NO_MATCH")
        self.assertEqual(result["candidate_count"], 0)
        self.assertEqual(result["candidates"], [])
        self.assertEqual(result["unmatched"], [])

    def test_fail_closed_gating_on_synthetic_rows(self) -> None:
        tmp, path, conn = _build_synthetic_db()
        self.addCleanup(tmp.cleanup)
        try:
            # Restricted EUROTAX row: public_export_allowed=0 and rights not allowlisted.
            _insert_observation(conn, "obs-restricted", system="DE_KBA_HHN_PARTIAL", raw_code="AAA",
                                rights_status="EUROTAX_RESTRICTED", source_scope="PUBLIC_ONLY",
                                public_export_allowed=0)
            # LOCAL_ONLY row: allowlisted rights + public flag, but LOCAL_ONLY scope must still hide it.
            _insert_observation(conn, "obs-local", system="DE_KBA_HHN_PARTIAL", raw_code="BBB",
                                rights_status="DL_DE_BY_2_0", source_scope="LOCAL_ONLY",
                                public_export_allowed=1)
            # Allowlisted PUBLIC_ONLY row: visible when not internal.
            _insert_observation(conn, "obs-public", system="DE_KBA_HHN_PARTIAL", raw_code="CCC",
                                rights_status="DL_DE_BY_2_0", source_scope="PUBLIC_ONLY",
                                public_export_allowed=1)
            for oid in ("obs-restricted", "obs-local", "obs-public"):
                _insert_config(conn, f"cfg-{oid}", make=oid)
                conn.execute(
                    "INSERT INTO configuration_identifier_links (config_id, observation_id, match_status) VALUES (?, ?, ?)",
                    (f"cfg-{oid}", oid, "AMBIGUOUS"),
                )
            conn.commit()
        finally:
            conn.close()

        for code in ("TSN:AAA", "TSN:BBB"):
            result = lookup_national_code(code, db_path=path, owner_internal=False)
            self.assertEqual(result["candidate_count"], 0, code)

        visible = lookup_national_code("TSN:CCC", db_path=path, owner_internal=False)
        self.assertEqual(visible["candidate_count"], 1)
        self.assertEqual(visible["candidates"][0]["provenance"]["observation_id"], "obs-public")

        # With owner_internal=True, all three are visible again (gating lifted).
        internal = lookup_national_code("TSN:AAA", db_path=path, owner_internal=True)
        self.assertEqual(internal["candidate_count"], 1)


if __name__ == "__main__":
    unittest.main()
