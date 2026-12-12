#!/usr/bin/env python3
"""One car, one ID: merge per-year duplicate configurations of a model into one row per variant.

The consolidator mints a separate config_id for every model year a source mentioned
(`...my2023.bev`, `...my2024.bev`, a yearless `...bev`). The selector can then only offer the
years a source happened to name. This script folds those rows into one configuration per
(generation, variant, drivetrain) and records the model-year span the ledger evidences:

  model_year_from = the earliest model year any merged row states
  model_year_to   = NULL (open: still offered) unless a later generation of the same model
                    is evidenced, in which case the year that generation first appears

Prices, spec assertions, quarantine notices and identifier links move to the kept ID.
Where merged rows disagree on a spec value, the value from the latest model year is kept and
every disagreement is written to `conflicts`. Idempotent: a second run changes nothing.

Usage: merge_model_identity.py [--db data/inventory/carautopsy.db] [--make Tesla --model "Model 3"]
"""
import argparse, re, sqlite3, sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SPEC_COLS = ("electric_continuous_power_kw", "electric_peak_power_kw", "system_power_kw", "combustion_power_kw",
             "battery_usable_kwh", "battery_gross_kwh", "battery_unspecified_kwh", "wltp_consumption_kwh_100km",
             "measured_consumption_kwh_100km", "wltp_consumption_l_100km", "wltp_range_km", "measured_range_km",
             "at_own_weight_kg", "curb_weight_kg", "gross_vehicle_weight_kg")
TEXT_COLS = ("generation", "trim", "drivetrain", "body_style")
CHILD_TABLES = ("spec_assertions", "market_observations", "conflicts", "quarantine_notices")


def norm(s):
    return re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")


def drive_of(r):
    if r["drivetrain"]:
        return r["drivetrain"].upper()
    m = re.search(r"(?:^|[.-])(rwd|fwd|awd)(?:[.-]|$)", r["config_id"])
    if m:
        return m.group(1).upper()
    return None


def ensure_columns(conn):
    cols = {r[1] for r in conn.execute("PRAGMA table_info(configurations)")}
    for c in ("model_year_from", "model_year_to"):
        if c not in cols:
            conn.execute(f"ALTER TABLE configurations ADD COLUMN {c} INTEGER")
    if "merged_from_json" not in cols:
        conn.execute("ALTER TABLE configurations ADD COLUMN merged_from_json TEXT")


def group_key(r, generations):
    gen = norm(r["generation"])
    if not gen:  # a row with no generation joins the only generation that has its variant, if exactly one does
        cands = generations.get(norm(r["variant"]), set())
        gen = next(iter(cands)) if len(cands) == 1 else ""
    return gen, norm(r["variant"])


def canonical_id(rows):
    """Prefer an existing yearless id that names the generation; else strip the my-year token."""
    for r in rows:
        if r["generation"] and not re.search(r"\.my\d{4}\b", r["config_id"]):
            return r["config_id"]
    base = sorted(rows, key=lambda r: -(r["model_year"] or 0))[0]["config_id"]
    return re.sub(r"\.my\d{4}(?=\.)", "", base)


