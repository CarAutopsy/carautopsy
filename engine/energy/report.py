"""Report renderer: formats a canonical payload. It performs NO arithmetic.

It deliberately imports nothing from ``model`` (enforced by a test) and only
checks the payload's integrity hash through a locally duplicated hash routine
over the already-final JSON text.
"""
from __future__ import annotations

import hashlib
import json
from html import escape


def _hash(payload) -> str:
    body = {k: v for k, v in payload.items() if k != "integrity"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def _check(payload) -> None:
    if payload.get("integrity", {}).get("sha256") != _hash(payload):
        raise ValueError("REPORT_INTEGRITY: payload was modified after calculation")


def render_text(payload) -> str:
    _check(payload)
    cur = payload["currency"]
    lines = [f"Report {payload['report_id']} [{payload['report_status']}]",
             f"Geography: {payload['geography']['country']}/{payload['geography']['region'] or '-'}  Year: {payload['year']}  Currency: {cur}",
             "", "Month | kWh (mains) | Grid kWh | Solar kWh | Total"]
    for r in payload["monthly_energy_expenditure"]:
        lines.append(f"{r['month']:02d} | {r['mains_kwh']} | {r['grid_kwh']} | {r['solar_kwh']} | {r['total']} {cur}")
    lines.append(f"Annual total: {payload['annual_energy_expenditure']['total']} {cur}")
    be = payload["break_even_electricity_price"]
    if be:
        lines.append(f"Break-even electricity price: {be['price_per_kwh'] or 'n/a'} {cur}/kWh [{be['status']}]")
    lines.append("Sources: " + ("; ".join(payload["attribution"]) or "none"))
    return "\n".join(lines)


def render_html(payload) -> str:
    _check(payload)
    cur = escape(payload["currency"])
    rows = "".join(
        f"<tr><th scope='row'>{r['month']:02d}</th><td>{escape(r['mains_kwh'])}</td><td>{escape(r['grid_kwh'])}</td>"
        f"<td>{escape(r['solar_kwh'])}</td><td>{escape(r['total'])} {cur}</td></tr>"
        for r in payload["monthly_energy_expenditure"])
    attr = "".join(f"<li>{escape(a)}</li>" for a in payload["attribution"])
    return (f"<article data-status='{escape(payload['report_status'])}'><h1>{escape(payload['report_id'])}</h1>"
            f"<table><caption>Monthly energy expenditure</caption><thead><tr><th>Month</th><th>Mains kWh</th>"
            f"<th>Grid kWh</th><th>Solar kWh</th><th>Total</th></tr></thead><tbody>{rows}</tbody></table>"
            f"<p>Annual total: {escape(payload['annual_energy_expenditure']['total'])} {cur}</p>"
            f"<h2>Attribution</h2><ul>{attr}</ul></article>")
