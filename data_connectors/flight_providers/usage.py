"""Usage accounting for flight provider API calls.

Tracks per-provider network calls, retry counts and cost estimates so
callers can enforce budgets and report usage.  No secret values are
stored or logged.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional


@dataclass
class ProviderUsage:
    """Usage record for a single provider invocation."""
    provider: str
    network_calls: int = 0
    retry_count: int = 0
    estimated_cost_usd: float = 0.0
    status: str = "OK"
    error_code: Optional[str] = None
    retrieved_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "provider": self.provider,
            "network_calls": self.network_calls,
            "retry_count": self.retry_count,
            "estimated_cost_usd": self.estimated_cost_usd,
            "status": self.status,
            "error_code": self.error_code,
            "retrieved_at": self.retrieved_at,
        }


@dataclass
class UsageAccount:
    """Aggregate usage across all flight provider calls."""
    total_network_calls: int = 0
    total_retry_count: int = 0
    total_estimated_cost_usd: float = 0.0
    providers: dict[str, ProviderUsage] = field(default_factory=dict)

    def record(self, usage: ProviderUsage) -> None:
        """Add a provider usage record."""
        self.total_network_calls += usage.network_calls
        self.total_retry_count += usage.retry_count
        self.total_estimated_cost_usd += usage.estimated_cost_usd
        self.providers[usage.provider] = usage

    def to_dict(self) -> dict:
        return {
            "total_network_calls": self.total_network_calls,
            "total_retry_count": self.total_retry_count,
            "total_estimated_cost_usd": self.total_estimated_cost_usd,
            "providers": {k: v.to_dict() for k, v in self.providers.items()},
        }
