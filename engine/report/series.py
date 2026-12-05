"""Chart series for the canonical report (PRESSROOM-E, assembler side).

The renderer never computes figures (#284: "no report renderer recomputation").
Everything a chart plots is put into the report JSON here, before ``finalize``
hashes and validates it, and the validator re-derives and checks it:

- ``vehicle_series``: a dense month-by-month cash flow from month 0 to the
  horizon, copied from the ``engine.finance`` dated flows, plus the running sum.
- ``comparisons``: the break-even month of each vehicle against the first one.

Pure integer arithmetic, stdlib only, no imports from the rest of the engine.
"""
from __future__ import annotations

from typing import Any


def vehicle_series(finance_result: dict[str, Any]) -> dict[str, Any]:
    """Monthly net cash flow and cumulative cash flow from an engine.finance result."""
    horizon = finance_result["horizon_months"]
    by_month = [0] * (horizon + 1)
    for flow in finance_result["flows"]:
        month = flow["month"]
        if isinstance(month, bool) or not isinstance(month, int) or not 0 <= month <= horizon:
            raise ValueError(f"flow month {month!r} is outside 0..{horizon}")
        by_month[month] += flow["amount_cents"]
    monthly, running = [], 0
    for month, amount in enumerate(by_month):
        running += amount
        monthly.append({"month": month, "cash_flow_cents": amount, "cumulative_cents": running})
    return {"monthly": monthly}


def break_even_month(baseline: list[dict[str, Any]], other: list[dict[str, Any]]) -> int | None:
    """First month at which ``other``'s cumulative cash flow stops being on the same
    side of ``baseline``'s as at month 0 (equal counts as reached). None if it never
    does, if both start level, or if the series do not cover the same months."""
    if [r["month"] for r in baseline] != [r["month"] for r in other] or not baseline:
        return None
    start = baseline[0]["cumulative_cents"] - other[0]["cumulative_cents"]
    if start == 0:
        return None
    for b, o in zip(baseline[1:], other[1:]):
        gap = b["cumulative_cents"] - o["cumulative_cents"]
        if (gap > 0) != (start > 0) or gap == 0:
            return b["month"]
    return None


def comparisons(vehicles: list[dict[str, Any]]) -> dict[str, Any]:
    """Break-even of every vehicle with a series against the first vehicle with one."""
    with_series = [v for v in vehicles if v.get("series")]
    if len(with_series) < 2:
        return {"break_even": []}
    base = with_series[0]
    return {"break_even": [
        {"baseline_vehicle_id": base["vehicle_id"], "vehicle_id": v["vehicle_id"],
         "month": break_even_month(base["series"]["monthly"], v["series"]["monthly"])}
        for v in with_series[1:]]}
