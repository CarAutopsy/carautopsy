"""First-drive shadow stack: builder, gateway (fail-closed), census.

The calculation engine is replaced by a stub that mimics the pinned engine's /estimate-bev answer shape, so these tests need no
CHRONOS checkout. The real pinned engine is exercised by apps/web/e2e/journeys.mjs (see docs/shadow/FIRST_DRIVE.md).
"""
from fractions import Fraction
import copy, hashlib, json, re, shutil, sqlite3, sys, tempfile, threading, unittest, urllib.error, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts")]
import shadow_census, shadow_gateway, shadow_pack  # noqa: E402

# The pack's scope is defined by shadow_pack.MAKES; the tests must follow it (R-INT-023
# added the five EU5 brands to the shadow workspace).
MAKES = shadow_pack.MAKES
STUB = {"mode": "ok"}


class _Engine(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def _send(self, code, obj):
        data = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(data)))
        self.end_headers(); self.wfile.write(data)

    def do_GET(self):
        self._send(200, {"status": "ok", "engine_commit": "stub", "engine_version": "stub", "country_pack_status": "draft"})

    def do_POST(self):
        p = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        mode = STUB["mode"]
        body = engine_answer(p, mode)
        data = json.dumps(body).encode()  # NaN is emitted as the JSON token NaN, as a broken engine might
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(data)))
        self.end_headers(); self.wfile.write(data)


def engine_finance(p):
    """Faithful model of the pinned engine's documented finance rules (engine/finance/schedules.py): integer cents, half-even once, final instalment
    absorbs rounding, balance settled at the horizon, zero flows and zero components omitted. Written separately from the gateway's own check."""
    fin, years = p["finance"], p["years"]
    horizon = years * 12
    price = round(p["gross_price_eur"] * 100)
    resale = round(price * fin["residual_pct"] / 100)
    flows, sched, interest = [], [], 0
    if fin["type"] == "cash":
        flows = [(0, "cash_price", price)]
    else:
        down, term = fin["down_payment_cents"], fin["term_months"]
        principal = price - down
        rate = Fraction(fin["nominal_rate_bp"], 10000 * 12)
        if rate == 0:
            pmt = round(Fraction(principal, term))
        else:
            pmt = round(Fraction(principal) * rate / (1 - (1 + rate) ** (-term)))
        balance = principal
        flows.append((0, "down_payment", down))
        for month in range(1, min(term, horizon) + 1):
            part_interest = round(balance * rate)
            part_principal = balance if month == term else min(pmt - part_interest, balance)
            balance -= part_principal
            interest += part_interest
            flows.append((month, "instalment", part_interest + part_principal))
            sched.append({"month": month, "payment_cents": part_interest + part_principal, "interest_cents": part_interest,
                          "principal_cents": part_principal, "balance_cents": balance})
        if balance:
            flows.append((horizon, "settlement", balance))
            sched[-1]["settlement_cents"] = balance
    flows.append((horizon, "resale", -resale))
    flows = [{"month": m, "kind": k, "amount_cents": a} for m, k, a in sorted(flows) if a]
    return price, resale, flows, sched, interest


def engine_answer(p, mode):
    reg, start = p["registration_date"], p.get("ownership_start") or p["registration_date"]
    years, km, cons = p["years"], p["annual_km"], p["consumption_kwh_100km"]
    energy = round(km * years * cons / 100 * p.get("electricity_tariff", 0.30), 2)
    parts = {"nova_eur": 0.0, "motor_tax_horizon_eur": 0.0, "energy_5y_eur": energy, "maintenance_5y_eur": 300.0 * years,
             "insurance_5y_eur": 500.0 * years, "tyres_5y_eur": 100.0 * years, "inspection_5y_eur": 100.0 * years}
    total = round(sum(parts.values()), 2)
    months = years * 12
    price, resale, flows, sched, interest = engine_finance(dict(p, years=years))
    if mode == "bad_residual":
        resale += price // 10
    dep, op = price - resale, round(total * 100)
    comp = {k: v for k, v in {"operating": op, "depreciation": dep, "interest": interest}.items() if v}
    econ = sum(comp.values())
    totals = {"cash_flow_cents": sum(x["amount_cents"] for x in flows) + op, "economic_cost_cents": econ}
    complete = econ / 100
    display = {"operatingTotalEur": total, "completeTotalEur": complete, "depreciationEur": dep / 100 if dep else None,
               "interestEur": interest / 100 if interest else None, "feesEur": None, "opportunityCostEur": None,
               "monthlyEur": round(complete / months, 2), "eurPerKm": round(complete / (km * years), 2),
               "operatingMonthlyEur": round(total / months, 2), "operatingEurPerKm": round(total / (km * years), 2),
               "horizonMonths": months, "horizonKm": km * years}
    assumptions = {k: p[k] for k in ("gross_price_eur", "own_weight_kg", "maximum_mass_kg", "continuous_power_kw", "consumption_kwh_100km")}
    assumptions["registration_date"] = p["registration_date"]
    tco = {"total_5y_eur": total, "monthly_eur": round(total / months, 2), **parts, "list_price_eur": p["gross_price_eur"],
           "first_registration_date": reg, "scenario_registration_date": reg, "ownership_start": start, "contains_unsourced": True,
           "country_pack": f"{p['country']}@stub"}
    body = {"assumptions": assumptions, "tco": tco,
            "finance": {"display": display, "flows": flows, "schedule": sched, "residual": {"value_cents": resale}, "components": comp, "totals": totals}}
    F, D, T = body["finance"], body["finance"]["display"], body["tco"]
    first = lambda kind: next(x for x in F["flows"] if x["kind"] == kind)
    if mode == "wrong_reg": T["first_registration_date"] = "2000-01-01"
    elif mode == "wrong_total": D["operatingTotalEur"] += 5
    elif mode == "drop_assumptions": body["assumptions"] = {}
    elif mode == "wrong_market": T["country_pack"] = ("DE" if p["country"] == "AT" else "AT") + "@stub"
    elif mode == "bad_totals": totals["economic_cost_cents"] += 777
    elif mode == "malformed": del F["components"]
    elif mode == "nan": D["monthlyEur"] = float("nan")
    elif mode == "bad_term": F["flows"].remove(F["flows"][-3]); F["schedule"].pop()
    elif mode == "zero_residual_missing": F["residual"] = {}
    elif mode == "component_mismatch":
        comp["operating"] += 5000; totals["economic_cost_cents"] += 5000; D["completeTotalEur"] += 50
    elif mode == "display_dep": D["depreciationEur"] = (D["depreciationEur"] or 0) + 100
    elif mode == "cash_interest":
        comp["interest"] = 900; totals["economic_cost_cents"] += 900; D["completeTotalEur"] += 9
    elif mode == "loan_display_interest": D["interestEur"] += 7
    elif mode == "insurance_plus_1000": T["insurance_5y_eur"] += 1000
    elif mode == "tco_monthly_1": T["monthly_eur"] = 1
    elif mode == "operating_monthly_1": D["operatingMonthlyEur"] = 1; D["operatingEurPerKm"] = 0.01
    elif mode == "resale_flow_minus_1c": first("resale")["amount_cents"] += 1
    elif mode == "first_instalment_1c": first("instalment")["amount_cents"] += 1
    elif mode == "unrequested_fee":
        F["flows"].append({"month": 0, "kind": "fees", "amount_cents": 100000}); comp["fees"] = 100000
        totals["economic_cost_cents"] += 100000; totals["cash_flow_cents"] += 100000
        D["feesEur"] = 1000.0; D["completeTotalEur"] += 1000
        D["monthlyEur"] = round(D["completeTotalEur"] / months, 2); D["eurPerKm"] = round(D["completeTotalEur"] / (km * years), 2)
    elif mode == "missing_unsourced": del T["contains_unsourced"]
    elif mode == "schedule_balance_wrong": F["schedule"][2]["balance_cents"] += 1
    elif mode == "settlement_missing": F["flows"].remove(first("settlement")); totals["cash_flow_cents"] -= 1
    elif mode == "settlement_wrong": first("settlement")["amount_cents"] += 100
    elif mode == "cash_flow_total_off": totals["cash_flow_cents"] += 1
    elif mode == "opportunity_cost": comp["opportunity_cost"] = 100; totals["economic_cost_cents"] += 100
    elif mode == "component_sum_off": T["tyres_5y_eur"] += 1
    elif mode == "depreciation_omitted_but_due": comp.pop("depreciation")
    elif mode == "wrong_scenario_reg": T["scenario_registration_date"] = "2000-01-01"
    elif mode == "wrong_ownership_start": T["ownership_start"] = "2000-01-01"
    elif mode == "echo_power_plus_1": body["assumptions"]["continuous_power_kw"] += 1
    elif mode == "horizon_zero": D["horizonMonths"] = 0
    elif mode == "tariff_misapplied": T["energy_5y_eur"] += 2; T["insurance_5y_eur"] -= 2
    elif mode == "duplicate_instalment": F["flows"].append(dict(first("instalment")))
    elif mode == "instalment_after_horizon": first("instalment")["month"] = months + 1
    elif mode == "schedule_split_off": F["schedule"][0]["interest_cents"] += 1; F["schedule"][0]["principal_cents"] -= 1
    elif mode == "boolean_month": first("instalment")["month"] = True
    elif mode == "negative_tax": T["motor_tax_horizon_eur"] = -1.0; T["insurance_5y_eur"] += 1.0
    elif mode not in ("ok", "bad_residual"): raise AssertionError(f"unknown stub mode {mode}")
    return body


