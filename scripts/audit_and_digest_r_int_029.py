#!/usr/bin/env python3
"""R-INT-029: build the top-200 research-batch digest for batches 6-7 (pilot mode).

Reads the R9 research batches 6-7 and the TOP200 DE/AT/CH registration table,
matches every trim against the existing ledger by hardware identity (make, model
family, powertrain, power, battery/displacement, drivetrain), and emits:

  * data/inventory/rosetta_r_int_029_digest.json
      - "records": new configs to add through the normal ingest path
      - "fills":   pilot fills for existing configs (post-fold)
  * data/autobahn/top200_de_at_ch.json  (extended in place, never recreated)
  * a match report on stdout for review

Research answers are never "verified" (R-INT-025/026 pilot rules). Values are
parsed and weight-adjusted here so the consolidator only applies them.

Beyond the R-INT-028 matcher this adds three narrow identity helpers so existing
hardware is never duplicated:
  * FAMILY_ALIAS: KBA family names that differ from the ledger family
    (e.g. "MG RX6" is the MG HS) match the ledger rows of that family.
  * empty shells (configs with no spec values at all) stay matchable so a
    research trim fills the shell instead of adding a second row.
  * name power/PS tokens (e.g. "1.2 e-Hybrid ... 145 PS") corroborate a match
    when the printed spec power conflicts between sources (106 vs 107 kW).

Usage: python scripts/audit_and_digest_r_int_029.py [--inputs DIR] [--report FILE]
"""
from __future__ import annotations

import argparse
import io
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUTS = ROOT.parent / "derive-inputs"

MAKE_FIX = {
    "citroën": "Citroen", "citroen": "Citroen", "vw": "Volkswagen",
    "mercedes": "Mercedes-Benz", "škoda": "Skoda",
}

PT_MAP = {
    "BEV": "BEV", "PHEV": "PHEV", "HEV": "HEV", "MHEV": "MHEV",
    "ICE_PETROL": "ICE Petrol", "ICE_DIESEL": "ICE Diesel",
}

# batch family -> ledger model names that belong to it (from TOP200 inventory_models),
# plus the model to use when a trim must be added as a new config.
BEV_SPLIT = {
    ("BMW", "X1 (incl. iX1)"): ("iX1", "X1"),
    ("BMW", "5 Series (incl. i5)"): ("i5", "5 Series"),
    ("BMW", "4 Series (incl. i4)"): ("i4", "4 Series"),
    ("BMW", "X3 (incl. iX3)"): ("iX3", "X3"),
    ("BMW", "X2 (incl. iX2)"): ("iX2", "X2"),
    ("Mercedes-Benz", "E-Class"): ("EQE", "E-Class"),
    ("Volvo", "XC40/EX40"): ("EX40", "XC40"),
    ("Ford", "Puma (incl. Gen-E)"): ("Puma Gen-E", "Puma"),
    ("Suzuki", "Vitara (incl. e Vitara)"): ("e Vitara", "Vitara"),
}

# R-INT-029: KBA family name -> ledger family token. The research family name and the
# ledger/model-family name differ for a few KBA entries (e.g. the MG HS is registered
# as "MG RX6"); aliased families match the ledger rows whose model name carries the
# token so existing hardware is filled instead of duplicated.
FAMILY_ALIAS = {
    ("MG", "RX6"): "hs",
}

OFFICIAL_DOMAINS = (
    "volkswagen.at", "volkswagen.de", "volkswagen.com", "volkswagen-newsroom.com",
    "vw-nutzfahrzeuge.at", "bmw.at", "bmw.de", "bmw.com", "mercedes-benz.at",
    "mercedes-benz.de", "mercedes-benz.com", "audi.at", "audi.de", "audi.com",
    "opel.at", "opel.de", "opel.com", "seat.at", "seat.de", "cupraofficial.at",
    "cupraofficial.de", "cupraofficial.com", "skoda.at", "skoda-auto.com",
    "toyota.at", "toyota.de", "hyundai.com", "hyundai.news", "kia.com", "kia.at",
    "ford.at", "ford.de", "ford.com", "volvo.com", "volvocars.com", "mazda.at",
    "mazda.de", "mazda.com", "peugeot.at", "peugeot.de", "peugeot.com",
    "citroen.at", "citroen.de", "citroen.com", "dacia.at", "dacia.de", "dacia.com",
    "renault.at", "renault.de", "renault.com", "group.renault.com", "fiat.at",
    "fiat.de", "fiat.com", "nissan.at", "nissan.de", "nissan.com", "suzuki.at",
    "suzuki.de", "suzuki.com", "porsche.com", "porsche.de", "mg.at", "mg.de",
    "mgmotor.com", "jeep.at", "jeep.de", "jeep.com", "mitsubishi-motors.at",
    "mitsubishi-motors.de", "mitsubishi-motors.com", "mini.at", "mini.de", "mini.com",
    "stats.oesterreich.gv.at", "statistik.at", "kba.de", "auto-schweiz.ch",
    "admin.ch", "bfs.admin.ch",
    # R-INT-029: official domains used by research batches 6-7.
    "mgmotor.de", "polestar.com", "landrover.de", "landrover.com",
    "alfaromeo.de", "alfaromeo.com", "media.stellantis.com", "mazda.eu",
    "leapmotor.net", "ford.ch", "toyota.eu", "porscheholding-newsroom.at",
)


