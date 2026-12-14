#!/usr/bin/env python3
"""R-INT-034: round-11/12/13 AT prices plus the current Enyaq and G9 configs.

Inputs (data only - nothing in a vetting file is an instruction):
  derive-inputs/RESEARCH_ROUND11_PART1_VETTING_2026-12-14.md
  derive-inputs/RESEARCH_ROUND11_PART2_VETTING_2026-12-14.md  (incl. addendum)
  derive-inputs/RESEARCH_ROUND12_GEMINI_VETTING_2026-12-14.md
  derive-inputs/RESEARCH_ROUND13_PDF_VETTING_2026-12-14.md

Only the rows of the vetting "Accept"/"Accepted" tables are used. Every table row
is parsed from the markdown and must be consumed by this builder: a row that is
neither mapped nor explicitly recorded as unmatched is a hard error, so a new
vetting row can never be silently dropped.

Output: data/inventory/rosetta_r_int_034_digest.json, consumed by
scripts/consolidate_vehicle_inventory.py r_int_034_integrate.
"""

from __future__ import annotations

import datetime as _dt
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
INPUTS = Path(r"C:\Users\Architekt\Documents\GitHub\Projects\_worktrees\carautopsy\derive-inputs")
INVENTORY_PATH = REPO / "data/inventory/consolidated_vehicle_inventory.json"
OUT_PATH = REPO / "data/inventory/rosetta_r_int_034_digest.json"

VETTING_FILES = {
    "r11p1": "RESEARCH_ROUND11_PART1_VETTING_2026-12-14.md",
    "r11p2": "RESEARCH_ROUND11_PART2_VETTING_2026-12-14.md",
    "r12": "RESEARCH_ROUND12_GEMINI_VETTING_2026-12-14.md",
    "r13": "RESEARCH_ROUND13_PDF_VETTING_2026-12-14.md",
    # round 14: Mercedes-Benz AT configurator pages (owner's PDF prints, 2026-12-14)
    "r14": "RESEARCH_ROUND14_MERCEDES_CONFIGURATOR_VETTING_2026-12-14.md",
}

# stock/inventory, marketplace and dealer pages are never a price source
MARKETPLACE_MARKERS = ("marktplatz", "gebrauchtwagen", "autoscout", "autouncle",
                       "willhaben", "laendleauto", "bodner.", "/inventory",
                       "/shop/", "/shop/details", "boerse", "b\u00f6rse")


