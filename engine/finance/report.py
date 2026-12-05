"""Map a finance result onto a PRESSROOM-A report vehicle (schema report-result/1).

Fills ``totals.cash_flow_cents`` and ``totals.economic_cost_cents`` from the
finance engine. ``engine_total_cents`` is the economic cost (the figure the
cost per 100 km is derived from) and ``rounding_source`` is
``decimal_half_even``. Dated flows, the loan schedule and the effective rate
are not in schema /1; a renderer must take them from the finance result, never
recompute them (#284). The mode is decided by ``engine.report.modes``, not here.
"""
from __future__ import annotations

from typing import Any

from engine.report.validate import per_100km_cents


def vehicle_from_finance(result: dict[str, Any], *, vehicle_id: str, identity: dict[str, Any],
                         mode: str, horizon_km: int) -> dict[str, Any]:
    economic = result["totals"]["economic_cost_cents"]
    return {
        "vehicle_id": vehicle_id,
        "identity": dict(identity),
        "mode": mode,
        "acquisition": result["acquisition"],
        "rounding_source": "decimal_half_even",
        "components": [{"name": k, "amount_cents": v} for k, v in result["components"].items()],
        "engine_total_cents": economic,
        "totals": dict(result["totals"]),
        "cost_per_100km_cents": per_100km_cents(economic, horizon_km) if horizon_km > 0 else None,
        "residual": dict(result["residual"]),
        "benchmark": None,
    }
