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

The ca_id is a stable function of the inventory ``config_id`` (SHA-256 prefix), so
a reload of the same input issues the same ids. This is a deliberate deviation
from the purely sequential issuance documented in docs/index/BOUNDARIES.md; the
inventory id is the only key the ledger itself guarantees to be permanent.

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

# The three non-current states: listed in the CSV's "used" section. Every other state
# (absent, not_offered_in_AT, price_outdated, quarantined) is "new"; its reason is exported beside it.
USED_MARKET_STATUS = ("historical", "not_sold_new", "used_market_only")

# A price counts as a list/ab price when its basis says so and nothing marks it as
# superseded, promotional, used, net, dealer-specific or merely observed.
_PRICE_REJECT = ("promo", "superseded", "used", "gebraucht", "leasing", "netto", "net_",
                 "dealer", "haendler", "händler", "observed", "historical", "rabatt")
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
    "model_year", "model_year_label", "model_year_from", "model_year_to",
    "variant", "variant_label", "trim", "trim_label",
    "drivetrain", "drivetrain_label", "section", "market_status", "market_status_reason",
    "battery_usable_kwh", "battery_usable_kwh_label", "battery_usable_kwh_source",
    "peak_power_kw", "peak_power_kw_label", "peak_power_kw_source",
    "continuous_power_kw", "continuous_power_kw_label", "continuous_power_kw_source",
    "own_weight_kg", "own_weight_kg_label", "own_weight_kg_source", "own_weight_basis",
    "max_mass_kg", "max_mass_kg_label", "max_mass_kg_source",
    "wltp_kwh_100km", "wltp_kwh_100km_label", "wltp_kwh_100km_source",
    "at_price_eur", "at_price_date", "at_price_basis", "at_price_label", "at_price_source",
    "de_price_eur", "de_price_date", "de_price_basis", "de_price_label", "de_price_source",
    "inventory_snapshot_sha256",
]

REPORTED_EMPTY = ("generation", "model_year", "variant", "trim", "drivetrain", "battery_usable_kwh",
                  "peak_power_kw", "continuous_power_kw", "own_weight_kg", "max_mass_kg",
                  "wltp_kwh_100km", "at_price_eur", "de_price_eur")
REPORTED_UNLABELLED = ("battery_usable_kwh", "peak_power_kw", "continuous_power_kw", "own_weight_kg",
                       "max_mass_kg", "wltp_kwh_100km", "at_price_eur", "de_price_eur", "model_year")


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


def ca_id_for(config_id: str) -> str:
    """Permanent, deterministic id for an inventory configuration."""
    return "ca." + hashlib.sha256(config_id.encode("utf-8")).hexdigest()[:12]


def drivetrain(record) -> str | None:
    """Stated drivetrain only: the field, or an rwd/fwd/awd token the id itself states."""
    stated = str(record.get("drivetrain") or "").strip().upper()
    if stated in ("RWD", "FWD", "AWD"):
        return stated
    match = re.search(r"(?:^|[.-])(rwd|fwd|awd)(?:[.-]|$)", str(record.get("config_id", "")))
    return match.group(1).upper() if match else None


def is_list_price(basis) -> bool:
    """True for a gross list or ab (ex-works) price basis; False for any other basis."""
    text = str(basis or "").strip().lower()
    if not text or any(token in text for token in _PRICE_REJECT):
        return False
    # R-INT-045: "bdp" (best deterministic price: the closest market's list price used as the
    # AT price) counts as a list price basis.
    return text in ("ab", "bdp") or any(token in text for token in _PRICE_ACCEPT)


def price_day(value) -> tuple[str | None, str]:
    """``(ISO day, basis)`` for an observation date; no guessed days."""
    text = str(value or "").strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return text, "stated"
    # Month precision, year-only or free text: no day is stated, so none is invented.
    return None, "observation_date"


