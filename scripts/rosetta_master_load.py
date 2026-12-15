#!/usr/bin/env python3
"""ROSETTA master load: electric cars, one configuration, one ca_id, one row.

Reads the committed research ledger (read-only) and emits

    data/master/rosetta_cars.csv          committed projection, one row per config_id
    data/master/carautopsy_master.sqlite3 not committed, v2.1 schema via scripts/index_db.py

Selection: ``powertrain`` is BEV. Owner decision 2026-12-14: the three
non-current states (``historical``, ``not_sold_new``, ``used_market_only``) are
listed too, in a separate ``used`` section of the CSV; every other car is
``new``. A used car's price stays a historical price with its stated date and
never becomes a current list price.

Identity (OPERATION FINGERPRINT, R-IDENTITY-002): existing configurations resolve to
their grandfathered or previously bound ``ca_id`` from the permanent registry
(``data/master/ca_id_registry.jsonl`` and ``ca_identity_bindings``); genuinely new
configurations receive a sequential ``ca.v2.<12-dec>`` identity minted exclusively
through ``index_db.mint`` on the designated issuer. Configurations never receive
a newly minted identity by hashing ``config_id``.

A reload is not a skip. An id already in the master is compared with the ledger:
a changed value becomes a new selected assertion (the old one stays as history)
and the projection row is corrected; a car that left the selection is retired,
never deleted; a car that did not change writes nothing.

Nothing is invented. A value the ledger does not state stays empty. The v2.1
schema requires a drivetrain on every configuration, so a selected car without a
stated drivetrain (record field or an rwd/fwd/awd token in its own config_id) is
kept in the CSV and refused by the master load with a printed reason.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import index_db  # noqa: E402

INVENTORY = ROOT / "data" / "inventory" / "consolidated_vehicle_inventory.json"
MASTER_DIR = ROOT / "data" / "master"
CSV_PATH = MASTER_DIR / "rosetta_cars.csv"
MASTER_PATH = MASTER_DIR / "carautopsy_master.sqlite3"
DEFAULT_REGISTRY = MASTER_DIR / "ca_id_registry.jsonl"

# The three non-current states: listed in the CSV's "used" section. Every other state
# (absent, not_offered_in_AT, price_outdated, quarantined) is "new"; its reason is exported beside it.
USED_MARKET_STATUS = ("historical", "not_sold_new", "used_market_only")

# A price counts as a list/ab price ONLY for unconditional local OEM list/ab bases;
# promotional, financing, superseded, historical, observed, dealer, BDP foreign reference,
# and model-level starting-price copies never qualify as local OEM current list prices.
_PRICE_REJECT = ("promo", "superseded", "used", "gebraucht", "leasing", "netto", "net_",
                 "dealer", "haendler", "händler", "observed", "historical", "rabatt",
                 "aktion", "aktionspreis", "bonus", "finanz", "bdp", "ab_model")
_PRICE_ACCEPT = ("uvp", "upe", "list", "richtpreis", "listenpreis", "ab werk", "ab_werk", "starting")

UNLABELLED = "unlabelled"  # the ledger states the value but no label for it

MEASURED = (
    ("battery_usable_kwh", "battery_usable_kwh"),
    ("peak_power_kw", "electric_peak_power_kw"),
    ("continuous_power_kw", "electric_continuous_power_kw"),
    ("max_mass_kg", "gross_vehicle_weight_kg"),
    ("wltp_kwh_100km", "wltp_consumption_kwh_100km"),
)
# Own weight is a choice between two ledger fields; the exported basis names which.
OWN_WEIGHT = (("at_own_weight_kg", "at_eigengewicht"), ("curb_weight_kg", "manufacturer_curb"))
# A basis is stored only when the ledger states the value, not when it infers it.
STATED_LABELS = ("verified", "secondary", "secondary-official")
TECHNICAL = (
    ("battery_usable_kwh", "energy.battery_usable_wh", 1000),
    ("peak_power_kw", "performance.electric_motor_peak_power_w", 1000),
    ("continuous_power_kw", "performance.electric_motor_continuous_power_w", 1000),
    ("max_mass_kg", "dimensions.max_permissible_mass_kg", 1),
    ("wltp_kwh_100km", "energy.consumption_wh_km.wltp_combined", 10),
)

HEADER = [
    "config_id", "ca_id",
    "make", "make_label", "model", "model_label", "generation", "generation_label",
    "body_style", "body_style_label", "body_style_source",
    "model_year", "model_year_label", "model_year_from", "model_year_to", "oem_model_year_code",
    "variant", "variant_label", "trim", "trim_label",
    "powertrain", "drivetrain", "drivetrain_label", "section", "market_status", "market_status_reason",
    "battery_usable_kwh", "battery_usable_kwh_label", "battery_usable_kwh_source",
    "peak_power_kw", "peak_power_kw_label", "peak_power_kw_source",
    "continuous_power_kw", "continuous_power_kw_label", "continuous_power_kw_source",
    "own_weight_kg", "own_weight_kg_label", "own_weight_kg_source", "own_weight_basis",
    "max_mass_kg", "max_mass_kg_label", "max_mass_kg_source",
    "wltp_kwh_100km", "wltp_kwh_100km_label", "wltp_kwh_100km_source",
    "at_price_eur", "at_price_date", "at_price_basis", "at_price_label", "at_price_source",
    "de_price_eur", "de_price_date", "de_price_basis", "de_price_label", "de_price_source",
    "it_price_eur", "it_price_date", "it_price_basis", "it_price_label", "it_price_source",
    "historical_at_price_eur", "historical_at_price_date", "historical_at_price_basis", "historical_at_price_source",
    "historical_de_price_eur", "historical_de_price_date", "historical_de_price_basis", "historical_de_price_source",
    "historical_it_price_eur", "historical_it_price_date", "historical_it_price_basis", "historical_it_price_source",
    "bdp_price_eur", "bdp_source_market", "bdp_price_date", "bdp_price_source",
    "promo_at_price_eur", "promo_at_price_date", "promo_at_price_basis", "promo_at_price_source",
    "source_evidence", "raw_source_name",
    "inventory_snapshot_sha256",
]

REPORTED_EMPTY = ("generation", "body_style", "model_year", "variant", "trim", "drivetrain", "battery_usable_kwh",
                  "peak_power_kw", "continuous_power_kw", "own_weight_kg", "max_mass_kg",
                  "wltp_kwh_100km", "at_price_eur", "de_price_eur", "it_price_eur")
REPORTED_UNLABELLED = ("battery_usable_kwh", "peak_power_kw", "continuous_power_kw", "own_weight_kg",
                       "max_mass_kg", "wltp_kwh_100km", "at_price_eur", "de_price_eur", "it_price_eur", "model_year")


# ------------------------------------------------------------------ helpers
def slug(value) -> str:
    """Slug grammar of the master: lowercase a-z, 0-9, dot, hyphen."""
    text = unicodedata.normalize("NFKD", str(value)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9.-]+", "-", text.lower()).strip("-.") or "unknown"


def number(value) -> str:
    """Deterministic text for a number; empty for a missing value."""
    if value is None or value == "":
        return ""
    try:
        as_float = float(value)
    except (TypeError, ValueError):
        return ""
    if not math.isfinite(as_float):
        return ""
    if abs(as_float - round(as_float)) < 1e-9:
        return str(int(round(as_float)))
    return f"{as_float:.3f}".rstrip("0").rstrip(".")


def _load_registry_lookup(
    registry_path: Path | None,
    master: Path | None,
) -> tuple[dict[str, str], set[str], set[str]]:
    """Load active config_id -> ca_id mappings, reserved config_ids, and non-active ca_ids."""
    active_by_config: dict[str, str] = {}
    config_by_ca: dict[str, str] = {}
    reserved_configs: set[str] = set()
    non_active_ids: set[str] = set()

    if registry_path is not None and Path(registry_path).exists():
        for entry in index_db._parse_registry_jsonl_rows(Path(registry_path)):
            ca_id = entry["ca_id"]
            origin = entry["origin"]
            init_cfg = entry.get("initial_config_id")
            cur_cfg = entry.get("current_config_id")
            if origin in index_db.RESERVED_OR_RETIRED_CONFIG_ORIGINS and init_cfg:
                reserved_configs.add(init_cfg)
            if origin not in index_db.ACTIVE_ISSUANCE_ORIGINS or entry.get("status") != "active":
                non_active_ids.add(ca_id)
            elif cur_cfg:
                active_by_config[cur_cfg] = ca_id
                config_by_ca[ca_id] = cur_cfg

    if master is not None and Path(master).exists():
        conn = index_db.connect(Path(master), readonly=True)
        try:
            if index_db._has_fingerprint_schema(conn):
                for row in conn.execute("SELECT ca_id, origin, initial_config_id FROM ca_issuance").fetchall():
                    if row["origin"] in index_db.RESERVED_OR_RETIRED_CONFIG_ORIGINS and row["initial_config_id"]:
                        reserved_configs.add(row["initial_config_id"])
                    if row["origin"] not in index_db.ACTIVE_ISSUANCE_ORIGINS:
                        non_active_ids.add(row["ca_id"])
                for row in conn.execute(
                    "SELECT ca_id, config_id FROM ca_identity_bindings WHERE binding_status = 'active'"
                ).fetchall():
                    ca_id, cfg = row["ca_id"], row["config_id"]
                    if cfg in active_by_config and active_by_config[cfg] != ca_id:
                        raise index_db.MasterError(
                            f"ambiguous config_id mapping for {cfg}: {active_by_config[cfg]} vs {ca_id}"
                        )
                    old_cfg = config_by_ca.get(ca_id)
                    if old_cfg and old_cfg != cfg:
                        active_by_config.pop(old_cfg, None)
                    active_by_config[cfg] = ca_id
                    config_by_ca[ca_id] = cfg
        finally:
            conn.close()

    return active_by_config, reserved_configs, non_active_ids


def drivetrain(record) -> str | None:
    """Stated drivetrain only: the field, or an rwd/fwd/awd token the id itself states."""
    stated = str(record.get("drivetrain") or "").strip().upper()
    if stated in ("RWD", "FWD", "AWD"):
        return stated
    match = re.search(r"(?:^|[.-])(rwd|fwd|awd)(?:[.-]|$)", str(record.get("config_id", "")))
    return match.group(1).upper() if match else None


def is_list_price(basis) -> bool:
    """True ONLY for unconditional local OEM gross list or ab (ex-works) price bases."""
    text = str(basis or "").strip().lower()
    if not text or any(token in text for token in _PRICE_REJECT):
        return False
    return text == "ab" or any(token in text for token in _PRICE_ACCEPT)


def _is_promo_basis(basis) -> bool:
    text = str(basis or "").strip().lower()
    return any(token in text for token in ("promo", "aktion", "aktionspreis", "bonus", "rabatt", "finanz", "leas"))


def _is_historical_basis(basis) -> bool:
    text = str(basis or "").strip().lower()
    return text == "historical" or "historical_list_price" in text


def price_day(value) -> tuple[str | None, str]:
    """``(ISO day, basis)`` for an observation date; no guessed days."""
    text = str(value or "").strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return text, "stated"
    # Month precision, year-only or free text: no day is stated, so none is invented.
    return None, "observation_date"


def _obs_entry(observation: dict) -> dict | None:
    try:
        value = float(observation.get("price_value"))
    except (TypeError, ValueError):
        return None
    if not math.isfinite(value) or value <= 0:
        return None
    day, basis = price_day(observation.get("price_date"))
    stated = str(observation.get("price_date") or "").strip()
    rank = stated if re.fullmatch(r"\d{4}-\d{2}(-\d{2})?", stated) else ""
    return {
        "rank": rank,
        "source_id": str(observation.get("source_id") or ""),
        "value": value,
        "price_date": stated,
        "valid_from": day,
        "valid_from_basis": basis,
        "basis": str(observation.get("price_basis") or ""),
        "label": str(observation.get("confidence") or UNLABELLED),
        "source": str(observation.get("source_url") or observation.get("source_id") or ""),
        "source_url": observation.get("source_url"),
        "source_market": str(observation.get("source_market") or "") or None,
    }


def newest_price(observations, market: str):
    """The newest non-superseded current local OEM unconditional list/ab price for one market."""
    target = market.upper()
    candidates = []
    for observation in observations or []:
        if str(observation.get("market") or "").upper() != target:
            continue
        if observation.get("superseded_by"):
            continue
        if str(observation.get("currency") or "EUR").upper() != "EUR":
            continue
        if observation.get("kind") in ("historical", "foreign_reference_estimate", "promotional_observation"):
            continue
        src_mk = str(observation.get("source_market") or "").strip().upper()
        if src_mk and src_mk != target:
            continue
        if not is_list_price(observation.get("price_basis")):
            continue
        entry = _obs_entry(observation)
        if entry is not None:
            candidates.append(entry)
    if not candidates:
        return None
    return max(candidates, key=lambda item: (item["rank"], item["source_id"], item["value"]))


def newest_historical_price(observations, market: str, *, include_list_for_used: bool = False):
    """Newest non-superseded historical EUR price for one market (excluding BDP/promo)."""
    target = market.upper()
    candidates = []
    for observation in observations or []:
        if str(observation.get("market") or "").upper() != target:
            continue
        if observation.get("superseded_by"):
            continue
        if str(observation.get("currency") or "EUR").upper() != "EUR":
            continue
        basis = str(observation.get("price_basis") or "")
        src_mk = str(observation.get("source_market") or "").strip().upper()
        if basis.strip().lower() == "bdp" or (src_mk and src_mk != target):
            continue
        if _is_promo_basis(basis) or basis.strip().lower() == "ab_model":
            continue
        kind = observation.get("kind")
        if kind == "historical" or _is_historical_basis(basis) or (include_list_for_used and is_list_price(basis)):
            entry = _obs_entry(observation)
            if entry is not None:
                candidates.append(entry)
    if not candidates:
        return None
    return max(candidates, key=lambda item: (item["rank"], item["source_id"], item["value"]))


def newest_bdp_reference(observations):
    """Newest non-superseded foreign-market BDP reference observation, or None."""
    candidates = []
    for observation in observations or []:
        if observation.get("superseded_by"):
            continue
        if str(observation.get("currency") or "EUR").upper() != "EUR":
            continue
        if str(observation.get("price_basis") or "").strip().lower() == "bdp" or observation.get("kind") == "foreign_reference_estimate":
            entry = _obs_entry(observation)
            if entry is not None:
                candidates.append(entry)
    if not candidates:
        return None
    return max(candidates, key=lambda item: (item["rank"], item["source_id"], item["value"]))


def newest_promo_price(observations, market: str = "AT"):
    """Newest non-superseded promotional or financing observation for one market, or None."""
    target = market.upper()
    candidates = []
    for observation in observations or []:
        if str(observation.get("market") or "").upper() != target:
            continue
        if observation.get("superseded_by"):
            continue
        if str(observation.get("currency") or "EUR").upper() != "EUR":
            continue
        if observation.get("kind") == "promotional_observation" or _is_promo_basis(observation.get("price_basis")):
            entry = _obs_entry(observation)
            if entry is not None:
                candidates.append(entry)
    if not candidates:
        return None
    return max(candidates, key=lambda item: (item["rank"], item["source_id"], item["value"]))


def is_pre_2025_only(record) -> bool:
    """True when all stated model-year applicability ends on or before 2024."""
    my = record.get("model_year")
    my_from = record.get("model_year_from")
    my_to = record.get("model_year_to")
    if my_to is not None:
        return int(my_to) <= 2024
    if my_from is not None:
        return False
    if my is not None:
        return int(my) <= 2024
    return False


def selection(record) -> bool:
    """Every electric car: BEV. The market status decides the section, not the selection."""
    return str(record.get("powertrain") or "").strip().upper() == "BEV"


def section_for(record) -> str:
    """``used`` for non-current market states or pre-2025-only configs, ``new`` otherwise."""
    if record.get("market_status") in USED_MARKET_STATUS or is_pre_2025_only(record):
        return "used"
    return "new"


def _source_evidence_text(record) -> str:
    if record.get("source_evidence"):
        return str(record["source_evidence"])
    tokens: list[str] = []
    for p in record.get("provenance") or []:
        t = str(p).strip()
        if t and t not in tokens:
            tokens.append(t)
    return "; ".join(tokens[:8])


def _raw_source_name_text(record) -> str:
    sn = record.get("source_names")
    if not isinstance(sn, dict):
        return ""
    parts = []
    for key in ("model", "variant", "trim"):
        val = str(sn.get(key) or "").strip()
        if val and val != str(record.get(key) or "").strip():
            parts.append(f"{key}={val}")
    return " | ".join(parts)


# ------------------------------------------------------------------ rows
def build_rows(
    inventory: dict,
    snapshot_sha256: str = "",
    *,
    registry_path: Path | None = DEFAULT_REGISTRY,
    master: Path | None = None,
) -> list[dict]:
    """One deterministic row per selected configuration, resolving known permanent ca_ids."""
    active_by_config, reserved_configs, _ = _load_registry_lookup(registry_path, master)
    rows = []
    for record in sorted(inventory.get("configurations") or [], key=lambda item: item["config_id"]):
        if not selection(record):
            continue
        cid = record["config_id"]
        if cid in reserved_configs:
            raise index_db.MasterError(
                f"configuration matches a retired or legacy-reserved entry and cannot be loaded: {cid}"
            )
        specs = record.get("specs") or {}
        confidence = record.get("spec_confidence") or {}
        provenance = record.get("spec_provenance") or {}
        identity_label = str(record.get("confidence") or UNLABELLED)
        stated_drive = drivetrain(record)
        sec = section_for(record)
        gen_label = str(record.get("generation_confidence") or identity_label) if record.get("generation") else ""
        bs_val = record.get("body_style") or ""
        bs_label = str(record.get("body_style_confidence") or identity_label) if bs_val else ""
        dr_label = str(record.get("drivetrain_confidence") or identity_label) if stated_drive else ""
        row = {
            "config_id": cid,
            "ca_id": active_by_config.get(cid, ""),
            "make": record.get("make") or "",
            "make_label": identity_label,
            "model": record.get("model") or "",
            "model_label": identity_label,
            "generation": record.get("generation") or "",
            "generation_label": gen_label,
            "body_style": bs_val,
            "body_style_label": bs_label,
            "body_style_source": str(record.get("body_style_provenance") or "") if bs_val else "",
            "model_year": number(record.get("model_year")),
            "model_year_label": (str(record.get("model_year_confidence") or UNLABELLED)
                                 if record.get("model_year") else ""),
            # Evidenced span written by the consolidator; carried verbatim like the shadow sidecar.
            "model_year_from": number(record.get("model_year_from")),
            "model_year_to": number(record.get("model_year_to")),
            "oem_model_year_code": str(record.get("oem_model_year_code") or ""),
            "variant": record.get("variant") or "",
            "variant_label": identity_label if record.get("variant") else "",
            "trim": record.get("trim") or "",
            "trim_label": identity_label if record.get("trim") else "",
            "powertrain": str(record.get("powertrain") or "BEV").upper(),
            "drivetrain": stated_drive or "",
            "drivetrain_label": dr_label,
            "section": sec,
            "market_status": record.get("market_status") or "",
            "market_status_reason": record.get("market_status_reason") or "",
            "source_evidence": _source_evidence_text(record),
            "raw_source_name": _raw_source_name_text(record),
            "inventory_snapshot_sha256": snapshot_sha256,
        }
        for column, field in MEASURED:
            row[column] = number(specs.get(field))
            row[f"{column}_label"] = str(confidence.get(field) or UNLABELLED) if row[column] else ""
            row[f"{column}_source"] = str(provenance.get(field) or "") if row[column] else ""
        for field, basis in OWN_WEIGHT:
            if specs.get(field) is not None:
                label = str(confidence.get(field) or UNLABELLED)
                row["own_weight_kg"] = number(specs.get(field))
                row["own_weight_kg_label"] = label
                row["own_weight_kg_source"] = str(provenance.get(field) or "")
                row["own_weight_basis"] = field
                row["own_weight_schema_basis"] = (
                    basis if field == "curb_weight_kg" or label in STATED_LABELS else None)
                break
        else:
            row.update(own_weight_kg="", own_weight_kg_label="", own_weight_kg_source="",
                       own_weight_basis="", own_weight_schema_basis=None)

        obs = record.get("market_observations") or []
        for market in ("AT", "DE", "IT"):
            prefix = market.lower()
            # Current price columns stay strictly empty on used/historical configs.
            price = None if sec == "used" else newest_price(obs, market)
            row[f"{prefix}_price_eur"] = number(price["value"]) if price else ""
            row[f"{prefix}_price_date"] = price["price_date"] if price else ""
            row[f"{prefix}_price_basis"] = price["basis"] if price else ""
            row[f"{prefix}_price_label"] = price["label"] if price else ""
            row[f"{prefix}_price_source"] = price["source"] if price else ""
            row[f"{prefix}_price"] = price

            hist = newest_historical_price(obs, market, include_list_for_used=(sec == "used"))
            row[f"historical_{prefix}_price_eur"] = number(hist["value"]) if hist else ""
            row[f"historical_{prefix}_price_date"] = hist["price_date"] if hist else ""
            row[f"historical_{prefix}_price_basis"] = hist["basis"] if hist else ""
            row[f"historical_{prefix}_price_source"] = hist["source"] if hist else ""

        bdp = newest_bdp_reference(obs) if (sec == "new" and not row["at_price_eur"]) else None
        row["bdp_price_eur"] = number(bdp["value"]) if bdp else ""
        row["bdp_source_market"] = (bdp.get("source_market") or "") if bdp else ""
        row["bdp_price_date"] = bdp["price_date"] if bdp else ""
        row["bdp_price_source"] = bdp["source"] if bdp else ""

        promo = newest_promo_price(obs, "AT")
        row["promo_at_price_eur"] = number(promo["value"]) if promo else ""
        row["promo_at_price_date"] = promo["price_date"] if promo else ""
        row["promo_at_price_basis"] = promo["basis"] if promo else ""
        row["promo_at_price_source"] = promo["source"] if promo else ""

        # The v2.1 schema needs a drivetrain on every configuration; never invent one.
        row["blocked_reason"] = ("" if stated_drive
                                 else "no stated drivetrain (schema requires RWD/FWD/AWD)")
        rows.append(row)
    rows.sort(key=lambda item: (item["ca_id"] == "", item["ca_id"], item["config_id"]))
    return rows


def csv_text(rows: list[dict]) -> str:
    """The committed projection: fixed columns, fixed order, LF line ends."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(HEADER)
    for row in rows:
        writer.writerow([row.get(column, "") for column in HEADER])
    return buffer.getvalue()