def merge(db: Path, make: str, model: str) -> list[dict]:
    conn = sqlite3.connect(db); conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = OFF")
    ensure_columns(conn)
    rows = conn.execute("SELECT * FROM configurations WHERE lower(make)=lower(?) AND lower(model)=lower(?)", (make, model)).fetchall()
    generations = {}
    for r in rows:
        if r["generation"]:
            generations.setdefault(norm(r["variant"]), set()).add(norm(r["generation"]))
    groups = {}
    for r in rows:
        groups.setdefault(group_key(r, generations), []).append(r)
    # first evidenced year per generation, to close the previous generation's span
    gen_first = {}
    for (gen, _), g in groups.items():
        ys = [r["model_year_from"] or r["model_year"] for r in g if (r["model_year_from"] or r["model_year"])]
        if ys:
            gen_first[gen] = min(min(ys), gen_first.get(gen, 9999))
    report = []
    for (gen, var), g in sorted(groups.items()):
        keep = canonical_id(g)
        by_recency = sorted(g, key=lambda r: -(r["model_year"] or r["model_year_to"] or r["model_year_from"] or 0))
        years = [y for r in g for y in (r["model_year"], r["model_year_from"]) if y]
        y_from = min(years) if years else None
        # a generation is closed by the next one the ledger evidences (first year strictly later); unknown gen stays open
        later = [y for gn, y in gen_first.items() if gen and gen in gen_first and gn and y > gen_first[gen]]
        y_to = min(later) if later else None
        merged = {}
        for col in SPEC_COLS + TEXT_COLS:
            vals = [(r[col], r["config_id"]) for r in by_recency if r[col] is not None]
            if col == "drivetrain" and not vals:
                d = next((drive_of(r) for r in by_recency if drive_of(r)), None)
                vals = [(d, "config_id token")] if d else []
            merged[col] = vals[0][0] if vals else None
            if col in SPEC_COLS:
                for v, src in vals[1:]:
                    if abs(float(v) - float(vals[0][0])) > 1e-9:
                        conn.execute("INSERT INTO conflicts (config_id, field_name, kept_value, kept_source, conflicting_value, conflicting_source)"
                                     " SELECT ?,?,?,?,?,? WHERE NOT EXISTS (SELECT 1 FROM conflicts WHERE config_id=? AND field_name=? AND conflicting_source=?)",
                                     (keep, col, vals[0][0], vals[0][1], v, src, keep, col, src))
        olds = sorted(r["config_id"] for r in g)
        prev = sorted({x for r in g for x in __import__("json").loads(r["merged_from_json"] or "[]")})
        lineage = sorted(set(olds) | set(prev))
        if keep not in {r["config_id"] for r in g}:  # the kept id is new: clone the most recent row under it
            src_row = dict(by_recency[0]); src_row["config_id"] = keep
            cols = list(src_row)
            conn.execute(f"INSERT INTO configurations ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})", [src_row[c] for c in cols])
        for old in olds:
            if old == keep:
                continue
            for t in CHILD_TABLES:
                conn.execute(f"UPDATE {t} SET config_id=? WHERE config_id=?", (keep, old))
            conn.execute("UPDATE OR IGNORE configuration_identifier_links SET config_id=? WHERE config_id=?", (keep, old))
            conn.execute("DELETE FROM configuration_identifier_links WHERE config_id=?", (old,))
            conn.execute("DELETE FROM configurations WHERE config_id=?", (old,))
        n = lambda t: conn.execute(f"SELECT count(*) FROM {t} WHERE config_id=?", (keep,)).fetchone()[0]
        sets = {**merged, "model_year": None, "model_year_from": y_from, "model_year_to": y_to,
                "merged_from_json": __import__("json").dumps(lineage), "source_count": max(r["source_count"] for r in g),
                "conflict_count": n("conflicts"), "quarantine_count": n("quarantine_notices"),
                "identity_status": "RESOLVED_CONFIGURATION" if gen else g[0]["identity_status"]}
        sets["completeness_score"] = max(r["completeness_score"] for r in g)
        conn.execute(f"UPDATE configurations SET {', '.join(f'{k}=?' for k in sets)} WHERE config_id=?", [*sets.values(), keep])
        report.append({"config_id": keep, "generation": gen, "variant": var, "years": f"{y_from or '?'}–{y_to or 'open'}",
                       "merged": [o for o in olds if o != keep], "prices": n("market_observations"), "conflicts": n("conflicts")})
    conn.commit(); conn.close()
    return report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(REPO / "data/inventory/carautopsy.db"))
    ap.add_argument("--make", default="Tesla"); ap.add_argument("--model", help="one model; default: every model of the make")
    a = ap.parse_args()
    with sqlite3.connect(a.db) as c:
        models = [a.model] if a.model else [m for (m,) in c.execute("SELECT DISTINCT model FROM configurations WHERE lower(make)=lower(?) ORDER BY model", (a.make,))]
    for r in (x for m in models for x in merge(Path(a.db), a.make, m)):
        print(f"{r['config_id']:<55} {r['years']:<11} prices={r['prices']:<2} conflicts={r['conflicts']:<2} merged={r['merged']}")


if __name__ == "__main__":
    sys.exit(main())