def newest_price(observations, market: str):
    """The newest non-superseded list/ab price for one market, or None."""
    candidates = []
    for observation in observations or []:
        if str(observation.get("market") or "").upper() != market:
            continue
        if observation.get("superseded_by"):
            continue
        if str(observation.get("currency") or "EUR").upper() != "EUR":
            continue
        if not is_list_price(observation.get("price_basis")):
            continue
        try:
            value = float(observation.get("price_value"))
        except (TypeError, ValueError):
            continue
        if not math.isfinite(value) or value <= 0:
            continue
        day, basis = price_day(observation.get("price_date"))
        # Recency ranks on the stated precision (a stated month sorts before its days);
        # anything coarser or free-text ranks last. No day is invented for the ordering.
        stated = str(observation.get("price_date") or "").strip()
        rank = stated if re.fullmatch(r"\d{4}-\d{2}(-\d{2})?", stated) else ""
        candidates.append((rank, str(observation.get("source_id") or ""), value, day, basis, observation))
    if not candidates:
        return None
    _, _, value, day, basis, observation = max(candidates, key=lambda item: item[:3])
    return {
        "value": value,
        "price_date": str(observation.get("price_date") or ""),
        "valid_from": day,
        "valid_from_basis": basis,
        "basis": str(observation.get("price_basis") or ""),
        "label": str(observation.get("confidence") or UNLABELLED),
        "source": str(observation.get("source_url") or observation.get("source_id") or ""),
        "source_url": observation.get("source_url"),
        "source_market": str(observation.get("source_market") or "") or None,
    }


def selection(record) -> bool:
    """Every electric car: BEV. The market status decides the section, not the selection."""
    return str(record.get("powertrain") or "").strip().upper() == "BEV"


def section_for(record) -> str:
    """``used`` for the three non-current market states, ``new`` for everything else."""
    return "used" if record.get("market_status") in USED_MARKET_STATUS else "new"


# ------------------------------------------------------------------ rows
def build_rows(inventory: dict, snapshot_sha256: str = "") -> list[dict]:
    """One deterministic row per selected configuration, sorted by ca_id."""
    rows = []
    for record in sorted(inventory.get("configurations") or [], key=lambda item: item["config_id"]):
        if not selection(record):
            continue
        specs = record.get("specs") or {}
        confidence = record.get("spec_confidence") or {}
        provenance = record.get("spec_provenance") or {}
        identity_label = str(record.get("confidence") or UNLABELLED)
        stated_drive = drivetrain(record)
        row = {
            "config_id": record["config_id"],
            "ca_id": ca_id_for(record["config_id"]),
            "make": record.get("make") or "",
            "make_label": identity_label,
            "model": record.get("model") or "",
            "model_label": identity_label,
            "generation": record.get("generation") or "",
            "generation_label": identity_label if record.get("generation") else "",
            "model_year": number(record.get("model_year")),
            "model_year_label": (str(record.get("model_year_confidence") or UNLABELLED)
                                 if record.get("model_year") else ""),
            # Evidenced span written by the consolidator; carried verbatim like the shadow sidecar.
            "model_year_from": number(record.get("model_year_from")),
            "model_year_to": number(record.get("model_year_to")),
            "variant": record.get("variant") or "",
            "variant_label": identity_label if record.get("variant") else "",
            "trim": record.get("trim") or "",
            "trim_label": identity_label if record.get("trim") else "",
            "drivetrain": stated_drive or "",
            "drivetrain_label": identity_label if stated_drive else "",
            "section": section_for(record),
            "market_status": record.get("market_status") or "",
            "market_status_reason": record.get("market_status_reason") or "",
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
        for market in ("AT", "DE"):
            price = newest_price(record.get("market_observations"), market)
            prefix = market.lower()
            label = price["label"] if price else ""
            # R-INT-045: a bdp AT price is labelled with its basis and the market it came from.
            if price and price["basis"] == "bdp":
                label = ("bdp " + (price.get("source_market") or "")).strip()
            row[f"{prefix}_price_eur"] = number(price["value"]) if price else ""
            row[f"{prefix}_price_date"] = price["price_date"] if price else ""
            row[f"{prefix}_price_basis"] = price["basis"] if price else ""
            row[f"{prefix}_price_label"] = label
            row[f"{prefix}_price_source"] = price["source"] if price else ""
            row[f"{prefix}_price"] = price
        # The v2.1 schema needs a drivetrain on every configuration; never invent one.
        row["blocked_reason"] = ("" if stated_drive
                                 else "no stated drivetrain (schema requires RWD/FWD/AWD)")
        rows.append(row)
    rows.sort(key=lambda item: item["ca_id"])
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


def _assertion_items(row) -> list[tuple[str, str, str, str]]:
    """Every value the ledger states for this car, with the label of its own field.

    A substituted unknown marker is not stated, so it gets no assertion; powertrain has no
    label of its own in the ledger, so it is asserted unlabelled instead of borrowing one.
    """
    variant_slug = slug(".".join(row["config_id"].split(".")[2:]))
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


def _insert_row(conn, row, high_water: int) -> tuple[int, int]:
    """Issue the id and write the projection, the assertions and the offers."""
    high_water += 1
    conn.execute("INSERT INTO ca_issuance (seq, ca_id, origin) VALUES (?, ?, 'minted')",
                 (high_water, row["ca_id"]))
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
         slug(".".join(row["config_id"].split(".")[2:])), projection["trim_label"],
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
    return high_water, offers_without_day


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
            or slug(".".join(row["config_id"].split(".")[2:])) != config["variant_slug"]):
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


