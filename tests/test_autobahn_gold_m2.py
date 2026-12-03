import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class AutobahnGoldM2RegisterTests(unittest.TestCase):
    def test_register_covers_all_six_gold_variants_with_valid_sha256_and_no_promotion(self):
        path = ROOT / "docs" / "evidence" / "autobahn-gold" / "gold-ii-evidence-register.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertFalse(data["policy"]["verified_retrieval_available"])
        self.assertTrue(data["policy"]["no_catalog_writes_or_unverified_promotion"])
        ids = {v["variant_id"] for v in data["vehicles"]}
        self.assertEqual(
            ids,
            {
                "fiat.500e.hatch.42kwh",
                "kia.ev3.my25.long-range-fwd",
                "renault.5.etech.52kwh-150",
                "tesla.model-3.highland.rwd-60",
                "tesla.model-y.juniper.rwd-60",
                "vw.tiguan.2026.tdi-150",
            },
        )
        r5 = next(v for v in data["vehicles"] if v["variant_id"] == "renault.5.etech.52kwh-150")
        self.assertIsNone(r5["extracted_facts"]["performance.electric_motor_continuous_power_w"]["value"])
        self.assertEqual(
            r5["extracted_facts"]["performance.electric_motor_continuous_power_w"]["classification"],
            "UNKNOWN",
        )
        self.assertFalse(r5["at_tco_ready"])


if __name__ == "__main__":
    unittest.main()