# ------------------------------------------------------------------ master
def _limitation(row, label, source: str = "") -> str:
    """The inventory label kept verbatim, with the id and snapshot it came from."""
    return (f"inventory label {label or UNLABELLED}; source {source or 'not stated'}; "
            f"config_id {row['config_id']}; snapshot {row['inventory_snapshot_sha256'][:16]}")


def _stated_label(limitation):
    """The label of an assertion this loader wrote, or None for any other limitation text."""
    match = re.match(r"inventory label ([^;]*);", str(limitation or ""))
    return match.group(1) if match else None


def _assert(conn, row, field: str, value, label: str, source: str = "",
            *, selected: bool = True) -> int:
    """One research assertion; the inventory label is kept verbatim in the limitation.

    A new observation of a field is written unselected (``selected=False``), then the old
    selection is cleared and the new assertion selected: the schema keeps every assertion
    and allows only one selection per field.
    """
    return conn.execute(
        "INSERT INTO source_assertions (ca_id, field_name, value_text, status, confidence, limitation,"
        " rights_status, is_selected) VALUES (?, ?, ?, 'approximate', 'estimated', ?, 'research_only', ?)",
        (row["ca_id"], field, str(value), _limitation(row, label, source),
         1 if selected else 0)).lastrowid


def _tier(label: str) -> str:
    return "verified" if label == "verified" else ("unknown" if label == UNLABELLED else "approximate")


