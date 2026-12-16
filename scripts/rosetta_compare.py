#!/usr/bin/env python3
"""Compare the calculator car list in both selector sources, offline: no server and no engine call.

The shadow list is built the way scripts/shadow_gateway.py listing() builds it (the default source).
The ROSETTA list is built from a fresh ROSETTA CSV and master database in a temporary directory
(the gitignored data/master/carautopsy_master.sqlite3 is never relied on), through the same
RosettaGateway class that CARAUTOPSY_SELECTOR_SOURCE=rosetta selects, so this is the list /configs
serves. The report is written to data/master/rosetta_compare.md, which is generated output and
gitignored.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]
import index_db  # noqa: E402
import rosetta_master_load  # noqa: E402
import shadow_gateway  # noqa: E402
import shadow_pack  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "data" / "master" / "rosetta_compare.md"
DEFAULT_WORK = ROOT / ".shadow" / "shadow-compare"  # gitignored, reused between runs
NO_ENGINE = "http://127.0.0.1:1"  # nothing listens here: a listing never calls the engine
COMMIT = "offline-compare"
MODES = (("shadow", "shadow (default)"), ("rosetta", "rosetta"))
FIELDS = ("AT price", "model year", "model year to", "drivetrain", "variant label")


def gateway(source, work):
    """The gateway for one source, chosen through the same switch the server uses."""
    os.environ[shadow_gateway.SELECTOR_SOURCE_ENV] = source
    try:
        return shadow_gateway.gateway_for(Path(work), NO_ENGINE, None, COMMIT)
    finally:
        os.environ.pop(shadow_gateway.SELECTOR_SOURCE_ENV, None)


def build_rosetta_master(directory: Path):
    """The ROSETTA CSV and master database, built fresh from the committed inventory.

    The master database is gitignored and may not exist, so the comparison builds its
    own in ``directory`` instead of relying on data/master/carautopsy_master.sqlite3.
    """
    raw = rosetta_master_load.INVENTORY.read_bytes()
    rows = rosetta_master_load.build_rows(json.loads(raw.decode("utf-8")),
                                          hashlib.sha256(raw).hexdigest())
    csv_path = directory / "rosetta_cars.csv"
    master = directory / "carautopsy_master.sqlite3"
    index_db.provision_issuer_authority(master, scope="isolated_test")
    csv_path.write_text(rosetta_master_load.csv_text(rows), encoding="utf-8", newline="\n")
    rosetta_master_load.load_master(rows, master)
    return csv_path, master


def rosetta_gateway(directory: Path):
    """The ROSETTA gateway over a freshly built CSV and master in ``directory``."""
    csv_path, master = build_rosetta_master(directory)
    return shadow_gateway.RosettaGateway(NO_ENGINE, csv_path=csv_path, master=master,
                                         expected_commit=COMMIT)


def at_price(item):
    return ((item.get("markets") or {}).get("AT") or {}).get("price") or {}


def prefill(item):
    return at_price(item).get("prefill")


def model_year(item):
    return item.get("model_year_from") if item.get("model_year_from") is not None else item.get("model_year")


def shown(value):
    """A value as it is compared and printed: a number rounded, nothing invented for a gap."""
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return round(float(value), 2)
    return str(value)


def text(value):
    return "—" if value is None else (f"{value:g}" if isinstance(value, float) else str(value))


def counts(items):
    return {"items": len(items),
            "blocked": sum(1 for item in items if not item.get("in_master")),
            "at_price": sum(1 for item in items if prefill(item) is not None),
            "model_year": sum(1 for item in items if model_year(item) is not None)}


def per_make(items):
    """Counts per make; the makes in the table always add up to the mode totals."""
    out = {}
    for item in items:
        bucket = out.setdefault(item.get("make") or "(no make)", {"items": 0, "blocked": 0, "at_price": 0, "model_year": 0})
        for key, value in counts([item]).items():
            bucket[key] += value
    return dict(sorted(out.items(), key=lambda pair: pair[0].lower()))


def differences(shadow_item, rosetta_item):
    """The fields that differ for one car that both lists carry, in a fixed order."""
    pairs = (("AT price", prefill(shadow_item), prefill(rosetta_item)),
             ("model year", model_year(shadow_item), model_year(rosetta_item)),
             ("model year to", shadow_item.get("model_year_to"), rosetta_item.get("model_year_to")),
             ("drivetrain", shadow_item.get("drivetrain"), rosetta_item.get("drivetrain")),
             ("variant label", shadow_item.get("variant"), rosetta_item.get("variant")))
    return [f"{name} {text(shown(a))} → {text(shown(b))}" for name, a, b in pairs if shown(a) != shown(b)]


def name_of(item):
    return " ".join(part for part in (item.get("make"), item.get("model"), item.get("variant")) if part)


def table_header():
    return "| Make | items | blocked | with AT price | with model year |\n| --- | --- | --- | --- | --- |"


def render(lists, folded):
    totals = {mode: counts(items) for mode, (_source, items) in lists.items()}
    make_counts = {mode: per_make(items) for mode, (_source, items) in lists.items()}
    by_id = {mode: {item["inventory_config_id"]: item for item in items} for mode, (_source, items) in lists.items()}
    shadow, rosetta = by_id["shadow"], by_id["rosetta"]
    lines = ["# ROSETTA car list against the shadow car list (offline)", "",
             "Generated by `scripts/rosetta_compare.py`. No server ran and no engine was called: both lists come from",
             "the same `shadow_gateway` classes `/configs` uses. The shadow source is the pack built now",
             "from the committed inventory; the ROSETTA source is the opt-in gateway, over a ROSETTA CSV and master",
             "database built fresh from the same inventory into a temporary directory for this run.", ""]

    lines += ["## 1. Counts", "", "| Figure | " + " | ".join(label for _mode, label in MODES) + " |",
              "| --- | " + " | ".join("---" for _ in MODES) + " |"]
    for key, title in (("items", "items"), ("blocked", "blocked (listed with a blocker)"),
                       ("at_price", "with an AT price"), ("model_year", "with a model year")):
        lines.append(f"| {title} | " + " | ".join(str(totals[mode][key]) for mode, _label in MODES) + " |")
    lines.append("")
    for mode, label in MODES:
        lines += [f"### Per make — {label}", "", table_header()]
        for make, row in make_counts[mode].items():
            lines.append(f"| {make} | {row['items']} | {row['blocked']} | {row['at_price']} | {row['model_year']} |")
        total = totals[mode]
        lines.append(f"| **Total** | {total['items']} | {total['blocked']} | {total['at_price']} | {total['model_year']} |")
        lines.append("")

    only_shadow = [shadow[cid] for cid in sorted(shadow.keys() - rosetta.keys())]
    only_rosetta = [rosetta[cid] for cid in sorted(rosetta.keys() - shadow.keys())]
    lines += ["## 2. Cars in only one list", "",
              f"### Only in shadow ({len(only_shadow)})", ""]
    lines += [f"- `{item['inventory_config_id']}` — {name_of(item)}" for item in only_shadow] or ["- none"]
    lines += ["", f"### Only in rosetta ({len(only_rosetta)})", ""]
    lines += [f"- `{item['inventory_config_id']}` — {name_of(item)}" for item in only_rosetta] or ["- none"]
    if folded:
        lines += ["", "In rosetta mode these rows are folded into the listed car of the same make, model, year, variant and",
                  "drivetrain: " + ", ".join(f"`{cid}`" for cid in sorted(folded)) + "."]
    lines.append("")

    shared = sorted(shadow.keys() & rosetta.keys())
    changed = [(cid, differences(shadow[cid], rosetta[cid])) for cid in shared]
    changed = [(cid, diffs) for cid, diffs in changed if diffs]
    lines += ["## 3. Cars in both lists that differ", "",
              f"{len(changed)} of {len(shared)} shared cars differ in AT price, model year, model year to, drivetrain or variant label.", ""]
    lines += [f"- `{cid}` — {name_of(shadow[cid])}: " + "; ".join(diffs) for cid, diffs in changed] or ["- none"]
    lines.append("")
    return "\n".join(lines), totals, make_counts, len(changed)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT, help="report file (default: data/master/rosetta_compare.md)")
    ap.add_argument("--work", type=Path, default=DEFAULT_WORK, help="shadow workspace, built fresh on every run")
    args = ap.parse_args(argv)
    work = Path(args.work)
    shadow_pack.build(work)  # both lists must come from the inventory as it is now
    lists, folded = {}, set()
    gw = gateway("shadow", work)
    lists["shadow"] = ("shadow", gw.listing())
    folded |= {cid for cid, keep in getattr(gw, "folded", {}).items() if cid != keep}
    with tempfile.TemporaryDirectory(prefix="rosetta-master-") as tmp:
        # The gitignored ROSETTA master database is built fresh for this run; a missing
        # or stale data/master/carautopsy_master.sqlite3 can never change the report.
        gw = rosetta_gateway(Path(tmp))
        lists["rosetta"] = ("rosetta", gw.listing())
        folded |= {cid for cid, keep in getattr(gw, "folded", {}).items() if cid != keep}
    report, totals, make_counts, changed = render(lists, folded)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report, encoding="utf-8")
    print(f"{out}: shadow {totals['shadow']['items']} items, rosetta {totals['rosetta']['items']} items, "
          f"{changed} shared cars differ")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
