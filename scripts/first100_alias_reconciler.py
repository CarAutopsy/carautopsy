"""Deterministic FIRST100 family alias reconciler (Wave 1 — OC-ALIAS-RECON).

Maps the 12 FIRST100 families assigned to OpenCode (`track="OC-ALIAS-RECON"`)
in `data/inventory/first100_missing_41_assignments.json` to verified existing
configuration slugs in `data/inventory/consolidated_vehicle_inventory.json`
without fabricating configurations or cross-make/cross-model false positives.

Produces:
  - data/inventory/first100_alias_reconciliation_report.json
  - data/inventory/first100_alias_reconciliation_report.md
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INVENTORY_PATH = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
DEFAULT_ASSIGNMENTS_PATH = ROOT / "data/inventory/first100_missing_41_assignments.json"
DEFAULT_OUT_JSON = ROOT / "data/inventory/first100_alias_reconciliation_report.json"
DEFAULT_OUT_MD = ROOT / "data/inventory/first100_alias_reconciliation_report.md"

TRACK_ID = "OC-ALIAS-RECON"
ASSIGNEE = "OpenCode"
STATUS_RESOLVED = "RESOLVED_VIA_ALIAS"
STATUS_UNPOPULATED = "UNPOPULATED_KEEP_GAP"

# Deterministic, evidence-backed alias rules for the 12 OC-ALIAS-RECON families.
# Every `make_slug` and `alias_model_slugs` entry is verified against real
# configurations in `data/inventory/consolidated_vehicle_inventory.json`.
ALIAS_FAMILY_RULES: dict[str, dict[str, Any]] = {
    "BYD Seal U / Seal U DM-i": {
        "canonical_family": "BYD Seal U / Seal U DM-i",
        "track": TRACK_ID,
        "assignee": ASSIGNEE,
        "ledger_make": "BYD",
        "canonical_make": "BYD",
        "make_slug": "byd",
        "naive_ledger_model_slug": "seal-u-seal-u-dm-i",
        "canonical_model_slug": "seal-u-dm-i",
        "alias_model_slugs": (
            "seal-u-dm-i",
            "seal-u-dm-i-boost-comfort-design-awd",
            "seal-u",
        ),
        "config_id_prefixes": (
            "byd.seal-u-dm-i.",
            "byd.seal-u-dm-i-boost-comfort-design-awd.",
            "byd.seal-u.",
        ),
        "mismatch_reason": (
            "Compound ledger family name 'BYD Seal U / Seal U DM-i' slugifies to "
            "'seal-u-seal-u-dm-i', whereas ingested NEXUS #193/#195 records use "
            "model slugs 'seal-u-dm-i' and 'seal-u-dm-i-boost-comfort-design-awd'."
        ),
    },
    "BYD Shark": {
        "canonical_family": "BYD Shark",
        "track": TRACK_ID,
        "assignee": ASSIGNEE,
        "ledger_make": "BYD",
        "canonical_make": "BYD",
        "make_slug": "byd",
        "naive_ledger_model_slug": "shark",
        "canonical_model_slug": "shark-dmo",
        "alias_model_slugs": (
            "shark-dmo",
            "shark",
        ),
        "config_id_prefixes": (
            "byd.shark-dmo.",
            "byd.shark.",
        ),
        "mismatch_reason": (
            "Ledger family 'BYD Shark' slugifies to 'shark', whereas ingested "
            "NEXUS #193 record (193:G10-BYD-013) includes the platform suffix "
            "'Shark (DMO)' -> model_slug 'shark-dmo'."
        ),
    },
    "Ford Puma": {
        "canonical_family": "Ford Puma",
        "track": TRACK_ID,
        "assignee": ASSIGNEE,
        "ledger_make": "Ford",
        "canonical_make": "Ford",
        "make_slug": "ford",
        "naive_ledger_model_slug": "puma",
        "canonical_model_slug": "puma-gen-e-bx726",
        "alias_model_slugs": (
            "puma-gen-e-bx726",
            "puma-gen-e",
            "puma",
        ),
        "config_id_prefixes": (
            "ford.puma-gen-e-bx726.",
            "ford.puma-gen-e.",
            "ford.puma.",
        ),
        "mismatch_reason": (
            "Ledger family 'Ford Puma' slugifies to 'puma', whereas ingested "
            "NEXUS #219/#220 records (G24-FRD-003) include generation/chassis code "
            "'Puma Gen-E (BX726)' -> model_slug 'puma-gen-e-bx726'."
        ),
    },
    "Ford Tourneo Courier / E-Tourneo Courier": {
        "canonical_family": "Ford Tourneo Courier / E-Tourneo Courier",
        "track": TRACK_ID,
        "assignee": ASSIGNEE,
        "ledger_make": "Ford",
        "canonical_make": "Ford",
        "make_slug": "ford",
        "naive_ledger_model_slug": "tourneo-courier-e-tourneo-courier",
        "canonical_model_slug": "e-tourneo-courier-v769-m1-passenger",
        "alias_model_slugs": (
            "e-tourneo-courier-v769-m1-passenger",
            "e-tourneo-courier",
            "tourneo-courier",
        ),
        "config_id_prefixes": (
            "ford.e-tourneo-courier-v769-m1-passenger.",
            "ford.e-tourneo-courier.",
            "ford.tourneo-courier.",
        ),
        "mismatch_reason": (
            "Compound ledger family 'Ford Tourneo Courier / E-Tourneo Courier' "
            "slugifies to 'tourneo-courier-e-tourneo-courier', whereas ingested "
            "NEXUS #219/#220 records (G24-FRD-006) use 'E-Tourneo Courier (V769, M1 Passenger)' "
            "-> model_slug 'e-tourneo-courier-v769-m1-passenger'."
        ),
    },
    "JAECOO 8": {
        "canonical_family": "JAECOO 8",
        "track": TRACK_ID,
        "assignee": ASSIGNEE,
        "ledger_make": "JAECOO",
        "canonical_make": "JAECOO",
        "make_slug": "jaecoo",
        "naive_ledger_model_slug": "8",
        "canonical_model_slug": "8-plug-in-hybrid-shs-awd",
        "alias_model_slugs": (
            "8-plug-in-hybrid-shs-awd",
            "8-phev",
            "8",
        ),
        "config_id_prefixes": (
            "jaecoo.8-plug-in-hybrid-shs-awd.",
            "jaecoo.8-phev.",
            "jaecoo.8.",
        ),
        "mismatch_reason": (
            "Ledger family 'JAECOO 8' slugifies to model_slug '8', whereas "
            "MODEL_ALIASES and NEXUS #193/#299 normalize JAECOO 8 to "
            "model_slug '8-plug-in-hybrid-shs-awd'."
        ),
    },
    "MG HS": {
        "canonical_family": "MG HS",
        "track": TRACK_ID,
        "assignee": ASSIGNEE,
        "ledger_make": "MG",
        "canonical_make": "MG",
        "make_slug": "mg",
        "naive_ledger_model_slug": "hs",
        "canonical_model_slug": "hs-phev-comfort-luxury",
        "alias_model_slugs": (
            "hs-phev-comfort-luxury",
            "hs-phev",
            "hs",
        ),
        "config_id_prefixes": (
            "mg.hs-phev-comfort-luxury.",
            "mg.hs-phev.",
            "mg.hs.",
        ),
        "mismatch_reason": (
            "Ledger family 'MG HS' slugifies to 'hs', whereas ingested "
            "NEXUS #195 record (195:G12-HYB-03) embeds powertrain and trim "
            "in the model field 'HS PHEV (Comfort / Luxury)' -> model_slug "
            "'hs-phev-comfort-luxury'."
        ),
    },
    "MG ZS": {
        "canonical_family": "MG ZS",
        "track": TRACK_ID,
        "assignee": ASSIGNEE,
        "ledger_make": "MG",
        "canonical_make": "MG",
        "make_slug": "mg",
        "naive_ledger_model_slug": "zs",
        "canonical_model_slug": "zs-hybrid-select-comfort-luxury",
        "alias_model_slugs": (
            "zs-hybrid-select-comfort-luxury",
            "zs-hybrid",
            "zs-ev",
            "zs",
        ),
        "config_id_prefixes": (
            "mg.zs-hybrid-select-comfort-luxury.",
            "mg.zs-hybrid.",
            "mg.zs-ev.",
            "mg.zs.",
        ),
        "mismatch_reason": (
            "Ledger family 'MG ZS' slugifies to 'zs', whereas ingested "
            "NEXUS #195 record (195:G12-HYB-02) embeds powertrain and trim "
            "in the model field 'ZS Hybrid+ (Select / Comfort / Luxury)' -> "
            "model_slug 'zs-hybrid-select-comfort-luxury'."
        ),
    },
    "MG4 EV": {
        "canonical_family": "MG4 EV",
        "track": TRACK_ID,
        "assignee": ASSIGNEE,
        "ledger_make": "MG4",
        "canonical_make": "MG",
        "make_slug": "mg",
        "naive_ledger_model_slug": "ev",
        "canonical_model_slug": "mg4-ev-urban",
        "alias_model_slugs": (
            "mg4-ev-urban",
            "mg4-ev",
            "mg4",
        ),
        "config_id_prefixes": (
            "mg.mg4-ev-urban.",
            "mg.mg4-ev.",
            "mg.mg4.",
        ),
        "mismatch_reason": (
            "Splitting 'MG4 EV' on first whitespace in consolidate_vehicle_inventory.py "
            "treated 'MG4' as the make (make_slug='mg4', model_slug='ev'), whereas "
            "all MG4 configurations are stored under make='MG' (make_slug='mg') and "
            "model_slug='mg4-ev-urban'."
        ),
    },
    "MGS5 EV": {
        "canonical_family": "MGS5 EV",
        "track": TRACK_ID,
        "assignee": ASSIGNEE,
        "ledger_make": "MGS5",
        "canonical_make": "MG",
        "make_slug": "mg",
        "naive_ledger_model_slug": "ev",
        "canonical_model_slug": "mgs5-ev",
        "alias_model_slugs": (
            "mgs5-ev",
            "mgs5",
        ),
        "config_id_prefixes": (
            "mg.mgs5-ev.",
            "mg.mgs5.",
        ),
        "mismatch_reason": (
            "Splitting 'MGS5 EV' on first whitespace in consolidate_vehicle_inventory.py "
            "treated 'MGS5' as the make (make_slug='mgs5', model_slug='ev'), whereas "
            "all MGS5 EV configurations are stored under make='MG' (make_slug='mg') "
            "and model_slug='mgs5-ev'."
        ),
    },
    "OMODA 5": {
        "canonical_family": "OMODA 5",
        "track": TRACK_ID,
        "assignee": ASSIGNEE,
        "ledger_make": "OMODA",
        "canonical_make": "OMODA",
        "make_slug": "omoda",
        "naive_ledger_model_slug": "5",
        "canonical_model_slug": "5-hybrid-shs",
        "alias_model_slugs": (
            "5-hybrid-shs",
            "5-hybrid-shs-comfort-premium",
            "5-ev",
            "5",
        ),
        "config_id_prefixes": (
            "omoda.5-hybrid-shs.",
            "omoda.5-hybrid-shs-comfort-premium.",
            "omoda.5-ev.",
            "omoda.5.",
        ),
        "mismatch_reason": (
            "Ledger family 'OMODA 5' slugifies to model_slug '5', whereas ingested "
            "NEXUS #193/#195 records use '5 Hybrid SHS' ('5-hybrid-shs') and "
            "'5 Hybrid SHS (Comfort / Premium)' ('5-hybrid-shs-comfort-premium')."
        ),
    },
    "OMODA 7": {
        "canonical_family": "OMODA 7",
        "track": TRACK_ID,
        "assignee": ASSIGNEE,
        "ledger_make": "OMODA",
        "canonical_make": "OMODA",
        "make_slug": "omoda",
        "naive_ledger_model_slug": "7",
        "canonical_model_slug": "7-plug-in-hybrid-shs",
        "alias_model_slugs": (
            "7-plug-in-hybrid-shs",
            "7-phev",
            "7-phev-4x2",
            "7",
        ),
        "config_id_prefixes": (
            "omoda.7-plug-in-hybrid-shs.",
            "omoda.7-phev.",
            "omoda.7-phev-4x2.",
            "omoda.7.",
        ),
        "mismatch_reason": (
            "Ledger family 'OMODA 7' slugifies to model_slug '7', whereas "
            "MODEL_ALIASES and NEXUS #193/#299 normalize OMODA 7 to "
            "model_slug '7-plug-in-hybrid-shs'."
        ),
    },
    "OMODA 9": {
        "canonical_family": "OMODA 9",
        "track": TRACK_ID,
        "assignee": ASSIGNEE,
        "ledger_make": "OMODA",
        "canonical_make": "OMODA",
        "make_slug": "omoda",
        "naive_ledger_model_slug": "9",
        "canonical_model_slug": "9-plug-in-hybrid-shs-awd",
        "alias_model_slugs": (
            "9-plug-in-hybrid-shs-awd",
            "9-phev",
            "9",
        ),
        "config_id_prefixes": (
            "omoda.9-plug-in-hybrid-shs-awd.",
            "omoda.9-phev.",
            "omoda.9.",
        ),
        "mismatch_reason": (
            "Ledger family 'OMODA 9' slugifies to model_slug '9', whereas "
            "MODEL_ALIASES and NEXUS #193/#299 normalize OMODA 9 to "
            "model_slug '9-plug-in-hybrid-shs-awd'."
        ),
    },
}

# Precomputed O(1) lookup from (make_slug, alias_model_slug) -> canonical_family
CANONICAL_FAMILY_BY_MAKE_MODEL_SLUG: dict[tuple[str, str], str] = {
    (rule["make_slug"], alias_slug): canonical_family
    for canonical_family, rule in ALIAS_FAMILY_RULES.items()
    for alias_slug in rule["alias_model_slugs"]
}


def canonical_family_for_config(cfg: dict[str, Any] | str) -> str | None:
    """Map an inventory configuration dict (or config_id string) to its canonical
    FIRST100 family if it matches one of the 12 OC-ALIAS-RECON rules.

    Enforces strict make and model-slug boundaries so cross-make or sibling-model
    configurations (e.g. `byd.seal-6-dm-i-touring.*`, `ford.e-tourneo-custom*`,
    `jaecoo.7.*`, `mg.hs*` vs `mg.mg4*`) never produce false positives.
    """
    if isinstance(cfg, str):
        cid = cfg.strip().lower()
        parts = cid.split(".")
        if len(parts) < 2:
            return None
        cid_make, cid_model = parts[0], parts[1]
        fam = CANONICAL_FAMILY_BY_MAKE_MODEL_SLUG.get((cid_make, cid_model))
        if fam is None:
            return None
        rule = ALIAS_FAMILY_RULES[fam]
        if any(cid.startswith(pfx) for pfx in rule["config_id_prefixes"]):
            return fam
        return None

    if not isinstance(cfg, dict):
        return None

    cid = str(cfg.get("config_id") or "").strip().lower()
    parts = cid.split(".") if cid else []
    cid_make = parts[0] if len(parts) >= 2 else None
    cid_model = parts[1] if len(parts) >= 2 else None

    raw_make_slug = str(cfg.get("make_slug") or "").strip().lower() or None
    raw_make = str(cfg.get("make") or "").strip().lower() or None
    raw_model_slug = str(cfg.get("model_slug") or "").strip().lower() or None

    # Determine candidate make_slug and verify all present make indicators agree
    make_candidates = {m for m in (cid_make, raw_make_slug, raw_make) if m}
    if len(make_candidates) != 1:
        return None
    make_slug = next(iter(make_candidates))

    # Determine candidate model_slug and verify all present model indicators agree on the same family
    model_candidates = [m for m in (cid_model, raw_model_slug) if m]
    if not model_candidates:
        return None

    resolved_families = {
        CANONICAL_FAMILY_BY_MAKE_MODEL_SLUG.get((make_slug, m_slug))
        for m_slug in model_candidates
    }
    if None in resolved_families or len(resolved_families) != 1:
        return None

    canonical_family = next(iter(resolved_families))
    assert canonical_family is not None
    rule = ALIAS_FAMILY_RULES[canonical_family]

    if cid and not any(cid.startswith(pfx) for pfx in rule["config_id_prefixes"]):
        return None

    return canonical_family


def _summarize_matched_config(cfg: dict[str, Any]) -> dict[str, Any]:
    market_obs = cfg.get("market_observations") or []
    at_prices = sorted(
        {
            float(m["price_value"])
            for m in market_obs
            if (m.get("market") or "").upper() == "AT"
            and isinstance(m.get("price_value"), (int, float))
        }
    )
    return {
        "config_id": cfg["config_id"],
        "make": cfg.get("make"),
        "make_slug": cfg.get("make_slug"),
        "model": cfg.get("model"),
        "model_slug": cfg.get("model_slug"),
        "variant": cfg.get("variant"),
        "trim": cfg.get("trim"),
        "powertrain": cfg.get("powertrain"),
        "drivetrain": cfg.get("drivetrain"),
        "completeness_score": cfg.get("completeness_score"),
        "has_market_observation": bool(market_obs),
        "at_prices_eur": at_prices,
        "identifier_count": len(cfg.get("identifiers") or []),
        "provenance": list(cfg.get("provenance") or []),
    }


def reconcile_first100_family_aliases(
    configurations: list[dict[str, Any]],
    family_gaps: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Deterministically reconcile the 12 OC-ALIAS-RECON FIRST100 families against
    actual configurations present in `configurations`.

    Never fabricates configurations. Any target family with 0 verified matches in
    `configurations` is reported with `reconciled_configs: []` and
    `status: "UNPOPULATED_KEEP_GAP"`.
    """
    matched_by_family: dict[str, list[dict[str, Any]]] = {
        fam: [] for fam in ALIAS_FAMILY_RULES
    }
    config_to_family: dict[str, str] = {}

    for cfg in configurations:
        if not isinstance(cfg, dict) or not cfg.get("config_id"):
            continue
        fam = canonical_family_for_config(cfg)
        if fam is not None and fam in matched_by_family:
            matched_by_family[fam].append(cfg)
            config_to_family[str(cfg["config_id"])] = fam

    gap_lookup: dict[str, dict[str, Any]] = {}
    if family_gaps is not None:
        for g in family_gaps:
            if isinstance(g, dict) and g.get("canonical_family"):
                gap_lookup[str(g["canonical_family"])] = g

    families_report: list[dict[str, Any]] = []
    by_family: dict[str, dict[str, Any]] = {}
    resolved_family_names: list[str] = []
    unpopulated_family_names: list[str] = []

    for canonical_family in sorted(ALIAS_FAMILY_RULES.keys()):
        rule = ALIAS_FAMILY_RULES[canonical_family]
        matched_cfgs = sorted(
            matched_by_family[canonical_family],
            key=lambda c: str(c.get("config_id") or ""),
        )
        # Deduplicate by config_id while preserving deterministic order
        seen_cids: set[str] = set()
        unique_cfgs: list[dict[str, Any]] = []
        for c in matched_cfgs:
            cid = str(c["config_id"])
            if cid not in seen_cids:
                seen_cids.add(cid)
                unique_cfgs.append(c)

        reconciled_cids = [str(c["config_id"]) for c in unique_cfgs]
        if reconciled_cids:
            status = STATUS_RESOLVED
            resolved_family_names.append(canonical_family)
        else:
            status = STATUS_UNPOPULATED
            unpopulated_family_names.append(canonical_family)

        gap_meta = gap_lookup.get(canonical_family)
        entry = {
            "canonical_family": canonical_family,
            "track": rule["track"],
            "assignee": rule["assignee"],
            "status": status,
            "ledger_make": rule["ledger_make"],
            "canonical_make": rule["canonical_make"],
            "make_slug": rule["make_slug"],
            "naive_ledger_model_slug": rule["naive_ledger_model_slug"],
            "canonical_model_slug": rule["canonical_model_slug"],
            "alias_model_slugs": list(rule["alias_model_slugs"]),
            "config_id_prefixes": list(rule["config_id_prefixes"]),
            "reconciled_configs_count": len(reconciled_cids),
            "reconciled_configs": reconciled_cids,
            "reconciled_config_details": [
                _summarize_matched_config(c) for c in unique_cfgs
            ],
            "present_in_family_gaps": canonical_family in gap_lookup,
            "ledger_status": gap_meta.get("ledger_status") if gap_meta else None,
            "ledger_source_count": gap_meta.get("source_count") if gap_meta else None,
            "missing_mandatory_fields": (
                list(gap_meta.get("missing_mandatory_fields") or [])
                if gap_meta
                else []
            ),
            "mismatch_reason": rule["mismatch_reason"],
        }
        families_report.append(entry)
        by_family[canonical_family] = entry

    resolved_set = set(resolved_family_names)
    remaining_family_gaps: list[dict[str, Any]] = []
    resolved_family_gaps: list[dict[str, Any]] = []
    if family_gaps is not None:
        for g in family_gaps:
            cfam = str(g.get("canonical_family") or "")
            if cfam in resolved_set:
                resolved_family_gaps.append(dict(g))
            else:
                remaining_family_gaps.append(dict(g))

    total_reconciled_configs = sum(
        entry["reconciled_configs_count"] for entry in families_report
    )

    return {
        "schema_version": 1,
        "track": TRACK_ID,
        "assignee": ASSIGNEE,
        "total_target_families": len(ALIAS_FAMILY_RULES),
        "resolved_families_count": len(resolved_family_names),
        "unpopulated_families_count": len(unpopulated_family_names),
        "total_reconciled_configs": total_reconciled_configs,
        "input_configurations_count": len(configurations),
        "input_family_gaps_count": len(family_gaps) if family_gaps is not None else 0,
        "resolved_family_gaps_count": len(resolved_family_gaps),
        "remaining_family_gaps_count": len(remaining_family_gaps),
        "resolved_family_names": resolved_family_names,
        "unpopulated_family_names": unpopulated_family_names,
        "families": families_report,
        "by_family": by_family,
        "config_to_canonical_family": dict(sorted(config_to_family.items())),
        "resolved_family_gaps": resolved_family_gaps,
        "remaining_family_gaps": remaining_family_gaps,
    }


