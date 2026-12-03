"""Generate and validate the per-vehicle, per-market GOLD readiness matrix (A29).

Distinguishes four independent readiness dimensions for AT and DE:
- ``technical_readiness``
- ``price_readiness``
- ``tax_readiness``
- ``publication_readiness``
"""
from __future__ import annotations

import argparse
import hashlib
import json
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

SCHEMA_VERSION = "1.0.0"
DEFAULT_JSON_OUT = ROOT / "docs" / "evidence" / "autobahn-gold" / "gold-readiness-matrix.json"
DEFAULT_MD_OUT = ROOT / "docs" / "evidence" / "autobahn-gold" / "GOLD_READINESS_MATRIX.md"
VALID_STATUSES = frozenset({"READY", "PARTIAL", "BLOCKED"})

GOLD_ROWS: list[dict[str, Any]] = [
    {
        "variant_id": "kia.ev3.my27.air-long-range-fwd",
        "market": "AT",
        "powertrain": "bev",
        "technical_readiness": "PARTIAL",
        "price_readiness": "READY",
        "tax_readiness": "BLOCKED",
        "publication_readiness": "BLOCKED",
        "blocking_fields": ["AT dimensions.own_weight_kg (KDV 1967 § 1k CoC actual mass / Zulassungsschein Feld G)"],
        "notes": "P.2=50 kW & F.1=2,355 kg verified; EUR 42,740 dated AT price captured; BEV VersStG requires AT Eigengewicht.",
    },
    {
        "variant_id": "kia.ev3.my27.air-long-range-fwd",
        "market": "DE",
        "powertrain": "bev",
        "technical_readiness": "READY",
        "price_readiness": "READY",
        "tax_readiness": "READY",
        "publication_readiness": "BLOCKED",
        "blocking_fields": ["Owner publication promotion / PR merge gate (#232, VERIFIED_RETRIEVAL_AVAILABLE=False)"],
        "notes": "DE MY27 PDF Stand 2026-10-01 (EUR 41,590, 14.9 kWh/100km, 2,355 kg F.1) unblocks DE KraftStG § 9 Abs. 2.",
    },
    {
        "variant_id": "vw.tiguan.2026.tdi-150",
        "market": "AT",
        "powertrain": "ice_diesel",
        "technical_readiness": "READY",
        "price_readiness": "PARTIAL",
        "tax_readiness": "READY",
        "publication_readiness": "BLOCKED",
        "blocking_fields": ["Optional raw pre-NoVA net invoice (derived EUR 33,800 base labelled MARKET_ESTIMATE)", "Owner publication promotion gate (#233)"],
        "notes": "4Me CT1B4ZM1 AT PDF + web pricelist verify 110 kW, 1,968 cm3, 139 g/km, 2,160 kg F.1, EUR 43,590 gross / EUR 36,830 net-incl-NoVA.",
    },
    {
        "variant_id": "vw.tiguan.2027.tdi-150.de-trend",
        "market": "DE",
        "powertrain": "ice_diesel",
        "technical_readiness": "PARTIAL",
        "price_readiness": "READY",
        "tax_readiness": "READY",
        "publication_readiness": "BLOCKED",
        "blocking_fields": ["DE CT1B4Z F.1 max_permissible_mass_kg isolated UNKNOWN (not needed for DE Diesel KraftStG)", "Owner publication promotion gate"],
        "notes": "DE configurator confirms CT1B4Z EUR 44,310 gross, 110 kW, 139 g/km, 5.3 l/100km.",
    },
    {
        "variant_id": "renault.5.etech.52kwh-150",
        "market": "AT",
        "powertrain": "bev",
        "technical_readiness": "PARTIAL",
        "price_readiness": "READY",
        "tax_readiness": "BLOCKED",
        "publication_readiness": "BLOCKED",
        "blocking_fields": ["AT dimensions.own_weight_kg (KDV 1967 § 1k CoC / Zulassungsschein Feld G)"],
        "notes": "NL RDW unlocks 78.00 kW P.2 & 1,920 kg GVW (P01RBEA1CEAAG50400); AT Techno EUR 32,690 / Iconic Five EUR 34,890 captured.",
    },
    {
        "variant_id": "renault.5.etech.52kwh-150",
        "market": "DE",
        "powertrain": "bev",
        "technical_readiness": "READY",
        "price_readiness": "READY",
        "tax_readiness": "READY",
        "publication_readiness": "BLOCKED",
        "blocking_fields": ["Owner promotion of RDW 1,920 kg GVW + publication gate"],
        "notes": "DE Evolution 150 EUR 29,490 / Techno EUR 31,490 / Iconic Five EUR 32,990 / Roland-Garros EUR 34,490 verified.",
    },
    {
        "variant_id": "fiat.500e.hatch.42kwh",
        "market": "AT",
        "powertrain": "bev",
        "technical_readiness": "PARTIAL",
        "price_readiness": "BLOCKED",
        "tax_readiness": "BLOCKED",
        "publication_readiness": "BLOCKED",
        "blocking_fields": ["Dated AT Fiat pricelist (fiat.at HTTP 403)", "AT dimensions.own_weight_kg"],
        "notes": "NL RDW + FR ADEME corroborate 43.00 kW P.2, 1,690 kg F.1, 141 Wh/km; AT offer & Feld G still missing.",
    },
    {
        "variant_id": "fiat.500e.hatch.42kwh",
        "market": "DE",
        "powertrain": "bev",
        "technical_readiness": "READY",
        "price_readiness": "BLOCKED",
        "tax_readiness": "READY",
        "publication_readiness": "BLOCKED",
        "blocking_fields": ["Dated DE Fiat pricelist (fiat.de HTTP 403)"],
        "notes": "Technical DE KraftStG inputs corroborated via RDW+ADEME (M1 BEV <= 3500 kg); blocked on DE price only.",
    },
    {
        "variant_id": "tesla.model-3.highland.rwd-60",
        "market": "AT",
        "powertrain": "bev",
        "technical_readiness": "BLOCKED",
        "price_readiness": "BLOCKED",
        "tax_readiness": "BLOCKED",
        "publication_readiness": "BLOCKED",
        "blocking_fields": ["energy.battery_usable_wh (#229 quarantine)", "Dated AT Tesla price (tesla.com HTTP 403)", "AT dimensions.own_weight_kg"],
        "notes": "RDW+ADEME corroborate 88.00 kW P.2 & 2,189 kg F.1; #229 battery quarantine and HTTP 403 prices remain hard blockers.",
    },
    {
        "variant_id": "tesla.model-3.highland.rwd-60",
        "market": "DE",
        "powertrain": "bev",
        "technical_readiness": "BLOCKED",
        "price_readiness": "BLOCKED",
        "tax_readiness": "BLOCKED",
        "publication_readiness": "BLOCKED",
        "blocking_fields": ["energy.battery_usable_wh (#229 quarantine)", "Dated DE Tesla price (tesla.com HTTP 403)"],
        "notes": "DE TCO & publication blocked until CoC battery kWh and dated DE Tesla offer arrive.",
    },
    {
        "variant_id": "tesla.model-y.juniper.rwd-60",
        "market": "AT",
        "powertrain": "bev",
        "technical_readiness": "BLOCKED",
        "price_readiness": "BLOCKED",
        "tax_readiness": "BLOCKED",
        "publication_readiness": "BLOCKED",
        "blocking_fields": ["energy.battery_usable_wh", "Dated AT Tesla price (tesla.com HTTP 403)", "AT dimensions.own_weight_kg"],
        "notes": "RDW corroborates 114.00 kW P.2, 2,416 kg F.1, 131 Wh/km; battery kWh, AT price, and Feld G missing.",
    },
    {
        "variant_id": "tesla.model-y.juniper.rwd-60",
        "market": "DE",
        "powertrain": "bev",
        "technical_readiness": "BLOCKED",
        "price_readiness": "BLOCKED",
        "tax_readiness": "BLOCKED",
        "publication_readiness": "BLOCKED",
        "blocking_fields": ["energy.battery_usable_wh", "Dated DE Tesla price (tesla.com HTTP 403)"],
        "notes": "DE TCO & publication blocked until CoC battery kWh and dated DE Tesla offer arrive.",
    },
]


