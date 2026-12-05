"""Deterministic inline-SVG charts from a canonical report (PRESSROOM-E).

Stdlib only. Every value a chart draws or prints is read from the report JSON
(vehicle totals, components, ``series`` and ``comparisons``); nothing is
summed, rounded or derived here. Geometry is exact rational arithmetic
formatted to two decimals, so the same payload always gives byte-identical SVG.

Accessibility: each chart is ``role="img"`` with ``<title>`` and ``<desc>``,
uses the Okabe-Ito colourblind-safe palette plus dash patterns (colour is never
the only cue), a system font stack (no web fonts), and no script. Each chart
also returns a table equivalent (rows of text) that the HTML renderer prints.
Every mark carries ``data-cents`` with the payload value it represents (P20).
"""
from __future__ import annotations

from fractions import Fraction
from html import escape
from typing import Any

# Okabe & Ito (2008) colourblind-safe palette, yellow left out for contrast on white.
PALETTE = ("#0072B2", "#D55E00", "#009E73", "#CC79A7", "#56B4E9", "#E69F00", "#000000")
DASHES = ("", "6 3", "2 3", "8 3 2 3", "1 2", "10 4", "4 4")
FONT = "system-ui, -apple-system, 'Segoe UI', Roboto, Arial, sans-serif"
WIDTH, HEIGHT = 720, 300
LEFT, RIGHT, TOP, BOTTOM = 130, 20, 20, 50

COMPONENT_LABELS = {
    "depreciation": "Depreciation", "interest": "Interest", "fees": "Fees",
    "opportunity_cost": "Opportunity cost", "operating": "Operating costs",
    "down_payment": "Down payment", "rentals": "Rentals", "excess_km": "Excess km",
    "wear": "Wear charge", "purchase_option_less_resale": "Purchase option less resale",
}


def format_cents(cents: int, currency: str) -> str:
    """Format integer cents for display; pure formatting, no rounding."""
    sign = "-" if cents < 0 else ""
    whole, frac = divmod(abs(cents), 100)
    return f"{currency} {sign}{whole:,}.{frac:02d}"


def _n(value: Fraction | int) -> str:
    """Exact coordinate to fixed two decimals (deterministic)."""
    q = Fraction(value)
    scaled = q * 100
    rounded = (scaled.numerator * 2 + scaled.denominator) // (2 * scaled.denominator)
    whole, frac = divmod(abs(rounded), 100)
    return f"{'-' if rounded < 0 else ''}{whole}.{frac:02d}"


def vehicle_label(vehicle: dict[str, Any]) -> str:
    ident = vehicle.get("identity") or {}
    parts = [ident.get("make"), ident.get("model"), ident.get("variant_name")]
    return " ".join(p for p in parts if p) + f" ({vehicle['acquisition'].replace('_', ' ')})"


class Chart:
    """An SVG string plus its table equivalent and alt text."""

    def __init__(self, chart_id: str, title: str, desc: str, svg: str,
                 table_head: list[str], table_rows: list[list[str]]):
        self.id, self.title, self.desc, self.svg = chart_id, title, desc, svg
        self.table_head, self.table_rows = table_head, table_rows


def _frame(chart_id: str, title: str, desc: str, body: list[str], height: int = HEIGHT) -> str:
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {height}" '
            f'width="100%" role="img" aria-labelledby="{chart_id}-t {chart_id}-d" '
            f'font-family="{escape(FONT)}" font-size="12">'
            f'<title id="{chart_id}-t">{escape(title)}</title>'
            f'<desc id="{chart_id}-d">{escape(desc)}</desc>'
            f'<rect x="0" y="0" width="{WIDTH}" height="{height}" fill="#ffffff"/>')
    return head + "".join(body) + "</svg>"


class _Scale:
    def __init__(self, values: list[int], top: int, bottom: int):
        lo, hi = min(values + [0]), max(values + [0])
        self.lo, self.hi = lo, hi if hi != lo else lo + 1
        self.top, self.bottom = top, bottom

    def y(self, v: int) -> Fraction:
        return self.top + Fraction(self.hi - v, self.hi - self.lo) * (self.bottom - self.top)