def render_alias_reconciliation_markdown(report: dict[str, Any]) -> str:
    """Render a deterministic Markdown report from the reconciliation payload."""
    lines = [
        "# FIRST100 Family Alias Reconciliation Report (`OC-ALIAS-RECON`)",
        "",
        f"- **Generated At**: `{report.get('generated_at', '2026-12-07')}`",
        f"- **Track**: `{report['track']}` ({report['assignee']})",
        f"- **Target Families Evaluated**: **{report['total_target_families']}**",
        f"- **Resolved via Verified Alias (`{STATUS_RESOLVED}`)**: **{report['resolved_families_count']}** families (**{report['total_reconciled_configs']}** concrete configurations)",
        f"- **Unpopulated (`{STATUS_UNPOPULATED}`)**: **{report['unpopulated_families_count']}** families",
        f"- **Inventory Family Gaps Before / After Alias Reconciliation**: **{report['input_family_gaps_count']}** -> **{report['remaining_family_gaps_count']}**",
        "",
        "## 1. Per-Family Alias Reconciliation Matrix",
        "",
        "| Canonical Family | Ledger Make -> Canonical Make | Naive Slug -> Canonical Model Slug | Status | Matched Configs | Reconciled `config_id`s |",
        "|---|---|---|---|---:|---|",
    ]
    for entry in report["families"]:
        cids_str = (
            ", ".join(f"`{cid}`" for cid in entry["reconciled_configs"])
            if entry["reconciled_configs"]
            else "_None_"
        )
        lines.append(
            f"| **{entry['canonical_family']}** | `{entry['ledger_make']}` -> `{entry['canonical_make']}` (`{entry['make_slug']}`) | "
            f"`{entry['naive_ledger_model_slug']}` -> `{entry['canonical_model_slug']}` | `{entry['status']}` | "
            f"{entry['reconciled_configs_count']} | {cids_str} |"
        )

    lines.extend(
        [
            "",
            "## 2. Reconciled Configuration Evidence Details",
            "",
            "| Canonical Family | `config_id` | Make | Model | Variant | Powertrain | Completeness | AT Price (EUR) | Identifiers | Provenance |",
            "|---|---|---|---|---|---|---:|---|---:|---|",
        ]
    )
    for entry in report["families"]:
        for cfg in entry["reconciled_config_details"]:
            prices = (
                ", ".join(f"{p:.2f}" for p in cfg["at_prices_eur"])
                if cfg["at_prices_eur"]
                else "—"
            )
            prov = ", ".join(f"`{p}`" for p in cfg["provenance"]) if cfg["provenance"] else "—"
            lines.append(
                f"| {entry['canonical_family']} | `{cfg['config_id']}` | {cfg['make']} | {cfg['model']} | "
                f"{cfg['variant'] or '—'} | {cfg['powertrain'] or '—'} | {cfg['completeness_score']} | "
                f"{prices} | {cfg['identifier_count']} | {prov} |"
            )

    lines.extend(
        [
            "",
            "## 3. Root-Cause Diagnosis per Family",
            "",
        ]
    )
    for entry in report["families"]:
        lines.append(f"- **{entry['canonical_family']}** (`{entry['status']}`): {entry['mismatch_reason']}")

    return "\n".join(lines) + "\n"


