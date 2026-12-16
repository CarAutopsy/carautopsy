#!/usr/bin/env python3
"""R-INT-005 normalization adapter for ROSETTA R-OC observations.

Reads the frozen R-OC observation shards and emits a normalized JSON in the
consolidated-vehicle-inventory input shape. Does NOT create vehicle
configurations from bare HSN/TSN code pairs; observations remain UNMATCHED.

Usage:
  python normalize_to_inventory.py --lane <lane_dir> --out <normalized.json>
"""
import argparse
import glob
import json
import os


def load_rows(lane):
    rows = []
    obs_dir = os.path.join(lane, "observations")
    for p in sorted(glob.glob(os.path.join(obs_dir, "*.jsonl"))):
        with open(p, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
    return rows


def normalize(obs):
    return {
        "obs_id": obs["observation_id"],
        "source": "rosetta-r-oc",
        "source_issue": None,
        "source_url": obs["source_ref"]["url"],
        "make": obs["identity"].get("make"),
        "model": None,
        "generation": None,
        "variant": None,
        "trim": None,
        "model_year": None,
        "powertrain": None,
        "drivetrain": None,
        "code_components": obs["code_components"],
        "identity_match_status": "UNMATCHED",
        "specs": None,
        "market_observation": None,
        "limitations": obs["limitations"],
        "source_scope": obs["source_scope"],
        "rights_status": obs["rights_status"],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lane", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    rows = load_rows(args.lane)
    out = {
        "schema_version": 1,
        "integration_spec": "R-INT-005",
        "scope": "PUBLIC_ONLY",
        "source_lane": "R-OC",
        "creates_vehicle_configurations": False,
        "count": len(rows),
        "observations": [normalize(o) for o in rows],
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("normalized observations:", len(rows))


if __name__ == "__main__":
    main()
