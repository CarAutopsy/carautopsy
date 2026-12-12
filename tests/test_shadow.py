import urllib.request
"""First-drive shadow stack: builder, gateway (fail-closed), census.

The calculation engine is replaced by a stub that mimics the pinned engine's /estimate-bev answer shape, so these tests need no
CHRONOS checkout. The real pinned engine is exercised by apps/web/e2e/journeys.mjs (see docs/shadow/FIRST_DRIVE.md).
"""
import copy, json, shutil, sqlite3, sys, tempfile, threading, unittest, urllib.error, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts")]
import shadow_census, shadow_gateway, shadow_pack  # noqa: E402

MAKES = ("TESLA", "BYD", "XPENG", "OMODA", "JAECOO")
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
        reg, start = p["registration_date"], p.get("ownership_start") or p["registration_date"]
        years, km, cons = p["years"], p["annual_km"], p["consumption_kwh_100km"]
        energy = km * years * cons / 100 * p.get("electricity_tariff", 0.30)
        total = round(energy + 1000 * years, 2)
        fin = p["finance"]
        price_c = round(p["gross_price_eur"] * 100)
        res_pct = fin["residual_pct"] + (10 if mode == "bad_residual" else 0)
        residual_c = round(price_c * res_pct / 100)
        dep_c, op_c = price_c - residual_c, round(total * 100)
        flows, schedule, interest_c = [], [], 0
        if fin["type"] == "cash":
            flows = [{"kind": "cash_price", "month": 0, "amount_cents": price_c}]
        else:
            down_c, term = fin["down_payment_cents"], fin["term_months"]
            principal = (price_c - down_c) / 100
            r = fin["nominal_rate_bp"] / 10000 / 12
            pmt = principal / term if r == 0 else principal * r / (1 - (1 + r) ** -term)
            interest_c = round((term * pmt - principal) * 100)
            n = term - (1 if mode == "bad_term" else 0)
            flows = [{"kind": "down_payment", "month": 0, "amount_cents": down_c}] + [{"kind": "instalment", "month": i + 1, "amount_cents": round(pmt * 100)} for i in range(n)]
            schedule = [{"month": i + 1} for i in range(n)]
        econ_c = op_c + dep_c + interest_c + (777 if mode == "bad_totals" else 0)
        complete = econ_c / 100
        months = years * 12
        if mode == "wrong_reg":
            reg = "2000-01-01"
        display = {"horizonMonths": months, "horizonKm": km * years, "operatingTotalEur": total + (5 if mode == "wrong_total" else 0), "completeTotalEur": complete,
                   "monthlyEur": round(complete / months, 2), "eurPerKm": round(complete / (km * years), 2), 
                   "depreciationEur": dep_c / 100, "interestEur": interest_c / 100 if interest_c else None, "feesEur": None}
        if mode == "nan":
            display["monthlyEur"] = float("nan")
        assumptions = {k: p[k] for k in ("gross_price_eur", "own_weight_kg", "maximum_mass_kg", "continuous_power_kw", "consumption_kwh_100km")}
        assumptions["registration_date"] = p["registration_date"]
        if mode == "drop_assumptions":
            assumptions = {}
        body = {"assumptions": assumptions,
                "tco": {"total_5y_eur": total, "monthly_eur": round(total / months, 2), "energy_5y_eur": energy, "insurance_5y_eur": 1, "maintenance_5y_eur": 1,
                        "tyres_5y_eur": 1, "inspection_5y_eur": 1, "motor_tax_horizon_eur": 0, "nova_eur": 0, "list_price_eur": p["gross_price_eur"],
                        "first_registration_date": reg, "scenario_registration_date": reg, "ownership_start": start,
                        "country_pack": ("DE" if p["country"] == "AT" else "AT") + "@stub" if mode == "wrong_market" else f"{p['country']}@stub", "contains_unsourced": True},
                "finance": {"display": display, "flows": flows, "schedule": schedule, "residual": {"value_cents": residual_c},
                            "components": {"operating": op_c, "depreciation": dep_c, **({"interest": interest_c} if interest_c else {})},
                            "totals": {"economic_cost_cents": econ_c}}}
        if mode == "zero_residual_missing":
            body["finance"]["residual"] = {}
            body["finance"]["components"]["depreciation"] = price_c
        if mode == "component_mismatch":
            body["finance"]["components"]["operating"] += 5000
            body["finance"]["totals"]["economic_cost_cents"] += 5000
            body["finance"]["display"]["completeTotalEur"] += 50
        if mode == "display_dep":
            body["finance"]["display"]["depreciationEur"] += 100
        if mode == "cash_interest":
            body["finance"]["components"]["interest"] = 900
            body["finance"]["totals"]["economic_cost_cents"] += 900
            body["finance"]["display"]["completeTotalEur"] += 9
        if mode == "loan_display_interest":
            body["finance"]["display"]["interestEur"] += 7
        if mode == "malformed":
            del body["finance"]["components"]
        data = json.dumps(body).encode()  # NaN is emitted as the JSON token NaN, as a broken engine might
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(data)))
        self.end_headers(); self.wfile.write(data)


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
    c = sqlite3.connect(f"file:{(ROOT / 'data/inventory/carautopsy.db').as_posix()}?mode=ro", uri=True)
    try:
        return c.execute(f"SELECT COUNT(*) FROM configurations WHERE powertrain='BEV' AND upper(make) IN ({','.join('?' * len(MAKES))})", MAKES).fetchone()[0]
    finally:
        c.close()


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

    def test_altered_or_incomplete_engine_answers_are_refused(self):
        loan = {"type": "loan", "residual_pct": 50, "down_payment_eur": 5000, "rate_pct": 4.5, "term_months": 48}
        cases = [("wrong_reg", None), ("wrong_total", None), ("drop_assumptions", None), ("wrong_market", None), ("bad_residual", None),
                 ("bad_totals", None), ("malformed", None), ("nan", None), ("bad_term", loan), ("zero_residual_missing", None), ("component_mismatch", None),
                 ("display_dep", None), ("cash_interest", None), ("loan_display_interest", loan)]
        for mode, finance in cases:
            STUB["mode"] = mode
            body = self.request(**({"finance": finance} if finance else {}))
            code, b = http(self.base, "/estimate", body)
            self.assertEqual(code, 502, mode); self.assertNotIn("tco", b); self.assertNotIn("finance", b); self.assertIn("disagrees", b["error"], mode)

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
