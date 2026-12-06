#!/usr/bin/env python3
"""ROADWORTHY-III batch pipeline: params -> evidence artifacts -> records (+ specs).

Modes:
  compose  â€” write evidence artifacts + catalogue records, validate with the adapter
  specs    â€” (after evidence blobs are committed) write trial specs from a shas map
Never invents values: every field comes from the committed params file, which
carries per-field sources/limitations reviewed by the operator.
"""
from __future__ import annotations

import argparse
import json`nfrom datetime import datetime, timezone
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

PRICE_SOURCE_URL = "price"


def write_evidence(v: dict, ev_path: Path) -> None:
    f = v["fields"]
    a = v["adac"]
    price = v["price"]
    atlas = v["atlas"]
    ev = {
        "schema_version": 1,
        "evidence_id": f"ROADWORTHY-III-{v['variant_id']}",
        "operation": "OPERATION ROADWORTHY III batch (deterministic composer pipeline)",
        "collected_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "collector": "Cline (agent); ADAC PDF extraction via pdfplumber on architekt-vm-01; AT price from committed atlas batch",
        "subject": v["variant_id"],
        "primary_sources": [
            {
                "source_id": "AT-PL",
                "publisher": "manufacturer Austria (via committed atlas batch record)",
                "title": f"AT price document for {atlas['record_id']}",
                "url": price["source_url"],
                "retrieved_at": price["date"],
                "rights": price["license"],
                "downstream_record": f"{atlas['file']} record_id {atlas['record_id']}",
                "note": "prices documented by the atlas extraction; the atlas batch blob sha256 is recorded in the trial spec",
                **({"sha256_of_capture": price["capture_sha256"], "capture_file": price["capture_file"]} if price.get("capture_sha256") else {}),
            },
            {
                "source_id": "ADAC-TEST",
                "publisher": "ADAC e.V.",
                "title": a["title"],
                "url": a["pdf_url"],
                "sha256_of_pdf": a["sha256"],
                "extraction_capture": a["capture"],
                "rights": "factual technical-data quotation from a published club test",
            },
        ],
        "fields": {
            "identity.powertrain": {"value": "bev", "source": "atlas batch record + ADAC electric drive", "transform": "enum -> bev", "evidence_status": "verified"},
            "identity.vehicle_class": {"value": "M1", "basis": "KFG M1; convention per pilot_set_v2 and eea-2887803", "evidence_status": "verified"},
            "registration.first_registration_date": {"value": "SCENARIO", "scenario_value": "2026-12-06", "basis": "operation scenario: new vehicle", "evidence_status": "scenario"},
            "dimensions.max_permissible_mass_kg": {"value": f["max_permissible_mass_kg"], "source": "atlas GVW" if f["max_mass_source"] == "atlas" else "documented Leergewicht+Zuladung sum (ADAC)", "evidence_status": "verified" if f["max_mass_source"] == "atlas" else "approximate", "limitation": f["max_mass_limitation"]},
            "dimensions.own_weight_kg": {"value": f["own_weight_kg"], "source": f"{a['title']} Leergewicht/Zuladung (test car)", "evidence_status": "approximate", "limitation": "KDV 1967 Par. 1k Eigengewicht equivalence open (foreign-MRO guard); analytical candidate, statutory_use_permitted=false; CONDITIONAL only. Engine motor-tax line item: statutory formula, approximate input â€” amounts are scenario values."},
            "performance.electric_motor_continuous_power_w": {"value": f["continuous_w"], "source": f["continuous_note"], "evidence_status": "verified", "note": "peak separate per retraction #153 rule"},
            "performance.drive": {"value": f["drive"], "source": f["drive_note"], "evidence_status": "verified", "note": "drivetrain type as documented in the cited sources; peak/continuous separate per retraction #153 rule"},
            "performance.electric_motor_peak_power_w": {"value": f["peak_w"], "source": "ADAC 'Maximale Leistung' / atlas", "evidence_status": "verified", "note": "documentation only; not an adapter or engine input"},
            "energy.consumption_wh_km.wltp_combined": {"value": f["wltp_wh_km"], "source": f["wltp_source"], "evidence_status": "verified"},
            "energy.consumption_wh_km.real_world": {"value": f["real_world_wh_km"], "source": f["real_world_source"], "evidence_status": "approximate", "limitation": "single ADAC Ecotest vehicle; includes charging losses"},
            "emissions.co2_wltp_gpkm": {"value": 0, "basis": "BEV tailpipe CO2 = 0; convention per eea-2887803", "evidence_status": "verified"},
            "purchase_price_excl_vat_eur": {"value": price["excl_vat"], "source": f"AT-PL via {atlas['record_id']} (netto documented)", "evidence_status": "verified" if price.get("netto_documented") else "approximate", "vat_basis": price["vat_basis"], "price_date": price["date"]},
            "list_price_minor": {"value": price["list_minor"], "source": "AT-PL brutto via atlas", "evidence_status": "verified"},
            "energy.battery_usable_wh": {"value": f["battery_usable_wh"], "source": "ADAC BatteriegrÃ¶ÃŸe nutzbar", "evidence_status": "verified", "limitation": f.get("battery_limitation")},
            "energy.battery_gross_wh": {"value": f.get("battery_gross_wh"), "source": "ADAC BatteriegrÃ¶ÃŸe gesamt", "evidence_status": "verified", "limitation": f.get("battery_limitation")},
            "warranty": {"vehicle_years": f["warranty_vehicle_years"], "vehicle_km": f["warranty_vehicle_km"], "battery_years": f["warranty_battery_years"], "battery_km": f["warranty_battery_km"], "battery_soh_threshold_pct": f["warranty_battery_soh"], "source": f["warranty_source"], "evidence_status": "verified", "limitation": "battery warranty only where vehicle terms undocumented"},
        },
        "open_items": [
            "KDV 1967 Par. 1k Eigengewicht equivalence (own_weight approximate)",
            "AT pack VERIFIED gate (G-01..G-25; #280 unmerged) and DATA-RIGHTS clearance remain publication blockers",
        ],
    }
    ev_path.parent.mkdir(parents=True, exist_ok=True)
    ev_path.write_text(json.dumps(ev, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def evidence_rel(v: dict) -> str:
    return f"data/research/roadworthy/{v['variant_id']}_evidence_20261206.json"


def mode_compose(params: dict) -> int:
    ok = 0
    from tco_adapter import adapt_record  # noqa: E402
    for v in params["vehicles"]:
        ev_rel = evidence_rel(v)
        ev_abs = ROOT / ev_rel
        write_evidence(v, ev_abs)
        cap = v["adac"]["capture"]
        cap_abs = ROOT / cap
        if not cap_abs.exists():
            tmp_txt = Path("/tmp") / f"adac_{v['txt_key']}.txt"
            if tmp_txt.exists():
                cap_abs.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(tmp_txt, cap_abs)
        ident = v["identity"]
        rec_path = ROOT / "catalog" / "variants" / f"{v['variant_id']}.json"
        cmd = [
            sys.executable, str(ROOT / "scripts" / "roadworthy_compose_record.py"),
            "--evidence", str(ev_abs),
            "--variant-id", v["variant_id"],
            "--make", ident["make"], "--make-slug", ident["make_slug"],
            "--model", ident["model"], "--model-slug", ident["model_slug"],
            "--generation", ident["generation"], "--generation-slug", ident["generation_slug"],
            "--variant-name", ident["variant_name"], "--variant-slug", ident["variant_slug"],
            "--trim", ident["trim"], "--model-year-from", str(ident["model_year_from"]),
            "--body-style", ident.get("body_style", "suv"),
            "--drive", v["fields"]["drive"],
            "--evidence-rel", ev_rel,
            "--atlas-record", f"{v['atlas']['file']}:{v['atlas']['record_id']}",
            "--price-source-url", v["price"]["source_url"],
            "--price-date", v["price"]["date"],
            "--price-license", v["price"]["license"],
            "--measurement-source-url", v["adac"]["pdf_url"],
            "--out", str(rec_path),
        ]
        subprocess.run(cmd, check=True, cwd=ROOT)
        rec = json.loads(rec_path.read_text(encoding="utf-8"))
        r = adapt_record(rec)
        print(v["variant_id"], "accepted=", r["accepted"], "missing=", r["missing_mandatory_inputs"],
              "approx=", r["approximate_fields"], "valfail=", r["validation_failures"])
        ok += 1 if r["accepted"] else 0
    print(f"COMPOSED {ok}/{len(params['vehicles'])}")
    return 0 if ok == len(params["vehicles"]) else 1


def mode_specs(params: dict, shas: dict) -> int:
    for v in params["vehicles"]:
        spec = {
            "schema_version": 1,
            "trial_id": "ROADWORTHY_" + v["variant_id"].replace(".", "_").replace("-", "_").upper() + "_20261206",
            "trial_date": "2026-12-06",
            "labels": ["TRIAL", "RESEARCH_UNVERIFIED", "NOT_FOR_PUBLICATION"],
            "operation": "OPERATION ROADWORTHY III batch vehicle " + v["variant_id"],
            "scenario": {
                "first_registration_date": "2026-12-06",
                "first_registration_date_status": "SCENARIO",
                "market": "AT", "audience": "personal", "acquisition": "cash",
                "years": 5, "annual_km": 15000,
                "note": "Mission scenario equals engine defaults (country-packs/AT/defaults.yaml).",
            },
            "sources": {
                "atlas": {"file": v["atlas"]["file"], "blob_sha256": shas[v["atlas"]["file"]]},
                "rw_evidence": {"file": evidence_rel(v), "blob_sha256": shas[evidence_rel(v)]},
            },
            "cars": [{
                "car_id": v["variant_id"].replace(".", "-"),
                "display_name": v["identity"]["variant_name"] + " (" + v["identity"]["make"] + " " + v["identity"]["model"] + ")",
                "make": v["identity"]["make"], "model": v["identity"]["model"],
                "trim": v["identity"]["trim"] + " (catalogue record " + v["variant_id"] + ")",
                "powertrain_family": "bev",
                "trim_rationale": v["adac"]["title"] + " provides exact/near-exact configuration data; AT price documented via " + v["atlas"]["record_id"] + "; price tier per evidence artifact.",
                "missing_inputs_and_closing_ruling": {},
                "inputs": {
                    "identity.powertrain": {"status": "RESEARCH_UNVERIFIED", "source": "rw_evidence", "json_path": "fields.identity.powertrain.value", "source_value": "bev", "excerpt": "BEV; enum resolved in the evidence artifact"},
                    "identity.vehicle_class": {"status": "RESEARCH_UNVERIFIED", "source": "rw_evidence", "json_path": "fields.identity.vehicle_class.value", "source_value": "M1", "excerpt": "KFG M1; convention per pilot_set_v2 and eea-2887803"},
                    "registration.first_registration_date": {"status": "SCENARIO", "value": "2026-12-06"},
                    "dimensions.max_permissible_mass_kg": {"status": "RESEARCH_UNVERIFIED", "source": "rw_evidence", "json_path": "fields.dimensions.max_permissible_mass_kg.value", "source_value": v["fields"]["max_permissible_mass_kg"], "caveat": v["fields"]["max_mass_limitation"]},
                    "dimensions.own_weight_kg": {"status": "RESEARCH_UNVERIFIED", "source": "rw_evidence", "json_path": "fields.dimensions.own_weight_kg.value", "source_value": v["fields"]["own_weight_kg"], "caveat": "ADAC Leergewicht for the tested configuration; KDV 1967 Par. 1k equivalence open (foreign-MRO guard); analytical candidate, CONDITIONAL only. Motor-tax note: statutory formula, approximate input â€” amounts are scenario values.", "owner_ruling": "OPERATION ROADWORTHY owner directive: manufacturer/club evidence closes gaps for conditional scenarios; VERIFIED claims remain blocked"},
                    "performance.electric_motor_continuous_power_w": {"status": "RESEARCH_UNVERIFIED", "source": "rw_evidence", "json_path": "fields.performance.electric_motor_continuous_power_w.value", "source_value": v["fields"]["continuous_w"], "excerpt": v["fields"]["continuous_note"]},
                    "energy.consumption_wh_km.wltp_combined": {"status": "RESEARCH_UNVERIFIED", "source": "rw_evidence", "json_path": "fields.energy.consumption_wh_km.wltp_combined.value", "source_value": v["fields"]["wltp_wh_km"], "excerpt": v["fields"]["wltp_source"]},
                    "energy.consumption_wh_km.real_world": {"status": "RESEARCH_UNVERIFIED", "source": "rw_evidence", "json_path": "fields.energy.consumption_wh_km.real_world.value", "source_value": v["fields"]["real_world_wh_km"], "caveat": v["fields"]["real_world_source"] + "; single test vehicle"},
                    "offer.purchase_price_excl_vat_eur": {"status": "RESEARCH_UNVERIFIED", "source": "rw_evidence", "json_path": "fields.purchase_price_excl_vat_eur.value", "source_value": v["price"]["excl_vat"], "caveat": "AT price via " + v["atlas"]["record_id"] + "; " + v["price"]["vat_basis"]},
                    "emissions.co2_wltp_gpkm": {"status": "RESEARCH_UNVERIFIED", "source": "rw_evidence", "json_path": "fields.emissions.co2_wltp_gpkm.value", "source_value": 0, "excerpt": "BEV tailpipe CO2 = 0 g/km; convention per eea-2887803"},
                },
            }],
        }
        out = ROOT / "data" / "trials" / (spec["trial_id"].lower() + ".json")
        out.write_text(json.dumps(spec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("wrote", out)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("mode", choices=["compose", "specs"])
    ap.add_argument("--params", required=True, type=Path)
    ap.add_argument("--shas", type=Path, default=None)
    args = ap.parse_args()
    params = json.loads(args.params.read_text(encoding="utf-8"))
    if args.mode == "compose":
        return mode_compose(params)
    shas = json.loads(args.shas.read_text(encoding="utf-8")) if args.shas else {}
    return mode_specs(params, shas)


if __name__ == "__main__":
    raise SystemExit(main())