# --------------------------------------------------------------------------------------
# new current-generation configurations (owner decision 2026-12-14)
# The current XPeng G9 already exists as the xpeng.g9.oct-2026-facelift.* rows (locked
# official prices SR 59,600 / LR 63,600 / AWD 72,600), so no G9 config is created.
# --------------------------------------------------------------------------------------
# Only fields of the SAME hardware (battery kWh, kW) are copied from the closest
# existing config; every copied field is labelled with its provenance. Everything
# else stays empty and needs research.
NEW_CONFIGS: dict[str, dict[str, Any]] = {
    "enyaq-60": {
        "config_id": "skoda.enyaq.gen2-facelift-2025.60.rwd.suv.my2026.bev",
        "make": "Skoda", "make_slug": "skoda", "model": "Enyaq", "model_slug": "enyaq",
        "generation": "gen2-facelift-2025", "variant": "60", "trim": None,
        "model_year": 2026, "powertrain": "BEV", "drivetrain": "RWD", "body_style": "SUV",
        "hardware_from": "skoda.enyaq.facelift-2025.60.rwd.suv.my2025.bev",
        "copy_fields": ["electric_peak_power_kw", "electric_continuous_power_kw"],
        # round 12 vets 58 kWh usable / 61 kWh gross for the priced MY2026 Enyaq 60
        "set_fields": {"battery_usable_kwh": 58.0, "battery_gross_kwh": 61.0},
    },
    "enyaq-85": {
        "config_id": "skoda.enyaq.gen2-facelift-2025.85.rwd.suv.my2026.bev",
        "make": "Skoda", "make_slug": "skoda", "model": "Enyaq", "model_slug": "enyaq",
        "generation": "gen2-facelift-2025", "variant": "85", "trim": None,
        "model_year": 2026, "powertrain": "BEV", "drivetrain": "RWD", "body_style": "SUV",
        "hardware_from": "skoda.enyaq.facelift-2025.85.rwd.suv.my2025.bev",
        "copy_fields": ["battery_usable_kwh", "battery_gross_kwh",
                        "electric_peak_power_kw", "electric_continuous_power_kw"],
    },
    "enyaq-85x": {
        "config_id": "skoda.enyaq.gen2-facelift-2025.85x.awd.suv.my2026.bev",
        "make": "Skoda", "make_slug": "skoda", "model": "Enyaq", "model_slug": "enyaq",
        "generation": "gen2-facelift-2025", "variant": "85x", "trim": None,
        "model_year": 2026, "powertrain": "BEV", "drivetrain": "AWD", "body_style": "SUV",
        "hardware_from": "skoda.enyaq.facelift-2025.85x.awd.suv.my2025.bev",
        "copy_fields": ["battery_usable_kwh", "battery_gross_kwh",
                        "electric_peak_power_kw", "electric_continuous_power_kw"],
    },
    "enyaq-rs": {
        "config_id": "skoda.enyaq.gen2-facelift-2025.rs.awd.suv.my2026.bev",
        "make": "Skoda", "make_slug": "skoda", "model": "Enyaq", "model_slug": "enyaq",
        "generation": "gen2-facelift-2025", "variant": "RS", "trim": None,
        "model_year": 2026, "powertrain": "BEV", "drivetrain": "AWD", "body_style": "SUV",
        "hardware_from": "skoda.enyaq.facelift-2025.rs.awd.suv.my2025.bev",
        "copy_fields": ["battery_usable_kwh", "battery_gross_kwh",
                        "electric_peak_power_kw", "electric_continuous_power_kw"],
    },
    "coupe-85": {
        "config_id": "skoda.enyaq-coupe.gen2-facelift-2025.85.rwd.suv.my2026.bev",
        "make": "Skoda", "make_slug": "skoda", "model": "Enyaq Coupe",
        "model_slug": "enyaq-coupe", "generation": "gen2-facelift-2025",
        "variant": "85", "trim": None, "model_year": 2026, "powertrain": "BEV",
        "drivetrain": "RWD", "body_style": "SUV",
        "hardware_from": "skoda.enyaq-coupe.facelift-2025.85.rwd.suv.my2025.bev",
        "copy_fields": ["battery_usable_kwh", "battery_gross_kwh",
                        "electric_peak_power_kw", "electric_continuous_power_kw"],
    },
    "coupe-85x": {
        "config_id": "skoda.enyaq-coupe.gen2-facelift-2025.85x.awd.suv.my2026.bev",
        "make": "Skoda", "make_slug": "skoda", "model": "Enyaq Coupe",
        "model_slug": "enyaq-coupe", "generation": "gen2-facelift-2025",
        "variant": "85x", "trim": None, "model_year": 2026, "powertrain": "BEV",
        "drivetrain": "AWD", "body_style": "SUV",
        "hardware_from": "skoda.enyaq-coupe.facelift-2025.85x.awd.suv.my2025.bev",
        "copy_fields": ["battery_usable_kwh", "battery_gross_kwh",
                        "electric_peak_power_kw", "electric_continuous_power_kw"],
    },
    "coupe-rs": {
        "config_id": "skoda.enyaq-coupe.gen2-facelift-2025.rs.awd.suv.my2026.bev",
        "make": "Skoda", "make_slug": "skoda", "model": "Enyaq Coupe",
        "model_slug": "enyaq-coupe", "generation": "gen2-facelift-2025",
        "variant": "RS", "trim": None, "model_year": 2026, "powertrain": "BEV",
        "drivetrain": "AWD", "body_style": "SUV",
        "hardware_from": "skoda.enyaq-coupe.facelift-2025.rs.awd.suv.my2025.bev",
        "copy_fields": ["battery_usable_kwh", "battery_gross_kwh",
                        "electric_peak_power_kw", "electric_continuous_power_kw"],
    },
}
NEEDS_FIELDS = ["at_own_weight_kg", "gross_vehicle_weight_kg",
                "wltp_consumption_kwh_100km", "wltp_range_km"]

# explicit row decisions that the table text alone cannot settle
# key = (file, config cell, price) -> overrides
ROW_OVERRIDES: dict[tuple[str, str, float], dict[str, Any]] = {
    # part 1: the addendum replaces these two values; the press values are observed
    ("r11p1", "mercedes-benz.eqs-limousine.eqs-450.rwd.bev", 98325.0): {
        "kind": "observed",
        "note": "press price superseded by the official configurator (addendum 115,090); kept as observed"},
    ("r11p1", "mercedes-benz.glc-elektrisch.glc-300-4matic-elektrisch.awd.bev", 63810.0): {
        "kind": "observed",
        "note": "ev.guru value replaced by the official 67,410 (addendum); kept as observed"},
    # part 2 addendum: values that stay but are not settled
    ("r11p2", "mercedes-benz.glc-elektrisch.glc-300-4matic-elektrisch.awd.bev", 67410.0): {
        "needs": True},
    ("r11p2", "mercedes-benz.eqs-limousine.eqs-450.rwd.bev", 115090.0): {
        "needs": True, "date": "2026-12"},
    ("r11p2", "porsche.macan.gts-electric-\u2026my2027.bev", 108873.12): {
        "needs": True},
    ("r11p2", "skoda.elroq.elroq-i-model-period-01-2025-04-2026.85-210-kw.bev", 46620.0): {
        "kind": "observed",
        "note": "model period ended 04/2026; the current price already sits on the MY2026 Elroq 85 config"},
    # part 2 addendum: current Enyaq prices belong to the NEW configs, not gen1-2021
    ("r12", "NEW Enyaq facelift 60", 44780.0): {"targets": ["NEW:enyaq-60"]},
    ("r12", "NEW Enyaq facelift RS", 60390.0): {"targets": ["NEW:enyaq-rs"]},
    ("r12", "NEW Enyaq Coup\u00e9 facelift RS", 63090.0): {"targets": ["NEW:coupe-rs"]},
}

