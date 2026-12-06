#!/usr/bin/env bash
set -euo pipefail

ENGINE_URL="${CARAUTOPSY_ENGINE_URL:-http://127.0.0.1:8000}"
WEB_URL="${CARAUTOPSY_WEB_URL:-http://127.0.0.1:3000}"
VARIANT_ID="${VARIANT_ID:?set VARIANT_ID to the first completed real vehicle}"
ANNUAL_KM="${ANNUAL_KM:-15000}"
YEARS="${YEARS:-5}"
EXPECTED_COMMIT="${EXPECTED_ENGINE_COMMIT:-$(git rev-parse HEAD)}"

echo "=== CarAutopsy first-vehicle acceptance ==="
echo "Engine URL: ${ENGINE_URL}"
echo "Web URL: ${WEB_URL}"
echo "Variant ID: ${VARIANT_ID}"
echo "Expected engine commit: ${EXPECTED_COMMIT}"

health="$(curl -s -m 10 "${ENGINE_URL}/health")"
web_health="$(curl -s -m 10 "${WEB_URL}/api/health")"
echo "Engine health: ${health}"
echo "Web health: ${web_health}"

running_commit="$(echo "${health}" | python3 -c 'import sys,json; print(json.load(sys.stdin).get("engine_commit"))')"
if [[ "${running_commit}" != "${EXPECTED_COMMIT}" ]]; then
  echo "STALE ENGINE PROCESS: ${running_commit} != ${EXPECTED_COMMIT}" >&2
  exit 1
fi

scenario_payload="{\"variant_id\":\"${VARIANT_ID}\",\"annual_km\":${ANNUAL_KM},\"years\":${YEARS}}"
engine_scenario="$(curl -s -m 30 -X POST "${ENGINE_URL}/scenario" -H 'Content-Type: application/json' -d "${scenario_payload}")"
web_scenario="$(curl -s -m 30 -X POST "${WEB_URL}/api/scenario" -H 'Content-Type: application/json' -d "${scenario_payload}")"
echo "Engine scenario: ${engine_scenario}"
echo "Web scenario: ${web_scenario}"

# No hardcoded report timestamp; the engine records its own generation time.
report_payload="{\"variant_id\":\"${VARIANT_ID}\",\"annual_km\":${ANNUAL_KM},\"years\":${YEARS}}"
engine_report="$(curl -s -m 60 -X POST "${ENGINE_URL}/report" -H 'Content-Type: application/json' -d "${report_payload}")"
web_report="$(curl -s -m 60 -X POST "${WEB_URL}/api/report" -H 'Content-Type: application/json' -d "${report_payload}")"
echo "Engine report mode: $(echo "${engine_report}" | python3 -c 'import sys,json; print(json.load(sys.stdin).get("mode"))')"
echo "Web report mode: $(echo "${web_report}" | python3 -c 'import sys,json; print(json.load(sys.stdin).get("mode"))')"

python3 - "$engine_scenario" "$web_scenario" "$engine_report" "$web_report" "$VARIANT_ID" <<'PY'
import json, sys

engine_scenario = json.loads(sys.argv[1])
web_scenario = json.loads(sys.argv[2])
engine_report = json.loads(sys.argv[3])
web_report = json.loads(sys.argv[4])
variant_id = sys.argv[5]

engine_tco = engine_scenario["tco"]
web_tco = web_scenario["tco"]
engine_total = engine_tco.get("total_5y_eur")
web_total = web_tco.get("total_5y_eur")
engine_report_vehicle = engine_report["report"]["vehicles"][0]
web_report_vehicle = web_report["report"]["vehicles"][0]
engine_report_total = engine_report_vehicle.get("engine_total_cents")
web_report_total = web_report_vehicle.get("engine_total_cents")

if engine_total is None or web_total is None or engine_report_total is None or web_report_total is None:
    print("MISSING FINANCIAL TOTAL")
    raise SystemExit(1)
if engine_report.get("mode") == "BLOCKED" or web_report.get("mode") == "BLOCKED":
    print("BLOCKED REPORT")
    raise SystemExit(1)

engine_cents = int(round(float(engine_total) * 100))
web_cents = int(round(float(web_total) * 100))
if not (engine_cents == web_cents == engine_report_total == web_report_total):
    print("MONETARY RECONCILIATION FAIL")
    print("engine", engine_cents, "web", web_cents, "engine_report", engine_report_total, "web_report", web_report_total)
    raise SystemExit(1)

print("Canonical variant ID:", engine_tco.get("variant_id"))
print("Engine version:", engine_scenario.get("engine_version"))
print("Scenario inputs:", json.dumps(engine_tco.get("inputs"), sort_keys=True))
print("Complete engine output total_5y_eur:", engine_total)
print("Website output total_5y_eur:", web_total)
print("PRESSROOM report output engine_total_cents:", engine_report_total)
print("Website PRESSROOM report output engine_total_cents:", web_report_total)
print("Monetary reconciliation verdict: PASS")
PY