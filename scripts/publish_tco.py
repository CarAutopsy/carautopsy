import os
import json, math, subprocess, sys, re
from pathlib import Path
from datetime import datetime, timezone
import yaml

ROOT = Path.cwd()

# THE NUCLEAR OPTION: Destroys all invisible characters in keys
def clean(o):
    if isinstance(o, dict):
        return {re.sub(r'[^a-zA-Z0-9_]', '', str(k)): clean(v) for k, v in o.items()}
    if isinstance(o, list): return [clean(i) for i in o]
    if isinstance(o, str): return o.strip()
    return o

def load(p):
    with open(p, encoding="utf-8") as f:
        return clean(json.load(f) if p.suffix == ".json" else yaml.safe_load(f))

from tco_engine import assert_tax_pack_publishable, calculate_tco, load_country_config, publication_artifact_is_current, publication_metadata
from validate_tco_readiness import validate_catalog_readiness

taxes, defaults, inspections = load_country_config(ROOT)
# Run-level guard: do not scan vehicles or touch the output artifact on draft packs.
assert_tax_pack_publishable(taxes)
readiness_findings = validate_catalog_readiness(ROOT / "catalog" / "variants", taxes, require_verified_fields=True)
if readiness_findings:
    details = "; ".join(
        str(item["variant_id"]) + ": " + ", ".join(item["issues"])
        for item in readiness_findings
    )
    raise SystemExit("TCO publication blocked: catalog records are not calculation-ready: " + details)
tco = lambda vehicle: calculate_tco(vehicle, taxes, defaults, inspections, require_verified_fields=True,
    scenario_registration_date=os.environ.get("SCENARIO_REGISTRATION_DATE"))

results = []
for p in sorted((ROOT / "catalog" / "variants").glob("*.json")):
    # Readiness is checked for the entire catalog before calculation. Any
    # unexpected calculation error aborts before the output artifact is touched.
    r = tco(load(p))
    if r:
        results.append(r)

bevs = [r for r in results if r["powertrain"] == "bev"]
others = [r for r in results if r["powertrain"] != "bev"]
summary = {
    "variants": len(results),
    "bev_avg_monthly_eur": round(sum(r["monthly_eur"] for r in bevs) / len(bevs), 2) if bevs else None,
    "ice_avg_monthly_eur": round(sum(r["monthly_eur"] for r in others) / len(others), 2) if others else None,
}

payload = {
    "results": results,
    "summary": summary,
    "envelope": {
        **publication_metadata(taxes),
        "assumptions_version": "AT-defaults@1.0.0",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "currency": "EUR",
        "horizon_years": defaults.get("horizon_years_default", 5),
        "annual_km": defaults.get("annual_km_default", 15000),
        "sources": ["AT-BMF-tax-2025-2029", "AT-defaults-assumptions-1.0.0"],
        "note": "Operating + statutory costs only; excludes depreciation and financing.",
        # #209: per-result `cost_provenance` carries one of these classes per cost line.
        # No total is verified while any line is not STATUTORY on a verified pack.
        "labels": {
            "provenance_classes": ["STATUTORY", "MARKET_ESTIMATE", "UNSOURCED_DEFAULT", "USER_ASSUMPTION"],
            "results_contain_unsourced": any(r.get("contains_unsourced") for r in results),
            "inspection_semantics": (
                "Modelled KFG § 57a due dates in the half-open period [start, start + horizon); "
                "a modelling convention, not a statement of legal obligation or actual inspection timing."
            ),
        },
    },
}

out = ROOT / "apps" / "web" / "public" / "data" / "autopsies.json"
if out.exists():
    try:
        old = json.loads(out.read_text(encoding="utf-8"))
        if publication_artifact_is_current(old, payload):
            print("Results, publication metadata, and freshness unchanged - no PR needed.")
            sys.exit(0)
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        # A malformed or stale artifact is replaced after successful recomputation.
        pass

out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(f"Wrote {len(results)} autopsies to {out}")

def run(cmd):
    print("$ " + " ".join(cmd)); subprocess.run(cmd, check=True)

run(["git", "config", "user.name", "hive-bot"])
run(["git", "config", "user.email", "hive-bot@users.noreply.github.com"])
run(["git", "checkout", "-B", "tco/refresh"])
run(["git", "add", "apps/web/public/data/autopsies.json"])
run(["git", "commit", "-m", "chore(data): refresh TCO autopsy results"])
run(["git", "push", "-u", "origin", "tco/refresh", "--force"])
r = subprocess.run(["gh", "pr", "create", "--title", "Refresh TCO autopsy results",
                    "--body", f"Variants: {len(results)} | BEV avg/mo: {summary['bev_avg_monthly_eur']} | non-BEV avg/mo: {summary['ice_avg_monthly_eur']}",
                    "--base", "main", "--head", "tco/refresh"])
if r.returncode != 0:
    print("PR already open - branch updated instead.")
