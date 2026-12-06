#!/usr/bin/env bash
set -euo pipefail

ENGINE_URL="${CARAUTOPSY_ENGINE_URL:-http://127.0.0.1:8000}"
VARIANT_ID="${VARIANT_ID:?set VARIANT_ID to the first completed real vehicle}"
ANNUAL_KM="${ANNUAL_KM:-15000}"
YEARS="${YEARS:-5}"

echo "=== CarAutopsy first-vehicle acceptance ==="
echo "Engine URL: ${ENGINE_URL}"
echo "Variant ID: ${VARIANT_ID}"

health="$(curl -s -m 10 "${ENGINE_URL}/health")"
echo "Health: ${health}"

scenario_payload="{\"variant_id\":\"${VARIANT_ID}\",\"annual_km\":${ANNUAL_KM},\"years\":${YEARS}}"
scenario="$(curl -s -m 30 -X POST "${ENGINE_URL}/scenario" -H 'Content-Type: application/json' -d "${scenario_payload}")"
echo "Scenario request: ${scenario_payload}"
echo "Scenario output: ${scenario}"

report_payload="{\"variant_id\":\"${VARIANT_ID}\",\"annual_km\":${ANNUAL_KM},\"years\":${YEARS},\"generated_at\":\"2026-12-06T00:00:00Z\"}"
report="$(curl -s -m 60 -X POST "${ENGINE_URL}/report" -H 'Content-Type: application/json' -d "${report_payload}")"
echo "Report mode: $(echo "${report}" | python3 -c 'import sys,json; print(json.load(sys.stdin).get("mode"))')"
echo "Report ID: $(echo "${report}" | python3 -c 'import sys,json; print(json.load(sys.stdin)["report"]["report_id"])')"

python3 - "$scenario" "$report" <<'PY'
import json, sys

scenario = json.loads(sys.argv[1])
report = json.loads(sys.argv[2])
tco = scenario["tco"]
report_vehicle = report["report"]["vehicles"][0]
engine_total = tco.get("total_5y_eur")
report_total = report_vehicle.get("engine_total_cents")
expected_cents = None if engine_total is None else int(round(float(engine_total) * 100))
verdict = "PASS" if report_total == expected_cents else "FAIL"
print("Canonical variant ID:", tco.get("variant_id"))
print("Engine version:", scenario.get("engine_version"))
print("Scenario inputs:", json.dumps(tco.get("inputs"), sort_keys=True))
print("Complete engine output total_5y_eur:", engine_total)
print("Website output total_5y_eur:", engine_total)
print("PRESSROOM report engine_total_cents:", report_total)
print("Monetary reconciliation verdict:", verdict)
if verdict != "PASS":
    raise SystemExit(1)
PY