def _offer(conn, row, market: str, price: dict, label: str = "list") -> bool:
    """One market offer. A used-section row never gets one, however precise its date is: its
    price is a historical reference, and a loaded ``list_cash`` offer would make it eligible
    for the selector and pass for a current price. ``valid_from`` is NOT NULL and day-precise
    in the schema, so an offer whose date states no day is not loaded; neither ``as_of`` nor a
    month start is ever substituted. The price itself stays visible in the CSV with its
    stated date."""
    valid_from = price["valid_from"]
    if row["section"] == "used" or not valid_from:
        return False
    conn.execute(
        "INSERT INTO market_offer (ca_id, market, offer_label, availability, currency,"
        " list_price_gross_minor, price_tier, valid_from, valid_from_basis, observed_at,"
        " source_url, rights_status, tco_ready, offer_kind) VALUES (?, ?, ?, 'unknown', 'EUR',"
        " ?, ?, ?, ?, ?, ?, 'research_only', 0, 'list_cash')",
        (row["ca_id"], market, label, round(price["value"] * 100), _tier(price["label"]),
         valid_from, price["valid_from_basis"], valid_from, price["source_url"]))
    return True


# A master column and the CSV column that carries the same value.
PROJECTION_COLUMNS = {
    "make": "make", "model": "model", "generation": "generation", "trim_label": "trim",
    "drivetrain": "drivetrain", "battery_usable_wh": "battery_usable_kwh",
    "electric_motor_continuous_power_w": "continuous_power_kw",
    "electric_motor_peak_power_w": "peak_power_kw", "own_weight_kg": "own_weight_kg",
    "max_permissible_mass_kg": "max_mass_kg", "wltp_wh_km": "wltp_kwh_100km",
    "own_weight_basis": "own_weight_kg",
}
# An assertion field and the CSV column it exports.
ASSERTION_COLUMNS = {
    "identity.make": "make", "identity.model": "model", "identity.generation": "generation",
    "identity.variant_slug": "variant", "identity.trim": "trim",
    "identity.powertrain": "powertrain", "identity.drivetrain": "drivetrain",
    "energy.battery_usable_wh": "battery_usable_kwh",
    "performance.electric_motor_peak_power_w": "peak_power_kw",
    "performance.electric_motor_continuous_power_w": "continuous_power_kw",
    "dimensions.max_permissible_mass_kg": "max_mass_kg",
    "energy.consumption_wh_km.wltp_combined": "wltp_kwh_100km",
    "dimensions.own_weight_kg": "own_weight_kg",
}


