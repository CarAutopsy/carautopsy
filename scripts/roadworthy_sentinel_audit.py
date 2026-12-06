#!/usr/bin/env python3
"""OPERATION SENTINEL: field-level independent audit of all 15 ROADWORTHY records.

For every audited field: current value, source (file+url+sha), exact capture
line (page/table/row evidence), source value, transformation, independent
verdict, corrected value if required. Numerical fields are independently
recomputed: VAT pair, kW->PS, battery pair, consumption ratio, mass sum,
Austrian BEV motor tax (progressive, from country-packs/AT/taxes.yaml),
operating TCO (from country-packs/AT/defaults.yaml), finance sanity.
Output: docs/roadworthy/sentinel/ JSON + Markdown matrix + discrepancy register.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from tco_adapter import adapt_record  # noqa: E402

VARIANTS = [
    "renault.5.etech.52kwh-150", "renault.scenic.etech.220-long-range-iconic",
    "kia.ev3.standard-range-air", "tesla.model-y.hinterradantrieb.rwd",
    "volkswagen.id3.neo.79-style", "renault.megane.etech.220-long-range-techno",
    "renault.r4.etech.150-techno", "citroen.c3.etank.113-standard-you",
    "fiat.grande-panda.electro.la-prima", "peugeot.208.etank.156-gt-exclusive",
    "jeep.avenger.elettrica.longitude", "alfa-romeo.junior.elettrica",
    "audi.q4-etron.40-advanced", "bmw.ix1.xdrive30", "peugeot.2008.etank.156-style",
]

CAPTURE_FIELD = "extraction_capture"


def load_capture(ev: dict):
    for s in ev.get("primary_sources", []):
        cap = s.get(CAPTURE_FIELD)
        if cap:
            p = ROOT / cap
            if p.exists():
                lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
                return s, lines
    return None, []


def audit_part2(rec, ev, src, lines, price_src, rows, issues, cont, en, dim, pw, wt, tariff, defaults):
    def add(field, current, source_kind, source_value, transformation, verdict, cap_ref=None):
        rows.append({"field": field, "current_value": current, "source_kind": source_kind,
                     "source_ref": (src or {}).get("url") if source_kind == "ADAC" else price_src.get("url"),
                     "capture_line": cap_ref[0] if cap_ref else None,
                     "capture_excerpt": (cap_ref[1] or "")[:160] if cap_ref else None,
                     "source_value": source_value, "transformation": transformation, "verdict": verdict})
        if verdict in ("DISCREPANCY", "UNKNOWN_UNDOCUMENTED", "CONFLICT_UNRESOLVED"):
            issues.append(f"{field}: {verdict} (current={current}, source={source_value})")

    wl = (en.get("consumption_wh_km") or {}).get("wltp_combined")
    cap = find_line(lines, r"Verbrauch pro 100 km[^:]*\(WLTP\)\s+(\d+[.,]\d?)\s*kWh")
    if cap[1]:
        src_v = num_de(cap[1]) * 100
        add("energy.consumption_wh_km.wltp_combined", wl, "ADAC", cap[1], f"{src_v} Wh/km",
            "CONFIRMED" if wl == src_v else "DISCREPANCY", cap_ref=cap)
    else:
        add("energy.consumption_wh_km.wltp_combined", wl, "ADAC", None, None, "UNKNOWN_UNDOCUMENTED")
    rw = (en.get("consumption_wh_km") or {}).get("real_world")
    cap = find_line(lines, r"Ecotest Verbrauch/Reichweite\s+(\d+[.,]\d?)\s*kWh|Autotest-Verbrauch\s+(\d+[.,]\d?)\s*kWh")
    if cap[1]:
        m = re.search(r"(\d+[.,]\d?)\s*kWh", cap[1])
        src_v = num_de(m.group(1)) * 100
        add("energy.consumption_wh_km.real_world", rw, "ADAC", cap[1], f"{src_v} Wh/km (incl. charging losses)",
            "CONFIRMED" if rw == src_v else "DISCREPANCY", cap_ref=cap)
    else:
        add("energy.consumption_wh_km.real_world", rw, "ADAC", None, None, "UNKNOWN_UNDOCUMENTED")
    if wl and rw and rw < wl:
        issues.append(f"plausibility: real_world {rw} < wltp {wl}")
    ow, gv = dim.get("own_weight_kg"), dim.get("max_permissible_mass_kg")
    cap = find_line(lines, r"Leergewicht/Zuladung\s+(\d[\d.]+)/(\d+)\s*kg")
    if cap[1]:
        m = re.search(r"(\d[\d.]+)/(\d+)\s*kg", cap[1])
        a, b = int(m.group(1).replace(".", "")), int(m.group(2))
        add("dimensions.own_weight_kg", ow, "ADAC", cap[1], f"{a} kg (test car Leergewicht)",
            "CONFIRMED" if ow == a else "DISCREPANCY", cap_ref=cap)
        ssum = a + b
        mass_ok = gv is not None and (gv == ssum or abs(gv - ssum) <= 120)
        add("dimensions.max_permissible_mass_kg", gv, "AT-doc/atlas GVW", f"documented sum {a}+{b}={ssum}",
            "GVW from AT document; ADAC sum cross-check", "CONFIRMED" if mass_ok else "CONFLICT_UNRESOLVED")
    else:
        add("dimensions.own_weight_kg", ow, "ADAC", None, None, "UNKNOWN_UNDOCUMENTED")
    if ow and gv and ow >= gv:
        issues.append("plausibility: own_weight >= max_mass")
    add("emissions.co2_wltp_gpkm", rec["emissions"].get("co2_wltp_gpkm"), "ADAC",
        find_line(lines, r"CO2 \[g/km\]")[1], "0 g/km BEV convention",
        "CONFIRMED" if rec["emissions"].get("co2_wltp_gpkm") == 0 else "DISCREPANCY")
    offer = rec["offers"][0]
    price, lp = offer.get("purchase_price_excl_vat_eur"), offer.get("list_price_minor")
    vat_ok = lp is not None and abs(lp / 100.0 - round(price * 1.2, 2)) <= 0.02
    add("offers.0.purchase_price_excl_vat_eur", price, "AT-PL", price_src.get("url"),
        f"netto x 1.2 = {round(price * 1.2, 2)} vs brutto {lp / 100 if lp else None}", "CONFIRMED" if vat_ok else "DISCREPANCY")
    add("offers.0.list_price_minor", lp, "AT-PL", price_src.get("url"), "brutto minor units", "CONFIRMED" if vat_ok else "DISCREPANCY")
    cap = find_line(lines, r"Garantie/garantierte Kapazität\s+(.{0,70})")
    w = rec.get("warranty") or {}
    if cap[1]:
        m = re.search(r"(\d+)\s*Jahre,\s*([\d.]+)", cap[1])
        by, bkm = (int(m.group(1)), int(float(m.group(2).replace(".", "")))) if m else (None, None)
        add("warranty.battery_years/battery_km", [w.get("battery_years"), w.get("battery_km")], "ADAC", cap[1],
            f"{by}y/{bkm}km", "CONFIRMED" if (w.get("battery_years") == by and w.get("battery_km") == bkm) else "DISCREPANCY", cap_ref=cap)
        add("warranty.vehicle_years/vehicle_km", [w.get("vehicle_years"), w.get("vehicle_km")], "ADAC", cap[1],
            "battery guarantee only — vehicle terms NOT in the cited source",
            "CONFIRMED" if w.get("vehicle_years") is None else "DISCREPANCY")
    else:
        add("warranty.*", [w.get("battery_years"), w.get("vehicle_years")], "ADAC", None, None, "UNKNOWN_UNDOCUMENTED")
    return rows, issues, rw
    ev_rel = (rec.get("extensions", {}).get("roadworthy", {}) or {}).get("evidence_artifact")
    ev = json.loads((ROOT / ev_rel).read_text(encoding="utf-8")) if ev_rel else {}
    src, lines = load_capture(ev)
    price_src = next((s for s in ev.get("primary_sources", []) if s.get("source_id") == "AT-PL"), {})
    rows, issues = [], []

    def add(field, current, source_kind, source_value, transformation, verdict, cap_ref=None):
        rows.append({"field": field, "current_value": current, "source_kind": source_kind,
                     "source_ref": (src or {}).get("url") if source_kind == "ADAC" else price_src.get("url"),
                     "capture_line": cap_ref[0] if cap_ref else None,
                     "capture_excerpt": (cap_ref[1] or "")[:160] if cap_ref else None,
                     "source_value": source_value, "transformation": transformation,
                     "verdict": verdict})
        if verdict in ("DISCREPANCY", "UNKNOWN_UNDOCUMENTED", "CONFLICT_UNRESOLVED"):
            issues.append(f"{field}: {verdict} (current={current}, source={source_value})")

    ident, perf, en, dim = rec["identity"], rec["performance"], rec["energy"], rec["dimensions"]
    cap = find_line(lines, r"Maximale Leistung\s+(\d+)\s*kW")
    if cap[1]:
        kw, ps = kw_ps(cap[1])
        expected_ps = round(kw * 1.35962)
        ok = abs(kw * 1000 - (perf.get("electric_motor_peak_power_w") or 0)) <= 500 and abs(expected_ps - ps) <= 1
        add("performance.electric_motor_peak_power_w", perf.get("electric_motor_peak_power_w"), "ADAC",
            cap[1], f"{kw} kW x 1.35962 = {expected_ps} PS (printed {ps})",
            "CONFIRMED" if ok else "DISCREPANCY", cap_ref=cap)
    else:
        add("performance.electric_motor_peak_power_w", perf.get("electric_motor_peak_power_w"), "ADAC", None, None, "UNKNOWN_UNDOCUMENTED")
    cap = find_line(lines, r"Dauerleistung (?:nach Fahrzeugschein |laut )?(\d+)\s*kW")
    cont = perf.get("electric_motor_continuous_power_w")
    if cap[1]:
        src_kw = int(re.search(r"(\d+)\s*kW", cap[1]).group(1))
        add("performance.electric_motor_continuous_power_w", cont, "ADAC", cap[1],
            f"{src_kw} kW -> {src_kw * 1000} W", "CONFIRMED" if cont == src_kw * 1000 else "DISCREPANCY", cap_ref=cap)
    else:
        add("performance.electric_motor_continuous_power_w", cont, "ADAC", None, None, "UNKNOWN_UNDOCUMENTED")
    if cont and perf.get("electric_motor_peak_power_w") and cont > perf["electric_motor_peak_power_w"]:
        issues.append("plausibility: continuous > peak")
    cap = find_line(lines, r"(Front|Heck|Allrad)antrieb|Kraftübertragung\s+\w+|Hinterrad")
    dv = perf.get("drive")
    if cap[1]:
        mapped = ("fwd" if re.search(r"Frontantrieb|Kraftübertragung Vorderrad", cap[1], re.I)
                  else ("rwd" if re.search(r"Heckantrieb|Hinterrad", cap[1], re.I) else "awd"))
        add("performance.drive", dv, "ADAC", cap[1], f"-> {mapped}", "CONFIRMED" if dv == mapped else "DISCREPANCY", cap_ref=cap)
    else:
        add("performance.drive", dv, "ADAC", None, None, "UNKNOWN_UNDOCUMENTED")
    cap = find_line(lines, r"Batteriegr[oö]ss?e?.*?(\d+[.,]\d?)\s*kWh\s*/\s*(\d+[.,]\d?)\s*kWh")
    bu, bg = en.get("battery_usable_wh"), en.get("battery_gross_wh")
    if cap[1]:
        m = re.search(r"(\d+[.,]\d?)\s*kWh\s*/\s*(\d+[.,]\d?)", cap[1])
        g, u = num_de(m.group(1)) * 1000, num_de(m.group(2)) * 1000
        add("energy.battery_usable_wh", bu, "ADAC", cap[1], f"{u} Wh", "CONFIRMED" if bu == u else "DISCREPANCY", cap_ref=cap)
        add("energy.battery_gross_wh", bg, "ADAC", cap[1], f"{g} Wh", "CONFIRMED" if bg == g else "DISCREPANCY")
    else:
        add("energy.battery_usable_wh", bu, "ADAC", None, None, "UNKNOWN_UNDOCUMENTED")
        add("energy.battery_gross_wh", bg, "ADAC", None, None, "UNKNOWN_UNDOCUMENTED")
    if bu and bg and bu > bg:
        issues.append("plausibility: usable > gross battery")
    return rec, ev, src, lines, price_src, rows, issues, cont, ident, perf, en, dim


def audit_part3(vid, rec, rows, issues, rw, cont, dim, pw, wt, tariff, defaults):
    def add(field, current, source_kind, source_value, transformation, verdict):
        rows.append({"field": field, "current_value": current, "source_kind": source_kind,
                     "source_ref": "country-packs/AT", "source_value": source_value,
                     "transformation": transformation, "verdict": verdict})
        if verdict != "CONFIRMED":
            issues.append(f"{field}: {verdict} (current={current}, source={source_value})")

    cont_kw = (cont or 0) / 1000.0
    gv = dim.get("max_permissible_mass_kg")
    monthly = progressive(cont_kw, pw["deduction"], pw["min"], pw["tiers"]) + progressive(gv or 0, wt["deduction"], wt["min"], wt["tiers"])
    tax_5y = round(monthly * 60, 2)
    rec_md = ROOT / "docs" / "trials" / ("ROADWORTHY_" + vid.replace(".", "_").replace("-", "_").upper() + "_20261206.md")
    rec_tax = rec_total = None
    if rec_md.exists():
        for l in rec_md.read_text(encoding="utf-8").splitlines():
            if "| motor_tax |" in l:
                rec_tax = num_de(l.split("|")[2].strip().replace(".", "").replace(" ", ""))
            if "total (5 y)" in l:
                rec_total = num_de(l.split("|")[2].strip().replace(".", "").replace(" ", ""))
    add("engine.motor_tax_5y", rec_tax, "INDEPENDENT-RECOMPUTE",
        f"progressive taxes.yaml bev_m1: {monthly:.2f} EUR/month x 60",
        f"continuous {cont_kw} kW (ded {pw['deduction']}, min {pw['min']}), GVW {gv} kg (ded {wt['deduction']}, min {wt['min']})",
        "CONFIRMED" if rec_tax is not None and abs(rec_tax - tax_5y) <= 0.05 else "DISCREPANCY")
    energy_5y = round((rw or 0) * 75000 / 1e6 * tariff, 2)
    fixed = defaults.get("maintenance", 0) + defaults.get("insurance", 0) + defaults.get("tyres", 0) + defaults.get("inspection", 0)
    tco_5y = round(energy_5y + fixed + (rec_tax or 0), 2)
    add("engine.tco_total_5y", rec_total, "INDEPENDENT-RECOMPUTE",
        f"energy {rw}x75000x{tariff}={energy_5y}; fixed {fixed}; +tax {rec_tax} -> {tco_5y}",
        "operating-cost sum", "CONFIRMED" if rec_total is not None and abs(rec_total - tco_5y) <= 1.0 else "DISCREPANCY")
    for kind in ("cash", "loan", "lease"):
        p = ROOT / "docs" / "roadworthy" / "engine_runs" / f"finance_{kind}_{vid}.json"
        add(f"engine.finance_{kind}", "present" if p.exists() else "MISSING", "ENGINE",
            p.name if p.exists() else None, "scenario payload x acquisition mode",
            "CONFIRMED" if p.exists() else "DISCREPANCY")
    adapted = adapt_record(rec)
    add("adapter.accepted", adapted["accepted"], "ADAPTER", adapted["missing_mandatory_inputs"],
        "mandatory-input gate", "CONFIRMED" if adapted["accepted"] else "DISCREPANCY")
    return rows, issues


def main() -> int:
    pw, wt = parse_taxes()
    tariff, defaults = 0.35, {"maintenance": 150.0, "insurance": 900.0, "tyres": 400.0, "inspection": 0.0}
    dtxt = (ROOT / "country-packs" / "AT" / "defaults.yaml").read_text(encoding="utf-8")
    for key in ("maintenance", "insurance", "tyres", "inspection"):
        m = re.search(rf"{key}\S*:\s*\{{[^}}]*?value_eur_per_year:\s*([\d.]+)", dtxt)
        if m:
            defaults[key] = float(m.group(1))
    m = re.search(r"default_tariff_eur_kwh:\s*\{[^}]*?value:\s*([\d.]+)", dtxt)
    if m:
        tariff = float(m.group(1))
    report = {"schema_version": 1, "operation": "OPERATION SENTINEL field-level audit",
              "tariff_eur_kwh": tariff, "defaults": defaults, "variants": {}, "discrepancies": {}}
    for vid in VARIANTS:
        rec = json.loads((ROOT / "catalog" / "variants" / f"{vid}.json").read_text(encoding="utf-8"))
        ev_rel = (rec.get("extensions", {}).get("roadworthy", {}) or {}).get("evidence_artifact")
        ev = json.loads((ROOT / ev_rel).read_text(encoding="utf-8")) if ev_rel else {}
        src, lines = load_capture(ev)
        price_src = next((s for s in ev.get("primary_sources", []) if s.get("source_id") == "AT-PL"), {})
        rows, issues = [], []

        def add(field, current, source_kind, source_value, transformation, verdict, cap_ref=None):
            rows.append({"field": field, "current_value": current, "source_kind": source_kind,
                         "source_ref": (src or {}).get("url") if source_kind == "ADAC" else price_src.get("url"),
                         "capture_line": cap_ref[0] if cap_ref else None,
                         "capture_excerpt": (cap_ref[1] or "")[:160] if cap_ref else None,
                         "source_value": source_value, "transformation": transformation, "verdict": verdict})
            if verdict != "CONFIRMED":
                issues.append(f"{field}: {verdict} (current={current}, source={source_value})")

        perf, en, dim = rec["performance"], rec["energy"], rec["dimensions"]
        cap = find_line(lines, r"Maximale Leistung\s+(\d+)\s*kW")
        peak = perf.get("electric_motor_peak_power_w")
        if cap[1]:
            kw, ps = kw_ps(cap[1])
            exp_ps = round(kw * 1.35962)
            add("performance.electric_motor_peak_power_w", peak, "ADAC", cap[1],
                f"{kw} kW x 1.35962 = {exp_ps} PS (printed {ps})",
                "CONFIRMED" if abs(kw * 1000 - (peak or 0)) <= 500 and abs(exp_ps - ps) <= 1 else "DISCREPANCY", cap_ref=cap)
        else:
            add("performance.electric_motor_peak_power_w", peak, "ADAC", None, None, "UNKNOWN_UNDOCUMENTED")
        cap = find_line(lines, r"Dauerleistung (?:nach Fahrzeugschein |laut )?(\d+)\s*kW")
        cont = perf.get("electric_motor_continuous_power_w")
        if cap[1]:
            src_kw = int(re.search(r"(\d+)\s*kW", cap[1]).group(1))
            add("performance.electric_motor_continuous_power_w", cont, "ADAC", cap[1],
                f"{src_kw} kW -> {src_kw * 1000} W", "CONFIRMED" if cont == src_kw * 1000 else "DISCREPANCY", cap_ref=cap)
        else:
            add("performance.electric_motor_continuous_power_w", cont, "ADAC", None, None, "UNKNOWN_UNDOCUMENTED")
        if cont and peak and cont > peak:
            issues.append("plausibility: continuous > peak")
        cap = find_line(lines, r"(Front|Heck|Allrad)antrieb|Kraftübertragung\s+\w+|Hinterrad")
        dv = perf.get("drive")
        if cap[1]:
            mapped = ("fwd" if re.search(r"Frontantrieb|Kraftübertragung Vorderrad", cap[1], re.I)
                      else ("rwd" if re.search(r"Heckantrieb|Hinterrad", cap[1], re.I) else "awd"))
            add("performance.drive", dv, "ADAC", cap[1], f"-> {mapped}", "CONFIRMED" if dv == mapped else "DISCREPANCY", cap_ref=cap)
        else:
            add("performance.drive", dv, "ADAC", None, None, "UNKNOWN_UNDOCUMENTED")
        cap = find_line(lines, r"Batteriegr[oö]ss?e?.*?(\d+[.,]\d?)\s*kWh\s*/\s*(\d+[.,]\d?)\s*kWh")
        bu, bg = en.get("battery_usable_wh"), en.get("battery_gross_wh")
        if cap[1]:
            m = re.search(r"(\d+[.,]\d?)\s*kWh\s*/\s*(\d+[.,]\d?)", cap[1])
            g, u = num_de(m.group(1)) * 1000, num_de(m.group(2)) * 1000
            add("energy.battery_usable_wh", bu, "ADAC", cap[1], f"{u} Wh", "CONFIRMED" if bu == u else "DISCREPANCY", cap_ref=cap)
            add("energy.battery_gross_wh", bg, "ADAC", cap[1], f"{g} Wh", "CONFIRMED" if bg == g else "DISCREPANCY")
        else:
            add("energy.battery_usable_wh", bu, "ADAC", None, None, "UNKNOWN_UNDOCUMENTED")
            add("energy.battery_gross_wh", bg, "ADAC", None, None, "UNKNOWN_UNDOCUMENTED")
        if bu and bg and bu > bg:
            issues.append("plausibility: usable > gross battery")
        rows, issues, rw = audit_part2(rec, ev, src, lines, price_src, rows, issues, cont, en, dim, pw, wt, tariff, defaults)
        rows, issues = audit_part3(vid, rec, rows, issues, rw, cont, dim, pw, wt, tariff, defaults)
        report["variants"][vid] = {"fields": rows, "plausibility": [i for i in issues if i.startswith("plausibility")]}
        discrep = [i for i in issues if not i.startswith("plausibility")]
        if discrep:
            report["discrepancies"][vid] = discrep
    out = ROOT / "docs" / "roadworthy" / "sentinel"
    out.mkdir(parents=True, exist_ok=True)
    (out / "sentinel_audit_matrix_20261207.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    md = ["# OPERATION SENTINEL — field-level audit matrix (2026-12-07)", "",
          f"Independent recomputation from country-packs/AT (tariff {tariff} EUR/kWh, defaults {defaults}).", ""]
    for vid, v in report["variants"].items():
        md.append(f"## {vid}")
        md.append("| field | current | source | line | source value | transformation | verdict |")
        md.append("|---|---|---|---|---|---|---|")
        for r in v["fields"]:
            md.append(f"| {r['field']} | {r['current_value']} | {r['source_kind']} | {r.get('capture_line') or '-'} | {str(r.get('capture_excerpt') or r.get('source_value'))[:110]} | {str(r.get('transformation'))[:80]} | **{r['verdict']}** |")
        md.extend(f"- plausibility: {p}" for p in v["plausibility"])
        md.append("")
    (out / "sentinel_audit_matrix_20261207.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    reg = ["# SENTINEL discrepancy register (2026-12-07)", ""]
    if report["discrepancies"]:
        for vid, items in report["discrepancies"].items():
            reg.append(f"## {vid}")
            reg.extend(f"- {i}" for i in items)
            reg.append("")
    else:
        reg.append("No discrepancies.")
    (out / "sentinel_discrepancy_register_20261207.md").write_text("\n".join(reg) + "\n", encoding="utf-8")
    print("AUDITED", len(report["variants"]), "variants;", sum(len(v) for v in report["discrepancies"].values()), "discrepancy entries")
    return 0





def find_line(lines, pattern, flags=re.I):
    rx = re.compile(pattern, flags)
    for i, ln in enumerate(lines, 1):
        if rx.search(ln):
            return i, ln.strip()
    return None, None


def num_de(s):
    m = re.search(r"(\d{1,3}(?:\.\d{3})*|\d+),(\\d)", s) if False else re.search(r"(\d{1,3}(?:\.\d{3})*|\d+),(\d+)", s)
    if not m:
        m = re.search(r"(\d+(?:\.\d+)?)", s)
        return float(m.group(1).replace(".", "")) if m else None
    return float(m.group(1).replace(".", "").replace(",", "."))


def kw_ps(line):
    m = re.search(r"(\d+)\s*kW\s*\((\d+)\s*PS\)", line)
    return (int(m.group(1)), int(m.group(2))) if m else (None, None)


def parse_taxes():
    txt = (ROOT / "country-packs" / "AT" / "taxes.yaml").read_text(encoding="utf-8")
    blk = txt[txt.index("bev_m1"):]
    pw = {"deduction": float(re.search(r"deduction_kw:\s*(\d+)", blk).group(1)),
          "min": float(re.search(r"minimum_taxable_kw:\s*(\d+)", blk).group(1)),
          "tiers": [(float(a), float(b)) for a, b in re.findall(r"up_to_kw:\s*(\d+),\s*rate_eur_per_kw:\s*([\d.]+)", blk)]}
    wt = {"deduction": float(re.search(r"deduction_kg:\s*(\d+)", blk).group(1)),
          "min": float(re.search(r"minimum_taxable_kg:\s*(\d+)", blk).group(1)),
          "tiers": [(float(a), float(b)) for a, b in re.findall(r"up_to_kg:\s*(\d+),\s*rate_eur_per_kg:\s*([\d.]+)", blk)]}
    last = re.search(r"rate_eur_per_kg:\s*([\d.]+)", blk[blk.rfind("up_to_kg"):]) or re.findall(r"rate_eur_per_kg:\s*([\d.]+)", blk)
    wt["tiers"].append((None, float(re.findall(r"rate_eur_per_kg:\s*([\d.]+)", blk)[-1])))
    pw["tiers"].append((None, float(re.findall(r"rate_eur_per_kw:\s*([\d.]+)", blk)[-1])))
    return pw, wt


def progressive(value, deduction, minimum, tiers):
    taxable = max(value - deduction, minimum)
    total, prev = 0.0, 0.0
    for up_to, rate in tiers:
        if up_to is None:
            total += (taxable - prev) * rate
            break
        span = min(taxable, up_to) - prev
        if span > 0:
            total += span * rate
        prev = up_to
        if taxable <= up_to:
            break
    return total


if __name__ == "__main__":
    raise SystemExit(main())
