"""R-UI-020a: XPeng display names/years and the historical-price note (display only)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from shadow_gateway import Gateway  # noqa: E402


class XpengDisplayTests(unittest.TestCase):
    def test_legacy_names_map_to_plain_model_and_generation_year(self):
        m = Gateway.XPENG_DISPLAY
        self.assertEqual(m["G6 (facelift)"], ("G6", 2026))
        self.assertEqual(m["G9 (new generation)"], ("G9", 2026))
        self.assertEqual(m["G9 (previous edition)"], ("G9", 2025))
        self.assertEqual(m["G9 first generation (pre-facelift)"], ("G9", 2025))
        self.assertEqual(m["L03 (D03V)"], ("L03", 2026))
        for name, _ in m.values():
            self.assertNotIn("(", name)

    def test_historical_only_price_is_annotated_never_prefilled(self):
        side = {"observations": [{"market": "AT", "currency": "EUR", "price_value": 44990, "price_basis": "historical_list_price",
                                  "price_date": "2023-01-13"}]}
        ref = Gateway.price_refs(side, "AT")
        self.assertIsNone(ref["prefill"])
        self.assertIn("historical list price 44990 EUR from 2023-01", ref["note"])
        self.assertIn("not a current price", ref["note"])

    def test_no_price_note_unchanged(self):
        ref = Gateway.price_refs({"observations": []}, "AT")
        self.assertIn("holds no EUR price observation", ref["note"])


if __name__ == "__main__":
    unittest.main()
