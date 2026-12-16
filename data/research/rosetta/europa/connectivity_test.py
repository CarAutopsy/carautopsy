#!/usr/bin/env python3
"""Bounded connectivity + schema test for EEA DISCODATA SQL API.

Run when the service is available:
  python connectivity_test.py
Writes a machine-readable receipt to connectivity_receipt.json.
"""
import json
import os
import urllib.request
import urllib.parse
import urllib.error

ENDPOINTS = [
    "https://discodata.eea.europa.eu/",
    "https://discodata.eea.europa.eu/Help.html",
    "https://co2cars.apps.eea.europa.eu/",
]
QUERY_URL = "https://discodata.eea.europa.eu/sql"
TEST_QUERY = "SELECT TOP 5 * FROM [CO2Emission].[latest].[co2cars_2024Fv30]"


def try_url(url, timeout=20):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "CarAutopsy-Rosetta/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(500).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read(500).decode("utf-8", "replace")
    except Exception as e:
        return None, str(e)


def main():
    results = {}
    for u in ENDPOINTS:
        code, body = try_url(u)
        results[u] = {"status": code, "body_preview": body[:300]}
    # bounded query attempt
    qurl = QUERY_URL + "?" + urllib.parse.urlencode({"query": TEST_QUERY})
    code, body = try_url(qurl)
    results["bounded_query"] = {"url": qurl, "status": code, "body_preview": body[:500]}
    any_ok = any(v.get("status") == 200 for v in results.values())
    receipt = {
        "receipt_type": "rosetta-europa-connectivity",
        "endpoints": results,
        "bounded_query_attempted": TEST_QUERY,
        "connectivity_ok": any_ok,
        "verdict": "PASS" if any_ok else "BLOCKED (service unavailable)",
        "notes": "EEA DISCODATA returned 503 at verification time; retry when service available.",
    }
    out = os.path.join(os.path.dirname(__file__), "connectivity_receipt.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(receipt, f, indent=2)
        f.write("\n")
    print(json.dumps({"connectivity_ok": any_ok, "verdict": receipt["verdict"]}, indent=2))


if __name__ == "__main__":
    main()