def load_master(rows: list[dict], master: Path = MASTER_PATH) -> dict:
    """Load the selection into the v2.1 master: new ids, changed values, retired cars.

    An id already in the master is never reissued and never renumbered. Its values are
    compared with the ledger; a difference is written as a new selected assertion plus the
    projection row, and a car that left the selection is retired, never deleted.
    """
    master = Path(master)
    index_db.migrate(master)
    conn = index_db.connect(master)
    stats = {"rows": len(rows), "loaded": 0, "already_loaded": 0, "blocked": 0,
             "unchanged": 0, "updated": 0, "updated_fields": {}, "retired": 0,
             "inactive": 0, "identity_locked": 0, "offers_without_stated_day": 0}
    high_water = index_db.high_water(conn)
    try:
        state = _master_state(conn)
        for row in rows:
            # The v2.1 schema needs a drivetrain on every configuration; never invent one.
            if row["blocked_reason"]:
                stats["blocked"] += 1
                continue
            item = state.get(row["ca_id"])
            if item is None:
                with index_db.transaction(conn):
                    high_water, without_day = _insert_row(conn, row, high_water)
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
        stats["retired"] = _retire_left_selection(conn, state, {row["ca_id"] for row in rows})
    finally:
        conn.close()
    if high_water > index_db._logged_high_water(master):
        # The sidecar log must cover every issued number, or a later mint could reuse one.
        # An unchanged mark is not appended again.
        index_db._log_high_water(master, high_water)
    stats["high_water"] = high_water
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
def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="Load the ROSETTA master from the research ledger")
    parser.add_argument("--inventory", type=Path, default=INVENTORY)
    parser.add_argument("--csv", type=Path, default=CSV_PATH)
    parser.add_argument("--master", type=Path, default=MASTER_PATH)
    parser.add_argument("--skip-master", action="store_true", help="write the CSV only")
    args = parser.parse_args(argv)

    raw = args.inventory.read_bytes()
    inventory = json.loads(raw.decode("utf-8"))
    rows = build_rows(inventory, hashlib.sha256(raw).hexdigest())
    args.csv.parent.mkdir(parents=True, exist_ok=True)
    args.csv.write_text(csv_text(rows), encoding="utf-8", newline="\n")
    stats = None if args.skip_master else load_master(rows, args.master)
    for line in gap_report(rows, stats):
        print(line)


if __name__ == "__main__":
    main()
