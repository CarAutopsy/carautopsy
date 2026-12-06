#!/usr/bin/env python3
"""Offline TCO engine trial harness (TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION).

Reads a pilot spec (``data/trials/pilot_set_<date>.json``) that lists, per car,
every engine input with its research citation (file, JSON path, git-blob
SHA-256). The harness:

1. verifies each cited file's git-blob SHA-256 at the spec repo's HEAD and that
   the cited JSON path resolves to the cited value in those exact blob bytes
   (fail closed: any mismatch aborts before the engine runs and nothing is written);
2. assembles each vehicle dict in memory only; a MISSING input is left out, so
   the engine's own fail-closed checks decide (no substitute, never zero);
3. runs ``calculate_tco`` from one or more engine checkouts (``--engine-ref``)
   in an isolated subprocess;
4. writes ``docs/trials/TCO_TRIAL_<date>.md`` and a JSON twin.

It never writes outside ``docs/trials`` or ``data/trials``, performs no network
access and never touches catalog, country packs, the contract or publication data.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
ALLOWED_OUTPUT_DIRS = ("docs/trials", "data/trials")
ALLOWED_SOURCE_PREFIXES = ("data/research/", "docs/research/", "docs/evidence/")
BOUNDARY_LABELS = ("TRIAL", "RESEARCH_UNVERIFIED", "NOT_FOR_PUBLICATION")
INPUT_STATUSES = ("RESEARCH_UNVERIFIED", "SCENARIO", "MISSING")

COMMON_REQUIRED = (
    "identity.powertrain",
    "identity.vehicle_class",
    "registration.first_registration_date",
    "dimensions.max_permissible_mass_kg",
)
REQUIRED_INPUTS = {
    "bev": COMMON_REQUIRED + (
        "performance.electric_motor_continuous_power_w",
        "dimensions.own_weight_kg",
        "energy.consumption_wh_km.wltp_combined",
    ),
    "ice": COMMON_REQUIRED + (
        "performance.combustion_engine_power_w",
        "emissions.co2_wltp_gpkm",
        "extensions.fuel_consumption_l_100km.wltp_combined",
        "offer.purchase_price_excl_vat_eur",
    ),
}
COST_LINES = (
    ("nova", "nova_eur", "nova"),
    ("motor_tax", "motor_tax_horizon_eur", "motor_tax"),
    ("energy", "energy_5y_eur", "energy"),
    ("maintenance", "maintenance_5y_eur", "maintenance"),
    ("insurance", "insurance_5y_eur", "insurance"),
    ("tyres", "tyres_5y_eur", "tyres"),
    ("inspection", "inspection_5y_eur", "inspection"),
)


class TrialError(Exception):
    """Fail-closed harness error: nothing is run or written."""


class SourceHashMismatch(TrialError):
    pass


class CitationMismatch(TrialError):
    pass


# --------------------------------------------------------------------------- sources

def git_blob_bytes(repo, rel_path, ref="HEAD"):
    proc = subprocess.run(["git", "-C", str(repo), "cat-file", "blob", f"{ref}:{rel_path}"],
                          capture_output=True, check=False)
    if proc.returncode != 0:
        raise SourceHashMismatch(f"{rel_path}: not a committed file at {ref} "
                                 f"({proc.stderr.decode(errors='replace').strip()})")
    return proc.stdout


def verify_sources(spec, repo):
    """Return {alias: parsed blob} after checking every cited blob SHA-256 (fail closed)."""
    loaded = {}
    for alias, src in (spec.get("sources") or {}).items():
        rel = src.get("file")
        expected = src.get("blob_sha256")
        if not isinstance(rel, str) or not rel.startswith(ALLOWED_SOURCE_PREFIXES):
            raise SourceHashMismatch(f"source {alias}: file {rel!r} is not under {ALLOWED_SOURCE_PREFIXES}")
        if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected):
            raise SourceHashMismatch(f"source {alias}: invalid blob_sha256 {expected!r}")
        blob = git_blob_bytes(repo, rel)
        actual = hashlib.sha256(blob).hexdigest()
        if actual != expected:
            raise SourceHashMismatch(f"source {alias}: {rel} blob SHA-256 {actual} != cited {expected}")
        loaded[alias] = json.loads(blob.decode("utf-8")) if rel.endswith(".json") else blob.decode("utf-8")
    return loaded


_TOKEN = re.compile(r"\[(\d+)\]|([^.\[\]]+)")


def resolve_json_path(doc, path):
    """Resolve ``[8].a.b[0].c``; a missing key resolves to None (absence is evidence)."""
    value = doc
    for index, key in _TOKEN.findall(path):
        if index:
            i = int(index)
            value = value[i] if isinstance(value, list) and i < len(value) else None
        else:
            value = value.get(key) if isinstance(value, dict) else None
    if value is None and isinstance(doc, dict):
        # flat dotted-key fallback: ROADWORTHY evidence artifacts store one key
        # per dotted field path (e.g. "fields.identity.vehicle_class" holding
        # {"value": ...}); the nested walk cannot traverse those.
        if path in doc:
            return doc[path]
        fields = doc.get("fields")
        if isinstance(fields, dict) and path.startswith("fields."):
            rest = path[len("fields."):]
            direct = fields.get(rest)
            if direct is not None:
                return direct
            head, _, tail = rest.rpartition(".")
            node = fields.get(head)
            if isinstance(node, dict):
                return node.get(tail)
    return value


def _cited_value(entry, sources, where):
    alias = entry.get("source")
    if alias not in sources:
        raise CitationMismatch(f"{where}: unknown source alias {alias!r}")
    actual = resolve_json_path(sources[alias], entry.get("json_path", ""))
    if "source_value" not in entry:
        raise CitationMismatch(f"{where}: citation lacks source_value")
    if actual != entry["source_value"] or type(actual) is not type(entry["source_value"]):
        raise CitationMismatch(f"{where}: {alias}{entry.get('json_path')} is {actual!r}, "
                               f"spec cites {entry['source_value']!r}")
    return actual


def apply_transform(value, transform, where):
    """Deterministic, declared unit/enum transforms only. No estimation."""
    if transform is None:
        return value
    op = transform.get("op")
    if op == "scale":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise CitationMismatch(f"{where}: scale needs a number, got {value!r}")
        factor = transform["factor"]
        if factor not in (10, 1000):
            raise CitationMismatch(f"{where}: unsupported scale factor {factor!r}")
        return value * factor
    if op == "enum":
        mapping = transform["map"]
        if value not in mapping:
            raise CitationMismatch(f"{where}: {value!r} not in declared enum map")
        return mapping[value]
    if op == "startswith":
        prefix = transform["prefix"]
        if not isinstance(value, str) or not value.startswith(prefix):
            raise CitationMismatch(f"{where}: {value!r} does not start with {prefix!r}")
        return transform["value"]
    raise CitationMismatch(f"{where}: unknown transform {op!r}")


# --------------------------------------------------------------------------- vehicle assembly

def _set_path(target, dotted, value):
    keys = dotted.split(".")
    for key in keys[:-1]:
        target = target.setdefault(key, {})
    target[keys[-1]] = value


def assemble_vehicle(car, sources):
    """Return (vehicle_dict, coverage_rows). MISSING inputs are omitted, never defaulted."""
    vehicle = {"variant_id": f"trial:{car['car_id']}", "identity": {
        "make": car.get("make"), "model": car.get("model"), "variant_name": car.get("trim")}}
    coverage = []
    offer = {}
    for path, entry in (car.get("inputs") or {}).items():
        where = f"{car['car_id']}:{path}"
        status = entry.get("status")
        if status not in INPUT_STATUSES:
            raise TrialError(f"{where}: invalid status {status!r}")
        row = {"input": path, "status": status}
        if status == "MISSING":
            if "value" in entry:
                raise TrialError(f"{where}: a MISSING input must not carry a value")
            if entry.get("evidence"):
                _cited_value(entry["evidence"], sources, where + " (missing-evidence)")
                row["evidence"] = entry["evidence"]
            row["reason"] = entry.get("reason", "")
            coverage.append(row)
            continue
        if status == "SCENARIO":
            value = entry["value"]
            row["source"] = "SCENARIO (task scenario parameter, not evidence)"
        else:
            raw = _cited_value(entry, sources, where)
            value = apply_transform(raw, entry.get("transform"), where)
            row["source"] = entry["source"]
            row["json_path"] = entry["json_path"]
            row["source_value"] = raw
            row["transform"] = entry.get("transform")
        for key in ("owner_ruling", "excerpt", "caveat"):
            if entry.get(key):
                row[key] = entry[key]
        if value is None:
            raise TrialError(f"{where}: a {status} input resolved to null; declare it MISSING")
        row["value"] = value
        coverage.append(row)
        if path == "registration.first_registration_date" and status == "SCENARIO":
            continue  # passed as scenario_registration_date so the engine labels it SCENARIO
        if path.startswith("offer."):
            offer[path.split(".", 1)[1]] = value
        else:
            _set_path(vehicle, path, value)
    if offer:
        vehicle["offers"] = [{"market": "AT", "country": "AT", "currency": "EUR", **offer}]
    family = car.get("powertrain_family")
    if family not in REQUIRED_INPUTS:
        raise TrialError(f"{car['car_id']}: powertrain_family must be one of {sorted(REQUIRED_INPUTS)}")
    declared = {row["input"] for row in coverage}
    for req in REQUIRED_INPUTS[family]:
        if req not in declared:
            coverage.append({"input": req, "status": "MISSING", "reason": "not declared in pilot spec"})
    return vehicle, coverage


# --------------------------------------------------------------------------- engine runner

_RUNNER = r"""
import json, sys
from pathlib import Path
root = Path(sys.argv[1]).resolve()
sys.path[:0] = [str(root), str(root / "scripts")]
import tco_engine as e
payload = json.load(sys.stdin)
t, d, i = e.load_country_config(str(root))
out = {"engine_version": e.ENGINE_VERSION, "tax_pack_version": t.get("version"),
       "tax_pack_status": t.get("status"), "defaults_version": d.get("version"),
       "horizon_years_default": d.get("horizon_years_default"),
       "annual_km_default": d.get("annual_km_default"), "results": {}}
