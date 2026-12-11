import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

import ci_tco_check  # noqa: E402


class CiTcoCheckTests(unittest.TestCase):
    def test_positive_and_negative_cases_hold(self):
        self.assertEqual(ci_tco_check.run(), [])

    def test_workflow_uses_the_authoritative_engine_only(self):
        workflow = (ROOT / ".github/workflows/tco-engine.yml").read_text(encoding="utf-8")
        self.assertIn("python scripts/ci_tco_check.py", workflow)
        self.assertIn("workflow_dispatch", workflow)
        for obsolete in ("clean_key", "def tco(", "<<'PY'"):
            self.assertNotIn(obsolete, workflow)


if __name__ == "__main__":
    unittest.main()
