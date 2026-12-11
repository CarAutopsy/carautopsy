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
        reg, start = p["registration_date"], p.get("ownership_start") or p["registration_date"]
        years, km, cons = p["years"], p["annual_km"], p["consumption_kwh_100km"]
        tariff = p.get("electricity_tariff", 0.30)
        energy = km * years * cons / 100 * tariff
        total = round(energy + 1000 * years, 2)
        if STUB["mode"] == "wrong_reg":
            reg = "2000-01-01"
        disp_total = total + 5 if STUB["mode"] == "wrong_total" else total
        self._send(200, {"assumptions": {k: p[k] for k in ("gross_price_eur", "own_weight_kg", "maximum_mass_kg", "continuous_power_kw", "consumption_kwh_100km")},
                         "tco": {"total_5y_eur": total, "monthly_eur": round(total / (years * 12), 2), "energy_5y_eur": energy, "insurance_5y_eur": 1, "maintenance_5y_eur": 1,
                                 "tyres_5y_eur": 1, "inspection_5y_eur": 1, "motor_tax_horizon_eur": 0, "nova_eur": 0, "list_price_eur": p["gross_price_eur"],
                                 "first_registration_date": reg, "scenario_registration_date": reg, "ownership_start": start, "country_pack": "stub", "contains_unsourced": True},
                         "finance": {"display": {"horizonMonths": years * 12, "horizonKm": km * years, "operatingTotalEur": disp_total, "completeTotalEur": disp_total + 1,
                                                 "monthlyEur": 1, "eurPerKm": 0.5, "operatingMonthlyEur": 1, "operatingEurPerKm": 0.1, "depreciationEur": 1}}})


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

    def start_gateway(self, engine_url=None):
        gw = shadow_gateway.Gateway(self.ws, engine_url or f"http://127.0.0.1:{self.engine.server_port}")
        self.gw_server = gw.serve(0)
        threading.Thread(target=self.gw_server.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.gw_server.server_port}"

    def tearDown(self):
        self.gw_server.shutdown(); self.engine.shutdown()

    def request(self, **over):
        v = self.cfg["values"]
        inputs = {"gross_price_eur": self.cfg["markets"]["AT"]["price"]["prefill"], "own_weight_kg": v["at_own_weight_kg"] or 1800, "maximum_mass_kg": v["gross_vehicle_weight_kg"] or 2400,
                  "continuous_power_kw": v["electric_continuous_power_kw"] or 100, "consumption_kwh_100km": v["wltp_consumption_kwh_100km"] or 15}
        body = {"ca_id": self.cfg["ca_id"], "market": "AT", "inputs": inputs,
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
        self.assertEqual(code, 200); self.assertIn("NOT VERIFIED", html); self.assertIn(str(b["finance"]["operatingTotalEur"]), html)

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

    def test_altered_scenario_answers_are_refused(self):
        for mode in ("wrong_reg", "wrong_total"):
            STUB["mode"] = mode
            code, b = http(self.base, "/estimate", self.request())
            self.assertEqual(code, 502, mode); self.assertNotIn("tco", b); self.assertIn("disagrees", b["error"])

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