def _scaled(value, factor: int, digits: int = 0):
    """Schema units from an exported number; ``None`` for a value the ledger does not state."""
    if not value:
        return None
    scaled = float(value) * factor
    return round(scaled, digits) if digits else round(scaled)


def _projection(row) -> dict:
    """The v2.1 projection row in schema units; the schema's unknown marker for absent text."""
    return {
        "make": row["make"],
        "model": row["model"],
        "generation": row["generation"] or "unknown",
        "trim_label": row["trim"] or "unknown",
        "drivetrain": row["drivetrain"],
        "battery_usable_wh": _scaled(row["battery_usable_kwh"], 1000),
        "electric_motor_continuous_power_w": _scaled(row["continuous_power_kw"], 1000),
        "electric_motor_peak_power_w": _scaled(row["peak_power_kw"], 1000),
        "own_weight_kg": _scaled(row["own_weight_kg"], 1),
        "max_permissible_mass_kg": _scaled(row["max_mass_kg"], 1),
        "wltp_wh_km": _scaled(row["wltp_kwh_100km"], 10, 3),
        "own_weight_basis": row["own_weight_schema_basis"],
    }


def _variant_slug_for(row):
    """Config-id derived variant slug; generic 'standard' ids also carry the
    cleaned variant text so distinct configurations never collide."""
    parts = row["config_id"].split(".")[2:]
    base = slug(".".join(parts))
    if parts and parts[0] == "standard" and row.get("variant") and row["variant"] != "Standard":
        return slug(base + "." + slug(row["variant"]))
    return base


