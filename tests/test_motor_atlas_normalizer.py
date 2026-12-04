"""Adversarial & regression tests for offline Qwen & Mistral MOTOR ATLAS normalization (A26)."""
from __future__ import annotations

import copy
import json
import sys
import tempfile
import unicodedata
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from motor_atlas_normalizer import (  # noqa: E402
    CONTRACT_NAME,
    MotorAtlasNormalizerError,
    guard_safe_path,
    main,
    normalize_motor_atlas_payload,
    read_bounded_json,
)

FIXTURE_DIR = ROOT / "tests" / "fixtures" / "motor_atlas_norm"
MISTRAL_FIX = FIXTURE_DIR / "sample_mistral.json"
QWEN_FIX = FIXTURE_DIR / "sample_qwen.json"


class MotorAtlasNormalizerTests(unittest.TestCase):
    def test_normalizes_mistral_and_real_qwen_schema_with_separated_digests(self) -> None:
        mistral_raw, mistral_artifact_sha = read_bounded_json(MISTRAL_FIX)
        qwen_raw, qwen_artifact_sha = read_bounded_json(QWEN_FIX)

        res_m = normalize_motor_atlas_payload(mistral_raw, artifact_sha256=mistral_artifact_sha)
        res_q = normalize_motor_atlas_payload(qwen_raw, artifact_sha256=qwen_artifact_sha)

        obs_m = res_m["observations"][0]
        self.assertEqual(res_m["contract"], CONTRACT_NAME)
        self.assertEqual(obs_m["source_format"], "mistral")
        self.assertEqual(obs_m["market"], "DE")
        self.assertEqual(obs_m["observations"]["power"]["system_power_kw"], 116.0)
        self.assertEqual(obs_m["observations"]["power"]["ice_power_kw"], 78.0)
        self.assertEqual(obs_m["observations"]["power"]["electric_motor_power_kw"], 36.0)
        self.assertIsNone(obs_m["observations"]["power"]["continuous_power_30min_kw"])
        self.assertEqual(obs_m["observations"]["list_price_minor"], 2729000)
        self.assertEqual(obs_m["artifact_raw_sha256"], mistral_artifact_sha)
        self.assertNotEqual(obs_m["artifact_raw_sha256"], obs_m["canonical_record_sha256"])
        self.assertEqual(obs_m["rights"]["declared_confidence_ignored"], "official")
        self.assertNotIn("raw_payload", obs_m)

        # Qwen records are sorted by observation_id: syn-qwen-hybrid-starting-unknown before syn-qwen-r5-at-exact
        by_id = {o["observation_id"]: o for o in res_q["observations"]}
        obs_q0 = by_id["syn-qwen-r5-at-exact"]
        self.assertEqual(obs_q0["source_format"], "qwen")
        self.assertEqual(obs_q0["market"], "AT")
        self.assertEqual(obs_q0["observations"]["power"]["peak_power_kw"], 110.0)
        self.assertEqual(obs_q0["observations"]["power"]["continuous_power_30min_kw"], 78.0)
        self.assertIsNone(obs_q0["observations"]["power"]["system_power_kw"])
        self.assertEqual(obs_q0["observations"]["masses"]["curb_mass_basis"], "eu_mass_in_running_order")
        self.assertIsNone(obs_q0["observations"]["masses"]["at_eigengewicht_kg"])
        self.assertEqual(obs_q0["observations"]["list_price_minor"], 3269000)
        self.assertEqual(obs_q0["unresolved_fields"], ["at_eigengewicht_kg"])
        self.assertNotIn("raw_payload", obs_q0)

        obs_q1 = by_id["syn-qwen-hybrid-starting-unknown"]
        self.assertEqual(obs_q1["observations"]["power"]["system_power_kw"], 96.0)
        self.assertEqual(obs_q1["observations"]["power"]["ice_power_kw"], 68.0)
        self.assertEqual(obs_q1["observations"]["power"]["electric_motor_power_kw"], 62.0)
        self.assertEqual(obs_q1["observations"]["masses"]["curb_mass_basis"], "din_unladen")
        self.assertEqual(obs_q1["observations"]["price"]["price_class"], "STARTING_FROM")
        self.assertEqual(obs_q1["observations"]["price"]["currency"], "UNKNOWN")
        self.assertEqual(obs_q1["observations"]["price"]["vat_status"], "UNKNOWN")
        self.assertIsNone(obs_q1["observations"]["list_price_minor"])
        self.assertEqual(obs_q1["artifact_raw_sha256"], qwen_artifact_sha)
        self.assertNotEqual(obs_q1["artifact_raw_sha256"], obs_q1["canonical_record_sha256"])

    def test_claude_hold_regressions_duplicates_currency_mass_power_rights_and_determinism(self) -> None:
        qwen_raw = json.loads(QWEN_FIX.read_text(encoding="utf-8"))
        rec0 = copy.deepcopy(qwen_raw[0])

        # 1a. Duplicate observation_id [rec0, rec0] rejected
        with self.assertRaisesRegex(MotorAtlasNormalizerError, "Duplicate observation_id"):
            normalize_motor_atlas_payload([rec0, copy.deepcopy(rec0)])

        # 1b. Identical canonical content under different IDs flagged cleanly
        rec_clone = copy.deepcopy(rec0)
        rec_clone["record_id"] = "syn-qwen-r5-clone"
        dup_res = normalize_motor_atlas_payload([rec0, rec_clone])
        for item in dup_res["observations"]:
            self.assertEqual(item["duplicate_flags"], ["DUPLICATE_CANONICAL_CONTENT"])
            self.assertEqual(len(item["duplicate_content_peer_ids"]), 1)

        # 2a. AT + CHF currency mismatch never emits list_price_minor
        at_chf = copy.deepcopy(rec0)
        at_chf["price"]["currency"] = "CHF"
        at_chf_obs = normalize_motor_atlas_payload(at_chf)["observations"][0]
        self.assertTrue(at_chf_obs["observations"]["price"]["currency_market_mismatch"])
        self.assertEqual(at_chf_obs["observations"]["price"]["price_flags"], ["MARKET_CURRENCY_MISMATCH"])
        self.assertIsNone(at_chf_obs["observations"]["list_price_minor"])

        # 2b. Unbounded price 1e300 and string numeric coercion rejected
        huge_price = copy.deepcopy(rec0)
        huge_price["price"]["amount"] = 1e300
        with self.assertRaisesRegex(MotorAtlasNormalizerError, "plausible bounds"):
            normalize_motor_atlas_payload(huge_price)

        str_price = copy.deepcopy(rec0)
        str_price["price"]["amount"] = "32690"
        with self.assertRaisesRegex(MotorAtlasNormalizerError, "Non-numeric"):
            normalize_motor_atlas_payload(str_price)

        # 3. Missing curb_mass_basis with MRO present emits "UNKNOWN", never "eu_mass_in_running_order"
        no_basis = copy.deepcopy(rec0)
        del no_basis["masses"]["curb_mass_basis"]
        no_basis_obs = normalize_motor_atlas_payload(no_basis)["observations"][0]
        self.assertEqual(no_basis_obs["observations"]["masses"]["curb_mass_basis"], "UNKNOWN")

        # 4. Generic specs.power_kw is NOT relabelled peak_power_kw
        generic_power = {
            "research_agent": "qwen",
            "record_id": "gen-pw-1",
            "vehicle": {"make": "Skoda", "model": "Elroq", "generation": "G1", "trim": "50", "powertrain": "bev", "model_year": 2026},
            "market": "DE",
            "specs": {"power_kw": 125},
            "price": {"amount": 33900, "price_type": "exact", "currency": "EUR"},
            "rights": {"status": "LICENSED"},
        }
        gp_obs = normalize_motor_atlas_payload(generic_power)["observations"][0]
        self.assertIsNone(gp_obs["observations"]["power"]["peak_power_kw"])
        self.assertEqual(gp_obs["observations"]["power"]["unclassified_power_kw"], 125.0)

        # 5. Caller rights.status="LICENSED" coerced to RESEARCH_ONLY_UNVERIFIED and no raw_payload copied
        self.assertEqual(gp_obs["rights"]["rights_status"], "RESEARCH_ONLY_UNVERIFIED")
        self.assertEqual(gp_obs["rights"]["declared_rights_status_ignored"], "LICENSED")
        self.assertNotIn("raw_payload", gp_obs)

        # 6a. Order determinism: reversed [rec1, rec0] yields byte-identical output
        fwd_json = json.dumps(normalize_motor_atlas_payload(qwen_raw), sort_keys=True)
        rev_json = json.dumps(normalize_motor_atlas_payload(list(reversed(qwen_raw))), sort_keys=True)
        self.assertEqual(fwd_json, rev_json)

        # 6b. NFC vs NFD "Škoda" produces byte-identical output
        skoda_nfc = copy.deepcopy(rec0)
        skoda_nfc["manufacturer"] = unicodedata.normalize("NFC", "Škoda")
        skoda_nfd = copy.deepcopy(rec0)
        skoda_nfd["manufacturer"] = unicodedata.normalize("NFD", "Škoda")
        self.assertEqual(
            json.dumps(normalize_motor_atlas_payload(skoda_nfc), sort_keys=True),
            json.dumps(normalize_motor_atlas_payload(skoda_nfd), sort_keys=True),
        )

    def test_starting_price_and_unknown_basis_never_promote_to_list_price(self) -> None:
        payload = {
            "manufacturer": "ExampleBrand",
            "model_family": "Compact",
            "generation": "G1",
            "trim": "Base",
            "market": "AT",
            "powertrain": {"type": "petrol", "peak_power_kw": 85},
            "masses": {"curb_mass_kg": 1250},
            "price": {"amount": 21990, "price_type": "starting_from", "currency": "EUR"},
            "provenance": {"sources": [{"source_id": "S1", "url": "https://example.invalid/p"}], "field_provenance": {"price": {"source_id": "S1"}}},
            "conflicts": [],
            "unresolved_fields": ["price.vat_status"],
        }
        obs = normalize_motor_atlas_payload(payload)["observations"][0]
        self.assertEqual(obs["observations"]["price_class"], "STARTING_FROM")
        self.assertIsNone(obs["observations"]["list_price_minor"])
        self.assertEqual(obs["observations"]["starting_price_minor"], 2199000)
        self.assertEqual(obs["observations"]["vat_status"], "UNKNOWN")
        self.assertEqual(obs["observations"]["masses"]["curb_mass_basis"], "UNKNOWN")
        self.assertIsNone(obs["artifact_raw_sha256"])

    def test_rejects_duplicate_keys_verified_binding_and_protected_writes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dup = Path(tmp) / "dup.json"
            dup.write_text('[{"task": "MOTOR-ATLAS-MISTRAL", "task": "X"}]', encoding="utf-8")
            with self.assertRaisesRegex(MotorAtlasNormalizerError, "Duplicate JSON object key"):
                read_bounded_json(dup)

            out_file = Path(tmp) / "out.json"
            rc = main(["--input", str(MISTRAL_FIX), str(QWEN_FIX), "--out", str(out_file)])
            self.assertEqual(rc, 0)
            bundle = json.loads(out_file.read_text(encoding="utf-8"))
            self.assertEqual(bundle["record_count"], 3)
            self.assertTrue(all(o["artifact_raw_sha256"] for o in bundle["observations"]))
            with self.assertRaisesRegex(MotorAtlasNormalizerError, "overwrite"):
                main(["--input", str(MISTRAL_FIX), "--out", str(out_file)])

        with self.assertRaisesRegex(MotorAtlasNormalizerError, "VERIFIED_RETRIEVAL_AVAILABLE"):
            normalize_motor_atlas_payload(json.loads(QWEN_FIX.read_text(encoding="utf-8")), verified_binding=True)

        with self.assertRaisesRegex(MotorAtlasNormalizerError, "protected directory"):
            guard_safe_path(ROOT / "catalog" / "variants" / "x.json", is_output=True)
        with self.assertRaisesRegex(MotorAtlasNormalizerError, "protected directory"):
            guard_safe_path(ROOT / "staging" / "x.json", is_output=True)


if __name__ == "__main__":
    unittest.main()
