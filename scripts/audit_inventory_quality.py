"""Automated inventory & SQLite quality audit for CarAutopsy consolidated vehicle database.

Audits ``data/inventory/consolidated_vehicle_inventory.json`` and
``data/inventory/carautopsy.db`` against a set of critical quality invariants
(Wave 3). Emits ``data/inventory/inventory_quality_audit.json`` (machine-readable)
and ``data/inventory/inventory_quality_audit.md`` (human-readable).

Exit code is 0 when every critical invariant passes and non-zero (1) when any
critical invariant fails. The tool is dual-mode: it detects the active scope from
the inventory payload (``nexus_scope``) and works cleanly against both
``OWNER_INTERNAL_ALL_SCOPES`` and ``PUBLIC_ONLY`` inventories.

Checks performed
----------------
1. Zero null-to-zero coercions: every populated spec field in the audited set and
   every ``market_observations[].price_value`` must be a finite, strictly positive
   number. Any 0 / negative / non-finite value is a violation.
2. Multi-currency consistency: currency distribution is reported; CN domestic
   market observations must carry ``CNY`` and EXEED / Chery CN MSRP values
   (~69,900-200,000) must never be mislabeled ``EUR``.
3. Duplicate identity & slug checks: zero duplicate ``config_id``; coexisting
   ``(make_slug, model_slug, variant, generation, powertrain)`` tuples are
   reported clearly with their distinguishing attributes.
4. Generation & powertrain boundaries: Tesla Model 3 Highland vs Pre-Highland,
   XPeng P7 (Original) vs P7+, XPeng L03 EREV vs BEV, and EXEED non-European
   research isolation.
5. SQLite-to-JSON parity & integrity: ``PRAGMA integrity_check`` and
   ``PRAGMA foreign_key_check``, and strict table-count parity between SQLite and
   the JSON inventory (mode-aware for ``identifier_observations``).
"""
from __future__ import annotations

import argparse
import datetime
import json
import math
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
INV_JSON_PATH = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
DB_PATH = ROOT / "data/inventory/carautopsy.db"
OUT_JSON_PATH = ROOT / "data/inventory/inventory_quality_audit.json"
OUT_MD_PATH = ROOT / "data/inventory/inventory_quality_audit.md"

# Spec fields covered by the null-to-zero coercion invariant (exact Wave 3 list).
SPEC_KEYS = (
    "battery_usable_kwh",
    "battery_gross_kwh",
    "electric_peak_power_kw",
    "electric_continuous_power_kw",
    "combustion_power_kw",
    "at_own_weight_kg",
    "gross_vehicle_weight_kg",
    "wltp_range_km",
    "wltp_consumption_kwh_100km",
    "measured_consumption_kwh_100km",
)

# SQLite tables that must match their JSON-side counts strictly.
PARITY_TABLES = (
    "manufacturers",
    "models",
    "configurations",
    "market_observations",
    "conflicts",
    "quarantine_notices",
    "family_gaps",
    "identifier_observations",
    "configuration_identifier_links",
)

# European (non-domestic-CN) markets used for the EXEED isolation boundary.
EUROPEAN_MARKETS = frozenset({
    "DE", "AT", "CH", "FR", "NL", "BE", "LU", "IT", "ES", "PT", "IE", "GB",
    "UK", "NO", "SE", "DK", "FI", "IS", "PL", "CZ", "SK", "HU", "RO", "BG",
    "HR", "SI", "EU",
})

# CN MSRP magnitude window for the EXEED / Chery "mislabeled EUR" check.
CN_MSRP_MIN = 69_000.0
CN_MSRP_MAX = 210_000.0


