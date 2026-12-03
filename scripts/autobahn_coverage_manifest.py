"""Offline read-only AUTOBAHN EU Top-100 coverage manifest & gap-tracker engine.

Inspects committed ``catalog/variants/*.json`` read-only against
``data/autobahn/eu_top100_manifest.json`` and emits measurable baseline KPIs,
stale inverted-mass detection, field-gap breakdowns, and strict segregation
counting so unverified research files can never inflate accepted coverage.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
from typing import Any
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CATALOG_DIR = ROOT / "catalog" / "variants"
DEFAULT_MANIFEST = ROOT / "data" / "autobahn" / "eu_top100_manifest.json"

_MAKE_ALIASES: dict[str, str] = {
    "vw": "volkswagen",
    "škoda": "skoda",
    "citroën": "citroen",
}


class CoverageManifestError(ValueError):
    """Fail-closed error for invalid manifest, input, or protected output path."""


def _norm_token(value: Any) -> str:
    text = unicodedata.normalize("NFKD", str(value or ""))
    ascii_text = "".join(ch for ch in text if not unicodedata.combining(ch))
    cleaned = re.sub(r"[^a-z0-9]+", " ", ascii_text.lower()).strip()
    return _MAKE_ALIASES.get(cleaned, cleaned)


def guard_report_output_path(path: Path, *, root: Path = ROOT) -> Path:
    """Prevent writing reports or scratch artifacts inside catalog/ or staging/."""
    if path.exists() and path.is_symlink():
        raise CoverageManifestError(f"Refusing symlink report path: {path}")
    resolved = path.resolve()
    for protected in ("catalog", "staging"):
        base = (root / protected).resolve()
        if resolved == base or base in resolved.parents:
            raise CoverageManifestError(f"Refusing write inside protected directory: {protected}/")
    return resolved


def _is_stale_inverted_mass(record: dict[str, Any], is_eea: bool) -> bool:
    dims = record.get("dimensions") or {}
    own_w = dims.get("own_weight_kg")
    max_w = dims.get("max_permissible_mass_kg")
    mro_w = dims.get("mass_in_running_order_kg")
    if isinstance(own_w, (int, float)) and isinstance(max_w, (int, float)) and max_w < own_w:
        return True
    if is_eea and (own_w is not None or max_w is not None) and mro_w is None:
        return True
    return False


def _has_dated_at_de_price(record: dict[str, Any]) -> bool:
    for offer in record.get("offers") or []:
        if not isinstance(offer, dict):
            continue
        market = str(offer.get("country") or offer.get("market") or "").upper()
        has_date = bool(offer.get("price_date") or record.get("price_source_date"))
        has_price = offer.get("list_price_minor") is not None or offer.get("purchase_price_excl_vat_eur") is not None
        if market in ("AT", "DE") and has_date and has_price:
            return True
    pv = record.get("price_verification") or {}
    if str(pv.get("market") or "").upper() in ("AT", "DE") and pv.get("price_date") and pv.get("purchase_price_excl_vat_eur"):
        return True
    return False


def _count_unverified_research(research_paths: list[Path]) -> int:
    count = 0
    for path in research_paths:
        if path.exists() and path.is_symlink():
            raise CoverageManifestError(f"Refusing symlink research path: {path}")
        if not path.is_file():
            raise CoverageManifestError(f"Research candidate file not found: {path}")
        payload = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(payload, list):
            count += len(payload)
        elif isinstance(payload, dict) and isinstance(payload.get("records"), list):
            count += len(payload["records"])
        elif isinstance(payload, dict):
            count += 1
        else:
            raise CoverageManifestError(f"Unsupported research candidate format in {path}")
    return count


def compute_coverage_manifest_report(
    *,
    catalog_dir: Path = DEFAULT_CATALOG_DIR,
    manifest_path: Path = DEFAULT_MANIFEST,
    unverified_research_files: list[Path] | None = None,
) -> dict[str, Any]:
    """Read catalog + manifest and compute exact AUTOBAHN coverage & gap metrics."""
    if not catalog_dir.is_dir():
        raise CoverageManifestError(f"Catalog directory not found: {catalog_dir}")
    if not manifest_path.is_file():
        raise CoverageManifestError(f"Manifest file not found: {manifest_path}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    priority_families = manifest.get("priority_families") or []
    target_families = int(manifest.get("target_families") or 0)
    target_configs = int(manifest.get("target_configurations") or 0)
    unranked_slots = int(manifest.get("unranked_slots_remaining") or 0)
    if len(priority_families) + unranked_slots != target_families:
        raise CoverageManifestError(
            "Manifest consistency failure: len(priority_families) + unranked_slots_remaining != target_families"
        )

    files = sorted(catalog_dir.glob("*.json"))
    eea_count = 0
    curated_count = 0
    tco_ready_count = 0
    gate_passed_count = 0
    stale_inverted_mass_count = 0

    unique_make_models: set[tuple[str, str]] = set()
    family_hits: dict[str, int] = {f["family_id"]: 0 for f in priority_families}
    missing_fields = {
        "identity_model": 0,
        "own_weight_kg": 0,
        "max_permissible_mass_kg": 0,
        "electric_motor_continuous_power_w_bev_phev": 0,
        "dated_at_de_price": 0,
    }

    for path in files:
        record = json.loads(path.read_text(encoding="utf-8"))
        is_eea = path.name.startswith("eea-")
        if is_eea:
            eea_count += 1
        else:
            curated_count += 1

        if bool(record.get("tco_ready")):
            tco_ready_count += 1
        if bool((record.get("gate") or {}).get("passed")):
            gate_passed_count += 1
        if _is_stale_inverted_mass(record, is_eea):
            stale_inverted_mass_count += 1

        ident = record.get("identity") or {}
        make_norm = _norm_token(ident.get("make"))
        model_norm = _norm_token(ident.get("model"))
        powertrain = _norm_token(ident.get("powertrain"))
        dims = record.get("dimensions") or {}
        perf = record.get("performance") or {}

        if not model_norm:
            missing_fields["identity_model"] += 1
        else:
            unique_make_models.add((make_norm, model_norm))

        if dims.get("own_weight_kg") is None:
            missing_fields["own_weight_kg"] += 1
        if dims.get("max_permissible_mass_kg") is None:
            missing_fields["max_permissible_mass_kg"] += 1
        if powertrain in ("bev", "phev") and perf.get("electric_motor_continuous_power_w") is None:
            missing_fields["electric_motor_continuous_power_w_bev_phev"] += 1
        if not _has_dated_at_de_price(record):
            missing_fields["dated_at_de_price"] += 1

        if make_norm and model_norm:
            for fam in priority_families:
                if _norm_token(fam["make"]) != make_norm:
                    continue
                aliases = {_norm_token(a) for a in ([fam["model"]] + list(fam.get("aliases") or []))}
                if model_norm in aliases:
                    family_hits[fam["family_id"]] += 1

    covered_ids = sorted(fid for fid, hits in family_hits.items() if hits > 0)
    missing_ids = sorted(fid for fid, hits in family_hits.items() if hits == 0)
    total = len(files)
    excluded_unverified = _count_unverified_research(unverified_research_files or [])

    report: dict[str, Any] = {
        "manifest_id": manifest["manifest_id"],
        "ranking_status": manifest["ranking_status"],
        "metrics": {
            "committed_variants_total": total,
            "eea_derived_count": eea_count,
            "curated_count": curated_count,
            "tco_ready_count": tco_ready_count,
            "tco_ready_pct": round((100.0 * tco_ready_count / total), 2) if total else 0.0,
            "gate_passed_count": gate_passed_count,
            "stale_inverted_mass_count": stale_inverted_mass_count,
            "unique_make_model_count": len(unique_make_models),
            "target_families": target_families,
            "priority_families_defined": len(priority_families),
            "priority_families_covered": len(covered_ids),
            "priority_families_missing_count": len(missing_ids),
            "target_configurations": target_configs,
            "configs_to_target_gap": max(0, target_configs - total),
            "unverified_research_excluded_count": excluded_unverified,
        },
        "priority_families_covered_ids": covered_ids,
        "priority_families_missing_ids": missing_ids,
        "missing_field_breakdown": missing_fields,
    }
    canonical = json.dumps(report, sort_keys=True, ensure_ascii=False).encode("utf-8")
    report["report_sha256"] = hashlib.sha256(canonical).hexdigest()
    return report


def render_markdown_summary(report: dict[str, Any]) -> str:
    m = report["metrics"]
    lines = [
        f"## AUTOBAHN Coverage Report (`{report['manifest_id']}`)",
        "",
        f"- Ranking status: `{report['ranking_status']}`",
        f"- Committed variants: **{m['committed_variants_total']}** (`{m['eea_derived_count']}` EEA + `{m['curated_count']}` curated)",
        f"- `tco_ready`: **{m['tco_ready_count']} / {m['committed_variants_total']}** ({m['tco_ready_pct']}%)",
        f"- Stale inverted-mass records: **{m['stale_inverted_mass_count']}** (gate.passed={m['gate_passed_count']})",
        f"- Unique make/models: **{m['unique_make_model_count']}** | Priority Tier-1 covered: **{m['priority_families_covered']} / {m['priority_families_defined']}**",
        f"- Config gap to target {m['target_configurations']}: **{m['configs_to_target_gap']}**",
        f"- Unverified research excluded (never counted): **{m['unverified_research_excluded_count']}**",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog-dir", type=Path, default=DEFAULT_CATALOG_DIR)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--unverified-research", type=Path, nargs="*", default=[])
    parser.add_argument("--out", type=Path, default=None, help="Optional JSON report output path")
    parser.add_argument("--markdown", type=Path, default=None, help="Optional Markdown summary output path")
    args = parser.parse_args(argv)

    report = compute_coverage_manifest_report(
        catalog_dir=args.catalog_dir,
        manifest_path=args.manifest,
        unverified_research_files=list(args.unverified_research),
    )
    if args.out is not None:
        out_path = guard_report_output_path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    if args.markdown is not None:
        md_path = guard_report_output_path(args.markdown)
        md_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.write_text(render_markdown_summary(report), encoding="utf-8")
    if args.out is None and args.markdown is None:
        print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
