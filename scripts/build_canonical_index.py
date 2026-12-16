#!/usr/bin/env python3
"""Deterministic exporter for the CarAutopsy canonical vehicle index.

``build`` is the unchanged v2.0 library path (#356) and refuses any other schema.
A v2.1 master is exported only by ``build_v21`` (public or internal mode), and
``build_selector_index`` writes the disposable selector database. The command
line accepts only a v2.1 master.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sqlite3
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from catalog_quality import confidence_tier  # noqa: E402
import index_db  # noqa: E402
import index_publish  # noqa: E402

# Same licences as PUBLIC_EXPORT_RIGHTS_ALLOWLIST in apps/web/ledger-data.mjs.
PUBLIC_RIGHTS = ("open", "attribution")
PUBLIC_LICENCES = ("CC BY 4.0", "CC BY 4.0 (EEA type-approval microdata)", "CC0 1.0", "DL_DE_BY_2_0")
MARKETS = ("AT", "DE")
# Engine path -> type. A value is exported only from the selected assertion.
FIELDS = {
    "dimensions.own_weight_kg": int, "dimensions.max_permissible_mass_kg": int,
    "performance.electric_motor_continuous_power_w": int, "performance.electric_motor_peak_power_w": int,
    "energy.consumption_wh_km.real_world": float, "energy.consumption_wh_km.wltp_combined": float,
    "energy.battery_usable_wh": int, "energy.battery_gross_wh": int, "emissions.co2_wltp_gpkm": float,
}
MANDATORY = ("dimensions.own_weight_kg", "dimensions.max_permissible_mass_kg",
             "performance.electric_motor_continuous_power_w", "energy.consumption_wh_km.real_world",
             "emissions.co2_wltp_gpkm")  # required by the CHRONOS adapter, also for a BEV
# A different measure never substitutes for these (names as in the CHRONOS gate).
BASIS = {"dimensions.own_weight_kg": "at_statutory_eigengewicht_kg",
         "performance.electric_motor_continuous_power_w": "homologated_30_min_w"}
# Stored evidence binding, passed through unchanged (names of the CHRONOS gate).
BINDING = ("artifact_ref", "artifact_sha256", "edition", "locator", "identity_sha256",
           "measurement_basis", "acceptance_receipt")


def _connect(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def _field_provenance(conn: sqlite3.Connection, ca_id: str) -> dict:
    rows = conn.execute(
        "SELECT field_name, status, source_url, source_date, confidence, market, limitation, value_text "
        "FROM field_provenance WHERE ca_id = ? ORDER BY field_name, source_url",
        (ca_id,),
    ).fetchall()
    result = {}
    for row in rows:
        result[row["field_name"]] = {
            "status": row["status"],
            "source_url": row["source_url"],
            "source_date": row["source_date"],
            "confidence": row["confidence"],
            "market": row["market"],
            "limitation": row["limitation"],
        }
    return result


def _offers(conn, ca_id):
    rows = conn.execute(
        "SELECT market, currency, list_price_gross_minor, list_price_net_minor, vat_rate, "
        "vat_basis, price_tier, valid_from, source_url, source_licence, availability, offer_label "
        "FROM market_offer WHERE ca_id = ? AND tco_ready = 1 "
        "ORDER BY market, offer_label, valid_from",
        (ca_id,),
    ).fetchall()
    result = []
    for row in rows:
        if row["price_tier"] == "unknown" or row["list_price_gross_minor"] is None:
            raise ValueError(
                f"{ca_id}: tco_ready offer has unknown price_tier or missing list_price_gross_minor"
            )
        result.append({
            "currency": row["currency"],
            "market": row["market"],
            "country": row["market"],
            "purchase_price_excl_vat_eur": (
                row["list_price_net_minor"] / 100 if row["list_price_net_minor"] is not None else None
            ),
            "list_price_minor": row["list_price_gross_minor"],
            "price_date": row["valid_from"],
            "price_as_of": row["valid_from"],
            "vat_basis": row["vat_basis"],
            "source_url": row["source_url"],
            "license": row["source_licence"],
            "uncertainty": row["price_tier"],
            "availability": row["availability"],
            "vat_rate": row["vat_rate"],
        })
    return result


def _variant(row: sqlite3.Row, offers: list[dict], provenance: dict) -> dict:
    first_offer = offers[0] if offers else None
    return {
        "schema_version": "1.0.0",
        "variant_id": row["ca_id"],
        # TODO: leave status as record_status until publication workflow is approved.
        "status": row["record_status"],
        "identity": {
            "make": row["make"],
            "make_slug": row["make_slug"],
            "model": row["model"],
            "model_slug": row["model_slug"],
            "generation": row["generation"],
            "generation_slug": row["generation_slug"],
            # TODO: leave variant_name as variant_slug until canonical label mapping is approved.
            "variant_name": row["variant_slug"],
            "variant_slug": row["variant_slug"],
            "trim": row["trim_label"],
            "model_year_from": int(row["prod_from"][:4]),
            "model_year_to": int(row["prod_to"][:4]) if row["prod_to"] else None,
            "production_from": row["prod_from"],
            "production_to": row["prod_to"],
            "production_span_status": row["prod_span_status"],
            "body_style": row["body_style"],
            "powertrain": row["powertrain"],
            "vehicle_class": row["vehicle_class"],
        },
        "performance": {
            "electric_motor_continuous_power_w": row["electric_motor_continuous_power_w"],
            "electric_motor_peak_power_w": row["electric_motor_peak_power_w"],
            "drive": row["drivetrain"].lower() if row["drivetrain"] is not None else None,
        },
        "energy": {
            "battery_usable_wh": row["battery_usable_wh"],
            "battery_gross_wh": row["battery_gross_wh"],
            "consumption_wh_km": {
                "wltp_combined": row["wltp_wh_km"],
                "real_world": row["real_world_wh_km"],
            },
        },
        "dimensions": {
            "own_weight_kg": row["own_weight_kg"],
            "max_permissible_mass_kg": row["max_permissible_mass_kg"],
        },
        "emissions": {
            "co2_wltp_gpkm": row["co2_wltp_gpkm"],
        },
        "registration": {
            "first_registration_date": f"{row['prod_from'][:4]}-01-01",
        },
        "offers": offers,
        "price_tier": first_offer["uncertainty"] if first_offer is not None else "unknown",
        "price": {
            "price_tier": first_offer["uncertainty"] if first_offer is not None else "unknown",
            "source_url": first_offer["source_url"] if first_offer is not None else None,
            "source_date": first_offer["price_date"] if first_offer is not None else None,
            "market": first_offer["market"] if first_offer is not None else None,
            "vat_basis": first_offer["vat_basis"] if first_offer is not None else None,
        },
        "warranty": None,
        "extensions": {"roadworthy": None},
        "field_provenance": provenance,
        "provenance": {
            "confidence": None,
            "reviewed_by": None,
            "sources": [],
        },
    }


def _schema_version(conn) -> str:
    return conn.execute("SELECT value FROM schema_meta WHERE key = 'schema_version'").fetchone()[0]


def build(db_path: Path, out_dir: Path) -> None:
    conn = _connect(db_path)
    try:
        if _schema_version(conn) != "2.0.0":
            raise ValueError("build() exports only v2.0 databases; use build_v21 for the master")
        configs = conn.execute(
            "SELECT * FROM vehicle_config "
            "WHERE record_status IN ('engine_accepted','published') "
            "ORDER BY ca_id"
        ).fetchall()

        out_variants = out_dir / "variants"
        out_variants.mkdir(parents=True, exist_ok=True)

        index: dict[str, dict[str, dict[str, list[dict]]]] = {}

        for row in configs:
            ca_id = row["ca_id"]
            offers = _offers(conn, ca_id)
            if not offers:
                continue
            provenance = _field_provenance(conn, ca_id)
            provenance.setdefault("registration.first_registration_date", {
                "status": "approximate",
                "confidence": "estimated",
                "limitation": "model-year Jan-1 convention; engine scenario_registration_date governs",
                "source_url": None,
                "source_date": None,
                "market": None,
            })
            variant = _variant(row, offers, provenance)

            sources = []
            seen = set()
            for fp in provenance.values():
                url = fp.get("source_url")
                if not url or url in seen:
                    continue
                seen.add(url)
                conf = fp.get("confidence")
                if conf in {"official_authority", "official_manufacturer"}:
                    mapped = "official"
                elif conf in {"club_test", "dealer_document"}:
                    mapped = "medium"
                else:
                    mapped = "low"
                sources.append({
                    "name": url,
                    "url": url,
                    "retrieved": fp.get("source_date"),
                    "confidence": mapped,
                    "role": "field_evidence",
                })
            sources.sort(key=lambda item: item["url"])
            variant["provenance"]["sources"] = sources
            if sources:
                variant["provenance"]["confidence"] = confidence_tier(
                    {"provenance": {"sources": sources, "reviewed_by": None}}
                )["tier"]
            else:
                variant["provenance"]["confidence"] = "low"
            variant["warranty"] = {}

            variant_path = out_variants / f"{ca_id}.json"
            variant_path.write_text(
                json.dumps(variant, sort_keys=True, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )

            for offer in offers:
                market = offer["market"]
                make_slug = row["make_slug"]
                model_slug = row["model_slug"]
                index.setdefault(market, {}).setdefault(make_slug, {}).setdefault(model_slug, [])
                entry = {
                    "ca_id": ca_id,
                    "generation": row["generation"],
                    "trim_label": row["trim_label"],
                    "drivetrain": row["drivetrain"],
                    "prod_from": row["prod_from"],
                    "prod_to": row["prod_to"],
                }
                if entry not in index[market][make_slug][model_slug]:
                    index[market][make_slug][model_slug].append(entry)

        for market in index:
            for make_slug in index[market]:
                for model_slug in index[market][make_slug]:
                    index[market][make_slug][model_slug].sort(key=lambda item: item["ca_id"])

        index_path = out_dir / "index.json"
        index_path.write_text(
            json.dumps(index, sort_keys=True, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    finally:
        conn.close()


def _value(assertion, kind):
    try:
        number = float(assertion["value_text"])
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number) or number < 0 or (kind is int and number != int(number)):
        return None
    return kind(number)


_RANK = {"open": 4, "attribution": 3, "research_only": 2, "unknown": 1, "restricted": 0}


def _assertions(conn, sql: str, params: tuple) -> list[dict]:
    """Selected assertions with rights clamped to their artifact's (defence in depth behind trigger 0006).

    A bound assertion is never more open or less local than its artifact; an artifact that cannot be found
    makes the row restricted and local-only.
    """
    out = []
    for raw in conn.execute(sql, params):
        a = dict(raw)
        if a.get("artifact_ref") is not None:
            artifact = conn.execute("SELECT rights_status, local_only FROM evidence_artifacts WHERE artifact_ref = ?",
                                    (a["artifact_ref"],)).fetchone()
            rights, local_only = (artifact["rights_status"], artifact["local_only"]) if artifact else ("restricted", 1)
            if _RANK.get(a["rights_status"], 0) > _RANK.get(rights, 0):
                a["rights_status"] = rights
            a["local_only"] = int(bool(a["local_only"]) or bool(local_only))
        out.append(a)
    return out


def _usable(row, mode: str, local: bool) -> bool:
    """Rights test for an assertion, offer or production interval."""
    if mode == "public":
        return (row["rights_status"] in PUBLIC_RIGHTS and row["source_licence"] in PUBLIC_LICENCES
                and bool(row["source_url"]) and not row["local_only"])
    return local or not row["local_only"]


def _real_date(value) -> bool:
    """True only for a real ``YYYY-MM-DD`` calendar date (SQLite's ``date()`` alone
    accepts impossible dates such as 2026-02-31 on some versions)."""
    if not isinstance(value, str) or len(value) != 10 or value[4] != "-" or value[7] != "-":
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _commercial(conn, ca_id: str, market: str, as_of: date):
    """``(level, offer)`` before any rights filtering.

    ``confirmed_orderable``: stated current window and availability.
    ``indicative``: a dated price observation that nothing contradicts; never
    promoted. ``ambiguous``: competing prices at the best level price nothing.
    """
    rows = [row for row in conn.execute(
        "SELECT * FROM market_offer WHERE ca_id = ? AND market = ? AND offer_kind = 'list_cash'"
        " AND currency = 'EUR' AND price_tier <> 'unknown' AND list_price_gross_minor > 0"
        " AND availability NOT IN ('discontinued','used_only') AND valid_from <= ? AND (valid_to IS NULL OR valid_to >= ?)"
        " AND date(valid_from) IS valid_from AND (valid_to IS NULL OR date(valid_to) IS valid_to)"
        " AND (observed_at IS NULL OR (date(observed_at) IS observed_at AND observed_at <= ?))"
        " ORDER BY offer_id", (ca_id, market, as_of.isoformat(), as_of.isoformat(), as_of.isoformat()))
        if _real_date(row["valid_from"]) and (row["valid_to"] is None or _real_date(row["valid_to"]))
        and (row["observed_at"] is None or _real_date(row["observed_at"]))]
    confirmed = [row for row in rows if index_db.confirmed_orderable(row, as_of)]
    pool, level = (confirmed, "confirmed_orderable") if confirmed else (rows, "indicative")
    if not pool:
        return "none", None
    # Like the engine's select_offer: any two offers that differ in anything but their id compete. Offers are
    # never merged on price and dates alone, because source, rights, tier and terms are part of the offer.
    if len({tuple(r[key] for key in r.keys() if key != "offer_id") for r in pool}) > 1:
        return "ambiguous", None
    return level, pool[0]


def _market_offer(conn, ca_id: str, market: str, mode: str, local: bool, as_of: date):
    """``(offer, reason)``: the one priced offer for a record, or none.

    Competition is decided before rights filtering, so withholding one of two
    offers can never make the other look unambiguous. Whether the price is
    confirmed orderable is a separate fact, see ``_commercial``.
    """
    level, offer = _commercial(conn, ca_id, market, as_of)
    if offer is None:
        return None, "competing offers" if level == "ambiguous" else "no eligible offer"
    if not _usable(offer, mode, local):
        return None, "offer may not be exported"
    return offer, None


def _indicative(conn, ca_id: str, market: str, mode: str, local: bool, as_of: date,
                *, exclude_chosen: bool = True) -> list[dict]:
    """Other price observations: history beside the record, never inside it.

    The chosen offer is excluded only when an exported record already contains it;
    if the record was refused, the chosen observation is retained as history.
    """
    chosen = _commercial(conn, ca_id, market, as_of)[1] if exclude_chosen else None
    return [{
        "offer_id": str(row["offer_id"]), "offer_label": row["offer_label"], "offer_kind": row["offer_kind"],
        "currency": row["currency"], "list_price_minor": row["list_price_gross_minor"],
        "availability": row["availability"], "observed_at": row["observed_at"],
        "valid_from": row["valid_from"] if row["valid_from_basis"] == "stated" else None,
        "valid_to": row["valid_to"], "price_tier": row["price_tier"], "source_url": row["source_url"],
        "license": row["source_licence"],
        # History keeps every usable observation; the flag applies the full cash
        # prerequisites, so a financing-linked or non-EUR offer stays false.
        "confirmed_orderable": index_db.confirmed_orderable(row, as_of),
    } for row in conn.execute("SELECT * FROM market_offer WHERE ca_id = ? AND market = ? ORDER BY offer_id",
                              (ca_id, market))
        if _usable(row, mode, local) and not (chosen is not None and row["offer_id"] == chosen["offer_id"])]


def _identity_evidence(conn, row, market: str, mode: str, local: bool):
    """``(provenance, reason)``. Every emitted label needs a matching authorised assertion."""
    labels = {f"identity.{name}": row[column] for name, column in (
        ("make", "make"), ("make_slug", "make_slug"), ("model", "model"), ("model_slug", "model_slug"),
        ("generation", "generation"), ("generation_slug", "generation_slug"), ("variant_slug", "variant_slug"),
        ("variant_name", "variant_slug"), ("trim", "trim_label"), ("body_style", "body_style"),
        ("powertrain", "powertrain"), ("vehicle_class", "vehicle_class"), ("drivetrain", "drivetrain"))}
    selected = {a["field_name"]: a for a in _assertions(
        conn, "SELECT * FROM source_assertions WHERE ca_id = ? AND is_selected = 1 AND field_name LIKE 'identity.%'"
        " AND (market IS NULL OR market = ?)", (row["ca_id"], market))}
    provenance = {}
    for field, value in labels.items():
        if value is None:
            continue
        assertion = selected.get(field)
        if mode == "internal":
            if assertion is not None and assertion["local_only"] and not local:
                return None, f"LOCAL_ONLY identity field: {field}"
            if assertion is None:
                continue
        elif assertion is None or not _usable(assertion, mode, local):
            return None, f"missing public rights for identity field: {field}"
        if assertion["status"] in ("conflict", "unknown") or assertion["value_text"] != value:
            return None, f"identity field not supported by its evidence: {field}"
        provenance[field] = _provenance(assertion, row["ca_id"])
    return provenance, None


def _identity_block(conn, row, mode: str, local: bool) -> dict:
    """The record's ``identity`` object: labels plus a single rights-cleared production interval."""
    identity = {key: row[key] for key in ("make", "make_slug", "model", "model_slug", "generation",
                                          "generation_slug", "variant_slug", "body_style", "powertrain",
                                          "vehicle_class")}
    identity.update(trim=row["trim_label"], variant_name=row["variant_slug"])
    identity = {key: value for key, value in identity.items() if value is not None}
    production = conn.execute("SELECT * FROM production_interval WHERE ca_id = ? ORDER BY interval_id",
                              (row["ca_id"],)).fetchall()
    # Ambiguity is judged on all intervals; rights only on the single survivor.
    if len(production) == 1 and production[0]["from_state"] == "closed" and _usable(production[0], mode, local):
        p = production[0]
        identity["production"] = {key: value for key, value in (
            ("from", p["from_value"]), ("to", p["to_value"]), ("end_status", p["to_state"]),
            ("observed_at", p["observed_at"]), ("freshness_policy_version", p["freshness_policy_version"]),
        ) if value is not None}
    return identity


