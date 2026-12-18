"""Delta gate for European BEV admissions. No network access or catalogue writes."""
from __future__ import annotations

import argparse
from collections import Counter
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import re
import sqlite3
import subprocess
from urllib.parse import urlsplit

from rosetta_readiness import readiness_blockers

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/inventory"
LEDGER = DATA / "consolidated_vehicle_inventory.json"
REVIEWS = DATA / "admission/reviews.json"
TECH = ("electric_peak_power_kw", "electric_continuous_power_kw", "curb_weight_kg",
        "gross_vehicle_weight_kg", "wltp_consumption_kwh_100km")
BATTERIES = ("battery_gross_kwh", "battery_usable_kwh")
IDENTITY = ("make", "model", "generation", "variant", "trim", "drivetrain", "body_style")
NON_BEV = {"ice", "ice petrol", "ice diesel", "hev", "phev", "mhev", "erev", "super", "super plus"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(row):
    raw = json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def positive(n):
    return type(n) in (float, int) and math.isfinite(n) and n > 0


def key(value):
    # Preserve semantic "plus" distinctions (e.g. Pro+ vs Pro) while
    # treating cosmetic punctuation as equivalent (Pro+ == Pro Plus).
    text = str(value or "").replace("+", " plus ").casefold()
    return re.sub(r"[\W_]", "", text)


def indexed(doc):
    rows = doc["configurations"]
    result = {r["config_id"]: r for r in rows}
    require(len(rows) == len(result) and all(isinstance(k, str) and k.strip() for k in result),
            "blank or duplicate config_id")
    return result


def engine_check(row, market, price, effective):
    from build_r_int_010_tco_suite import build_engine_payload, tco_engine
    payload = build_engine_payload(row, market, price, "wltp_combined",
                                   row["specs"]["wltp_consumption_kwh_100km"])
    # Smoke calculation only. This never grants tax-pack publication approval.
    result = tco_engine.calculate_tco(payload, *tco_engine.load_country_config(ROOT, market),
                                      country=market, scenario_registration_date=effective,
                                      allow_draft=True)
    require(result and positive(result["total_5y_eur"]) and positive(result["energy_5y_eur"])
            and abs(result["list_price_eur"] - price) < 0.005, f"{market} engine validation")


def evidence(item, allowed, market):
    url = urlsplit(item["source_url"])
    require(url.scheme == "https" and url.hostname and not url.username and url.path.strip("/"),
            "missing direct evidence URL")
    require(item.get("source_kind") in allowed and item.get("source_market") in market
            and item.get("value_status") == "VERIFIED", "unverified or wrong-market source")


def validate(row, review, today):
    from build_r_int_009_artifacts import evaluate_tco_readiness
    require(not readiness_blockers(row) and not row.get("conflicts") and not row.get("quarantine_notice")
            and not row.get("evidence_flags") and not row.get("hidden_shell"), "identity or evidence hold")
    require(not row.get("estimated_fields") and row.get("value_status", "VERIFIED") == "VERIFIED"
            and row.get("tco_status") != "ESTIMATED", "estimated inputs")
    require(row.get("powertrain") == "BEV" and row.get("vehicle_class") == "M1", "expected M1 BEV")
    require(all(isinstance(row.get(k), str) and key(row[k]) not in {"", "na", "unknown", "null", "tbd", "unspecified"}
                for k in IDENTITY), "incomplete identity")
    require(type(row.get("model_year")) is int and 2025 <= row["model_year"] <= today.year + 1
            and row["drivetrain"] in {"FWD", "RWD", "AWD", "4WD"}, "year or drive")
    scope = row.get("applicable_markets")
    require(isinstance(scope, list) and len(scope) == len(set(scope)), "ambiguous market scope")
    markets = set(scope)
    require(markets and markets <= {"AT", "DE"}, "missing market scope")
    offers = row.get("market_observations", [])
    require(Counter(o["market"] for o in offers) == Counter(sorted(markets)), "one price per applicable market")
    specs = row["specs"]
    batteries = [k for k in BATTERIES if specs.get(k) is not None]
    require(batteries and all(positive(specs.get(k)) for k in (*TECH, *batteries)), "missing technical input")
    require(specs[TECH[1]] <= specs[TECH[0]] and specs["curb_weight_kg"] < specs["gross_vehicle_weight_kg"]
            and (len(batteries) < 2 or specs["battery_usable_kwh"] <= specs["battery_gross_kwh"]), "physical bounds")
    if "AT" in markets or specs.get("at_own_weight_kg") is not None:
        require(positive(specs.get("at_own_weight_kg")) and specs["at_own_weight_kg"] < specs["gross_vehicle_weight_kg"],
                "missing Austrian own weight")
    require(specs.get("battery_unspecified_kwh") is None and specs.get("measured_consumption_kwh_100km") is None,
            "ambiguous battery or consumption override")
    for field in [*TECH, *batteries, "at_own_weight_kg"]:
        if field == "at_own_weight_kg" and specs.get(field) is None:
            continue
        assertions = [a for a in row.get("spec_assertions", []) if a.get("field") == field]
        require(len(assertions) == 1, f"{field} assertion count")
        fact = assertions[0]
        require(positive(fact.get("value")) and fact["value"] == specs[field]
                and row["spec_provenance"].get(field) == fact.get("source_id") and fact.get("source_id"),
                f"{field} evidence mismatch")
        if field == "at_own_weight_kg":
            evidence(fact, {"OEM", "COC", "REGISTRATION"}, {"AT"})
            require(fact.get("basis") == "AT_EIGENGEWICHT", "not Austrian own weight")
        else:
            evidence(fact, {"ADAC", "OEM", "COC"}, {"AT", "DE", "EU"})
        if field == "electric_continuous_power_kw":
            require(fact.get("basis") == "30_MIN", "continuous rating basis")
    require(not any(a.get("value_status") == "ESTIMATED" for a in row["spec_assertions"]), "estimated assertion")
    require(row.get("provenance") and row.get("make_slug") and row.get("model_slug"), "missing ledger references")
    require(review.get("sha256") == digest(row) and review.get("decision") == "APPROVED"
            and review.get("reviewer") and set(review.get("markets", [])) == markets,
            "missing or stale independent review")
    ready = evaluate_tco_readiness({"configurations": [row]})["entries"][0]
    for offer in offers:
        market = offer["market"]
        require(offer.get("currency") == "EUR" and positive(offer.get("price_value"))
                and offer.get("price_basis") in {"uvp_gross", "bdp_gross"}, f"{market} price basis")
        if offer["price_basis"] == "bdp_gross":
            evidence(offer, {"BDP"}, {market})
            require(market in review.get("bdp_approved", []), "BDP requires explicit approval")
        else:
            evidence(offer, {"OEM", "ADAC"} if market == "DE" else {"OEM"}, {market})
        require(offer.get("source_id") and offer.get("source_id") in (offer.get("source_ids") or [offer["source_id"]]),
                f"{market} price reference")
        date = dt.date.fromisoformat(offer["price_date"])
        require(2025 <= date.year and date <= today and
                (not offer.get("valid_until") or today <= dt.date.fromisoformat(offer["valid_until"])),
                f"{market} price period")
        require(ready[market.lower() + "_ready"], f"{market} not ready")
        engine_check(row, market, offer["price_value"], date.isoformat())




def _norm_market_label(value):
    if not isinstance(value, str):
        return value
    text = value.strip().lower()
    if "austria" in text or text in {"at", "austria (at)"}:
        return "AT"
    if "germany" in text or text in {"de", "germany (de)"}:
        return "DE"
    return value.strip()


def _norm_observations(value):
    if not isinstance(value, list):
        return value
    out = []
    for item in value:
        if isinstance(item, dict):
            item = dict(item)
            if "market" in item:
                item["market"] = _norm_market_label(item.get("market"))
        out.append(item)
    return out

def check_delta(previous, current, reviews=None, today=None):
    before, after = indexed(previous), indexed(current)
    reviews = json.loads(REVIEWS.read_text(encoding="utf-8")) if reviews is None else reviews
    today = today or dt.date.today()
    require(not (reviews.keys() - after.keys()), "review references absent configuration")
    checked, errors = [], []
    for cid, row in after.items():
        old = before.get(cid)
        if old == row and cid not in reviews and not row.get("applicable_markets"):
            continue
        if old and old.get("applicable_markets") and not row.get("applicable_markets"):
            errors.append(f"{cid}: admission scope removed")
            continue
        UNKNOWN_POWERTRAIN = {"", "none", "null", "unknown", "tbd", "unspecified", "na"}
        row_pt = str(row.get("powertrain")).strip().lower() if row.get("powertrain") is not None else ""
        old_pt = str(old.get("powertrain")).strip().lower() if (old and old.get("powertrain") is not None) else ""
        # Unknown or missing powertrain is never an admission bypass: only
        # held research (no applicable markets, not a .bev id, not reviewed)
        # may skip, and never if it previously claimed BEV or market scope.
        # Only brand-new held research with unknown/missing powertrain may skip
        # admission validation. Existing rows must use the held-research
        # enrichment rules so technical, price or identity changes are caught.
        if (row_pt in UNKNOWN_POWERTRAIN
                and old is None
                and not cid.lower().endswith(".bev")
                and cid not in reviews
                and not row.get("applicable_markets")):
            continue
        if (str(row.get("powertrain")).lower() in NON_BEV and not cid.lower().endswith(".bev")
                and cid not in reviews and not row.get("applicable_markets")
                and (not old or str(old.get("powertrain")).lower() in NON_BEV)):
            continue
        # Previously held research may be enriched while it stays held.
        if old and cid not in reviews and not old.get("applicable_markets") and not row.get("applicable_markets"):
            if (readiness_blockers(row) and readiness_blockers(old)
                    and row.get("research_visibility") == old.get("research_visibility")
                    and row.get("identity_status") == old.get("identity_status")
                    and all(old.get(k) == row.get(k) for k in (*IDENTITY, "model_year", "powertrain"))):
                continue
            if (not readiness_blockers(old) and not readiness_blockers(row) and
                    all(old.get(k) == row.get(k) for k in (*IDENTITY, "model_year", "powertrain", "specs",
                                                          "identity_status", "research_visibility")) and
                    _norm_observations(old.get("market_observations")) == _norm_observations(row.get("market_observations"))):
                continue
            # Held research may gain or lose quarantine/conflict/evidence status
            # while it stays held and its commercial identity is unchanged.
            if (old.get("identity_status") == row.get("identity_status")
                    and old.get("research_visibility") == row.get("research_visibility")
                    and all(old.get(k) == row.get(k) for k in (*IDENTITY, "model_year", "powertrain", "specs"))):
                continue
        try:
            for other in after.values():
                if cid == other["config_id"]:
                    continue
                if all(key(row.get(k)) == key(other.get(k)) for k in ("make", "model", "variant", "drivetrain")):
                    if all(not key(other.get(k)) or key(row.get(k)) == key(other.get(k)) for k in ("trim", "model_year")):
                        raise ValueError("possible duplicate of " + other["config_id"])
            validate(row, reviews.get(cid, {}), today)
            checked.append(cid)
        except (ValueError, KeyError, TypeError, RuntimeError) as exc:
            errors.append(f"{cid}: {exc}")
    require(not errors, "BEV admission refused\n" + "\n".join(errors))
    return checked


def verify_snapshot(doc, checked, database=DATA / "carautopsy.db"):
    rows = indexed(doc)
    require(doc["summary"]["unique_configurations"] == len(rows), "stale JSON count")
    con = sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        require(con.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "SQLite integrity")
        require(con.execute("PRAGMA foreign_key_check").fetchone() is None, "SQLite foreign key")
        actual = {r["config_id"]: r for r in con.execute("SELECT * FROM configurations")}
        require(rows.keys() == actual.keys(), "SQLite / JSON identity mismatch")
        for table in ("manufacturers", "models", "configurations", "spec_assertions", "market_observations"):
            count = con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
            require(doc["summary"]["sqlite_table_counts"][table] == count, "stale count for " + table)
        for cid in checked:
            cfg, db = rows[cid], actual[cid]
            require(db["model_id"] == cfg["make_slug"] + "." + cfg["model_slug"], "wrong model " + cid)
            for k in (*IDENTITY, "identity_status", "model_year", "powertrain"):
                require(db[k] == cfg.get(k), f"{cid} SQLite {k}")
            for k in (*TECH, *BATTERIES, "at_own_weight_kg"):
                require(db[k] == cfg["specs"].get(k), f"{cid} SQLite {k}")
            for col, field in [("source_count","provenance"), ("conflict_count","conflicts"),
                               ("quarantine_count","quarantine_notices")]:
                require(db[col] == len(cfg[field]), f"{cid} SQLite {field}")
            assertions = Counter(tuple(r) for r in con.execute(
                "SELECT field_name,value_num,source_kind,source_id FROM spec_assertions WHERE config_id=?", (cid,)))
            expected = Counter((s["field"],s["value"],s["source_kind"],s["source_id"]) for s in cfg["spec_assertions"])
            require(assertions == expected, "SQLite assertions " + cid)
            offers = Counter((m["market"],m["price_value"],m["currency"],m["price_basis"],m["price_date"],
                              tuple(json.loads(m["source_ids_json"]))) for m in con.execute(
                "SELECT * FROM market_observations WHERE config_id=?", (cid,)))
            expected = Counter((m["market"],m["price_value"],m["currency"],m["price_basis"],m["price_date"],
                                tuple(m.get("source_ids") or [m["source_id"]])) for m in cfg["market_observations"])
            require(offers == expected, "SQLite offers " + cid)
    finally:
        con.close()


def baseline(ref):
    require(re.fullmatch("[0-9a-f]{40}|HEAD", ref), "invalid base revision")
    return json.loads(subprocess.check_output(
        ["git", "show", f"{ref}:{LEDGER.relative_to(ROOT).as_posix()}"], cwd=ROOT))


def preflight(inventory):
    old = json.loads(LEDGER.read_text(encoding="utf-8")) if LEDGER.exists() else baseline("HEAD")
    check_delta(old, inventory)
    recovery = json.loads((DATA / "research_europe_ii/ROSETTA-Europe-II-B002-Recovery.json").read_text(encoding="utf-8"))
    tracked = {r["config_id"] for r in recovery["records"]}
    require(not ((indexed(old).keys() & tracked) - indexed(inventory).keys()),
            "rebuild would drop B002 configurations, reconcile the source set first")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", required=True, help="Pre-change Git SHA")
    args = parser.parse_args()
    doc = json.loads(LEDGER.read_text(encoding="utf-8"))
    approved = json.loads(REVIEWS.read_text(encoding="utf-8"))
    added = check_delta(baseline(args.base), doc, approved)
    recovery = json.loads((DATA / "research_europe_ii/ROSETTA-Europe-II-B002-Recovery.json").read_text(encoding="utf-8"))
    held = {r["config_id"] for r in recovery["records"]}
    verify_snapshot(doc, (held & indexed(doc).keys()) | set(added) | set(approved))
    print(f"Admission checks passed for {len(added)} candidates. SQLite and JSON IDs agree.")


if __name__ == "__main__":
    main()