def _assertion_items(row) -> list[tuple[str, str, str, str]]:
    """Every value the ledger states for this car, with the label of its own field.

    A substituted unknown marker is not stated, so it gets no assertion; powertrain has no
    label of its own in the ledger, so it is asserted unlabelled instead of borrowing one.
    """
    variant_slug = _variant_slug_for(row)
    items = [
        ("identity.make", row["make"], row["make_label"], ""),
        ("identity.model", row["model"], row["model_label"], ""),
        ("identity.generation", row["generation"], row["generation_label"], ""),
        ("identity.variant_slug", variant_slug if row["variant"] else "", row["variant_label"], ""),
        ("identity.trim", row["trim"], row["trim_label"], ""),
        ("identity.powertrain", "bev", "", ""),
        ("identity.drivetrain", row["drivetrain"], row["drivetrain_label"], ""),
    ]
    for column, field, factor in TECHNICAL:
        if row[column]:
            items.append((field, str(round(float(row[column]) * factor)), row[f"{column}_label"],
                          row[f"{column}_source"]))
    if row["own_weight_kg"]:
        items.append(("dimensions.own_weight_kg", str(round(float(row["own_weight_kg"]))),
                      row["own_weight_kg_label"], row["own_weight_kg_source"]))
    return [item for item in items if item[1]]


def _same(left, right) -> bool:
    """Equal values, with a small tolerance for the schema's REAL column."""
    if isinstance(left, float) or isinstance(right, float):
        return left is not None and right is not None and abs(float(left) - float(right)) < 1e-9
    return left == right


