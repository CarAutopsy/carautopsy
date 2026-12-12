"""Ignav flight provider adapter (primary provider).

Ignav is the primary flight offer source.  All library functions accept an
injected transport so tests never make network calls.  Credentials are read
only from the IGNAV_API_KEY environment variable; no secret value is ever
printed, logged, serialized, or stored.

Classification: RESEARCH_ONLY until source-specific activation is approved.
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
    FlightOffer, FlightLeg, BaggageAllowance, MandatoryCharge,
    ProviderResult,
)
from data_connectors.flight_providers.credentials import (  # noqa: E402
    read_ignav_key, redact, safe_error,
)
from data_connectors.flight_providers.currency import to_eur  # noqa: E402

PROVIDER_ID = "ignav"
DEFAULT_BASE_URL = "https://api.ignav.com"
SEARCH_PATH = "/v1/search"
MAX_REQUESTS = 10
DEFAULT_TIMEOUT = (10.0, 30.0)

_TRANSIENT_STATUSES = frozenset({429, 500, 502, 503, 504})

Transport = Callable[[str, str, dict[str, str], tuple[float, float], Optional[dict]], Any]


def _default_transport(method: str, url: str, headers: dict[str, str],
                       timeout: tuple[float, float],
                       json: Optional[dict] = None) -> Any:
    import requests  # imported locally so tests can inject a transport
    return requests.request(method, url, headers=headers, timeout=timeout, json=json)


def _parse_legs(legs_raw: list[dict]) -> list[FlightLeg]:
    legs = []
    for item in legs_raw:
        legs.append(FlightLeg(
            carrier=str(item.get("carrier", "")),
            flight_number=str(item.get("flight_number", item.get("flight_no", ""))),
            origin_airport=str(item.get("origin_airport", item.get("origin", ""))),
            destination_airport=str(item.get("destination_airport", item.get("destination", ""))),
            departure_utc=str(item.get("departure_utc", "")),
            arrival_utc=str(item.get("arrival_utc", "")),
            duration_minutes=int(item.get("duration_minutes", 0)),
            cabin=str(item.get("cabin", "economy")),
            operating_carrier=item.get("operating_carrier"),
        ))
    return legs


def _parse_baggage(bag_raw: dict) -> BaggageAllowance:
    return BaggageAllowance(
        carry_on_included=bool(bag_raw.get("carry_on_included", False)),
        carry_on_max_kg=bag_raw.get("carry_on_max_kg"),
        checked_included=bool(bag_raw.get("checked_included", False)),
        checked_max_kg=bag_raw.get("checked_max_kg"),
        checked_fee_native=bag_raw.get("checked_fee_native"),
        checked_fee_currency=bag_raw.get("checked_fee_currency"),
    )


def _parse_mandatory_charges(charges_raw: list[dict]) -> list[MandatoryCharge]:
    charges = []
    for item in charges_raw:
        charges.append(MandatoryCharge(
            name=str(item.get("name", "")),
            amount_native=float(item.get("amount_native", 0)),
            currency=str(item.get("currency", "")),
            description=item.get("description"),
        ))
    return charges


def _normalize_ignav_offer(raw: dict, source_url: str,
                           rates=None) -> FlightOffer:
    """Convert one Ignav API offer dict into a normalized FlightOffer."""
    price_native = float(raw.get("price_native", raw.get("price", 0)))
    price_currency = str(raw.get("price_currency", raw.get("currency", "EUR")))
    price_eur = to_eur(price_native, price_currency, rates) if price_currency != "EUR" else price_native

    legs = _parse_legs(raw.get("legs", []))
    baggage = _parse_baggage(raw.get("baggage", {}))
    mandatory = _parse_mandatory_charges(raw.get("mandatory_charges", []))

    return FlightOffer(
        offer_id=str(raw.get("offer_id", raw.get("id", ""))),
        provider=PROVIDER_ID,
        source_url=source_url,
        origin_airport=str(raw.get("origin_airport", raw.get("origin", ""))),
        destination_airport=str(raw.get("destination_airport", raw.get("destination", ""))),
        departure_date=str(raw.get("departure_date", ""))[:10],
        return_date=str(raw.get("return_date", ""))[:10] or None,
        price_native=price_native,
        price_currency=price_currency,
        price_eur=price_eur,
        legs=legs,
        baggage=baggage,
        mandatory_charges=mandatory,
        expiry_utc=raw.get("expiry_utc"),
        freshness_checked_utc=raw.get("freshness_checked_utc") or datetime.now(timezone.utc).isoformat(),
        confidence="medium",
        evidence_class="SYNTHETIC_FIXTURE_UNVERIFIED",
        retrieval_date=datetime.now(timezone.utc).date().isoformat(),
        raw_payload_ref=None,
        network_calls=1,
        retry_count=0,
    )


def _classify_exception(exc: BaseException, secret: Optional[str]) -> str:
    """Classify an exception into a safe status code without emitting secrets."""
    name = type(exc).__name__
    if "Timeout" in name:
        return "TIMEOUT"
    if "ConnectionError" in name or "ConnectTimeout" in name:
        return "TRANSPORT_FAILURE"
    if isinstance(exc, ValueError) or "JSON" in name:
        return "MALFORMED_RESPONSE"
    return "TRANSPORT_FAILURE"


def search_ignav(*, origin: str, destination: str, departure_date: str,
                 return_date: Optional[str] = None,
                 secret: Optional[str] = None,
                 environ: Optional[dict[str, str]] = None,
                 transport: Optional[Transport] = None,
                 base_url: str = DEFAULT_BASE_URL,
                 path: str = SEARCH_PATH,
                 max_attempts: int = 4,
                 timeout: tuple[float, float] = DEFAULT_TIMEOUT,
                 rates=None,
                 sleeper: Optional[Callable[[float], None]] = None) -> ProviderResult:
    """Search Ignav for flight offers and return a ProviderResult.

    All network access goes through ``transport`` (injected in tests;
    defaults to ``requests``).  ``secret`` is the IGNAV_API_KEY value;
    when None it is read from the environment.  No secret value is
    emitted in errors or logs.
    """
    key = secret if secret is not None else read_ignav_key(environ)
    result = ProviderResult(
        provider=PROVIDER_ID,
        offers=[],
        network_calls=0,
        retry_count=0,
        status="MISSING_SECRET",
    )
    if key is None:
        result.error_code = "MISSING_SECRET"
        result.error_message = "Ignav API key not configured"
        return result

    headers = {
        "Authorization": f"Bearer {key}",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    endpoint = f"{base_url.rstrip('/')}{path}"
    payload = {
        "origin": origin,
        "destination": destination,
        "departure_date": departure_date,
    }
    if return_date:
        payload["return_date"] = return_date

    transport = transport or _default_transport
    sleep = sleeper or __import__("time").sleep

    attempts = 0
    retry_count = 0

    for attempt in range(1, max_attempts + 1):
        attempts = attempt
        try:
            response = transport("GET", endpoint, headers, timeout, payload)
            result.network_calls += 1
            status = int(getattr(response, "status_code", 0))

            if status == 401 or status == 403:
                result.status = "AUTH_DENIED"
                result.error_code = "AUTH_DENIED"
                result.error_message = "Ignav authentication denied"
                return result
            if status == 404:
                result.status = "ENDPOINT_NOT_FOUND"
                result.error_code = "ENDPOINT_NOT_FOUND"
                result.error_message = "Ignav endpoint not found"
                return result
            if status in _TRANSIENT_STATUSES or status >= 500:
                if attempt == max_attempts:
                    result.status = "RETRYABLE_FAILURE"
                    result.error_code = "RETRYABLE_FAILURE"
                    result.error_message = f"Ignav returned HTTP {status} after {max_attempts} attempts"
                    return result
                retry_count += 1
                sleep(1.0 * (2 ** (attempt - 1)))
                continue

            try:
                data = response.json()
            except (ValueError, json.JSONDecodeError) as exc:
                result.status = "MALFORMED_RESPONSE"
                result.error_code = "MALFORMED_RESPONSE"
                result.error_message = safe_error(exc, key)
                return result

            if not isinstance(data, dict):
                result.status = "MALFORMED_RESPONSE"
                result.error_code = "MALFORMED_RESPONSE"
                result.error_message = "Ignav response is not a JSON object"
                return result

            offers_raw = data.get("offers", data.get("results", []))
            if not isinstance(offers_raw, list):
                offers_raw = []

            offers = [
                _normalize_ignav_offer(o, endpoint, rates=rates)
                for o in offers_raw
            ]

            result.offers = offers
            result.network_calls = attempts
            result.retry_count = retry_count
            result.status = "OK"
            return result

        except Exception as exc:  # noqa: BLE001 - classified, redacted
            code = _classify_exception(exc, key)
            if attempt == max_attempts:
                result.status = code
                result.error_code = code
                result.error_message = safe_error(exc, key)
                return result
            retry_count += 1
            sleep(1.0 * (2 ** (attempt - 1)))
            continue

    result.status = "RETRYABLE_FAILURE"
    result.error_code = "RETRYABLE_FAILURE"
    result.error_message = f"Ignav search exhausted {max_attempts} attempts"
    return result


def main(argv=None) -> int:
    import argparse
    parser = argparse.ArgumentParser(description="Ignav flight provider adapter (probe only)")
    parser.add_argument("--probe", action="store_true", help="report credential presence only, no request")
    args = parser.parse_args(argv)
    if args.probe:
        print(json.dumps({
            "provider": PROVIDER_ID,
            "secret_present": read_ignav_key() is not None,
            "classification": "RESEARCH_ONLY",
        }, indent=2, sort_keys=True))
        return 0
    parser.error("specify --probe")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