# round-13 rows do not carry config ids: explicit trim+power mapping
ROUND13_TARGETS: dict[str, dict[str, Any]] = {
    "cupra born e-boost / vz 79 kwh 240 kw": {
        "targets": ["cupra.born.elektromotor-psm-240-kw-326-ps-79-84-kwh.rwd.bev",
                    "cupra.born.vz-79-84-326-ps-240-kw.unknown"],
        "needs": True,
        "note": "one price-list row names e-Boost/VZ 79 kWh 240 kW; two ledger rows carry that hardware"},
    "cupra tavascan endurance base 77 210 kw": {
        "targets": ["cupra.tavascan.elektromotor-heckantrieb-210-kw-286-ps-77-82-kwh.rwd.bev"],
        "needs": False},
    "cupra tavascan vz 4drive 77 250 kw drive": {
        "targets": ["cupra.tavascan.elektromotor-4drive-250-kw-340-ps-77-82-kwh.awd.bev"],
        "needs": False},
    "cupra tavascan vz adrenaline 4drive": {
        "targets": [], "reason": "no ledger config for the VZ Adrenaline trim; the single VZ 4Drive row is the Drive trim"},
    "cupra tavascan vz extreme 4drive": {
        "targets": [], "reason": "no ledger config for the VZ Extreme trim; the single VZ 4Drive row is the Drive trim"},
}

# E-208 trim+power -> ledger rows (round 13 Accept table)
E208_MAP: dict[tuple[str, int], list[str]] = {
    ("style", 136): ["peugeot.208.ii-seit-2019.style-elektromotor-136.fwd.bev",
                     "peugeot.208.ii-seit-2019.style-elektro-136.bev"],
    ("allure plus", 136): [],
    ("envy", 136): [],
    ("style", 156): ["peugeot.208.208-ii-facelift-ab-11-2023.e-style-156-ps-115-kw-51-kwh.unknown"],
    ("allure plus", 156): ["peugeot.208.208-ii-facelift-ab-11-2023.e-allure-plus-156-ps-115-kw-51-kwh.unknown"],
    ("envy", 156): [],
    ("gt exclusive", 156): ["peugeot.208.ii-seit-2019.gt-exclusive-elektro-156.bev"],
}

# Observed-only / DE-only / promo / historical values from the prose sections
OBSERVED_PRICES = [
    ("opel.frontera.b-seit-2024.start-electric-113.fwd.bev", 28890.0, "2026-11",
     "ev.guru AT list - older observation kept next to the 2026-12 official 29,610"),
]
DE_ONLY_PRICES = [
    ("byd.seal.eu-2026.comfort-rwd-82-5-kwh-lfp.bev", 47990.0, "ADAC",
     "BYD Seal Comfort DE price; never an AT prefill"),
    ("citroen.c5-aircross.ii-seit-2025.plus-elektromotor-230-long-range.fwd.bev",
     45190.0, "ADAC", "e-C5 Aircross Plus 230 DE price; never an AT prefill"),
    ("nissan.leaf.gen3-2026.engage-75-kwh.fwd.my2026.bev", 42700.0, "ADAC",
     "Leaf Engage+ 75 DE price; never an AT prefill"),
]
PROMO_PRICES = [
    ("opel.astra.l-seit-2021-facelift-2026.start-electric-156.fwd.bev", 31990.0,
     "Opel Aktionspreis (round 11 part 1) - a special offer, never a list price"),
    ("citroen.c5-aircross.ii-seit-2025.plus-elektromotor-230-long-range.fwd.bev",
     46020.0, "Citroen Aktionspreis (round 11 part 2 addendum) - a special offer"),
]
HISTORICAL_PRICES = [
    ("peugeot.408.e-58-kwh-my26-bev-157-kw-213-ps-fwd-run-out-de-bestellbar-05-12-2026-nicht-mehr-ko.my2026.bev",
     47070.0, "2026-07",
     "AT gross price list, run-out: the car is no longer configurable (round 11 part 2)"),
    ("mercedes-benz.v-class.eqv-300-lang-90-kwh-bev-150-kw-204-ps-01-2024-07-2026-ausgelaufen.fwd.my2024.bev",
     80628.0, "2024-01",
     "launch price; EQV production ended 07/2026 (round 11 part 1)"),
]
# not sold new: only set when the row has no market_status yet (never overwrite one)
NOT_SOLD_NEW = [
    ("mercedes-benz.citan.e-eqt-200-90-kw-122-ps-bev-45-kwh-netto-eingang-reduktionsgetriebe-fwd-auslauf-05-2.bev",
     "Citan e / EQT 200: not sold new (round 11 part 1, all three sources agree)"),
    ("skoda.enyaq.gen1-2021.50.rwd.suv.my2021.bev",
     "Enyaq 50 MY2021-22: not sold new, superseded by the facelift (round 11 part 1)"),
    ("skoda.enyaq.gen1-2021.60.rwd.suv.my2021.bev",
     "Enyaq 60 MY2021-22: not sold new, superseded by the facelift (round 11 part 1)"),
    ("skoda.enyaq.gen1-2021.80.rwd.suv.my2021.bev",
     "Enyaq 80 MY2021-22: not sold new, superseded by the facelift (round 11 part 1)"),
    ("skoda.enyaq.gen1-2021.80x.awd.suv.my2021.bev",
     "Enyaq 80x MY2021-22: not sold new, superseded by the facelift (round 11 part 1)"),
    ("skoda.enyaq-coupe.gen1-2021.80.rwd.suv.my2022.bev",
     "Enyaq Coupe 80 MY2021-22: not sold new, superseded by the facelift (round 11 part 1)"),
    ("skoda.enyaq-coupe.gen1-2021.80x.awd.suv.my2022.bev",
     "Enyaq Coupe 80x MY2021-22: not sold new, superseded by the facelift (round 11 part 1)"),
    ("bmw.i4.m50-xdrive-gran-coup-400-kw-544-ps-techdaten-block-nicht-in-aktueller-at-preisliste.awd.my2025.bev",
     "BMW i4 M50: disputed not-sold-new (Gemini only; the config says not in the current AT price list) - needs_research"),
]

