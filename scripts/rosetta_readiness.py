"""Non-numeric eligibility checks shared by the ROSETTA research builders."""
import json
from pathlib import Path
from typing import Any

# Holds survive regeneration of inventory from sources without the local B002 notices.
# Remove only after dated, trim-specific evidence resolves the conflicting observation.
_HOLDS = Path(__file__).resolve().parents[1] / "data/inventory/research_europe_ii/tco_holds.json"
PRICE_HOLDS = json.loads(_HOLDS.read_text(encoding="utf-8"))


def readiness_blockers(cfg: dict[str, Any]) -> list[str]:
    reasons = []
    if cfg.get("identity_status") != "RESOLVED_CONFIGURATION":
        reasons.append("UNRESOLVED_IDENTITY")
    if cfg.get("quarantine_notices"):
        reasons.append("QUARANTINED")
    hold = PRICE_HOLDS.get(cfg.get("config_id"))
    if hold:
        reasons.append(hold)
    return reasons
