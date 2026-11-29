"""Offline Phase 4 demonstration for issue #114.

Pure evidence generation only: no provider call, no network, no repository write,
no publication and no activation. All checks use the existing inert engineering
primitives and a harmless local subprocess with a scrubbed environment.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

from engineering_ledger import empty_ledger, record_engineering_outcome, revision_allowance_remaining
from engineering_task import (
    TaskContractError,
    classify_failure,
    draft_pull_request_proposal,
    reserve_task,
    task_outcome,
    validate_task_contract,
)
from engineering_verification import _default_runner, scrub_environment

ROOT = Path(__file__).resolve().parents[1]
BASE_SHA = "a" * 40
BUNDLE_SHA = "b" * 64


def _contract(**overrides: Any) -> dict[str, Any]:
    contract: dict[str, Any] = {
        "task_id": "eng-phase4-demo",
        "repository": "CarAutopsy/carautopsy",
        "base_sha": BASE_SHA,
        "allowed_paths": ["tests/fixtures/phase4-demo.json"],
        "goal": "Offline Phase 4 evidence demonstration",
        "acceptance_criteria": ["Zero spend", "Bounded isolation", "Idempotent recovery"],
        "max_patch_bytes": 1000,
        "max_files_touched": 1,
        "timeout_seconds": 30,
        "max_provider_calls": 0,
        "max_spend_units": 0,
        "requires_owner_approval": True,
    }
    contract.update(overrides)
    return contract


def run_demonstration() -> dict[str, Any]:
    """Return a deterministic evidence report for offline Phase 4 controls."""
    normalized = validate_task_contract(_contract())

    # Quota enforcement: nonzero spend is refused before any execution.
    quota_refused = False
    try:
        validate_task_contract(_contract(max_spend_units=1))
    except TaskContractError:
        quota_refused = True

    # Isolation: a harmless local process with a scrubbed environment.
    hostile_env = {
        "PATH": "/usr/bin", "SYSTEMROOT": "C:\\Windows", "TEMP": "/tmp",
        "OPENAI_API_KEY": "must-not-pass", "GITHUB_TOKEN": "must-not-pass",
        "COOKIE": "must-not-pass",
    }
    clean_env = scrub_environment(hostile_env)
    isolation_leak = sorted(
        key for key in clean_env if any(
            marker in key.casefold() for marker in ("key", "token", "secret", "cookie", "auth")
        )
    )
    completed = _default_runner(
        [sys.executable, "-c", "print('offline-ok')"],
        cwd=str(ROOT), env=clean_env, timeout=10,
    )
    stdout = completed.stdout.decode("utf-8", errors="replace").strip() if isinstance(
        completed.stdout, (bytes, bytearray)
    ) else str(completed.stdout).strip()

    # Failure recovery: deterministic reservation, outcome and replay idempotency.
    reservation = reserve_task(normalized, None)
    bundle = {"bundle_sha256": BUNDLE_SHA, "snapshot_digest": BUNDLE_SHA}
    outcome = task_outcome(reservation, bundle, "provider_transport_failure")
    replay = task_outcome(reservation, bundle, "provider_transport_failure")
    ledger = empty_ledger()
    first, first_entry, _ = record_engineering_outcome(
        ledger, normalized, reservation, bundle, "provider_transport_failure"
    )
    second, second_entry, _ = record_engineering_outcome(
        first, normalized, reservation, bundle, "provider_transport_failure"
    )
    proposal = draft_pull_request_proposal(normalized, bundle)

    report: dict[str, Any] = {
        "schema_version": 1,
        "issue": "#114 Phase 4 offline demonstration",
        "status": "OFFLINE_ONLY",
        "activation": "FORBIDDEN",
        "network_calls": 0,
        "provider_calls": 0,
        "spend_units": 0,
        "publication": False,
        "quota": {
            "max_spend_units": normalized["max_spend_units"],
            "nonzero_spend_refused": quota_refused,
            "max_provider_calls": normalized["max_provider_calls"],
        },
        "isolation": {
            "scrubbed_environment_keys": sorted(clean_env),
            "leaked_secret_keys": isolation_leak,
            "subprocess_exit_code": completed.returncode,
            "subprocess_stdout": stdout,
            "stdout_sha256": hashlib.sha256(stdout.encode("utf-8")).hexdigest(),
            "timed_out": completed.timed_out,
            "execution_error": completed.execution_error,
        },
        "recovery": {
            "reservation_id": reservation["reservation_id"],
            "idempotency_key": outcome["idempotency_key"],
            "outcome_replay_identical": outcome == replay,
            "ledger_counters_unchanged_on_replay": first_entry["counters"] == second_entry["counters"],
            "revision_allowance_remaining": revision_allowance_remaining(second_entry),
            "unknown_failure_class": classify_failure("free-text attack"),
        },
        "publication_boundary": {
            "requires_owner_approval": proposal.get("requires_owner_approval"),
            "publication_enabled": proposal.get("publication_enabled"),
            "execution_enabled": proposal.get("execution_enabled"),
        },
    }
    canonical = json.dumps(report, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    report["evidence_sha256"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return report


def main() -> int:
    print(json.dumps(run_demonstration(), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
