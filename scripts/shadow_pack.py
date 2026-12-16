#!/usr/bin/env python3
"""COMMISSIONING II pack builder: real inventory -> shadow MASTER (provisional, nothing accepted) -> TRIDENT selector.

Shadow only. The master built here maps NOTHING as accepted: every inventory configuration stays `unresolved` in
the reconcile manifest, so no row can be exact_identity or inventory_mapped. Values are research observations.
"""
import argparse, hashlib, json, re, shutil, sqlite3, sys
from datetime import date
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]
import build_canonical_index as exporter  # noqa: E402
import index_db, index_reconcile  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
INV = REPO / "data/inventory/carautopsy.db"
STAGED_DIGEST = REPO / "data/inventory/rosetta_r_int_018_digest.json"
MARKER = ".commissioning-shadow-workspace"
INDEXED_TABLES = ("vehicle_config", "source_assertions", "market_offer", "snapshot_refs", "vehicle_identifiers", "production_interval")
AS_OF = date(2026, 12, 11)
MAKES = ("TESLA", "BYD", "XPENG", "OMODA", "JAECOO", "RENAULT", "SKODA", "VOLKSWAGEN", "BMW", "MERCEDES-BENZ",
         # R-INT-028: top-200 research batches 1-5 added configs for these makes
         "AUDI", "CITROEN", "CUPRA", "DACIA", "FIAT", "FORD", "HYUNDAI", "JEEP", "KIA", "MAZDA",
         "MINI", "MITSUBISHI", "MG", "NISSAN", "OPEL", "PEUGEOT", "PORSCHE", "SEAT", "SUZUKI",
         "TOYOTA", "VOLVO",
         # R-INT-029: top-200 research batches 6-7 added configs for these makes
         "LAND ROVER", "POLESTAR")
# One car, one ID is applied to a copy of the inventory inside the workspace; the committed ledger and its
# JSON/artifact parity stay untouched (the consolidator regenerates them). Makes listed here are merged.
GROSS_LIST = {"uvp_gross", "uvp_incl_mwst", "oem_list_price_brutto_eur", "canonical_list_price"}
# Pilot mode (owner 2026-12-13/14): every gross LIST price basis the ledger uses is promoted, not only the four
# canonical names above; promotions, dealer observations and net prices stay raw. A month-only date counts as the
# first of that month and an undated list price as the snapshot date AS_OF; both are labelled in offer_label.
PROMO_OR_OBSERVED = ("superseded", "historical", "promo", "observed", "netto", "net_", "leasing", "lager", "dealer", "haendler", "händler")


def list_price_basis(basis):
    """Return a label for a promotable gross list-price basis, or None to keep it raw."""
    if not basis:
        return None
    b = str(basis).strip()
    lb = b.lower()
    if b in GROSS_LIST:
        return b
    # R-INT-045: "bdp" (best deterministic price: the closest market's list price used as the AT
    # price for a config with no live AT list/ab price) is a prefill basis like a gross list price.
    if lb == "bdp":
        return b
    # R-INT-046: "ab_model" is a model-level starting price, not a trim price: reference only,
    # never a prefill basis (must be checked before the ab/from/starting word rule below).
    if lb == "ab_model":
        return None
    if any(t in lb for t in PROMO_OR_OBSERVED):
        return None
    # "ab Werk" / "ex works" means ex factory, not a starting-from price; any other ab/from/starting word makes it a from price,
    # even when the label also names a list price (e.g. "UPE brutto ab", "list price (Preis ab)", "de_uvp_from_...").
    words = re.sub(r"\b(ab werk|ex works)\b", " ", lb.replace("_", " "))
    if re.search(r"\b(ab|from|starting)\b", words):
        return "from_price"
    if lb == "list" or any(t in lb for t in ("uvp", "upe", "richtpreis", "listenpreis", "list_price", "list price", "listprice",
                                             "kaufpreis")):
        return b
    return None


def offer_day(d):
    """(ISO day, date label) for an observation date: exact day, month -> first of month, missing -> AS_OF."""
    if exact_day(d):
        return d, "day"
    if d and len(str(d)) == 7:
        try:
            return date.fromisoformat(f"{d}-01").isoformat(), "month"
        except ValueError:
            pass
    return AS_OF.isoformat(), "undated"
