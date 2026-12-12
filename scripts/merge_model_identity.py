#!/usr/bin/env python3
"""One car, one ID: merge per-year duplicate configurations of a model into one row per car.

The consolidator mints a separate config_id for every model year a source mentioned
(`...my2023.bev`, `...my2024.bev`, a yearless `...bev`). The selector can then only offer the
years a source happened to name. This script folds those rows into one configuration per car and
records the model-year span the ledger evidences.

A "car" is a (generation, variant) whose hardware does not change. Rows of one variant whose
hardware differs (HARDWARE_COLS differ by more than HARDWARE_TOLERANCE, e.g. a new battery pack in
a later model year) stay separate configurations with adjacent spans; they are never averaged or
overwritten. A row that names no generation joins a group only when exactly one generation has its
variant and none of its values contradicts that group's hardware.

Spans:
  model_year_from = the earliest model year a configuration's rows state
  model_year_to   = the year before the next hardware revision of the same variant, else the
                    first year of the next generation of the model, else NULL (open: still offered)

Prices, spec assertions, quarantine notices and identifier links move to the kept ID. Remaining
(non-hardware) disagreements keep the latest model year's value and are written to `conflicts`.
Idempotent: a second run changes nothing.

Usage: merge_model_identity.py [--db data/inventory/carautopsy.db] [--make Tesla] [--model "Model 3"]
"""
import argparse, json, re, sqlite3, sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SPEC_COLS = ("electric_continuous_power_kw", "electric_peak_power_kw", "system_power_kw", "combustion_power_kw",
             "battery_usable_kwh", "battery_gross_kwh", "battery_unspecified_kwh", "wltp_consumption_kwh_100km",
             "measured_consumption_kwh_100km", "wltp_consumption_l_100km", "wltp_range_km", "measured_range_km",
             "at_own_weight_kg", "curb_weight_kg", "gross_vehicle_weight_kg")
TEXT_COLS = ("generation", "trim", "drivetrain", "body_style")
CHILD_TABLES = ("spec_assertions", "market_observations", "conflicts", "quarantine_notices")
# A difference here means different hardware, i.e. a different car, not a source disagreement.
HARDWARE_COLS = ("battery_gross_kwh", "battery_usable_kwh", "electric_peak_power_kw")
HARDWARE_TOLERANCE = 0.03
# Used only to check that a generationless row does not contradict the group it would join.
IDENTITY_CHECK_COLS = HARDWARE_COLS + ("wltp_consumption_kwh_100km", "curb_weight_kg")


def norm(s):
    return re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")


def drive_of(r):
    if r["drivetrain"]:
        return r["drivetrain"].upper()
    m = re.search(r"(?:^|[.-])(rwd|fwd|awd)(?:[.-]|$)", r["config_id"])
    return m.group(1).upper() if m else None


def year_of(r):
    return r["model_year"] or r["model_year_from"]


def differs(a, b, cols):
    for c in cols:
        x, y = a[c], b[c]
        if x is not None and y is not None and abs(float(x) - float(y)) > HARDWARE_TOLERANCE * max(abs(float(x)), abs(float(y))):
            return True
    return False


def ensure_columns(conn):
    cols = {r[1] for r in conn.execute("PRAGMA table_info(configurations)")}
    for c, t in (("model_year_from", "INTEGER"), ("model_year_to", "INTEGER"), ("merged_from_json", "TEXT")):
        if c not in cols:
            conn.execute(f"ALTER TABLE configurations ADD COLUMN {c} {t}")


def clusters_of(group):
    """Split one (generation, variant) group into hardware-stable clusters, oldest first."""
    dated = sorted((r for r in group if year_of(r)), key=year_of)
    undated = [r for r in group if not year_of(r)]
    out = []
    for r in dated:
        if out and not any(differs(r, x, HARDWARE_COLS) for x in out[-1]):
            out[-1].append(r)
        else:
            out.append([r])
    for r in undated:  # an undated row joins the newest cluster it does not contradict
        home = next((c for c in reversed(out) if not any(differs(r, x, HARDWARE_COLS) for x in c)), None)
        if home is None:
            out.append([r])
        else:
            home.append(r)
    return out


def cluster_id(rows, newest, span):
    """The newest hardware keeps the plain id; an older revision is suffixed with its span."""
    base = next((r["config_id"] for r in rows if r["generation"] and not re.search(r"\.(my\d{4}|\d{4}-\d{4})(?=\.)", r["config_id"])), None)
    if base is None:
        base = re.sub(r"\.(my\d{4}|\d{4}-\d{4})(?=\.)", "", sorted(rows, key=lambda r: -(year_of(r) or 0))[0]["config_id"])
    if newest:
        return base
    stem, _, tail = base.rpartition(".")
    return f"{stem}.{span[0]}-{span[1]}.{tail}"


