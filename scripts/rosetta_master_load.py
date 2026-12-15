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
def _assert(conn, row, field: str, value, label: str, source: str = "") -> None:
    """One selected research assertion; the inventory label is kept verbatim in the limitation."""
    conn.execute(
        "INSERT INTO source_assertions (ca_id, field_name, value_text, status, confidence, limitation,"
        " rights_status, is_selected) VALUES (?, ?, ?, 'approximate', 'estimated', ?, 'research_only', 1)",
        (row["ca_id"], field, str(value),
         f"inventory label {label or UNLABELLED}; source {source or 'not stated'}; "
         f"config_id {row['config_id']}; snapshot {row['inventory_snapshot_sha256'][:16]}"))


def _offer(conn, row, market: str, price: dict) -> bool:
    """One market offer. A used-section row never gets one, however precise its date is: its
    price is a historical reference, and a loaded ``list_cash`` offer would make it eligible
    for the selector and pass for a current price. ``valid_from`` is NOT NULL and day-precise
    in the schema, so an offer whose date states no day is not loaded; neither ``as_of`` nor a
    month start is ever substituted. The price itself stays visible in the CSV with its
    stated date."""
    valid_from = price["valid_from"]
    if row["section"] == "used" or not valid_from:
        return False
    label = price["label"]
    tier = "verified" if label == "verified" else ("unknown" if label == UNLABELLED else "approximate")
    conn.execute(
        "INSERT INTO market_offer (ca_id, market, offer_label, availability, currency,"
        " list_price_gross_minor, price_tier, valid_from, valid_from_basis, observed_at,"
        " source_url, rights_status, tco_ready, offer_kind) VALUES (?, ?, 'list', 'unknown', 'EUR',"
        " ?, ?, ?, ?, ?, ?, 'research_only', 0, 'list_cash')",
        (row["ca_id"], market, round(price["value"] * 100), tier, valid_from,
         price["valid_from_basis"], valid_from, price["source_url"]))
    return True


def load_master(rows: list[dict], master: Path = MASTER_PATH) -> dict:
    """Load every schema-valid row into the v2.1 master; skip ids already issued."""
    master = Path(master)
    index_db.migrate(master)
    conn = index_db.connect(master)
    loaded = skipped = blocked = offers_without_day = 0
    high_water = index_db.high_water(conn)
    try:
        existing = {item[0] for item in conn.execute("SELECT ca_id FROM vehicle_config")}
        for row in rows:
            if row["ca_id"] in existing:
                skipped += 1
                continue
            if row["blocked_reason"]:
                blocked += 1
                continue
            # Fields the ledger does not state get the schema's explicit unknown marker,
            # never an invented or borrowed value ("unknown" as shadow_pack does).
            generation = row["generation"] or "unknown"
            variant_slug = slug(".".join(row["config_id"].split(".")[2:]))
            trim = row["trim"] or "unknown"
            with index_db.transaction(conn):
                high_water += 1
                conn.execute("INSERT INTO ca_issuance (seq, ca_id, origin) VALUES (?, ?, 'minted')",
                             (high_water, row["ca_id"]))
                conn.execute(
                    "INSERT INTO vehicle_config (ca_id, make, make_slug, model, model_slug, generation,"
                    " generation_slug, variant_slug, trim_label, vehicle_class, powertrain, drivetrain,"
                    " battery_usable_wh, electric_motor_continuous_power_w,"
                    " electric_motor_peak_power_w, own_weight_kg, max_permissible_mass_kg, wltp_wh_km,"
                    " prod_from, prod_span_status, record_status, own_weight_basis)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'unknown', 'bev', ?, ?, ?, ?, ?, ?, ?, NULL,"
                    " 'unknown', 'research', ?)",
                    (row["ca_id"], row["make"], slug(row["make"]), row["model"], slug(row["model"]),
                     generation, slug(generation), variant_slug, trim, row["drivetrain"],
                     round(float(row["battery_usable_kwh"]) * 1000) if row["battery_usable_kwh"] else None,
                     round(float(row["continuous_power_kw"]) * 1000) if row["continuous_power_kw"] else None,
                     round(float(row["peak_power_kw"]) * 1000) if row["peak_power_kw"] else None,
                     round(float(row["own_weight_kg"])) if row["own_weight_kg"] else None,
                     round(float(row["max_mass_kg"])) if row["max_mass_kg"] else None,
                     round(float(row["wltp_kwh_100km"]) * 10, 3) if row["wltp_kwh_100km"] else None,
                     row["own_weight_schema_basis"]))
                # An assertion is a value the ledger states, with the label of its own
                # field. A substituted unknown marker is not stated, so it gets no
                # assertion; powertrain has no label of its own in the ledger, so it
                # is asserted unlabelled instead of borrowing the make label.
                for name, value, label in (
                        ("make", row["make"], row["make_label"]),
                        ("model", row["model"], row["model_label"]),
                        ("generation", row["generation"], row["generation_label"]),
                        ("variant_slug", variant_slug if row["variant"] else "", row["variant_label"]),
                        ("trim", row["trim"], row["trim_label"]),
                        ("powertrain", "bev", ""),
                        ("drivetrain", row["drivetrain"], row["drivetrain_label"])):
                    if value:
                        _assert(conn, row, f"identity.{name}", value, label)
                for column, field, factor in TECHNICAL:
                    if row[column]:
                        value = round(float(row[column]) * factor)
                        _assert(conn, row, field, value, row[f"{column}_label"], row[f"{column}_source"])
                if row["own_weight_kg"]:
                    _assert(conn, row, "dimensions.own_weight_kg", round(float(row["own_weight_kg"])),
                            row["own_weight_kg_label"], row["own_weight_kg_source"])
                conn.execute(
                    "INSERT INTO production_interval (ca_id, from_state, to_state, evidence_ref,"
                    " rights_status) VALUES (?, 'unknown', 'unknown', ?, 'research_only')",
                    (row["ca_id"], f"inventory:{row['config_id']}"))
                # A used row's price is a dated reference, not a missing day, so it is
                # neither loaded nor counted as an offer without a stated day.
                if row["section"] != "used":
                    for market in ("AT", "DE"):
                        price = row[f"{market.lower()}_price"]
                        if price is not None and not _offer(conn, row, market, price):
                            offers_without_day += 1
            loaded += 1
    finally:
        conn.close()
    if high_water > index_db._logged_high_water(master):
        # The sidecar log must cover every issued number, or a later mint could reuse one.
        # An unchanged mark is not appended again.
        index_db._log_high_water(master, high_water)
    return {"rows": len(rows), "loaded": loaded, "already_loaded": skipped, "blocked": blocked,
            "offers_without_stated_day": offers_without_day, "high_water": high_water}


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