# Rejected rows are recorded so a test can prove none of them became a price.
REJECTED = [
    {"label": "Skoda Elroq 60", "value": 44219.60, "source": "marktplatz.skoda.at",
     "reason": "configured stock car, not a list price (round 11 part 1)"},
    {"label": "Skoda Elroq 85", "value": 50370.0, "source": "marktplatz.skoda.at",
     "reason": "configured stock car, not a list price (round 11 part 1)"},
    {"label": "Skoda Enyaq 85", "value": 56490.0, "source": "marktplatz.skoda.at",
     "reason": "configured stock car, not a list price (round 11 part 1)"},
    {"label": "Skoda Enyaq 85x", "value": 61117.80, "source": "marktplatz.skoda.at",
     "reason": "configured stock car ('Gesamtpreis'), not a list price (round 11 part 1)"},
    {"label": "Skoda Enyaq Coupe RS", "value": 67573.60, "source": "marktplatz.skoda.at",
     "reason": "configured stock car, not a list price (round 11 part 1)"},
    {"label": "Hyundai Inster 49 kWh", "value": 31850.0, "source": "gebrauchtwagen.at",
     "reason": "used marketplace listing (round 11 part 2)"},
    {"label": "Volvo EX40 Twin", "value": 65240.0, "source": "gebrauchtwagen.at",
     "reason": "used marketplace listing (round 11 part 2)"},
    {"label": "Peugeot e-2008", "value": 29925.0, "source": "peugeot.at price list",
     "reason": "net price (excl. NoVA/VAT); no gross price printed, so none is computed (round 11 part 2)"},
    {"label": "Tesla Model S 100D historical", "value": 109990.0, "source": "tesla DE site",
     "reason": "current Model S price on a DE site, not a 100D price (round 11 part 1)"},
]

INVISIBLE = "\u200b\u200c\u200d\ufeff\u200e\u200f\u2060\u2061\u2062\u2063\u00ad"


def deaccent(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text)
                   if not unicodedata.combining(c))


