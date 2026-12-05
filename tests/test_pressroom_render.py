"""PRESSROOM-E/F/H: SVG charts, HTML renderer, optional PDF, Sample A.

P20 chart values equal the JSON series, with alt text and table equivalents.
P23 every number in the HTML appears in the JSON; no external URL or script.
P24 same inputs, same code: byte-identical JSON and HTML (and SVG).
P25 if a local headless browser exists, the PDF carries the label on every
    page, the report ID, the hash and the headline figures (skipped otherwise).
P26 Sample A is SYNTHETIC / NOT_FOR_PUBLICATION and regenerates byte-identically.
Plus: unvalidated payloads are refused; BLOCKED reports render reasons only.
All data is synthetic and offline.
"""
from __future__ import annotations

import copy
import json
import re
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import pressroom_sample_a as SA  # noqa: E402
import render_pdf  # noqa: E402
from engine.report import charts as C  # noqa: E402
from engine.report import validate as V  # noqa: E402
from engine.report.assemble import finalize  # noqa: E402
from engine.report.render_html import RenderRefused, render_html  # noqa: E402

SAMPLE_DIR = ROOT / "samples" / "pressroom"
SAMPLE_JSON = SAMPLE_DIR / f"{SA.BASE_NAME}.json"
SAMPLE_HTML = SAMPLE_DIR / f"{SA.BASE_NAME}.html"
# Digits that belong to the template, not to a figure: "Cost per 100 km", "SHA-256".
TEMPLATE_NUMBERS = {"100", "256"}
NUMBER = re.compile(r"-?\d[\d,]*(?:\.\d+)?")


class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts, self._skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("style", "script"):
            self._skip += 1

    def handle_endtag(self, tag):
        if tag in ("style", "script"):
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


def visible_text(html: str) -> str:
    parser = _Text()
    parser.feed(html)
    return "\n".join(parser.parts)


def payload_scalars(value, ints, strings):
    if isinstance(value, dict):
        for v in value.values():
            payload_scalars(v, ints, strings)
    elif isinstance(value, list):
        for v in value:
            payload_scalars(v, ints, strings)
    elif isinstance(value, bool) or value is None:
        return
    elif isinstance(value, int):
        ints.add(value)
    elif isinstance(value, str):
        strings.add(value)


def stray_numbers(html: str, report: dict) -> list[str]:
    """Numbers in the visible HTML text that do not come from the payload."""
    ints, strings = set(), set()
    payload_scalars(report, ints, strings)
    text = visible_text(html)
    for s in sorted(strings, key=len, reverse=True):
        if re.search(r"\d", s):
            text = text.replace(s, " ")
    stray = []
    for token in NUMBER.findall(text):
        plain = token.replace(",", "")
        if plain.lstrip("-") in TEMPLATE_NUMBERS:
            continue
        if "." in plain:
            whole, frac = plain.split(".")
            if len(frac) != 2:
                stray.append(token)
                continue
            sign = -1 if whole.startswith("-") else 1
            value = sign * (abs(int(whole)) * 100 + int(frac))
        else:
            value = int(plain)
        if value not in ints:
            stray.append(token)
    return stray


def blocked_report() -> dict:
    report = json.loads(SAMPLE_JSON.read_text(encoding="utf-8"))
    for key in ("report_id", "content_sha256", "input_sha256", "ignition_mode", "schema_version",
                "comparisons"):
        report.pop(key, None)
    for item in report["inputs"]:
        item["value"] = None
        item["value_status"] = "withheld"
    report["inputs"][0]["value_status"] = "missing"
    report["missing_inputs"] = [report["inputs"][0]["name"]]
    report.update(mode="BLOCKED", vehicles=[],
                  mode_reasons=["required input annual_km is missing"],
                  verdict={"status": "BLOCKED", "reason": "a required input is missing",
                           "expected_cents": None, "actual_cents": None},
                  limitations=["Synthetic sample: all inputs are invented."])
    return finalize(report)