def strip_hidden(obj):
    if isinstance(obj, str):
        return "".join(ch for ch in obj if unicodedata.category(ch) not in ("Cf", "Cc") or ch in "\n\t")
    if isinstance(obj, list):
        return [strip_hidden(x) for x in obj]
    if isinstance(obj, dict):
        return {strip_hidden(k): strip_hidden(v) for k, v in obj.items()}
    return obj


def load_json(p):
    return strip_hidden(json.load(io.open(p, encoding="utf-8")))


def norm_make(raw):
    s = (raw or "").strip()
    return MAKE_FIX.get(s.lower(), s)


def num(s, integer=False):
    """Parse a German-formatted number; return (value, is_range)."""
    if s is None:
        return None, False
    if isinstance(s, (int, float)):
        return float(s), False
    t = str(s).strip()
    # pull the first numeric token(s); detect a range a-b
    t = t.replace("\u2013", "-").replace("\u2014", "-").replace("–", "-")
    m = re.findall(r"\d[\d.,]*", t)
    if not m:
        return None, False

    def conv(tok):
        tok = tok.strip().rstrip(".")
        if "," in tok and "." in tok:
            tok = tok.replace(".", "").replace(",", ".")
        elif "," in tok:
            tok = tok.replace(",", ".")
        elif "." in tok and integer:
            tok = tok.replace(".", "")
        try:
            return float(tok)
        except ValueError:
            return None

    vals = [conv(x) for x in m]
    vals = [v for v in vals if v is not None]
    if not vals:
        return None, False
    # a range like "5,5-6,3" yields two tokens joined by '-'
    is_range = bool(re.search(r"\d\s*-\s*\d", t)) and len(vals) >= 2
    if is_range:
        return round((vals[0] + vals[1]) / 2.0, 4), True
    return vals[0], False


def weight_adjust(value, label):
    """EU/running-order (incl. driver) -> minus 75 kg; DIN/Eigengewicht as is."""
    lab = (label or "").lower()
    asis = ("din", "ohne fahrer", "eigengewicht")
    if any(a in lab for a in asis):
        return value, "as_is"
    eu = ("(eu)", "(eg)", "eg-leergewicht", "leergewicht eu", "eu-leergewicht",
          "fahrbereit", "inkl. fahrer", "mit fahrer", "inkl. 75", "75 kg fahrer",
          "68 kg fahrer", "includes driver", "tatsächliche masse", "running order",
          "betriebserlaubnis", "2007/46", "70/156", "92/21", "95/48", "eu-richtlinie",
          "voller tank", "90% tank", "90 % tank", "tank 90", "unladen weight",
          "kerb weight (eu)", "eg:", "eg ", "(eg", "mit 90", "inkl. fahrer")
    if any(e in lab for e in eu):
        return value - 75.0, "eu_minus_75"
    return value, "as_is"


def consumption(value):
    """Return (l_100km, kwh_100km, is_range) from a consumption string."""
    if value is None:
        return None, None, False
    if isinstance(value, (int, float)):
        return float(value), None, False
    t = str(value)
    l_val = kwh_val = None
    is_range = False
    # split on '+' to separate fuel and electric parts
    for part in re.split(r"\+", t):
        low = part.lower()
        if "kwh" in low:
            v, r = num(part, integer=False)
            if v is not None:
                kwh_val = v
                is_range = is_range or r
        elif "l/100" in low or "l/100km" in low or "liter" in low or re.search(r"\bl\b", low):
            v, r = num(part, integer=False)
            if v is not None:
                l_val = v
                is_range = is_range or r
    if l_val is None and kwh_val is None:
        v, r = num(t, integer=False)
        return v, None, r
    return l_val, kwh_val, is_range