for car_id, v in payload["vehicles"].items():
    try:
        r = e.calculate_tco(v, t, d, i, allow_draft=True,
                            scenario_registration_date=payload["scenario_registration_date"])
        out["results"][car_id] = ({"status": "REFUSED", "error": "calculate_tco returned None (no identity.powertrain)"}
                                  if r is None else {"status": "RAN", "result": r})
    except Exception as exc:
        out["results"][car_id] = {"status": "REFUSED", "error": f"{type(exc).__name__}: {exc}"}
print(json.dumps(out, default=str))
"""


def _git(repo, *args):
    proc = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=False)
    return proc.stdout.strip() if proc.returncode == 0 else None


def engine_dirty(root):
    """True if the checkout has modified, staged or untracked (non-ignored) files, or git fails."""
    status = _git(root, "status", "--porcelain", "--untracked-files=all")
    return status is None or bool(status)


def run_engine(engine_root, vehicles, scenario_date):
    engine_root = Path(engine_root).resolve()
    proc = subprocess.run([sys.executable, "-E", "-P", "-c", _RUNNER, str(engine_root)], cwd=str(engine_root),
                          input=json.dumps({"vehicles": vehicles, "scenario_registration_date": scenario_date}),
                          capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise TrialError(f"engine runner failed at {engine_root}: {proc.stderr.strip()[-2000:]}")
    out = json.loads(proc.stdout)
    out["git_sha"] = _git(engine_root, "rev-parse", "HEAD")
    out["git_dirty"] = engine_dirty(engine_root)
    return out


# --------------------------------------------------------------------------- report

def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def car_summary(run, car_id):
    res = run["results"][car_id]
    if res["status"] != "RAN":
        return {"status": "REFUSED", "error": res["error"]}
    r = res["result"]
    years, km = r["inputs"]["years"], r["inputs"]["annual_km"]
    lines = []
    for name, key, prov_key in COST_LINES:
        lines.append({"line": name, "eur": _num(r.get(key)),
                      "engine_provenance": (r.get("cost_provenance") or {}).get(prov_key),
                      "labels": list(BOUNDARY_LABELS)})
    total = _num(r["total_5y_eur"])
    return {"status": "RAN", "lines": lines, "total_eur": total, "monthly_eur": _num(r["monthly_eur"]),
            "per_km_eur": round(total / (years * km), 4), "years": years, "annual_km": km,
            "first_registration_date": r.get("first_registration_date"),
            "first_registration_date_source": r.get("first_registration_date_source"),
            "inspection_due_dates": r.get("inspection_due_dates"),
            "contains_unsourced": r.get("contains_unsourced"), "labels": list(BOUNDARY_LABELS)}


def compare(runs, car_ids):
    names = list(runs)
    if len(names) < 2:
        return []
    base, other = names[0], names[1]
    rows = []
    for car_id in car_ids:
        a, b = runs[base]["cars"][car_id], runs[other]["cars"][car_id]
        row = {"car_id": car_id, "base": base, "other": other, "base_status": a["status"],
               "other_status": b["status"], "line_deltas": []}
        if a["status"] == b["status"] == "RAN":
            for la, lb in zip(a["lines"] + [{"line": "total", "eur": a["total_eur"]}],
                              b["lines"] + [{"line": "total", "eur": b["total_eur"]}]):
                row["line_deltas"].append({"line": la["line"], "base_eur": la["eur"], "other_eur": lb["eur"],
                                           "delta_eur": round(lb["eur"] - la["eur"], 2)})
            changed = [d["line"] for d in row["line_deltas"] if d["delta_eur"] and d["line"] != "total"]
            row["explanation"] = ("no line changed" if not changed else
                                  "changed lines: " + ", ".join(changed) + " (see engine change notes)")
        elif a["status"] == b["status"] == "REFUSED":
            row["base_error"], row["other_error"] = a["error"], b["error"]
            row["explanation"] = ("both engines refuse with the identical error; no cost line exists to compare"
                                  if a["error"] == b["error"] else
                                  "both engines refuse, with different first errors (check order changed)")
        else:
            row["explanation"] = "one engine ran and the other refused; see per-engine sections"
        rows.append(row)
    return rows


def _fmt(x):
    return "-" if x is None else f"{x:,.2f}"


def _md_cell(text):
    return str(text).replace("|", "\\|").replace("\n", " ")


def _provenance(row):
    """Owner-ruling tag, its cited excerpt and any definition caveat carried by the spec input."""
    out = ""
    if row.get("owner_ruling"):
        out += f"; owner ruling `{row['owner_ruling']}`"
    if row.get("excerpt"):
        out += f"; excerpt `{_md_cell(row['excerpt'])}`"
    if row.get("caveat"):
        out += f"; caveat: {_md_cell(row['caveat'])}"
    return out


def render_markdown(report):
    L = []
    labels = " / ".join(BOUNDARY_LABELS)
    L += [f"# TCO engine trial {report['trial_id']}", "",
          f"**{labels}.** Every number below is a trial output from research-unverified inputs. "
          "It is not catalog data, not a published figure and must not be copied into any publication path.", "",
          "## Header", "",
          "| Item | Value |", "|---|---|",
          f"| Trial date | {report['trial_date']} |",
          f"| Pilot spec | `{report['spec_file']}` (blob SHA-256 `{report['spec_blob_sha256']}`) |",
          f"| Harness repo git SHA | `{report['harness_git_sha']}` |",
          f"| Scenario | first registration {report['scenario']['first_registration_date']} (SCENARIO), "
          f"market {report['scenario']['market']}, horizon from defaults pack |",
          f"| Boundary labels | {labels} |"]
    for name, run in report["engines"].items():
        L.append(f"| Engine `{name}` | version {run['engine_version']}, git `{run['git_sha']}`"
                 f"{' (dirty)' if run['git_dirty'] else ''}, AT tax pack {run['tax_pack_version']} "
                 f"(status {run['tax_pack_status']}), defaults {run['defaults_version']} "
                 f"({run['horizon_years_default']} y x {run['annual_km_default']} km/y) |")
    L += ["", "Settled owner decisions in force (from the packs, not changed here): DE floor-once rounding; "
          "AT § 57a cost range UNSOURCED_DEFAULT 60.30/94/157.32; NoVA M1 under § 6 Abs. 2; "
          "EUR 15 re-inspection UNSOURCED_DEFAULT.", "",
          "## Outcome summary", "", "| Car | Trim | " + " | ".join(
              f"{n}: status | {n}: total EUR | {n}: per month EUR" for n in report["engines"]) + " |",
          "|---|---|" + "---|---|---|" * len(report["engines"])]
    for car in report["cars"]:
        cells = []
        for n in report["engines"]:
            s = report["engines"][n]["cars"][car["car_id"]]
            cells += [s["status"], _fmt(s.get("total_eur")), _fmt(s.get("monthly_eur"))]
        L.append(f"| {car['display_name']} | {car['trim']} | " + " | ".join(cells) + " |")
    for car in report["cars"]:
        L += ["", f"## {car['display_name']} ({car['car_id']})", "",
              f"Trim: {car['trim']}. Selection: {car['trim_rationale']}", ""]
        for n, run in report["engines"].items():
            s = run["cars"][car["car_id"]]
            if s["status"] == "REFUSED":
                L += [f"Engine `{n}` ({run['engine_version']}): **REFUSED** - `{s['error']}`", ""]
            else:
                L += [f"Engine `{n}` ({run['engine_version']}): RAN", "",
                      "| Cost line | EUR | Engine provenance | Labels |", "|---|---:|---|---|"]
                L += [f"| {ln['line']} | {_fmt(ln['eur'])} | {ln['engine_provenance']} | {', '.join(ln['labels'])} |"
                      for ln in s["lines"]]
                L += [f"| **total ({s['years']} y)** | **{_fmt(s['total_eur'])}** | - | {labels} |",
                      f"| per month | {_fmt(s['monthly_eur'])} | - | {labels} |",
                      f"| per km (harness: total / (years x annual km)) | {s['per_km_eur']:.4f} | - | {labels} |", ""]
        L += ["Coverage:", "", "| Input | Status | Value | Citation / reason |", "|---|---|---|---|"]
        for row in car["coverage"]:
            if row["status"] == "MISSING":
                ev = row.get("evidence")
                cite = row.get("reason", "")
                if ev:
                    cite += f" (evidence: `{ev['source']}` `{ev['json_path']}` = `{json.dumps(ev['source_value'], ensure_ascii=False)}`)"
                L.append(f"| `{row['input']}` | MISSING | - | {cite} |")
            elif row["status"] == "SCENARIO":
                L.append(f"| `{row['input']}` | SCENARIO | `{row['value']}` | task scenario parameter |")
            else:
                tr = row.get("transform")
                tr_s = f"; transform {json.dumps(tr, ensure_ascii=False)}" if tr else ""
                L.append(f"| `{row['input']}` | RESEARCH_UNVERIFIED | `{row['value']}` | `{row['source']}` "
                         f"`{row['json_path']}` = `{json.dumps(row['source_value'], ensure_ascii=False)}`{tr_s}"
                         f"{_provenance(row)} |")
    L += ["", "## Sources (verified git-blob SHA-256 at the harness repo HEAD)", "",
          "| Alias | File | Blob SHA-256 |", "|---|---|---|"]
    L += [f"| `{a}` | `{s['file']}` | `{s['blob_sha256']}` |" for a, s in report["sources"].items()]
    if report["comparison"]:
        L += ["", "## Engine comparison", ""]
        for row in report["comparison"]:
            L.append(f"- **{row['car_id']}**: `{row['base']}` {row['base_status']} vs `{row['other']}` "
                     f"{row['other_status']} - {row['explanation']}.")
            for d in row["line_deltas"]:
                L.append(f"  - {d['line']}: {_fmt(d['base_eur'])} -> {_fmt(d['other_eur'])} (delta {_fmt(d['delta_eur'])})")
        if report.get("engine_change_notes"):
            L += ["", "Engine change notes (from the pilot spec, describing the compared engine refs):", ""]
            L += [f"- {note}" for note in report["engine_change_notes"]]
    if report.get("findings"):
        L += ["", "## Findings", ""] + [f"- {f}" for f in report["findings"]]
    L += ["", f"_{labels}_", ""]
    return "\n".join(L)


# --------------------------------------------------------------------------- orchestration

def safe_output_path(repo, rel):
    """Resolve an output path and refuse anything outside docs/trials or data/trials."""
    repo = Path(repo).resolve()
    target = (repo / rel).resolve()
    for allowed in ALLOWED_OUTPUT_DIRS:
        base = (repo / allowed).resolve()
        if target == base or base in target.parents:
            return target
    raise TrialError(f"refusing to write {rel!r}: outside {ALLOWED_OUTPUT_DIRS}")


def build_report(spec_path, repo, engine_refs):
    repo = Path(repo).resolve()
    spec_rel = Path(spec_path).resolve().relative_to(repo).as_posix()
    spec_blob = git_blob_bytes(repo, spec_rel)
    spec = json.loads(spec_blob.decode("utf-8"))
    sources = verify_sources(spec, repo)
    scenario_date = spec["scenario"]["first_registration_date"]
    date.fromisoformat(scenario_date)
    cars, vehicles = [], {}
    for car in spec["cars"]:
        vehicle, coverage = assemble_vehicle(car, sources)
        vehicles[car["car_id"]] = vehicle
        cars.append({"car_id": car["car_id"], "display_name": car["display_name"], "trim": car["trim"],
                     "trim_rationale": car.get("trim_rationale", ""), "powertrain_family": car["powertrain_family"],
                     "coverage": coverage,
                     "missing_inputs": [r["input"] for r in coverage if r["status"] == "MISSING"]})
    engines = {}
    for name, root in engine_refs:
        run = run_engine(root, vehicles, scenario_date)
        run["cars"] = {cid: car_summary(run, cid) for cid in vehicles}
        del run["results"]
        engines[name] = run
    return {
        "trial_id": spec["trial_id"], "trial_date": spec["trial_date"], "labels": list(BOUNDARY_LABELS),
        "spec_file": spec_rel, "spec_blob_sha256": hashlib.sha256(spec_blob).hexdigest(),
        "harness_git_sha": _git(repo, "rev-parse", "HEAD"), "scenario": spec["scenario"],
        "sources": spec["sources"], "engines": engines, "cars": cars,
        "comparison": compare(engines, list(vehicles)),
        "engine_change_notes": spec.get("engine_change_notes", []), "findings": spec.get("findings", []),
    }


def write_report(report, repo, out_dir="docs/trials"):
    md_path = safe_output_path(repo, f"{out_dir}/{report['trial_id']}.md")
    json_path = safe_output_path(repo, f"{out_dir}/{report['trial_id']}.json")
    md_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.write_text(render_markdown(report), encoding="utf-8", newline="\n")
    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return md_path, json_path


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("spec", help="pilot spec, e.g. data/trials/pilot_set_20261205.json (must be committed)")
    ap.add_argument("--repo", default=str(REPO_ROOT), help="repo holding the spec and research sources")
    ap.add_argument("--engine-ref", action="append", metavar="NAME=PATH",
                    help="engine checkout to run (repeatable); default: this repo as 'local'")
    ap.add_argument("--out-dir", default="docs/trials", help="must be inside docs/trials or data/trials")
    args = ap.parse_args(argv)
    refs = []
    for item in args.engine_ref or [f"local={args.repo}"]:
        name, sep, path = item.partition("=")
        if not sep or not name or not path:
            ap.error(f"--engine-ref needs NAME=PATH, got {item!r}")
        refs.append((name, path))
    try:
        safe_output_path(args.repo, args.out_dir)
        report = build_report(args.spec, args.repo, refs)
        md, js = write_report(report, args.repo, args.out_dir)
    except TrialError as exc:
        print(f"TRIAL REFUSED (fail closed, nothing written): {exc}", file=sys.stderr)
        return 2
    print(f"wrote {md}\nwrote {js}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