FIELDS = (("at_own_weight_kg", "dimensions.own_weight_kg", 1, "kg"),
          ("gross_vehicle_weight_kg", "dimensions.max_permissible_mass_kg", 1, "kg"),
          ("electric_continuous_power_kw", "performance.electric_motor_continuous_power_w", 1000, "W"),
          ("measured_consumption_kwh_100km", "energy.consumption_wh_km.real_world", 10, "Wh/km"),
          ("wltp_consumption_kwh_100km", "energy.consumption_wh_km.wltp_combined", 10, "Wh/km"),
          ("battery_usable_kwh", "energy.battery_usable_wh", 1000, "Wh"))
LABEL = {"at_own_weight_kg": "own weight (statutory)", "gross_vehicle_weight_kg": "maximum permissible mass",
         "electric_continuous_power_kw": "continuous power", "wltp_consumption_kwh_100km": "WLTP consumption",
         "measured_consumption_kwh_100km": "measured (real-world) consumption", "battery_usable_kwh": "usable battery"}
ESTIMATE_INPUTS = ("at_own_weight_kg", "gross_vehicle_weight_kg", "electric_continuous_power_kw", "wltp_consumption_kwh_100km")


def safe_workspace(path: Path) -> Path:
    """A workspace is cleared only if its own name starts with ``shadow-`` and it carries the marker file."""
    path = Path(path).resolve()
    if not path.name.startswith("shadow-") or path == Path(path.anchor):
        raise SystemExit(f"refusing workspace: the directory name must start with 'shadow-': {path}")
    if path.exists() and (not path.is_dir() or not (path / MARKER).exists()):
        raise SystemExit(f"refusing to clear {path}: it is not a marked commissioning workspace")
    return path


def content_digest(path: Path, tables=INDEXED_TABLES) -> str:
    """Logical digest of the master's content (reads through the WAL, so uncheckpointed changes count)."""
    conn = sqlite3.connect(f"file:{Path(path).resolve().as_posix()}?mode=ro", uri=True)
    try:
        h = hashlib.sha256()
        for t in tables:
            h.update(t.encode())
            for row in conn.execute(f"SELECT * FROM {t} ORDER BY 1, 2, 3"):
                h.update(json.dumps(row, default=str).encode())
        return h.hexdigest()
    finally:
        conn.close()


