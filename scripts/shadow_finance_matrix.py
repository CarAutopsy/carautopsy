#!/usr/bin/env python3
"""Live financial matrix against the running gateway and the pinned engine (standard library only; any machine that can reach the gateway).

Every combination is first required to pass the gateway's nine contract checks (HTTP 200: dated flows, schedule and settlement agree exactly
with the documented rounding rules). It is then reconciled here by closed-form identities that do not use the engine's rounding model:
exact annuity instalment, exact outstanding balance and interest at the horizon, depreciation, component sum, monthly and per-km figures.
Exit code 0 only if every combination is accepted and reconciles. Usage: python shadow_finance_matrix.py [--gateway URL] [--quick]"""
import argparse, itertools, json, sys, urllib.error, urllib.request

PRICE = 39990.0


def post(url, body):
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)
    except (TimeoutError, OSError) as e:  # a hung or dropped request is a finding, not a crash
        return 0, {"error": f"no answer: {e}"}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--gateway", default="http://127.0.0.1:8800")
    ap.add_argument("--quick", action="store_true")
    a = ap.parse_args(argv)
    cfgs = json.load(urllib.request.urlopen(a.gateway + "/configs", timeout=30))["items"]
    cfg = next(i for i in cfgs if i["inventory_config_id"] == "tesla.model-y.juniper.standard-rwd.my2025.bev")
    base = {"ca_id": cfg["ca_id"], "acknowledged_uncertain_inputs": True,
            "confirmed_fields": ["gross_price_eur", "own_weight_kg", "maximum_mass_kg", "continuous_power_kw", "consumption_kwh_100km"],
            "inputs": {"gross_price_eur": PRICE, "own_weight_kg": 1906, "maximum_mass_kg": 2416, "continuous_power_kw": 114, "consumption_kwh_100km": 13.1}}
    grid = [("cash", 0, 0, 0, res, yrs, mk) for res in (0, 50, 100) for yrs in (1, 4, 10) for mk in ("AT", "DE")]
    downs, rates, terms, ress, yrss = ((0, 39000), (0, 9.9), (1, 36, 60), (0, 100), (2, 4)) if a.quick else \
        ((0, 5000, 39000), (0, 4.5, 9.9), (1, 12, 36, 48, 60, 84, 120, 600), (0, 50, 100), (1, 4, 10))
    grid += [("loan", d, rt, tm, rs, y, "AT") for d, rt, tm, rs, y in itertools.product(downs, rates, terms, ress, yrss)]
    grid += [("loan", 5000, 4.5, 60, 50, 4, "DE"), ("loan", 0, 4.5, 60, 100, 4, "DE")]
    bad, n_ok, settled = [], 0, 0
    for kind, down, rate, term, res, yrs, mk in grid:
        fin = {"type": "cash", "residual_pct": res} if kind == "cash" else \
            {"type": "loan", "residual_pct": res, "down_payment_eur": down, "rate_pct": rate, "term_months": term}
        body = dict(base, market=mk, scenario={"registration_date": "2025-11-15", "ownership_start": "2026-12-15", "annual_km": 15000, "years": yrs,
                                               "electricity_tariff": 0.30}, finance=fin)
        code, r = post(a.gateway + "/estimate", body)
        tag = f"{kind} {mk} down={down} rate={rate} term={term} res={res} yrs={yrs}"
        if code != 200:
            bad.append((tag, f"HTTP {code}: {r.get('error')}"))
            if code == 0:  # nothing answers any more: stop at the first request that hung
                print("STOPPED: the gateway stopped answering at", tag); break
            continue
        f, months = r["finance"], yrs * 12
        problems = []
        price = round(PRICE * 100); resale = price * res / 100
        dep = (price - resale) / 100
        if abs(f["depreciationEur"] - dep) > 0.011: problems.append("depreciation")
        if f["feesEur"] != 0: problems.append("fees")
        if abs(f["completeTotalEur"] - (f["operatingTotalEur"] + f["depreciationEur"] + f["interestEur"])) > 0.011: problems.append("component sum")
        if abs(f["monthlyEur"] - f["completeTotalEur"] / months) > 0.006 or abs(f["eurPerKm"] - f["completeTotalEur"] / (15000 * yrs)) > 0.006: problems.append("monthly/per-km")
        if kind == "cash":
            if f["interestEur"] != 0: problems.append("cash interest")
        else:
            P, rm, k = price / 100 - down, rate / 1200, min(term, months)
            pmt = P / term if rm == 0 else P * rm / (1 - (1 + rm) ** -term)
            bal = P - pmt * k if rm == 0 else P * (1 + rm) ** k - pmt * ((1 + rm) ** k - 1) / rm
            interest = k * pmt - (P - bal)
            tol = 0.01 * k + 0.02
            if abs(f["instalmentEur"] - pmt) > 0.011: problems.append(f"instalment {f['instalmentEur']} vs {pmt:.2f}")
            if abs(f["interestEur"] - interest) > tol: problems.append(f"interest {f['interestEur']} vs {interest:.2f}")
            want_settle = bal if term > months else 0.0
            if abs(f["settlementEur"] - want_settle) > tol: problems.append(f"settlement {f['settlementEur']} vs {want_settle:.2f}")
            if f["instalmentsPaidInPeriod"] != k: problems.append("instalment count")
            settled += term > months
        if problems: bad.append((tag, "; ".join(problems)))
        else: n_ok += 1
    print(f"combinations {len(grid)}: accepted and reconciled {n_ok}; loans settled at the horizon {settled}; problems {len(bad)}")
    for t, why in bad[:40]: print("PROBLEM", t, "->", why)
    print("RESULT", "ALL COMBINATIONS RECONCILE" if not bad else "FAILED")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