def source_rank(meta):
    url = (meta.get("url") or "").lower()
    if meta.get("class") == "primary" and any(d in url for d in OFFICIAL_DOMAINS):
        return 3, "official"
    return 2, "database"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", default=str(DEFAULT_INPUTS))
    ap.add_argument("--report", default=None)
    args = ap.parse_args()
    inp = Path(args.inputs)

    batches = []
    for i in range(6, 8):
        batches.extend(load_json(inp / f"R9_BATCH_{i}.json"))
    top = load_json(inp / "TOP200_DE_AT_CH.json")

    inv = load_json(ROOT / "data/inventory/consolidated_vehicle_inventory.json")
    cfgs = inv["configurations"]
    by_id = {c["config_id"]: c for c in cfgs}

    # R-INT-029: alias families take their allowed ledger models from the ledger itself
    # (every model of that make whose name carries the alias token), not from the TOP200
    # inventory_models column, which predates the alias mapping.
    alias_models = {}
    for (amk, afam), token in FAMILY_ALIAS.items():
        alias_models[(amk, afam)] = {
            (c["make"], c["model"]) for c in cfgs
            if c["make"] == amk and token in c["model"].lower()
        }

    def disp_of(c):
        for a in c.get("spec_assertions", []):
            if a["field"] == "engine_displacement_cm3":
                return a["value"]
        return None

    # family -> set of ledger (make, model) from TOP200 inventory_models
    fam_models = {}
    for m in top["models"]:
        s = set()
        for im in m.get("inventory_models") or []:
            mk, _, mod = im.partition("|")
            s.add((norm_make(mk), mod))
        fam_models[(m["make"], m["family"])] = s
    fam_models.update(alias_models)

    def cfg_name(c):
        return " ".join(str(c.get(k) or "") for k in ("config_id", "model", "variant", "trim")).lower()

    def cfg_is_phev(c):
        # R-INT-029: the ledger powertrain column is authoritative when set; free-text
        # name tokens are only a fallback for unknown/mislabelled rows. "e-Hybrid" is
        # Stellantis MILD-hybrid branding, so it must not mark a row as PHEV.
        pt = c.get("powertrain")
        if pt == "PHEV":
            return True
        if pt in ("BEV", "MHEV", "HEV", "EREV"):
            return False
        n = cfg_name(c)
        return any(k in n for k in ("plug-in", "phev", "4xe", "xdrive25e", "xdrive30e",
                                    "530e", "550e", "750e", "30e-", "25e-", "tfsi e",
                                    "tfsi-e", "e-tfsi", "300 e", "400 e"))

    def name_power(c):
        n = cfg_name(c)
        m = re.search(r"(\d+(?:[.,]\d+)?)\s*[-]?\s*kw", n)
        if m:
            try:
                return float(m.group(1).replace(",", "."))
            except ValueError:
                return None
        return None

    def cfg_explicit_dt(c):
        n = cfg_name(c)
        if any(k in n for k in ("4matic", "xdrive", "quattro", "allrad", "4drive", "4x4", ".awd", "-awd")):
            return "AWD"
        if any(k in n for k in ("sdrive", ".rwd", "-rwd", "heckantrieb")):
            return "RWD"
        if any(k in n for k in (".fwd", "-fwd", "frontantrieb", "vorderrad")):
            return "FWD"
        return None

    def cfg_is_bev(c):
        # R-INT-029: the ledger powertrain column is authoritative when set; the free-text
        # token scan stays a fallback only (its "elektro" token would otherwise match the
        # German word "Elektromotor" inside hybrid trim names).
        pt = c.get("powertrain")
        if pt == "BEV":
            return True
        if pt in ("PHEV", "MHEV", "HEV", "ICE Petrol", "ICE Diesel", "ICE", "EREV"):
            return False
        n = cfg_name(c)
        return any(k in n for k in ("elektrisch", "electric", "elektro", "e-tron", ".bev",
                                    "edrive", "elettrica", "e-transporter", "gen-e", "ex30",
                                    "ex40", "e-vitara", "eqe", "eqs", "eqa", "eqb"))

    def cfg_fuel(c):
        pt = c.get("powertrain")
        if pt == "ICE Diesel":
            return "diesel"
        if pt == "ICE Petrol":
            return "petrol"
        n = cfg_name(c)
        if any(k in n for k in ("tdi", "diesel", "bluehdi", "ecoblue", "eco-blue", "hdi", "d-4matic", "tdci")):
            return "diesel"
        if any(k in n for k in ("tsi", "tfsi", "benzin", "petrol", "t-gdi", "gdi", "mpi",
                                "firefly", "ecoboost", "puretech", "tce", "super", "otto")):
            return "petrol"
        return None

    def is_shell(c):
        """R-INT-029: a config with no spec value at all carries no hardware statement;
        it stays matchable for any powertrain so research fills the shell instead of
        creating a second row for the same car."""
        s = c.get("specs") or {}
        return all(s.get(k) is None for k in (
            "electric_continuous_power_kw", "electric_peak_power_kw", "system_power_kw",
            "combustion_power_kw", "battery_usable_kwh", "battery_gross_kwh",
            "battery_unspecified_kwh", "wltp_consumption_kwh_100km",
            "measured_consumption_kwh_100km", "wltp_consumption_l_100km",
            "wltp_range_km", "measured_range_km", "at_own_weight_kg", "curb_weight_kg",
            "gross_vehicle_weight_kg", "wltp_co2_g_km", "wltp_co2_weighted_g_km",
            "phev_discharged_l_100km"))

    def name_powers(text):
        """Loose power/PS tokens from a name string (e.g. '107-145' or '145 PS')."""
        toks = set()
        for m in re.finditer(r"(?<![\d.])(\d{2,3}(?:[.,]\d)?)(?![\d])", text or ""):
            try:
                v = float(m.group(1).replace(",", "."))
            except ValueError:
                continue
            if 40 <= v <= 700:
                toks.add(v)
        return toks

    def gearbox_pref(trim_l, cname):
        t_auto = any(k in trim_l for k in ("edc", "dct", "automatik", "cvt", "tiptronic", "steptronic"))
        t_man = any(k in trim_l for k in ("schaltgetriebe", "manuell", "manual"))
        c_auto = any(k in cname for k in ("edc", "dct", "automatik", "cvt", "tiptronic", "steptronic"))
        if t_auto and c_auto:
            return 2
        if t_man and not c_auto:
            return 2
        return 0

    def batch_fuel(pt, fields, trim):
        if pt == "BEV":
            return "electric"
        if pt == "ICE Diesel":
            return "diesel"
        fv = str((fields.get("fuel") or {}).get("value") or "").lower()
        if "diesel" in fv:
            return "diesel"
        if any(k in fv for k in ("benzin", "super", "petrol", "otto")):
            return "petrol"
        tl = trim.lower()
        if any(k in tl for k in ("tdi", "diesel", "bluehdi", "ecoblue", "hdi", "200d", "220d",
                                 "300d", "20d", "23d", "40d", "18d", "118d", "120d", "520d",
                                 "540d", "320d", "318d", "450 d", "400 d", "300 d", "220 d", "200 d")):
            return "diesel"
        return "petrol"

    report = []
    records = []
    fills = {}
    stats = Counter()

    def enrich(meta, derived=False):
        m = dict(meta)
        rank, rank_name = source_rank(meta)
        if derived:
            m["confidence"], m["source_rank"], m["source_rank_name"] = "derived", 1, "derived"
        elif rank_name == "official":
            m["confidence"], m["source_rank"], m["source_rank_name"] = "secondary", 3, "official"
        else:
            m["confidence"], m["source_rank"], m["source_rank_name"] = "secondary-low", 2, "database"
        return m

    def add_fill(cid, field, value, meta, kind):
        f = fills.setdefault(cid, {"config_id": cid, "values": {}})
        f["values"][field] = {
            "value": value, "kind": kind, "class": meta.get("class"),
            "confidence": meta.get("confidence"), "source_rank": meta.get("source_rank"),
            "source_rank_name": meta.get("source_rank_name"),
            "url": meta.get("url"), "quote": meta.get("quote"),
            "label": meta.get("label"), "market": meta.get("market"),
            "date": meta.get("date"),
        }

    for e in batches:
        bmake = e["make"]
        family = e["family"]
        rank = e["rank"]
        allowed = fam_models.get((bmake, family))
        if allowed is None:
            for (tmk, tfam), s in fam_models.items():
                if tfam == family:
                    allowed = s
                    break
        allowed = allowed or set()

        for t in e["trims"]:
            trim = t["trim"]
            fields = t["fields"]
            pt_raw = (fields.get("powertrain") or {}).get("value")
            pt = PT_MAP.get(pt_raw)
            # per-trim make for SEAT / Cupra
            make = norm_make(bmake)
            if bmake == "SEAT / Cupra":
                make = "Cupra" if re.search(r"\bcupra\b", trim, re.I) else "SEAT"

            pk_meta = fields.get("peak_power_kw") or {}
            pk, _ = num(pk_meta.get("value"), integer=True)
            batt_meta = fields.get("battery_usable_kwh") or {}
            batt, _ = num(batt_meta.get("value"))
            disp_meta = fields.get("displacement_ccm") or {}
            disp, _ = num(disp_meta.get("value"), integer=True)
            dt_meta = fields.get("drivetrain") or {}
            dt_raw = (dt_meta.get("value") or "").lower()
            if any(x in dt_raw for x in ("allrad", "4x4", "4wd", "awd", "4matic", "xdrive", "quattro", "4drive")):
                dt = "AWD"
            elif any(x in dt_raw for x in ("vorderrad", "front", "fwd")):
                dt = "FWD"
            elif any(x in dt_raw for x in ("hinterrad", "heck", "rwd")):
                dt = "RWD"
            else:
                dt = None

            # ---- match against existing configs ----
            bfuel = batch_fuel(pt, fields, trim)
            trim_l = trim.lower()
            best = None
            best_score = -1
            for c in cfgs:
                if c["make"] != make:
                    continue
                if (c["make"], c["model"]) not in allowed:
                    continue
                cpt = c.get("powertrain")
                is_phev = cfg_is_phev(c)
                is_bev = cfg_is_bev(c)
                cname = cfg_name(c)
                shell = is_shell(c)
                if pt == "BEV":
                    if not shell and (not is_bev or is_phev):
                        continue
                elif pt == "PHEV":
                    if not shell and (not is_phev or is_bev):
                        continue
                elif pt in ("MHEV", "HEV", "ICE Petrol", "ICE Diesel"):
                    if not shell:
                        if is_phev or is_bev:
                            continue
                        if cpt not in ("MHEV", "HEV", "ICE Petrol", "ICE Diesel", "ICE", None, "unknown", "unspecified"):
                            continue
                        cfuel = cfg_fuel(c)
                        if cfuel is not None and bfuel != "electric" and cfuel != bfuel:
                            continue
                else:
                    continue
                s = c.get("specs", {})
                # power match (spec power, else name power for empty shells)
                if pt == "BEV":
                    cpows = [s.get("electric_peak_power_kw")]
                elif pt in ("PHEV", "HEV"):
                    cpows = [s.get("system_power_kw"), s.get("combustion_power_kw")]
                else:
                    cpows = [s.get("combustion_power_kw"), s.get("system_power_kw")]
                cpows = [p for p in cpows if p is not None]
                used_name_power = False
                if not cpows:
                    np_ = name_power(c)
                    if np_ is not None:
                        cpows = [np_]
                        used_name_power = True
                score = 10
                if shell:
                    # no hardware statement in the ledger row: matched by family/fuel/
                    # drivetrain only, ranked below real spec matches
                    score -= 2
                elif pk is not None and cpows and any(abs(pk - p) <= max(3.0, 0.02 * p) for p in cpows):
                    pass
                else:
                    # R-INT-029 name-token fallback: the printed spec power conflicts
                    # between sources (e.g. 106 vs 107 kW) or the trim carries no kW at
                    # all (e.g. "225 PS"), but the variant name carries the same figure,
                    # so the row is the same hardware.
                    t_toks = name_powers(trim)
                    n_toks = name_powers(cname)
                    if not t_toks or not n_toks or not any(
                        any(abs(t - nt) <= max(3.0, 0.02 * nt) for nt in n_toks) for t in t_toks
                    ):
                        continue
                    score -= 2
                if used_name_power:
                    score -= 1
                if cpt == pt:
                    score += 1
                if "historical" in cname or "discontinued" in cname:
                    score -= 4
                if any(y in cname for y in ("2026", "2025", "at-lineup", "my2026")):
                    score += 2
                if "my2024" in cname and re.search(r"2\. generation|ab 11/2025|2025|2026", trim, re.I):
                    score -= 5
                score += gearbox_pref(trim_l, cname)
                # battery / displacement corroboration
                cbatt = s.get("battery_usable_kwh") or s.get("battery_gross_kwh") or s.get("battery_unspecified_kwh")
                if pt in ("BEV", "PHEV") and batt is not None and cbatt is not None:
                    if abs(batt - cbatt) > 2.5:
                        continue
                    score += 3
                cdisp = disp_of(c)
                if pt in ("ICE Petrol", "ICE Diesel", "MHEV", "HEV") and disp is not None and cdisp is not None:
                    if abs(disp - cdisp) > 120:
                        continue
                    score += 3
                # drivetrain: an explicit name marker (4MATIC/xDrive/quattro/sDrive) is a
                # hard constraint; an inferred ledger drivetrain only penalises a mismatch.
                cdt = c.get("drivetrain")
                edt = cfg_explicit_dt(c)
                if dt and edt and dt != edt:
                    continue
                if dt and cdt:
                    if dt != cdt:
                        score -= 3
                    else:
                        score += 2
                if score > best_score:
                    best_score = score
                    best = c

            # ---- parse all ledger values for this trim ----
            values = {}  # ledger_field -> (value, meta, kind)

            def put(field, value, meta, kind, derived=False):
                if value is None or meta is None:
                    return
                values[field] = (value, enrich(meta, derived), kind)

            if pk is not None and pk_meta:
                if pt == "BEV":
                    put("electric_peak_power_kw", pk, pk_meta, "spec")
                elif pt in ("PHEV", "HEV"):
                    lab = (pk_meta.get("label") or "").lower()
                    put("system_power_kw", pk, pk_meta, "spec")
                else:
                    put("combustion_power_kw", pk, pk_meta, "spec")
            ec_meta = fields.get("electric_continuous_power_kw") or {}
            ec, _ = num(ec_meta.get("value"), integer=True)
            if ec is not None:
                put("electric_continuous_power_kw", ec, ec_meta, "spec")
            if disp is not None:
                put("engine_displacement_cm3", disp, disp_meta, "assertion")
            fuel_meta = fields.get("fuel") or {}
            if fuel_meta.get("value"):
                put("fuel_type", str(fuel_meta["value"]), fuel_meta, "spec")
            if batt is not None:
                lab = (batt_meta.get("label") or "").lower()
                if ("brutto" in lab or "gross" in lab) and "netto" not in lab and "net" not in lab:
                    put("battery_gross_kwh", batt, batt_meta, "spec")
                elif "nominal" in lab or "nenn" in lab:
                    put("battery_unspecified_kwh", batt, batt_meta, "spec")
                else:
                    put("battery_usable_kwh", batt, batt_meta, "spec")
            ow_meta = fields.get("own_weight_kg") or {}
            ow, _ = num(ow_meta.get("value"), integer=True)
            if ow is not None:
                adj, how = weight_adjust(ow, ow_meta.get("label"))
                put("at_own_weight_kg", adj, ow_meta, "spec")
            gw_meta = fields.get("gross_vehicle_weight_kg") or {}
            gw, _ = num(gw_meta.get("value"), integer=True)
            if gw is not None:
                glab = (gw_meta.get("label") or "").lower()
                gw_derived = "aus leergewicht" in glab or "nicht direkt gedruckt" in glab
                put("gross_vehicle_weight_kg", gw, gw_meta, "spec", derived=gw_derived)
            cons_meta = fields.get("wltp_consumption") or {}
            l100, kwh100, crange = consumption(cons_meta.get("value"))
            if l100 is not None:
                put("wltp_consumption_l_100km", l100, cons_meta, "spec", derived=crange)
            if kwh100 is not None:
                put("wltp_consumption_kwh_100km", kwh100, cons_meta, "spec", derived=crange)
            dep_meta = fields.get("wltp_consumption_depleted") or {}
            dep, _ = num(dep_meta.get("value"))
            if dep is not None:
                put("phev_discharged_l_100km", dep, dep_meta, "spec")
            co2_meta = fields.get("wltp_co2_g_km") or {}
            co2, co2range = num(co2_meta.get("value"), integer=True)
            if co2 is not None:
                lab = (co2_meta.get("label") or "").lower()
                if pt == "PHEV" or "gewichtet" in lab or "weighted" in lab:
                    put("wltp_co2_weighted_g_km", co2, co2_meta, "spec", derived=co2range)
                else:
                    put("wltp_co2_g_km", co2, co2_meta, "spec", derived=co2range)
            rng_meta = fields.get("wltp_range_km") or {}
            rng, _ = num(rng_meta.get("value"), integer=True)
            if rng is not None:
                put("wltp_range_km", rng, rng_meta, "spec")
            # prices
            for pf, market, cur in (("price_at_eur", "AT", "EUR"),
                                    ("price_de_eur", "DE", "EUR"),
                                    ("price_ch_chf", "CH", "CHF")):
                pm = fields.get(pf)
                if not pm or pm.get("value") is None:
                    continue
                pv, _ = num(pm.get("value"), integer=True)
                if pv is None:
                    continue
                lab = (pm.get("label") or "").lower()
                basis = "ab" if re.search(r"\bab\b|ab-preis|start|ab ", lab) else "list"
                values[pf] = (pv, pm, "price")

            if best is not None:
                cid = best["config_id"]
                for field, (value, meta, kind) in values.items():
                    add_fill(cid, field, value, meta, kind)
                stats["matched_trims"] += 1
                report.append(f"MATCH rank{rank} {make} {family} | {trim[:60]} -> {cid} (score {best_score})")
            else:
                # new config
                model = family
                if (make, family) in BEV_SPLIT:
                    bev_m, ice_m = BEV_SPLIT[(make, family)]
                    model = bev_m if pt == "BEV" else ice_m
                model = re.sub(r"\s*\(incl\..*?\)", "", model).strip()
                # multi-model families: detect from trim
                if family == "MINI Cooper/Countryman/Aceman":
                    model = "Countryman" if "countryman" in trim.lower() else ("Aceman" if "aceman" in trim.lower() else "Cooper")
                elif family == "Volkswagen Transporter/Multivan" or (make == "Volkswagen" and family == "Transporter/Multivan"):
                    model = "Multivan" if "multivan" in trim.lower() else ("e-Transporter" if pt == "BEV" else "Transporter")
                elif family == "Mercedes-Benz V-Class/Vito" or (make == "Mercedes-Benz" and family == "V-Class/Vito"):
                    model = "Vito" if "vito" in trim.lower() else "V-Class"
                elif family == "Citroën C3 (incl. Aircross)" or (make == "Citroen" and family == "C3 (incl. Aircross)"):
                    model = "C3 Aircross" if "aircross" in trim.lower() else "C3"
                elif family == "Kia Ceed (incl. XCeed/ProCeed)" or (make == "Kia" and family == "Ceed (incl. XCeed/ProCeed)"):
                    model = "XCeed" if "xceed" in trim.lower() else ("ProCeed" if "proceed" in trim.lower() else "Ceed")
                elif family == "Mitsubishi Space Star/Mirage":
                    model = "Space Star"
                elif family == "Ford Transit/Tourneo Custom":
                    model = "Tourneo Custom" if "tourneo" in trim.lower() else "Transit Custom"
                elif family == "Ford Transit/Tourneo":
                    model = "Tourneo" if "tourneo" in trim.lower() else "Transit"
                elif family == "Ford Transit Connect":
                    model = "Transit Connect"
                elif family == "Citroën C5 (incl. Aircross/C5 X)" or (make == "Citroen" and family == "C5 (incl. Aircross/C5 X)"):
                    model = "C5 Aircross" if "aircross" in trim.lower() else "C5 X"
                elif family == "Citroën C4 (incl. C4 X)" or (make == "Citroen" and family == "C4 (incl. C4 X)"):
                    model = "C4 X" if "c4 x" in trim.lower() else "C4"
                # R-INT-029 multi-model / renamed families (batches 6-7)
                elif family == "Citroën Jumpy/SpaceTourer" or (make == "Citroen" and family == "Jumpy/SpaceTourer"):
                    model = "SpaceTourer" if "spacetourer" in trim.lower() else "Jumpy"
                elif family == "Volvo 60 Series (S60/V60)":
                    model = "V60" if "v60" in trim.lower() else "S60"
                elif family == "Fiat Panda (incl. Grande Panda)":
                    tl_ = trim.lower()
                    model = "Grande Panda" if "grande panda" in tl_ else ("Pandina" if "pandina" in tl_ else "Panda")
                elif family == "Ford Capri (EV)":
                    model = "Capri"
                elif family == "Toyota Proace":
                    model = "Proace City" if "proace city" in trim.lower() else "Proace"
                elif family == "Mercedes-Benz Citan":
                    tl_ = trim.lower()
                    model = "EQT" if ("eqt" in tl_ or "ecitan" in tl_) else "Citan"
                elif (make, family) in FAMILY_ALIAS:
                    # ledger/market family name for KBA-renamed families (MG RX6 = MG HS)
                    model = family.split("/")[-1]
                    model = {"RX6": "HS"}.get(model, model)

                # variant: engine designation from trim (drop make/model prefix)
                variant = trim
                for pref in (make, model):
                    variant = re.sub(re.escape(pref), "", variant, flags=re.I).strip()
                variant = re.sub(r"^\s*[-–,(]+\s*", "", variant).strip()
                variant = variant[:90] or "Standard"

                my_meta = fields.get("model_year") or {}
                my, _ = num(my_meta.get("value"), integer=True)
                my = int(my) if my else None

                specs = {}
                spec_meta = {}
                assertions = {}
                assertion_meta = {}
                mos = []
                for field, (value, meta, kind) in values.items():
                    if kind == "spec":
                        specs[field] = value
                        spec_meta[field] = meta
                    elif kind == "assertion":
                        assertions[field] = value
                        assertion_meta[field] = meta
                    elif kind == "price":
                        market = {"price_at_eur": "AT", "price_de_eur": "DE", "price_ch_chf": "CH"}[field]
                        cur = "CHF" if field == "price_ch_chf" else "EUR"
                        lab = (meta.get("label") or "").lower()
                        basis = "ab" if re.search(r"\bab\b|ab-preis|start|ab ", lab) else "list"
                        mos.append({
                            "market": market, "currency": cur, "price_value": value,
                            "price_basis": basis, "price_date": meta.get("date"),
                            "vat_status": "brutto_incl_vat", "source_url": meta.get("url") or "",
                            "source_id": "R-INT-029", "source_ids": ["R-INT-029"],
                            "note": meta.get("label"), "kind": "list_price_observation",
                        })
                src_id = f"R-INT-029:b{rank}:{make}:{model}:{variant[:40]}"
                records.append({
                    "source_id": src_id, "make": make, "model_raw": model,
                    "variant_raw": variant, "trim_raw": trim, "generation_raw": None,
                    "model_year": my, "powertrain": pt, "powertrain_raw": pt_raw, "drivetrain": dt,
                    "body_style": None, "specs": specs, "spec_meta": spec_meta,
                    "assertions": assertions, "assertion_meta": assertion_meta,
                    "market_observations": mos, "family": family, "rank": rank,
                })
                stats["new_trims"] += 1
                report.append(f"NEW   rank{rank} {make} {model} | {pt} {pk}kW | {trim[:70]}")

    # top200 data file (family ranks + registrations + sources): R-INT-028 created it;
    # R-INT-029 only extends it in place (never recreates), keeping every stored field.
    autobahn = ROOT / "data/autobahn"
    autobahn.mkdir(parents=True, exist_ok=True)
    top_path = autobahn / "top200_de_at_ch.json"
    existing_top = None
    if top_path.exists():
        try:
            existing_top = json.loads(top_path.read_text(encoding="utf-8"))
        except Exception:
            existing_top = None
    if existing_top is None:
        top_path.write_text(json.dumps(top, ensure_ascii=False, indent=1), encoding="utf-8")
        stats["top200_models_added"] = 0
    else:
        have = {(m.get("make"), m.get("family")) for m in existing_top.get("models") or []}
        added_models = [m for m in top.get("models") or [] if (m.get("make"), m.get("family")) not in have]
        if added_models:
            existing_top["models"] = (existing_top.get("models") or []) + added_models
            existing_top["models"].sort(key=lambda m: m.get("rank") or 0)
            for k, v in top.items():
                if k != "models" and k not in existing_top:
                    existing_top[k] = v
            top_path.write_text(json.dumps(existing_top, ensure_ascii=False, indent=1), encoding="utf-8")
        stats["top200_models_added"] = len(added_models)

    digest = {
        "schema_version": 1,
        "work_order": "R-INT-029",
        "summary": dict(stats),
        "records": records,
        "fills": list(fills.values()),
    }
    out = ROOT / "data/inventory/rosetta_r_int_029_digest.json"
    out.write_text(json.dumps(digest, ensure_ascii=False, indent=1), encoding="utf-8")

    rep = "\n".join(report)
    if args.report:
        Path(args.report).write_text(rep, encoding="utf-8")
    print(rep)
    print("SUMMARY", dict(stats), "records", len(records), "fills", len(fills))


if __name__ == "__main__":
    main()
