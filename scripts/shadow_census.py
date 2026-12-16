#!/usr/bin/env python3
"""Machine-readable data-readiness repair queue for every research configuration in the shadow pack.

Reads the pack's sidecar (inventory observations) and the selector projection. It records NAMES of what is missing,
present-but-unaccepted, conflicting or unreconciled. It never invents a value, never promotes an operator assumption and
never marks anything verified.
"""
import argparse, json, sqlite3, sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]
import shadow_pack  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
PRIORITY = {"tesla": 1, "xpeng": 2, "byd": 3, "omoda": 4, "jaecoo": 5,
            "renault": 6, "skoda": 7, "volkswagen": 8, "bmw": 9, "mercedes-benz": 10,
            # R-INT-028: top-200 research batches 1-5 added these makes to the shadow workspace
            "audi": 11, "citroen": 12, "cupra": 13, "dacia": 14, "fiat": 15, "ford": 16,
            "hyundai": 17, "jeep": 18, "kia": 19, "mazda": 20, "mini": 21, "mitsubishi": 22,
            "mg": 23, "nissan": 24, "opel": 25, "peugeot": 26, "porsche": 27, "seat": 28,
            "suzuki": 29, "toyota": 30, "volvo": 31,
            # R-INT-029: top-200 research batches 6-7 added these makes to the shadow workspace
            "land rover": 32, "polestar": 33}
GROSS = shadow_pack.GROSS_LIST
STRICT_FIELDS = ["own weight (statutory Eigengewicht)", "maximum permissible mass", "continuous power (30-minute rating)",
                 "real-world (measured) consumption", "CO2 (WLTP)"]
COUNTRY = {
    "AT": ["own weight: statutory Eigengewicht from the Austrian registration basis (type approval / Typenschein / official database), not curb weight minus a driver allowance",
           "maximum permissible mass from the same registration basis",
           "continuous power: homologated 30-minute rating, not peak or brochure rated power",
           "CO2 (WLTP) for the NoVA/motor-tax basis", "gross list price with a stated date and basis, with its source rights cleared",
           "the AT country pack is still draft in the pinned engine"],
    "DE": ["the pinned CHRONOS field-provenance basis table is AT-labelled only, so a verified German own weight is unreachable until a DE country-profile is designed (out of scope here)",
           "German registration data (HSN/TSN, Fahrzeugschein/COC) for mass and continuous power: retained DE observations are not statutory evidence",
           "gross list price with a stated date and basis, with its source rights cleared",
           "CO2 (WLTP) and the DE tax basis"],
}


def build(work: Path, inventory: Path | None = None) -> dict:
    side = json.loads((work / "sidecar.json").read_text())
    sel = sqlite3.connect(f"file:{(work / 'selector.sqlite3').resolve().as_posix()}?mode=ro", uri=True); sel.row_factory = sqlite3.Row
    rows = {}
    for r in sel.execute("SELECT * FROM selector"):
        rows.setdefault(r["ca_id"], {})[r["market"]] = dict(r)
    sel.close()
    configs = list(side["configs"].values()) + list(side["omitted_no_drivetrain"])
    queue = []
    for s in configs:
        make = s["make"].lower()
        in_master = s["ca_id"] is not None
        markets = {}
        for m in ("AT", "DE"):
            obs = [o for o in s["observations"] if o["market"] == m and o["currency"] == "EUR"]
            gross = sorted({o["price_value"] for o in obs if o["price_basis"] in GROSS})
            price_state = ("ambiguous: competing gross list values" if len(gross) > 1 else "present (unaccepted observation)" if gross
                           else "absent" if not obs else "observations exist but none has a recognised gross list basis")
            r = rows.get(s["ca_id"], {}).get(m)
            markets[m] = {"missing_mandatory_engine_inputs": s["absent"] + ([] if len(gross) == 1 else ["gross price (" + price_state + ")"]),
                          "price_state": price_state, "competing_gross_prices": gross if len(gross) > 1 else [],
                          "selector": {k: r[k] for k in ("discovered", "inventory_mapped", "exact_identity", "commercial", "statutory_complete",
                                                         "assumption_calculable", "verified_eligible")} if r else None,
                          "country_statutory_requirements": f"see country_statutory_requirements.{m}"}
        identity = ["no accepted vehicle identifier (AT type code or DE HSN/TSN) with an edition and no competing claim; every identifier table in the inventory snapshot is empty",
                    "snapshot mapping is unresolved: a reviewer must accept the inventory-to-MASTER mapping for this configuration"]
        if not in_master:
            identity.insert(0, "inventory states no drivetrain, so it is not in the MASTER; the drivetrain must be established from primary evidence")
        for m in ("AT", "DE"):
            if len(markets[m]["competing_gross_prices"]) > 1:
                identity.append(f"{m}: competing list prices indicate more than one trim or edition under one record; split or choose with evidence")
        conflicts = ([f"inventory conflict row: {c.get('field_name') or c.get('field') or 'unnamed field'}" for c in s["conflicts"]]
                     + [f"{m}: competing gross list prices {markets[m]['competing_gross_prices']}" for m in ("AT", "DE") if markets[m]["competing_gross_prices"]])
        if s["conflict_count"] and not s["conflicts"]:
            conflicts.append(f"{s['conflict_count']} open inventory conflict(s) (rows not itemised in the snapshot)")
        queue.append({
            "priority": PRIORITY.get(make, 9), "make": s["make"], "inventory_config_id": s["inventory_config_id"], "ca_id": s["ca_id"],
            "in_master": in_master, "markets": markets,
            "present_but_unaccepted_inputs": s["unaccepted_present"],
            "needed_for_strict_verification": "see common.needed_for_strict_verification",
            "absent_in_inventory": s["absent"] + s["strict_absent"],
            "conflicting_observations": conflicts, "quarantine_notices": s["quarantine_count"],
            "missing_primary_evidence": [f"{f}: no registered artifact, no accepted receipt" for f in STRICT_FIELDS],
            "identity_reconciliation_required": identity,
            "verified_eligible": 0,
        })
    queue.sort(key=lambda q: (q["priority"], q["inventory_config_id"]))
    for n, q in enumerate(queue, 1):
        q["rank"] = n
    return {"schema": "carautopsy.first-drive.repair-queue/1", "inventory_sha256": side["inventory_sha256"], "count": len(queue),
            "note": "Names only. No value was invented, no operator assumption promoted, nothing verified.",
            "common": {"needed_for_strict_verification": STRICT_FIELDS,
                       "registry_state": "evidence artifact registry empty; the pinned register accepts 0 fields; every identifier table in the inventory snapshot is empty"},
            "country_statutory_requirements": COUNTRY,
            "priority_order": ["Tesla", "XPeng", "BYD", "OMODA", "JAECOO", "Renault", "Skoda", "Volkswagen", "BMW", "Mercedes-Benz",
                               "Audi", "Citroen", "Cupra", "Dacia", "Fiat", "Ford", "Hyundai", "Jeep", "Kia", "Mazda", "MINI",
                               "Mitsubishi", "MG", "Nissan", "Opel", "Peugeot", "Porsche", "SEAT", "Suzuki", "Toyota", "Volvo",
                               "Land Rover", "Polestar"],
            "queue": queue}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("workspace", type=Path); ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    q = build(a.workspace)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(q, indent=1, sort_keys=True) + "\n")
    print(f"{q['count']} configurations -> {a.out}")


if __name__ == "__main__":
    main()