def merge(db: Path, make: str, model: str) -> list[dict]:
    conn = sqlite3.connect(db); conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = OFF")
    ensure_columns(conn)
    rows = conn.execute("SELECT * FROM configurations WHERE lower(make)=lower(?) AND lower(model)=lower(?)", (make, model)).fetchall()
    gens_by_variant = {}
    for r in rows:
        if r["generation"]:
            gens_by_variant.setdefault(norm(r["variant"]), set()).add(norm(r["generation"]))
    groups = {}
    for r in rows:
        gen = norm(r["generation"])
        if not gen:
            cands = gens_by_variant.get(norm(r["variant"]), set())
            if len(cands) == 1:
                cand = next(iter(cands))
                target = [x for x in rows if norm(x["generation"]) == cand and norm(x["variant"]) == norm(r["variant"])]
                if not any(differs(r, x, IDENTITY_CHECK_COLS) for x in target):
                    gen = cand
        groups.setdefault((gen, norm(r["variant"])), []).append(r)
    gen_first = {}
    for (gen, _), g in groups.items():
        for r in g:
            if gen and year_of(r):
                gen_first[gen] = min(year_of(r), gen_first.get(gen, 9999))
    report = []
    for (gen, var), g in sorted(groups.items()):
        cl = clusters_of(g)
        nxt_gen = [y for gn, y in gen_first.items() if gen and gen in gen_first and y > gen_first[gen]]
        gen_close = min(nxt_gen) if nxt_gen else None
        for i, rows_c in enumerate(cl):
            years = [y for r in rows_c for y in (r["model_year"], r["model_year_from"]) if y]
            y_from = min(years) if years else None
            later_from = [min(y for r in c for y in (r["model_year"], r["model_year_from"]) if y) for c in cl[i + 1:]
                          if any(year_of(r) for r in c)]
            y_to = (min(later_from) - 1) if later_from else gen_close
            if y_from and y_to and y_to < y_from:
                y_to = y_from
            keep = cluster_id(rows_c, newest=(i == len(cl) - 1), span=(y_from, y_to))
            report.append(fold(conn, rows_c, keep, gen, var, y_from, y_to))
    conn.commit(); conn.close()
    return report


def fold(conn, g, keep, gen, var, y_from, y_to):
    by_recency = sorted(g, key=lambda r: -(r["model_year"] or r["model_year_to"] or r["model_year_from"] or 0))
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
    lineage = sorted((set(olds) | {x for r in g for x in json.loads(r["merged_from_json"] or "[]")}) - {keep})
    if keep not in {r["config_id"] for r in g}:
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
            "merged_from_json": json.dumps(lineage), "source_count": max(r["source_count"] for r in g),
            "conflict_count": n("conflicts"), "quarantine_count": n("quarantine_notices"),
            "completeness_score": max(r["completeness_score"] for r in g),
            "identity_status": "RESOLVED_CONFIGURATION" if gen else g[0]["identity_status"]}
    conn.execute(f"UPDATE configurations SET {', '.join(f'{k}=?' for k in sets)} WHERE config_id=?", [*sets.values(), keep])
    return {"config_id": keep, "generation": gen, "variant": var, "years": f"{y_from or '?'}-{y_to or 'open'}",
            "merged": [o for o in olds if o != keep], "prices": n("market_observations"), "conflicts": n("conflicts")}


# --- In-memory variant used by the consolidator (scripts/consolidate_vehicle_inventory.py) ---------
# Same rules as merge(), applied to the consolidator's configuration dicts before anything is written,
# so carautopsy.db and consolidated_vehicle_inventory.json both hold one ID per car.
TEXT_KEYS = ("generation", "trim", "drivetrain", "body_style")
LIST_KEYS = ("spec_assertions", "conflicts", "market_observations", "quarantine_notices", "evidence_flags",
             "provenance", "source_kinds")


class _View:
    """Read a consolidator config dict with the column names the SQL merge uses."""
    __slots__ = ("cfg",)

    def __init__(self, cfg):
        self.cfg = cfg

    def __getitem__(self, k):
        c = self.cfg
        if k in SPEC_COLS:
            return c["specs"].get(k)
        if k == "merged_from_json":
            return json.dumps(c.get("merged_from") or [])
        return c.get(k)


