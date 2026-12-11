"""Self-contained HTML renderer for a canonical report (PRESSROOM-F).

#284 contract: canonical JSON first, HTML/PDF from the same payload, no
renderer recomputation. This module:

- refuses any payload that ``validate.validate_report`` rejects (including a
  stale hash), so only a finalized canonical report can be rendered;
- formats payload values only (thousands separators, cents to two decimals,
  basis points as a percentage); it never adds, subtracts or rounds a figure;
- inlines all CSS and SVG (no external URL, font or script) and prints on A4
  with the illustrative label and the report ID/hash on every page;
- renders BLOCKED reports as reasons only, with no figures, charts or tables.

Usage: ``python -m engine.report.render_html REPORT.json OUT.html``
"""
from __future__ import annotations

import sys
from html import escape
from pathlib import Path
from typing import Any

from . import charts as C
from .validate import ILLUSTRATIVE_LABEL, loads_strict, validate_report


class RenderRefused(ValueError):
    """The payload is not a valid canonical report; nothing is rendered."""

    def __init__(self, errors: list[str]):
        super().__init__("; ".join(errors))
        self.errors = errors


CSS = """
@page { size: A4; margin: 12mm 14mm 12mm 14mm; }
* { box-sizing: border-box; }
/* No contextual alternates or tabular figures: some fonts (Inter) swap dashes, digits and
   punctuation for private-use glyphs, which garbles labels and amounts in the PDF text. */
body { font-variant-ligatures: no-contextual; font-family: system-ui, -apple-system, 'Segoe UI', Roboto, Arial, sans-serif; color: #111;
       margin: 0; padding: 0 24px; line-height: 1.4; font-size: 14px; }
/* The page frame is a table: browsers repeat thead/tfoot on every printed page,
   so the labels and the report ID/hash appear on each A4 page without overlap. */
table.frame, table.frame > * > tr > td { border: 0; padding: 0; margin: 0; width: 100%; font-size: inherit; }
.banner { background: #fff4e5; color: #111; border-bottom: 2px solid #b35900; padding: 6px 8px;
          font-weight: 700; margin-bottom: 8px; }
.banner span { margin-right: 18px; }
.footer { border-top: 1px solid #999; padding: 4px 0; margin-top: 8px; font-size: 10px; color: #333; }
h1 { font-size: 22px; margin: 8px 0; } h2 { font-size: 17px; margin: 20px 0 8px; }
h3 { font-size: 14px; margin: 14px 0 6px; }
table { border-collapse: collapse; width: 100%; margin: 6px 0 12px; font-size: 12px; }
th, td { border: 1px solid #bbb; padding: 3px 6px; text-align: left; vertical-align: top; }
td.num, th.num { text-align: right; }
.mode { display: inline-block; padding: 2px 8px; border: 2px solid #111; font-weight: 700; }
figure { margin: 10px 0 16px; break-inside: avoid; page-break-inside: avoid; }
figcaption { font-weight: 600; margin-bottom: 4px; }
section { break-inside: avoid-page; }
.table-alt summary { cursor: pointer; }
@media print {
  body { padding: 0; font-size: 11px; }
  .banner { padding: 3px 6px; }
  .table-alt[open] summary, .table-alt summary { display: none; }
  details.table-alt > *:not(summary) { display: block; }
}
"""


def _money(cents: int | None, currency: str) -> str:
    return "not available" if cents is None else C.format_cents(cents, currency)


def _bp(value: int) -> str:
    whole, frac = divmod(abs(value), 100)
    return f"{'-' if value < 0 else ''}{whole}.{frac:02d} %"


def _input_value(item: dict[str, Any], currency: str) -> str:
    value = item["value"]
    if value is None:
        return item["value_status"]
    if item["kind"] == "money":
        return C.format_cents(value, currency)
    if item["kind"] == "quantity":
        if item["unit"] == "basis_points":
            return _bp(value)
        return f"{value:,} {item['unit'].replace('_', ' ')}"
    if item["kind"] == "flag":
        return "yes" if value else "no"
    return str(value)


def _table(head: list[str], rows: list[list[str]], numeric_from: int = 1) -> str:
    th = "".join(f'<th scope="col"{" class=num" if i >= numeric_from else ""}>{escape(h)}</th>'
                 for i, h in enumerate(head))
    body = "".join("<tr>" + "".join(
        f'<td{" class=num" if i >= numeric_from else ""}>{escape(c)}</td>' for i, c in enumerate(r))
        + "</tr>" for r in rows)
    return f"<table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>"


def _list(items: list[str]) -> str:
    if not items:
        return "<p>None.</p>"
    return "<ul>" + "".join(f"<li>{escape(i)}</li>" for i in items) + "</ul>"


def _banner(report: dict[str, Any]) -> str:
    labels = [ILLUSTRATIVE_LABEL] + [l for l in ("SYNTHETIC", "NOT_FOR_PUBLICATION")
                                     if l in report["labels"]]
    spans = "".join(f"<span>{escape(l)}</span>" for l in labels)
    return f'<div class="banner" role="note" aria-label="Report labels">{spans}</div>'


