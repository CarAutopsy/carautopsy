"""The offline comparison report: the script runs, the three sections are there, the sums add up.

The script runs once as a subprocess, exactly as an operator runs it, into a temporary directory and
with a temporary shadow workspace. Nothing is written to data/ and no engine is needed.
"""
from __future__ import annotations

import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "rosetta_compare.py"
SECTIONS = ("## 1. Counts", "## 2. Cars in only one list", "## 3. Cars in both lists that differ")
MODES = (("shadow", "shadow (default)"), ("rosetta", "rosetta"))
TMP = REPORT = None
RUN = None


def setUpModule():
    global TMP, REPORT, RUN
    TMP = Path(tempfile.mkdtemp(prefix="rosetta-compare-test-"))
    REPORT = TMP / "rosetta_compare.md"
    RUN = subprocess.run([sys.executable, str(SCRIPT), "--out", str(REPORT), "--work", str(TMP / "shadow-compare")],
                         capture_output=True, text=True, timeout=900)


def tearDownModule():
    import shutil
    shutil.rmtree(TMP, ignore_errors=True)


def table(mode_label):
    """The rows of one per-make table: (make, items, blocked, with AT price, with model year)."""
    text = REPORT.read_text(encoding="utf-8")
    start = text.index(f"### Per make — {mode_label}\n")
    end = text.index("\n\n", text.index("| **Total** |", start))
    rows = []
    for line in text[start:end].splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) != 5 or cells[0] in ("Make", "**Total**") or set(cells[0]) <= {"-"}:
            continue
        rows.append((cells[0], *(int(cell) for cell in cells[1:])))
    total = re.search(r"\| \*\*Total\*\* \| (\d+) \| (\d+) \| (\d+) \| (\d+) \|",
                      text[text.index(f"### Per make — {mode_label}\n"):end + 2])
    return rows, tuple(int(v) for v in total.groups())


class Script(unittest.TestCase):
    def test_the_script_runs_and_writes_the_report(self):
        self.assertEqual(RUN.returncode, 0, RUN.stderr)
        self.assertTrue(REPORT.is_file())
        self.assertGreater(REPORT.stat().st_size, 0)
        self.assertIn("items", RUN.stdout)

    def test_the_report_has_the_three_sections(self):
        text = REPORT.read_text(encoding="utf-8")
        for heading in SECTIONS:
            self.assertIn(heading, text)
        self.assertIn("### Only in shadow (", text)
        self.assertIn("### Only in rosetta (", text)
        for mode, label in MODES:
            self.assertIn(f"### Per make — {label}", text)

    def test_per_make_counts_add_up_to_the_totals(self):
        for _mode, label in MODES:
            rows, total = table(label)
            self.assertGreater(len(rows), 0, label)
            for column, name in enumerate(("items", "blocked", "AT price", "model year"), start=1):
                self.assertEqual(sum(row[column] for row in rows), total[column - 1],
                                 f"{label}: the per-make {name} counts do not add up")

    def test_per_make_items_match_the_counts_table(self):
        text = REPORT.read_text(encoding="utf-8")
        listed = [int(v) for v in re.search(r"\| items \| (\d+) \| (\d+) \|", text).groups()]
        for (_mode, label), want in zip(MODES, listed):
            rows, total = table(label)
            self.assertEqual(total[0], want, label)
            self.assertEqual(sum(row[1] for row in rows), want, label)

    def test_blocked_and_price_counts_are_plausible(self):
        text = REPORT.read_text(encoding="utf-8")
        table_rows = [re.search(rf"\| {figure} \| (\d+) \| (\d+) \|", text).groups()
                      for figure in ("items", r"blocked \(listed with a blocker\)", "with an AT price", "with a model year")]
        items, blocked, priced, yearly = ([int(v) for v in pair] for pair in table_rows)
        for values in (items, blocked, priced, yearly):
            self.assertTrue(0 <= values[0] <= items[0])
            self.assertTrue(0 <= values[1] <= items[1])
        self.assertGreater(items[1], 0)


if __name__ == "__main__":
    unittest.main()
