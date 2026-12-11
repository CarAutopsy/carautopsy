import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts"), str(ROOT / "apps" / "api")]

import engine_service as es  # noqa: E402
from engine.report.assemble import content_hash  # noqa: E402


class ReportOfferEvidenceTests(unittest.TestCase):
    def test_indicative_label_is_inside_the_hashed_report(self):
        variant = next(r["variant_id"] for r in es.VARIANTS
                       if es._adapted(r, "AT")["accepted"] and r["identity"]["powertrain"] == "bev")
        out = es._report({"variant_ids": [variant], "country": "AT", "annual_km": 15000, "years": 5,
                          "scenario_registration_date": "2026-12-09"})
        report = out["report"]
        labelled = [item for item in report["limitations"] if "Indicative scenario" in item]
        self.assertEqual(len(labelled), 1)
        self.assertIn("Indicative scenario", out["html"])
        self.assertEqual(out["html"].count("Indicative scenario"), 1)
        stripped = {**report, "content_sha256": "0" * 64, "report_id": "PRESSROOM-" + "0" * 16}
        self.assertEqual(content_hash(stripped), report["content_sha256"])
        stripped["limitations"] = [item for item in report["limitations"] if item not in labelled]
        self.assertNotEqual(content_hash(stripped), report["content_sha256"])


if __name__ == "__main__":
    unittest.main()
