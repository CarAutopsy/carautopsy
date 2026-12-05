"""PRESSROOM mode classifier (five modes), fail closed.

The mode is derived from input provenance, evidence status and checkout gates
only. No input value, flag or extra key can set it (P09). Any exception gives
BLOCKED (P08). VERIFIED_ANALYSIS is only proposed when every input is
STATUTORY with ACCEPTED evidence, and is then confirmed by
``validate.verified_blockers``; on current main that always refuses (P05).
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from . import validate as V

SYNTHETIC = "SYNTHETIC_SCENARIO"
BENCHMARK = "SOURCE_BENCHMARK"
CONDITIONAL = "CONDITIONAL_SCENARIO"


def _cap(item: dict[str, Any]) -> str:
    cls = item.get("provenance_class")
    if cls == "SYNTHETIC":
        return SYNTHETIC
    if cls in V.CONDITIONAL_CAP_CLASSES or cls == "MARKET_ESTIMATE":
        return CONDITIONAL
    if cls == "SOURCE_PUBLISHED":
        return BENCHMARK
    if cls == "STATUTORY" and item.get("evidence_status") == "ACCEPTED":
        return V.VERIFIED
    if cls == "STATUTORY":
        return CONDITIONAL
    raise ValueError(f"unknown provenance class {cls!r}")


def weakest(modes: list[str]) -> str:
    """Report mode = weakest block mode (P09). An empty or unknown list is BLOCKED."""
    if not modes or any(m not in V.MODE_RANK for m in modes):
        return V.BLOCKED
    return max(modes, key=lambda m: V.MODE_RANK[m])


def _classify(report: dict[str, Any], root: Path) -> tuple[str, list[str]]:
    inputs = report.get("inputs")
    if not isinstance(inputs, list) or not inputs:
        return V.BLOCKED, ["no inputs: nothing can be analysed"]
    blocked = []
    for item in inputs:
        status = item.get("evidence_status")
        if item.get("required") and status in V.BLOCKING_EVIDENCE:
            blocked.append(f"required input {item.get('name')} is {status} (#280 manifest)")
        elif item.get("required") and item.get("value") is None:
            blocked.append(f"required input {item.get('name')} is missing")
    if blocked:
        return V.BLOCKED, blocked
    accepted = [i for i in inputs if i.get("evidence_status") == "ACCEPTED"]
    if accepted and not (Path(root) / V.FIELD_PROVENANCE_MODULE).is_file():
        return V.BLOCKED, ["field_provenance_gate_absent: accepted evidence cannot be checked "
                           "without #280 in this checkout"]
    mode = weakest([_cap(i) for i in inputs])
    reasons = [f"weakest input class sets {mode}"]
    if mode == V.VERIFIED:
        refusals = V.verified_blockers(report, root)
        if refusals:
            mode = CONDITIONAL
            reasons = [f"VERIFIED_ANALYSIS refused: {r}" for r in refusals]
    return mode, reasons


def classify(report: dict[str, Any], root: Path = V.ROOT) -> tuple[str, list[str]]:
    """Return (mode, reasons) for a report draft; never raises."""
    try:
        return _classify(report, root)
    except Exception as exc:  # fail closed (P08)
        return V.BLOCKED, [f"mode classifier error: {type(exc).__name__}"]