class SampleTests(unittest.TestCase):
    def test_p26_sample_regenerates_byte_identical_and_is_labelled(self):
        with tempfile.TemporaryDirectory() as tmp:
            json_path, html_path = SA.write(Path(tmp))
            # Committed copies may be checked out with CRLF (core.autocrlf); compare LF bytes.
            lf = lambda p: p.read_bytes().replace(bytes([13, 10]), bytes([10]))  # noqa: E731
            self.assertEqual(json_path.read_bytes(), lf(SAMPLE_JSON))
            self.assertEqual(html_path.read_bytes(), lf(SAMPLE_HTML))
        report = json.loads(SAMPLE_JSON.read_text(encoding="utf-8"))
        self.assertEqual(V.validate_report(report), [])
        self.assertEqual(report["mode"], "SYNTHETIC_SCENARIO")
        self.assertTrue({V.ILLUSTRATIVE_LABEL, "SYNTHETIC", "NOT_FOR_PUBLICATION"} <= set(report["labels"]))
        self.assertTrue(all(i["provenance_class"] == "SYNTHETIC" and i["origin"] == "synthetic"
                            for i in report["inputs"]))
        for v in report["vehicles"]:
            self.assertEqual(v["identity"]["make"], "Synthetic")
            self.assertIsNone(v["identity"]["variant_id"])  # no catalogue record
        self.assertNotRegex(SAMPLE_JSON.read_text(encoding="utf-8"), r"@|https?://")

    def test_sample_generator_reads_no_catalogue_or_pack_prices(self):
        import ast
        tree = ast.parse((ROOT / "scripts" / "pressroom_sample_a.py").read_text(encoding="utf-8"))
        modules = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        modules |= {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        self.assertEqual(modules - {"__future__", "json", "sys", "pathlib", "engine.finance",
                                    "engine.report", "engine.report.assemble",
                                    "engine.report.render_html", "engine.report.series"}, set())
        calls = {n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", None)
                 for n in ast.walk(tree) if isinstance(n, ast.Call)}
        self.assertFalse(calls & {"open", "read_text", "read_bytes", "loads", "load"})

    def test_p24_sample_build_deterministic(self):
        self.assertEqual(SA.json_text(SA.build()), SA.json_text(SA.build()))


class ChartTests(unittest.TestCase):
    def setUp(self):
        self.report = json.loads(SAMPLE_JSON.read_text(encoding="utf-8"))

    def test_p24_svg_byte_identical(self):
        a = [c.svg for c in C.charts_for(self.report)]
        b = [c.svg for c in C.charts_for(copy.deepcopy(self.report))]
        self.assertEqual(a, b)
        self.assertEqual(len(a), 2 + 2 * len(self.report["vehicles"]))

    def test_p20_marks_equal_series_and_totals(self):
        charts = {c.id: c for c in C.charts_for(self.report)}
        cents = lambda svg: [int(x) for x in re.findall(r'data-cents="(-?\d+)"', svg)]  # noqa: E731
        totals = [c for v in self.report["vehicles"]
                  for c in (v["totals"]["cash_flow_cents"], v["totals"]["economic_cost_cents"])]
        self.assertEqual(cents(charts["chart-cash-economic"].svg), totals)
        for i, v in enumerate(self.report["vehicles"]):
            self.assertEqual(cents(charts[f"chart-monthly-{i}"].svg),
                             [r["cash_flow_cents"] for r in v["series"]["monthly"]])
            self.assertEqual(cents(charts[f"chart-breakdown-{i}"].svg),
                             [c["amount_cents"] for c in v["components"]])
        self.assertEqual(cents(charts["chart-cumulative"].svg),
                         [v["series"]["monthly"][-1]["cumulative_cents"] for v in self.report["vehicles"]])
        months = [int(m) for m in re.findall(r'<line[^>]*data-month="(\d+)"', charts["chart-cumulative"].svg)]
        self.assertEqual(months, [b["month"] for b in self.report["comparisons"]["break_even"]
                                  if b["month"] is not None])

    def test_p20_accessible_and_self_contained(self):
        for chart in C.charts_for(self.report):
            svg = chart.svg
            self.assertIn('role="img"', svg)
            self.assertRegex(svg, r"<title id=\"[^\"]+\">[^<]+</title><desc id=\"[^\"]+\">[^<]+</desc>")
            self.assertTrue(chart.table_rows, chart.id)  # table equivalent
            self.assertNotRegex(svg, r"<script|href=|url\(|@import|@font-face")
            for colour in re.findall(r'(?:fill|stroke)="(#[0-9A-Fa-f]{6})"', svg):
                self.assertIn(colour.upper(), {c.upper() for c in C.PALETTE} | {
                    "#FFFFFF", "#000000", "#222222", "#333333", "#555555"})

    def test_format_cents_is_formatting_only(self):
        self.assertEqual(C.format_cents(123456789, "EUR"), "EUR 1,234,567.89")
        self.assertEqual(C.format_cents(-5, "EUR"), "EUR -0.05")
        self.assertEqual(C.format_cents(0, "EUR"), "EUR 0.00")


class RenderTests(unittest.TestCase):
    def setUp(self):
        self.report = json.loads(SAMPLE_JSON.read_text(encoding="utf-8"))
        self.html = render_html(self.report)

    def test_refuses_unvalidated_payloads(self):
        tampered = copy.deepcopy(self.report)
        tampered["vehicles"][0]["totals"]["cash_flow_cents"] += 1  # hash no longer matches
        for bad in (tampered, {}, [], None, "{}", {**self.report, "extra": 1}):
            with self.assertRaises(RenderRefused):
                render_html(bad)
        draft = {k: v for k, v in self.report.items() if k not in ("report_id", "content_sha256")}
        with self.assertRaises(RenderRefused):
            render_html(draft)

    def test_validator_checks_series_and_comparisons(self):
        bad_series = copy.deepcopy(self.report)
        bad_series["vehicles"][0]["series"]["monthly"][1]["cash_flow_cents"] += 1
        bad_series = _rehash(bad_series)
        self.assertTrue(any("series" in e for e in V.validate_report(bad_series)))
        bad_cmp = copy.deepcopy(self.report)
        bad_cmp["comparisons"]["break_even"][0]["month"] = 1
        self.assertIn("comparisons do not match the vehicle series", V.validate_report(_rehash(bad_cmp)))
        short = copy.deepcopy(self.report)
        short["vehicles"][0]["series"]["monthly"].pop()
        self.assertTrue(any("every month" in e for e in V.validate_report(_rehash(short))))

    def test_label_on_every_page_and_footer(self):
        # thead/tfoot of the page frame repeat on every printed page.
        thead = re.search(r"<thead><tr><td>(.*?)</td></tr></thead>", self.html).group(1)
        for label in (V.ILLUSTRATIVE_LABEL, "SYNTHETIC", "NOT_FOR_PUBLICATION"):
            self.assertIn(label, thead)
        tfoot = re.search(r"<tfoot><tr><td>(.*?)</td></tr></tfoot>", self.html).group(1)
        self.assertIn(self.report["report_id"], tfoot)
        self.assertIn(self.report["content_sha256"], tfoot)
        self.assertEqual(self.html.count('<table class="frame"'), 1)
        self.assertIn("@page { size: A4", self.html)

    def test_p23_every_number_comes_from_the_payload(self):
        self.assertEqual(stray_numbers(self.html, self.report), [])
        for v in self.report["vehicles"]:
            for cents in (v["totals"]["cash_flow_cents"], v["totals"]["economic_cost_cents"],
                          v["cost_per_100km_cents"]):
                self.assertIn(C.format_cents(cents, "EUR"), self.html)

    def test_p23_detects_an_invented_number(self):
        forged = self.html.replace("<h1>Vehicle cost report</h1>", "<h1>EUR 12,345.67</h1>")
        self.assertEqual(stray_numbers(forged, self.report), ["12,345.67"])

    def test_p23_no_external_resources_and_escaped(self):
        self.assertNotRegex(self.html, r"<script|<link|<img|<iframe|https?://(?!www\.w3\.org/2000/svg)"
                                       r"|@import|url\(")
        hostile = copy.deepcopy(self.report)
        hostile["limitations"].append("<script>alert(1)</script>")
        html = render_html(_rehash(hostile))
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)

    def test_p24_html_deterministic(self):
        self.assertEqual(self.html, render_html(copy.deepcopy(self.report)))

    def test_blocked_renders_reasons_only(self):
        report = blocked_report()
        html = render_html(report)
        text = visible_text(html)
        self.assertIn("Report blocked", text)
        self.assertIn("required input annual_km is missing", text)
        self.assertIn(V.ILLUSTRATIVE_LABEL, text)
        self.assertNotIn("<svg", html)
        self.assertNotIn("EUR ", text.replace("Currency\nEUR", ""))
        for s in (report["report_id"], report["content_sha256"], report["generated_at"],
                  report["engine"]["commit"], report["schema_version"]):
            text = text.replace(s, " ")
        self.assertEqual(set(re.findall(r"\d+", text)) - TEMPLATE_NUMBERS, set())
        self.assertNotIn("Horizon", text)

    def test_blocked_with_comparisons_is_rejected(self):
        report = blocked_report()
        report["comparisons"] = {"break_even": []}
        self.assertIn("BLOCKED reports must not carry comparisons", V.validate_report(_rehash(report)))