def _engine_record(conn, row, market: str, mode: str, local: bool, as_of: date):
    """``(record, reason)`` for one market in the engine's shape; no registration date.

    One record per market: the engine gate binds every field to the record's market.
    """
    if row["powertrain"] != "bev":
        return None, "not a BEV"
    if conn.execute("SELECT 1 FROM snapshot_refs WHERE ca_id = ? AND conflict_open = 1"
                    " AND mapping_status = 'accepted'", (row["ca_id"],)).fetchone():
        return None, "unresolved inventory conflict"
    selected = {a["field_name"]: a for a in _assertions(
        conn, "SELECT * FROM source_assertions WHERE ca_id = ? AND is_selected = 1"
        " AND status NOT IN ('conflict','unknown') AND (market IS NULL OR market = ?)",
        (row["ca_id"], market)) if _usable(a, mode, local)}
    record = {
        "schema_version": "1.0.0", "variant_id": row["ca_id"], "status": row["record_status"],
        "identity": _identity_block(conn, row, mode, local),
        "performance": {"drive": row["drivetrain"].lower()}, "energy": {"consumption_wh_km": {}},
        "dimensions": {}, "emissions": {}, "offers": [], "field_provenance": {},
    }
    identity, reason = _identity_evidence(conn, row, market, mode, local)
    if identity is None:
        return None, reason
    record["field_provenance"].update(identity)
    sources = {}
    for field, kind in FIELDS.items():
        assertion = selected.get(field)
        value = None if assertion is None else _value(assertion, kind)
        if value is None or (field in BASIS and assertion["measurement_basis"] != BASIS[field]):
            continue
        target = record
        *parents, leaf = field.split(".")
        for part in parents:
            target = target[part]
        target[leaf] = value
        record["field_provenance"][field] = _provenance(assertion, row["ca_id"])
        if assertion["source_url"]:
            sources[assertion["source_url"]] = assertion
    missing = [field for field in MANDATORY if field not in record["field_provenance"]]
    if missing:
        return None, "missing selected evidence: " + ", ".join(missing)
    offer, reason = _market_offer(conn, row["ca_id"], market, mode, local, as_of)
    if offer is None:
        return None, reason
    net = offer["list_price_net_minor"]
    record["offers"].append({
        "offer_id": str(offer["offer_id"]), "offer_label": offer["offer_label"], "market": market,
        "country": market, "currency": "EUR", "list_price_minor": offer["list_price_gross_minor"],
        "purchase_price_excl_vat_eur": None if net is None else net / 100,
        "valid_from": offer["valid_from"] if offer["valid_from_basis"] == "stated" else None,
        "valid_to": offer["valid_to"], "price_date": offer["observed_at"] or offer["valid_from"],
        "availability": offer["availability"], "vat_basis": offer["vat_basis"], "vat_rate": offer["vat_rate"],
        "source_url": offer["source_url"], "license": offer["source_licence"], "uncertainty": offer["price_tier"],
    })
    for key in ("list_price_minor", "purchase_price_excl_vat_eur"):
        value = record["offers"][0][key]
        if value is None:
            continue
        path = f"offers.0.{key}"
        entry = {"status": "approximate", "source_url": offer["source_url"],
                 "source_date": offer["observed_at"] or offer["valid_from"], "market": market,
                 "confidence": "estimated", "limitation": "observed price; see offer validity"}
        # A price binding applies only to exactly this value in exactly this market.
        bound = selected.get(path)
        if bound is not None and bound["market"] == market and _value(bound, float) == value:
            entry = _provenance(bound, row["ca_id"])
        record["field_provenance"][path] = entry
    for path in ("identity.powertrain", "identity.vehicle_class"):  # internal records only
        record["field_provenance"].setdefault(path, {
            "status": "approximate", "source_url": None, "source_date": None, "market": None,
            "confidence": "estimated", "limitation": "master identity record; no per-field source"})
    record["field_provenance"]["variant_id"] = {
        "status": "approximate", "source_url": None, "source_date": None, "market": None,
        "confidence": "estimated", "limitation": "internal permanent identifier"}
    ranks = {"official_authority": "official", "official_manufacturer": "official",
             "club_test": "medium", "dealer_document": "medium"}
    record["provenance"] = {"reviewed_by": None, "sources": [
        {"name": url, "url": url, "retrieved": a["source_date"], "role": "field_evidence",
         "confidence": ranks.get(a["confidence"], "low")} for url, a in sorted(sources.items())]}
    tier = confidence_tier({"provenance": record["provenance"]})["tier"] if sources else "low"
    record["provenance"]["confidence"] = tier if tier in ("low", "medium", "high", "official") else "low"
    return record, None


