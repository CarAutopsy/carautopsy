#!/usr/bin/env python3
"""Shadow gateway: reads the TRIDENT selector + sidecar, calls the pinned engine's /estimate-bev. Shadow only.

Every estimate is a USER_ASSUMPTION. Nothing here sets or implies verified status, orderability or exact identity.
Fail closed: any change to the master, selector or sidecar since the build (409), a selector row that is not current
(409), an engine that is down (503) or an engine answer that disagrees with the request (502) yields no figures.
"""
import argparse, hashlib, html, json, sqlite3, sys, threading, urllib.request, urllib.error
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]
import build_canonical_index as exporter  # noqa: E402
import shadow_pack as pack  # noqa: E402

GROSS_LIST = {"uvp_gross", "uvp_incl_mwst", "oem_list_price_brutto_eur", "canonical_list_price"}
NUMERIC = ("gross_price_eur", "own_weight_kg", "maximum_mass_kg", "continuous_power_kw", "consumption_kwh_100km")


class Refused(Exception):
    def __init__(self, status, message, **extra):
        super().__init__(message); self.status, self.message, self.extra = status, message, extra


class Gateway:
    def __init__(self, work: Path, engine_url: str, chronos_root: Path | None = None):
        self.work, self.engine_url, self.chronos_root = Path(work), engine_url.rstrip("/"), chronos_root
        self.master, self.selector = self.work / "shadow_master.sqlite3", self.work / "selector.sqlite3"
        self.manifest = json.loads((self.work / "manifest.json").read_text())
        self.side = json.loads((self.work / "sidecar.json").read_text())
        self.as_of = date.fromisoformat(self.side["as_of"])
        self.reports, self.lock = {}, threading.Lock()

    # -- integrity: nothing may be served from a pack that no longer matches its build manifest
    def integrity(self):
        want = self.manifest
        have = {"master_content_sha256": pack.content_digest(self.master), "selector_sha256": pack.file_digest(self.selector),
                "sidecar_sha256": pack.file_digest(self.work / "sidecar.json")}
        bad = [k for k, v in have.items() if v != want[k]]
        if bad:
            raise Refused(409, "pack changed since it was built: " + ", ".join(bad) + "; rebuild before use")

    def call_engine(self, path, payload=None):
        req = urllib.request.Request(self.engine_url + path, data=None if payload is None else json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"}, method="GET" if payload is None else "POST")
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            try:
                return e.code, json.loads(e.read() or b"{}")
            except ValueError:
                raise Refused(502, "engine returned an unreadable answer")
        except (urllib.error.URLError, OSError, ValueError):
            raise Refused(503, "calculation engine unavailable; no figures were produced")

    # -- reading
    def selector_rows(self):
        c = sqlite3.connect(f"file:{self.selector.resolve().as_posix()}?mode=ro", uri=True); c.row_factory = sqlite3.Row
        try:
            out = {}
            for r in c.execute("SELECT * FROM selector"):
                out.setdefault(r["ca_id"], {})[r["market"]] = dict(r)
            return out
        finally:
            c.close()

    @staticmethod
    def price_refs(side, market):
        obs = [o for o in side["observations"] if o["market"] == market and o["currency"] == "EUR"]
        values = sorted({o["price_value"] for o in obs if o["price_basis"] in GROSS_LIST})
        return {"observations": obs, "prefill": values[0] if len(values) == 1 else None, "ambiguous": len(values) > 1,
                "candidates": values,
                "note": ("one recognised gross list value (inventory observation, unaccepted)" if len(values) == 1 else
                         "competing gross list values: the operator must choose one" if values else
                         "no recognised gross EUR list price observation for this market")}

    def view(self, side, rows):
        in_master = side["ca_id"] is not None
        out = {"ca_id": side["ca_id"], "inventory_config_id": side["inventory_config_id"], "make": side["make"], "model": side["model"],
               "variant": side["variant"], "model_year": side["model_year"], "drivetrain": side["drivetrain"], "values": side["values"],
               "absent": side["absent"], "unaccepted_present": side["unaccepted_present"], "strict_absent": side["strict_absent"],
               "conflict_count": side["conflict_count"], "quarantine_count": side["quarantine_count"], "in_master": in_master, "markets": {}}
        if not in_master:
            out["blocker"] = "not in the shadow MASTER: the inventory states no drivetrain and MASTER requires one; none was invented"
        for m in ("AT", "DE"):
            p = self.price_refs(side, m)
            out["markets"][m] = {"selector": rows.get(m), "price": p,
                                 "estimate_inputs_missing": (side["absent"] + ([] if p["prefill"] else ["gross price: " + p["note"]])) if in_master else []}
        return out

    def listing(self):
        self.integrity()
        rows = self.selector_rows()
        items = [self.view(s, rows.get(ca, {})) for ca, s in self.side["configs"].items()]
        items += [self.view(s, {}) for s in self.side["omitted_no_drivetrain"]]
        return sorted(items, key=lambda i: (i["make"].lower(), i["inventory_config_id"]))

    def health(self):
        try:
            engine = self.call_engine("/health")[1]
        except Refused as e:
            engine = {"status": "unavailable", "detail": e.message}
        return {"status": "ok", "kind": "SHADOW GATEWAY", "inventory_sha256": self.side["inventory_sha256"], "engine": engine}

    # -- estimating
    def estimate(self, req):
        self.integrity()
        ca, market = req.get("ca_id"), str(req.get("market", "")).upper()
        side = self.side["configs"].get(ca)
        if side is None:
            raise Refused(404, "unknown or non-master configuration: it cannot be estimated from the selector")
        if market not in ("AT", "DE"):
            raise Refused(422, "market must be AT or DE")
        try:  # the row is rebuilt from the master at consumption; a stored projection that differs is stale and raises
            row = exporter.current_selector_row(self.master, self.selector, ca, market, as_of=self.as_of,
                                                chronos_root=self.chronos_root, mode="internal")
        except Exception as e:  # noqa: BLE001
            raise Refused(409, f"selector row is not current: {e}")
        if not row or not row.get("assumption_calculable"):
            raise Refused(422, "selector does not offer this configuration for a manual estimate")
        inputs = req.get("inputs") or {}
        missing = [k for k in NUMERIC if inputs.get(k) in (None, "")]
        if missing:
            raise Refused(422, "missing estimate inputs", missing=missing, label="USER_ASSUMPTION — no estimate was calculated")
        try:
            nums = {k: float(inputs[k]) for k in NUMERIC}
            sc = req.get("scenario") or {}
            reg = str(sc.get("registration_date") or "")
            start = str(sc.get("ownership_start") or reg)
            date.fromisoformat(reg); date.fromisoformat(start)
            scenario = {"registration_date": reg, "ownership_start": start, "annual_km": int(sc.get("annual_km", 15000)), "years": int(sc.get("years", 4))}
            if sc.get("electricity_tariff") not in (None, ""):
                scenario["electricity_tariff"] = float(sc["electricity_tariff"])
        except (TypeError, ValueError):
            raise Refused(422, "inputs must be numbers and dates must be YYYY-MM-DD")
        fin = self.finance(req.get("finance"))
        identity = {"make": side["make"], "model": f"{side['model']} {side['variant'] or ''}".strip() + f" [{side['inventory_config_id']}]",
                    "ca_id": ca, "inventory_config_id": side["inventory_config_id"]}
        payload = {"country": market, **nums, **scenario, "identity": identity, "finance": fin}
        status, resp = self.call_engine("/estimate-bev", payload)
        _, health = self.call_engine("/health")
        pf = {"gross_price_eur": self.price_refs(side, market)["prefill"], "own_weight_kg": side["values"]["at_own_weight_kg"],
              "maximum_mass_kg": side["values"]["gross_vehicle_weight_kg"], "continuous_power_kw": side["values"]["electric_continuous_power_kw"],
              "consumption_kwh_100km": side["values"]["wltp_consumption_kwh_100km"]}
        origins = {k: ("inventory observation, unaccepted (not statutory evidence)" if pf[k] is not None and float(pf[k]) == nums[k]
                       else "operator-supplied") for k in NUMERIC}
        receipt = {"label": "USER_ASSUMPTION — NOT VERIFIED — ILLUSTRATIVE, NOT A BINDING QUOTATION", "ca_id": ca,
                   "inventory_config_id": side["inventory_config_id"], "market": market, "request": payload,
                   "request_sha256": hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest(), "input_origins": origins,
                   "selector_at_consumption": {k: row[k] for k in ("discovered", "inventory_mapped", "exact_identity", "commercial",
                                                                  "statutory_complete", "assumption_calculable", "verified_eligible")},
                   "engine": {"commit": health.get("engine_commit"), "version": health.get("engine_version"),
                              "country_pack_status": health.get("country_pack_status")}, "as_of": self.as_of.isoformat()}
        if status != 200:
            raise Refused(422 if status < 500 else 502, resp.get("error", "engine refused"), receipt=receipt, engine_status=status)
        tco, f = resp["tco"], resp["finance"]["display"]
        checks = [("registration date identical in engine tco", tco["first_registration_date"] == reg and tco["scenario_registration_date"] == reg),
                  ("ownership start identical in engine tco", tco["ownership_start"] == start),
                  ("price identical in engine tco", float(tco["list_price_eur"]) == nums["gross_price_eur"]),
                  ("horizon months = years*12 in finance", f["horizonMonths"] == scenario["years"] * 12),
                  ("horizon km = annual km * years in finance", f["horizonKm"] == scenario["annual_km"] * scenario["years"]),
                  ("finance operating total = tco total", abs(f["operatingTotalEur"] - tco["total_5y_eur"]) < 0.01),
                  ("assumptions echoed unchanged", all(float(resp["assumptions"][k]) == nums[k] for k in NUMERIC if k in resp["assumptions"]))]
        if "electricity_tariff" in scenario:
            kwh = scenario["annual_km"] * scenario["years"] * nums["consumption_kwh_100km"] / 100
            checks.append(("tariff applied: energy = km x consumption x requested tariff", abs(tco["energy_5y_eur"] - kwh * scenario["electricity_tariff"]) < 1.0))
        failed = [c for c, ok in checks if not ok]
        if failed:  # the engine did not calculate what was asked: show nothing rather than numbers that disagree
            raise Refused(502, "engine answer disagrees with the request; no figures shown: " + "; ".join(failed), receipt=receipt)
        body = {"receipt": receipt,
                "tco": {k: tco[k] for k in ("total_5y_eur", "monthly_eur", "energy_5y_eur", "insurance_5y_eur", "maintenance_5y_eur", "tyres_5y_eur",
                                            "inspection_5y_eur", "motor_tax_horizon_eur", "nova_eur", "list_price_eur", "first_registration_date",
                                            "ownership_start", "country_pack", "contains_unsourced")},
                "finance": {k: f.get(k) for k in ("completeTotalEur", "monthlyEur", "eurPerKm", "operatingTotalEur", "operatingMonthlyEur", "operatingEurPerKm",
                                                  "depreciationEur", "horizonMonths", "horizonKm", "interestEur", "feesEur", "effectiveAprPct")},
                "consistency": [{"check": c, "ok": True} for c, _ in checks]}
        body["report_sha256"] = self.render_report(body)
        return body

    @staticmethod
    def finance(raw):
        raw = dict(raw or {"type": "cash", "residual_pct": 50})
        kind = str(raw.get("type", "cash")).lower()
        try:
            if kind == "cash":
                out = {"type": "cash", "residual_pct": float(raw.get("residual_pct", 50))}
            elif kind == "loan":
                out = {"type": "loan", "residual_pct": float(raw.get("residual_pct", 50)), "down_payment_cents": int(round(float(raw.get("down_payment_eur", 0)) * 100)),
                       "nominal_rate_bp": int(round(float(raw.get("rate_pct", 0)) * 100)), "term_months": int(raw.get("term_months", 48))}
            else:
                raise Refused(422, "financing must be cash or loan")
        except (TypeError, ValueError):
            raise Refused(422, "financing inputs must be numbers")
        if not 0 <= out["residual_pct"] <= 100:
            raise Refused(422, "residual value must be 0-100 % of the price")
        return out

    def render_report(self, b):
        r, t, f = b["receipt"], b["tco"], b["finance"]
        rows = lambda d: "".join(f"<tr><td>{html.escape(str(k))}</td><td>{html.escape(str(v))}</td></tr>" for k, v in d.items())
        q = r["request"]
        eng = f"{r['engine']['version']} @ {r['engine']['commit']} (country pack {r['engine']['country_pack_status']})"
        receipt_rows = {"Config (ca_id)": r["ca_id"], "Inventory config": r["inventory_config_id"], "Market": r["market"],
                        "Registration date": q["registration_date"], "Ownership start": q["ownership_start"], "Annual km": q["annual_km"],
                        "Years": q["years"], "Electricity tariff EUR/kWh": q.get("electricity_tariff", "engine default"),
                        "Finance": json.dumps(q["finance"]), "Request SHA-256": r["request_sha256"], "Engine": eng}
        origin_rows = {k: f"{q[k]} - {r['input_origins'][k]}" for k in NUMERIC}
        result_rows = {**t, **{"finance." + k: v for k, v in f.items()}}
        css = "@page{size:A4;margin:16mm}body{font:11pt/1.4 system-ui,sans-serif;color:#111}h1{font-size:18pt}table{border-collapse:collapse;width:100%;margin:8px 0}td,th{border:1px solid #999;padding:4px 6px;text-align:left;font-size:10pt}.noprint{display:block}@media print{.noprint{display:none}}.warn{border:2px solid #b00;padding:8px;font-weight:600}"
        body = (f"<p class='noprint'><button onclick='window.print()'>Print / save as PDF</button></p><h1>Ownership cost estimate — {html.escape(q['identity']['make'])} / {html.escape(q['identity']['model'])}</h1>"
                f"<p class='warn'>{html.escape(r['label'])}. Every input is an assumption. No statutory value, availability or identity is verified.</p>"
                f"<h2>Identity and scenario receipt</h2><table>{rows(receipt_rows)}</table>"
                f"<h2>Inputs and origin</h2><table>{rows(origin_rows)}</table>"
                f"<h2>Selector state at calculation</h2><table>{rows(r['selector_at_consumption'])}</table>"
                f"<h2>Result (engine)</h2><table>{rows(result_rows)}</table>"
                f"<h2>Consistency checks</h2><table>{rows({c['check']: 'OK' for c in b['consistency']})}</table>")
        doc = f"<!doctype html><html><head><meta charset='utf-8'><title>Estimate report</title><style>{css}</style></head><body>{body}</body></html>"
        sha = hashlib.sha256(doc.encode()).hexdigest()
        doc = doc.replace("</body>", f"<p>Content SHA-256 (of this document before this line): {sha}</p></body>")
        with self.lock:
            self.reports[sha] = doc
        return sha

    def handler(self):
        gw = self

        class H(BaseHTTPRequestHandler):
            def _send(self, code, obj, ctype="application/json"):
                data = obj.encode() if isinstance(obj, str) else json.dumps(obj).encode()
                self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)

            def _run(self, fn):
                try:
                    code, body = 200, fn()
                except Refused as e:
                    code, body = e.status, {"error": e.message, **e.extra}
                except Exception as e:  # noqa: BLE001  any other failure shows no figures
                    code, body = 500, {"error": f"gateway error: {e}"}
                if isinstance(body, str):
                    return self._send(code, body, "text/html; charset=utf-8")
                self._send(code, body)

            def do_GET(self):
                p = self.path.split("?")[0]
                if p == "/health":
                    return self._run(gw.health)
                if p == "/configs":
                    return self._run(lambda: {"items": gw.listing(), "inventory_sha256": gw.side["inventory_sha256"], "as_of": gw.side["as_of"]})
                if p.startswith("/report/"):
                    def rep():
                        doc = gw.reports.get(p[len("/report/"):])
                        if doc is None:
                            raise Refused(404, "unknown report")
                        return doc
                    return self._run(rep)
                self._send(404, {"error": "not found"})

            def do_POST(self):
                if self.path.split("?")[0] != "/estimate":
                    return self._send(404, {"error": "not found"})
                try:
                    req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                except ValueError:
                    return self._send(422, {"error": "request body must be JSON"})
                self._run(lambda: gw.estimate(req))

            def log_message(self, *a):
                pass
        return H

    def serve(self, port: int, host: str = "127.0.0.1"):
        return ThreadingHTTPServer((host, port), self.handler())


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("workspace", type=Path); ap.add_argument("engine_url"); ap.add_argument("port", type=int)
    ap.add_argument("--chronos-root", type=Path, default=None)
    a = ap.parse_args(argv)
    Gateway(a.workspace, a.engine_url, a.chronos_root).serve(a.port).serve_forever()


if __name__ == "__main__":
    main()
