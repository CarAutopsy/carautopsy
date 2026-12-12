"""Duffel flight provider adapter — ISOLATED AND DISABLED.

Duffel is intentionally disabled pending written metasearch permission from
the owner.  This module makes no network calls, accepts no credentials, and
returns a DISABLED ProviderResult for every invocation.  Test calls to
Duffel are prohibited.

To enable Duffel in the future, the owner must:
1. Grant written metasearch permission.
2. Add a DUFFEL_API_KEY environment variable and credential loader.
3. Implement live transport with bounded retries.
4. Remove the DISABLED guard below.

Classification: RESEARCH_ONLY — disabled.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from typing import Any, Callable, Optional

ROOT = __import__("pathlib").Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
for _p in (str(ROOT), str(SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from data_connectors.flight_providers import (  # noqa: E402
    FlightOffer, ProviderResult,
)

PROVIDER_ID = "duffel"
DEFAULT_BASE_URL = "https://api.duffel.com"
SEARCH_PATH = "/air/offer_requests"

# Duffel is disabled: no credentials are read, no transport is used.
DUFFEL_DISABLED = True
DUFFEL_DISABLE_REASON = (
    "Duffel is isolated and disabled pending written metasearch permission "
    "from the owner. No network calls are made and no credentials are read."
)

Transport = Callable[[str, str, dict[str, str], tuple[float, float], Optional[dict]], Any]


def _disabled_result() -> ProviderResult:
    """Return a DISABLED ProviderResult with no network activity."""
    return ProviderResult(
        provider=PROVIDER_ID,
        offers=[],
        network_calls=0,
        retry_count=0,
        status="DISABLED",
        error_code="DUFFEL_DISABLED",
        error_message=DUFFEL_DISABLE_REASON,
    )


def search_duffel(*, origin: str, destination: str, departure_date: str,
                  return_date: Optional[str] = None,
                  secret: Optional[str] = None,
                  environ: Optional[dict[str, str]] = None,
                  transport: Optional[Transport] = None,
                  base_url: str = DEFAULT_BASE_URL,
                  path: str = SEARCH_PATH,
                  max_attempts: int = 1,
                  timeout: tuple[float, float] = (10.0, 30.0),
                  rates=None,
                  sleeper: Optional[Callable[[float], None]] = None) -> ProviderResult:
    """Search Duffel — always returns DISABLED, never makes network calls.

    All arguments are accepted for interface compatibility with other
    provider adapters but are ignored.  The ``transport`` parameter is
    never invoked.
    """
    # Deliberately ignore all inputs: no credential read, no transport call.
    return _disabled_result()


def main(argv=None) -> int:
    import argparse
    parser = argparse.ArgumentParser(description="Duffel flight provider adapter (disabled)")
    parser.add_argument("--probe", action="store_true", help="report disabled status only")
    args = parser.parse_args(argv)
    if args.probe:
        print(json.dumps({
            "provider": PROVIDER_ID,
            "status": "DISABLED",
            "reason": DUFFEL_DISABLE_REASON,
            "classification": "RESEARCH_ONLY",
        }, indent=2, sort_keys=True))
        return 0
    parser.error("specify --probe")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