def _footer(report: dict[str, Any]) -> str:
    return (f'<div class="footer">{escape(ILLUSTRATIVE_LABEL)} &middot; Report '
            f'{escape(report["report_id"])} &middot; SHA-256 {escape(report["content_sha256"])}</div>')


def _summary(report: dict[str, Any]) -> str:
    rows = [
        ["Report ID", report["report_id"]],
        ["Content SHA-256", report["content_sha256"]],
        ["Schema", report["schema_version"]],
        ["Generated at", report["generated_at"]],
        ["Audience", report["audience"]],
        ["Country", report["geography"]["country"]],
        ["Currency", report["currency"]],
        ["Engine", f"{report['engine']['version']} at {report['engine']['commit']}"],
        ["Field provenance gate", report["gates"]["field_provenance_gate"]],
        ["Country pack status", report["gates"]["country_pack_status"]],
    ]
    if report["mode"] != "BLOCKED":
        rows.insert(6, ["Horizon", f"{report['horizon']['months']:,} months, "
                                   f"{report['horizon']['km']:,} km"])
    return _table(["Field", "Value"], rows, numeric_from=99)


def _blocked(report: dict[str, Any]) -> str:
    return (
        "<section><h2>Report blocked</h2><p>This report is BLOCKED. No figures are shown.</p>"
        f"<h3>Reasons</h3>{_list(report['mode_reasons'])}"
        f"<h3>Verdict</h3><p>{escape(report['verdict']['status'])}: {escape(report['verdict']['reason'])}</p>"
        f"<h3>Missing inputs</h3>{_list(report['missing_inputs'])}"
        f"<h3>Limitations</h3>{_list(report['limitations'])}</section>")


def _results(report: dict[str, Any]) -> str:
    cur = report["currency"]
    rows = [[C.vehicle_label(v), _money(v["totals"]["cash_flow_cents"], cur),
             _money(v["totals"]["economic_cost_cents"], cur), _money(v["cost_per_100km_cents"], cur),
             _money(v["residual"]["value_cents"], cur)] for v in report["vehicles"]]
    parts = ["<section><h2>Results</h2>",
             _table(["Option", "Cash flow", "Economic cost", "Cost per 100 km", "Residual value"], rows),
             "</section>"]
    breaks = (report.get("comparisons") or {}).get("break_even") or []
    if breaks:
        names = {v["vehicle_id"]: C.vehicle_label(v) for v in report["vehicles"]}
        parts.append("<section><h3>Break-even</h3>" + _table(
            ["Baseline", "Option", "Break-even month"],
            [[names[b["baseline_vehicle_id"]], names[b["vehicle_id"]],
              "not recorded for this horizon" if b["month"] is None else str(b["month"])] for b in breaks])
            + "</section>")
    for i, chart in enumerate(C.charts_for(report)):
        parts.append(
            f'<section><figure aria-labelledby="{chart.id}-cap">'
            f'<figcaption id="{chart.id}-cap">{escape(chart.title)}</figcaption>{chart.svg}'
            f'<details class="table-alt" open><summary>Table equivalent</summary>'
            f"{_table(chart.table_head, chart.table_rows)}</details></figure></section>")
    inputs = [[i["name"], _input_value(i, cur), i["origin"], i["provenance_class"], i["evidence_status"]]
              for i in report["inputs"]]
    parts.append('<section><h2>Inputs</h2>'
                 + _table(["Input", "Value", "Origin", "Provenance", "Evidence"], inputs, numeric_from=99)
                 + "</section>")
    parts.append(f"<section><h2>Missing inputs</h2>{_list(report['missing_inputs'])}</section>")
    parts.append(f"<section><h2>Limitations</h2>{_list(report['limitations'])}</section>")
    return "".join(parts)


def render_html(report: Any) -> str:
    """Render a validated canonical report; raise ``RenderRefused`` otherwise."""
    errors = validate_report(report)
    if errors:
        raise RenderRefused(errors)
    title = f"{report['report_id']} ({report['mode']})"
    body = report["mode"] == "BLOCKED" and _blocked(report) or _results(report)
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        "<meta name=\"robots\" content=\"noindex, nofollow\">"
        f"<title>{escape(title)}</title><style>{CSS}</style></head><body>"
        '<table class="frame" role="presentation">'
        f"<thead><tr><td>{_banner(report)}</td></tr></thead>"
        f"<tfoot><tr><td>{_footer(report)}</td></tr></tfoot><tbody><tr><td><main>"
        f"<h1>Vehicle cost report</h1>"
        f"<p><span class=\"mode\">{escape(report['mode'])}</span> "
        f"{escape(ILLUSTRATIVE_LABEL)}</p>"
        f"<section><h2>Mode</h2>{_list(report['mode_reasons'])}</section>"
        f"<section><h2>Report</h2>{_summary(report)}</section>"
        f"{body}</main></td></tr></tbody></table></body></html>\n")


def render_file(src: Path, dest: Path) -> None:
    report = loads_strict(Path(src).read_text(encoding="utf-8"))
    Path(dest).write_text(render_html(report), encoding="utf-8", newline="\n")


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2:
        print("usage: python -m engine.report.render_html REPORT.json OUT.html", file=sys.stderr)
        return 2
    try:
        render_file(Path(args[0]), Path(args[1]))
    except RenderRefused as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