def _axis_labels(scale: _Scale, values: list[int], currency: str) -> list[str]:
    """Label only the zero line and the extreme payload values; no invented ticks."""
    out = [f'<line x1="{LEFT}" x2="{WIDTH - RIGHT}" y1="{_n(scale.y(0))}" y2="{_n(scale.y(0))}" '
           f'stroke="#333333" stroke-width="1"/>']
    for v in sorted({min(values), max(values)}):
        out.append(f'<text x="{LEFT - 6}" y="{_n(scale.y(v) + 4)}" text-anchor="end" '
                   f'fill="#222222">{escape(format_cents(v, currency))}</text>')
    return out


LEGEND_ROW = 18


def _legend(names: list[str], y: int) -> list[str]:
    """One legend entry per row, so long labels never overlap or leave the viewBox."""
    out, x = [], LEFT
    for i, name in enumerate(names):
        colour, dash = PALETTE[i % len(PALETTE)], DASHES[i % len(DASHES)]
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        row = y + i * LEGEND_ROW
        out.append(f'<line x1="{x}" x2="{x + 24}" y1="{row}" y2="{row}" stroke="{colour}" '
                   f'stroke-width="3"{dash_attr}/>')
        out.append(f'<text x="{x + 30}" y="{row + 4}" fill="#222222">{escape(name)}</text>')
    return out


def _with_legend(names: list[str]) -> tuple[list[str], int]:
    """Legend below the plot; returns the marks and the total SVG height."""
    return _legend(names, HEIGHT - 12), HEIGHT + LEGEND_ROW * (len(names) - 1)


def cash_vs_economic(report: dict[str, Any]) -> Chart:
    """Grouped bars: cash flow vs economic cost per vehicle (vehicle totals)."""
    cur = report["currency"]
    vehicles = report["vehicles"]
    rows = [(v, v["totals"]["cash_flow_cents"], v["totals"]["economic_cost_cents"]) for v in vehicles]
    values = [c for _, a, b in rows for c in (a, b) if c is not None]
    scale = _Scale(values or [0], TOP, HEIGHT - BOTTOM)
    slot = Fraction(WIDTH - LEFT - RIGHT, max(len(rows), 1))
    body = _axis_labels(scale, values or [0], cur)
    for i, (v, cash, econ) in enumerate(rows):
        x0 = LEFT + slot * i
        for j, (kind, value) in enumerate((("Cash flow", cash), ("Economic cost", econ))):
            if value is None:
                continue
            x = x0 + slot * Fraction(1 + 4 * j, 10)
            w = slot * Fraction(35, 100)
            y1, y2 = sorted((scale.y(value), scale.y(0)))
            fill = PALETTE[j]
            pattern = '' if j == 0 else ' stroke="#000000" stroke-dasharray="4 2"'
            body.append(f'<rect x="{_n(x)}" y="{_n(y1)}" width="{_n(w)}" height="{_n(y2 - y1)}" '
                        f'fill="{fill}"{pattern} data-cents="{value}">'
                        f'<title>{escape(kind)}: {escape(format_cents(value, cur))}</title></rect>')
            body.append(f'<text x="{_n(x + w / 2)}" y="{_n(y1 - 4)}" text-anchor="middle" '
                        f'font-size="10" fill="#222222">{escape(format_cents(value, cur))}</text>')
        body.append(f'<text x="{_n(x0 + slot / 2)}" y="{HEIGHT - BOTTOM + 18}" text-anchor="middle" '
                    f'fill="#222222">{escape(v["acquisition"].replace("_", " "))}</text>')
    legend, height = _with_legend(["Cash flow", "Economic cost"])
    body += legend
    title = "Cash flow vs economic cost"
    desc = ("Bars compare, for each option, the net cash paid over the horizon with the "
            "economic cost, which adds the opportunity cost of paying earlier. ") + " ".join(
        f"{vehicle_label(v)}: cash flow {format_cents(a, cur) if a is not None else 'not available'}, "
        f"economic cost {format_cents(b, cur) if b is not None else 'not available'}." for v, a, b in rows)
    table = [[vehicle_label(v), format_cents(a, cur) if a is not None else "not available",
              format_cents(b, cur) if b is not None else "not available"] for v, a, b in rows]
    return Chart("chart-cash-economic", title, desc, _frame("chart-cash-economic", title, desc, body, height),
                 ["Option", "Cash flow", "Economic cost"], table)