def _master_state(conn) -> dict[str, dict]:
    """What the master holds for every issued id: the projection, the selection, the offers."""
    state: dict[str, dict] = {}
    for row in conn.execute(
            "SELECT ca_id, lifecycle_status, make, model, generation, trim_label, drivetrain,"
            " battery_usable_wh, electric_motor_continuous_power_w, electric_motor_peak_power_w,"
            " own_weight_kg, max_permissible_mass_kg, wltp_wh_km, own_weight_basis,"
            " make_slug, model_slug, generation_slug, variant_slug FROM vehicle_config"):
        state[row["ca_id"]] = {"config": dict(row), "assertions": {}, "offers": {}, "ours": False}
    for row in conn.execute(
            "SELECT ca_id, field_name, value_text, limitation FROM source_assertions"
            " WHERE is_selected = 1 AND market IS NULL"):
        item = state.get(row["ca_id"])
        if item is not None:
            item["assertions"][row["field_name"]] = (row["value_text"], row["limitation"])
    for row in conn.execute(
            "SELECT offer_id, ca_id, market, offer_label, offer_kind, availability,"
            " list_price_gross_minor, price_tier, valid_from FROM market_offer"
            " ORDER BY valid_from, offer_id"):
        item = state.get(row["ca_id"])
        if item is not None:
            item["offers"].setdefault(row["market"], []).append(dict(row))
    # The interval this loader writes is its mark: a configuration without one belongs to
    # another writer and is not this loader's to retire.
    for (ca_id,) in conn.execute(
            "SELECT DISTINCT ca_id FROM production_interval WHERE evidence_ref GLOB 'inventory:*'"):
        if ca_id in state:
            state[ca_id]["ours"] = True
    return state


def _insert_row(conn, row) -> int:
    """Write the projection, the assertions and the offers for a durably issued ca_id."""
    projection = _projection(row)
    # Fields the ledger does not state get the schema's explicit unknown marker,
    # never an invented or borrowed value.
    conn.execute(
        "INSERT INTO vehicle_config (ca_id, make, make_slug, model, model_slug, generation,"
        " generation_slug, variant_slug, trim_label, vehicle_class, powertrain, drivetrain,"
        " battery_usable_wh, electric_motor_continuous_power_w, electric_motor_peak_power_w,"
        " own_weight_kg, max_permissible_mass_kg, wltp_wh_km, prod_from, prod_span_status,"
        " record_status, own_weight_basis)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'unknown', 'bev', ?, ?, ?, ?, ?, ?, ?, NULL,"
        " 'unknown', 'research', ?)",
        (row["ca_id"], projection["make"], slug(row["make"]), projection["model"],
         slug(row["model"]), projection["generation"], slug(projection["generation"]),
         _variant_slug_for(row), projection["trim_label"],
         projection["drivetrain"], projection["battery_usable_wh"],
         projection["electric_motor_continuous_power_w"], projection["electric_motor_peak_power_w"],
         projection["own_weight_kg"], projection["max_permissible_mass_kg"],
         projection["wltp_wh_km"], projection["own_weight_basis"]))
    for field, value, label, source in _assertion_items(row):
        _assert(conn, row, field, value, label, source)
    conn.execute(
        "INSERT INTO production_interval (ca_id, from_state, to_state, evidence_ref,"
        " rights_status) VALUES (?, 'unknown', 'unknown', ?, 'research_only')",
        (row["ca_id"], f"inventory:{row['config_id']}"))
    # A used row's price is a dated reference, not a missing day, so it is
    # neither loaded nor counted as an offer without a stated day.
    offers_without_day = 0
    if row["section"] != "used":
        for market in ("AT", "DE"):
            price = row[f"{market.lower()}_price"]
            if price is not None and not _offer(conn, row, market, price):
                offers_without_day += 1
    return offers_without_day


def _active(offer) -> bool:
    """An offer that still passes for a current list price in the selector's pool."""
    return (offer["offer_kind"] == "list_cash"
            and offer["availability"] not in ("discontinued", "used_only"))


def _close(conn, offer) -> None:
    """Close an offer the ledger no longer states. The row is never deleted and its value is
    never touched: ``discontinued`` is the schema's own mark that removes it from the
    selector's eligible pool while keeping it visible as history."""
    conn.execute("UPDATE market_offer SET availability = 'discontinued' WHERE offer_id = ?",
                 (offer["offer_id"],))


def _free_label(same_day: list[dict]) -> str:
    """The schema keys offers by (ca_id, market, offer_label, valid_from), so a second offer
    for a day already written needs its own label: ``list``, then ``list.rev2``, ``list.rev3``…
    That label is the schema's revision sequence for same-day corrections."""
    taken = {offer["offer_label"] for offer in same_day}
    if "list" not in taken:
        return "list"
    revision = 2
    while f"list.rev{revision}" in taken:
        revision += 1
    return f"list.rev{revision}"


def _sync_offers(conn, row, known: dict[str, list[dict]]) -> list[str]:
    """Write the price observations that changed; an earlier offer is never overwritten.

    A price on a new stated day is a new ``market_offer`` row and the older offer is closed,
    so exactly one offer per market stays eligible. A same-day correction supersedes: the
    old row is closed with its value intact and the corrected price is inserted under a
    fresh revision label. A price the ledger no longer states — removed, or its stated day
    lost — closes every still-eligible offer of that market.
    """
    changed = []
    for market in ("AT", "DE"):
        prefix = market.lower()
        price = row[f"{prefix}_price"]
        offers = known.get(market, [])
        if row["section"] == "used":
            # A used car's price stays a historical reference. The row is kept, but it stops
            # being a current list offer: the schema allows that through kind and availability.
            for offer in offers:
                if offer["offer_kind"] == "list_cash":
                    conn.execute("UPDATE market_offer SET offer_kind = 'used_asking',"
                                 " availability = 'used_only' WHERE offer_id = ?",
                                 (offer["offer_id"],))
                    changed.append(f"{prefix}_price_eur")
            continue
        if price is None or not price["valid_from"]:
            for offer in offers:
                if _active(offer):
                    _close(conn, offer)
                    changed.append(f"{prefix}_price_eur")
            continue
        amount, tier = round(price["value"] * 100), _tier(price["label"])
        matching = [offer for offer in offers
                    if _active(offer) and offer["valid_from"] == price["valid_from"]
                    and offer["list_price_gross_minor"] == amount
                    and offer["price_tier"] == tier]
        keep = matching[0]["offer_id"] if matching else None
        closed = False
        for offer in offers:
            if _active(offer) and offer["offer_id"] != keep:
                _close(conn, offer)
                closed = True
        if keep is None:
            same_day = [offer for offer in offers if offer["valid_from"] == price["valid_from"]]
            if _offer(conn, row, market, price, _free_label(same_day)):
                changed.append(f"{prefix}_price_eur")
        elif closed:
            changed.append(f"{prefix}_price_eur")
    return changed