def merge_configs(configs: list[dict], make_slug: str) -> tuple[list[dict], list[dict]]:
    """Fold per-year configs of every model of `make_slug` into one config per car. Returns (configs, report)."""
    keep_out = [c for c in configs if c["make_slug"] != make_slug]
    by_model: dict[str, list] = {}
    for c in configs:
        if c["make_slug"] == make_slug:
            by_model.setdefault(c["model_slug"], []).append(_View(c))
    report = []
    for _model, rows in sorted(by_model.items()):
        gens_by_variant = {}
        for r in rows:
            if r["generation"]:
                gens_by_variant.setdefault(norm(r["variant"]), set()).add(norm(r["generation"]))
        groups = {}
        for r in rows:
            gen = norm(r["generation"])
            if not gen:
                cands = gens_by_variant.get(norm(r["variant"]), set())
                if len(cands) == 1:
                    cand = next(iter(cands))
                    target = [x for x in rows if norm(x["generation"]) == cand and norm(x["variant"]) == norm(r["variant"])]
                    if not any(differs(r, x, IDENTITY_CHECK_COLS) for x in target):
                        gen = cand
            groups.setdefault((gen, norm(r["variant"])), []).append(r)
        gen_first = {}
        for (gen, _v), g in groups.items():
            for r in g:
                if gen and year_of(r):
                    gen_first[gen] = min(year_of(r), gen_first.get(gen, 9999))
        for (gen, var), g in sorted(groups.items()):
            cl = clusters_of(g)
            nxt = [y for y in gen_first.values() if gen and gen in gen_first and y > gen_first[gen]]
            gen_close = min(nxt) if nxt else None
            for i, rows_c in enumerate(cl):
                years = [y for r in rows_c for y in (r["model_year"], r["model_year_from"]) if y]
                y_from = min(years) if years else None
                later = [min(y for r in c for y in (r["model_year"], r["model_year_from"]) if y) for c in cl[i + 1:]
                         if any(year_of(r) for r in c)]
                y_to = (min(later) - 1) if later else gen_close
                if y_from and y_to and y_to < y_from:
                    y_to = y_from
                keep = cluster_id(rows_c, newest=(i == len(cl) - 1), span=(y_from, y_to))
                cfg, rep = _fold_dicts([r.cfg for r in rows_c], keep, gen, var, y_from, y_to)
                keep_out.append(cfg)
                report.append(rep)
    ids = [c["config_id"] for c in keep_out]
    dup = {i for i in ids if ids.count(i) > 1}
    if dup:
        raise ValueError(f"one-car-one-ID merge produced duplicate config_ids: {sorted(dup)}")
    return keep_out, report


def _fold_dicts(g, keep, gen, var, y_from, y_to):
    year = lambda c: c.get("model_year") or c.get("model_year_to") or c.get("model_year_from") or 0
    rec = sorted(g, key=lambda c: (-year(c), c["config_id"]))
    out = json.loads(json.dumps(rec[0]))
    out.pop("_spec_ranks", None)
    out["config_id"] = keep
    for k in LIST_KEYS:
        acc = []
        for c in rec:
            for x in c.get(k) or []:
                if x not in acc:
                    acc.append(x)
        out[k] = acc
    prov = {}
    for c in rec:
        for f, src in (c.get("spec_provenance") or {}).items():
            prov.setdefault(f, src)
    for col in SPEC_COLS:
        vals = [(c["specs"][col], (c.get("spec_provenance") or {}).get(col) or c["config_id"]) for c in rec if c["specs"].get(col) is not None]
        out["specs"][col] = vals[0][0] if vals else None
        if vals:
            prov[col] = vals[0][1]
        for v, src in vals[1:]:
            if abs(float(v) - float(vals[0][0])) > 1e-9:
                cf = {"field": col, "kept_value": vals[0][0], "kept_source": vals[0][1], "conflicting_value": v, "conflicting_source": src}
                if cf not in out["conflicts"]:
                    out["conflicts"].append(cf)
    out["spec_provenance"] = prov
    for col in TEXT_KEYS:
        vals = [c.get(col) for c in rec if c.get(col)]
        if col == "drivetrain" and not vals:
            d = next((drive_of(_View(c)) for c in rec if drive_of(_View(c))), None)
            vals = [d] if d else []
        out[col] = vals[0] if vals else None
    lineage = sorted(({c["config_id"] for c in g} | {x for c in g for x in c.get("merged_from") or []}) - {keep})
    out.update({"model_year": None, "model_year_from": y_from, "model_year_to": y_to, "merged_from": lineage})
    if gen:
        out["identity_status"] = "RESOLVED_CONFIGURATION"
    return out, {"config_id": keep, "generation": gen, "variant": var, "years": f"{y_from or '?'}-{y_to or 'open'}",
                 "merged": lineage, "prices": len(out["market_observations"]), "conflicts": len(out["conflicts"])}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(REPO / "data/inventory/carautopsy.db"))
    ap.add_argument("--make", default="Tesla"); ap.add_argument("--model", help="one model; default: every model of the make")
    a = ap.parse_args()
    with sqlite3.connect(a.db) as c:
        models = [a.model] if a.model else [m for (m,) in c.execute("SELECT DISTINCT model FROM configurations WHERE lower(make)=lower(?) ORDER BY model", (a.make,))]
    for r in (x for m in models for x in merge(Path(a.db), a.make, m)):
        print(f"{r['config_id']:<58} {r['years']:<10} prices={r['prices']:<2} conflicts={r['conflicts']:<2} merged={r['merged']}")


if __name__ == "__main__":
    sys.exit(main())