def _num(value: Any) -> float | None:
    """Return value as a finite float, or None if it is not numeric/finite."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        f = float(value)
        return f if math.isfinite(f) else None
    if isinstance(value, str):
        try:
            f = float(value)
        except ValueError:
            return None
        return f if math.isfinite(f) else None
    return None


def _finding(
    check: str,
    title: str,
    severity: str,
    status: str,
    summary: str,
    details: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "check": check,
        "title": title,
        "severity": severity,
        "status": status,
        "summary": summary,
        "details": details or [],
    }


def load_inventory(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def detect_scope(inv: dict[str, Any]) -> str:
    return str(inv.get("nexus_scope") or inv.get("scope") or "")


def is_public_only(inv: dict[str, Any]) -> bool:
    return detect_scope(inv) == "PUBLIC_ONLY"


def _configurations(inv: dict[str, Any]) -> list[dict[str, Any]]:
    return inv.get("configurations", [])


# --------------------------------------------------------------------------- #
# Check 1: zero null-to-zero coercions
# --------------------------------------------------------------------------- #
def check_null_to_zero_coercions(inv: dict[str, Any]) -> dict[str, Any]:
    violations: list[str] = []
    for cfg in _configurations(inv):
        specs = cfg.get("specs") or {}
        for key in SPEC_KEYS:
            val = specs.get(key)
            if val is None:
                continue
            f = _num(val)
            if f is None or not (f > 0):
                violations.append(
                    f"{cfg.get('config_id')} specs.{key} = {val!r} (expected > 0 or null)"
                )
        for mo in cfg.get("market_observations", []):
            pv = mo.get("price_value")
            if pv is None:
                continue
            f = _num(pv)
            if f is None or not (f > 0):
                violations.append(
                    f"{cfg.get('config_id')} market_observations price_value = {pv!r} (expected > 0 or null)"
                )

    if violations:
        return _finding(
            "null_to_zero_coercion",
            "Zero null-to-zero coercions",
            "critical",
            "FAIL",
            f"{len(violations)} non-positive / non-finite numeric value(s) found",
            violations[:200],
        )
    return _finding(
        "null_to_zero_coercion",
        "Zero null-to-zero coercions",
        "critical",
        "PASS",
        "All audited spec fields and price values are strictly positive or null",
    )


# --------------------------------------------------------------------------- #
# Check 2: multi-currency consistency
# --------------------------------------------------------------------------- #
def check_multi_currency(inv: dict[str, Any]) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []

    currency_counts: Counter[str] = Counter()
    for cfg in _configurations(inv):
        for mo in cfg.get("market_observations", []):
            currency_counts[str(mo.get("currency") or "<missing>")] += 1

    findings.append(_finding(
        "currency_distribution",
        "Currency distribution",
        "report",
        "PASS" if currency_counts else "INFO",
        "Currency counts across all market observations",
        [f"{cur}: {n}" for cur, n in sorted(currency_counts.items(), key=lambda kv: (-kv[1], kv[0]))],
    ))

    # (a) CN domestic market observations must be CNY (never mislabeled EUR/etc.)
    cn_non_cny: list[str] = []
    # (b) EXEED / Chery CN MSRP values (~69,900-200,000) must never be labeled EUR.
    mislabeled_eur: list[str] = []
    for cfg in _configurations(inv):
        make_slug = cfg.get("make_slug") or ""
        for mo in cfg.get("market_observations", []):
            market = str(mo.get("market") or "").upper()
            currency = str(mo.get("currency") or "").upper()
            price = _num(mo.get("price_value"))
            if market == "CN" and currency != "CNY":
                cn_non_cny.append(
                    f"{cfg.get('config_id')} market={mo.get('market')} currency={mo.get('currency') or '<missing>'} price={mo.get('price_value')}"
                )
            if (
                make_slug in {"exeed", "chery", "omoda", "jaecoo"}
                and currency == "EUR"
                and price is not None
                and CN_MSRP_MIN <= price <= CN_MSRP_MAX
            ):
                mislabeled_eur.append(
                    f"{cfg.get('config_id')} currency=EUR price={mo.get('price_value')} "
                    f"(CNY MSRP magnitude {CN_MSRP_MIN:.0f}-{CN_MSRP_MAX:.0f}; likely mislabeled)"
                )

    if cn_non_cny or mislabeled_eur:
        details = []
        if cn_non_cny:
            details.append("CN market observations not in CNY:")
            details.extend(f"  - {d}" for d in cn_non_cny)
        if mislabeled_eur:
            details.append("EXEED / Chery CNY MSRP values mislabeled EUR:")
            details.extend(f"  - {d}" for d in mislabeled_eur)
        findings.append(_finding(
            "multi_currency_consistency",
            "Multi-currency consistency",
            "critical",
            "FAIL",
            f"{len(cn_non_cny)} CN non-CNY and {len(mislabeled_eur)} mislabeled-EUR observation(s)",
            details,
        ))
    else:
        findings.append(_finding(
            "multi_currency_consistency",
            "Multi-currency consistency",
            "critical",
            "PASS",
            "CN domestic observations are CNY and no EXEED / Chery MSRP value is mislabeled EUR",
        ))

    return findings


# --------------------------------------------------------------------------- #
# Check 3: duplicate identity & slug checks
# --------------------------------------------------------------------------- #
def check_duplicate_config_ids(inv: dict[str, Any]) -> dict[str, Any]:
    cfgs = _configurations(inv)
    counts: Counter[str] = Counter(c.get("config_id") for c in cfgs)
    dups = {cid: n for cid, n in counts.items() if n > 1}
    if dups:
        return _finding(
            "duplicate_config_ids",
            "Duplicate identity & slug checks",
            "critical",
            "FAIL",
            f"{len(dups)} duplicate config_id(s) found",
            [f"{cid}: {n} occurrences" for cid, n in sorted(dups.items())],
        )
    return _finding(
        "duplicate_config_ids",
        "Duplicate identity & slug checks",
        "critical",
        "PASS",
        f"0 duplicate config_ids across {len(cfgs)} configurations",
    )


def check_coexisting_records(inv: dict[str, Any]) -> dict[str, Any]:
    """Report intentional coexisting records that share a 5-tuple identity.

    Configurations are keyed by ``config_id`` which additionally encodes
    drivetrain / body_style / model_year, so a shared
    ``(make_slug, model_slug, variant, generation, powertrain)`` tuple is legal as
    long as the members are distinguished by one of those extra attributes.
    """
    cfgs = _configurations(inv)
    groups: dict[tuple[Any, ...], list[dict[str, Any]]] = defaultdict(list)
    for c in cfgs:
        key = (
            c.get("make_slug"),
            c.get("model_slug"),
            c.get("variant"),
            c.get("generation"),
            c.get("powertrain"),
        )
        groups[key].append(c)

    collisions = {k: v for k, v in groups.items() if len(v) > 1}
    details: list[str] = []
    ambiguous: list[str] = []
    for key, members in sorted(collisions.items(), key=lambda kv: str(kv[0])):
        detail = f"{key!r} ({len(members)} records):"
        details.append(detail)
        for c in members:
            distinguishing = {
                "drivetrain": c.get("drivetrain"),
                "body_style": c.get("body_style"),
                "model_year": c.get("model_year"),
                "trim": c.get("trim"),
            }
            details.append(f"  - {c.get('config_id')} -> {distinguishing}")
        # Sanity: members must be distinguished by at least one non-5-tuple field.
        seen_full: set[tuple[Any, ...]] = set()
        for c in members:
            full = (
                c.get("drivetrain"),
                c.get("body_style"),
                c.get("model_year"),
                c.get("trim"),
            )
            if full in seen_full:
                ambiguous.append(str(key))
            seen_full.add(full)

    if ambiguous:
        return _finding(
            "coexisting_records",
            "Coexisting (5-tuple) records",
            "critical",
            "FAIL",
            f"{len(ambiguous)} 5-tuple group(s) contain indistinguishable records",
            details + [f"INDISTINGUISHABLE: {a}" for a in ambiguous],
        )
    return _finding(
        "coexisting_records",
        "Coexisting (5-tuple) records",
        "report",
        "INFO" if collisions else "PASS",
        f"{len(collisions)} intentional coexisting 5-tuple group(s) reported",
        details,
    )


# --------------------------------------------------------------------------- #
# Check 4: generation & powertrain boundaries
# --------------------------------------------------------------------------- #
def _boundary_finding(
    check: str,
    title: str,
    violations: list[str],
    presence: list[str],
    expected_when_present: str,
) -> dict[str, Any]:
    if violations:
        return _finding(check, title, "critical", "FAIL",
                        f"{len(violations)} boundary violation(s)", violations)
    return _finding(
        check, title, "critical", "PASS",
        expected_when_present,
        presence,
    )


def check_tesla_model3_boundary(inv: dict[str, Any]) -> dict[str, Any]:
    m3 = [c for c in _configurations(inv)
          if c.get("make_slug") == "tesla" and c.get("model_slug") == "model-3"]
    highland = [c for c in m3 if c.get("generation") == "Highland"]
    pre = [c for c in m3 if c.get("generation") == "Pre-Highland"]
    unresolved = [c for c in m3 if not c.get("generation")]
    violations: list[str] = []

    overlap = {c["config_id"] for c in highland} & {c["config_id"] for c in pre}
    if overlap:
        violations.append(f"Configs both Highland and Pre-Highland: {sorted(overlap)}")
    for c in m3:
        g = c.get("generation")
        if g and g not in ("Highland", "Pre-Highland"):
            violations.append(f"{c['config_id']} ambiguous generation {g!r}")

    presence = [
        f"Tesla Model 3 Highland configs: {len(highland)}",
        f"Tesla Model 3 Pre-Highland configs: {len(pre)}",
        f"Tesla Model 3 unresolved-observation configs: {len(unresolved)}",
    ]
    return _boundary_finding(
        "tesla_model3_boundary",
        "Tesla Model 3 Highland vs Pre-Highland",
        violations,
        presence,
        "Highland and Pre-Highland remain distinct records",
    )


def check_xpeng_p7_boundary(inv: dict[str, Any]) -> dict[str, Any]:
    xp = [c for c in _configurations(inv) if c.get("make_slug") == "xpeng"]
    p7 = [c for c in xp if c.get("model_slug") == "p7"]
    p7plus = [c for c in xp if c.get("model_slug") == "p7-plus"]
    violations: list[str] = []

    for c in p7:
        if "+" in (c.get("model") or ""):
            violations.append(f"{c['config_id']} model_slug=p7 but model={c.get('model')!r}")
    for c in p7plus:
        if "+" not in (c.get("model") or ""):
            violations.append(f"{c['config_id']} model_slug=p7-plus but model={c.get('model')!r}")

    presence = [
        f"XPeng P7 (Original) configs: {len(p7)}",
        f"XPeng P7+ configs: {len(p7plus)}",
    ]
    return _boundary_finding(
        "xpeng_p7_boundary",
        "XPeng P7 (Original) vs P7+",
        violations,
        presence,
        "P7 (Original) and P7+ remain distinct model records",
    )


def check_xpeng_l03_boundary(inv: dict[str, Any]) -> dict[str, Any]:
    l03 = [c for c in _configurations(inv)
           if c.get("make_slug") == "xpeng" and c.get("model_slug") == "l03"]
    erev = [c for c in l03 if c.get("powertrain") == "EREV"]
    bev = [c for c in l03 if c.get("powertrain") == "BEV"]
    violations: list[str] = []

    for c in l03:
        pt = c.get("powertrain")
        if pt not in ("EREV", "BEV"):
            violations.append(f"{c['config_id']} powertrain={pt!r} (expected EREV or BEV)")

    presence = [
        f"XPeng L03 EREV configs: {len(erev)}",
        f"XPeng L03 BEV configs: {len(bev)}",
    ]
    return _boundary_finding(
        "xpeng_l03_boundary",
        "XPeng L03 EREV vs BEV",
        violations,
        presence,
        "L03 EREV and BEV remain distinct powertrain records",
    )


def check_exeed_isolation(inv: dict[str, Any]) -> dict[str, Any]:
    exeed = [c for c in _configurations(inv) if c.get("make_slug") == "exeed"]
    if not exeed:
        return _finding(
            "exeed_isolation",
            "EXEED non-European research isolation",
            "critical",
            "PASS",
            "No EXEED configurations present; isolation vacuously holds",
        )
    violations: list[str] = []
    european_hits: list[str] = []
    for c in exeed:
        for mo in c.get("market_observations", []):
            market = str(mo.get("market") or "").upper()
            currency = str(mo.get("currency") or "").upper()
            if market in EUROPEAN_MARKETS or currency == "EUR":
                violations.append(
                    f"{c['config_id']} market={mo.get('market')} currency={mo.get('currency')}"
                )
            elif market == "CN":
                european_hits.append(f"{c['config_id']} CN/CNY (domestic, isolated)")

    return _boundary_finding(
        "exeed_isolation",
        "EXEED non-European research isolation",
        violations,
        [f"EXEED configs: {len(exeed)}", f"EXEED CN-domestic market observations: {len(european_hits)}"],
        "All EXEED observations are CN-domestic (no European market / EUR)",
    )


def check_boundaries(inv: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        check_tesla_model3_boundary(inv),
        check_xpeng_p7_boundary(inv),
        check_xpeng_l03_boundary(inv),
        check_exeed_isolation(inv),
    ]


# --------------------------------------------------------------------------- #
# Check 5: SQLite integrity & JSON parity
# --------------------------------------------------------------------------- #
def expected_table_counts(inv: dict[str, Any]) -> dict[str, int]:
    """Compute the JSON-side expected row count for every parity table.

    ``identifier_observations`` is mode-aware: in PUBLIC_ONLY the SQLite staging
    equals the exported JSON list, while in OWNER_INTERNAL_ALL_SCOPES the SQLite
    table stages every public-export-allowed row (``sqlite_staged_observations``),
    which is larger than the filtered ``identifier_observations`` export list.
    """
    cfgs = _configurations(inv)
    public_only = is_public_only(inv)
    ri = inv.get("summary", {}).get("rosetta_identifiers", {})

    if public_only:
        identifier_obs = len(inv.get("identifier_observations", []))
    else:
        identifier_obs = ri.get("sqlite_staged_observations") or ri.get("exported_observations") or 0

    return {
        "manufacturers": len({c.get("make_slug") for c in cfgs}),
        "models": len({f"{c.get('make_slug')}.{c.get('model_slug')}" for c in cfgs}),
        "configurations": len(cfgs),
        "market_observations": sum(len(c.get("market_observations", [])) for c in cfgs),
        "conflicts": sum(len(c.get("conflicts", [])) for c in cfgs),
        "quarantine_notices": sum(len(c.get("quarantine_notices", [])) for c in cfgs),
        "family_gaps": len(inv.get("family_gaps", [])),
        "identifier_observations": identifier_obs,
        # DB links are link-schema identifiers only (observation_id present);
        # config-level manual identifiers ({system, value, …}) are JSON
        # observations, not configuration_identifier_links rows.
        "configuration_identifier_links": sum(
            1 for c in cfgs for i in c.get("identifiers", [])
            if isinstance(i, dict) and "observation_id" in i
        ),
    }


def _table_count(conn: sqlite3.Connection, table: str) -> int | None:
    """Row count for a table, or None if the table does not exist."""
    try:
        return int(conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0])
    except sqlite3.OperationalError:
        return None


def check_sqlite_integrity_and_parity(
    inv: dict[str, Any],
    conn: sqlite3.Connection,
) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []

    integrity = None
    try:
        integrity = conn.execute("PRAGMA integrity_check;").fetchone()[0]
    except sqlite3.Error as exc:
        integrity = f"ERROR: {exc}"

    if integrity == "ok":
        findings.append(_finding(
            "sqlite_integrity_check",
            "SQLite integrity_check",
            "critical",
            "PASS",
            "PRAGMA integrity_check returned 'ok'",
        ))
    else:
        findings.append(_finding(
            "sqlite_integrity_check",
            "SQLite integrity_check",
            "critical",
            "FAIL",
            f"PRAGMA integrity_check returned {integrity!r}",
        ))

    try:
        fk_violations = conn.execute("PRAGMA foreign_key_check;").fetchall()
    except sqlite3.Error as exc:
        fk_violations = [("ERROR", str(exc))]
    if not fk_violations:
        findings.append(_finding(
            "sqlite_foreign_key_check",
            "SQLite foreign_key_check",
            "critical",
            "PASS",
            "PRAGMA foreign_key_check returned no violations",
        ))
    else:
        findings.append(_finding(
            "sqlite_foreign_key_check",
            "SQLite foreign_key_check",
            "critical",
            "FAIL",
            f"{len(fk_violations)} foreign-key violation(s)",
            [str(r) for r in fk_violations[:200]],
        ))

    # Strict table-count parity.
    expected = expected_table_counts(inv)
    mismatches: list[str] = []
    ok_rows: list[str] = []
    for table in PARITY_TABLES:
        exp = expected[table]
        actual = _table_count(conn, table)
        if actual is None:
            mismatches.append(f"{table}: missing in SQLite (expected {exp})")
        elif actual != exp:
            mismatches.append(f"{table}: SQLite={actual} vs JSON={exp}")
        else:
            ok_rows.append(f"{table}: {actual}")

    if mismatches:
        findings.append(_finding(
            "sqlite_json_parity",
            "SQLite-to-JSON table parity",
            "critical",
            "FAIL",
            f"{len(mismatches)} table count mismatch(es)",
            mismatches,
        ))
    else:
        findings.append(_finding(
            "sqlite_json_parity",
            "SQLite-to-JSON table parity",
            "critical",
            "PASS",
            f"All {len(PARITY_TABLES)} parity tables match JSON counts strictly",
            ok_rows,
        ))

    # PUBLIC_ONLY isolation: no restricted identifier material may leak into SQLite.
    if is_public_only(inv):
        restricted_obs = _table_count_restricted(conn)
        if restricted_obs is not None:
            if restricted_obs == 0:
                findings.append(_finding(
                    "public_only_identifier_isolation",
                    "PUBLIC_ONLY identifier isolation",
                    "critical",
                    "PASS",
                    "0 restricted identifier observations / links in SQLite",
                ))
            else:
                findings.append(_finding(
                    "public_only_identifier_isolation",
                    "PUBLIC_ONLY identifier isolation",
                    "critical",
                    "FAIL",
                    f"{restricted_obs} restricted identifier row(s) leaked into SQLite",
                ))

    return findings


def _table_count_restricted(conn: sqlite3.Connection) -> int | None:
    """Count LOCAL_ONLY / EUROTAX_RESTRICTED identifier observations + links."""
    try:
        obs = conn.execute(
            "SELECT COUNT(*) FROM identifier_observations"
            " WHERE source_scope = 'LOCAL_ONLY' OR rights_status = 'EUROTAX_RESTRICTED'"
            " OR source_issue IN (314, 315, 316)"
        ).fetchone()[0]
        links = conn.execute(
            "SELECT COUNT(*) FROM configuration_identifier_links"
            " WHERE rights_status = 'EUROTAX_RESTRICTED'"
        ).fetchone()[0]
        return int(obs) + int(links)
    except sqlite3.OperationalError:
        return None


# --------------------------------------------------------------------------- #
# Orchestration
# --------------------------------------------------------------------------- #
def run_audit(inv: dict[str, Any], conn: sqlite3.Connection) -> dict[str, Any]:
    scope = detect_scope(inv)
    checks: list[dict[str, Any]] = []
    checks.append(_finding(
        "scope_detection",
        "Scope detection",
        "report",
        "INFO",
        f"Active inventory scope: {scope}",
    ))
    checks.append(check_null_to_zero_coercions(inv))
    checks.extend(check_multi_currency(inv))
    checks.append(check_duplicate_config_ids(inv))
    checks.append(check_coexisting_records(inv))
    checks.extend(check_boundaries(inv))
    checks.extend(check_sqlite_integrity_and_parity(inv, conn))

    critical_failures = [
        c for c in checks if c["severity"] == "critical" and c["status"] == "FAIL"
    ]
    clean = not critical_failures

    return {
        "schema_version": 1,
        "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "scope": scope,
        "clean": clean,
        "exit_code": 0 if clean else 1,
        "critical_failures": len(critical_failures),
        "checks": checks,
    }


def render_markdown(result: dict[str, Any]) -> str:
    lines = [
        "# CarAutopsy Inventory & SQLite Quality Audit",
        "",
        f"- Generated: `{result['generated_at']}`",
        f"- Scope: `{result['scope']}`",
        f"- Clean: **{result['clean']}**",
        f"- Critical failures: **{result['critical_failures']}**",
        "",
        "| Check | Severity | Status | Summary |",
        "|---|---|---|---|",
    ]
    for c in result["checks"]:
        status = {"PASS": "✅ PASS", "FAIL": "❌ FAIL", "INFO": "ℹ️ INFO"}.get(c["status"], c["status"])
        lines.append(f"| {c['title']} | {c['severity']} | {status} | {c['summary']} |")

    lines.append("")
    lines.append("## Details")
    lines.append("")
    for c in result["checks"]:
        if not c["details"]:
            continue
        lines.append(f"### {c['title']} — `{c['status']}`")
        lines.append("")
        for d in c["details"]:
            lines.append(f"- {d}")
        lines.append("")

    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Audit CarAutopsy consolidated inventory + SQLite for quality invariants.")
    ap.add_argument("--inventory", type=Path, default=INV_JSON_PATH, help="Path to consolidated_vehicle_inventory.json")
    ap.add_argument("--database", type=Path, default=DB_PATH, help="Path to carautopsy.db")
    ap.add_argument("--json-out", type=Path, default=OUT_JSON_PATH, help="Output JSON path")
    ap.add_argument("--md-out", type=Path, default=OUT_MD_PATH, help="Output Markdown path")
    args = ap.parse_args(argv)

    if not args.inventory.exists():
        print(f"ERROR: inventory not found: {args.inventory}", file=sys.stderr)
        return 2

    inv = load_inventory(args.inventory)
    if not args.database.exists():
        print(f"ERROR: database not found: {args.database}", file=sys.stderr)
        return 2

    conn = sqlite3.connect(str(args.database))
    try:
        result = run_audit(inv, conn)
    finally:
        conn.close()

    args.json_out.parent.mkdir(parents=True, exist_ok=True)
    args.json_out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    args.md_out.write_text(render_markdown(result), encoding="utf-8")

    print(
        f"Inventory quality audit complete: scope={result['scope']} "
        f"clean={result['clean']} critical_failures={result['critical_failures']} "
        f"exit_code={result['exit_code']}"
    )
    return result["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