def _apply_row(conn, row, item) -> list[str] | None:
    """Write what the master does not hold yet; ``None`` when the schema forbids the change.

    The ca_id is never touched. A changed value becomes a new selected assertion, with the old
    one kept unselected as history, and the projection row is corrected to match. A row that
    matches the master writes nothing.
    """
    config = item["config"]
    projection = _projection(row)
    # ca_id and slugs are immutable: a rename is an alias or a new configuration that
    # supersedes this one (docs/index/BOUNDARIES.md), so a changed slug is reported, not written.
    if (slug(row["make"]) != config["make_slug"] or slug(row["model"]) != config["model_slug"]
            or slug(projection["generation"]) != config["generation_slug"]
            or _variant_slug_for(row) != config["variant_slug"]):
        return None
    changed = []
    updates = {column: value for column, value in projection.items()
               if not _same(config[column], value)}
    if updates:
        conn.execute("UPDATE vehicle_config SET "
                     + ", ".join(f"{column} = ?" for column in updates)
                     + " WHERE ca_id = ?", (*updates.values(), row["ca_id"]))
        changed += [PROJECTION_COLUMNS[column] for column in updates]
    stated = set()
    for field, value, label, source in _assertion_items(row):
        stated.add(field)
        held = item["assertions"].get(field)
        # The limitation stores an empty label as the schema's unlabelled marker, so compare
        # against that; a limitation any other writer made is compared on the value alone.
        if (held is not None and held[0] == value
                and _stated_label(held[1]) in (None, label or UNLABELLED)):
            continue
        assertion_id = _assert(conn, row, field, value, label, source, selected=False)
        conn.execute("UPDATE source_assertions SET is_selected = 0 WHERE ca_id = ? AND field_name = ?"
                     " AND market IS NULL AND is_selected = 1", (row["ca_id"], field))
        conn.execute("UPDATE source_assertions SET is_selected = 1 WHERE assertion_id = ?",
                     (assertion_id,))
        changed.append(ASSERTION_COLUMNS[field])
    for field in ASSERTION_COLUMNS:
        # A value the ledger no longer states loses its selection; the assertion stays as history.
        if field in stated or field not in item["assertions"]:
            continue
        conn.execute("UPDATE source_assertions SET is_selected = 0 WHERE ca_id = ? AND field_name = ?"
                     " AND market IS NULL AND is_selected = 1", (row["ca_id"], field))
        changed.append(ASSERTION_COLUMNS[field])
    changed += _sync_offers(conn, row, item["offers"])
    return sorted(set(changed))


def _retire_left_selection(conn, state: dict[str, dict], current: set[str]) -> int:
    """Retire every active car of this loader that is no longer in the selection.

    A car that became historical, folded or not BEV keeps its ca_id, its assertions and its
    offers: the schema only marks it inactive. Retired ids are never reactivated.
    """
    retired = 0
    for ca_id, item in state.items():
        if ca_id in current or not item["ours"]:
            continue
        if item["config"]["lifecycle_status"] != "active":
            continue
        with index_db.transaction(conn):
            index_db.retire(conn, ca_id)
        retired += 1
    return retired


def _resolve_or_mint_row_identity(
    conn,
    master: Path,
    row: dict,
    *,
    registry_path: Path | None,
    export_registry: bool,
) -> str:
    """Resolve an existing permanent identity or mint a new ca.v2.<12-dec> via index_db."""
    cid = row["config_id"]
    supplied = str(row.get("ca_id") or "")
    if supplied.startswith("ca.tmp."):
        raise index_db.MasterError(f"temporary ca.tmp.* identifier rejected by production loader: {supplied}")

    if supplied:
        ca_rec = index_db.resolve_identifier(conn, supplied)
        if ca_rec is not None:
            if ca_rec["origin"] not in index_db.ACTIVE_ISSUANCE_ORIGINS:
                raise index_db.MasterError(
                    f"refusing {ca_rec['origin']} ca_id {supplied} for configuration {cid}"
                )
            if ca_rec["active_config_id"] is not None and ca_rec["active_config_id"] != cid:
                raise index_db.MasterError(
                    f"ambiguous ca_id {supplied}: bound to {ca_rec['active_config_id']}, not {cid}"
                )

    resolved = index_db.resolve_identifier(conn, cid)
    if resolved is not None:
        if resolved["origin"] not in index_db.ACTIVE_ISSUANCE_ORIGINS:
            raise index_db.MasterError(
                f"configuration {cid} resolved to non-active origin {resolved['origin']}"
            )
        if supplied and supplied != resolved["ca_id"]:
            raise index_db.MasterError(
                f"unauthorized ca_id change for {cid}: {supplied} != {resolved['ca_id']}"
            )
        row["ca_id"] = resolved["ca_id"]
        return resolved["ca_id"]

    if supplied:
        raise index_db.MasterError(
            f"unissued or unauthorized ca_id {supplied} supplied for unbound configuration {cid}"
        )

    minted = index_db.mint(
        master,
        config_id=cid,
        authorized_by="rosetta_master_load",
        evidence_ref=f"inventory:{row['inventory_snapshot_sha256'][:12]}:{cid}",
        registry_path=Path(registry_path) if (export_registry and registry_path is not None) else None,
    )
    row["ca_id"] = minted
    return minted