def cumulative(report: dict[str, Any]) -> Chart | None:
    """Cumulative cash flow lines per vehicle, with break-even markers from ``comparisons``."""
    cur = report["currency"]
    vehicles = [v for v in report["vehicles"] if v.get("series")]
    if not vehicles:
        return None
    months = [r["month"] for r in vehicles[0]["series"]["monthly"]]
    values = [r["cumulative_cents"] for v in vehicles for r in v["series"]["monthly"]]
    scale = _Scale(values, TOP, HEIGHT - BOTTOM)
    span = max(months[-1], 1)

    def x(month: int) -> Fraction:
        return LEFT + Fraction(month, span) * (WIDTH - LEFT - RIGHT)

    body = _axis_labels(scale, values, cur)
    for m in (months[0], months[-1]):
        body.append(f'<text x="{_n(x(m))}" y="{HEIGHT - BOTTOM + 16}" text-anchor="middle" '
                    f'fill="#222222">Month {m}</text>')
    for i, v in enumerate(vehicles):
        colour, dash = PALETTE[i % len(PALETTE)], DASHES[i % len(DASHES)]
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        pts = " ".join(f"{_n(x(r['month']))},{_n(scale.y(r['cumulative_cents']))}"
                       for r in v["series"]["monthly"])
        final = v["series"]["monthly"][-1]["cumulative_cents"]
        body.append(f'<polyline points="{pts}" fill="none" stroke="{colour}" stroke-width="2.5"'
                    f'{dash_attr} data-vehicle="{escape(v["vehicle_id"])}" data-cents="{final}"/>')
    names = {v["vehicle_id"]: vehicle_label(v) for v in vehicles}
    marks = []
    for entry in (report.get("comparisons") or {}).get("break_even", []):
        if entry["month"] is None:
            marks.append(f"No break-even point between {names[entry['vehicle_id']]} and "
                         f"{names[entry['baseline_vehicle_id']]} is recorded for this horizon.")
            continue
        mx = x(entry["month"])
        body.append(f'<line x1="{_n(mx)}" x2="{_n(mx)}" y1="{TOP}" y2="{HEIGHT - BOTTOM}" '
                    f'stroke="#555555" stroke-dasharray="3 3" data-month="{entry["month"]}"/>')
        body.append(f'<text x="{_n(mx + 4)}" y="{TOP + 12}" fill="#222222">Break-even month '
                    f'{entry["month"]}</text>')
        marks.append(f"{names[entry['vehicle_id']]} and {names[entry['baseline_vehicle_id']]} "
                     f"break even in month {entry['month']}.")
    legend, height = _with_legend([names[v["vehicle_id"]] for v in vehicles])
    body += legend
    title = "Cumulative cash flow and break-even"
    desc = ("Lines show the running total of net cash paid for each option, month by month. "
            + " ".join(f"{names[v['vehicle_id']]} ends at "
                       f"{format_cents(v['series']['monthly'][-1]['cumulative_cents'], cur)}."
                       for v in vehicles) + (" " + " ".join(marks) if marks else ""))
    head = ["Month"] + [names[v["vehicle_id"]] for v in vehicles]
    table = [[str(m)] + [format_cents(v["series"]["monthly"][k]["cumulative_cents"], cur)
                         for v in vehicles] for k, m in enumerate(months)]
    return Chart("chart-cumulative", title, desc, _frame("chart-cumulative", title, desc, body, height),
                 head, table)