def _provenance(assertion, ca_id: str) -> dict:
    entry = {key: assertion[key] for key in ("status", "source_url", "source_date", "confidence",
                                             "market", "limitation")}
    entry.update({key: assertion[key] for key in BINDING if assertion[key] is not None})
    if assertion["artifact_sha256"] is not None:
        entry["variant_id"] = ca_id
    return entry


def _encode(value) -> bytes:
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def _records(conn, mode: str, local: bool, as_of: date):
    for row in conn.execute("SELECT * FROM vehicle_config WHERE record_status IN ('engine_accepted','published')"
                            " AND lifecycle_status = 'active' ORDER BY ca_id").fetchall():
        for market in MARKETS:
            yield row, market, *_engine_record(conn, row, market, mode, local, as_of)


def _refuse_catalog(target: Path) -> Path:
    target = Path(target).resolve()
    catalog = (ROOT / "catalog").resolve()
    if target == catalog or catalog in target.parents or target in catalog.parents:
        raise ValueError("v2.1 exports never write into or over catalog/; publication is not authorized")
    return target


def _require_master(master: Path, *, mode: str = "public") -> sqlite3.Connection:
    conn = index_db.connect(master, readonly=True)
    if _schema_version(conn) != "2.1.0" or index_db._applied(conn).keys() != dict(index_db._migration_files()).keys():
        conn.close()
        raise ValueError("a migrated v2.1 master is required")
    mode_val = index_db.master_mode(conn)
    if mode != "internal" and mode_val == "shadow":
        conn.close()
        raise ValueError("shadow master cannot produce public or permanent exports")
    if mode != "internal" and conn.execute(
            "SELECT 1 FROM vehicle_config WHERE ca_id GLOB 'ca.tmp.*' LIMIT 1").fetchone():
        conn.close()
        raise ValueError("temporary ca.tmp.* identifiers cannot enter permanent exports")
    if mode_val == "production" and conn.execute(
            "SELECT 1 FROM vehicle_config WHERE ca_id GLOB 'ca.tmp.*' LIMIT 1").fetchone():
        conn.close()
        raise ValueError("temporary ca.tmp.* identifiers are prohibited in a production master")
    if mode_val == "shadow" and conn.execute(
            "SELECT 1 FROM vehicle_config WHERE ca_id NOT GLOB 'ca.tmp.*' LIMIT 1").fetchone():
        conn.close()
        raise ValueError("shadow master must contain only ca.tmp.* identifiers")
    conn.execute("BEGIN")  # one consistent view for the whole export
    return conn