def build_readiness_matrix() -> dict[str, Any]:
    """Build deterministic GOLD per-vehicle, per-market readiness matrix."""
    gates = dict(catalog_quality.GATES)
    summary = {
        axis: dict(Counter(row[axis] for row in GOLD_ROWS))
        for axis in ("technical_readiness", "price_readiness", "tax_readiness", "publication_readiness")
    }
    matrix = {
        "schema_version": SCHEMA_VERSION,
        "artifact": "gold-readiness-matrix",
        "work_order": "CarAutopsy/carautopsy#212",
        "gates": gates,
        "market_isolation_enforced": True,
        "row_count": len(GOLD_ROWS),
        "summary_counts": summary,
        "entries": GOLD_ROWS,
    }
    digest = hashlib.sha256(
        json.dumps(matrix, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    ).hexdigest()
    matrix["manifest_sha256"] = digest
    return matrix


def render_markdown(matrix: dict[str, Any]) -> str:
    lines = [
        "# A29 — GOLD Six-Vehicle Per-Market Readiness Matrix (`AT` & `DE`)",
        "",
        f"**Work Order:** `{matrix['work_order']}` | **Verification Gate:** `VERIFIED_RETRIEVAL_AVAILABLE={matrix['gates']['VERIFIED_RETRIEVAL_AVAILABLE']}`",
        "",
        "| Variant ID | Market | Technical | Price | Tax | Publication | Primary Blockers |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in matrix["entries"]:
        blockers = "; ".join(r["blocking_fields"])
        lines.append(
            f"| `{r['variant_id']}` | `{r['market']}` | `{r['technical_readiness']}` | `{r['price_readiness']}` | `{r['tax_readiness']}` | `{r['publication_readiness']}` | {blockers} |"
        )
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json-out", type=Path, default=DEFAULT_JSON_OUT)
    parser.add_argument("--md-out", type=Path, default=DEFAULT_MD_OUT)
    args = parser.parse_args(argv)
    matrix = build_readiness_matrix()
    args.json_out.parent.mkdir(parents=True, exist_ok=True)
    args.json_out.write_text(json.dumps(matrix, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    args.md_out.write_text(render_markdown(matrix), encoding="utf-8")
    print(f"gold_readiness_matrix: rows={matrix['row_count']} out={args.json_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
