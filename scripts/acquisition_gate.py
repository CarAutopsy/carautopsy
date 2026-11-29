"""Owner-gated readiness check for the controlled acquisition plan.

Pure and offline: it never fetches a URL, writes a source allowlist or authorizes
execution. Exact source-specific owner approval is required for every model.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from urllib.parse import urlsplit


class AcquisitionGateError(ValueError):
    """Raised when a candidate is not ready for controlled execution."""


def source_host(url: Any) -> str | None:
    """Return the exact lowercase hostname of a single HTTPS URL."""
    if not isinstance(url, str) or not url.startswith("https://"):
        return None
    try:
        host = urlsplit(url).hostname
    except ValueError:
        return None
    return host.lower() if host else None


def assert_execution_ready(
    plan: Mapping[str, Any],
    *,
    approvals: Mapping[str, Mapping[str, Any]],
    approved_hosts: Any,
) -> dict[str, Any]:
    """Return a bounded execution summary only when every source is approved.

    ``approvals`` maps source_id -> manifest containing ``approved_host`` and
    ``approved_url``. Both must match the exact evidence in the plan, and the
    host must also appear in the owner-maintained allowlist.
    """
    if plan.get("activation") != "FORBIDDEN" or plan.get("network_calls") != 0:
        raise AcquisitionGateError("plan is not fail-closed")
    if not isinstance(approved_hosts, (list, tuple, set)):
        raise AcquisitionGateError("approved host list is missing")
    allowed = {str(host).lower() for host in approved_hosts}
    items = plan.get("items")
    if not isinstance(items, list) or len(items) != 30:
        raise AcquisitionGateError("expected the 30-model acquisition plan")
    ready: list[dict[str, Any]] = []
    for item in items:
        source_id = item.get("source_id")
        urls = item.get("official_source_references")
        if not isinstance(urls, list) or not urls:
            raise AcquisitionGateError(f"no exact source URL for {item.get('model')}")
        approval = approvals.get(str(source_id))
        if not isinstance(approval, Mapping):
            raise AcquisitionGateError(f"no owner approval for source {source_id}")
        for url in urls:
            host = source_host(url)
            if host is None:
                raise AcquisitionGateError(f"unsafe source URL for {source_id}")
            if host not in allowed or approval.get("approved_host") != host:
                raise AcquisitionGateError(f"host not owner-approved: {host}")
            if approval.get("approved_url") != url:
                raise AcquisitionGateError(f"exact URL not owner-approved: {url}")
            if approval.get("licence_status") != "REVIEWED":
                raise AcquisitionGateError(f"licence not reviewed for {source_id}")
        ready.append({
            "model": item.get("model"), "source_id": source_id, "host": source_host(urls[0]),
            "max_bytes": 250_000, "timeout_seconds": 20, "retries": 1,
            "credentials": False, "activation": "FORBIDDEN_UNTIL_DISPATCH",
        })
    return {
        "schema_version": 1,
        "status": "READY_FOR_CONTROLLED_EXECUTION",
        "network_calls": 0,
        "source_activation": False,
        "models": ready,
    }