def build_v21(master: Path, out_dir: Path, *, mode: str, as_of: date,
              allow_internal: bool = False, allow_local_only: bool = False) -> dict:
    """Export engine records. The output directory is replaced as a whole."""
    if mode not in ("public", "internal"):
        raise ValueError("mode must be public or internal")
    if mode == "internal" and not allow_internal:
        raise ValueError("internal mode requires allow_internal")
    if allow_local_only and mode != "internal":
        raise ValueError("LOCAL_ONLY evidence is internal only")
    out_dir = _refuse_catalog(out_dir)
    files, reasons = {}, {}
    conn = _require_master(master, mode=mode)
    exported: set[tuple[str, str]] = set()
    try:
        for row, market, record, reason in _records(conn, mode, allow_local_only, as_of):
            if record is None:
                reasons.setdefault(row["ca_id"], {})[market] = reason
            else:
                exported.add((row["ca_id"], market))
                files[f"variants/{market}/{row['ca_id']}.json"] = _encode(record)
        for row in conn.execute("SELECT * FROM vehicle_config WHERE lifecycle_status = 'active' AND powertrain = 'bev'"
                                " AND NOT EXISTS (SELECT 1 FROM snapshot_refs r"
                                " WHERE r.ca_id = vehicle_config.ca_id AND r.conflict_open = 1"
                                " AND r.mapping_status = 'accepted') ORDER BY ca_id").fetchall():
            for market in MARKETS:
                if _identity_evidence(conn, row, market, mode, allow_local_only)[0] is None:
                    continue
                history = _indicative(conn, row["ca_id"], market, mode, allow_local_only, as_of,
                                      exclude_chosen=(row["ca_id"], market) in exported)
                if history:
                    files[f"indicative/{market}/{row['ca_id']}.json"] = _encode(history)
    finally:
        conn.close()
    records = [name for name in files if name.startswith("variants/")]
    exported = {name.rsplit("/", 1)[1][:-5] for name in records}
    excluded = {ca_id: "; ".join(f"{m}: {r}" for m, r in sorted(why.items()))
                for ca_id, why in reasons.items() if ca_id not in exported}
    manifest = {"mode": mode, "as_of": as_of.isoformat(), "local_only_included": allow_local_only}
    # Exclusion reasons can name restricted evidence, so only internal output lists them.
    if mode == "internal":
        manifest["excluded"] = excluded
    index_publish.publish(out_dir, files, manifest)
    return {"exported": len(records), "excluded": excluded}