def _serve(handler):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def http(base, path, body=None):
    req = urllib.request.Request(base + path, data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if r.headers["Content-Type"].startswith("application/json") else raw.decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def setUpModule():
    global TMP, BASE_WS, SUMMARY
    TMP = Path(tempfile.mkdtemp(prefix="firstdrive-test-"))
    BASE_WS = TMP / "shadow-base"
    SUMMARY = shadow_pack.build(BASE_WS)


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


def inventory_bev():
    """BEV configurations in the inventory the pack built from: the one-car-one-ID copy in the workspace."""
    c = sqlite3.connect(f"file:{(BASE_WS / 'inventory_one_car_one_id.sqlite3').as_posix()}?mode=ro", uri=True)
    try:
        rows = c.execute(f"SELECT battery_usable_kwh, battery_gross_kwh, battery_unspecified_kwh, electric_continuous_power_kw, electric_peak_power_kw, at_own_weight_kg, curb_weight_kg, gross_vehicle_weight_kg FROM configurations WHERE powertrain='BEV' AND upper(make) IN ({','.join('?' * len(MAKES))})", MAKES).fetchall()
        n = 0
        for r in rows:
            if all(v is None for v in r):
                continue
            n += 1
        return n
    finally:
        c.close()


class PriceTierTests(unittest.TestCase):
    """Every EUR price in the ledger reaches the customer, labelled; a weaker basis is used only when no stronger one exists."""
    G = shadow_gateway.Gateway

    @staticmethod
    def obs(value, basis, date="2025-11-01", market="AT", cur="EUR"):
        return {"market": market, "currency": cur, "price_value": value, "price_basis": basis, "price_date": date}

    def refs(self, *obs, market="AT"):
        return self.G.price_refs({"observations": list(obs)}, market)

    def test_review_385_basis_mapping(self):
        lpb = shadow_gateway.pack.list_price_basis
        # "ab Werk" is ex factory: still a list price
        self.assertNotIn(lpb("Richtpreis ab Werk (inkl. NoVA 2026 + 20% MwSt., Frachtkosten)"), (None, "from_price"))
        self.assertNotIn(lpb("UVP (Unverbindliche Preisempfehlung des Herstellers ab Werk, incl. 19% MwSt.)"), (None, "from_price"))
        for b in ("UPE (Unverbindliche Preisempfehlung, brutto ab)", "de_uvp_from_incl_19pct_mwst",
                  "at_uvp_from_incl_20pct_mwst_model_from_price", "official Austrian list price (Preis ab), incl. VAT and NoVA"):
            self.assertEqual(lpb(b), "from_price", b)
        self.assertIsNone(lpb("historical_list_price"))

    def test_preis_ab_is_from_tier_not_list(self):
        r = self.refs(self.obs(36600, "official Austrian list price (Preis ab), incl. VAT and NoVA"))
        self.assertEqual((r["prefill"], r["tier"]), (36600, "from"))

    def test_list_price_beats_observed_and_historical(self):
        r = self.refs(self.obs(50000, "observed_gross"), self.obs(49990, "uvp_gross"), self.obs(45000, "historical_list_price"))
        self.assertEqual((r["prefill"], r["tier"]), (49990, "list"))

    def test_observed_gross_is_offered_and_labelled_when_no_list_price(self):
        r = self.refs(self.obs(40990, "observed_gross", "2026-02-28"))
        self.assertEqual((r["prefill"], r["tier"], r["date"]), (40990, "observed", "2026-02-28"))
        self.assertIn("not a list price", r["note"]); self.assertIn("unverified", r["note"]); self.assertIn("2026-02-28", r["note"])

    def test_historical_price_is_a_reference_never_a_prefill(self):
        # Owner rule 2026-12-13 (supersedes the #363 "possibly outdated" prefill): an old list price is history only.
        r = self.refs(self.obs(58990, "historical_list_price", market="DE"), market="DE")
        self.assertEqual((r["prefill"], r["tier"]), (None, None))
        self.assertEqual([x["value"] for x in r["references"]], [58990])
        self.assertIn("not a current price", r["note"])

    def test_competing_values_in_the_best_tier_are_not_guessed(self):
        r = self.refs(self.obs(49990, "uvp_gross"), self.obs(48990, "uvp_gross"), self.obs(30000, "observed_gross"))
        self.assertIsNone(r["prefill"]); self.assertTrue(r["ambiguous"]); self.assertEqual(r["candidates"], [48990, 49990])

    def test_competing_values_resolve_to_the_newest_source(self):
        new = dict(self.obs(39990, "uvp_gross", "2026-12"), source_ids_json='["NEXUS #281"]')
        old = dict(self.obs(40990, "uvp_gross", "2026-12-05"), source_ids_json='["NEXUS #204"]')
        cat = dict(self.obs(41990, "canonical_list_price", "2026-02-19"), source_ids_json='["catalog:x.json"]')
        r = self.refs(old, new, cat)
        self.assertEqual((r["prefill"], r["ambiguous"], r["source"]), (39990, False, "NEXUS #281"))
        self.assertEqual(r["candidates"], [39990, 40990, 41990])
        self.assertIn("newest source", r["note"]); self.assertIn("40990", r["note"]); self.assertIn("41990", r["note"])

    def test_newest_source_with_two_values_stays_the_operators_choice(self):
        a = dict(self.obs(39990, "uvp_gross"), source_ids_json='["NEXUS #281"]')
        b = dict(self.obs(40990, "uvp_gross"), source_ids_json='["NEXUS #281"]')
        r = self.refs(a, b)
        self.assertIsNone(r["prefill"]); self.assertTrue(r["ambiguous"])

    def test_missing_own_weight_is_derived_from_curb_weight_and_labelled(self):
        side = {"values": {"at_own_weight_kg": None, "curb_weight_kg": 1847.0}, "absent": ["own weight (statutory)", "continuous power"]}
        values, derived, absent = self.G.derived_inputs(side)
        self.assertEqual(values["at_own_weight_kg"], 1772)
        self.assertIn("derived", derived["at_own_weight_kg"]); self.assertIn("1847", derived["at_own_weight_kg"]); self.assertIn("unverified", derived["at_own_weight_kg"])
        self.assertEqual(absent, ["continuous power"])
        self.assertIsNone(side["values"]["at_own_weight_kg"])  # the sidecar (ledger view) is not changed

    def test_stated_own_weight_and_missing_curb_weight_are_left_alone(self):
        stated = {"values": {"at_own_weight_kg": 1906.0, "curb_weight_kg": 1981.0, "gross_vehicle_weight_kg": 2400.0}, "absent": []}
        self.assertEqual(self.G.derived_inputs(stated), ({"at_own_weight_kg": 1906.0, "curb_weight_kg": 1981.0, "gross_vehicle_weight_kg": 2400.0}, {}, []))
        none = {"values": {"at_own_weight_kg": None, "curb_weight_kg": None}, "absent": ["own weight (statutory)"]}
        self.assertEqual(self.G.derived_inputs(none)[1:], ({}, ["own weight (statutory)"]))

    def test_other_engine_inputs_are_derived_from_the_cars_own_figures_and_labelled(self):
        # XPeng-like row: curb and gross mass stated, power and consumption derivable
        side = {"values": {"at_own_weight_kg": None, "curb_weight_kg": 2115.0, "gross_vehicle_weight_kg": 2590.0,
                           "electric_continuous_power_kw": None, "electric_peak_power_kw": 218.0,
                           "wltp_consumption_kwh_100km": None, "battery_usable_kwh": 80.0, "wltp_range_km": 570.0},
                "absent": ["own weight (statutory)", "continuous power", "WLTP consumption"]}
        values, derived, absent = self.G.derived_inputs(side)
        self.assertEqual(absent, [])
        self.assertEqual(values["electric_continuous_power_kw"], 109)          # 50 % of 218 kW
        self.assertEqual(values["wltp_consumption_kwh_100km"], 16.3)           # 80 / 570 * 100 * 1.16
        self.assertEqual(values["gross_vehicle_weight_kg"], 2590.0)            # stated value never overwritten
        self.assertNotIn("gross_vehicle_weight_kg", derived)
        for k in ("at_own_weight_kg", "electric_continuous_power_kw", "wltp_consumption_kwh_100km"):
            self.assertIn("derived", derived[k]); self.assertIn("unverified", derived[k])
        self.assertIsNone(side["values"]["electric_continuous_power_kw"])      # ledger view untouched

    def test_weights_chain_from_gross_mass_only_and_unknown_battery_basis(self):
        side = {"values": {"at_own_weight_kg": None, "curb_weight_kg": None, "gross_vehicle_weight_kg": 2185.0,
                           "electric_continuous_power_kw": None, "electric_peak_power_kw": None,
                           "wltp_consumption_kwh_100km": None, "battery_unspecified_kwh": 60.4, "wltp_range_km": None},
                "absent": ["own weight (statutory)", "continuous power", "WLTP consumption"]}
        values, derived, absent = self.G.derived_inputs(side)
        self.assertEqual((values["curb_weight_kg"], values["at_own_weight_kg"]), (1705, 1630))   # 2185-480, then -75
        self.assertEqual(absent, ["continuous power", "WLTP consumption"])    # no peak power, no range: still missing
        self.assertNotIn("electric_continuous_power_kw", derived)

    def test_curb_weight_gives_gross_mass_when_that_is_missing(self):
        side = {"values": {"at_own_weight_kg": None, "curb_weight_kg": 1785.0, "gross_vehicle_weight_kg": None},
                "absent": ["own weight (statutory)", "maximum permissible mass"]}
        values, derived, absent = self.G.derived_inputs(side)
        self.assertEqual((values["gross_vehicle_weight_kg"], values["at_own_weight_kg"], absent), (2265, 1710, []))

    def test_malformed_source_ids_do_not_crash_and_rank_lowest(self):
        bad = dict(self.obs(48990, "uvp_gross"), source_ids_json="{invalid")
        good = dict(self.obs(49990, "uvp_gross"), source_ids_json='["NEXUS #12"]')
        odd = dict(self.obs(47990, "uvp_gross"), source_ids_json='{"id": "NEXUS #99"}')  # valid JSON, not a list
        r = self.refs(bad, good, odd)
        self.assertEqual((r["prefill"], r["source"]), (47990, "NEXUS #99"))
        r = self.refs(bad, dict(self.obs(49990, "uvp_gross"), source_ids_json="{invalid"))
        self.assertIsNone(r["prefill"]); self.assertTrue(r["ambiguous"])

    def test_other_market_other_currency_and_empty_ledger_give_no_price(self):
        r = self.refs(self.obs(40000, "uvp_gross", market="DE"), self.obs(40000, "uvp_gross", cur="CHF"))
        self.assertIsNone(r["prefill"]); self.assertFalse(r["ambiguous"]); self.assertIn("enter the price yourself", r["note"])

    def test_attribution_staged_offer_is_skipped_and_the_next_valid_one_used(self):
        # B024-R2 staged offers are disputed evidence (offer_selection policy): never prefilled.
        staged = dict(self.obs(39990, "uvp_gross", "2026-12"), source_ids_json='["NEXUS #281"]')
        valid = dict(self.obs(40990, "uvp_gross", "2026-11"), source_ids_json='["NEXUS #204"]')
        side = {"observations": [staged, valid],
                "offer_attribution_review": [{"offer_index": 0, "status": "STAGED_FOR_REVIEW"}]}
        r = self.G.price_refs(side, "AT")
        self.assertEqual((r["prefill"], r["tier"]), (40990, "list"))
        self.assertEqual(r["candidates"], [40990])
        self.assertEqual([x["value"] for x in r["references"]], [39990, 40990])  # still visible, never prefilled

    def test_non_price_quarantine_still_prefills_the_price(self):
        # A quarantine about mass/WLTP (or any other field) does not block the price.
        side = {"observations": [self.obs(49990, "uvp_gross")],
                "quarantine_notices": [{"source_id": "S1", "reason": "mass/WLTP ranges staged"}]}
        r = self.G.price_refs(side, "AT")
        self.assertEqual(r["prefill"], 49990)
        self.assertFalse(r["ambiguous"])
        self.assertEqual([x["value"] for x in r["references"]], [49990])

    def test_quarantine_count_alone_does_not_exclude(self):
        side = {"observations": [self.obs(49990, "uvp_gross")], "quarantine_count": 2}
        self.assertEqual(self.G.price_refs(side, "AT")["prefill"], 49990)

    def test_price_quarantine_skips_that_offer_and_the_next_valid_one_is_used(self):
        disputed = dict(self.obs(39990, "uvp_gross", "2026-12"), source_ids_json='["S1"]')
        valid = dict(self.obs(40990, "uvp_gross", "2026-11"), source_ids_json='["S2"]')
        side = {"observations": [disputed, valid],
                "quarantine_notices": [{"source_id": "S1", "reason": "AT list price staged for review"}]}
        r = self.G.price_refs(side, "AT")
        self.assertEqual((r["prefill"], r["tier"]), (40990, "list"))
        self.assertEqual(r["candidates"], [40990])
        self.assertEqual([x["value"] for x in r["references"]], [39990, 40990])


class LauncherTests(unittest.TestCase):
    def test_piped_engine_log_is_drained_so_the_engine_never_blocks(self):
        """Regression: an engine writing more than the pipe buffer to a piped stderr hung the whole stack after a few hundred calculations."""
        import subprocess, shadow_up
        proc = shadow_up._DrainedSubprocess.Popen([sys.executable, "-c", "import sys; sys.stderr.write('x' * 5_000_000)"],
                                                  stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        try:
            self.assertEqual(proc.wait(timeout=20), 0)  # without the drain this never returns
        finally:
            proc.kill() if proc.poll() is None else None
            proc.wait()

    def test_launcher_routes_trident_trial_through_the_drain(self):
        import shadow_up
        src = (ROOT / "scripts" / "shadow_up.py").read_text()
        self.assertIn("trident_trial.subprocess = _DrainedSubprocess()", src)


class Base(unittest.TestCase):
    def setUp(self):
        self.ws = TMP / f"shadow-{self.id().split('.')[-1][:30]}"
        shutil.rmtree(self.ws, ignore_errors=True)
        shutil.copytree(BASE_WS, self.ws)
        STUB["mode"] = "ok"
        self.engine = _serve(_Engine)
        self.start_gateway()
        self.cfg = next(i for i in http(self.base, "/configs")[1]["items"] if i["in_master"] and i["markets"]["AT"]["price"]["prefill"])

    def start_gateway(self, engine_url=None, commit="stub"):
        gw = shadow_gateway.Gateway(self.ws, engine_url or f"http://127.0.0.1:{self.engine.server_port}", expected_commit=commit)
        self.gw_server = gw.serve(0)
        threading.Thread(target=self.gw_server.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.gw_server.server_port}"

    def tearDown(self):
        self.gw_server.shutdown(); self.engine.shutdown()

    def request(self, **over):
        v = self.cfg["values"]
        inputs = {"gross_price_eur": self.cfg["markets"]["AT"]["price"]["prefill"], "own_weight_kg": v["at_own_weight_kg"] or 1800, "maximum_mass_kg": v["gross_vehicle_weight_kg"] or 2400,
                  "continuous_power_kw": v["electric_continuous_power_kw"] or 100, "consumption_kwh_100km": v["wltp_consumption_kwh_100km"] or 15}
        body = {"ca_id": self.cfg["ca_id"], "market": "AT", "inputs": inputs, "acknowledged_uncertain_inputs": True,
                "scenario": {"registration_date": "2026-12-15", "ownership_start": "2026-12-15", "annual_km": 15000, "years": 4, "electricity_tariff": 0.30},
                "finance": {"type": "cash", "residual_pct": 50}}
        body.update(over)
        return body


class PackTests(unittest.TestCase):
    def test_every_research_configuration_is_listed_and_nothing_is_accepted(self):
        self.assertEqual(SUMMARY["in_master"] + len(SUMMARY["omitted_no_drivetrain"]), inventory_bev())
        self.assertEqual(SUMMARY["reconcile"]["counts"]["accepted"], 0)
        self.assertEqual((SUMMARY["selector_exact_identity"], SUMMARY["selector_mapped"], SUMMARY["selector_verified"]), (0, 0, 0))

    def test_ledger_already_holds_one_id_per_car_and_is_read_unchanged(self):
        ledger = ROOT / "data/inventory/carautopsy.db"
        self.assertEqual(SUMMARY["inventory_sha256"], hashlib.sha256(ledger.read_bytes()).hexdigest())
        side = json.loads((BASE_WS / "sidecar.json").read_text())
        self.assertEqual(side["identity_snapshot_sha256"], side["inventory_sha256"])  # the consolidator merged; the copy is not edited
        ids = {c["inventory_config_id"] for c in side["configs"].values()}
        self.assertFalse(any(re.search(r"\.my\d{4}\.", i) for i in ids if i.startswith("tesla.")), "per-year Tesla ids left")
        m3 = [c for c in side["configs"].values() if c["model"] == "Model 3"]
        self.assertTrue(all(c["model_year_from"] for c in m3))

    def test_only_dated_gross_list_prices_are_promoted(self):
        side = json.loads((BASE_WS / "sidecar.json").read_text())
        promoted = sqlite3.connect(BASE_WS / "shadow_master.sqlite3").execute("SELECT COUNT(*) FROM market_offer").fetchone()[0]
        self.assertEqual(promoted, SUMMARY["promoted_offers"])
        raw = sum(len(c["observations"]) for c in side["configs"].values())
        self.assertGreater(raw, promoted)

    def test_workspace_guard(self):
        with self.assertRaises(SystemExit):
            shadow_pack.build(TMP / "not-a-workspace")
        unmarked = TMP / "shadow-unmarked"; unmarked.mkdir(); (unmarked / "keep.txt").write_text("x")
        with self.assertRaises(SystemExit):
            shadow_pack.build(unmarked)
        self.assertTrue((unmarked / "keep.txt").exists())


class GatewayTests(Base):
    def test_estimate_reports_consistent_figures(self):
        code, b = http(self.base, "/estimate", self.request())
        self.assertEqual(code, 200, b)
        self.assertTrue(all(c["ok"] for c in b["consistency"]))
        self.assertEqual(b["receipt"]["request"]["registration_date"], "2026-12-15")
        self.assertIn("NOT VERIFIED", b["receipt"]["label"])
        self.assertEqual(b["receipt"]["selector_at_consumption"]["verified_eligible"], 0)
        code, html = http(self.base, f"/report/{b['report_sha256']}")
        self.assertEqual(code, 200); self.assertIn("NOT A QUOTATION", html); self.assertIn(f"{b['finance']['operatingTotalEur']:,.2f}", html)
        code, rec = http(self.base, f"/report/{b['receipt_sha256']}")
        self.assertEqual(code, 200); self.assertIn("NOT VERIFIED", rec)

    def test_changed_underlying_record_fails_closed(self):
        c = sqlite3.connect(self.ws / "shadow_master.sqlite3")
        c.execute("INSERT INTO market_offer (ca_id, market, offer_label, availability, currency, list_price_gross_minor, price_tier, valid_from, rights_status,"
                  " tco_ready, offer_kind, valid_from_basis, observed_at) VALUES (?,?,?,?,?,?,?,?,?,0,'list_cash','observation_date','2026-12-01')",
                  (self.cfg["ca_id"], "AT", "tamper", "unknown", "EUR", 1, "approximate", "2026-12-01", "unknown"))
        c.commit(); c.close()
        code, b = http(self.base, "/estimate", self.request())
        self.assertEqual(code, 409); self.assertIn("master_content", b["error"]); self.assertNotIn("tco", b)
        self.assertEqual(http(self.base, "/configs")[0], 409)

    def test_stale_or_tampered_selector_fails_closed(self):
        c = sqlite3.connect(self.ws / "selector.sqlite3")
        c.execute("UPDATE selector SET exact_identity = 1, verified_eligible = 1"); c.commit(); c.close()
        code, b = http(self.base, "/estimate", self.request())
        self.assertEqual(code, 409); self.assertIn("selector", b["error"])

    def test_tampered_sidecar_fails_closed(self):
        p = self.ws / "sidecar.json"; side = json.loads(p.read_text())
        side["configs"][self.cfg["ca_id"]]["values"]["at_own_weight_kg"] = 1.0
        p.write_text(json.dumps(side))
        self.assertEqual(http(self.base, "/estimate", self.request())[0], 409)

    LOAN = {"type": "loan", "residual_pct": 50, "down_payment_eur": 5000, "rate_pct": 4.5, "term_months": 48}

    def test_altered_or_incomplete_engine_answers_are_refused(self):
        loan, long_loan = self.LOAN, dict(self.LOAN, term_months=60)
        cases = [("wrong_reg", None), ("wrong_total", None), ("drop_assumptions", None), ("wrong_market", None), ("bad_residual", None),
                 ("bad_totals", None), ("malformed", None), ("nan", None), ("bad_term", loan), ("zero_residual_missing", None), ("component_mismatch", None),
                 ("display_dep", None), ("cash_interest", None), ("loan_display_interest", loan),
                 # mutations an engine could make while keeping its own totals consistent
                 ("insurance_plus_1000", None), ("tco_monthly_1", None), ("operating_monthly_1", None), ("resale_flow_minus_1c", None),
                 ("first_instalment_1c", loan), ("unrequested_fee", loan), ("unrequested_fee", None), ("missing_unsourced", None),
                 ("schedule_balance_wrong", loan), ("settlement_missing", long_loan), ("settlement_wrong", long_loan), ("cash_flow_total_off", loan),
                 ("opportunity_cost", loan), ("component_sum_off", None), ("depreciation_omitted_but_due", None),
                 # proposed by the independent audit (GPT, PR #362) and the two gaps it found
                 ("wrong_scenario_reg", None), ("wrong_ownership_start", None), ("echo_power_plus_1", None), ("horizon_zero", None),
                 ("tariff_misapplied", None), ("duplicate_instalment", loan), ("instalment_after_horizon", loan), ("schedule_split_off", loan),
                 ("boolean_month", loan), ("negative_tax", None)]
        for mode, finance in cases:
            STUB["mode"] = mode
            body = self.request(**({"finance": finance} if finance else {}))
            code, b = http(self.base, "/estimate", body)
            self.assertEqual(code, 502, f"{mode} {finance}"); self.assertNotIn("tco", b); self.assertNotIn("finance", b)
            self.assertIn("disagrees", b["error"], mode)

    def test_valid_financing_edge_cases_are_accepted_and_exact(self):
        """Ordinary valid scenarios the engine answers with omitted zero flows/components must not be refused."""
        cases = {"cash 50%": {"type": "cash", "residual_pct": 50}, "cash 0% residual": {"type": "cash", "residual_pct": 0},
                 "cash 100% residual": {"type": "cash", "residual_pct": 100},
                 "loan zero down": dict(self.LOAN, down_payment_eur=0), "loan zero rate": dict(self.LOAN, rate_pct=0),
                 "loan 100% residual": dict(self.LOAN, residual_pct=100), "loan 0% residual": dict(self.LOAN, residual_pct=0),
                 "loan zero down 100% residual": dict(self.LOAN, down_payment_eur=0, residual_pct=100),
                 "loan term 60 over 48-month horizon": dict(self.LOAN, term_months=60), "loan term 120": dict(self.LOAN, term_months=120),
                 "loan term 12": dict(self.LOAN, term_months=12), "loan term equals horizon": dict(self.LOAN, term_months=48),
                 "loan 1 month": dict(self.LOAN, term_months=1), "loan 600 months": dict(self.LOAN, term_months=600, rate_pct=9.99)}
        for name, finance in cases.items():
            code, b = http(self.base, "/estimate", self.request(finance=finance))
            self.assertEqual(code, 200, f"{name}: {b.get('error')}")
            f = b["finance"]
            self.assertEqual(len(b["consistency"]), 9 - 0 if "electricity_tariff" in self.request()["scenario"] else 8, name)
            for k in ("depreciationEur", "interestEur", "feesEur"):
                self.assertIsInstance(f[k], float, f"{name} {k} must be a number, EUR 0 rather than unknown")
            self.assertEqual(f["feesEur"], 0.0)
            if finance["type"] == "loan": self.assertEqual(f["downPaymentEur"], finance["down_payment_eur"], name)
            if finance["residual_pct"] == 100: self.assertEqual(f["depreciationEur"], 0.0)
            if finance["type"] == "cash": self.assertEqual(f["interestEur"], 0.0)
            horizon = self.request()["scenario"]["years"] * 12
            if finance["type"] == "loan":
                self.assertEqual(f["instalmentsPaidInPeriod"], min(finance["term_months"], horizon), name)
                self.assertEqual(f["settlementEur"] > 0, finance["term_months"] > horizon and finance["residual_pct"] >= 0 and f["settlementEur"] > 0, name)
                if finance["term_months"] <= horizon: self.assertEqual(f["settlementEur"], 0.0, name)
                else: self.assertGreater(f["settlementEur"], 0, name)

    def test_loan_figures_are_independently_reconciled(self):
        """Instalment, interest and settlement are re-derived here from first principles, not read from the gateway."""
        req = self.request(finance=dict(self.LOAN, term_months=60))
        code, b = http(self.base, "/estimate", req)
        self.assertEqual(code, 200, b)
        price = round(req["inputs"]["gross_price_eur"] * 100); principal = price - 500000
        r = Fraction(450, 120000); n = 60
        pmt = round(principal * r / (1 - (1 + r) ** -n))
        bal, paid, interest = principal, 0, 0
        for _ in range(48):
            i = round(bal * r); interest += i; bal -= pmt - i; paid += pmt
        self.assertAlmostEqual(b["finance"]["instalmentEur"], pmt / 100, places=2)
        self.assertAlmostEqual(b["finance"]["settlementEur"], bal / 100, delta=0.5)  # balance may drift by cents from the final-instalment rule
        self.assertAlmostEqual(b["finance"]["interestEur"], interest / 100, delta=0.5)
        # depreciation + interest + operating = the complete total
        f = b["finance"]
        self.assertAlmostEqual(f["completeTotalEur"], f["operatingTotalEur"] + f["depreciationEur"] + f["interestEur"], places=2)

    def test_invalid_financing_is_refused_before_calculation(self):
        for finance in (dict(self.LOAN, down_payment_eur=10 ** 9), dict(self.LOAN, down_payment_eur=-1), dict(self.LOAN, term_months=0),
                        dict(self.LOAN, term_months=601), dict(self.LOAN, rate_pct=-1), dict(self.LOAN, rate_pct=1001),
                        dict(self.LOAN, residual_pct=101), dict(self.LOAN, residual_pct=-1), {"type": "lease"}):
            code, b = http(self.base, "/estimate", self.request(finance=finance))
            self.assertEqual(code, 422, finance); self.assertNotIn("tco", b)

    def test_loan_and_cash_reconcile_in_cents(self):
        loan = {"type": "loan", "residual_pct": 40, "down_payment_eur": 5000, "rate_pct": 4.5, "term_months": 48}
        for finance in (None, loan):
            code, b = http(self.base, "/estimate", self.request(**({"finance": finance} if finance else {})))
            self.assertEqual(code, 200, b); self.assertGreaterEqual(len(b["consistency"]), 8)
        self.assertGreater(b["finance"]["interestEur"], 0)

    def test_wrong_engine_commit_is_refused(self):
        self.gw_server.shutdown()
        self.start_gateway(commit="not-the-pin")
        code, b = http(self.base, "/estimate", self.request())
        self.assertEqual(code, 502); self.assertIn("declared pin", b["error"]); self.assertNotIn("tco", b)

    def test_configs_never_serve_raw_observations(self):
        code, b = http(self.base, "/configs")
        self.assertEqual(code, 200)
        self.assertNotIn("observations", json.dumps(b))
        self.assertEqual(len(b["items"]), sum(1 for _ in b["items"]))

    def test_acknowledgement_is_mandatory_and_origin_is_not_inferred(self):
        body = self.request(); body.pop("acknowledged_uncertain_inputs")
        code, b = http(self.base, "/estimate", body)
        self.assertEqual(code, 422); self.assertNotIn("tco", b)
        body = self.request(); body["acknowledged_uncertain_inputs"] = "yes"
        self.assertEqual(http(self.base, "/estimate", body)[0], 422)
        code, b = http(self.base, "/estimate", self.request(confirmed_fields=["own_weight_kg"]))
        self.assertEqual(code, 200)
        o = b["receipt"]["input_origins"]
        self.assertIn("operator-entered", o["own_weight_kg"])
        self.assertNotIn("operator-entered", o["maximum_mass_kg"])
        self.assertTrue(b["receipt"]["operator_acknowledged_uncertain_inputs"]); self.assertEqual(b["receipt"]["statutory_evidence_accepted"], [])

    def _summary(self, finance, **kw):
        code, b = http(self.base, "/estimate", self.request(finance=finance, **kw))
        self.assertEqual(code, 200, b)
        with urllib.request.urlopen(f"{self.base}/report/{b['report_sha256']}") as r:
            return b, " ".join(r.read().decode().replace("&nbsp;", " ").split())

    def test_shortfall_is_disclosed_when_balance_exceeds_sale_proceeds(self):
        long_loan = dict(self.LOAN, term_months=60)
        b, doc = self._summary(dict(long_loan, residual_pct=0))
        f = b["finance"]
        self.assertGreater(f["settlementEur"], 0); self.assertEqual(f["residualEur"], 0)
        self.assertEqual(f["cashShortfallEur"], f["settlementEur"])  # nothing is sold for: the whole balance is a cash shortfall
        self.assertIn("CASH SHORTFALL", doc); self.assertNotIn("from the sale proceeds (repayment", doc)
        b, doc = self._summary(dict(long_loan, residual_pct=50))  # proceeds cover the balance: no shortfall, plain repayment wording
        self.assertEqual(b["finance"]["cashShortfallEur"], 0.0)
        self.assertNotIn("CASH SHORTFALL", doc); self.assertIn("settled at the end of ownership, from the sale proceeds", doc)
        b, doc = self._summary(dict(long_loan, residual_pct=10))  # partial cover: shortfall is balance minus proceeds
        f = b["finance"]; self.assertAlmostEqual(f["cashShortfallEur"], max(0, f["settlementEur"] - f["residualEur"]), places=2)
        b, _ = self._summary(self.LOAN)  # loan ends within ownership: nothing outstanding
        self.assertEqual(b["finance"]["settlementEur"], 0.0); self.assertEqual(b["finance"]["cashShortfallEur"], 0.0)

    def test_summary_states_nominal_rate_and_electricity_tariff(self):
        b, doc = self._summary(dict(self.LOAN, rate_pct=4.5))
        self.assertIn("Nominal interest rate", doc); self.assertIn("4.50 % a year", doc)
        self.assertIn("EUR 0.3/kWh", doc); self.assertIn("not modelled", doc)
        b, doc = self._summary(None)
        self.assertIn("EUR 0.3/kWh", doc); self.assertNotIn("Nominal interest rate", doc)

    def test_customer_summary_and_receipt_are_separate(self):
        code, b = http(self.base, "/estimate", self.request())
        self.assertEqual(code, 200); self.assertNotEqual(b["report_sha256"], b["receipt_sha256"])
        for key, must in (("report_sha256", "Ownership cost summary"), ("receipt_sha256", "Technical audit receipt")):
            with urllib.request.urlopen(f"{self.base}/report/{b[key]}") as r:
                doc = r.read().decode()
            self.assertIn(must, doc); self.assertIn("NOT", doc)
        with urllib.request.urlopen(f"{self.base}/report/{b['report_sha256']}") as r:
            doc = r.read().decode()
        for label in ("Total economic cost", "Economic cost per month", "Cost per kilometre", "Residual value", "Depreciation", "Electricity", "Motor-related tax"):
            self.assertIn(label, doc)
        for internal in ("total_5y", "_eur", "motor_tax_horizon", "assumption_calculable"):
            self.assertNotIn(internal, doc)

    def _doc(self, b):
        with urllib.request.urlopen(f"{self.base}/report/{b['report_sha256']}") as r:
            return " ".join(r.read().decode().replace("&nbsp;", " ").replace("&mdash;", "-").replace("&middot;", ".").split())

    def test_summary_carries_first_ten_receipt_details(self):
        """The old FIRST TEN receipt showed date, ids, scenario and provenance per line; the A4 summary must carry them too."""
        code, b = http(self.base, "/estimate", self.request())
        self.assertEqual(code, 200, b)
        doc = self._doc(b)
        self.assertRegex(doc, r"created \d{4}-\d{2}-\d{2} \d{2}:\d{2} UTC")
        r = b["receipt"]
        self.assertIn(r["inventory_config_id"], doc); self.assertIn(r["ca_id"], doc)
        self.assertIn(r["inventory_sha256"][:16], doc)  # inventory hash of the data the figures were built from
        for label in ("Scenario (as requested)", "First registration", "Ownership start", "Annual mileage", "Electricity tariff",
                      "NOT QUALIFIED FOR COMMERCIAL USE", "UNSOURCED_DEFAULT", "Source / status",
                      "research inventory reference value, not operator-confirmed, unaccepted"):
            self.assertIn(label, doc)
        self.assertIn("2026-12-15", doc); self.assertIn("15,000 km a year (60,000 km in total)", doc)
        for internal in ("total_5y", "_eur", "motor_tax_horizon", "assumption_calculable"):
            self.assertNotIn(internal, doc)

    def test_summary_comparison_table_shows_the_panel_rows(self):
        items = http(self.base, "/configs")[1]["items"]
        fields = ("at_own_weight_kg", "gross_vehicle_weight_kg", "electric_continuous_power_kw", "wltp_consumption_kwh_100km")
        other = next(i for i in items if i["in_master"] and i["ca_id"] != self.cfg["ca_id"]
                     and i["markets"]["AT"]["price"]["prefill"] and all(i["values"].get(f) for f in fields))
        code, b = http(self.base, "/estimate", self.request(comparison_ca_ids=[self.cfg["ca_id"], other["ca_id"]]))
        self.assertEqual(code, 200, b)
        self.assertEqual(len(b["comparison"]), 2)
        main_entry, other_entry = b["comparison"]
        self.assertNotIn("error", main_entry); self.assertNotIn("error", other_entry)
        self.assertEqual(main_entry["total"], b["finance"]["completeTotalEur"])  # the main vehicle reuses its own figures
        doc = self._doc(b)
        self.assertIn("Comparison of 2 vehicles", doc)
        for label in ("Economic cost per month", "Cost per kilometre", "Total economic cost", "Purchase price", "Residual value after",
                      "Depreciation (price minus residual value)", "Financing", "Electricity", "Insurance", "Maintenance", "Tyres",
                      "Inspection", "Motor-related tax", "Difference from cheapest", "Cheapest"):
            self.assertIn(label, doc)
        self.assertIn(f"{other_entry['total']:,.2f}", doc)  # the recalculated total of the other vehicle
        self.assertIn(other_entry["label"], doc)
        for internal in ("total_5y", "_eur", "motor_tax_horizon", "assumption_calculable"):
            self.assertNotIn(internal, doc)

    def test_summary_without_comparison_stays_single_vehicle(self):
        _, b = http(self.base, "/estimate", self.request())
        self.assertNotIn("comparison", b)
        self.assertNotIn("Comparison of", self._doc(b))

    def test_comparison_validation_and_error_entries_never_hide_the_main_result(self):
        self.assertEqual(http(self.base, "/estimate", self.request(comparison_ca_ids="x"))[0], 422)
        self.assertEqual(http(self.base, "/estimate", self.request(comparison_ca_ids=["a", "b", "c", "d"]))[0], 422)
        self.assertEqual(http(self.base, "/estimate", self.request(comparison_ca_ids=[1]))[0], 422)
        code, b = http(self.base, "/estimate", self.request(comparison_ca_ids=["ca.nope", self.cfg["ca_id"], self.cfg["ca_id"]]))
        self.assertEqual(code, 200, b)  # an uncalculable comparison vehicle is labelled, never a reason to hide the main figures
        self.assertEqual(len(b["comparison"]), 2)  # duplicates collapse
        self.assertIn("unknown", b["comparison"][0]["error"]); self.assertNotIn("error", b["comparison"][1])
        doc = self._doc(b)
        self.assertIn("unknown or non-master configuration", doc)

    def test_zero_residual_is_honoured_and_pin_is_mandatory(self):
        STUB["mode"] = "ok"
        code, b = http(self.base, "/estimate", self.request(finance={"type": "cash", "residual_pct": 0}))
        self.assertEqual(code, 200, b)
        with self.assertRaises(SystemExit):
            shadow_gateway.Gateway(self.ws, "http://127.0.0.1:1")

    def test_boundaries(self):
        self.assertEqual(http(self.base, "/estimate", {"junk": "x" * 70000})[0], 413)
        with self.assertRaises(SystemExit):
            shadow_gateway.Gateway(self.ws, "http://127.0.0.1:1").serve(0, host="0.0.0.0")
        gw = shadow_gateway.Gateway(self.ws, f"http://127.0.0.1:{self.engine.server_port}", expected_commit="stub")
        for n in range(shadow_gateway.MAX_REPORTS + 5):
            gw.estimate(self.request(scenario={"registration_date": "2026-12-15", "annual_km": 1000 + n, "years": 4}))
        self.assertLessEqual(len(gw.reports), shadow_gateway.MAX_REPORTS)

    def test_engine_down_and_bad_requests(self):
        self.gw_server.shutdown()
        self.start_gateway("http://127.0.0.1:9")
        code, b = http(self.base, "/estimate", self.request())
        self.assertEqual(code, 503); self.assertNotIn("tco", b)
        self.assertEqual(http(self.base, "/health")[1]["engine"]["status"], "unavailable")

    def test_validation_refusals(self):
        bad = self.request(); bad["inputs"]["own_weight_kg"] = ""
        code, b = http(self.base, "/estimate", bad); self.assertEqual((code, b["missing"]), (422, ["own_weight_kg"]))
        self.assertEqual(http(self.base, "/estimate", self.request(ca_id="ca.nope"))[0], 404)
        self.assertEqual(http(self.base, "/estimate", self.request(market="CH"))[0], 422)
        self.assertEqual(http(self.base, "/estimate", self.request(finance={"type": "lease"}))[0], 422)
        self.assertEqual(http(self.base, "/estimate", self.request(finance={"type": "cash", "residual_pct": 150}))[0], 422)
        r = self.request(); r["scenario"]["registration_date"] = "15.12.2026"
        self.assertEqual(http(self.base, "/estimate", r)[0], 422)
        self.assertEqual(http(self.base, "/report/deadbeef")[0], 404)

    def test_blocked_records_cannot_be_estimated(self):
        blocked = next(i for i in http(self.base, "/configs")[1]["items"] if not i["in_master"])
        self.assertIn("drivetrain", blocked["blocker"])
        self.assertEqual(http(self.base, "/estimate", self.request(ca_id=blocked["ca_id"]))[0], 404)


class CensusTests(unittest.TestCase):
    def test_queue_covers_every_configuration_in_priority_order(self):
        q = shadow_census.build(BASE_WS)
        self.assertEqual(q["count"], inventory_bev())
        order = [x["make"].lower() for x in q["queue"]]
        ranks = [shadow_census.PRIORITY[m] for m in order]
        self.assertEqual(ranks, sorted(ranks))
        self.assertEqual(order[0], "tesla")
        self.assertTrue(all(x["verified_eligible"] == 0 for x in q["queue"]))
        for key in ("missing_primary_evidence", "identity_reconciliation_required", "present_but_unaccepted_inputs", "conflicting_observations", "markets"):
            self.assertTrue(all(key in x for x in q["queue"]), key)
        json.dumps(q)


if __name__ == "__main__":
    unittest.main()


class StagedPrefillTests(unittest.TestCase):
    G = shadow_gateway.Gateway

    def test_staged_fills_an_empty_value_with_secondary_label(self):
        side = {"values": {"curb_weight_kg": None, "at_own_weight_kg": None},
                "absent": ["own weight (statutory)"],
                "staged": {"curb_weight_kg": {"value": 1500.0, "source_type": "adac",
                                              "url": "https://example.test", "quote": "curb 1500"}}}
        values, derived, absent = self.G.derived_inputs(side)
        self.assertEqual(values["curb_weight_kg"], 1500.0)
        self.assertIn("secondary source (ADAC)", derived["curb_weight_kg"])
        self.assertIn("unverified", derived["curb_weight_kg"])
        self.assertIsNone(side["values"]["curb_weight_kg"])

    def test_staged_never_overrides_a_stated_value(self):
        side = {"values": {"curb_weight_kg": 1800.0, "at_own_weight_kg": None},
                "absent": ["own weight (statutory)"],
                "staged": {"curb_weight_kg": {"value": 1500.0, "source_type": "adac",
                                              "url": "https://example.test", "quote": "curb 1500"}}}
        values, derived, absent = self.G.derived_inputs(side)
        self.assertEqual(values["curb_weight_kg"], 1800.0)
        self.assertNotIn("curb_weight_kg", derived)

    def test_derivation_from_staged_curb_weight_carries_derived_label(self):
        side = {"values": {"curb_weight_kg": None, "at_own_weight_kg": None},
                "absent": ["own weight (statutory)"],
                "staged": {"curb_weight_kg": {"value": 1847.0, "source_type": "adac",
                                              "url": "https://example.test", "quote": "curb 1847"}}}
        values, derived, absent = self.G.derived_inputs(side)
        self.assertEqual(values["curb_weight_kg"], 1847.0)
        self.assertEqual(values["at_own_weight_kg"], 1772)
        self.assertIn("derived", derived["at_own_weight_kg"])
        self.assertIn("secondary source (ADAC)", derived["curb_weight_kg"])

    def test_sidecar_without_staged_behaves_as_before(self):
        side = {"values": {"at_own_weight_kg": None, "curb_weight_kg": 1847.0},
                "absent": ["own weight (statutory)", "continuous power"]}
        values, derived, absent = self.G.derived_inputs(side)
        self.assertEqual(values["at_own_weight_kg"], 1772)
        self.assertIn("derived", derived["at_own_weight_kg"])
        self.assertNotIn("secondary source", derived.get("at_own_weight_kg", ""))