def _rehash(report: dict) -> dict:
    out = copy.deepcopy(report)
    out["content_sha256"] = V.content_hash(out)
    out["report_id"] = V.report_id_for(out["content_sha256"])
    return out


class PdfTests(unittest.TestCase):
    """P25. Optional: needs a local Chromium-family browser and pdfplumber."""

    def test_p25_pdf_labels_and_figures(self):
        browser = render_pdf.find_browser()
        if browser is None:
            self.skipTest("no headless Edge/Chromium on this machine (OD-2)")
        try:
            import pdfplumber
        except ImportError:
            self.skipTest("pdfplumber not installed")
        report = json.loads(SAMPLE_JSON.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / "a.pdf"
            render_pdf.render_pdf(SAMPLE_HTML, pdf, browser)
            with pdfplumber.open(pdf) as doc:
                pages = [page.extract_text() or "" for page in doc.pages]
        self.assertGreater(len(pages), 1)
        for page in pages:
            self.assertIn(V.ILLUSTRATIVE_LABEL, page)
            self.assertIn("SYNTHETIC", page)
            self.assertIn(report["report_id"], page)
        text = "\n".join(pages)
        self.assertIn(report["content_sha256"], text.replace("\n", ""))
        for v in report["vehicles"]:
            for cents in (v["totals"]["cash_flow_cents"], v["totals"]["economic_cost_cents"],
                          v["cost_per_100km_cents"]):
                self.assertIn(C.format_cents(cents, "EUR"), text)

    def test_missing_browser_exits_clearly(self):
        from unittest import mock
        with mock.patch.object(render_pdf, "find_browser", return_value=None):
            self.assertEqual(render_pdf.main(["x.html", "y.pdf"]), render_pdf.NO_BROWSER)


if __name__ == "__main__":
    unittest.main()
