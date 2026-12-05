#!/usr/bin/env python3
"""Deterministic coverage table for TCO pilot set v2 (TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION).

Reads committed research only (``git show``/blob bytes, no network, no catalog or
country-pack access) and records, for every Austrian trim row, which engine-required
fields are supported by an exact, single value with file, JSON path, git-blob
SHA-256 and a verbatim excerpt. Nothing is estimated: ranges stay ranges (field
missing), no value is converted, derived or collapsed, a net price is only taken
when the document prints it as a net price.

Owner rulings applied (2026-12-05):
- research that says "passenger"/"passenger car"/"Pkw" counts as M1 (tag OWNER_RULING_M1)
- kerb-weight ranges are not allowed (field left missing)
- never estimate, never collapse a range to a point, never derive net from gross

Usage: python scripts/pilot_coverage_v2.py [--repo .] [--out data/trials/pilot_candidates_v2_20261205]
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ATLAS_GLOB = "data/research/motor_atlas_mistral_b0*_2026*.json"
ADJUNCT_GLOB = "data/research/motor_atlas_mistral_b0*.json"
GOLD_VARIANTS = ("docs/evidence/autobahn-gold/variants/kia.ev3.my27.air-long-range-fwd.json",
                 "docs/evidence/autobahn-gold/variants/vw.tiguan.2026.tdi-150.json")
PR_REFS = {"#276": "origin/docs/first100-digest-intake-195-206",
           "#277": "origin/docs/first100-g18-ranking-source",
           "#278": "origin/docs/first100-intake-triage-16-134",
           "#279": "origin/docs/first100-intake-digest-209-219"}
CANDIDATES_REL = "data/research/first100/trial_input_candidates_20261205.json"

BEV_FIELDS = ("identity.powertrain", "identity.vehicle_class", "performance.electric_motor_continuous_power_w",
              "dimensions.own_weight_kg", "dimensions.max_permissible_mass_kg",
              "energy.consumption_wh_km.wltp_combined")
ICE_FIELDS = ("identity.powertrain", "identity.vehicle_class", "performance.combustion_engine_power_w",
              "dimensions.max_permissible_mass_kg", "emissions.co2_wltp_gpkm",
              "extensions.fuel_consumption_l_100km.wltp_combined", "offer.purchase_price_excl_vat_eur")
REQUIRED = {"bev": BEV_FIELDS, "ice": ICE_FIELDS}

OWNER_RULING = {
    "identity.vehicle_class": "OWNER_RULING_M1 (a research row stating 'passenger car'/'Pkw'/'passenger' counts as M1); "
                              "rows without any such wording stay missing",
    "dimensions.own_weight_kg": "none exists: kerb weight is only a range; needs a single value (CoC / Zulassungsschein Feld G); a range may not be used",
    "dimensions.max_permissible_mass_kg": "none exists: needs a research row printing the AT zulaessiges Gesamtgewicht",
    "performance.electric_motor_continuous_power_w": "none exists: needs a research row printing the statutory 30-min continuous power",
    "energy.consumption_wh_km.wltp_combined": "OWNER: a single value from a published range may NOT be picked; needs a research row with a single combined WLTP value",
    "performance.combustion_engine_power_w": "none exists: needs a single combustion-engine power in the AT list",
    "emissions.co2_wltp_gpkm": "none exists: needs a single WLTP CO2 value (range endpoints may not be picked)",
    "extensions.fuel_consumption_l_100km.wltp_combined": "none exists: needs a single combined WLTP consumption value",
    "offer.purchase_price_excl_vat_eur": "none exists: needs a research row printing the AT net (ex-VAT, ex-NoVA) list price for this exact trim; never derived from gross",
    "identity.powertrain": "none needed: fuel field is explicit",
}
DRIVER_MARKERS = ("inkl. fahrer", "mit 75 kg fahrer", "fahrer (75", "75 kg", "68 kg fahrer", "rl 2007/46", "2007/46/eg")
CORR_KEYWORDS = ("curb", "leergewicht", "eigengewicht", "gross_vehicle", "zgm", "gesamtgewicht", "continuous", "dauerleistung",
                 "kwh_100", "consumption", "verbrauch", "co2", "price", "preis", "netto", "vehicle_class", "mass_measurements",
                 "wltp", "power_kw")


def git_blob(repo, ref, rel):
    p = subprocess.run(["git", "-C", str(repo), "cat-file", "blob", f"{ref}:{rel}"], capture_output=True)
    if p.returncode:
        raise SystemExit(f"cannot read {ref}:{rel}: {p.stderr.decode(errors='replace')}")
    return p.stdout


def sha(b):
    return hashlib.sha256(b).hexdigest()


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def parse_range(s):
    return [float(t.replace(",", ".")) for t in re.findall(r"\d+(?:[.,]\d+)?", s)] if isinstance(s, str) else []


def cell(status, value=None, file=None, path=None, blob=None, excerpt=None, note=None, tag=None, ruling=None):
    c = {"status": status}
    if value is not None:
        c["value"] = value
    for k, v in (("file", file), ("json_path", path), ("blob_sha256", blob), ("excerpt", excerpt), ("note", note),
                 ("tag", tag), ("owner_ruling_to_close", ruling)):
        if v is not None:
            c[k] = v
    return c


def missing(field, reason, file=None, path=None, blob=None, excerpt=None):
    return cell("MISSING", file=file, path=path, blob=blob, excerpt=excerpt, note=reason,
                ruling=OWNER_RULING.get(field))


def excerpt_of(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=False)


def family_of(fuel, pt):
    f = (fuel or "").lower()
    if f.startswith(("elektr", "strom")):
        return "bev" if (pt or {}).get("combustion_engine") in (None, {}) and not re.search(r"hybrid", (pt or {}).get("hybrid_system_type") or "", re.I) else None
    if f in ("benzin", "super", "super plus", "diesel"):
        hs = (pt.get("hybrid_system_type") or "") + " " + (pt.get("fuel") or "")
        return None if re.search(r"hybrid|hev", hs, re.I) else "ice"
    return None


def atlas_row(rel, blob, idx, rec, adjunct_hits):
    fam_fuel = rec["powertrain"].get("fuel")
    pt = rec["powertrain"]
    fam = family_of(fam_fuel, pt)
    if fam is None:
        return None
    fuel = (fam_fuel or "").lower()
    base = f"[{idx}]"
    F = {}
    h = sha(blob)

    def at(path, v, status="COVERED", **kw):
        return cell(status, value=v, file=rel, path=f"{base}.{path}", blob=h, **kw)

    if fam == "bev":
        F["identity.powertrain"] = at("powertrain.fuel", "bev", excerpt=excerpt_of({"fuel": fam_fuel}))
    else:
        mapped = "ice_diesel" if fuel == "diesel" else "ice_petrol"
        F["identity.powertrain"] = at("powertrain.fuel", mapped, excerpt=excerpt_of({"fuel": fam_fuel}))
    vc = rec["identity"].get("vehicle_class")
    if vc == "passenger":
        F["identity.vehicle_class"] = at("identity.vehicle_class", "M1", status="COVERED_OWNER_RULING",
                                         tag="OWNER_RULING_M1", excerpt=excerpt_of({"vehicle_class": vc}),
                                         note="research label 'passenger' read as M1 under the owner ruling; no explicit 'M1' string in the record")
    else:
        F["identity.vehicle_class"] = missing("identity.vehicle_class", f"record vehicle_class is {vc!r}; no 'passenger car'/'Pkw' wording",
                                              rel, f"{base}.identity.vehicle_class", h)
    m = rec["mass_measurements"]
    cw, d = m.get("curb_weight_kg"), (m.get("curb_weight_definition") or "")
    if fam == "bev":
        if num(cw) and not m.get("curb_weight_range_kg"):
            driver = any(k in d.lower() for k in DRIVER_MARKERS)
            F["dimensions.own_weight_kg"] = at("mass_measurements.curb_weight_kg", cw, excerpt=excerpt_of(
                {"curb_weight_kg": cw, "curb_weight_definition": d}),
                note=("DEFINITION CAVEAT: " if driver else "definition caveat: ") +
                ("document weight includes a driver / EU 2007/46 basis, not the AT Eigengewicht; " if driver else "document does not state it is the AT Eigengewicht; ") +
                f"definition text: {d!r}", ruling="OWNER: confirm that this single document kerb weight (definition as quoted) may stand for the AT Eigengewicht")
            F["dimensions.own_weight_kg"]["definition_driver_inclusive"] = driver
        else:
            F["dimensions.own_weight_kg"] = missing("dimensions.own_weight_kg", "kerb weight is a range or absent (ranges not allowed)",
                                                    rel, f"{base}.mass_measurements.curb_weight_kg", h,
                                                    excerpt_of({"curb_weight_kg": cw, "missing_data_note": m.get("missing_data_note"),
                                                                "measurement_note": m.get("measurement_note")}))
    gvw = m.get("gross_vehicle_weight_kg")
    if num(gvw):
        F["dimensions.max_permissible_mass_kg"] = at("mass_measurements.gross_vehicle_weight_kg", gvw,
                                                      excerpt=excerpt_of({"gross_vehicle_weight_kg": gvw, "measurement_note": m.get("measurement_note")}))
    else:
        F["dimensions.max_permissible_mass_kg"] = missing("dimensions.max_permissible_mass_kg", "zGM absent or a range",
                                                          rel, f"{base}.mass_measurements.gross_vehicle_weight_kg", h,
                                                          excerpt_of({"gross_vehicle_weight_kg": gvw}))
    w = rec["wltp"]
    if fam == "bev":
        em = pt.get("electric_motor") or {}
        cp = em.get("continuous_power_30min_kW")
        if num(cp):
            F["performance.electric_motor_continuous_power_w"] = at(
                "powertrain.electric_motor.continuous_power_30min_kW", cp, excerpt=excerpt_of(
                    {k: em.get(k) for k in ("power_kW", "continuous_power_30min_kW", "continuous_power_30min_ps", "note") if k in em}),
                note="30-min window not always stated in the source; field name inherited from the B002 schema" if "nicht" in json.dumps(rec.get("verification_note", "")) else None)
        else:
            F["performance.electric_motor_continuous_power_w"] = missing("performance.electric_motor_continuous_power_w",
                                                                         "no continuous (30-min) power in the record",
                                                                         rel, f"{base}.powertrain.electric_motor.continuous_power_30min_kW", h,
                                                                         excerpt_of({"electric_motor": em}))
        cons, crange = w.get("consumption_combined_kwh_100km"), w.get("consumption_range_kwh_100km")
        r = parse_range(crange)
        if num(cons) and not (r and cons in r):
            F["energy.consumption_wh_km.wltp_combined"] = at("wltp.consumption_combined_kwh_100km", cons, excerpt=excerpt_of(
                {"consumption_combined_kwh_100km": cons, "consumption_range_kwh_100km": crange}),
                note=("range also published; the single combined value is stated separately" if crange else None))
        else:
            F["energy.consumption_wh_km.wltp_combined"] = missing("energy.consumption_wh_km.wltp_combined",
                                                                  "only a range (or a value equal to a range endpoint)" if (crange or cons is not None) else "no WLTP consumption",
                                                                  rel, f"{base}.wltp.consumption_combined_kwh_100km", h,
                                                                  excerpt_of({"consumption_combined_kwh_100km": cons, "consumption_range_kwh_100km": crange}))
    else:
        ce = pt.get("combustion_engine") or {}
        cp = ce.get("power_kW")
        if num(cp):
            F["performance.combustion_engine_power_w"] = at("powertrain.combustion_engine.power_kW", cp,
                                                            excerpt=excerpt_of({"power_kW": cp, "power_source_note": ce.get("power_source_note")}))
        else:
            F["performance.combustion_engine_power_w"] = missing("performance.combustion_engine_power_w", "no single combustion power",
                                                                 rel, f"{base}.powertrain.combustion_engine.power_kW", h, excerpt_of({"combustion_engine": ce}))
        co2, c2r = w.get("co2_combined_g_km"), w.get("co2_combined_g_km_range")
        if num(co2) and not c2r:
            F["emissions.co2_wltp_gpkm"] = at("wltp.co2_combined_g_km", co2, excerpt=excerpt_of({"co2_combined_g_km": co2}))
        else:
            F["emissions.co2_wltp_gpkm"] = missing("emissions.co2_wltp_gpkm", "no single WLTP CO2 (range or absent)",
                                                   rel, f"{base}.wltp.co2_combined_g_km", h, excerpt_of({"co2_combined_g_km": co2, "co2_combined_g_km_range": c2r}))
        lc, lr = w.get("consumption_combined_l_100km"), w.get("consumption_range_l_100km")
        rr = parse_range(lc if isinstance(lc, str) else lr)
        if num(lc) and not (lr and lc in parse_range(lr)):
            F["extensions.fuel_consumption_l_100km.wltp_combined"] = at("wltp.consumption_combined_l_100km", lc,
                                                                        excerpt=excerpt_of({"consumption_combined_l_100km": lc, "consumption_range_l_100km": lr}))
        else:
            F["extensions.fuel_consumption_l_100km.wltp_combined"] = missing(
                "extensions.fuel_consumption_l_100km.wltp_combined", "no single combined consumption (string/range/absent)",
                rel, f"{base}.wltp.consumption_combined_l_100km", h, excerpt_of({"consumption_combined_l_100km": lc, "consumption_range_l_100km": lr}))
        pr = rec["pricing"]
        txt = " | ".join(str(pr.get(k) or "") for k in ("price_note", "supporting_excerpt", "vat_status"))
        mt = re.search(r"[Nn]etto(?:preis)?\s*:?\s*(\d{1,3}(?:\.\d{3})*,\d{2}|\d+(?:\.\d+)?)\s*EUR", txt)
        if pr.get("is_exact_price") is True and mt:
            raw = mt.group(1)
            val = float(raw.replace(".", "").replace(",", ".")) if "," in raw else float(raw)
            F["offer.purchase_price_excl_vat_eur"] = at("pricing.price_note", val, excerpt=txt[max(0, mt.start() - 60):mt.end() + 80],
                                                        note="net price printed in the document; NoVA-exclusive basis NOT stated by the source (see owner ruling)",
                                                        ruling="OWNER: confirm that a printed AT 'netto' list price is the pre-NoVA ex-VAT base the engine requires")
        else:
            F["offer.purchase_price_excl_vat_eur"] = missing("offer.purchase_price_excl_vat_eur",
                                                             "no printed net price (gross-only or starting price); never derived",
                                                             rel, f"{base}.pricing.value_eur", h,
                                                             excerpt_of({"value_eur": pr.get("value_eur"), "vat_status": pr.get("vat_status"), "is_exact_price": pr.get("is_exact_price")}))
    ident = rec["identity"]
    label = " ".join(str(ident.get(k)) for k in ("make", "model", "trim", "powertrain_name") if ident.get(k))
    return build_row(rec["record_id"], label, fam, rel, idx, F, adjunct_hits.get(rec["record_id"], []), "atlas")


def build_row(key, label, fam, rel, idx, F, corr, kind):
    req = REQUIRED[fam]
    miss = [f for f in req if F.get(f, {}).get("status", "MISSING") == "MISSING"]
    for f in req:
        F.setdefault(f, missing(f, "not present in this source row"))
    flags = [f for f in req if F[f].get("note", "").startswith("DEFINITION CAVEAT")]
    return {"key": key, "label": label, "powertrain_family": fam, "source_kind": kind, "source_file": rel,
            "row_index": idx, "fields": {f: F[f] for f in req}, "covered_count": len(req) - len(miss),
            "required_count": len(req), "missing_fields": miss, "caveat_fields": flags,
            "adjunct_correction_hits": corr}


def collect_adjuncts(repo, ids):
    """Find corrections / mapping / collision entries that mention an AT record id AND a relevant field keyword."""
    hits = {}
    idre = re.compile("|".join(re.escape(i) for i in sorted(ids, key=len, reverse=True)))
    for p in sorted(glob.glob(str(repo / ADJUNCT_GLOB))):
        rel = Path(p).relative_to(repo).as_posix()
        if re.search(r"_b0\d\d_2026\d{4}\.json$", rel):
            continue
        blob = git_blob(repo, "HEAD", rel)
        h = sha(blob)
        doc = json.loads(blob)
        entries = []

        def walk(o, path):
            if isinstance(o, dict):
                txt = json.dumps(o, ensure_ascii=False)
                if len(txt) < 6000 and idre.search(txt):
                    entries.append((path, txt, o))
                    return
                for k, v in o.items():
                    walk(v, f"{path}.{k}" if path else k)
            elif isinstance(o, list):
                for i, v in enumerate(o):
                    walk(v, f"{path}[{i}]")
        walk(doc, "")
        for path, txt, o in entries:
            low = txt.lower()
            if not any(k in low for k in CORR_KEYWORDS):
                continue
            for rid in set(idre.findall(txt)):
                hits.setdefault(rid, []).append({"file": rel, "json_path": path, "blob_sha256": h,
                                                 "correction_id": o.get("correction_id") or o.get("conflict_id") or o.get("id"),
                                                 "excerpt": txt[:400]})
    return hits


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=str(Path(__file__).resolve().parents[1]))
    ap.add_argument("--out", default="data/trials/pilot_candidates_v2_20261205")
    a = ap.parse_args(argv)
    repo = Path(a.repo).resolve()
    atlas = []
    ids = set()
    for p in sorted(glob.glob(str(repo / ATLAS_GLOB))):
        rel = Path(p).relative_to(repo).as_posix()
        blob = git_blob(repo, "HEAD", rel)
        doc = json.loads(blob)
        if not isinstance(doc, list):
            continue
        for i, r in enumerate(doc):
            if (r.get("identity") or {}).get("market") == "AT":
                atlas.append((rel, blob, i, r))
                ids.add(r["record_id"])
    adj = collect_adjuncts(repo, ids)
    rows = []
    for rel, blob, i, r in atlas:
        row = atlas_row(rel, blob, i, r, adj)
        if row:
            rows.append(row)
    # gold variants (docs/evidence): explicit M1, but own weight / price caveats are encoded in the record
    for rel in GOLD_VARIANTS:
        blob = git_blob(repo, "HEAD", rel)
        h = sha(blob)
        v = json.loads(blob)
        idt, perf, dim, en, em, ex = (v.get(k) or {} for k in ("identity", "performance", "dimensions", "energy", "emissions", "extensions"))
        fam = "bev" if idt.get("powertrain") == "bev" else "ice"
        F = {}

        def g(path, val, **kw):
            return cell("COVERED", value=val, file=rel, path=path, blob=h, **kw)
        F["identity.powertrain"] = g("identity.powertrain", "bev" if fam == "bev" else ("ice_diesel" if "diesel" in idt["powertrain"] else "ice_petrol"),
                                     excerpt=excerpt_of({"powertrain": idt["powertrain"]}))
        F["identity.vehicle_class"] = g("identity.vehicle_class", idt["vehicle_class"], excerpt=excerpt_of({"vehicle_class": idt["vehicle_class"]}),
                                        note="explicit EU class string in the GOLD variant record")
        gv = dim.get("max_permissible_mass_kg")
        F["dimensions.max_permissible_mass_kg"] = g("dimensions.max_permissible_mass_kg", gv, excerpt=excerpt_of({"max_permissible_mass_kg": gv}))
        if fam == "bev":
            F["performance.electric_motor_continuous_power_w"] = g("performance.electric_motor_continuous_power_w", perf["electric_motor_continuous_power_w"],
                                                                   excerpt=excerpt_of({"electric_motor_continuous_power_w": perf["electric_motor_continuous_power_w"]}))
            F["dimensions.own_weight_kg"] = missing("dimensions.own_weight_kg", "own_weight_kg is null; curb_mass_kg 1810 is the lower end of curb_mass_range_kg [1810, 2030] (ranges not allowed)",
                                                    rel, "dimensions.own_weight_kg", h, excerpt_of({"own_weight_kg": dim.get("own_weight_kg"), "curb_mass_range_kg": dim.get("curb_mass_range_kg"), "curb_mass_kg": dim.get("curb_mass_kg")}))
            cons = (en.get("consumption_wh_km") or {})
            F["energy.consumption_wh_km.wltp_combined"] = missing("energy.consumption_wh_km.wltp_combined",
                                                                  "wltp_combined 149 equals the lower end of wltp_range_wh_km [149, 162] (range collapse refused)",
                                                                  rel, "energy.consumption_wh_km.wltp_combined", h, excerpt_of(cons))
        else:
            F["performance.combustion_engine_power_w"] = g("performance.combustion_engine_power_w", perf["combustion_engine_power_w"],
                                                           excerpt=excerpt_of({"combustion_engine_power_w": perf["combustion_engine_power_w"]}))
            F["emissions.co2_wltp_gpkm"] = missing("emissions.co2_wltp_gpkm", "139 is the lower end of co2_wltp_range_gpkm [139, 170] (note in the record: '139..170 range min')",
                                                   rel, "emissions.co2_wltp_gpkm", h, excerpt_of({"co2_wltp_gpkm": (v.get("emissions") or {}).get("co2_wltp_gpkm"), "co2_wltp_range_gpkm": (v.get("emissions") or {}).get("co2_wltp_range_gpkm")}))
            F["extensions.fuel_consumption_l_100km.wltp_combined"] = missing("extensions.fuel_consumption_l_100km.wltp_combined",
                                                                             "5.3 equals the lower end of wltp_range [5.3, 6.5]", rel,
                                                                             "extensions.fuel_consumption_l_100km.wltp_combined", h, excerpt_of(ex.get("fuel_consumption_l_100km")))
            F["offer.purchase_price_excl_vat_eur"] = missing("offer.purchase_price_excl_vat_eur",
                                                             "purchase_price_excl_vat_eur 33800 is DERIVED from the gross price (record: 'B=33800 is derived, not observed'); 36830 is net incl. NoVA",
                                                             rel, "offers[0].purchase_price_excl_vat_eur", h, excerpt_of({"price_excl_vat_incl_nova_eur": v["offers"][0].get("price_excl_vat_incl_nova_eur"), "price_tier": v["offers"][0].get("price_tier")}))
        label = f"{idt['make']} {idt['model']} {idt['variant_name']} (GOLD variant)"
        rows.append(build_row(v["variant_id"], label, fam, rel, None, F, [], "gold_variant"))
    # PR-branch candidate file (family-level exact values with nexus payload hashes; not usable by the harness at #273 HEAD)
    cand_blob = git_blob(repo, PR_REFS["#276"], CANDIDATES_REL)
    ch = sha(cand_blob)
    cand = json.loads(cand_blob)
    for name, car in cand["cars"].items():
        fam = "bev" if re.search(r"Tesla|Elroq|EV3|Renault 5", name) else "ice"
        F = {}
        by = {c["field"]: (i, c) for i, c in enumerate(car["candidates"])}

        def cc(prefix):
            for fld, (i, c) in by.items():
                if fld.startswith(prefix):
                    return i, c
            return None, None
        for field, pref in (("performance.electric_motor_continuous_power_w", "continuous motor power"),
                            ("dimensions.own_weight_kg", "exact AT kerb weight"),
                            ("energy.consumption_wh_km.wltp_combined", "WLTP consumption"),
                            ("performance.combustion_engine_power_w", "combustion power"),
                            ("emissions.co2_wltp_gpkm", "WLTP CO2")):
            if field not in REQUIRED[fam]:
                continue
            i, c = cc(pref)
            if c and c.get("value_type") == "single" and num(c["value"]):
                F[field] = cell("COVERED", value=c["value"], file=f"{PR_REFS['#276']}:{CANDIDATES_REL}", path=f"cars.{name}.candidates[{i}]",
                                blob=ch, excerpt=c["verbatim_excerpt"][:600],
                                note=f"nexus #{c['nexus_issue']} payload sha256 {c['payload_sha256']}; owner caveat: {c.get('audit_caveat') or 'none'}; "
                                     "row lives on PR #276-#279 branches, not at #273 HEAD, so the harness cannot hash-verify it",
                                ruling="OWNER: accept OeAMTC/ADAC-label value as statutory input" if field != "energy.consumption_wh_km.wltp_combined" else None)
            else:
                F[field] = missing(field, f"absent or range in candidates: {car['absent_fields'].get(pref) or (c or {}).get('value')}",
                                   f"{PR_REFS['#276']}:{CANDIDATES_REL}", f"cars.{name}", ch)
        F["identity.powertrain"] = cell("COVERED", value=fam, file=f"{PR_REFS['#276']}:{CANDIDATES_REL}", path=f"cars.{name}", blob=ch,
                                        excerpt=name, note="family label only")
        F["identity.vehicle_class"] = missing("identity.vehicle_class", car["absent_fields"].get("explicit vehicle class M1", "no class wording"),
                                              f"{PR_REFS['#276']}:{CANDIDATES_REL}", f"cars.{name}.absent_fields", ch)
        F["dimensions.max_permissible_mass_kg"] = missing("dimensions.max_permissible_mass_kg",
                                                          car["absent_fields"].get("gross weight (zuluessiges Gesamtgewicht)", "absent"),
                                                          f"{PR_REFS['#276']}:{CANDIDATES_REL}", f"cars.{name}.absent_fields", ch)
        if fam == "ice":
            F["offer.purchase_price_excl_vat_eur"] = missing("offer.purchase_price_excl_vat_eur", str(car["absent_fields"].get("exact AT net list price")),
                                                             f"{PR_REFS['#276']}:{CANDIDATES_REL}", f"cars.{name}.absent_fields", ch)
            F.setdefault("extensions.fuel_consumption_l_100km.wltp_combined", missing("extensions.fuel_consumption_l_100km.wltp_combined", str(car["absent_fields"].get("WLTP consumption")),
                                                                                    f"{PR_REFS['#276']}:{CANDIDATES_REL}", f"cars.{name}.absent_fields", ch))
        rows.append(build_row(name, name, fam, CANDIDATES_REL, None, F, [], "pr276_candidates"))
    rows.sort(key=lambda r: (-r["covered_count"], len(r["caveat_fields"]), r["key"]))
    out = {"schema_version": "1", "trial_id": "PILOT_CANDIDATES_V2_20261205",
           "labels": ["TRIAL", "RESEARCH_UNVERIFIED", "NOT_FOR_PUBLICATION"],
           "generator": "scripts/pilot_coverage_v2.py (deterministic; no model output enters this table)",
           "sources_scanned": {"atlas_files": sorted({r[0] for r in atlas}), "gold_variants": list(GOLD_VARIANTS),
                               "pr_refs": PR_REFS, "pr_candidates_file_blob_sha256": ch,
                               "not_scanned": ["b013 (PR #258 only, not on main or on #276-#279)"]},
           "rows_total": len(rows), "rows": rows}
    p = repo / (a.out + ".json")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(rows)} rows -> {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