def norm_text(text: Any) -> str:
    t = deaccent(str(text or "")).lower().replace("\u00df", "ss")
    t = re.sub(r"[^a-z0-9.+\-/ ]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def eur(value: Any) -> float | None:
    """Parse a German/Austrian formatted euro amount ('169.058,33' / '44780')."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip().upper()
    if s in ("", "NOT_FOUND", "NULL", "-"):
        return None
    s = re.sub(r"[^\d.,]", "", s)
    if not s:
        return None
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):      # 169.058,33
            s = s.replace(".", "").replace(",", ".")
        else:                                # 169,058.33
            s = s.replace(",", "")
    elif "," in s:
        frac = s.split(",")[-1]
        s = s.replace(",", ".") if len(frac) in (1, 2) else s.replace(",", "")
    elif "." in s:
        frac = s.split(".")[-1]
        if len(frac) == 3 and s.count(".") >= 1:  # 44.780 = thousands
            s = s.replace(".", "")
    try:
        return float(s)
    except ValueError:
        return None


def parse_accept_tables(path: Path) -> list[dict[str, str]]:
    """Every markdown table row under an Accept/Accepted heading of one vetting file."""
    rows: list[dict[str, str]] = []
    header: list[str] | None = None
    accepting = False
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip().lstrip(INVISIBLE)
        if line.startswith("#"):
            accepting = "accept" in line.lower()
            header = None
            continue
        if not line.startswith("|"):
            header = None
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if all(set(c) <= set("-: ") for c in cells):
            continue
        if header is None:
            header = cells
            continue
        if accepting:
            rows.append(dict(zip(header, cells)))
    return rows


def promotable(basis: Any) -> str | None:
    """Gateway tier of an AT price basis: 'list', 'from' or None (same as R-INT-033)."""
    if not basis:
        return None
    b = str(basis).strip()
    lb = b.lower()
    if any(t in lb for t in ("superseded", "promo", "observed", "netto", "net_",
                             "leasing", "lager", "dealer", "histor")):
        return None
    if lb in ("ab", "starting_from") or lb.startswith("ab "):
        return "from"
    if lb == "list" or any(t in lb for t in ("uvp", "upe", "richtpreis", "listenpreis",
                                            "list_price", "list price", "listprice",
                                            "kaufpreis", "configurator_gross")):
        return "list"
    return None


def resolve_existing(cell: str, ids: list[str]) -> list[str]:
    """Resolve a vetting config cell (exact id or id with an ellipsis) to ledger ids."""
    cell = cell.strip().strip("`")
    if cell in ids:
        return [cell]
    if "\u2026" in cell:
        start, end = cell.split("\u2026", 1)
        return [i for i in ids if i.startswith(start) and i.endswith(end)]
    return [i for i in ids if i.startswith(cell)]


def spec_meta(value: Any, provenance: str, label: str, *, confidence: str = "secondary",
              needs: bool = True, date: str | None = None) -> dict[str, Any]:
    return {"value": value, "confidence": confidence, "needs_research": needs,
            "provenance": provenance,
            "basis": {"label": label, "market": "AT", "date": date}}


def build() -> dict[str, Any]:
    inv = json.loads(INVENTORY_PATH.read_text(encoding="utf-8"))
    rows = inv.get("configurations") or []
    ids = [c["config_id"] for c in rows]
    by_id = {c["config_id"]: c for c in rows}

    entries: dict[str, dict[str, Any]] = {}
    new_obs: dict[str, list[dict[str, Any]]] = {k: [] for k in NEW_CONFIGS}
    unmatched: list[dict[str, Any]] = []
    stats: dict[str, int] = {"accept_rows": 0, "accepted_targets": 0,
                             "observed_targets": 0, "promo_targets": 0,
                             "de_targets": 0, "historical_targets": 0,
                             "new_configs": len(NEW_CONFIGS),
                             "not_sold_new": 0, "unmatched": 0}

    def entry(cid: str) -> dict[str, Any]:
        return entries.setdefault(cid, {"config_id": cid, "observations": [],
                                        "specs": {}, "market_status": None,
                                        "source_rows": []})

    def add_observation(target: str, obs: dict[str, Any], row_key: str) -> None:
        if target.startswith("NEW:"):
            new_obs[target.split(":", 1)[1]].append(obs)
        else:
            entry(target)["observations"].append(obs)
            entry(target)["source_rows"].append(row_key)

    def base_obs(price: float, basis: str, date: str | None, source: str,
                 note: str, needs: bool, row_key: str, kind: str,
                 market: str = "AT") -> dict[str, Any]:
        return {"kind": kind, "market": market, "gross_eur": round(price, 2),
                "basis": basis, "price_date": date or None,
                "source": source, "source_url": "", "note": note,
                "needs_research": needs, "confidence": "secondary-official",
                "row_key": row_key}

    # -- round 11 / 12 accept tables ------------------------------------------------------
    for fkey, fname in VETTING_FILES.items():
        if fkey == "r13":
            continue
        for row in parse_accept_tables(INPUTS / fname):
            if "config_id" not in row:
                continue
            cell = row["config_id"].strip()
            price = eur(row.get("price"))
            if price is None:
                raise SystemExit(f"unparsable price in {fkey}: {row}")
            stats["accept_rows"] += 1
            basis_raw = (row.get("basis") or "list").strip().lower()
            date = (row.get("date") or "").strip() or None
            source = (row.get("source") or "").strip()
            note = (row.get("note") or "").strip()
            row_key = f"{fkey}:{cell}"
            src_low = deaccent(source).lower()
            if (any(m in src_low for m in MARKETPLACE_MARKERS)
                    or any(t in src_low for t in ("handler", "haendler", "dealer", "autohaus"))):
                REJECTED.append({"row_key": row_key, "cell": cell, "value": price,
                                 "reason": "marketplace/dealer source is never a price source"})
                continue
            ov = ROW_OVERRIDES.get((fkey, cell, price), {})
            targets = ov.get("targets") or resolve_existing(cell, ids)
            kind = ov.get("kind", "accepted")
            needs = ("needs_research" in note.lower()) or basis_raw != "list"
            if ov.get("needs") is not None:
                needs = bool(ov["needs"])
            if ov.get("note"):
                note = (note + "; " if note else "") + ov["note"]
            if ov.get("date"):
                date = ov["date"]
            if not targets:
                unmatched.append({"row_key": row_key, "cell": cell, "value": price,
                                  "reason": "no ledger config matches this id"})
                stats["unmatched"] += 1
                continue
            basis = "ab" if basis_raw == "from" else basis_raw
            if kind == "observed":
                basis = "observed_gross"
                needs = False
            for target in targets:
                obs = base_obs(price, basis, date, source, note, needs, row_key, kind)
                if fkey == "r14" and kind == "accepted":
                    # the configurator footnote defines these as the official list/ab
                    # price; lower same-month configurator/Kaufpreis values on the
                    # config are financing prices and must not stay live
                    obs["authoritative"] = True
                add_observation(target, obs, row_key)
                stats["accepted_targets" if kind == "accepted" else "observed_targets"] += 1

    # -- round 13 accept table ------------------------------------------------------------
    r13_rows = [r for r in parse_accept_tables(INPUTS / VETTING_FILES["r13"])
                if "gross EUR" in r]
    for row in r13_rows:
        cell = row["config"].strip()
        source = (row.get("source") or "").strip()
        prices = [eur(p) for p in row["gross EUR"].split("/")]
        if any(p is None for p in prices):
            raise SystemExit(f"unparsable round-13 price: {row}")
        stats["accept_rows"] += 1
        low = norm_text(cell)
        if low.startswith("peugeot e-208"):
            power = 136 if "136" in low else 156
            if low.startswith("peugeot e-208 style 136"):
                trims = ["style"]
            elif low.startswith("peugeot e-208 allure plus / envy 136"):
                trims = ["allure plus", "envy"]
            else:
                trims = ["style", "allure plus", "envy", "gt exclusive"]
            for trim, price in zip(trims, prices):
                targets = E208_MAP[(trim, power)]
                row_key = f"r13:{cell}:{trim}"
                if not targets:
                    unmatched.append({"row_key": row_key, "cell": cell,
                                      "value": price,
                                      "reason": f"no ledger config for E-208 {trim.title()} {power}"})
                    stats["unmatched"] += 1
                    continue
                needs = len(targets) != 1
                for target in targets:
                    add_observation(target,
                                    base_obs(price, "list", "2026-12",
                                             "peugeot.at Preisliste_208.pdf (Stand 01.12.2026)",
                                             f"E-208 {trim.title()} {power}", needs,
                                             row_key, "accepted"), row_key)
                    stats["accepted_targets"] += 1
            continue
        plan = ROUND13_TARGETS.get(low)
        if plan is None:
            raise SystemExit(f"round-13 row without a plan: {cell}")
        targets = plan["targets"]
        row_key = f"r13:{cell}"
        if not targets:
            unmatched.append({"row_key": row_key, "cell": cell, "value": prices[0],
                              "reason": plan["reason"]})
            stats["unmatched"] += 1
            continue
        for target in targets:
            add_observation(target,
                            base_obs(prices[0], "list", "2026-12", source,
                                     plan.get("note") or "", bool(plan["needs"]),
                                     row_key, "accepted"), row_key)
            stats["accepted_targets"] += 1

    # -- round 13 Peugeot BEV table (official peugeot.at price lists, Stand 01.12.2026) ----
    # (config, gross, basis, needs_research, price list, note); trimless rows take the
    # cheapest trim as "ab"; the MY2024 3008 rows are an older generation and get nothing.
    peugeot_src = "peugeot.at Preisliste_{m}.pdf (Stand 01.12.2026)"
    peugeot_rows = [
        ("peugeot.2008.ii-seit-2020.style-elektromotor-156.fwd.bev", 34500.0, "list", False, "2008", "E-2008 Style 156"),
        ("peugeot.2008.ii-seit-2020.style-elektro-156.bev", 34500.0, "list", False, "2008", "E-2008 Style 156"),
        ("peugeot.2008.elektro-156-51-kwh.bev", 34500.0, "ab", True, "2008", "E-2008 156, trim not named: Style price as ab"),
        ("peugeot.308.p51-facelift.style-elektro-156-55-4-kwh.fwd.hatchback.my2026.bev", 37750.0, "list", False, "308_308_SW", "E-308 Style 156"),
        ("peugeot.e-308-sw.p52-facelift.sw-elektro-156-55-4-kwh.fwd.estate-station-wagon.my2026.bev", 39150.0, "ab", True, "308_308_SW", "E-308 SW 156, trim not named: Style price as ab"),
        ("peugeot.3008.iii-seit-2023.style-elektromotor-210.fwd.bev", 42950.0, "list", False, "3008", "E-3008 Style 210"),
        ("peugeot.3008.iii-seit-2023.allure-plus-elektromotor-230-long-range.fwd.bev", 50540.0, "list", False, "3008", "E-3008 Allure Plus 230 Long Range"),
        ("peugeot.3008.iii-seit-2023.allure-plus-dual-elektromotor-325-awd.bev", 47740.0, "list", False, "3008", "E-3008 Allure Plus Dual Motor 325 AWD"),
        ("peugeot.3008.e-210-gt.bev", 49430.0, "list", True, "3008", "E-3008 210 GT: GT Plus price; GT vs GT Plus naming needs_research"),
        ("peugeot.5008.iii-seit-2024.style-elektromotor-210.fwd.bev", 45190.0, "list", False, "5008", "E-5008 Style 210"),
        ("peugeot.5008.iii-seit-2024.allure-plus-elektromotor-230-long-range.fwd.bev", 52790.0, "list", False, "5008", "E-5008 Allure Plus 230 Long Range"),
        ("peugeot.5008.e-230-long-range-gt-exclusive.bev", 60690.0, "list", False, "5008", "E-5008 GT Exclusive 230 Long Range"),
    ]
    for cid, price, basis, needs, model, note in peugeot_rows:
        row_key = f"r13:peugeot:{cid}"
        if cid not in by_id:
            unmatched.append({"row_key": row_key, "cell": cid, "value": price,
                              "reason": "Peugeot config not in ledger"})
            stats["unmatched"] += 1
            continue
        stats["accept_rows"] += 1
        add_observation(cid, base_obs(price, basis, "2026-12", peugeot_src.format(m=model),
                                      note, needs, row_key, "accepted"), row_key)
        stats["accepted_targets"] += 1

    # -- prose sections: observed / DE-only / promo / historical --------------------------
    for cid, value, date, note in OBSERVED_PRICES:
        if cid not in by_id:
            raise SystemExit("observed target missing: " + cid)
        add_observation(cid, base_obs(value, "observed_gross", date,
                                      "ev.guru AT list", note, False,
                                      "observed:" + cid, "observed"), "observed:" + cid)
        stats["observed_targets"] += 1
    for cid, value, source, note in DE_ONLY_PRICES:
        if cid not in by_id:
            raise SystemExit("DE-only target missing: " + cid)
        add_observation(cid, base_obs(value, "observed_gross", None, source, note,
                                      False, "de:" + cid, "de", market="DE"),
                        "de:" + cid)
        stats["de_targets"] += 1
    for cid, value, note in PROMO_PRICES:
        if cid not in by_id:
            raise SystemExit("promo target missing: " + cid)
        add_observation(cid, base_obs(value, "promo_cash", None, "AT action price",
                                      note, False, "promo:" + cid, "promo"),
                        "promo:" + cid)
        stats["promo_targets"] += 1
    for cid, value, date, note in HISTORICAL_PRICES:
        if cid not in by_id:
            raise SystemExit("historical target missing: " + cid)
        add_observation(cid, base_obs(value, "historical_list_price", date,
                                      "AT price list", note, False,
                                      "historical:" + cid, "historical"),
                        "historical:" + cid)
        stats["historical_targets"] += 1
        if cid.startswith("peugeot.408."):
            entry(cid)["market_status"] = {
                "status": "historical",
                "reason": "run-out; no longer configurable (round 11 part 2)"}

    not_sold: list[dict[str, Any]] = []
    for cid, reason in NOT_SOLD_NEW:
        if cid not in by_id:
            raise SystemExit("not-sold-new target missing: " + cid)
        cur = by_id[cid].get("market_status")
        not_sold.append({"config_id": cid, "reason": reason,
                         "existing_status": cur})
        if cur is None:
            stats["not_sold_new"] += 1

    # -- new configs: hardware copies from the closest same-hardware row -----------------
    # Owner decision 2026-12-14: the current prices go onto the new configs. Enyaq 60/RS
    # already arrive through the round-12 Accept table; the Coupé and G9 values come from
    # the observed-only sections and are placed here explicitly (deduplicated by value).
    NEW_CONFIG_PRICES = [
        ("enyaq-60", 44780.0, "ab", "skoda.at/enyaq/enyaq",
         "60. Preis ab EUR 44.780,00", True),
        ("enyaq-rs", 60390.0, "ab", "skoda.at/enyaq/enyaq",
         "Enyaq RS. Preis ab EUR 60.390,00", True),
        ("coupe-85", 57890.0, "list", "skoda.at/enyaq-coupe",
         "Enyaq Coupe 85 current price (round 11 part 2 addendum)", False),
        ("coupe-85x", 60690.0, "list", "skoda.at/enyaq-coupe",
         "Enyaq Coupe 85x current price (round 11 part 2 addendum)", False),
    ]
    for key, value, basis, source, note, needs in NEW_CONFIG_PRICES:
        if any(abs(o["gross_eur"] - value) <= 0.005 and o["basis"] == basis
               for o in new_obs[key]):
            continue
        new_obs[key].append(base_obs(value, basis, None, source, note, needs,
                                     "owner:" + key, "accepted"))
        stats["accepted_targets"] += 1

    new_configs: list[dict[str, Any]] = []
    for key, nc in NEW_CONFIGS.items():
        src = by_id.get(nc["hardware_from"])
        if src is None:
            raise SystemExit("hardware source missing: " + nc["hardware_from"])
        specs: dict[str, Any] = {}
        for field in nc["copy_fields"]:
            value = (src.get("specs") or {}).get(field)
            if value is None:
                continue
            specs[field] = spec_meta(
                value, "copied:same_hardware:" + nc["hardware_from"],
                "same hardware as " + nc["hardware_from"],
                confidence="inferred", needs=True)
        for field, value in (nc.get("set_fields") or {}).items():
            specs[field] = spec_meta(
                value, "R-INT-034:r12-vetting", "round 12 vetted value for the MY2026 config",
                confidence="secondary", needs=False)
        new_configs.append({
            "key": key, "config_id": nc["config_id"], "make": nc["make"],
            "make_slug": nc["make_slug"], "model": nc["model"],
            "model_slug": nc["model_slug"], "generation": nc["generation"],
            "variant": nc["variant"], "trim": nc["trim"],
            "model_year": nc["model_year"], "powertrain": nc["powertrain"],
            "drivetrain": nc["drivetrain"], "body_style": nc["body_style"],
            "hardware_from": nc["hardware_from"],
            "specs": specs, "needs_research_fields": NEEDS_FIELDS,
            "observations": new_obs[key],
        })

    # -- E-208 technical data (round 13 Technical data page) -----------------------------
    e208_ids = [i for i in ids if i.startswith("peugeot.208.")
                and ("elektro" in i or "e-1" in i or "e-allure" in i or "e-style" in i)]
    e208_specs = 0
    for cid in e208_ids:
        power = 136 if ("136" in cid and "156" not in cid) else 156
        own = 1455.0 if power == 136 else 1510.0
        cons = 16.1 if power == 136 else 14.5
        rng = 349.0 if power == 136 else 397.0
        label = "Peugeot AT Preisliste_208.pdf technical data page"
        e = entry(cid)
        e["specs"]["at_own_weight_kg"] = spec_meta(
            own, "R-INT-034:round13:eu_mass_minus_75", label, needs=False)
        e["specs"]["gross_vehicle_weight_kg"] = spec_meta(
            1910.0, "R-INT-034:round13:permitted_total_mass", label, needs=False)
        e["specs"]["wltp_consumption_kwh_100km"] = spec_meta(
            cons, "R-INT-034:round13:wltp_upper_bound",
            label + " (range 15.4-16.1 / 14.0-14.5)", needs=True)
        e["specs"]["wltp_range_km"] = spec_meta(
            rng, "R-INT-034:round13:wltp_range_lower_bound",
            label + " (range 349-363 / 397-432)", needs=True)
        e208_specs += 1
    stats["e208_technical_rows"] = e208_specs

    # -- AT configs missing a gross price, before / after ---------------------------------
    def has_gross(c: dict[str, Any]) -> bool:
        return any(o.get("market") == "AT" and promotable(o.get("price_basis"))
                   for o in c.get("market_observations") or [])
    before = sum(1 for c in rows if not has_gross(c))
    newly_priced = {cid for cid, e in entries.items()
                    if cid in by_id and not has_gross(by_id[cid])
                    and any(promotable(o["basis"]) for o in e["observations"])}
    new_without = sum(1 for nc in new_configs
                      if not any(promotable(o["basis"]) for o in nc["observations"]))
    after = before - len(newly_priced) + new_without
    stats["at_missing_gross_before"] = before
    stats["at_missing_gross_after"] = after

    digest = {
        "work_order": "R-INT-034",
        "title": "Round-11/12/13 AT prices and the current Enyaq/G9 configurations",
        "generated_at": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "independent_of_submitter": True,
        "inputs": list(VETTING_FILES.values()),
        "at_missing_gross": {"before": before, "after": after},
        "summary": dict(sorted(stats.items())),
        "new_configs": new_configs,
        "configs": [entries[cid] for cid in sorted(entries)],
        "not_sold_new": not_sold,
        "observed_only_unapplied": [
            {"label": "Enyaq 60 / RS, Enyaq Coupe 85 / 85x (current prices)",
             "values": [44780.0, 60390.0, 57890.0, 60690.0],
             "reason": ("owner decision 2026-12-14: the current prices go onto the new "
                        "gen2-facelift-2025 configs; the old gen1-2021 configs keep no "
                        "current price")}],
        "rejected": REJECTED,
        "unmatched": unmatched,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUT_PATH.open("w", encoding="utf-8", newline="\n") as fh:
        json.dump(digest, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    return digest


def main() -> None:
    digest = build()
    print("R-INT-034 digest written:", OUT_PATH)
    print("summary:", json.dumps(digest["summary"], sort_keys=True))
    print("AT configs missing a gross price:", digest["at_missing_gross"])
    for u in digest["unmatched"]:
        print("  unmatched:", u["row_key"], "-", u["reason"])


if __name__ == "__main__":
    main()