def monthly_bars(report: dict[str, Any], vehicle: dict[str, Any], index: int) -> Chart | None:
    """Monthly net cash-flow bars for one vehicle (negative = money coming back)."""
    if not vehicle.get("series"):
        return None
    cur = report["currency"]
    rows = vehicle["series"]["monthly"]
    values = [r["cash_flow_cents"] for r in rows]
    scale = _Scale(values, TOP, HEIGHT - BOTTOM)
    slot = Fraction(WIDTH - LEFT - RIGHT, len(rows))
    colour = PALETTE[index % len(PALETTE)]
    body = _axis_labels(scale, values, cur)
    for k, r in enumerate(rows):
        value = r["cash_flow_cents"]
        y1, y2 = sorted((scale.y(value), scale.y(0)))
        body.append(f'<rect x="{_n(LEFT + slot * k + slot / 10)}" y="{_n(y1)}" '
                    f'width="{_n(slot * 8 / 10)}" height="{_n(y2 - y1)}" fill="{colour}" '
                    f'data-month="{r["month"]}" data-cents="{value}"><title>Month {r["month"]}: '
                    f'{escape(format_cents(value, cur))}</title></rect>')
    for k in (0, len(rows) - 1):
        body.append(f'<text x="{_n(LEFT + slot * k + slot / 2)}" y="{HEIGHT - BOTTOM + 16}" '
                    f'text-anchor="middle" fill="#222222">Month {rows[k]["month"]}</text>')
    name = vehicle_label(vehicle)
    chart_id = f"chart-monthly-{index}"
    title = f"Monthly cash flow: {name}"
    desc = (f"Bars show net cash paid in each month for {name}; bars below the line are money "
            f"returned, such as resale proceeds or a deposit refund. Every month with a flow is "
            f"listed in the table equivalent.")
    table = [[str(r["month"]), format_cents(r["cash_flow_cents"], cur)] for r in rows
             if r["cash_flow_cents"]]
    return Chart(chart_id, title, desc, _frame(chart_id, title, desc, body),
                 ["Month", "Net cash flow (months with no flow omitted)"], table)


def breakdown(report: dict[str, Any], vehicle: dict[str, Any], index: int) -> Chart | None:
    """Horizontal bars of the economic-cost components of one vehicle."""
    comps = vehicle.get("components") or []
    if not comps:
        return None
    cur = report["currency"]
    bar_h, gap = 22, 8
    height = TOP + len(comps) * (bar_h + gap) + 30
    values = [c["amount_cents"] for c in comps]
    lo, hi = min(values + [0]), max(values + [0])
    hi = hi if hi != lo else lo + 1
    left, right = LEFT + 60, WIDTH - RIGHT - 110

    def x(v: int) -> Fraction:
        return left + Fraction(v - lo, hi - lo) * (right - left)

    colour = PALETTE[index % len(PALETTE)]
    body = [f'<line x1="{_n(x(0))}" x2="{_n(x(0))}" y1="{TOP - 4}" y2="{height - 26}" stroke="#333333"/>']
    for k, c in enumerate(comps):
        y = TOP + k * (bar_h + gap)
        x1, x2 = sorted((x(c["amount_cents"]), x(0)))
        label = COMPONENT_LABELS.get(c["name"], c["name"].replace("_", " "))
        body.append(f'<text x="{left - 8}" y="{y + 15}" text-anchor="end" fill="#222222">'
                    f'{escape(label)}</text>')
        body.append(f'<rect x="{_n(x1)}" y="{y}" width="{_n(x2 - x1)}" height="{bar_h}" fill="{colour}" '
                    f'data-cents="{c["amount_cents"]}"/>')
        body.append(f'<text x="{_n(max(x1, x2) + 6)}" y="{y + 15}" fill="#222222">'
                    f'{escape(format_cents(c["amount_cents"], cur))}</text>')
    name = vehicle_label(vehicle)
    chart_id = f"chart-breakdown-{index}"
    title = f"Economic cost breakdown: {name}"
    desc = f"Components of the economic cost of {name}: " + "; ".join(
        f"{COMPONENT_LABELS.get(c['name'], c['name'])} {format_cents(c['amount_cents'], cur)}"
        for c in comps) + "."
    table = [[COMPONENT_LABELS.get(c["name"], c["name"]), format_cents(c["amount_cents"], cur)]
             for c in comps]
    return Chart(chart_id, title, desc, _frame(chart_id, title, desc, body, height),
                 ["Component", "Amount"], table)


def charts_for(report: dict[str, Any]) -> list[Chart]:
    """All charts for a non-BLOCKED report, in a fixed order."""
    if report.get("mode") == "BLOCKED" or not report.get("vehicles"):
        return []
    out = [cash_vs_economic(report)]
    cum = cumulative(report)
    if cum:
        out.append(cum)
    for i, v in enumerate(report["vehicles"]):
        for chart in (monthly_bars(report, v, i), breakdown(report, v, i)):
            if chart:
                out.append(chart)
    return out