def build_alias_reconciliation_report(
    inventory_path: Path | str = DEFAULT_INVENTORY_PATH,
    assignments_path: Path | str = DEFAULT_ASSIGNMENTS_PATH,
    out_json_path: Path | str | None = DEFAULT_OUT_JSON,
    out_md_path: Path | str | None = DEFAULT_OUT_MD,
    write_files: bool = True,
) -> dict[str, Any]:
    """Load the consolidated vehicle inventory (and optional 41-gap assignment manifest),
    run deterministic alias reconciliation, and write JSON + Markdown reports.
    """
    inv_file = Path(inventory_path)
    inventory = json.loads(inv_file.read_text(encoding="utf-8"))
    configurations = inventory.get("configurations") or []
    family_gaps = inventory.get("family_gaps") or []

    assignments_verified = False
    assigned_families: list[str] = []
    if assignments_path and Path(assignments_path).exists():
        assignments_data = json.loads(Path(assignments_path).read_text(encoding="utf-8"))
        oc_rows = [
            row
            for row in (assignments_data.get("assignments") or [])
            if row.get("track") == TRACK_ID or row.get("assignee") == ASSIGNEE
        ]
        assigned_families = sorted(str(r["canonical_family"]) for r in oc_rows)
        assignments_verified = assigned_families == sorted(ALIAS_FAMILY_RULES.keys())

    reconciled = reconcile_first100_family_aliases(configurations, family_gaps)
    report: dict[str, Any] = {
        "schema_version": reconciled["schema_version"],
        "generated_at": str(inventory.get("generated_at") or "2026-12-07"),
        "track": reconciled["track"],
        "assignee": reconciled["assignee"],
        "assignments_manifest_verified": assignments_verified,
        "assigned_families": assigned_families or sorted(ALIAS_FAMILY_RULES.keys()),
        "total_target_families": reconciled["total_target_families"],
        "resolved_families_count": reconciled["resolved_families_count"],
        "unpopulated_families_count": reconciled["unpopulated_families_count"],
        "total_reconciled_configs": reconciled["total_reconciled_configs"],
        "input_configurations_count": reconciled["input_configurations_count"],
        "input_family_gaps_count": reconciled["input_family_gaps_count"],
        "resolved_family_gaps_count": reconciled["resolved_family_gaps_count"],
        "remaining_family_gaps_count": reconciled["remaining_family_gaps_count"],
        "resolved_family_names": reconciled["resolved_family_names"],
        "unpopulated_family_names": reconciled["unpopulated_family_names"],
        "families": reconciled["families"],
        "by_family": reconciled["by_family"],
        "config_to_canonical_family": reconciled["config_to_canonical_family"],
        "resolved_family_gaps": reconciled["resolved_family_gaps"],
        "remaining_family_gaps": reconciled["remaining_family_gaps"],
    }

    if write_files:
        if out_json_path is not None:
            out_j = Path(out_json_path)
            out_j.parent.mkdir(parents=True, exist_ok=True)
            out_j.write_text(
                json.dumps(report, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
        if out_md_path is not None:
            out_m = Path(out_md_path)
            out_m.parent.mkdir(parents=True, exist_ok=True)
            out_m.write_text(
                render_alias_reconciliation_markdown(report),
                encoding="utf-8",
            )

    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Reconcile FIRST100 OC-ALIAS-RECON family aliases against consolidated inventory."
    )
    parser.add_argument(
        "--inventory",
        type=Path,
        default=DEFAULT_INVENTORY_PATH,
        help="Path to consolidated_vehicle_inventory.json",
    )
    parser.add_argument(
        "--assignments",
        type=Path,
        default=DEFAULT_ASSIGNMENTS_PATH,
        help="Path to first100_missing_41_assignments.json",
    )
    parser.add_argument(
        "--out-json",
        type=Path,
        default=DEFAULT_OUT_JSON,
        help="Output JSON report path",
    )
    parser.add_argument(
        "--out-md",
        type=Path,
        default=DEFAULT_OUT_MD,
        help="Output Markdown report path",
    )
    args = parser.parse_args(argv)

    report = build_alias_reconciliation_report(
        inventory_path=args.inventory,
        assignments_path=args.assignments,
        out_json_path=args.out_json,
        out_md_path=args.out_md,
        write_files=True,
    )
    print(
        f"OC-ALIAS-RECON: evaluated {report['total_target_families']} families -> "
        f"{report['resolved_families_count']} RESOLVED_VIA_ALIAS "
        f"({report['total_reconciled_configs']} configs), "
        f"{report['unpopulated_families_count']} UNPOPULATED_KEEP_GAP; "
        f"family gaps {report['input_family_gaps_count']} -> {report['remaining_family_gaps_count']}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