def _is_selector(path: Path) -> bool:
    try:
        conn = sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)
        try:
            tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
            return "selector" in tables and tables <= {"selector", "projection", "synthetic_gate_result"}
        finally:
            conn.close()
    except sqlite3.DatabaseError:
        return False


def _statutory_missing(conn, row, market: str, mode: str, local: bool) -> list[str]:
    selected = {a["field_name"]: a for a in _assertions(
        conn, "SELECT * FROM source_assertions WHERE ca_id = ? AND is_selected = 1"
        " AND status NOT IN ('conflict','unknown') AND (market IS NULL OR market = ?)",
        (row["ca_id"], market)) if _usable(a, mode, local)}
    return [field for field in MANDATORY
            if (a := selected.get(field)) is None or _value(a, FIELDS[field]) is None
            or (field in BASIS and a["measurement_basis"] != BASIS[field])]


def record_digest(record: dict) -> str:
    """SHA-256 of the canonical JSON of a record (same canonical form as the CHRONOS fingerprint)."""
    data = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def _file_sha256(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def record_artifacts(record: dict) -> list[str]:
    """Sorted distinct artifact hashes a record's field provenance binds."""
    return sorted({entry["artifact_sha256"] for entry in record.get("field_provenance", {}).values()
                   if isinstance(entry, dict) and entry.get("artifact_sha256")})


def eligibility(conn, row, market: str, mode: str, local: bool, as_of: date, gate=None) -> dict | None:
    """Independent eligibility facts for one configuration and market.

    ``None`` when the configuration may not be shown at all (identity labels
    without rights). No fact implies another and none is stored: each is
    computed from the master's rows. ``verified_eligible`` is 1 only when the
    pinned CHRONOS gate, run here on the record this build exports now, returns
    no findings and every earlier state holds. ``gate`` is built by
    ``chronos_gate`` from a clean declared pin; nothing the caller supplies
    (flag, set or verdict) can raise it, and without a gate it is 0.
    """
    identity, why = _identity_evidence(conn, row, market, mode, local)
    if identity is None:
        return None
    level, offer = _commercial(conn, row["ca_id"], market, as_of)
    withheld = offer is not None and not _usable(offer, mode, local)
    missing = _statutory_missing(conn, row, market, mode, local)
    reasons = []
    if level == "none" or withheld:
        reasons.append("no price reference" if not withheld else "price reference withheld")
    if level == "ambiguous":
        reasons.append("competing prices")
    if missing:
        reasons.append("statutory evidence missing: " + ", ".join(missing))
    open_conflict = bool(conn.execute("SELECT 1 FROM snapshot_refs WHERE ca_id = ? AND conflict_open = 1"
                                      " AND mapping_status = 'accepted'", (row["ca_id"],)).fetchone())
    if open_conflict:
        reasons.append("unresolved inventory conflict")
    mapped = int(bool(conn.execute(
        "SELECT 1 FROM snapshot_refs WHERE ca_id = ? AND mapping_status = 'accepted'", (row["ca_id"],)).fetchone()))
    # Exact means: an accepted identifier valid on the date, with a stated edition, that no other configuration
    # also claims (same namespace, market, code, HSN and TSN). A bare accepted row is not enough.
    exact = int(bool(conn.execute(
        "SELECT 1 FROM vehicle_identifiers v WHERE v.ca_id = ? AND v.market = ? AND v.mapping_status = 'accepted'"
        " AND trim(v.source_edition) <> '' AND (v.effective_from IS NULL OR v.effective_from <= ?)"
        " AND (v.effective_to IS NULL OR v.effective_to >= ?)"
        " AND NOT EXISTS (SELECT 1 FROM vehicle_identifiers o WHERE o.mapping_status = 'accepted'"
        "   AND o.namespace = v.namespace AND o.market = v.market AND o.code IS v.code AND o.hsn IS v.hsn"
        "   AND o.tsn IS v.tsn AND o.ca_id IS NOT v.ca_id)",
        (row["ca_id"], market, as_of.isoformat(), as_of.isoformat())).fetchone()))
    verified = 0
    if (gate is not None and mapped and exact and not missing and not open_conflict
            and level in ("confirmed_orderable", "indicative") and not withheld):
        record, _ = _engine_record(conn, row, market, mode, local, as_of)
        verified = int(record is not None and not gate.findings(record, market))
    return {
        "discovered": 1,
        "inventory_mapped": mapped,
        "exact_identity": exact,
        "commercial": "none" if withheld and mode == "public" else level,
        "offer_id": None if offer is None or withheld else offer["offer_id"],
        "price_minor": None if offer is None or withheld else offer["list_price_gross_minor"],
        "price_observed": None if offer is None or withheld else (offer["observed_at"] or offer["valid_from"]),
        "statutory_complete": int(not missing),
        "assumption_calculable": int(row["powertrain"] == "bev" and market in MARKETS),
        "verified_eligible": verified,
        "reasons": "; ".join(reasons) if mode == "internal" else "",
    }


SELECTOR_COLUMNS = ("market", "ca_id", "make_slug", "model_slug", "generation_slug", "make", "model", "generation",
                    "trim_label", "drivetrain", "record_status", "production_from", "production_to", "end_status",
                    "discovered", "inventory_mapped", "exact_identity", "commercial", "offer_id", "price_minor",
                    "price_observed", "statutory_complete", "assumption_calculable", "verified_eligible", "reasons")


def build_selector_index(master: Path, index_path: Path, *, as_of: date, mode: str = "public",
                         allow_internal: bool = False, allow_local_only: bool = False,
                         chronos_root: Path | None = None) -> int:
    """Rebuild the disposable selector database atomically (the real path).

    ``verified_eligible`` can only come from the declared CHRONOS pin's own gate, tracked register and artifact root
    (``chronos_gate.PinnedGate``); no register, artifact root, flag or verdict can be supplied. Without a pin it is 0.
    """
    import chronos_gate
    gate = chronos_gate.PinnedGate(chronos_root) if chronos_root is not None else None
    try:
        return _build_selector(master, index_path, as_of, mode, allow_internal, allow_local_only, gate)
    finally:
        if gate is not None:
            gate.close()  # release this gate's own temporary register snapshot


def build_synthetic_selector_index(master: Path, index_path: Path, *, as_of: date, chronos_root: Path,
                                   register_path: Path, artifact_root: Path) -> int:
    """TEST-ONLY projection against a temporary synthetic register.

    The result is marked ``SYNTHETIC_TEST_ONLY`` and its ``verified_eligible`` column is always 0; the synthetic gate
    outcome goes to a separate ``synthetic_gate_result`` table that no consumer of the real selector reads.
    """
    import chronos_gate
    gate = chronos_gate.SyntheticGate(chronos_root, register_path, artifact_root)
    return _build_selector(master, index_path, as_of, "public", False, False, gate)


def _build_selector(master, index_path, as_of, mode, allow_internal, allow_local_only, gate) -> int:
    if mode not in ("public", "internal") or (mode == "internal" and not allow_internal):
        raise ValueError("internal mode requires allow_internal")
    if allow_local_only and mode != "internal":
        raise ValueError("LOCAL_ONLY evidence is internal only")
    index_path = _refuse_catalog(index_path)
    if index_path == Path(master).resolve():
        raise ValueError("the projection may not overwrite the master")
    index_db._guard(index_path)  # never over a research inventory
    if index_path.exists() and not _is_selector(index_path):
        raise ValueError("refusing to replace a file that is not a selector index")
    conn = _require_master(master, mode=mode)
    try:
        rows = []
        synthetic_results = []
        for row in conn.execute("SELECT * FROM vehicle_config WHERE lifecycle_status = 'active' AND powertrain = 'bev'"
                                " ORDER BY ca_id").fetchall():
            for market in MARKETS:
                facts = eligibility(conn, row, market, mode, allow_local_only, as_of, gate)
                if facts is None:
                    continue
                if gate is not None and gate.synthetic:
                    synthetic_results.append((market, row["ca_id"], facts["verified_eligible"]))
                    facts["verified_eligible"] = 0
                production = conn.execute("SELECT * FROM production_interval WHERE ca_id = ?", (row["ca_id"],)).fetchall()
                p = production[0] if len(production) == 1 and _usable(production[0], mode, allow_local_only) else None
                rows.append((market, row["ca_id"], row["make_slug"], row["model_slug"], row["generation_slug"],
                             row["make"], row["model"], row["generation"], row["trim_label"], row["drivetrain"],
                             row["record_status"], p and p["from_value"], p and p["to_value"],
                             p["to_state"] if p else "unknown", facts["discovered"], facts["inventory_mapped"],
                             facts["exact_identity"], facts["commercial"], facts["offer_id"], facts["price_minor"],
                             facts["price_observed"], facts["statutory_complete"], facts["assumption_calculable"],
                             facts["verified_eligible"], facts["reasons"]))
    finally:
        conn.close()
    index_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = index_path.with_name(index_path.name + ".tmp")
    temporary.unlink(missing_ok=True)
    out = sqlite3.connect(str(temporary))
    try:
        out.execute(f"CREATE TABLE selector ({', '.join(SELECTOR_COLUMNS)}, PRIMARY KEY (market, ca_id))")
        out.executemany(f"INSERT INTO selector VALUES ({','.join('?' * len(SELECTOR_COLUMNS))})",
                        sorted(rows, key=lambda r: r[:2]))
        out.execute("CREATE TABLE projection (kind TEXT NOT NULL, pin_head TEXT, register_sha256 TEXT)")
        if gate is not None and gate.synthetic:
            out.execute("INSERT INTO projection VALUES ('SYNTHETIC_TEST_ONLY', NULL, NULL)")
            out.execute("CREATE TABLE synthetic_gate_result (market TEXT, ca_id TEXT, passed INTEGER)")
            out.executemany("INSERT INTO synthetic_gate_result VALUES (?, ?, ?)", synthetic_results)
        else:
            out.execute("INSERT INTO projection VALUES ('real', ?, ?)",
                        (gate.head if gate else None, gate.register_sha256 if gate else None))
        out.commit()
    finally:
        out.close()
    os.replace(temporary, index_path)
    return len(rows)




def current_selector_row(master: Path, index_path: Path, ca_id: str, market: str, *, as_of: date,
                         chronos_root: Path | None = None, mode: str = "public",
                         allow_local_only: bool = False) -> dict:
    """Consume one row of a real selector only while it is current.

    The row is rebuilt from the master and the pin at consumption time; a stored projection that differs (a changed
    master, register or artifact, another pin) is stale and raises. A synthetic projection is refused outright.
    """
    import tempfile
    conn = sqlite3.connect(str(index_path))
    conn.row_factory = sqlite3.Row
    try:
        kind = conn.execute("SELECT kind FROM projection").fetchone()
        if kind is None or kind["kind"] != "real":
            raise ValueError("not a real selector projection")
        stored = conn.execute("SELECT * FROM selector WHERE ca_id = ? AND market = ?", (ca_id, market)).fetchone()
    finally:
        conn.close()
    with tempfile.TemporaryDirectory() as tmp:
        fresh_path = Path(tmp) / "fresh.sqlite3"
        build_selector_index(master, fresh_path, as_of=as_of, mode=mode, allow_internal=mode == "internal",
                             allow_local_only=allow_local_only, chronos_root=chronos_root)
        fresh_conn = sqlite3.connect(str(fresh_path))
        fresh_conn.row_factory = sqlite3.Row
        try:
            fresh = fresh_conn.execute("SELECT * FROM selector WHERE ca_id = ? AND market = ?", (ca_id, market)).fetchone()
            fresh_meta = tuple(fresh_conn.execute("SELECT pin_head, register_sha256 FROM projection").fetchone())
        finally:
            fresh_conn.close()
    conn = sqlite3.connect(str(index_path))
    try:
        stored_meta = conn.execute("SELECT pin_head, register_sha256 FROM projection").fetchone()
    finally:
        conn.close()
    if fresh is None or stored is None or dict(fresh) != dict(stored) or tuple(stored_meta) != fresh_meta:
        raise ValueError("stale selector projection")
    return dict(fresh)


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="Export from the CarAutopsy v2.1 master")
    parser.add_argument("--db", required=True, type=Path, help="Path to the v2.1 master")
    parser.add_argument("--out-dir", type=Path, help="Export directory (never under catalog/)")
    parser.add_argument("--index", type=Path, help="Disposable selector database to rebuild")
    parser.add_argument("--mode", choices=["public", "internal"], default="public")
    parser.add_argument("--allow-internal", action="store_true")
    parser.add_argument("--allow-local-only", action="store_true")
    parser.add_argument("--as-of", type=date.fromisoformat, default=date.today())
    args = parser.parse_args(argv)
    if not args.out_dir and not args.index:
        parser.error("give --out-dir and/or --index")
    if args.out_dir:
        result = build_v21(args.db, args.out_dir, mode=args.mode, as_of=args.as_of,
                           allow_internal=args.allow_internal, allow_local_only=args.allow_local_only)
        print(f"exported {result['exported']}, excluded {len(result['excluded'])}")
    if args.index:
        print("selector rows:", build_selector_index(args.db, args.index, as_of=args.as_of, mode=args.mode,
                                                 allow_internal=args.allow_internal,
                                                 allow_local_only=args.allow_local_only))


if __name__ == "__main__":
    main()