def file_digest(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def slug(x):
    return re.sub(r"[^a-z0-9.-]+", "-", str(x).lower()).strip("-.") or "unknown"


def drive(r):
    if r["drivetrain"]:
        return r["drivetrain"].upper()
    m = re.search(r"(?:^|[.-])(rwd|fwd|awd)(?:[.-]|$)", r["config_id"])  # only a token the id itself states
    return m.group(1).upper() if m else None


def exact_day(d):
    try:
        return bool(d) and len(d) == 10 and date.fromisoformat(d) is not None
    except ValueError:
        return False


def build(work: Path, chronos_root: Path | None = None) -> dict:
    work = safe_workspace(work)
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    (work / MARKER).write_text("disposable shadow workspace; contains no production data\n")
    inv_sha = hashlib.sha256(INV.read_bytes()).hexdigest()  # digest of the committed ledger (what shadow_verify pins)
    inv = work / "inventory_one_car_one_id.sqlite3"
    shutil.copyfile(INV, inv)
    # The ledger already holds one config_id per car: scripts/consolidate_vehicle_inventory.py folds model years
    # (merge_model_identity.merge_configs) before it writes carautopsy.db, so the copy is read as-is.
    snap_sha = hashlib.sha256(inv.read_bytes()).hexdigest()
    src = sqlite3.connect(f"file:{inv.as_posix()}?mode=ro", uri=True); src.row_factory = sqlite3.Row
    allrows = src.execute("SELECT * FROM configurations").fetchall()
    bev = [r for r in allrows if r["make"].upper() in MAKES and r["powertrain"] == "BEV"]
    # R-INT-025: hide empty shells (no battery, no power, no weight, no source) from the selector
    def _is_shell(r):
        return (r["battery_usable_kwh"] is None and r["battery_gross_kwh"] is None and r["battery_unspecified_kwh"] is None
                and r["electric_continuous_power_kw"] is None and r["electric_peak_power_kw"] is None
                and r["at_own_weight_kg"] is None and r["curb_weight_kg"] is None and r["gross_vehicle_weight_kg"] is None)
    bev = [r for r in bev if not _is_shell(r)]
    scope = [r for r in bev if drive(r)]
    omitted = [r for r in bev if not drive(r)]
    master = work / "shadow_master.sqlite3"
    index_db.init_shadow(master)
    ca = {r["config_id"]: index_db.mint_ephemeral(master) for r in scope}
    conn = index_db.connect(master)
    for r in scope:
        cid = r["config_id"]; parts = cid.split(".")
        conn.execute("INSERT INTO vehicle_config (ca_id, make, make_slug, model, model_slug, generation, generation_slug, variant_slug,"
                     " trim_label, powertrain, drivetrain, body_style, vehicle_class, prod_from, prod_span_status, record_status)"
                     " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,NULL,'unknown','research')",
                     (ca[cid], r["make"], slug(parts[0]), r["model"], slug(parts[1] if len(parts) > 1 else r["model"]), r["generation"] or "unknown",
                      slug(r["generation"] or "unknown"), slug(".".join(parts[2:]) or "base"),
                      r["variant"] or r["trim"] or cid, "bev", drive(r), r["body_style"], "M1"))
    conn.close()
    # NOTHING is accepted: the whole snapshot is recorded as unresolved operator-unreviewed.
    index_reconcile.record_manifest(master, inv, {
        "snapshot_sha256": snap_sha, "label": "COMMISSIONING II shadow: no mapping accepted (operator hypothesis only)",
        "reviewed_by": "claude-shadow-operator",
        "entries": {r["config_id"]: {"status": "unresolved"} for r in allrows}})
    conn = index_db.connect(master)
    n_assert = n_offer = 0
    for r in scope:
        cid = r["config_id"]
        for col, field, mult, unit in FIELDS:
            if r[col] is None:
                continue
            value = round(float(r[col]) * mult, 3); value = int(value) if float(value).is_integer() else value
            conn.execute("INSERT INTO source_assertions (ca_id, field_name, value_text, unit, status, confidence, rights_status,"
                         " limitation, is_selected) VALUES (?,?,?,?,?,?,?,?,1)",
                         (ca[cid], field, str(value), unit, "approximate", "estimated", "unknown",
                          f"inventory observation {cid} @ {inv_sha[:12]}; unaccepted, no statutory basis or artifact"))
            n_assert += 1
        for o in src.execute("SELECT * FROM market_observations WHERE config_id = ?", (cid,)):
            # Promote a gross list basis in EUR as a list_cash offer; a month-only or missing date is normalised by offer_day and
            # labelled. "From" prices are not a trim's list price: they stay raw in the sidecar (the gateway's "from" tier).
            basis = list_price_basis(o["price_basis"])
            if o["market"] in ("AT", "DE") and o["currency"] == "EUR" and basis and basis != "from_price" and o["price_value"]:
                day, day_kind = offer_day(o["price_date"])
                label = f"obs{o['id']}:{basis}" + ("" if day_kind == "day" else f":date_{day_kind}")
                conn.execute("INSERT OR IGNORE INTO market_offer (ca_id, market, offer_label, availability, currency, list_price_gross_minor,"
                             " price_tier, valid_from, rights_status, tco_ready, offer_kind, valid_from_basis, observed_at)"
                             " VALUES (?,?,?,?,?,?,?,?,?,0,'list_cash','observation_date',?)",
                             (ca[cid], o["market"], label, "unknown", "EUR",
                              round(o["price_value"] * 100), "approximate", day, "unknown", day))
                n_offer += 1
    conn.close()
    selector = work / "selector.sqlite3"
    exporter.build_selector_index(master, selector, as_of=AS_OF, mode="internal", allow_internal=True,
                                  allow_local_only=True, chronos_root=chronos_root)
    # staged secondary values (R-INT-018) for calculator prefill, keyed by config_id. The digest
    # (scripts/audit_and_digest_r_int_018.py) emits `staged_by_config` in exactly the shape the
    # sidecar loads below - {config_id: {ledger_field: {"value", "source_type", "url", "quote"}}} -
    # so it is passed through unchanged, dropping only fields the gateway never prefills from.
    _staged_fields = {"at_own_weight_kg", "gross_vehicle_weight_kg", "electric_continuous_power_kw",
                      "wltp_consumption_kwh_100km", "curb_weight_kg", "electric_peak_power_kw",
                      "battery_usable_kwh", "wltp_range_km"}
    staged_by_config = {}
    if STAGED_DIGEST.exists():
        try:
            _dig = json.loads(STAGED_DIGEST.read_text(encoding="utf-8"))
            for _cid, _fields in (_dig.get("staged_by_config") or {}).items():
                if not isinstance(_fields, dict):
                    continue
                _clean = {}
                for _lf, _entry in _fields.items():
                    if _lf not in _staged_fields or not isinstance(_entry, dict):
                        continue
                    _clean[_lf] = {"value": _entry.get("value"), "source_type": _entry.get("source_type"),
                                   "url": _entry.get("url"), "quote": _entry.get("quote")}
                if _clean:
                    staged_by_config[_cid] = _clean
        except Exception:
            staged_by_config = {}

    # sidecar: inventory-side facts per configuration (raw, unaccepted), keyed by ca_id; omitted ones keyed by config_id
    def sidecar(r, ca_id):
        cid = r["config_id"]
        # the last five are raw figures the gateway derives missing engine inputs from (labelled, editable)
        vals = {c: r[c] for c in ESTIMATE_INPUTS + ("measured_consumption_kwh_100km", "battery_usable_kwh", "curb_weight_kg",
                                                    "electric_peak_power_kw", "wltp_range_km", "battery_gross_kwh", "battery_unspecified_kwh")}
        obs = [dict(o) for o in src.execute("SELECT id, market, price_value, currency, price_basis, price_date, vat_status, source_ids_json, source_market FROM market_observations WHERE config_id = ?", (cid,))]
        conflicts = [dict(c) for c in src.execute("SELECT * FROM conflicts WHERE config_id = ?", (cid,))] if True else []
        return {"ca_id": ca_id, "inventory_config_id": cid, "make": r["make"], "model": r["model"], "variant": r["variant"] or r["trim"],
                "model_year": r["model_year"],
                # evidenced span written by the consolidator (one config_id per car); absent on makes not yet merged
                "model_year_from": r["model_year_from"] if "model_year_from" in r.keys() else None,
                "model_year_to": r["model_year_to"] if "model_year_to" in r.keys() else None, "drivetrain": drive(r), "generation": r["generation"], "values": vals,
                "absent": [LABEL[c] for c in ESTIMATE_INPUTS if r[c] is None],
                "unaccepted_present": [LABEL[c] for c in ESTIMATE_INPUTS if r[c] is not None],
                "strict_absent": ["real-world consumption"] * (r["measured_consumption_kwh_100km"] is None) + ["CO2"],
                "conflict_count": r["conflict_count"], "quarantine_count": r["quarantine_count"],
                "conflicts": conflicts[:5], "observations": obs,
                "market_status": (r["market_status"] if "market_status" in r.keys() else None),
                "staged": staged_by_config.get(cid, {})}
    side = {"inventory_sha256": inv_sha, "identity_snapshot_sha256": snap_sha, "as_of": AS_OF.isoformat(),
            "configs": {ca[r["config_id"]]: sidecar(r, ca[r["config_id"]]) for r in scope},
            "omitted_no_drivetrain": [sidecar(r, None) for r in omitted]}
    (work / "sidecar.json").write_text(json.dumps(side, indent=1, sort_keys=True, default=str))
    rec = index_reconcile.report(master, inv)
    s = sqlite3.connect(selector)
    summary = {"inventory_sha256": inv_sha, "reconcile": {k: rec[k] for k in ("counts", "reconciled")},
               "in_master": len(scope), "omitted_no_drivetrain": [r["config_id"] for r in omitted],
               "assertions": n_assert, "promoted_offers": n_offer, "selector_rows": s.execute("select count(*) from selector").fetchone()[0],
               "selector_exact_identity": s.execute("select sum(exact_identity) from selector").fetchone()[0],
               "selector_mapped": s.execute("select sum(inventory_mapped) from selector").fetchone()[0],
               "selector_verified": s.execute("select sum(verified_eligible) from selector").fetchone()[0],
               "selector_commercial": dict(s.execute("select commercial, count(*) from selector group by 1").fetchall()),
               "by_make": {m: sum(1 for r in scope if r["make"].upper() == m) for m in MAKES}}
    (work / "summary.json").write_text(json.dumps(summary, indent=1, sort_keys=True))
    s.close(); src.close()
    manifest = {"inventory_sha256": inv_sha, "master_content_sha256": content_digest(master), "selector_sha256": file_digest(selector),
                "sidecar_sha256": file_digest(work / "sidecar.json"), "chronos_root_used": chronos_root is not None}
    (work / "manifest.json").write_text(json.dumps(manifest, indent=1, sort_keys=True))
    return summary


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("workspace", type=Path, help="a directory named shadow-*; it is cleared if it carries the marker")
    ap.add_argument("--chronos-root", type=Path, default=None, help="clean checkout of the pinned CHRONOS head (runs the real gate)")
    a = ap.parse_args(argv)
    print(json.dumps(build(a.workspace, a.chronos_root), indent=1))


if __name__ == "__main__":
    main()