def load_master(
    rows: list[dict],
    master: Path = MASTER_PATH,
    *,
    registry_path: Path | None = DEFAULT_REGISTRY,
    export_registry: bool = False,
) -> dict:
    """Load the selection into the v2.1 master: resolve permanent ids, mint new ones via index_db, update and retire.

    Existing configurations always resolve to their permanent ``ca_id``; newly
    introduced configurations mint ``ca.v2.<12-dec>`` exclusively through the
    authorized issuer. Direct SQL writes to ``ca_issuance`` and SHA-256 minting
    are prohibited.
    """
    master = Path(master)
    index_db.migrate(master)
    index_db.verify_issuer_authority(master)

    conn = index_db.connect(master)
    seeded_initial = False
    try:
        index_db._assert_production_master(conn)
        halted = index_db._issuance_halt_reason(conn)
        if halted:
            raise index_db.MasterError(f"issuance halted pending manual recovery: {halted}")
        empty_issuance = index_db.high_water(conn) == 0
    finally:
        conn.close()

    if empty_issuance and registry_path is not None and Path(registry_path).exists():
        index_db.seed_from_registry(master, Path(registry_path))
        seeded_initial = True

    conn = index_db.connect(master)
    stats = {"rows": len(rows), "loaded": 0, "already_loaded": 0, "blocked": 0,
             "unchanged": 0, "updated": 0, "updated_fields": {}, "retired": 0,
             "inactive": 0, "identity_locked": 0, "offers_without_stated_day": 0,
             "seeded_initial": seeded_initial}
    try:
        index_db._assert_production_master(conn)
        state = _master_state(conn)
        for row in rows:
            # The v2.1 schema needs a drivetrain on every configuration; never invent one.
            if row["blocked_reason"]:
                stats["blocked"] += 1
                continue
            ca_id = _resolve_or_mint_row_identity(
                conn,
                master,
                row,
                registry_path=registry_path,
                export_registry=export_registry,
            )
            item = state.get(ca_id)
            if item is None:
                with index_db.transaction(conn):
                    without_day = _insert_row(conn, row)
                stats["loaded"] += 1
                stats["offers_without_stated_day"] += without_day
                continue
            stats["already_loaded"] += 1
            if item["config"]["lifecycle_status"] != "active":
                stats["inactive"] += 1
                continue
            with index_db.transaction(conn):
                changed = _apply_row(conn, row, item)
            if changed is None:
                stats["identity_locked"] += 1
                continue
            if not changed:
                stats["unchanged"] += 1
                continue
            stats["updated"] += 1
            for column in changed:
                stats["updated_fields"][column] = stats["updated_fields"].get(column, 0) + 1
        stats["retired"] = _retire_left_selection(conn, state, {row["ca_id"] for row in rows if row.get("ca_id")})
        stats["high_water"] = index_db.high_water(conn)
    finally:
        conn.close()
    return stats


# ------------------------------------------------------------------ report
def gap_report(rows: list[dict], stats: dict | None = None) -> list[str]:
    """Text lines: row counts, empty fields, and values the ledger leaves unlabelled."""
    lines = [f"rows: {len(rows)}",
             f"section new: {sum(1 for row in rows if row['section'] == 'new')}",
             f"section used: {sum(1 for row in rows if row['section'] == 'used')}"]
    if stats:
        lines += [f"master loaded: {stats['loaded']}", f"already in master: {stats['already_loaded']}",
                  f"refused by master schema: {stats['blocked']}",
                  f"offers without stated day: {stats['offers_without_stated_day']}"]
        # Reload summary: what the master already held, what changed, what left the selection.
        lines.append(f"reload unchanged: {stats['unchanged']}")
        lines.append(f"reload updated: {stats['updated']}")
        for column, count in sorted(stats["updated_fields"].items()):
            lines.append(f"reload updated {column}: {count}")
        lines.append(f"reload retired: {stats['retired']}")
        lines.append(f"reload new: {stats['loaded']}")
        if stats["inactive"]:
            lines.append(f"reload inactive, not reactivated: {stats['inactive']}")
        if stats["identity_locked"]:
            lines.append(f"reload refused, identity change: {stats['identity_locked']}")
    for column in REPORTED_EMPTY:
        empty = sum(1 for row in rows if not row.get(column))
        lines.append(f"empty {column}: {empty}")
    for column in REPORTED_UNLABELLED:
        present = sum(1 for row in rows if row.get(column))
        labelled = sum(1 for row in rows if row.get(column) and row.get(f"{column}_label") != UNLABELLED)
        lines.append(f"no inventory label {column}: {present - labelled} of {present} present")
    return lines


# ------------------------------------------------------------------ main
def read_inventory(path: Path) -> tuple[dict, str]:
    """Include pending ledger additions only in the canonical full inventory."""
    raw = path.read_bytes()
    inventory = json.loads(raw.decode("utf-8"))
    if inventory.get("supplement_only"):
        raise index_db.MasterError("a supplement cannot replace the complete master inventory")
    digest = hashlib.sha256(raw)
    if path.resolve() == INVENTORY.resolve():
        additions = path.with_name("rosetta_additions.json").read_bytes()
        digest.update(b"\0" + additions)
        records = inventory["configurations"]
        seen = {record["config_id"] for record in records}
        for record in json.loads(additions)["configurations"]:
            cid = record["config_id"]
            if cid in seen:
                raise index_db.MasterError(f"duplicate ledger addition: {cid}")
            seen.add(cid)
            records.append(record)
    return inventory, digest.hexdigest()


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="Load the ROSETTA master from the research ledger")
    parser.add_argument("--inventory", type=Path, default=INVENTORY)
    parser.add_argument("--csv", type=Path, default=CSV_PATH)
    parser.add_argument("--master", type=Path, default=MASTER_PATH)
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument("--skip-master", action="store_true", help="write the CSV only")
    parser.add_argument("--export-registry", action="store_true",
                        help="persist the registry snapshot during authorized issuance")
    args = parser.parse_args(argv)
    if args.export_registry and args.skip_master:
        parser.error("--export-registry requires a master load")

    inventory, snapshot = read_inventory(args.inventory)
    rows = build_rows(inventory, snapshot, registry_path=args.registry,
                      master=args.master if args.master.exists() else None)
    if args.skip_master:
        missing = [row["config_id"] for row in rows if not row.get("ca_id")]
        if missing:
            raise index_db.MasterError(
                f"--skip-master cannot emit unbound configurations without permanent ca_ids: {missing[:5]}"
            )
        stats = None
    else:
        stats = load_master(rows, args.master, registry_path=args.registry,
                            export_registry=args.export_registry)
        rows.sort(key=lambda item: (item["ca_id"] == "", item["ca_id"], item["config_id"]))
    args.csv.parent.mkdir(parents=True, exist_ok=True)
    args.csv.write_text(csv_text(rows), encoding="utf-8", newline="\n")
    for line in gap_report(rows, stats):
        print(line)


if __name__ == "__main__":
    main()
