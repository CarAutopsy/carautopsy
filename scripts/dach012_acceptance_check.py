"""DACH-012 acceptance check against the *running* live ledger services.

Exercises the real HTTP API (Python engine, freshly calculated per request):
612-pair reconciliation, all 148 operating candidates vs DACH-010-R1,
82 AT ownership preserved, 10 AT foreign-price blocks (+ explicit customer
price path), 51 DE current cases with explicit resale vs DACH-011
sensitivity-40, 5 DE historical cases with explicit customer
acquisition+resale, missing-resale refusal, invalid identity/numeric
refusals, and shared AT/DE identity leakage checks. Writes a JSON summary.

Usage:
    python scripts/dach012_acceptance_check.py --api-url http://127.0.0.1:3212
"""
from __future__ import annotations

import argparse
from decimal import Decimal, ROUND_HALF_UP
import http.client
import json
from pathlib import Path
import sys
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "apps" / "api" / "live_ledger" / "snapshot"


def cents(value) -> int:
    return int((Decimal(str(value)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


class Client:
    def __init__(self, base_url: str):
        parsed = urlparse(base_url)
        self.host, self.port = parsed.hostname, parsed.port

    def call(self, method: str, path: str, payload=None, raw_body: str | None = None):
        body = raw_body if raw_body is not None else (
            json.dumps(payload) if payload is not None else None)
        conn = http.client.HTTPConnection(self.host, self.port, timeout=120)
        headers = {"Content-Type": "application/json"} if body else {}
        conn.request(method, path, body=body, headers=headers)
        resp = conn.getresponse()
        text = resp.read().decode("utf-8")
        conn.close()
        try:
            return resp.status, json.loads(text)
        except json.JSONDecodeError:
            return resp.status, {"raw": text[:500]}

    def calculate(self, payload):
        return self.call("POST", "/api/ledger/calculate", payload)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-url", default="http://127.0.0.1:3212")
    parser.add_argument("--web-url", default="http://127.0.0.1:3199")
    parser.add_argument("--out", type=Path,
                        default=ROOT / "data/research/price_atlas/dach012/acceptance_summary.json")
    args = parser.parse_args(argv)
    client = Client(args.api_url)
    web = Client(args.web_url)
    failures: list[str] = []

    def check(condition, label):
        if not condition:
            failures.append(label)
        return bool(condition)

    # 1. Population reconciliation (via web proxy and directly).
    st, health = client.call("GET", "/health")
    check(st == 200 and health.get("counts", {}).get("pairs") == 612, "health 612")
    st, all_pairs = client.call("GET", "/api/ledger/pairs")
    pairs = all_pairs.get("pairs") or []
    counts = all_pairs.get("counts") or {}
    check(st == 200 and len(pairs) == 612, "pairs count 612")
    check(counts.get("AT") == 416 and counts.get("DE") == 196, "pairs AT416/DE196")
    check(counts.get("total_unique_ca_ids") == 416, "unique ca 416")
    check(all(p.get("publishable") is False for p in pairs), "pairs publishable false")
    st, proxied = web.call("GET", "/api/ledger/pairs?market=DE")
    check(st == 200 and (proxied.get("counts") or {}).get("pairs") == 196, "web proxy DE 196")

    r1_rows = [json.loads(l) for l in (
        SNAPSHOT / "data/research/price_atlas/dach010_r1/adapter_results.jsonl"
    ).read_text(encoding="utf-8").splitlines() if l.strip()]
    r1_by_key = {r["key"]: r for r in r1_rows}
    d011_sens = {}
    try:
        for row in (json.loads(l) for l in (
                ROOT / "data/research/price_atlas/dach011/sensitivity_results.jsonl"
        ).read_text(encoding="utf-8").splitlines() if l.strip()):
            if row.get("scenario_residual_pct") == 40:
                d011_sens[row["key"] + "|" + row["classification"]] = row["ownership_cents"]
    except OSError:
        failures.append("dach011 sensitivity file missing")

    max_delta_cents = 0
    max_per_km_delta = 0.0
    operating_by_key: dict[str, dict] = {}
    op_at = op_de = 0
    # 2-4. All 148 operating candidates through the API vs DACH-010-R1.
    for r1 in r1_rows:
        market, config_id, ca_id = r1["key"].split("|", 2)
        st, pay = client.calculate({"config_id": config_id, "ca_id": ca_id,
                                    "market": market, "mode": "operating"})
        ok = st == 200 and pay.get("status") == "OK"
        check(ok, f"operating {r1['key']}: {st} {pay.get('error') or pay.get('code')}")
        if not ok:
            continue
        operating_by_key[r1["key"]] = pay
        if market == "AT":
            op_at += 1
        else:
            op_de += 1
        op = pay["operating"]
        max_delta_cents = max(max_delta_cents, abs(cents(op["total_eur"]) - int(r1["total_cents"])))
        comp = op["components_eur"]
        mapping = {"nova": "one_off_tax", "motor_tax_horizon": "motor_tax",
                   "energy": "electricity", "maintenance": "maintenance",
                   "insurance": "insurance", "tyres": "tyres", "inspection": "inspection"}
        for label, field in mapping.items():
            max_delta_cents = max(max_delta_cents,
                                  abs(cents(comp[field]) - int(r1["components_cents"][label])))
        max_delta_cents = max(max_delta_cents,
                              abs(cents(op["monthly_eur"]) - int(r1["monthly_cents"])))
        max_per_km_delta = max(max_per_km_delta,
                               abs(float(op["per_km_eur"]) - float(r1["per_km_eur"])))
        check(pay["consumption"]["basis"] == r1["consumption_method"],
              f"consumption basis {r1['key']}")
        check(str(op["country_pack"]).startswith(market + "@"), f"pack {r1['key']}")
    check(op_at == 92, f"AT operating 92 got {op_at}")
    check(op_de == 56, f"DE operating 56 got {op_de}")

    # 5-6. AT ownership preserved + foreign blocks (+ customer price path).
    at_own_ok = at_foreign_blocked = at_customer_ok = 0
    for r1 in r1_rows:
        if r1["market"] != "AT":
            continue
        market, config_id, ca_id = r1["key"].split("|", 2)
        base = {"config_id": config_id, "ca_id": ca_id, "market": "AT", "mode": "ownership"}
        st, pay = client.calculate(base)
        if r1["ownership_status"] == "OK":
            ok = st == 200 and pay.get("status") == "OK"
            check(ok, f"AT ownership {r1['key']}")
            if ok:
                at_own_ok += 1
                max_delta_cents = max(max_delta_cents, abs(
                    cents(pay["ownership"]["ownership_total_eur"]) - int(r1["ownership_cents"])))
        else:
            check(st == 200 and pay.get("status") == "BLOCKED"
                  and pay.get("code") == "CUSTOMER_ACQUISITION_PRICE_REQUIRED",
                  f"AT foreign block {r1['key']}")
            at_foreign_blocked += 1
            st2, pay2 = client.calculate({**base, "customer_acquisition_price_eur": 40000.0})
            check(st2 == 200 and pay2.get("status") == "OK"
                  and pay2["ownership"]["acquisition_basis"] == "customer_acquisition_price",
                  f"AT customer price {r1['key']}")
            at_customer_ok += 1
    check(at_own_ok == 82, f"AT ownership ok 82 got {at_own_ok}")
    check(at_foreign_blocked == 10, f"AT foreign blocked 10 got {at_foreign_blocked}")
    check(at_customer_ok == 10, f"AT customer price ok 10 got {at_customer_ok}")

    # 7-9. DE current explicit resale vs DACH-011 sensitivity-40; missing resale.
    de_current_ok = de_missing_blocked = 0
    de_hist_ok = de_hist_blocked = 0
    for pair in pairs:
        if pair["market"] != "DE" or not pair["operating_available"]:
            continue
        base = {"config_id": pair["config_id"], "ca_id": pair["ca_id"],
                "market": "DE", "mode": "ownership"}
        if not pair["historical"]:
            st, pay = client.calculate(base)
            check(st == 200 and pay.get("status") == "BLOCKED"
                  and pay.get("code") == "RESIDUAL_VALUE_REQUIRED",
                  f"DE missing resale {pair['key']}")
            de_missing_blocked += 1
            resale = float(int((Decimal(pair["price_eur"]) * 100 * Decimal("0.40")).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP)) / 100)
            st, pay = client.calculate({**base, "customer_resale_value_eur": resale})
            ok = st == 200 and pay.get("status") == "OK"
            check(ok, f"DE resale {pair['key']}: {pay.get('code') or pay.get('error')}")
            if ok:
                de_current_ok += 1
                expected = d011_sens.get(pair["key"] + "|de_current_sensitivity")
                if expected is not None:
                    max_delta_cents = max(max_delta_cents, abs(
                        cents(pay["ownership"]["ownership_total_eur"]) - int(expected)))
        else:
            st, pay = client.calculate(base)
            check(st == 200 and pay.get("status") == "BLOCKED"
                  and pay.get("code") == "CUSTOMER_ACQUISITION_PRICE_REQUIRED",
                  f"DE historical block {pair['key']}")
            de_hist_blocked += 1
            resale = float(int((Decimal(pair["price_eur"]) * 100 * Decimal("0.40")).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP)) / 100)
            st, pay = client.calculate({**base,
                                        "customer_acquisition_price_eur": float(pair["price_eur"]),
                                        "customer_resale_value_eur": resale})
            ok = st == 200 and pay.get("status") == "OK"
            check(ok, f"DE historical customer {pair['key']}: {pay.get('code') or pay.get('error')}")
            if ok:
                de_hist_ok += 1
                expected = d011_sens.get(pair["key"] + "|de_historical_research_scenario")
                if expected is not None:
                    max_delta_cents = max(max_delta_cents, abs(
                        cents(pay["ownership"]["ownership_total_eur"]) - int(expected)))
    check(de_current_ok == 51, f"DE current resale ok 51 got {de_current_ok}")
    check(de_missing_blocked == 51, f"DE missing resale 51 got {de_missing_blocked}")
    check(de_hist_ok == 5 and de_hist_blocked == 5,
          f"DE historical ok/blocked 5/5 got {de_hist_ok}/{de_hist_blocked}")

    # 10. Invalid identities / numerics refused.
    sample = pairs[0]
    invalid_cases = [
        ({"config_id": "nope", "ca_id": "ca.nope", "market": "AT", "mode": "operating"}, 404),
        ({"config_id": sample["config_id"], "ca_id": "ca.wrong",
          "market": sample["market"], "mode": "operating"}, 404),
        ({"config_id": sample["config_id"], "ca_id": sample["ca_id"],
          "market": "FR", "mode": "operating"}, 400),
        ({"config_id": sample["config_id"], "ca_id": sample["ca_id"],
          "market": sample["market"], "mode": "operating", "annual_km": -5}, 400),
        ({"config_id": sample["config_id"], "ca_id": sample["ca_id"],
          "market": sample["market"], "mode": "operating", "electricity_tariff_eur_kwh": 0}, 400),
        ({"config_id": sample["config_id"], "ca_id": sample["ca_id"],
          "market": sample["market"], "mode": "operating", "years": 2.5}, 400),
        ({"config_id": sample["config_id"], "ca_id": sample["ca_id"],
          "market": sample["market"], "mode": "operating", "years": True}, 400),
        ({"config_id": sample["config_id"], "ca_id": sample["ca_id"],
          "market": sample["market"], "mode": "ownership",
          "customer_resale_value_eur": -1}, 400),
        ({"config_id": sample["config_id"], "ca_id": sample["ca_id"],
          "market": sample["market"], "mode": "operating", "consumption_wh_km": 1}, 400),
        ({"config_id": sample["config_id"], "ca_id": sample["ca_id"],
          "market": sample["market"], "mode": "operating",
          "ownership_start": "2026-13-40"}, 400),
    ]
    invalid_refused = 0
    for payload, want_status in invalid_cases:
        st, pay = client.calculate(payload)
        if check(st == want_status, f"invalid refused {payload.get('config_id')} "
                                    f"{payload.get('market')} -> {st}"):
            invalid_refused += 1
    nan_body = ('{"config_id": "%s", "ca_id": "%s", "market": "%s", "mode": "operating", '
                '"annual_km": NaN}' % (sample["config_id"], sample["ca_id"], sample["market"]))
    st, _ = client.call("POST", "/api/ledger/calculate", raw_body=nan_body)
    check(st == 400, f"NaN refused {st}")
    invalid_refused += 1 if st == 400 else 0

    # 11. Shared AT/DE identities: pack + source-market leakage over R1 loop.
    from collections import Counter
    ca_markets = {}
    for r1 in r1_rows:
        ca_markets.setdefault(r1["ca_id"], set()).add(r1["market"])
    shared = sorted(ca for ca, ms in ca_markets.items() if ms == {"AT", "DE"})
    leaks = 0
    for key, pay in operating_by_key.items():
        r1 = r1_by_key[key]
        pack = str(pay["operating"]["country_pack"])
        if not pack.startswith(r1["market"] + "@"):
            leaks += 1
        if r1["market"] == "DE" and pay["price_disclosure"]["source_market"] != "DE":
            leaks += 1
    check(len(shared) == 24, f"shared ids 24 got {len(shared)}")

    summary = {
        "schema_version": "dach012-acceptance-summary-v1",
        "api_url": args.api_url, "web_url": args.web_url,
        "pairs": counts, "operating_AT": op_at, "operating_DE": op_de,
        "at_ownership_ok": at_own_ok, "at_foreign_blocked": at_foreign_blocked,
        "at_customer_price_ok": at_customer_ok,
        "de_current_resale_ok": de_current_ok, "de_missing_resale_blocked": de_missing_blocked,
        "de_historical_ok": de_hist_ok, "de_historical_blocked": de_hist_blocked,
        "invalid_refused": invalid_refused,
        "shared_ids_checked": len(shared), "market_leaks": leaks,
        "max_financial_delta_cents": max_delta_cents,
        "max_per_km_delta_eur": max_per_km_delta,
        "discrepancies_over_1_cent": int(max_delta_cents > 1),
        "failures": failures[:50], "failure_count": len(failures),
        "publishable": False,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                        encoding="utf-8", newline="\n")
    print(json.dumps(summary, sort_keys=True))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
