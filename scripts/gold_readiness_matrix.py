"""Generate and validate the per-vehicle, per-market GOLD readiness matrix (A29).

Binds readiness evaluations explicitly to:
- exact PR #243 GOLD manifest SHA-256 digest (if present or pending merge),
- live AT/DE country-pack tax definitions (version, draft/missing status, SHA-256),
- explicit validated ``evaluation_date`` for stale-evidence detection,
- clear separation between ``snapshot_claimed_readiness`` and
  ``dynamically_verified_readiness`` while keeping all ``publication_readiness``
  statuses strictly ``BLOCKED``.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
for _path in (str(SCRIPTS), str(ROOT)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import catalog_quality  # noqa: E402

SCHEMA_VERSION = "1.1.0"
DEFAULT_JSON_OUT = ROOT / "docs" / "evidence" / "autobahn-gold" / "gold-readiness-matrix.json"
DEFAULT_MD_OUT = ROOT / "docs" / "evidence" / "autobahn-gold" / "GOLD_READINESS_MATRIX.md"
GOLD_MANIFEST_REL = Path("docs") / "evidence" / "autobahn-gold" / "gold-source-hunt-manifest.json"
GOLD_MANIFEST_PR = "#243"
EXPECTED_GOLD_MANIFEST_SHA256 = "b10be17f31e967de784361eb650eca1280e34e62782a58e212ccd4cbd6cdd0c7"

SNAPSHOT_CLAIMED_STATUSES = frozenset({"READY", "PARTIAL", "BLOCKED"})
DYNAMIC_STATUSES = frozenset({
    "BLOCKED",
    "STALE",
    "UNVERIFIED_SNAPSHOT_ONLY",
    "BLOCKED_TAX_PACK_DRAFT",
    "BLOCKED_TAX_PACK_MISSING",
    "VERIFIED_READY",
})
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

GOLD_SNAPSHOT_ROWS: list[dict[str, Any]] = [
    {
        "variant_id": "kia.ev3.my27.air-long-range-fwd",
        "market": "AT",
        "powertrain": "bev",
        "evidence_dates": {"technical_as_of": "2026-12-03", "price_as_of": "2026-11-01"},
        "snapshot_claimed_readiness": {"technical": "PARTIAL", "price": "READY", "tax": "BLOCKED"},
        "blocking_fields": ["AT dimensions.own_weight_kg (KDV 1967 § 1k CoC actual mass / Zulassungsschein Feld G)"],
        "notes": "P.2=50 kW & F.1=2,355 kg captured; EUR 42,740 dated AT price captured; BEV VersStG requires AT Eigengewicht.",
    },
    {
        "variant_id": "kia.ev3.my27.air-long-range-fwd",
        "market": "DE",
        "powertrain": "bev",
        "evidence_dates": {"technical_as_of": "2026-10-01", "price_as_of": "2026-10-01"},
        "snapshot_claimed_readiness": {"technical": "READY", "price": "READY", "tax": "READY"},
        "blocking_fields": ["Owner publication promotion / PR merge gate (#232, VERIFIED_RETRIEVAL_AVAILABLE=False)"],
        "notes": "DE MY27 PDF Stand 2026-10-01 (EUR 41,590, 14.9 kWh/100km, 2,355 kg F.1) snapshot supports DE KraftStG § 9 Abs. 2.",
    },
    {
        "variant_id": "vw.tiguan.2026.tdi-150",
        "market": "AT",
        "powertrain": "ice_diesel",
        "evidence_dates": {"technical_as_of": "2026-11-01", "price_as_of": "2026-11-01"},
        "snapshot_claimed_readiness": {"technical": "READY", "price": "PARTIAL", "tax": "READY"},
        "blocking_fields": ["Optional raw pre-NoVA net invoice (derived EUR 33,800 base labelled UNSOURCED_DEFAULT (no live source))", "Owner publication promotion gate (#233)"],
        "notes": "4Me CT1B4ZM1 AT PDF + web pricelist snapshot: 110 kW, 1,968 cm3, 139 g/km, 2,160 kg F.1, EUR 43,590 gross.",
    },
    {
        "variant_id": "vw.tiguan.2027.tdi-150.de-trend",
        "market": "DE",
        "powertrain": "ice_diesel",
        "evidence_dates": {"technical_as_of": "2026-12-03", "price_as_of": "2026-12-03"},
        "snapshot_claimed_readiness": {"technical": "PARTIAL", "price": "READY", "tax": "READY"},
        "blocking_fields": ["DE CT1B4Z F.1 max_permissible_mass_kg isolated UNKNOWN (not needed for DE Diesel KraftStG)", "Owner publication promotion gate"],
        "notes": "DE configurator CT1B4Z snapshot: EUR 44,310 gross, 110 kW, 139 g/km, 5.3 l/100km.",
    },
    {
        "variant_id": "renault.5.etech.52kwh-150",
        "market": "AT",
        "powertrain": "bev",
        "evidence_dates": {"technical_as_of": "2026-12-03", "price_as_of": "2026-11-02"},
        "snapshot_claimed_readiness": {"technical": "PARTIAL", "price": "READY", "tax": "BLOCKED"},
        "blocking_fields": ["AT dimensions.own_weight_kg (KDV 1967 § 1k CoC / Zulassungsschein Feld G)"],
        "notes": "NL RDW snapshot 78.00 kW P.2 & 1,920 kg GVW; AT Techno EUR 32,690 / Iconic Five EUR 34,890 captured.",
    },
    {
        "variant_id": "renault.5.etech.52kwh-150",
        "market": "DE",
        "powertrain": "bev",
        "evidence_dates": {"technical_as_of": "2026-12-03", "price_as_of": "2026-11-02"},
        "snapshot_claimed_readiness": {"technical": "READY", "price": "READY", "tax": "READY"},
        "blocking_fields": ["Owner promotion of RDW 1,920 kg GVW + publication gate"],
        "notes": "DE Evolution 150 EUR 29,490 / Techno EUR 31,490 / Iconic Five EUR 32,990 / Roland-Garros EUR 34,490 snapshot.",
    },
    {
        "variant_id": "fiat.500e.hatch.42kwh",
        "market": "AT",
        "powertrain": "bev",
        "evidence_dates": {"technical_as_of": "2026-12-03", "price_as_of": None},
        "snapshot_claimed_readiness": {"technical": "PARTIAL", "price": "BLOCKED", "tax": "BLOCKED"},
        "blocking_fields": ["Dated AT Fiat pricelist (fiat.at HTTP 403)", "AT dimensions.own_weight_kg"],
        "notes": "NL RDW + FR ADEME snapshot 43.00 kW P.2, 1,690 kg F.1, 141 Wh/km; AT offer & Feld G still missing.",
    },
    {
        "variant_id": "fiat.500e.hatch.42kwh",
        "market": "DE",
        "powertrain": "bev",
        "evidence_dates": {"technical_as_of": "2026-12-03", "price_as_of": None},
        "snapshot_claimed_readiness": {"technical": "READY", "price": "BLOCKED", "tax": "READY"},
        "blocking_fields": ["Dated DE Fiat pricelist (fiat.de HTTP 403)"],
        "notes": "Technical DE KraftStG inputs corroborated via RDW+ADEME snapshot (M1 BEV <= 3500 kg); blocked on DE price.",
    },
    {
        "variant_id": "tesla.model-3.highland.rwd-60",
        "market": "AT",
        "powertrain": "bev",
        "evidence_dates": {"technical_as_of": "2026-12-03", "price_as_of": None},
        "snapshot_claimed_readiness": {"technical": "BLOCKED", "price": "BLOCKED", "tax": "BLOCKED"},
        "blocking_fields": ["energy.battery_usable_wh (#229 quarantine)", "Dated AT Tesla price (tesla.com HTTP 403)", "AT dimensions.own_weight_kg"],
        "notes": "RDW+ADEME snapshot 88.00 kW P.2 & 2,189 kg F.1; #229 battery quarantine and HTTP 403 prices remain hard blockers.",
    },
    {
        "variant_id": "tesla.model-3.highland.rwd-60",
        "market": "DE",
        "powertrain": "bev",
        "evidence_dates": {"technical_as_of": "2026-12-03", "price_as_of": None},
        "snapshot_claimed_readiness": {"technical": "BLOCKED", "price": "BLOCKED", "tax": "BLOCKED"},
        "blocking_fields": ["energy.battery_usable_wh (#229 quarantine)", "Dated DE Tesla price (tesla.com HTTP 403)"],
        "notes": "DE TCO & publication blocked until CoC battery kWh and dated DE Tesla offer arrive.",
    },
    {
        "variant_id": "tesla.model-y.juniper.rwd-60",
        "market": "AT",
        "powertrain": "bev",
        "evidence_dates": {"technical_as_of": "2026-12-03", "price_as_of": None},
        "snapshot_claimed_readiness": {"technical": "BLOCKED", "price": "BLOCKED", "tax": "BLOCKED"},
        "blocking_fields": ["energy.battery_usable_wh", "Dated AT Tesla price (tesla.com HTTP 403)", "AT dimensions.own_weight_kg"],
        "notes": "RDW snapshot 114.00 kW P.2, 2,416 kg F.1, 131 Wh/km; battery kWh, AT price, and Feld G missing.",
    },
    {
        "variant_id": "tesla.model-y.juniper.rwd-60",
        "market": "DE",
        "powertrain": "bev",
        "evidence_dates": {"technical_as_of": "2026-12-03", "price_as_of": None},
        "snapshot_claimed_readiness": {"technical": "BLOCKED", "price": "BLOCKED", "tax": "BLOCKED"},
        "blocking_fields": ["energy.battery_usable_wh", "Dated DE Tesla price (tesla.com HTTP 403)"],
        "notes": "DE TCO & publication blocked until CoC battery kWh and dated DE Tesla offer arrive.",
    },
]


class ReadinessMatrixError(ValueError):
    """Fail-closed error for GOLD readiness matrix generation."""


def _parse_iso_date(value: Any, label: str) -> datetime.date:
    if isinstance(value, datetime.datetime):
        raise ReadinessMatrixError(f"{label}: expected YYYY-MM-DD date, got datetime")
    if isinstance(value, datetime.date):
        return value
    if not isinstance(value, str):
        raise ReadinessMatrixError(f"{label}: missing explicit YYYY-MM-DD date")
    text = value.strip()
    if not _ISO_DATE_RE.match(text):
        raise ReadinessMatrixError(f"{label}: invalid YYYY-MM-DD format '{value}'")
    try:
        return datetime.date.fromisoformat(text)
    except ValueError as exc:
        raise ReadinessMatrixError(f"{label}: impossible calendar date '{text}'") from exc


def _canonical_text_sha256(path: Path) -> str:
    """Compute platform-independent UTF-8/LF SHA-256 (immune to Git autocrlf)."""
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(raw).hexdigest()


def _inspect_manifest_binding(manifest_path: Path) -> dict[str, Any]:
    if not manifest_path.is_file():
        return {
            "source_pr": GOLD_MANIFEST_PR,
            "path": str(GOLD_MANIFEST_REL).replace("\\", "/"),
            "expected_sha256": EXPECTED_GOLD_MANIFEST_SHA256,
            "manifest_present": False,
            "actual_sha256": None,
            "digest_matches": False,
            "binding_status": "PENDING_PR_243_MERGE",
        }
    actual = _canonical_text_sha256(manifest_path)
    matches = actual == EXPECTED_GOLD_MANIFEST_SHA256
    return {
        "source_pr": GOLD_MANIFEST_PR,
        "path": str(GOLD_MANIFEST_REL).replace("\\", "/"),
        "expected_sha256": EXPECTED_GOLD_MANIFEST_SHA256,
        "manifest_present": True,
        "actual_sha256": actual,
        "digest_matches": matches,
        "binding_status": "VERIFIED" if matches else "DIGEST_MISMATCH",
    }


def _inspect_tax_packs(root: Path) -> dict[str, dict[str, Any]]:
    packs: dict[str, dict[str, Any]] = {}
    for market in ("AT", "DE"):
        p = root / "country-packs" / market / "taxes.yaml"
        if not p.is_file():
            packs[market] = {
                "path": f"country-packs/{market}/taxes.yaml",
                "present": False,
                "version": None,
                "status": "MISSING_ON_MAIN",
                "sha256": None,
            }
            continue
        raw = p.read_bytes().replace(b"\r\n", b"\n")
        text = raw.decode("utf-8", errors="replace")
        ver_match = re.search(r'^version:\s*["\']?([^"\'\r\n#]+)', text, flags=re.MULTILINE)
        status_match = re.search(r'^status:\s*["\']?([^"\'\r\n#]+)', text, flags=re.MULTILINE)
        packs[market] = {
            "path": f"country-packs/{market}/taxes.yaml",
            "present": True,
            "version": ver_match.group(1).strip() if ver_match else "unknown",
            "status": status_match.group(1).strip() if status_match else "unknown",
            "sha256": hashlib.sha256(raw).hexdigest(),
        }
    return packs


def _compute_staleness(
    evidence_dates: dict[str, str | None],
    eval_dt: datetime.date,
    *,
    max_technical_age_days: int,
    max_price_age_days: int,
) -> dict[str, Any]:
    tech_str = evidence_dates.get("technical_as_of")
    price_str = evidence_dates.get("price_as_of")
    stale_axes: list[str] = []

    tech_age: int | None = None
    if tech_str is not None:
        tech_dt = _parse_iso_date(tech_str, "evidence_dates.technical_as_of")
        tech_age = (eval_dt - tech_dt).days
        if tech_age < 0 or tech_age > max_technical_age_days:
            stale_axes.append("technical")

    price_age: int | None = None
    if price_str is not None:
        price_dt = _parse_iso_date(price_str, "evidence_dates.price_as_of")
        price_age = (eval_dt - price_dt).days
        if price_age < 0 or price_age > max_price_age_days:
            stale_axes.append("price")

    return {
        "is_stale": bool(stale_axes),
        "stale_axes": stale_axes,
        "technical_age_days": tech_age,
        "price_age_days": price_age,
    }


def _derive_dynamic_axis(
    axis: str,
    claimed: str,
    *,
    stale_axes: list[str],
    verified_gate: bool,
    manifest_binding: dict[str, Any],
    tax_pack: dict[str, Any],
) -> str:
    if claimed == "BLOCKED" or manifest_binding["binding_status"] == "DIGEST_MISMATCH":
        return "BLOCKED"
    if axis in stale_axes:
        return "STALE"
    if axis == "tax":
        if not tax_pack.get("present"):
            return "BLOCKED_TAX_PACK_MISSING"
        if str(tax_pack.get("status") or "").lower() != "verified":
            return "BLOCKED_TAX_PACK_DRAFT"
    if not verified_gate or manifest_binding["binding_status"] != "VERIFIED":
        return "UNVERIFIED_SNAPSHOT_ONLY"
    if claimed == "PARTIAL":
        return "UNVERIFIED_SNAPSHOT_ONLY"
    return "VERIFIED_READY"


def build_readiness_matrix(
    *,
    evaluation_date: str | datetime.date,
    max_technical_age_days: int = 180,
    max_price_age_days: int = 90,
    gold_manifest_path: Path | None = None,
    root: Path = ROOT,
) -> dict[str, Any]:
    """Build deterministic GOLD per-vehicle, per-market readiness matrix."""
    eval_dt = _parse_iso_date(evaluation_date, "evaluation_date")
    if max_technical_age_days <= 0 or max_price_age_days <= 0:
        raise ReadinessMatrixError("Age limits must be positive integers")

    gates = dict(catalog_quality.GATES)
    verified_gate = bool(gates.get("VERIFIED_RETRIEVAL_AVAILABLE", False))
    manifest_path = gold_manifest_path if gold_manifest_path is not None else (root / GOLD_MANIFEST_REL)
    manifest_binding = _inspect_manifest_binding(manifest_path)
    tax_packs = _inspect_tax_packs(root)

    entries: list[dict[str, Any]] = []
    for row in GOLD_SNAPSHOT_ROWS:
        claimed = dict(row["snapshot_claimed_readiness"])
        staleness = _compute_staleness(
            row["evidence_dates"],
            eval_dt,
            max_technical_age_days=max_technical_age_days,
            max_price_age_days=max_price_age_days,
        )
        t_pack = tax_packs[row["market"]]
        dyn = {
            axis: _derive_dynamic_axis(
                axis,
                claimed[axis],
                stale_axes=staleness["stale_axes"],
                verified_gate=verified_gate,
                manifest_binding=manifest_binding,
                tax_pack=t_pack,
            )
            for axis in ("technical", "price", "tax")
        }
        entries.append({
            "variant_id": row["variant_id"],
            "market": row["market"],
            "powertrain": row["powertrain"],
            "evidence_dates": dict(row["evidence_dates"]),
            "staleness": staleness,
            "snapshot_claimed_readiness": claimed,
            "dynamically_verified_readiness": dyn,
            "publication_readiness": "BLOCKED",
            "blocking_fields": list(row["blocking_fields"]),
            "notes": row["notes"],
        })

    summary = {
        "snapshot_claimed_readiness": {
            axis: dict(Counter(e["snapshot_claimed_readiness"][axis] for e in entries))
            for axis in ("technical", "price", "tax")
        },
        "dynamically_verified_readiness": {
            axis: dict(Counter(e["dynamically_verified_readiness"][axis] for e in entries))
            for axis in ("technical", "price", "tax")
        },
        "stale_row_count": sum(1 for e in entries if e["staleness"]["is_stale"]),
        "publication_readiness": dict(Counter(e["publication_readiness"] for e in entries)),
    }

    matrix: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "artifact": "gold-readiness-matrix",
        "work_order": "CarAutopsy/carautopsy#212",
        "evaluation_date": eval_dt.isoformat(),
        "staleness_policy_days": {"technical": max_technical_age_days, "price": max_price_age_days},
        "gates": gates,
        "manifest_binding": manifest_binding,
        "tax_pack_bindings": tax_packs,
        "market_isolation_enforced": True,
        "row_count": len(entries),
        "summary_counts": summary,
        "entries": entries,
    }
    digest = hashlib.sha256(
        json.dumps(matrix, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    ).hexdigest()
    matrix["manifest_sha256"] = digest
    return matrix


def render_markdown(matrix: dict[str, Any]) -> str:
    mb = matrix["manifest_binding"]
    tp = matrix["tax_pack_bindings"]
    lines = [
        "# A29 — GOLD Six-Vehicle Per-Market Readiness Matrix (`AT` & `DE`)",
        "",
        (
            f"**Work Order:** `{matrix['work_order']}` | **Evaluated:** `{matrix['evaluation_date']}` | "
            f"**Gate `VERIFIED_RETRIEVAL_AVAILABLE`:** `{matrix['gates']['VERIFIED_RETRIEVAL_AVAILABLE']}`"
        ),
        (
            f"**GOLD Manifest Binding ({mb['source_pr']}):** `{mb['binding_status']}` (`expected_sha256={mb['expected_sha256'][:12]}...`) | "
            f"**AT Tax Pack:** `{tp['AT']['version']}` (`{tp['AT']['status']}`) | "
            f"**DE Tax Pack:** `{tp['DE']['status']}`"
        ),
        "",
        "| Variant ID | Mkt | Snapshot Claim (Tech/Price/Tax) | Dynamic Verified (Tech/Price/Tax) | Stale | Publication | Primary Blockers |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in matrix["entries"]:
        c = r["snapshot_claimed_readiness"]
        d = r["dynamically_verified_readiness"]
        claimed_str = f"{c['technical']}/{c['price']}/{c['tax']}"
        dyn_str = f"{d['technical']}/{d['price']}/{d['tax']}"
        stale_str = ",".join(r["staleness"]["stale_axes"]) if r["staleness"]["is_stale"] else "fresh"
        blockers = "; ".join(r["blocking_fields"])
        lines.append(
            f"| `{r['variant_id']}` | `{r['market']}` | `{claimed_str}` | `{dyn_str}` | `{stale_str}` | `{r['publication_readiness']}` | {blockers} |"
        )
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evaluation-date", required=True, help="Explicit YYYY-MM-DD evaluation date")
    parser.add_argument("--json-out", type=Path, default=DEFAULT_JSON_OUT)
    parser.add_argument("--md-out", type=Path, default=DEFAULT_MD_OUT)
    args = parser.parse_args(argv)
    matrix = build_readiness_matrix(evaluation_date=args.evaluation_date)
    args.json_out.parent.mkdir(parents=True, exist_ok=True)
    with args.json_out.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(matrix, indent=2, ensure_ascii=False) + "\n")
    with args.md_out.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(render_markdown(matrix))
    print(f"gold_readiness_matrix: rows={matrix['row_count']} out={args.json_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
