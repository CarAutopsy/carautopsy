"""Offline BEV research projection over CarAutopsy's existing inputs (#274)."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

try:
    from . import catalog_quality, eu_coverage_manifest, motor_atlas_normalizer
except ImportError:
    import catalog_quality
    import eu_coverage_manifest
    import motor_atlas_normalizer

ROOT = Path(__file__).resolve().parents[1]
EUROPE = "EU27+EFTA+UK"
EUROPE_MARKETS = set("""
    AD AL AT BA BE BG BY CH CY CZ DE DK EE ES FI FR GB GE GR HR HU IE IS IT KZ LI LT LU LV
    MC MD ME MK MT NL NO PL PT RO RS RU SE SI SK SM TR UA VA XK
""".split())
PUBLIC = "PUBLIC_ONLY"
BEV = {"bev", "electric", "battery-electric"}
FIELDS = {
    "availability": ("status",),
    "price": ("exact_list_price", "currency", "vat_basis", "effective_date"),
    "technical": ("wltp_range_km", "usable_battery_kwh", "peak_power_kw",
                  "continuous_power_kw", "mass_in_running_order_kg"),
    "tco": ("statutory_own_weight_kg", "grid_consumption_wh_km",
            "insurance", "maintenance", "depreciation"),
}
UNLOCK = {"source_expiry", "new_generation_or_edition", "conflict",
          "correction", "statutory_change"}
AVAILABILITY = {"current", "historical", "upcoming", "stock_only"}
OWNERS = {
    "S023": ("audi", "bmw", "citroen", "cupra", "dacia", "ds", "fiat", "ford",
             "mini", "opel", "peugeot", "polestar", "porsche", "renault", "skoda",
             "vauxhall", "volkswagen", "volvo"),
    "Z11": ("byd", "honda", "hyundai", "kia", "lexus", "lucid", "mazda", "mg",
            "nissan", "smart", "subaru", "tesla", "toyota", "xpeng"),
}


def digest(value):
    data = json.dumps(value, sort_keys=True, allow_nan=False, ensure_ascii=False,
                      separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def key(prefix, *parts):
    return f"{prefix}-{digest(parts)[:24]}"


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def pinned(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def iso_edition(value):
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def aliases_for(priority):
    aliases = defaultdict(set)
    for row in priority["priority_families"]:
        make = catalog_quality.slugify(row["make"])
        model = catalog_quality.slugify(row["model"])
        for alias in [row["model"], *row["aliases"]]:
            aliases[make, catalog_quality.slugify(alias)].add(model)
    return {pair: next(iter(matches)) for pair, matches in aliases.items() if len(matches) == 1}


def family_identity(make, model, aliases):
    make = catalog_quality.slugify(make)
    make = {"vw": "volkswagen"}.get(make, make)
    model = catalog_quality.slugify(model)
    return make, aliases.get((make, model), model)


def assignment(make):
    for code, brands in OWNERS.items():
        if make in brands:
            return code
    return "UNASSIGNED"


def catalog_observations(catalog_dir):
    for path, row in catalog_quality.load_catalog(catalog_dir):
        identity = row.get("identity", {})
        normalized = catalog_quality.normalize_identity(row, row["variant_id"])
        if normalized["powertrain"] not in BEV or identity.get("vehicle_class") != "M1":
            continue
        verified = ((row.get("gate") or {}).get("passed") is True
                    and eu_coverage_manifest._record_verified_spec(
                        row, catalog_quality.coverage(row, normalized), catalog_quality.confidence_tier(row),
                    ))
        yield {
            "source": "catalogue", "scope": PUBLIC, "receipt": row["variant_id"],
            "artifact_sha256": pinned(path), "content_sha256": digest(row),
            "make": normalized["make_slug"], "model": normalized["model_slug"],
            "generation": normalized["generation_slug"],
            "configuration": normalized["variant_slug"], "year": normalized["model_year_from"],
            "market": None, "edition": None,
            "fields": {name: row[name] for name in ("dimensions", "powertrain", "consumption", "pricing")
                       if name in row},
            "catalogue_duplicate": row.get("deduplication_role") == "duplicate",
            "catalogue_verified": verified,
            "catalogue_tco_ready": (verified and row.get("tco_ready") is True
                                    and eu_coverage_manifest._record_verified_price(row)),
        }


def motor_observations(path, payload):
    artifact = pinned(path)
    normalized, quarantined = [], []
    # Keep upstream ID collisions visible across receipts. Per-record A26
    # validation lets both colliding assertions survive the batch.
    for raw in payload:
        try:
            row = motor_atlas_normalizer.normalize_motor_atlas_payload(
                raw, artifact_sha256=artifact,
            )["observations"][0]
        except motor_atlas_normalizer.MotorAtlasNormalizerError:
            quarantined.append({"record_sha256": digest(raw), "reason": "A26_REJECTED"})
            continue
        identity = row["identity"]
        if identity["powertrain"] not in BEV:
            continue
        # A26 does not establish M1 eligibility or a manufacturer configuration ID.
        original = raw.get("identity") or raw.get("vehicle_identity") or {}
        if original.get("vehicle_class", raw.get("vehicle_class")) != "M1":
            quarantined.append({"record_sha256": row["canonical_record_sha256"], "reason": "M1_UNBOUND"})
            continue
        normalized.append({
            "source": "motor-atlas", "scope": "RESEARCH_ONLY_UNVERIFIED",
            "receipt": row["observation_id"], "artifact_sha256": artifact,
            "content_sha256": row["canonical_content_sha256"],
            "make": identity["make"], "model": identity["model"],
            "generation": identity["generation"], "configuration": None,
            "year": identity["model_year"], "market": row["market"],
            "edition": row["dates"]["price_date"], "fields": row["observations"],
            "source_record_sha256": row["canonical_record_sha256"],
        })
    return normalized, quarantined


def projects(observations, aliases):
    families, configs, receipts = {}, {}, {}
    content, receipt_content = defaultdict(set), defaultdict(set)
    overlaps = Counter()
    for row in sorted(observations, key=digest):
        make, model = family_identity(row["make"], row["model"], aliases)
        if not make or not model:
            overlaps["unresolved_identity"] += 1
            continue
        family = key("family", make, model)
        families.setdefault(family, {"id": family, "make": make, "model": model,
                                     "research_assignment": assignment(make)})
        if model != catalog_quality.slugify(row["model"]):
            overlaps["alias"] += 1
        config = None
        if all(row.get(part) for part in ("generation", "configuration", "year")):
            config = key("configuration", family, row["generation"], row["configuration"], row["year"])
            if not row.get("catalogue_duplicate"):
                configs.setdefault(config, {"id": config, "family": family, "generation": row["generation"],
                                            "configuration": row["configuration"], "year": row["year"]})
        receipt = key("observation", row["source"], row["receipt"], row["artifact_sha256"],
                      row["content_sha256"])
        if receipt in receipts:
            overlaps["identical_receipt_replays"] += 1
        receipts[receipt] = {**row, "id": receipt, "family": family, "configuration_id": config}
        content[row["content_sha256"]].add(receipt)
        receipt_content[row["source"], row["receipt"]].add(row["content_sha256"])
    overlaps["exact_duplicate_observations"] = sum(len(rows) - 1 for rows in content.values())
    overlaps["receipt_id_collisions"] = sum(len(hashes) > 1 for hashes in receipt_content.values())
    overlaps["new_exact_configurations"] = len(configs)
    return families, configs, receipts, dict(overlaps)


def field_projection(register, configs, as_of):
    """Project a separately curated research review register, preserving every assertion.

    This is internal input from a reviewer. Provider payloads never enter this
    register through the catalogue, FIRST100 or A26 adapters.
    """
    assertions = {}
    slots = defaultdict(list)
    for row in register:
        if (row["configuration"] not in configs or row["field"] not in FIELDS.get(row["kind"], ())
                or row["market"] not in EUROPE_MARKETS
                or not isinstance(row["edition"], str) or not row["edition"].strip()
                or not re.fullmatch(r"[0-9a-f]{64}", row["source_sha256"])
                or row.get("scope") not in {PUBLIC, "PRIVATE", "LOCAL_ONLY"}):
            raise ValueError("invalid review register assertion")
        verify_review_value(row)
        for field in ("observed_on", "expires_on"):
            if row.get(field):
                if not iso_edition(row[field]):
                    raise ValueError("review register dates must be ISO calendar dates")
        if not row.get("observed_on"):
            raise ValueError("review register assertion requires observed_on")
        if row.get("expires_on") and row["expires_on"] <= row["observed_on"]:
            raise ValueError("review expiry must follow its observation")
        identifier = key("assertion", row)
        assertions[identifier] = {**row, "id": identifier}
        slot = tuple(row[name] for name in ("configuration", "market", "edition", "kind", "field"))
        if identifier not in slots[slot]:
            slots[slot].append(identifier)

    fields, history = [], []
    for slot, ids in sorted(slots.items()):
        by_id = {i: assertions[i] for i in ids}
        effective = {i: r for i, r in by_id.items() if date.fromisoformat(r["observed_on"]) <= as_of}
        if not effective:
            continue
        superseded = set()
        for identifier, row in sorted(effective.items()):
            prior = row.get("supersedes")
            if not prior:
                continue
            if (prior not in effective or row.get("reason") not in UNLOCK
                    or effective[prior]["observed_on"] >= row["observed_on"]
                    or not row.get("decision_ref") or row.get("review_status") != "COMPLETE"):
                raise ValueError("supersession must reference prior evidence in the same field scope")
            superseded.add(prior)
            history.append({"from": prior, "to": identifier, "reason": row["reason"],
                            "action": row.get("action", "assert")})
        remaining = list(effective.keys() - superseded)
        values = {digest(effective[i]["value"]) for i in remaining
                  if effective[i].get("action") != "reopen"}
        reviewed = [effective[i] for i in remaining if effective[i].get("decision_ref")
                    and effective[i].get("review_status") == "COMPLETE" and effective[i].get("action") != "reopen"]
        fresh = [r for r in reviewed if not r.get("expires_on") or as_of < date.fromisoformat(r["expires_on"])]
        if len(values) > 1:
            status = "CONFLICT"
        elif any(effective[i].get("action") == "reopen" for i in remaining):
            status = "REOPENED"
        elif fresh:
            status = "LOCKED"
        elif reviewed:
            status = "SOURCE_EXPIRED"
        else:
            status = "OPEN"
        fields.append({"configuration": slot[0], "market": slot[1], "edition": slot[2],
                       "kind": slot[3], "field": slot[4], "status": status,
                       "assertions": sorted(ids), "active_assertions": sorted(remaining)})
    return list(sorted(assertions.values(), key=lambda row: row["id"])), fields, history


def verify_review_value(row):
    value = row.get("value")
    field = row["field"]
    if row.get("action") == "reopen":
        if row.get("supersedes") and value is None:
            return
    elif row.get("action", "assert") == "assert":
        if field == "status":
            valid = isinstance(value, str) and value in AVAILABILITY
        elif field == "currency":
            valid = isinstance(value, str) and re.fullmatch(r"[A-Z]{3}", value)
        elif field == "effective_date":
            valid = isinstance(value, str) and iso_edition(value)
        elif field == "vat_basis":
            valid = value in ("inclusive", "exclusive")
        else:
            valid = type(value) in (int, float) and math.isfinite(value) and value >= 0
        if valid:
            return
    raise ValueError("invalid typed review value")


def ranking_projection(rows, families, as_of):
    periods = {"FY2025": ("2025-01-01", "2025-12-31"), "2026_YTD": None}
    ranks = defaultdict(list)
    for row in rows:
        period, rank = row["period"], row["rank"]
        if (period not in periods or row.get("region") != EUROPE or row.get("vehicle_class") != "M1"
                or row.get("powertrain") != "BEV" or row["family"] not in families
                or type(rank) is not int or rank not in range(1, 101)
                or not re.fullmatch(r"[0-9a-f]{64}", row["source_sha256"])
                or not row.get("decision_ref")):
            raise ValueError("ranking requires pinned, reviewed M1 BEV registration evidence")
        window = (row["start"], row["end"])
        if period == "2026_YTD":
            if (window[0] != "2026-01-01" or not row.get("common_period_confirmed")
                    or not date(2026, 1, 1) <= date.fromisoformat(window[1]) <= as_of
                    or not window[1].startswith("2026-")):
                raise ValueError("invalid common 2026 YTD ranking window")
            periods[period] = periods[period] or window
        if window != periods[period]:
            raise ValueError("inconsistent ranking periods")
        if row not in ranks[period, rank]:
            ranks[period, rank].append(row)
    out = {}
    for period, window in periods.items():
        family_ranks = Counter(r["family"] for (p, _), group in ranks.items() if p == period for r in group)
        slots = {rank: sorted(ranks[period, rank], key=digest) for rank in range(1, 101)}
        established = [rank for rank, group in slots.items()
                       if len({r["family"] for r in group}) == 1 and family_ranks[group[0]["family"]] == len(group)]
        out[period] = {"window": window, "established": established,
                       "outstanding": sorted(set(slots) - set(established)), "evidence": slots}
    return out


def public_manifest(public_families, public_configs, reviewed_fields):
    """Public baseline only. Reviewed edition labels and source details stay internal."""
    grouped = defaultdict(list)
    for config in public_configs.values():
        grouped[config["family"]].append(config["id"])
    markets = defaultdict(set)
    for row in reviewed_fields:
        markets[row["configuration"]].add(row["market"])
    scoped = defaultdict(list)
    for row in reviewed_fields:
        scoped[row["configuration"], row["market"], row["edition"]].append(row)
    return [
        {"make": row["make"], "model": row["model"], "owner": row["research_assignment"],
         "scope_discovery": not grouped[identifier] or any(not markets[c] for c in grouped[identifier]),
         "market_gaps": [
             {"configuration": config, "market": market, "edition_date": edition,
              "field": field}
             for config, market, edition, field in sorted({
             (config, market, edition, f"{kind}.{field}")
             for (config, market, edition), fields in scoped.items() if config in grouped[identifier]
             for kind, names in FIELDS.items() for field in names
             if not any((f["kind"], f["field"], f["status"]) == (kind, field, "LOCKED") for f in fields)
         })]}
        for identifier, row in sorted(public_families.items())
    ]


def first100_links(ledger, families):
    labels = {f"{r['make']}-{r['model']}": i for i, r in families.items()}
    links = []
    for row in ledger["families"]:
        label = catalog_quality.slugify(row["canonical_family"])
        if label.startswith("vw-"):
            label = label.replace("vw-", "volkswagen-", 1)
        if label in labels:
            links.append({"family": labels[label], "first100_status": row["status"],
                          "references": [
                              {k: ref[k] for k in ("nexus_issue", "nexus_pr", "payload_sha256", "head", "scope")
                               if k in ref}
                              for ref in row["sources"]
                          ]})
    return links


def coverage(families, configs, receipts, links, fields, assertions, rankings, overlaps):
    complete = defaultdict(set)
    for row in fields:
        if row["status"] == "LOCKED":
            complete[row["configuration"], row["market"], row["edition"]].add((row["kind"], row["field"]))
    accepted_availability = {
        r["configuration"]
        for r in fields if (r["kind"], r["field"], r["status"]) == ("availability", "status", "LOCKED")
        for i in r["active_assertions"] if assertions[i].get("value") == "current"
    }
    spec = {("technical", field) for field in FIELDS["technical"]}
    researched = {r["family"] for r in receipts.values() if r["source"] == "motor-atlas"}
    researched.update(configs[config]["family"] for config, _, _ in complete)
    outstanding = sum(len(names) for names in FIELDS.values())
    evaluated = {(r["configuration"], r["market"], r["edition"]) for r in fields}
    existing_ready = {
        flag: len({r["configuration_id"] for r in receipts.values()
                   if r["source"] == "catalogue" and r["configuration_id"] in configs
                   and not r["catalogue_duplicate"] and r[flag]})
        for flag in ("catalogue_verified", "catalogue_tco_ready")
    }
    return {
        "top100_ranks_established": {period: len(row["established"]) for period, row in rankings.items()},
        "identified_bev_family_candidates": len(families),
        "observed_m1_bev_families": len({r["family"] for r in receipts.values()}),
        "families_linked_to_first100": len({link["family"] for link in links}),
        "researched_families": len(researched),
        "current_families_researched": len(researched & {configs[c]["family"] for c in accepted_availability}),
        "observed_exact_configurations": len(configs),
        "exact_configurations_researched": len({config for config, _, _ in complete}),
        "duplicate_observations_eliminated_from_count": overlaps["exact_duplicate_observations"],
        "configurations_with_complete_technical_evidence": len({
            config for (config, _, _), locked in complete.items() if spec <= locked
        }),
        "verified_configurations": existing_ready["catalogue_verified"],
        "tco_ready_configurations": existing_ready["catalogue_tco_ready"],
        "outstanding_fields_in_evaluated_scopes": sum(outstanding - len(complete[s]) for s in evaluated),
        "configurations_without_reviewed_scope": len(configs.keys() - {c for c, _, _ in complete}),
        "family_assignments": dict(Counter(row["research_assignment"] for row in families.values())),
    }


def build(root, as_of, review=None):
    review = review or {}
    research = root / "data/research"
    priority = root / "data/autobahn/eu_top100_manifest.json"
    priority_data = read(priority)
    aliases = aliases_for(priority_data)
    priority_inventory = research / "model_priority_inventory_20261129.json"
    legacy_path = research / "first100/first100_family_ledger_20261204.json"
    latest_path = research / "first100/first100_family_ledger_20261205.json"
    legacy, latest = read(legacy_path), read(latest_path)
    catalog = list(catalog_observations(root / "catalog/variants"))
    motor, batches = [], []
    for path in sorted(research.glob("motor_atlas_mistral_b*.json")):
        if not re.fullmatch(r"motor_atlas_mistral_b\d{3}_\d{8}\.json", path.name):
            continue
        rows = read(path)
        observations, quarantined = motor_observations(path, rows)
        motor.extend(observations)
        batches.append({"file": path.name, "sha256": pinned(path), "observations": len(rows),
                        "bound_m1_bev_observations": len(observations), "quarantine": quarantined})
    families, configs, receipts, overlaps = projects(catalog + motor, aliases)
    public_families, public_configs, _, _ = projects(catalog, aliases)
    seed = [(r["make"], r["model"]) for r in priority_data["priority_families"]
            if "bev" in r["expected_powertrains"]]
    seed.extend((r["brand"], r["model"]) for r in read(priority_inventory)["entries"]
                if r.get("powertrain") == "bev")
    for brand, label in seed:
        make, model = family_identity(brand, label, aliases)
        i = key("family", make, model)
        row = {"id": i, "make": make, "model": model, "research_assignment": assignment(make)}
        public_families.setdefault(i, row)
        families.setdefault(i, row)
    register = review.get("fields", [])
    assertions, fields, history = field_projection(register, configs, as_of)
    # A PUBLIC_ONLY correction can affect this view only when its predecessor
    # is also present in the public view. Never export private-dependent state.
    safe = {row["id"]: row for row in assertions if row["scope"] == PUBLIC
            and row["configuration"] in public_configs and iso_edition(row["edition"])}
    for row in sorted(safe.values(), key=lambda item: item["observed_on"]):
        if row.get("supersedes") and row["supersedes"] not in safe:
            del safe[row["id"]]
    _, public_fields, _ = field_projection(
        [{k: v for k, v in row.items() if k != "id"} for row in safe.values()], public_configs, as_of,
    )
    ranks = ranking_projection(review.get("rankings", []), families, as_of)
    links = first100_links(latest, families)
    groups = {kind: [row for row in fields if row["kind"] == kind] for kind in FIELDS}
    editions = defaultdict(set)
    for row in fields:
        editions[row["configuration"], row["market"]].add(row["edition"])
    overlaps["historical_or_distinct_editions"] = sum(len(edition) - 1 for edition in editions.values())
    overlaps["conflicting_field_scopes"] = sum(row["status"] == "CONFLICT" for row in fields)
    overlaps["field_enrichments"] = sum(max(0, len(row["active_assertions"]) - 1) for row in fields
                                        if row["status"] != "CONFLICT")
    return {
        "schema_version": 1,
        "as_of": as_of.isoformat(),
        "scope": {"class": "M1", "powertrain": "BEV", "ranking_region": EUROPE,
                  "availability_markets": sorted({row["market"] for row in groups["availability"]}),
                  "all_family_completeness_established": False},
        "inventory": {
            "catalogue_total": len(list((root / "catalog/variants").glob("*.json"))),
            "catalogue_m1_bev": len(catalog), "coverage_manifest_sha256": pinned(priority),
            "priority_inventory_sha256": pinned(priority_inventory),
            "first100": [{"ledger": row["ledger_id"], "sha256": pinned(path), "counts": row["counts"]}
                         for path, row in ((legacy_path, legacy), (latest_path, latest))],
            "first100_register_entries": len(latest["digestion_register"]),
            "first100_digestion_classes": dict(Counter(r["cls"] for r in latest["digestion_register"])),
            "first100_links": links, "motor_atlas_batches": batches,
        },
        "families": sorted(families.values(), key=lambda row: row["id"]),
        "configurations": sorted(configs.values(), key=lambda row: row["id"]),
        "observations": sorted(receipts.values(), key=lambda row: row["id"]),
        "assertions": assertions, "market_availability": groups["availability"],
        "market_price_editions": groups["price"], "technical_evidence": groups["technical"],
        "tco_component_evidence": groups["tco"], "rankings": ranks,
        "research_assignments": {"G18": "Gemini", "S023": "Qwen", "Z11": "Z.ai"},
        "conflicts_and_corrections": history + [row for row in fields if row["status"] == "CONFLICT"],
        "overlap": overlaps, "coverage": coverage(families, configs, receipts, links, fields,
                                                  {r["id"]: r for r in assertions}, ranks, overlaps),
        "public_gap_manifest": public_manifest(public_families, public_configs, public_fields),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", required=True, type=date.fromisoformat)
    parser.add_argument("--view", choices=("public-gaps", "coverage", "internal"), default="public-gaps")
    parser.add_argument("--review-register", type=Path, help="Local, operator-curated evidence input")
    args = parser.parse_args()
    report = build(ROOT, args.as_of, read(args.review_register) if args.review_register else None)
    output = {"public-gaps": "public_gap_manifest", "coverage": "coverage"}.get(args.view)
    print(json.dumps(report[output] if output else report, indent=2, ensure_ascii=True, sort_keys=True))


if __name__ == "__main__":
    main()
